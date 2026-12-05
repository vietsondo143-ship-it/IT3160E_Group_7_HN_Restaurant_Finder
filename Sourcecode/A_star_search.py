"""A* tìm đường ngắn nhất tới nhà hàng thỏa mãn các ràng buộc."""

import heapq
import math
from itertools import count
from typing import Dict, Hashable, List, Mapping, Optional, Sequence, Tuple


Node = Hashable
Graph = Mapping[Node, Sequence[Tuple[Node, float]]]
Coordinates = Mapping[Node, Tuple[float, float]]
RestaurantData = Mapping[Node, Mapping[str, float]]


def haversine_distance(
    coordinate_a: Tuple[float, float],
    coordinate_b: Tuple[float, float],
) -> float:
    """Tính khoảng cách Haversine giữa hai tọa độ GPS, trả về km."""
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
    #Ước lượng khoảng cách từ node tới nhà hàng gần nhất trong goal_nodes.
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


def reconstruct_path(came_from: Mapping[Node, Node], current: Node) -> List[Node]:
    #Dựng đường đi từ node bắt đầu tới node hiện tại
    path = [current]
    while current in came_from:
        current = came_from[current]
        path.append(current)
    path.reverse()
    return path


def a_star_search(
    graph: Graph,
    start: Node,
    restaurant_info: RestaurantData,
    max_price: float,
    min_rating: float,
    max_distance: float,
    coordinates: Optional[Coordinates] = None,
) -> Optional[Tuple[Node, List[Node], float]]:
    """
    Tìm nhà hàng đạt điều kiện có đường đi ngắn nhất từ start.

    graph[u] chứa các cặp (node_kề, độ_dài_cạnh_km). Đồ thị vô hướng cần
    khai báo mỗi cạnh ở danh sách kề của cả hai đầu. restaurant_info lưu
    "price" và "rating" cho từng node nhà hàng.

    Trả về (node_nhà_hàng, đường_đi, tổng_km), hoặc None nếu không có kết quả.
    """
    if start not in graph:
        raise ValueError("Node bắt đầu không tồn tại trong graph.")
    if not math.isfinite(max_distance) or max_distance < 0:
        raise ValueError("max_distance phải là số hữu hạn không âm.")

    eligible_restaurants: List[Node] = []
    for restaurant_node, info in restaurant_info.items():
        if "price" not in info or "rating" not in info:
            raise ValueError(
                "Mỗi nhà hàng phải có đủ thông tin 'price' và 'rating'."
            )

        price = info["price"]
        rating = info["rating"]
        if not math.isfinite(price) or not math.isfinite(rating):
            raise ValueError("Price và rating phải là các số hữu hạn.")

        if price <= max_price and rating >= min_rating:
            if restaurant_node not in graph:
                raise ValueError(
                    "Node nhà hàng đạt điều kiện không tồn tại trong graph."
                )
            eligible_restaurants.append(restaurant_node)

    if not eligible_restaurants:
        return None

    eligible_set = set(eligible_restaurants)
    came_from: Dict[Node, Node] = {}
    g_score: Dict[Node, float] = {start: 0.0}

    # Mỗi phần tử gồm (f_score, số_thứ_tự, g_score, node).
    # Bộ đếm tránh việc heapq phải so sánh trực tiếp các node khi hòa điểm.
    sequence = count()
    open_heap: List[Tuple[float, int, float, Node]] = []
    start_h = heuristic(start, eligible_restaurants, coordinates)
    heapq.heappush(open_heap, (start_h, next(sequence), 0.0, start))

    while open_heap:
        _, _, current_g, current = heapq.heappop(open_heap)

        # Bỏ qua mục cũ nếu node đã được tìm thấy bằng đường ngắn hơn.
        best_known_g = g_score.get(current, math.inf)
        if current_g > best_known_g:
            continue

        # Chỉ dừng khi nhà hàng hợp lệ được lấy ra khỏi hàng đợi ưu tiên.
        if current in eligible_set:
            return current, reconstruct_path(came_from, current), current_g

        # Duyệt các node kề và cộng trọng số thực tế của cạnh.
        for neighbor, edge_distance in graph.get(current, ()):
            if not math.isfinite(edge_distance) or edge_distance < 0:
                raise ValueError("Độ dài cạnh phải là số hữu hạn không âm.")
            if neighbor not in graph:
                raise ValueError("Mọi node trong cạnh phải tồn tại trong graph.")

            tentative_g = current_g + edge_distance
            if tentative_g > max_distance:
                continue

            if tentative_g < g_score.get(neighbor, math.inf):
                came_from[neighbor] = current
                g_score[neighbor] = tentative_g
                estimated_total = tentative_g + heuristic(
                    neighbor, eligible_restaurants, coordinates
                )
                heapq.heappush(
                    open_heap,
                    (estimated_total, next(sequence), tentative_g, neighbor),
                )

    return None
