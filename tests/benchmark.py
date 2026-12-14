"""Run from the project root with python -m tests.benchmark."""
import argparse
import json
import sys
from math import isclose
from pathlib import Path
from statistics import median

from Sourcecode.algorithms.a_star_search import a_star_search, haversine_distance
from Sourcecode.algorithms.routing import (
    Status, add_access_edges, run_single_algorithm, select_restaurants,
)
from Sourcecode.algorithms.ida_star_search import ida_star_search
from Sourcecode.algorithms.ucs_search import ucs_search

MODELS = {"UCS": ucs_search, "A*": a_star_search, "IDA*": ida_star_search}
DATA = Path(__file__).resolve().parents[1] / "Sourcecode/data"
REAL_CASES = [
    ("default", 50_000, 4.0, 1.5),
    ("low-budget", 30_000, 3.5, 2.0),
    ("high-rating", 100_000, 4.5, 3.0),
    ("large-area", 200_000, 3.0, 4.0),
    ("strict", 20_000, 4.8, 1.0),
]

# Synthetic map, distances in km. Node 27 is isolated.
GRAPH = {n: [] for n in range(1, 28)}
COORDS = {n: (21.0285 + n * 0.00001, 105.852) for n in GRAPH}
EDGES = [(1, 2, 0.2), (2, 3, 0.3), (3, 4, 0.7), (1, 4, 1.5), (1, 5, 1.25)]
EDGES += [(5, n, (200 + n) / 1000) for n in range(6, 27)]
for u, v, km in EDGES:
    GRAPH[u].append((v, km))
    GRAPH[v].append((u, km))

PLACES = {n: {"price": 90_000, "rating": 4.5} for n in range(2, 27)}
PLACES[2] = {"price": 110_000, "rating": 4.8}
PLACES[3] = {"price": 80_000, "rating": 4.1}
PLACES[4] = {"price": 100_000, "rating": 4.2}

# Scenario, start, budget (VND), cap (km), expected result. Minimum rating is 4.2.
DEMO = (4, [1, 2, 3, 4], 1.2)
CASES = [
    ("lake-demo", 1, 100_000, 1.2, DEMO),
    ("tight-cap", 1, 100_000, 1.199, None),
    ("multiple-goals", 1, 100_000, 2.0, DEMO),
    ("at-restaurant", 4, 100_000, 0, (4, [4], 0)),
    ("disconnected", 27, 100_000, 2.0, None),
    ("no-eligible", 1, 50_000, 2.0, None),
]


class CountingGraph(dict):
    # All three searches call graph.get once per expansion.
    expanded = 0

    def get(self, node, default=None):
        self.expanded += 1
        return super().get(node, default)


def prepare(graph, coords, groups, start, budget, rating, cap, location=None):
    selected = select_restaurants(groups, coords, budget, rating)
    origin, goals = add_access_edges(graph, coords, selected, start, location or coords[start])
    return graph, (origin, goals, budget, rating, cap, coords)


def hust_case():
    """Real listings on a simulated walking grid. No map download required."""
    lat, lng = 21.0055, 105.8432
    step, block_km = 0.002, 0.23
    coords = {(i, j): (lat + i * step, lng + j * step)
              for i in range(-4, 5) for j in range(-4, 5)}
    graph = {}
    for i, j in coords:
        neighbors = [(i-1, j), (i+1, j), (i, j-1), (i, j+1)]
        graph[i, j] = [(n, block_km) for n in neighbors if n in coords]

    groups = {}
    path = DATA / "restaurants.json"
    for place in json.loads(path.read_text(encoding="utf-8")):
        node = (round((place["lat"] - lat) / step), round((place["lng"] - lng) / step))
        if node in coords:
            groups.setdefault(node, []).append(place)

    # On an unobstructed grid the shortest road cost is known independently.
    distance = min(
        (abs(i) + abs(j)) * block_km
        + haversine_distance(coords[i, j], (p["lat"], p["lng"]))
        for (i, j), places in groups.items() for p in places
        if p["price"] <= 50_000 and p["rating"] >= 4.0
    )
    graph, args = prepare(graph, coords, groups, (0, 0), 50_000, 4.0, 1.5)
    return graph, args, distance


