"""Load and cache Hanoi pedestrian map data, map restaurants to nodes, and extract subgraphs."""

import json
import pickle
from pathlib import Path
from typing import Dict, Hashable, List, Tuple

import networkx as nx
import osmnx as ox
from scipy.spatial import cKDTree

Node = Hashable
Graph = Dict[Node, List[Tuple[Node, float]]]
Coordinates = Dict[Node, Tuple[float, float]]
RestaurantData = Dict[Node, Dict[str, object]]

# Default center: Hanoi University of Science and Technology (HUST) area
DEFAULT_CENTER = (21.0055, 105.8432)
# Default download radius: 3000m for fast initial testing.
# Increase to 12000 (12km) and delete the old .pkl cache file to cover all 44 inner-city wards.
DEFAULT_DOWNLOAD_RADIUS_M = 3000

# Sample restaurant dataset around HUST for testing before restaurants.json is populated
DUMMY_RESTAURANTS = [
    {
        "name": "Bún Chả Tạ Quang Bửu",
        "address": "Ngõ 40 Tạ Quang Bửu, Bạch Mai, Hà Nội",
        "lat": 21.0041,
        "lng": 105.8475,
        "price": 35000.0,
        "rating": 4.5,
    },
    {
        "name": "Cơm Tấm Trần Đại Nghĩa",
        "address": "120 Trần Đại Nghĩa, Bạch Mai, Hà Nội",
        "lat": 21.0028,
        "lng": 105.8458,
        "price": 45000.0,
        "rating": 4.3,
    },
    {
        "name": "Phở Bò Lê Thanh Nghị",
        "address": "85 Lê Thanh Nghị, Bạch Mai, Hà Nội",
        "lat": 21.0022,
        "lng": 105.8489,
        "price": 50000.0,
        "rating": 4.7,
    },
    {
        "name": "Bánh Mì Chảo Bách Khoa",
        "address": "15 Tạ Quang Bửu, Bạch Mai, Hà Nội",
        "lat": 21.0068,
        "lng": 105.8460,
        "price": 30000.0,
        "rating": 4.1,
    },
    {
        "name": "Lẩu Nướng Đại Cồ Việt",
        "address": "52 Đại Cồ Việt, Hai Bà Trưng, Hà Nội",
        "lat": 21.0085,
        "lng": 105.8442,
        "price": 180000.0,
        "rating": 4.8,
    },
]

# In-memory KD-Tree cache to avoid rebuilding trees across queries
_KDTREE_CACHE: Dict[int, Tuple[List[Node], cKDTree]] = {}


def _get_kdtree(coordinates: Coordinates) -> Tuple[List[Node], cKDTree]:
    """Build or retrieve a cached cKDTree from the coordinates dictionary."""
    cache_key = id(coordinates)
    if cache_key not in _KDTREE_CACHE:
        node_ids = list(coordinates.keys())
        coords_list = [coordinates[nid] for nid in node_ids]
        _KDTREE_CACHE[cache_key] = (node_ids, cKDTree(coords_list))
    return _KDTREE_CACHE[cache_key]


def _convert_osmnx_to_dict(raw_graph: nx.MultiDiGraph) -> Tuple[Graph, Coordinates]:
    """Convert an OSMnx graph into an undirected adjacency list (weights in km) and (lat, lng) map."""
    undirected = raw_graph.to_undirected()

    # Keep only the largest connected component to avoid isolated road segments
    largest_cc = max(nx.connected_components(undirected), key=len)
    undirected = undirected.subgraph(largest_cc).copy()

    coordinates: Coordinates = {}
    for node_id, data in undirected.nodes(data=True):
        coordinates[node_id] = (float(data["y"]), float(data["x"]))

    # Collapse parallel edges between two nodes (keep the shortest edge) and convert meters to km
    best_edges: Dict[Node, Dict[Node, float]] = {nid: {} for nid in coordinates}
    for u, v, data in undirected.edges(data=True):
        if u == v:
            continue
        length_km = float(data.get("length", 0.0)) / 1000.0
        if length_km < 0:
            continue

        if v not in best_edges[u] or length_km < best_edges[u][v]:
            best_edges[u][v] = length_km
            best_edges[v][u] = length_km

    graph: Graph = {
        u: [(v, dist) for v, dist in neighbors.items()]
        for u, neighbors in best_edges.items()
    }
    return graph, coordinates


