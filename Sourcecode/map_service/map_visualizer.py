"""Hiển thị lộ trình đi bộ tới nhà hàng lên bản đồ tương tác Folium (HTML)."""

from pathlib import Path
from typing import Dict, Hashable, List, Mapping, Tuple

import folium

Node = Hashable
Coordinates = Mapping[Node, Tuple[float, float]]


def render_route_map(
    coordinates: Coordinates,
    path: List[Node],
    start_coord: Tuple[float, float],
    goal_node: Node,
    restaurant_info: Dict[str, object],
    total_distance_km: float,
    output_path: Path,
    algorithm_name: str = "A* Search",
) -> None:
    """Vẽ tuyến đường đi bộ và thông tin nhà hàng ra file HTML."""
    if not path:
        raise ValueError("Đường đi (path) rỗng, không thể vẽ bản đồ.")

    route_coords = [coordinates[node] for node in path]
    goal_coord = coordinates[goal_node]

    # Tính tâm bản đồ giữa điểm xuất phát và nhà hàng đích
    center_lat = (start_coord[0] + goal_coord[0]) / 2.0
    center_lng = (start_coord[1] + goal_coord[1]) / 2.0

    m = folium.Map(
        location=[center_lat, center_lng],
        zoom_start=16,
        tiles="CartoDB positron",
    )

    # 1. Vẽ đường nét đứt từ vị trí thực tế của người dùng tới nút xuất phát trên đồ thị
    folium.PolyLine(
        locations=[start_coord, route_coords[0]],
        color="#6c757d",
        weight=3,
        dash_array="5, 8",
        tooltip="Khoảng cách tới nút đường gần nhất",
    ).add_to(m)

    # 2. Vẽ tuyến đường đi bộ chính
    folium.PolyLine(
        locations=route_coords,
        color="#0d6efd",
        weight=5,
        opacity=0.85,
        tooltip=f"Lộ trình đi bộ ({total_distance_km:.3f} km)",
    ).add_to(m)

    # 3. Marker điểm xuất phát
    folium.Marker(
        location=start_coord,
        tooltip="Điểm xuất phát của bạn",
        popup=folium.Popup(
            f"<b>Điểm xuất phát</b><br>Tọa độ: {start_coord[0]:.5f}, {start_coord[1]:.5f}",
            max_width=250,
        ),
        icon=folium.Icon(color="green", icon="user", prefix="fa"),
    ).add_to(m)

    # 4. Marker nhà hàng đích kèm bảng thông tin chi tiết
    name = restaurant_info.get("name", f"Nhà hàng #{goal_node}")
    address = restaurant_info.get("address", "Hà Nội")
    price = float(restaurant_info.get("price", 0))
    rating = float(restaurant_info.get("rating", 0))

    popup_html = f"""
    <div style="font-family: Arial, sans-serif; min-width: 220px;">
        <h4 style="margin: 0 0 6px 0; color: #d63384;">{name}</h4>
        <p style="margin: 2px 0;"><b>Địa chỉ:</b> {address}</p>
        <p style="margin: 2px 0;"><b>Giá trung bình:</b> {price:,.0f} VNĐ</p>
        <p style="margin: 2px 0;"><b>Đánh giá:</b> {rating:.1f} / 5.0 ⭐</p>
        <hr style="margin: 6px 0;">
        <p style="margin: 2px 0;"><b>Quãng đường:</b> {total_distance_km:.3f} km ({total_distance_km * 1000:.0f} m)</p>
        <p style="margin: 2px 0;"><b>Thuật toán:</b> {algorithm_name}</p>
    </div>
    """

    folium.Marker(
        location=goal_coord,
        tooltip=f"{name} ({total_distance_km:.2f} km)",
        popup=folium.Popup(popup_html, max_width=320),
        icon=folium.Icon(color="red", icon="utensils", prefix="fa"),
    ).add_to(m)

    # Tự động căn khung hình vừa khít toàn bộ lộ trình
    all_points = [start_coord] + route_coords
    m.fit_bounds(all_points, padding=(30, 30))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    m.save(str(output_path))