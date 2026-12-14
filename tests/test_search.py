"""Run from the project root with python -m unittest discover -v."""
import unittest
from unittest.mock import Mock

from Sourcecode.algorithms.a_star_search import haversine_distance
from Sourcecode.algorithms.ida_star_search import ida_star_search
from Sourcecode.algorithms.routing import (
    Status, add_access_edges, run_single_algorithm, select_restaurants,
)
from tests.benchmark import CASES, COORDS, EDGES, GRAPH, MODELS, PLACES, hust_case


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


class RoutingTests(unittest.TestCase):
    def test_shared_node_selection(self):
        best = dict(lat=21, lng=105, price=40_000, rating=4.5)
        places = [
            dict(best, price=50_001, rating=5),
            dict(best, rating=3.9),
            dict(best, lat=21.001, rating=5),
            dict(best, price=30_000, rating=4.0),
            dict(best, price=50_000),
            best,
        ]
        selected = select_restaurants({1: places, 2: places[:2]}, {1: (21, 105)}, 50_000, 4)
        self.assertEqual(selected, {1: best})

    def test_access_distances_count_toward_limit(self):
        graph = {1: [(2, 0.2)], 2: []}
        coords = {1: (21, 105), 2: (21.001, 105)}
        place = dict(lat=21.002, lng=105, price=50_000, rating=4)
        start = (20.999, 105)
        origin, goals = add_access_edges(graph, coords, {2: place}, 1, start)
        total = (haversine_distance(start, coords[1]) + 0.2
                 + haversine_distance(coords[2], (21.002, 105)))
        for name, search in MODELS.items():
            with self.subTest(model=name):
                result = run_single_algorithm(search, graph, origin, goals, 50_000, 4, total, coords)
                self.assertEqual(result.status, Status.FOUND)
                self.assertEqual(result.route.path, [origin, 1, 2, result.route.goal])
                self.assertEqual(goals[result.route.goal], place)
                self.assertAlmostEqual(result.route.distance_km, total)
                short = run_single_algorithm(search, graph, origin, goals, 50_000, 4, total - 0.001, coords)
                self.assertEqual(short.status, Status.NO_PATH)
                self.assertIsNone(short.route)

    def test_empty_selection_skips_search(self):
        search = Mock()
        result = run_single_algorithm(search, GRAPH, 1, {}, 0, 5, 1, COORDS)
        search.assert_not_called()
        self.assertEqual(result.status, Status.NO_ELIGIBLE)
        self.assertIsNone(result.route)

    def test_search_limits(self):
        for error, status in [(TimeoutError, Status.TIMEOUT), (RecursionError, Status.DEPTH_LIMIT)]:
            with self.subTest(error=error):
                result = run_single_algorithm(Mock(side_effect=error), GRAPH, 1, PLACES,
                                              100_000, 4.2, 1.2, COORDS)
                self.assertEqual(result.status, status)
                self.assertIsNone(result.route)

    def test_hust_listings(self):
        graph, args, km = hust_case()
        origin, goals, budget, rating, cap, coords = args
        for name, search in MODELS.items():
            with self.subTest(model=name):
                result = run_single_algorithm(search, graph, *args)
                self.assertEqual(result.status, Status.FOUND)
                self.assertAlmostEqual(result.route.distance_km, km)
                self.assertEqual(result.route.path[0], origin)
                self.assertLessEqual(result.route.distance_km, cap)
                place = goals[result.route.goal]
                self.assertLessEqual(place["price"], budget)
                self.assertGreaterEqual(place["rating"], rating)