def scenarios():
    groups = {n: [dict(p, lat=COORDS[n][0], lng=COORDS[n][1])] for n, p in PLACES.items()}
    for case, start, budget, cap, expected in CASES:
        status = Status.FOUND if expected else Status.NO_PATH
        if case == "no-eligible":
            status = Status.NO_ELIGIBLE
        graph = {n: edges.copy() for n, edges in GRAPH.items()}
        graph, args = prepare(graph, COORDS.copy(), groups, start, budget, 4.2, cap)
        yield case, graph, args, status, expected[2] if expected else None
    graph, args, distance = hust_case()
    yield "HUST-grid", graph, args, Status.FOUND, distance


def real_scenarios():
    path = DATA / "hanoi_walk.graphml"
    if not (path.is_file() or path.with_suffix(".pkl").is_file()):
        raise SystemExit("No local HUST map. Run python Sourcecode/main.py once to load it.")
    listings = DATA / "restaurants.json"
    if not listings.is_file():
        raise SystemExit(f"Missing restaurant data: {listings}")
    try:
        from Sourcecode.map_service.map_loader import (
            DEFAULT_CENTER, extract_subgraph, find_nearest_node, load_map_data,
        )
    except ModuleNotFoundError as exc:
        raise SystemExit(f"Missing {exc.name}. Run python -m pip install -r Sourcecode/requirements.txt") from exc

    roads, points, restaurants = load_map_data(path, listings)
    start = find_nearest_node(points, DEFAULT_CENTER)
    print(f"HUST OSM: {len(roads)} road nodes, {sum(map(len, restaurants.values()))} listings.", file=sys.stderr)
    for case, budget, rating, cap in REAL_CASES:
        graph, coords, groups = extract_subgraph(roads, points, restaurants, DEFAULT_CENTER, cap)
        if start not in graph:
            raise SystemExit("The local map does not cover the HUST start point.")
        graph, args = prepare(graph, coords, groups, start, budget, rating, cap, DEFAULT_CENTER)
        # The local OSM snapshot can vary. Use UCS as the distance reference.
        reference = run_single_algorithm(ucs_search, graph, *args)
        yield case, graph, args, reference.status, reference.route.distance_km if reference.route else None


def benchmark(cases, repeats, allow_limits=False):
    for index, (case, graph, args, status, km) in enumerate(cases):
        if index == 0:
            print("| Case | Model | Status | Distance (m) | Median (ms) | Expanded |")
            print("|---|---|---|---:|---:|---:|")
        for name, search in MODELS.items():
            counted = CountingGraph(graph)
            times = []
            # Only the first run counts expansions. Time uninstrumented runs.
            for trial in range(repeats + 1):
                current = graph if trial else counted
                result = run_single_algorithm(search, current, *args)
                if allow_limits and result.status in (Status.TIMEOUT, Status.DEPTH_LIMIT):
                    print(f"| {case} | {name} | {result.status.name} | - | - | - |")
                    break
                correct = result.route is None if km is None else (
                    result.route is not None and isclose(result.route.distance_km, km, abs_tol=1e-9)
                )
                if result.status != status or not correct:
                    raise AssertionError(f"{case} / {name}: expected {status.name}, {km} km, got {result}")
                if trial:
                    times.append(result.elapsed_ms)
            else:
                meters = round(result.route.distance_km * 1000) if result.route else "-"
                print(f"| {case} | {name} | {status.name} | {meters} | {median(times):.4f} | {counted.expanded} |")


def main():
    parser = argparse.ArgumentParser(description="Compare UCS, A* and IDA* search times.")
    parser.add_argument("--real", action="store_true", help="Use the local HUST OpenStreetMap network")
    if parser.parse_args().real:
        benchmark(real_scenarios(), repeats=3, allow_limits=True)
    else:
        print("HUST-grid uses Hanoi listings and simulated roads. Timing covers search only.")
        benchmark(scenarios(), repeats=10)


if __name__ == "__main__":
    main()