def _load_or_download_base_graph(
    graph_path: Path,
    center: Tuple[float, float] = DEFAULT_CENTER,
    radius_m: int = DEFAULT_DOWNLOAD_RADIUS_M,
) -> Tuple[Graph, Coordinates]:
    """Load the graph from .pkl/.graphml cache, or download it from OpenStreetMap if missing."""
    graph_path.parent.mkdir(parents=True, exist_ok=True)
    pickle_path = graph_path.with_suffix(".pkl")

    # 1. Prefer loading from .pkl cache (~0.3s startup)
    if pickle_path.exists():
        with open(pickle_path, "rb") as f:
            data = pickle.load(f)
        return data["graph"], data["coordinates"]

    # 2. If .graphml exists, parse it and generate the .pkl cache
    if graph_path.exists():
        print(f"Converting {graph_path.name} to .pkl cache...")
        raw_graph = ox.load_graphml(graph_path)
    else:
        print(
            f"Map data not found. Downloading walkable road network within {radius_m}m "
            f"around {center} from OpenStreetMap..."
        )
        raw_graph = ox.graph_from_point(center, dist=radius_m, network_type="walk")
        ox.save_graphml(raw_graph, graph_path)

    graph, coordinates = _convert_osmnx_to_dict(raw_graph)
    with open(pickle_path, "wb") as f:
        pickle.dump({"graph": graph, "coordinates": coordinates}, f)

    return graph, coordinates


def find_nearest_node(
    coordinates: Coordinates,
    target_coord: Tuple[float, float],
) -> Node:
    """Find the graph node ID closest to the given (lat, lng) coordinate."""
    if not coordinates:
        raise ValueError("Coordinates dictionary is empty.")
    node_ids, tree = _get_kdtree(coordinates)
    _, idx = tree.query(target_coord)
    return node_ids[int(idx)]


def load_map_data(
    graph_path: Path,
    restaurants_path: Path,
) -> Tuple[Graph, Coordinates, RestaurantData]:
    """
    Load the pedestrian road graph, node coordinates, and snap restaurants to their nearest nodes.
    Falls back to built-in sample restaurants if restaurants.json is not found.
    """
    graph, coordinates = _load_or_download_base_graph(graph_path)

    if restaurants_path.exists():
        with open(restaurants_path, "r", encoding="utf-8") as f:
            raw_restaurants = json.load(f)
    else:
        print(
            f"[Notice] {restaurants_path.name} not found. "
            "Using 5 sample restaurants around HUST for testing."
        )
        raw_restaurants = DUMMY_RESTAURANTS

    restaurant_info: RestaurantData = {}
    for item in raw_restaurants:
        lat = float(item["lat"])
        lng = float(item["lng"])
        node_id = find_nearest_node(coordinates, (lat, lng))

        entry = {
            "name": str(item.get("name", f"Restaurant #{node_id}")),
            "address": str(item.get("address", "Hanoi")),
            "price": float(item["price"]),
            "rating": float(item["rating"]),
            "lat": lat,
            "lng": lng,
        }

        # If multiple restaurants snap to the same intersection, keep the higher-rated one
        if node_id not in restaurant_info or entry["rating"] > restaurant_info[node_id]["rating"]:
            restaurant_info[node_id] = entry

    return graph, coordinates, restaurant_info


def extract_subgraph(
    graph: Graph,
    coordinates: Coordinates,
    restaurant_info: RestaurantData,
    center_coord: Tuple[float, float],
    max_distance_km: float,
    margin_km: float = 0.5,
) -> Tuple[Graph, Coordinates, RestaurantData]:
    """
    Extract a local subgraph within (max_distance_km + margin_km) around center_coord
    to accelerate search algorithms (especially IDA*) on large city-wide graphs.
    """
    radius_km = max_distance_km + margin_km
    # Approximate conversion from km to degrees (1 degree latitude ~ 111.32 km)
    radius_deg = radius_km / 111.0

    node_ids, tree = _get_kdtree(coordinates)
    indices = tree.query_ball_point(center_coord, r=radius_deg)
    sub_node_set = {node_ids[i] for i in indices}

    sub_coordinates: Coordinates = {nid: coordinates[nid] for nid in sub_node_set}
    sub_graph: Graph = {
        u: [(v, dist) for v, dist in graph[u] if v in sub_node_set]
        for u in sub_node_set
    }
    sub_restaurants: RestaurantData = {
        nid: info for nid, info in restaurant_info.items() if nid in sub_node_set
    }
    return sub_graph, sub_coordinates, sub_restaurants