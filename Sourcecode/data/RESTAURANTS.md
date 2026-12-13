# Hanoi restaurant data

Use this historical dataset to compare route searches. It cannot establish whether a business is open today.

## Files

- `restaurants_hanoi.csv` contains 3,062 unique Foody listings across 23 source district labels. Of those, 2,305 are in restaurant categories and 757 are street food or snacks. The district names are those in the archive.
- `restaurants.json` contains 984 restaurant listings for the cached HUST walking map. The app on `origin/main` reads it automatically. Join on `foody_id` to find each restaurant’s original listing, price range, review count and status flags in the CSV.
- `../build_restaurants.py` regenerates the JSON for the current GraphML map.

## Source and interpretation

[Foody restaurant archive by nthne](https://github.com/nthne/Food-Detective---Personalized-Restaurant-Recommendation/blob/0eaa84a2d28c02421e1fe772a2f6b8e6e92a01c0/data/raw_data/restaurants.jsonl) at the repository revision dated 26 May 2026. Extracted on 13 December 2026. The collection date of each listing is unknown. This is a third-party snapshot. The repository does not identify a redistribution license. Check permission before publishing the data.

The source marks 3,034 of the 3,062 CSV listings and 973 of the 984 JSON entries with `IsInactive=True`. It sets `IsActive=False` even on the remaining records. The meaning of these flags is unclear. They are preserved in the CSV and no listing is certified as currently operating.

The filter starts with 7,562 records. It keeps Hanoi food venues with a name, address, plausible coordinates, nonzero ordered price bounds, a score in (0, 10] and at least one review. It excludes deleted records, online shops, names containing “online”, cafés, bars and other unrelated categories. It keeps one row per Foody ID and per case-insensitive name, street address and district. A chain may have multiple branches.

- `price` is the midpoint of `price_min` and `price_max` in VND. It is a budget estimate, not an observed average bill per person.
- `rating` equals `rating_10 / 2` with no rounding before filtering. It represents Foody scores, not Google reviews.
- `lat` and `lng` are original coordinates in decimal degrees. The app input excludes the mixed street food and snack category and requires a node within approximately 100 m on the largest connected component. This limits false matches along the map boundary. A short straight-line gap does not guarantee a walkable entrance.

## Rebuild

From the repository root with Python 3.10+, NetworkX and SciPy installed, run the following after changing the walking map. Keep the app’s GraphML and pickle caches in sync, since the app prefers the pickle and the builder reads GraphML.

```powershell
python Sourcecode/build_restaurants.py
```

This replaces only `restaurants.json`. To re-download the same pinned 47 MB source from GitHub and replace both data files, use `python Sourcecode/build_restaurants.py --download`. This verifies the Git blob ID. It does not refresh business status. For Supabase, the UTF-8 CSV has a header row and unique integer `foody_id` values. Use double precision for coordinates and scores.

## Routing checks

Tested with local `origin/main` at `d627fbc` and the existing 26,950-node HUST map. The loader keeps the highest-rated restaurant per node, leaving 849 destinations. It does this before applying budget constraints, so cheaper alternatives at the same node may disappear. Distances end at the matched node.

| Start | Budget (VND) | Minimum rating | Limit | Observed result |
| --- | ---: | ---: | ---: | --- |
| HUST (21.0055, 105.8432) | 100,000 | 3.0 | 0.5 km | UCS, A* and IDA* all reached Mì Cay Seoul – Trần Đại Nghĩa in 310 m. |
| HUST (21.0055, 105.8432) | 50,000 | 4.0 | 1.5 km | UCS and A* reached Cơm Chay Thiện Tâm – Tạ Quang Bửu in 698 m. IDA* hit its 5-second limit. |
