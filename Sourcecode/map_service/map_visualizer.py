"""Render the walking route to the target restaurant on an interactive Folium map (HTML)."""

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
    """Draw the walking route and restaurant details onto an HTML map file."""
    if not path:
        raise ValueError("Path is empty; cannot render route map.")

    route_coords = [coordinates[node] for node in path[1:-1]]
    goal_coord = coordinates[goal_node]

    # Center the map between the starting location and the target restaurant
    center_lat = (start_coord[0] + goal_coord[0]) / 2.0
    center_lng = (start_coord[1] + goal_coord[1]) / 2.0

    m = folium.Map(
        location=[center_lat, center_lng],
        zoom_start=16,
        tiles="OpenStreetMap",
    )

    for endpoints in ([start_coord, route_coords[0]], [route_coords[-1], goal_coord]):
        folium.PolyLine(
            locations=endpoints,
            color="#6c757d",
            weight=3,
            dash_array="5, 8",
            tooltip="Estimated access distance"
        ).add_to(m)
    if len(route_coords) > 1:
        folium.PolyLine(
            locations=route_coords,
            color="#0d6efd",
            weight=5,
            opacity=0.85,
            tooltip=f"Estimated distance ({total_distance_km:.3f} km)"
        ).add_to(m)

    # 3. Starting location marker
    folium.Marker(
        location=start_coord,
        tooltip="Your Starting Location",
        popup=folium.Popup(
            f"<b>Starting Location</b><br>Coordinates: {start_coord[0]:.5f}, {start_coord[1]:.5f}",
            max_width=250,
        ),
        icon=folium.Icon(color="green", icon="user", prefix="fa"),
    ).add_to(m)

    # 4. Destination restaurant marker with detailed info popup
    name = restaurant_info.get("name", f"Restaurant #{goal_node}")
    address = restaurant_info.get("address", "Hanoi")
    price = float(restaurant_info.get("price", 0))
    rating = float(restaurant_info.get("rating", 0))

    popup_html = f"""
    <div style="font-family: Arial, sans-serif; min-width: 220px;">
        <h4 style="margin: 0 0 6px 0; color: #d63384;">{name}</h4>
        <p style="margin: 2px 0;"><b>Address:</b> {address}</p>
        <p style="margin: 2px 0;"><b>Average Price:</b> {price:,.0f} VND</p>
        <p style="margin: 2px 0;"><b>Rating:</b> {rating:.1f} / 5.0 ⭐</p>
        <hr style="margin: 6px 0;">
        <p style="margin: 2px 0;"><b>Walking Distance:</b> {total_distance_km:.3f} km ({total_distance_km * 1000:.0f} m)</p>
        <p style="margin: 2px 0;"><b>Algorithm:</b> {algorithm_name}</p>
    </div>
    """

    folium.Marker(
        location=goal_coord,
        tooltip=f"{name} ({total_distance_km:.2f} km)",
        popup=folium.Popup(popup_html, max_width=320),
        icon=folium.Icon(color="red", icon="utensils", prefix="fa"),
    ).add_to(m)

    # Automatically fit the map viewport to cover the entire route
    all_points = [start_coord] + route_coords + [goal_coord]
    m.fit_bounds(all_points, padding=(30, 30))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    m.save(str(output_path))