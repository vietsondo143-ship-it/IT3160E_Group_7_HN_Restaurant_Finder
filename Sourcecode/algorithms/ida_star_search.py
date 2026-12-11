"""IDA* tìm đường ngắn nhất tới nhà hàng thỏa mãn các ràng buộc."""

import math
from time import perf_counter
from typing import Dict, Hashable, List, Mapping, Optional, Sequence, Set, Tuple, Union

Node = Hashable
Graph = Mapping[Node, Sequence[Tuple[Node, float]]]
Coordinates = Mapping[Node, Tuple[float, float]]
RestaurantData = Mapping[Node, Mapping[str, float]]


def haversine_distance(
    coordinate_a: Tuple[float, float],
    coordinate_b: Tuple[float, float],
) -> float:
    """Tính khoảng cách Haversine giữa hai tọa độ GPS (lat, lng), trả về km."""
    latitude_a, longitude_a = coordinate_a
    latitude_b, longitude_b = coordinate_b

    if not (-90 <= latitude_a <= 90 and -90 <= latitude_b <= 90):
        raise ValueError("Vĩ độ phải nằm trong khoảng từ -90 đến 90.")
    if not (-180 <= longitude_a <= 180 and -180 <= longitude_b <= 180):
        raise ValueError("Kinh độ phải nằm trong khoảng từ -180 đến 180.")

    latitude_a = math.radians(latitude_a)
    latitude_b = math.radians(latitude_b)
    latitude_difference = latitude_b - latitude_a
    longitude_difference = math.radians(longitude_b - longitude_a)

    haversine = (
        math.sin(latitude_difference / 2) ** 2
        + math.cos(latitude_a)
        * math.cos(latitude_b)
        * math.sin(longitude_difference / 2) ** 2
    )
    haversine = min(1.0, max(0.0, haversine))
    central_angle = 2 * math.asin(math.sqrt(haversine))
    return 6371.0 * central_angle


def heuristic(
    node: Node,
    goal_nodes: Sequence[Node],
    coordinates: Optional[Coordinates] = None,
) -> float:
    """Ước lượng khoảng cách từ node tới nhà hàng gần nhất trong goal_nodes."""
    if not goal_nodes or coordinates is None:
        return 0.0
    if node not in coordinates:
        raise ValueError("Thiếu tọa độ của node đang được tìm kiếm.")

    missing_goals = [goal for goal in goal_nodes if goal not in coordinates]
    if missing_goals:
        raise ValueError("Thiếu tọa độ của một hoặc nhiều nhà hàng đích.")

    return min(
        haversine_distance(coordinates[node], coordinates[goal])
        for goal in goal_nodes
    )


def ida_star_search(
    graph: Graph,
    start: Node,
    restaurant_info: RestaurantData,
    max_price: float,
    min_rating: float,
    max_distance: float,
    coordinates: Optional[Coordinates] = None,
    timeout_seconds: Optional[float] = 5.0,
) -> Optional[Tuple[Node, List[Node], float]]:
    """
    Tìm nhà hàng đạt điều kiện có đường đi ngắn nhất từ start bằng IDA*.
    Trả về (node_nhà_hàng, đường_đi, tổng_km), hoặc None nếu không có kết quả.
    """
    if start not in graph:
        raise ValueError("Node bắt đầu không tồn tại trong graph.")
    if not math.isfinite(max_distance) or max_distance < 0:
        raise ValueError("max_distance phải là số hữu hạn không âm.")
    if timeout_seconds is not None and (not math.isfinite(timeout_seconds) or timeout_seconds < 0):
        raise ValueError("timeout_seconds phải là số hữu hạn không âm.")

    eligible_restaurants: List[Node] = []
    for restaurant_node, info in restaurant_info.items():
        if "price" not in info or "rating" not in info:
            raise ValueError("Mỗi nhà hàng phải có đủ thông tin 'price' và 'rating'.")

        price = info["price"]
        rating = info["rating"]
        if not math.isfinite(price) or not math.isfinite(rating):
            raise ValueError("Price và rating phải là các số hữu hạn.")

        if price <= max_price and rating >= min_rating:
            if restaurant_node not in graph:
                raise ValueError("Node nhà hàng đạt điều kiện không tồn tại trong graph.")
            eligible_restaurants.append(restaurant_node)

    if not eligible_restaurants:
        return None

    goals: Set[Node] = set(eligible_restaurants)
    if start in goals:
        return start, [start], 0.0

    start_time = perf_counter()
    deadline = start_time + timeout_seconds if timeout_seconds is not None else math.inf

    path: List[Node] = [start]
    curr_path: Set[Node] = {start}

    def search_with_bound(
        node: Node, g: float, bound: float
    ) -> Union[Tuple[Node, List[Node], float], float, str]:
        if perf_counter() >= deadline:
            return "TIMEOUT"

        f = g + heuristic(node, eligible_restaurants, coordinates)
        if f > bound:
            return f

        if node in goals:
            return node, path.copy(), g

        next_bound = math.inf
        for neighbor, length in graph.get(node, ()):
            if not math.isfinite(length) or length < 0:
                raise ValueError("Độ dài cạnh phải là số hữu hạn không âm.")
            if neighbor not in graph:
                raise ValueError("Mọi node trong cạnh phải tồn tại trong graph.")
            if neighbor in curr_path:
                continue

            path.append(neighbor)
            curr_path.add(neighbor)

            outcome = search_with_bound(neighbor, g + length, bound)

            curr_path.remove(neighbor)
            path.pop()

            if outcome == "TIMEOUT" or isinstance(outcome, tuple):
                return outcome
            next_bound = min(next_bound, outcome)

        return next_bound

    bound = heuristic(start, eligible_restaurants, coordinates)
    while bound <= max_distance:
        try:
            outcome = search_with_bound(start, 0.0, bound)
        except RecursionError:
            return None

        if outcome == "TIMEOUT":
            return None
        if isinstance(outcome, tuple):
            return outcome
        if outcome == math.inf:
            return None
        bound = outcome

    return None