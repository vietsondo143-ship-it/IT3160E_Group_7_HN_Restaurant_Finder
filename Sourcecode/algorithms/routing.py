from dataclasses import dataclass
from enum import Enum
from time import perf_counter
from typing import Hashable, NamedTuple, Optional, Callable, Tuple

from .a_star_search import haversine_distance


def select_restaurants(groups, coordinates, max_price, min_rating):
    selected = {}
    for node, places in groups.items():
        # All candidates at this node have the same road cost.
        def rank(place):
            point = (place["lat"], place["lng"])
            return (haversine_distance(coordinates[node], point),
                    -place["rating"], place["price"])

        eligible = (p for p in places
                    if p["price"] <= max_price and p["rating"] >= min_rating)
        best = min(eligible, key=rank, default=None)
        if best is not None:
            selected[node] = best
    return selected


class Status(Enum):
    FOUND = "Route found."
    NO_ELIGIBLE = "No local restaurant meets both budget and rating."
    TIMEOUT = "Search timed out. A route may still exist."
    DEPTH_LIMIT = "Recursion limit reached. A route may still exist."
    NO_PATH = "No route within the distance limit."


class Route(NamedTuple):
    goal: Hashable
    path: list
    distance_km: float


@dataclass
class SearchResult:
    status: Status
    elapsed_ms: float
    route: Optional[Route] = None


def run_single_algorithm(search_func, graph, start_node, restaurant_info,
                         max_price, min_rating, max_distance, coordinates):
    if not restaurant_info:
        return SearchResult(Status.NO_ELIGIBLE, 0.0)

    t0 = perf_counter()
    route = None
    try:
        raw = search_func(graph, start_node, restaurant_info, max_price,
                          min_rating, max_distance, coordinates)
    except TimeoutError:
        status = Status.TIMEOUT
    except RecursionError:
        status = Status.DEPTH_LIMIT
    else:
        status = Status.NO_PATH if raw is None else Status.FOUND
        if raw is not None:
            route = Route(*raw)

    return SearchResult(status, (perf_counter() - t0) * 1000, route)


def add_access_edges(graph, coordinates, selected, start_node, start_coord):
    # Road IDs in the Hanoi graph are integers. Tuples identify virtual nodes.
    origin = ("start", start_node)
    coordinates[origin] = start_coord
    graph[origin] = [(start_node, haversine_distance(start_coord, coordinates[start_node]))]

    goals = {}
    for node, place in selected.items():
        goal = ("restaurant", node)
        point = (place["lat"], place["lng"])
        coordinates[goal] = point
        graph[node].append((goal, haversine_distance(coordinates[node], point)))
        graph[goal] = []
        goals[goal] = place
    return origin, goals

