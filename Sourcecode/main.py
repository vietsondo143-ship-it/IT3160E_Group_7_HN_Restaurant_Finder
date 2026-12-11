"""Điểm chạy chính của ứng dụng Hanoi Restaurant Route Finder."""

from pathlib import Path
from time import perf_counter
from typing import Callable, Dict, List, Optional, Tuple
import webbrowser

from algorithms.a_star_search import a_star_search
from algorithms.ida_star_search import ida_star_search
from algorithms.ucs_search import ucs_search
from map_service.map_loader import find_nearest_node, load_map_data
from map_service.map_visualizer import render_route_map

# Đường dẫn mặc định tới dữ liệu bản đồ và nhà hàng
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
GRAPH_PATH = DATA_DIR / "hanoi_walk.graphml"
RESTAURANTS_PATH = DATA_DIR / "restaurants.json"
OUTPUT_MAP_PATH = BASE_DIR / "route_map.html"

# Tọa độ mặc định: Khu vực Đại học Bách khoa Hà Nội (lat, lng)
DEFAULT_START_LAT = 21.0055
DEFAULT_START_LNG = 105.8432

ALGORITHMS: Dict[str, Tuple[str, Callable]] = {
    "1": ("A* Search", a_star_search),
    "2": ("Uniform Cost Search (UCS)", ucs_search),
    "3": ("IDA* Search", ida_star_search),
}


def prompt_float(message: str, default: float) -> float:
    """Nhập số thực từ bàn phím, dùng giá trị mặc định nếu người dùng nhấn Enter."""
    while True:
        raw = input(f"{message} [mặc định {default}]: ").strip()
        if not raw:
            return default
        try:
            return float(raw)
        except ValueError:
            print("  -> Giá trị không hợp lệ, vui lòng nhập số.")


def get_user_inputs() -> Tuple[float, float, float, float, float, str]:
    """Thu thập vị trí xuất phát, các ràng buộc và thuật toán từ người dùng."""
    print("\n=== HANOI RESTAURANT ROUTE FINDER ===")
    lat = prompt_float("Nhập vĩ độ xuất phát (lat)", DEFAULT_START_LAT)
    lng = prompt_float("Nhập kinh độ xuất phát (lng)", DEFAULT_START_LNG)
    max_price = prompt_float("Ngân sách tối đa mỗi người (VNĐ)", 50000.0)
    min_rating = prompt_float("Đánh giá tối thiểu (0.0 - 5.0)", 4.0)
    max_distance = prompt_float("Khoảng cách đi bộ tối đa (km)", 1.5)

    print("\nChọn thuật toán tìm kiếm:")
    print("  1. A* Search")
    print("  2. Uniform Cost Search (UCS)")
    print("  3. IDA* Search")
    print("  4. So sánh cả 3 thuật toán")

    while True:
        choice = input("Lựa chọn của bạn (1-4) [mặc định 1]: ").strip() or "1"
        if choice in {"1", "2", "3", "4"}:
            return lat, lng, max_price, min_rating, max_distance, choice
        print("  -> Vui lòng chọn số từ 1 đến 4.")


def run_single_algorithm(
    name: str,
    search_func: Callable,
    graph,
    start_node,
    restaurant_info,
    max_price: float,
    min_rating: float,
    max_distance: float,
    coordinates,
) -> Tuple[Optional[Tuple], float]:
    """Chạy một thuật toán và đo thời gian thực thi (ms)."""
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
    return result