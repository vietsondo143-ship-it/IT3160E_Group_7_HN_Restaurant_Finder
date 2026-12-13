"""Rebuild the route dataset from the local CSV, or refresh both from the pinned archive."""
import argparse
import csv
import hashlib
import json
from math import cos, hypot, radians
from pathlib import Path
from urllib.request import urlopen

import networkx as nx
from scipy.spatial import cKDTree

DATA = Path(__file__).resolve().parent / "data"
CATALOG = DATA / "restaurants_hanoi.csv"
APP_FILE = DATA / "restaurants.json"
SOURCE = (
    "https://raw.githubusercontent.com/nthne/Food-Detective---Personalized-Restaurant-Recommendation/"
    "0eaa84a2d28c02421e1fe772a2f6b8e6e92a01c0/data/raw_data/restaurants.jsonl"
)
BLOB = "ade04f01c652b9a10df7171f6c6bbf794013d14e"
CATEGORIES = {"nha-hang", "quan-an", "an-chay", "buffet", "sang-trong",
              "quan-nhau", "Foodcourt", "an-vat-via-he"}
MAX_SNAP_M = 100


def download():
    with urlopen(SOURCE, timeout=90) as response:
        data = response.read()
    # Check the Git blob identifier before replacing a local dataset.
    header = f"blob {len(data)}\0".encode()
    if hashlib.sha1(header + data).hexdigest() != BLOB:
        raise ValueError("Unexpected source content. Check the archive revision.")
    return (json.loads(line) for line in data.splitlines() if line.strip())


def clean(records):
    seen_ids, seen_places = set(), set()
    for r in records:
        name, address = r["Name"].strip(), r["Address"].strip()
        category, rid = r["MainCategoryRewriteName"], r["RestaurantID"]
        lat, lng = r["Latitude"], r["Longtitude"]  # spelling in the archive
        lo, hi, score = r["PriceMin"], r["PriceMax"], r["AvgRating"]
        place = (name.casefold(), address.casefold(), r["District"])
        if (r["City"] != "Hà Nội" or r["IsDelete"] or category not in CATEGORIES
                or not name or not address or "online" in name.casefold()
                or not (20.5 <= lat <= 21.4 and 105.25 <= lng <= 106.1)
                or not (0 < lo <= hi and 0 < score <= 10 and r["TotalReview"] > 0)
                or rid in seen_ids or place in seen_places):
            continue
        seen_ids.add(rid)
        seen_places.add(place)
        yield dict(foody_id=rid, name=name, address=f"{address}, {r['District']}, Hà Nội",
                   district=r["District"], category=category, lat=lat, lng=lng,
                   price=(lo + hi) / 2, price_min=lo, price_max=hi,
                   rating=score / 2, rating_10=score, reviews=r["TotalReview"],
                   source_is_active=r["IsActive"], source_is_inactive=r["IsInactive"],
                   source_url="https://www.foody.vn/" + r["RestaurantUrl"])


def for_map(rows, graph_path):
    graph = nx.read_graphml(graph_path)
    nodes = max(nx.weakly_connected_components(graph), key=len)
    # Match map_loader.find_nearest_node, which queries unprojected (lat, lng).
    tree = cKDTree([(float(graph.nodes[n]["y"]), float(graph.nodes[n]["x"])) for n in nodes])
    for row in rows:
        # Foody groups many dessert and drink stands with street food.
        if row["category"] == "an-vat-via-he":
            continue
        lat, lng = float(row["lat"]), float(row["lng"])
        _, index = tree.query((lat, lng))
        y, x = tree.data[index]
        gap_m = 111195 * hypot(lat - y, (lng - x) * cos(radians(lat)))
        if gap_m <= MAX_SNAP_M:
            yield dict(name=row["name"], address=row["address"], lat=lat, lng=lng,
                       price=float(row["price"]), rating=float(row["rating"]),
                       foody_id=int(row["foody_id"]))


def build(records=None):
    if records is None:
        with CATALOG.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
    else:
        rows = list(clean(records))
    local = list(for_map(rows, DATA / "hanoi_walk.graphml"))
    if not local or len({r["foody_id"] for r in local}) != len(local):
        raise ValueError("No nearby restaurants or duplicate IDs. Check the map and input.")
    if records is not None:
        temp = CATALOG.with_suffix(".csv.tmp")
        with temp.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        temp.replace(CATALOG)
    temp = APP_FILE.with_suffix(".json.tmp")
    temp.write_text(json.dumps(local, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8", newline="\n")
    temp.replace(APP_FILE)
    print(f"{len(rows)} Hanoi listings, {len(local)} restaurants within {MAX_SNAP_M} m of the map.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Recreate the CSV from GitHub first")
    args = parser.parse_args()
    build(download() if args.download else None)
