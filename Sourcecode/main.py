from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
import threading
import math
from typing import Callable, Dict, Tuple
import webbrowser

# Making sure that Vietnamese is displayed correctly in terminal output
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from algorithms.a_star_search import a_star_search
from algorithms.ida_star_search import ida_star_search
from algorithms.ucs_search import ucs_search
from algorithms.routing import select_restaurants, add_access_edges, SearchResult, run_single_algorithm
from map_service.map_loader import extract_subgraph, find_nearest_node, load_map_data
from map_service.map_visualizer import render_route_map

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
GRAPH_PATH = DATA_DIR / "hanoi_walk.graphml"
RESTAURANTS_PATH = DATA_DIR / "restaurants.json"
OUTPUT_MAP_PATH = BASE_DIR / "route_map.html"

# Default starting location: HUST (lat, lng)
DEFAULT_START_LAT = 21.0055
DEFAULT_START_LNG = 105.8432

ALGORITHMS: Dict[str, Tuple[str, Callable]] = {
    "1": ("A* Search", a_star_search),
    "2": ("Uniform Cost Search (UCS)", ucs_search),
    "3": ("IDA* Search", ida_star_search),
}


class QuietHTTPRequestHandler(SimpleHTTPRequestHandler):
    """Stop logging HTTP requests to terminal, only serve files."""

    def log_message(self, format: str, *args) -> None:
        pass


def prompt_float(message: str, default: float, minimum: float, maximum: float = math.inf) -> float:
    while True:
        raw = input(f"{message} [default {default}]: ").strip()
        if not raw:
            return default
        try:
            value = float(raw)
            
            if math.isfinite(value) and minimum <= value <= maximum:
                return value
        except ValueError:
            pass
        
        print("Invalid value. Please enter a number.")


def get_user_inputs() -> Tuple[float, float, float, float, float, str]:
    """Input the starting position, constraints, and search algorithm from the user."""
    print("\n=== HANOI RESTAURANT ROUTE FINDER ===")
    lat = prompt_float(
        "Input latitude of starting position (lat)",
        DEFAULT_START_LAT, -90, 90
    )

    lng = prompt_float(
        "Input longitude of starting position (lng)",
        DEFAULT_START_LNG, -180, 180
    )

    max_price = prompt_float(
        "Maximum budget per person (VNĐ)",
        50000.0, 0
    )

    min_rating = prompt_float(
        "Minimum rating (0.0 - 5.0)",
        4.0, 0, 5
    )

    max_distance = prompt_float(
        "Maximum distance (km)",
        1.5, 0
    )

    print("\nChoose a search algorithm:")
    print("  1. A* Search")
    print("  2. Uniform Cost Search (UCS)")
    print("  3. IDA* Search")
    print("  4. So sánh cả 3 thuật toán")

    while True:
        choice = input("Your choice (1-4) [default 1]: ").strip() or "1"
        if choice in {"1", "2", "3", "4"}:
            return lat, lng, max_price, min_rating, max_distance, choice
        print("  -> Please select a number from 1 to 4.")

def display_result(algo_name: str, result: SearchResult, restaurant_info: Dict) -> None:
    print(
        f"\n--- Result [{algo_name}] "
        f"(Time: {result.elapsed_ms:.2f} ms) ---"
    )
    
    if result.route is None:
        print(result.status.value)
        return
    
    goal_node, path, total_distance = result.route
    info = restaurant_info[goal_node]
    
    print(f"Closest restaurant : {info['name']}")
    print(f"Address            : {info['address']}")
    print(f"Estimated price    : {info['price']:,.0f} VNĐ")
    print(f"Rating             : {info['rating']:.2f} / 5.0")
    print(f"Estimated distance : {total_distance:.3f} km")
    print(f"Road nodes passed  : {len(path) - 2}")

def main() -> None:
    print("Loading map data and restaurant list...")
    full_graph, full_coordinates, full_restaurant_info = load_map_data(
        graph_path=GRAPH_PATH,
        restaurants_path=RESTAURANTS_PATH,
    )
    print(
        f"Loaded: {len(full_graph)} nodes, "
        f"{sum(map(len, full_restaurant_info.values()))} restaurants."
    )
    
    lat, lng, max_price, min_rating, max_distance, choice = get_user_inputs()

    # Cắt đồ thị con quanh điểm xuất phát để tối ưu tốc độ tìm kiếm
    graph, coordinates, groups = extract_subgraph(
        graph=full_graph,
        coordinates=full_coordinates,
        restaurant_info=full_restaurant_info,
        center_coord=(lat, lng),
        max_distance_km=max_distance,
    )

    restaurant_info = select_restaurants(
        groups, coordinates, max_price, min_rating
    )
    
    print(f"Local search area: {len(graph)} nodes, {len(restaurant_info)} restaurants.")


    road_start = find_nearest_node(full_coordinates, (lat, lng))

    if road_start not in graph:
        print("Starting position outside the local road network.")
        return

    start_node, restaurant_info = add_access_edges(
        graph,
        coordinates,
        restaurant_info,
        road_start,
        (lat, lng)
    )

    selected_result = None
    selected_algo_name = ""

    keys = ("1", "2", "3") if choice == "4" else (choice,)
    
    for key in keys:
        algo_name, search_func = ALGORITHMS[key]
        
        result = run_single_algorithm(
            search_func,
            graph,
            start_node,
            restaurant_info,
            max_price,
            min_rating,
            max_distance,
            coordinates,
        )
        
        display_result(algo_name, result, restaurant_info)
        
        if selected_result is None and result.route is not None:
            selected_result = result.route
            selected_algo_name = algo_name
            
    if selected_result is not None:
        goal_node, path, total_distance = selected_result
        
        render_route_map(
            coordinates=coordinates,
            path=path,
            start_coord=(lat, lng),
            goal_node=goal_node,
            restaurant_info=restaurant_info[goal_node],
            total_distance_km=total_distance,
            output_path=OUTPUT_MAP_PATH,
            algorithm_name=selected_algo_name,
        )
        
        handler = partial(QuietHTTPRequestHandler, directory=str(BASE_DIR))
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        port = server.server_address[1]
        
        threading.Thread(target=server.serve_forever, daemon=True).start()
        
        url = (
            f"http://127.0.0.1:{port}/"
            f"{OUTPUT_MAP_PATH.name}"
        )

        print(f"\nLoaded route map at: {url}")
        webbrowser.open(url)
        
        input("Press Enter to finish...")
        server.shutdown()
        server.server_close()

if __name__ == "__main__":
    main()