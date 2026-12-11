"""Uniform Cost Search (UCS) tìm đường ngắn nhất tới nhà hàng thỏa mãn các ràng buộc."""

import heapq
import math
from itertools import count
from typing import Dict, Hashable, List, Mapping, Optional, Sequence, Tuple

Node = Hashable
Graph = Mapping[Node, Sequence[Tuple[Node, float]]]
Coordinates = Mapping[Node, Tuple[float, float]]
RestaurantData = Mapping[Node, Mapping[str, float]]


def reconstruct_path(came_from: Mapping[Node, Node], current: Node) -> List[Node]:
    """Dựng đường đi từ node bắt đầu tới node hiện tại."""
    path = [current]
    while current in came_from:
        current = came_from[current]
        path.append(current)
    path.reverse()
    return path


def ucs_search(
    graph: Graph,
    start: Node,
    restaurant_info: RestaurantData,
    max_price: float,
    min_rating: float,
    max_distance: float,
    coordinates: Optional[Coordinates] = None,  # Giữ tham số để đồng bộ giao diện gọi hàm
) -> Optional[Tuple[Node, List[Node], float]]:
    """
    Tìm nhà hàng đạt điều kiện có đường đi ngắn nhất từ start bằng UCS.
    Trả về (node_nhà_hàng, đường_đi, tổng_km), hoặc None nếu không có kết quả.
    """
    if start not in graph:
        raise ValueError("Node bắt đầu không tồn tại trong graph.")
    if not math.isfinite(max_distance) or max_distance < 0:
        raise ValueError("max_distance phải là số hữu hạn không âm.")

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

    eligible_set = set(eligible_restaurants)
    came_from: Dict[Node, Node] = {}
    g_score: Dict[Node, float] = {start: 0.0}

    sequence = count()
    open_heap: List[Tuple[float, int, Node]] = []
    heapq.heappush(open_heap, (0.0, next(sequence), start))

    while open_heap:
        current_g, _, current = heapq.heappop(open_heap)

        if current_g > max_distance:
            break

        best_known_g = g_score.get(current, math.inf)
        if current_g > best_known_g:
            continue

        if current in eligible_set:
            return current, reconstruct_path(came_from, current), current_g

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
                heapq.heappush(open_heap, (tentative_g, next(sequence), neighbor))

    return None