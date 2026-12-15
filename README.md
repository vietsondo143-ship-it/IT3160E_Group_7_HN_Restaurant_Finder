# Hanoi Restaurant Finder

IT3160E · Introduction to AI · Group 7

Find the closest restaurant within a walking distance, budget and minimum
rating near Hanoi University of Science and Technology (HUST). Compare three
search algorithms on the same pedestrian network and view the route in a browser.

[Project report](report/IT3160E%20Final%20Project%20Report.pdf) ·
[PowerPoint](Presentation/IT3160E-Group7-Presentation-Final.pptx) ·
[Slides (PDF)](Presentation/IT3160E-Group7-Presentation-Final.pdf) ·
[Video demo](Presentation/IT3160E-Group7-Demo-Final.mp4)

## Quick start

Make sure `python` and `pip` are on your PATH and use the same Python installation.
Start in the repository root.

```powershell
cd Sourcecode
pip install -r requirements.txt
python main.py
```

For later runs, use `python main.py` from `Sourcecode`. Reinstall the packages
only if the requirements or your Python installation change.

If there is no local map, the app downloads the OpenStreetMap walking network
around HUST (3 km download distance). Later runs reuse the local map.
The interactive map still needs internet access for web assets and tiles.

### Use the report snapshot

For the same graph as the report, extract the bundled map **before** starting
the app in a fresh clone. From the project root in PowerShell run

```powershell
Expand-Archive -LiteralPath Sourcecode/data/hanoi_walk.graphml.zip -DestinationPath Sourcecode/data
```

Skip extraction in the submission ZIP, which already contains the GraphML.
An existing pickle takes priority over GraphML. For a different snapshot use
a fresh folder to avoid mixing caches. The map is © OpenStreetMap contributors,
available under the [Open Database License](https://www.openstreetmap.org/copyright).

See the [experiment guide](report/experiments/README.md) for version pins,
file hashes, run order and the ALT landmark comparison. The interactive app
uses the full Haversine scan. Alternative estimates are confined to the experiments.

### Try a search

Press Enter at the first five prompts to use the example below. Enter **4**
at the last prompt to compare all three algorithms.

| Input | Example | Unit |
|---|---:|---|
| Latitude | 21.0055 | degrees |
| Longitude | 105.8432 | degrees |
| Maximum budget | 50000 | VND per person |
| Minimum rating | 4.0 | out of 5 |
| Maximum walking distance | 1.5 | km |

| Choice | Algorithm | Search strategy |
|---|---|---|
| 1 (default) | A* | Prioritize distance traveled plus a straight-line estimate to the nearest goal |
| 2 | Uniform Cost Search (UCS) | Expand the lowest accumulated cost first |
| 3 | IDA* | Repeat depth-first search with increasing cost bounds and a 5-second timeout |
| 4 | Compare all | Print each result and display the first successful route |

For a successful search, the terminal shows the restaurant, address, estimated
price, rating, walking distance, road node count and search time. The browser
opens `Sourcecode/route_map.html` through a local server. Keep the terminal
open while viewing the map. Press Enter to stop the server.

### Reading the map

The green marker is the start and the red marker is the restaurant. The blue
line connects road nodes. Dashed lines estimate the walk between each endpoint
and the road network. Both dashed segments count toward the distance limit.
Straight segments can miss bends in streets or cross obstacles.

## Tests and benchmarks

Run all test and benchmark commands from the repository root. If you are
still in `Sourcecode`, run `cd ..` first. The following commands work offline
with the Python standard library and the included data.

```sh
python -m unittest discover -v
python -m tests.benchmark
```

The default benchmark checks six synthetic cases and a simulated street grid
using Hanoi listings. For example, all three algorithms return **486 m** on
`HUST-grid` with the included data. This is a simulated distance.

### Benchmark the local OpenStreetMap network

After the app has loaded the HUST map once, run

```sh
python -m tests.benchmark --real
```

This uses the same map loader, local road selection, restaurant filters and
access distances as the app. It reads `Sourcecode/data/hanoi_walk.pkl` or
`hanoi_walk.graphml` and exits with instructions if neither is available.
No browser opens. All cases start at the HUST coordinates above.

| Case | Budget (VND) | Min rating | Limit (km) |
|---|---:|---:|---:|
| default | 50,000 | 4.0 | 1.5 |
| low-budget | 30,000 | 3.5 | 2.0 |
| high-rating | 100,000 | 4.5 | 3.0 |
| large-area | 200,000 | 3.0 | 4.0 |
| strict | 20,000 | 4.8 | 1.0 |

The distance limit does not extend map coverage. Use the same map snapshot
and machine when comparing runs. A* and IDA* must agree with UCS on status
and distance for completed searches. Equal-cost routes may differ.

- **Median (ms)** measures search only, excluding map loading, filtering and
  rendering. The default benchmark times 10 runs, and `--real` times 3.
- **Expanded** counts visits that inspect outgoing edges, including revisits,
  in a separate run. **Distance (m)** is rounded for display.
- **NO_ELIGIBLE** skips search because no local restaurant passed the filters.
  **NO_PATH** means no eligible destination was reachable within the limit.
- **TIMEOUT** and **DEPTH_LIMIT** are inconclusive. The real benchmark skips
  the remaining trials for that algorithm and case, then continues.

## Data and scope

The app uses 984 historical Foody listings from the
[Hanoi restaurant dataset](Sourcecode/data/RESTAURANTS.md). Prices are
midpoints of listed ranges. Ratings are converted from 10 to 5. Current
opening status is unknown. The search covers the local HUST map only.

When several restaurants share a road node, the app applies the budget and
rating filters first. It then prefers the shortest access distance, breaking
ties by higher rating and then lower price.

## Repository guide

| Path | Contents |
|---|---|
| [Sourcecode/main.py](Sourcecode/main.py) | Interactive search and local map server |
| [Sourcecode/algorithms](Sourcecode/algorithms) | Search algorithms, restaurant selection and routing |
| [Sourcecode/map_service](Sourcecode/map_service) | Map loading, local graph extraction and visualization |
| [Sourcecode/data](Sourcecode/data) | Restaurant listings, source catalog and data notes |
| [Sourcecode/build_restaurants.py](Sourcecode/build_restaurants.py) | Rebuild listings for a changed map |
| [tests](tests) | Unit tests and benchmarks |
| [report](report) | Project report and problem formulation |
| [report/experiments](report/experiments/README.md) | Experiment scripts, recorded results and instructions for using the bundled map |
| [Presentation](Presentation) | PowerPoint with embedded demo, PDF slides and standalone MP4 |
