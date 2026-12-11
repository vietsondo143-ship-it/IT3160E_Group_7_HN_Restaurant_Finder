"""Tải, lưu cache bản đồ đường đi bộ Hà Nội, ánh xạ nhà hàng và cắt đồ thị con."""

import json
import math
import pickle
from pathlib import Path
from typing import Dict, Hashable, List, Mapping, Optional, Sequence, Tuple

import networkx as nx
import osmnx as ox
from scipy.spatial import cKDTree

Node = Hashable
Graph = Dict[Node, List[Tuple[Node, float]]]
Coordinates = Dict[Node, Tuple[float, float]]
RestaurantData = Dict[Node, Dict[str, object]]

# Tâm mặc định: khu vực Bách Khoa / trung tâm Hà Nội
DEFAULT_CENTER = (21.0055, 105.8432)
# Bán kính tải mặc định 3000m để test nhanh (~10-20s tải lần đầu).
# Khi muốn phủ toàn bộ 44 phường nội thành, tăng lên 12000 (12km) và xóa file cache .pkl cũ.
DEFAULT_DOWNLOAD_RADIUS_M = 3000

# Dữ liệu nhà hàng giả lập quanh Bách Khoa để test map trước khi có restaurants.json thật
DUMMY_RESTAURANTS = [
    {
        "name": "Bún Chả Tạ Quang Bửu (Mẫu)",
        "address": "Ngõ 40 Tạ Quang Bửu, Bạch Mai, Hà Nội",
        "lat": 21.0041,
        "lng": 105.8475,
        "price": 35000.0,
        "rating": 4.5,
    },
    {
        "name": "Cơm Tấm Trần Đại Nghĩa (Mẫu)",
        "address": "120 Trần Đại Nghĩa, Bạch Mai, Hà Nội",
        "lat": 21.0028,
        "lng": 105.8458,
        "price": 45000.0,
        "rating": 4.3,
    },
    {
        "name": "Phở Bò Lê Thanh Nghị (Mẫu)",
        "address": "85 Lê Thanh Nghị, Bạch Mai, Hà Nội",
        "lat": 21.0022,
        "lng": 105.8489,
        "price": 50000.0,
        "rating": 4.7,
    },
    {
        "name": "Bánh Mì Chảo Bách Khoa (Mẫu)",
        "address": "15 Tạ Quang Bửu, Bạch Mai, Hà Nội",
        "lat": 21.0068,
        "lng": 105.8460,
        "price": 30000.0,
        "rating": 4.1,
    },
    {
        "name": "Lẩu Nướng Đại Cồ Việt (Mẫu)",
        "address": "52 Đại Cồ Việt, Hai Bà Trưng, Hà Nội",
        "lat": 21.0085,
        "lng": 105.8442,
        "price": 180000.0,
        "rating": 4.8,
    },
]

# Cache KD-Tree trong RAM để tránh dựng lại mỗi lần gọi find_nearest_node / extract_subgraph
_KDTREE_CACHE: Dict[int, Tuple[List[Node], cKDTree]] = {}


def _get_kdtree(coordinates: Coordinates) -> Tuple[List[Node], cKDTree]:
    """Dựng hoặc lấy lại cKDTree từ dictionary tọa độ."""
    cache_key = id(coordinates)
    if cache_key not in _KDTREE_CACHE:
        node_ids = list(coordinates.keys())
        coords_list = [coordinates[nid] for nid in node_ids]
        _KDTREE_CACHE[cache_key] = (node_ids, cKDTree(coords_list))
    return _KDTREE_CACHE[cache_key]


def _convert_osmnx_to_dict(raw_graph: nx.MultiDiGraph) -> Tuple[Graph, Coordinates]:
    """Chuyển đồ thị OSMnx sang đồ thị vô hướng chuẩn (trọng số km) và tọa độ (lat, lng)."""
    undirected = raw_graph.to_undirected()

    # Giữ lại thành phần liên thông lớn nhất để tránh các cụm đường bị cô lập
    largest_cc = max(nx.connected_components(undirected), key=len)
    undirected = undirected.subgraph(largest_cc).copy()

    coordinates: Coordinates = {}
    for node_id, data in undirected.nodes(data=True):
        coordinates[node_id] = (float(data["y"]), float(data["x"]))

    # Gộp các cạnh song song giữa 2 đỉnh (chỉ giữ cạnh ngắn nhất) và đổi mét -> km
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
    """Đọc đồ thị từ cache .pkl/.graphml; nếu chưa có thì tải mới từ OpenStreetMap."""
    graph_path.parent.mkdir(parents=True, exist_ok=True)
    pickle_path = graph_path.with_suffix(".pkl")

    # 1. Ưu tiên đọc file .pkl (nạp cực nhanh ~0.3s)
    if pickle_path.exists():
        with open(pickle_path, "rb") as f:
            data = pickle.load(f)
        return data["graph"], data["coordinates"]

    # 2. Nếu có sẵn file .graphml thì đọc rồi lưu cache .pkl
    if graph_path.exists():
        print(f"Đang chuyển đổi {graph_path.name} sang cache .pkl...")
        raw_graph = ox.load_graphml(graph_path)
    else:
        print(
            f"Chưa có dữ liệu bản đồ. Đang tải mạng lưới đường đi bộ bán kính {radius_m}m "
            f"quanh {center} từ OpenStreetMap..."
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
    """Tìm ID nút trên đồ thị gần nhất với tọa độ (lat, lng) cho trước."""
    if not coordinates:
        raise ValueError("Dictionary coordinates đang rỗng.")
    node_ids, tree = _get_kdtree(coordinates)
    _, idx = tree.query(target_coord)
    return node_ids[int(idx)]


def load_map_data(
    graph_path: Path,
    restaurants_path: Path,
) -> Tuple[Graph, Coordinates, RestaurantData]:
    """
    Nạp toàn bộ đồ thị đường đi bộ, tọa độ các nút và ánh xạ nhà hàng vào nút gần nhất.
    Nếu chưa có restaurants.json, tự động dùng dữ liệu mẫu để test.
    """
    graph, coordinates = _load_or_download_base_graph(graph_path)

    if restaurants_path.exists():
        with open(restaurants_path, "r", encoding="utf-8") as f:
            raw_restaurants = json.load(f)
    else:
        print(
            f"[Lưu ý] Chưa tìm thấy {restaurants_path.name}. "
            "Đang dùng 5 quán ăn mẫu quanh Bách Khoa để chạy thử."
        )
        raw_restaurants = DUMMY_RESTAURANTS

    restaurant_info: RestaurantData = {}
    for item in raw_restaurants:
        lat = float(item["lat"])
        lng = float(item["lng"])
        node_id = find_nearest_node(coordinates, (lat, lng))

        entry = {
            "name": str(item.get("name", f"Quán ăn #{node_id}")),
            "address": str(item.get("address", "Hà Nội")),
            "price": float(item["price"]),
            "rating": float(item["rating"]),
            "lat": lat,
            "lng": lng,
        }

        # Nếu 2 quán cùng gắn vào 1 ngã tư, ưu tiên giữ quán có rating cao hơn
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
    Cắt đồ thị con trong bán kính (max_distance_km + margin_km) quanh center_coord
    để tăng tốc tìm kiếm (đặc biệt hiệu quả cho IDA* trên bản đồ lớn).
    """
    radius_km = max_distance_km + margin_km
    # Quy đổi xấp xỉ km sang độ địa lý (1 độ vĩ tuyến ~ 111.32 km)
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