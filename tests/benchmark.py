"""Run from the project root with python -m tests.benchmark."""
from statistics import median
from timeit import repeat

from Sourcecode.algorithms.a_star_search import a_star_search
from Sourcecode.algorithms.ida_star_search import ida_star_search
from Sourcecode.algorithms.ucs_search import ucs_search

MODELS = {"UCS": ucs_search, "A*": a_star_search, "IDA*": ida_star_search}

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


def main():
    print("| Case | Model | Result (m) | Median (ms) | Expanded |")
    print("|---|---|---:|---:|---:|")
    for case, start, budget, cap, expected in CASES:
        args = (start, PLACES, budget, 4.2, cap, COORDS)
        for name, search in MODELS.items():
            graph = CountingGraph(GRAPH)
            result = search(graph, *args)
            if result != expected:
                raise AssertionError(f"{case} / {name}: expected {expected}, got {result}")
            times = repeat(lambda: search(GRAPH, *args), number=1, repeat=10)
            meters = round(result[2] * 1000) if result else "NO_MATCH"
            print(f"| {case} | {name} | {meters} | {median(times)*1000:.4f} | {graph.expanded} |")


if __name__ == "__main__":
    main()
