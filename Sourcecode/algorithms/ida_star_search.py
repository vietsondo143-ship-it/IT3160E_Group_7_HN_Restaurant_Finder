"""IDA* search algorithm to find the shortest path to an eligible restaurant."""

import math
from time import perf_counter
from typing import Hashable, List, Mapping, Optional, Sequence, Set, Tuple, Union

Node = Hashable
Graph = Mapping[Node, Sequence[Tuple[Node, float]]]
Coordinates = Mapping[Node, Tuple[float, float]]
RestaurantData = Mapping[Node, Mapping[str, float]]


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
    Find the nearest eligible restaurant from start using IDA* search.
    Returns (restaurant_node, path, total_distance_km), or None if no match is found.
    """
    if start not in graph:
        raise ValueError("Start node does not exist in the graph.")
    if not math.isfinite(max_distance) or max_distance < 0:
        raise ValueError("max_distance must be a finite non-negative number.")
    if timeout_seconds is not None and (not math.isfinite(timeout_seconds) or timeout_seconds < 0):
        raise ValueError("timeout_seconds must be a finite non-negative number.")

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

    goals: Set[Node] = set(eligible_restaurants)
    if start in goals:
        return start, [start], 0.0

    start_time = perf_counter()
    deadline = start_time + timeout_seconds if timeout_seconds is not None else math.inf

    path: List[Node] = [start]
    heuristic_cache = {}
    best_g = {}
    cutsoff = {}
    
    def h(node : Node) -> float:
        if node not in heuristic_cache:
            heuristic_cache[node] = heuristic(node, eligible_restaurants, coordinates)
        return heuristic_cache[node]

    def search_with_bound(
        node: Node, g: float, bound: float
    ) -> Union[Tuple[Node, List[Node], float], float, str]:
        if perf_counter() >= deadline:
            return "TIMEOUT"

        best_g[node] = g
        
        f = g + h(node)
        if f > bound:
            cutsoff[node] = f
            return None
        
        cutsoff.pop(node, None)

        if node in goals:
            return node, path.copy(), g

        for neighbor, length in graph.get(node, ()):
            if not math.isfinite(length) or length < 0:
                raise ValueError(
                    "Edge distance must be a finite nonnegative number"
                )
            
            if neighbor not in graph:
                raise ValueError("Every node in an edge must exist in the graph")
            
            tentative_g = g + length
            
            if tentative_g > max_distance:
                continue
            
            if tentative_g >= best_g.get(neighbor, math.inf):   #get returns cheapest known arrival cost if the node has been visited else inf
                continue
            
            path.append(neighbor)
            
            outcome = search_with_bound(neighbor, tentative_g, bound)
            
            path.pop()
            
            if outcome is not None:
                return outcome

        return None

    bound = h(start)
    while bound <= max_distance:
        best_g.clear()
        cutsoff.clear()
        try:
            outcome = search_with_bound(start, 0.0, bound)
        except RecursionError:
            return None
        
        if outcome == "TIMEOUT":
            return None
        if outcome is not None:
            return outcome
        
        bound = min(cutsoff.values(), default=math.inf)
        
    return None