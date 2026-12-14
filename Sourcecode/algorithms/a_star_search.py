"""A* search algorithm to find the shortest path to a restaurant satisfying all constraints."""

import heapq
import math
from itertools import count
from typing import Dict, Hashable, List, Mapping, Optional, Sequence, Tuple

Node = Hashable
Graph = Mapping[Node, Sequence[Tuple[Node, float]]]
Coordinates = Mapping[Node, Tuple[float, float]]
RestaurantData = Mapping[Node, Mapping[str, float]]

EPS_KM = 1e-9

def haversine_distance(
    coordinate_a: Tuple[float, float],
    coordinate_b: Tuple[float, float],
) -> float:
    """Calculate the Haversine distance between two GPS coordinates (lat, lng) in km."""
    latitude_a, longitude_a = coordinate_a
    latitude_b, longitude_b = coordinate_b

    if not (-90 <= latitude_a <= 90 and -90 <= latitude_b <= 90):
        raise ValueError("Latitude must be between -90 and 90.")
    if not (-180 <= longitude_a <= 180 and -180 <= longitude_b <= 180):
        raise ValueError("Longitude must be between -180 and 180.")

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
    """Estimate the straight-line distance (km) from node to the nearest goal in goal_nodes."""
    if not goal_nodes or coordinates is None:
        return 0.0
    if node not in coordinates:
        raise ValueError("Missing coordinates for the current search node.")

    missing_goals = [goal for goal in goal_nodes if goal not in coordinates]
    if missing_goals:
        raise ValueError("Missing coordinates for one or more target restaurant nodes.")

    return min(
        haversine_distance(coordinates[node], coordinates[goal])
        for goal in goal_nodes
    )


def reconstruct_path(came_from: Mapping[Node, Node], current: Node) -> List[Node]:
    """Reconstruct the path from the start node to the current node."""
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
    Find the nearest eligible restaurant from start using A* search.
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

    # Each entry is (f_score, tie_breaker, g_score, node).
    sequence = count()
    open_heap: List[Tuple[float, int, float, Node]] = []
    start_h = heuristic(start, eligible_restaurants, coordinates)
    heapq.heappush(open_heap, (start_h, next(sequence), 0.0, start))

    while open_heap:
        _, _, current_g, current = heapq.heappop(open_heap)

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
                estimated_total = tentative_g + heuristic(
                    neighbor, eligible_restaurants, coordinates
                )
                heapq.heappush(
                    open_heap,
                    (estimated_total, next(sequence), tentative_g, neighbor),
                )

    return None