"""Uniform Cost Search (UCS) to find the shortest path to an eligible restaurant."""

import heapq
import math
from itertools import count
from typing import Dict, Hashable, List, Mapping, Optional, Sequence, Tuple

Node = Hashable
Graph = Mapping[Node, Sequence[Tuple[Node, float]]]
Coordinates = Mapping[Node, Tuple[float, float]]
RestaurantData = Mapping[Node, Mapping[str, float]]

EPS_KM = 1e-9

def reconstruct_path(came_from: Mapping[Node, Node], current: Node) -> List[Node]:
    """Reconstruct the path from the start node to the current node."""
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
    coordinates: Optional[Coordinates] = None,  # Kept for interface consistency with A* and IDA*
) -> Optional[Tuple[Node, List[Node], float]]:
    """
    Find the nearest eligible restaurant from start using Uniform Cost Search.
    Returns (restaurant_node, path, total_distance_km), or None if no match is found.
    """
    if start not in graph:
        raise ValueError("Start node does not exist in the graph.")
    if not math.isfinite(max_distance) or max_distance < 0:
        raise ValueError("max_distance must be a finite non-negative number.")

    eligible_restaurants: List[Node] = []
    for restaurant_node, info in restaurant_info.items():
        if "price" not in info or "rating" not in info:
            raise ValueError("Each restaurant must contain both 'price' and 'rating'.")

        price = info["price"]
        rating = info["rating"]
        if not math.isfinite(price) or not math.isfinite(rating):
            raise ValueError("Price and rating must be finite numbers.")

        if price <= max_price and rating >= min_rating:
            if restaurant_node not in graph:
                raise ValueError("Eligible restaurant node does not exist in the graph.")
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

        if current_g > max_distance + EPS_KM:
            break

        best_known_g = g_score.get(current, math.inf)
        if current_g > best_known_g:
            continue

        if current in eligible_set:
            return current, reconstruct_path(came_from, current), current_g

        for neighbor, edge_distance in graph.get(current, ()):
            if not math.isfinite(edge_distance) or edge_distance < 0:
                raise ValueError("Edge distance must be a finite non-negative number.")
            if neighbor not in graph:
                raise ValueError("Every node in an edge must exist in the graph.")

            tentative_g = current_g + edge_distance
            if tentative_g > max_distance + EPS_KM:
                continue

            if tentative_g < g_score.get(neighbor, math.inf):
                came_from[neighbor] = current
                g_score[neighbor] = tentative_g
                heapq.heappush(open_heap, (tentative_g, next(sequence), neighbor))

    return None