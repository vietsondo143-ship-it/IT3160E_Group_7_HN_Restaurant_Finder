from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
import threading
from time import perf_counter
from typing import Callable, Dict, Optional, Tuple
import webbrowser

# Making sure that Vietnamese is displayed correctly in terminal output
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from algorithms.a_star_search import a_star_search
from algorithms.ida_star_search import ida_star_search
from algorithms.ucs_search import ucs_search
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


def prompt_float(message: str, default: float) -> float:
    """Input a real number, if the user enters nothing, use the default value."""
    while True:
        raw = input(f"{message} [default {default}]: ").strip()
        if not raw:
            return default
        try:
            return float(raw)
        except ValueError:
            print("  -> Invalid value. Please enter a number.")


def get_user_inputs() -> Tuple[float, float, float, float, float, str]:
    """Input the starting position, constraints, and search algorithm from the user."""
    print("\n=== HANOI RESTAURANT ROUTE FINDER ===")
    lat = prompt_float("Input latitude of starting position (lat)", DEFAULT_START_LAT)
    lng = prompt_float("Input longitude of starting position (lng)", DEFAULT_START_LNG)
    max_price = prompt_float("Maximum budget per person (VNĐ)", 50000.0)
    min_rating = prompt_float("Minimum rating (0.0 - 5.0)", 4.0)
    max_distance = prompt_float("Maximum distance (km)", 1.5)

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


def run_single_algorithm(
    search_func: Callable,
    graph,
    start_node,
    restaurant_info,
    max_price: float,
    min_rating: float,
    max_distance: float,
    coordinates,
) -> Tuple[Optional[Tuple], float]:
    """Run a search algorithm and measure execution time (ms)."""
    t0 = perf_counter()
    result = search_func(
        graph=graph,
        start=start_node,
        restaurant_info=restaurant_info,
        max_price=max_price,
        min_rating=min_rating,
        max_distance=max_distance,
        coordinates=coordinates,
    )
    elapsed_ms = (perf_counter() - t0) * 1000.0
    return result, elapsed_ms


def display_result(
    algo_name: str,
    result: Optional[Tuple],
    elapsed_ms: float,
    restaurant_info: Dict,
) -> None:
    """Display the found restaurant information on the terminal."""
    print(f"\n--- Result [{algo_name}] (Time: {elapsed_ms:.2f} ms) ---")
    if result is None:
        print("No restaurants found matching the selected constraints.")
        return

    goal_node, path, total_distance_km = result
    info = restaurant_info.get(goal_node, {})

    print(f"Closest restaurant : {info.get('name', f'Node {goal_node}')}")
    if "address" in info:
        print(f"Address           : {info['address']}")
    print(f"Average Price     : {info.get('price', 0):,.0f} VNĐ")
    print(f"Rating            : {info.get('rating', 0):.1f} / 5.0")
    print(f"Walking Distance  : {total_distance_km:.3f} km ({total_distance_km * 1000:.0f} m)")
    print(f"Nodes Passed      : {len(path)} nodes")


def main() -> None:
    print("Loading map data and restaurant list...")
    full_graph, full_coordinates, full_restaurant_info = load_map_data(
        graph_path=GRAPH_PATH,
        restaurants_path=RESTAURANTS_PATH,
    )
    print(f"Loaded: {len(full_graph)} nodes, {len(full_restaurant_info)} restaurants.")

    lat, lng, max_price, min_rating, max_distance, choice = get_user_inputs()

    # Cắt đồ thị con quanh điểm xuất phát để tối ưu tốc độ tìm kiếm
    graph, coordinates, restaurant_info = extract_subgraph(
        graph=full_graph,
        coordinates=full_coordinates,
        restaurant_info=full_restaurant_info,
        center_coord=(lat, lng),
        max_distance_km=max_distance,
    )
    print(f"Local search area: {len(graph)} nodes, {len(restaurant_info)} restaurants.")

    # Ánh xạ tọa độ thực tế của người dùng vào nút gần nhất trên đồ thị (Initial State)
    start_node = find_nearest_node(coordinates, (lat, lng))
    print(f"Position mapped to graph node: {start_node}")

    selected_result = None
    selected_algo_name = ""

    if choice == "4":
        print("\n=== COMPARE PERFORMANCE OF 3 ALGORITHMS ===")
        for key in ("1", "2", "3"):
            algo_name, search_func = ALGORITHMS[key]
            result, elapsed_ms = run_single_algorithm(
                search_func,
                graph,
                start_node,
                restaurant_info,
                max_price,
                min_rating,
                max_distance,
                coordinates,
            )
            display_result(algo_name, result, elapsed_ms, restaurant_info)
            if key == "1" and result is not None:
                selected_result = result
                selected_algo_name = algo_name
    else:
        selected_algo_name, search_func = ALGORITHMS[choice]
        selected_result, elapsed_ms = run_single_algorithm(
            search_func,
            graph,
            start_node,
            restaurant_info,
            max_price,
            min_rating,
            max_distance,
            coordinates,
        )
        display_result(selected_algo_name, selected_result, elapsed_ms, restaurant_info)

    # Vẽ lộ trình lên bản đồ HTML và mở qua local HTTP server
    if selected_result is not None:
        goal_node, path, total_distance_km = selected_result
        render_route_map(
            coordinates=coordinates,
            path=path,
            start_coord=(lat, lng),
            goal_node=goal_node,
            restaurant_info=restaurant_info[goal_node],
            total_distance_km=total_distance_km,
            output_path=OUTPUT_MAP_PATH,
            algorithm_name=selected_algo_name,
        )

        handler = partial(QuietHTTPRequestHandler, directory=str(BASE_DIR))
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()

        url = f"http://127.0.0.1:{port}/{OUTPUT_MAP_PATH.name}"
        print(f"\nLoaded route map at: {url}")
        webbrowser.open(url)
        input("Press Enter in the terminal to close the server and finish...")
        server.shutdown()


if __name__ == "__main__":
    main()