"""Run from the project root with python -m unittest discover -v."""
import unittest

from Sourcecode.algorithms.a_star_search import haversine_distance
from Sourcecode.algorithms.ida_star_search import ida_star_search
from tests.benchmark import CASES, COORDS, EDGES, GRAPH, MODELS, PLACES


class RestaurantSearchTests(unittest.TestCase):
    def test_routes(self):
        for case, start, budget, cap, expected in CASES:
            for name, search in MODELS.items():
                with self.subTest(case=case, model=name):
                    result = search(GRAPH, start, PLACES, budget, 4.2, cap, COORDS)
                    self.assertEqual(result, expected)
                    if result:
                        goal, path, distance = result
                        total = sum(dict(GRAPH[u])[v] for u, v in zip(path, path[1:]))
                        self.assertAlmostEqual(total, distance)
                        self.assertLessEqual(distance, cap)
                        self.assertLessEqual(PLACES[goal]["price"], budget)
                        self.assertGreaterEqual(PLACES[goal]["rating"], 4.2)

    def test_straight_line_lower_bound(self):
        for u, v, km in EDGES:
            self.assertLessEqual(haversine_distance(COORDS[u], COORDS[v]), km)

    def test_invalid_start(self):
        for name, search in MODELS.items():
            with self.subTest(model=name), self.assertRaises(ValueError):
                search(GRAPH, 99, PLACES, 100_000, 4.2, 1.2)

    def test_parallel_edges(self):
        graph = {1: [(4, 0.5), (4, 0.2)], 4: []}
        for name, search in MODELS.items():
            with self.subTest(model=name):
                result = search(graph, 1, {4: PLACES[4]}, 100_000, 4.2, 1.0)
                self.assertEqual(result, (4, [1, 4], 0.2))

    def test_ida_timeout(self):
        with self.assertRaises(TimeoutError):
            ida_star_search(
                GRAPH,
                1,
                PLACES,
                100_000,
                4.2,
                1.2,
                COORDS,
                timeout_seconds=0
            )
