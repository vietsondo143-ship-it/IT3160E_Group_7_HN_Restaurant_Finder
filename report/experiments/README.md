# Reproducing the report

Use a fresh extraction of the submission archive for exact comparisons. Run from the project root using CPython 3.11.9 on Windows. The measurements were taken on an Intel Core 7 240H. The application and tests correspond to commit `35293f8`. The archive includes the extra experiments and the original GraphML. A new OpenStreetMap download can change the edge count, the node sample and the routes. The routing code prefers an existing pickle. Start without one so it is built from the supplied GraphML.

In a fresh Git checkout, first extract the [map snapshot](../../Sourcecode/data/hanoi_walk.graphml.zip) as described in the root README. The submission archive already includes the extracted file. Only use the snapshot for comparisons after verifying both hashes below against audit.json.

```powershell
python -m pip install -r report/experiments/requirements.txt
Get-FileHash Sourcecode/data/hanoi_walk.graphml
Get-FileHash Sourcecode/data/restaurants.json
python -m unittest discover -v
python -m tests.benchmark
python -m tests.benchmark --real
python report/experiments/scripts/evaluate.py
python report/experiments/scripts/compare.py
python report/experiments/scripts/landmarks.py
python report/experiments/scripts/validate.py
python report/experiments/scripts/pareto.py
python report/experiments/scripts/trace_search.py
python report/experiments/scripts/memory.py
python report/experiments/scripts/sensitivity.py
python report/experiments/scripts/distance.py
python report/experiments/scripts/ablation.py
python report/experiments/scripts/robustness.py
```

Check the hashes against [audit.json](results/audit.json) before running. The map uses OpenStreetMap data dated 11 December 2026, converted by OSMnx 2.2.0. The pinned versions above are for loading and testing. Pickle bytes may vary. Keep Python assertions enabled. The scripts write to `results/rerun/` by default. Run landmarks before validate. Validation reads the newly generated origins.csv. The Pareto and price analyses use the submitted query list for comparability. Use [origins.csv](results/origins.csv) for the original 24 node IDs, coordinates, profiles and individual timings. Compare costs, statuses and expansion counts before comparing runtime. Timing, timeouts and peak allocations can vary with system load.

| Evidence | Interpretation |
|---|---|
| audit.json, results.csv | Enumeration, map checks, Tables 1, 2, 4 and 5. Base case is lake-demo. |
| greedy.csv, trace.csv, passes.csv | Greedy with FIFO ties, IDA* first visits and repeated expansions. The default trace fixes the expected map and runs without a timeout. |
| paired.csv | Table 3. Three warm-ups and 20 timed rounds in shuffled order include index construction. Haversine calls are counted separately. |
| origins.csv, independent.csv, summary.csv | Table 6. Eight methods on 72 queries. Full-graph Dijkstra uses the same snapping and access formula. Quartiles use inclusive interpolation. The paired expansion reduction is the median of 1 minus A* expansions divided by UCS expansions. |
| memory.csv | Section 4.6. One warm-up and five separate tracemalloc runs. The median excludes graph preparation and native allocations outside the tracer. |
| prices.csv | Section 2.3. Full-map Dijkstra at each original query, joined to archived bounds by Foody ID. Blank distances mean infeasible. Only the price policy changes. |
| sweep.csv, sweep_summary.csv | Section 6.6. Seed 3160, 50 road origins from sorted IDs. Keep the globally nearest retained restaurant and add nested random alternatives without replacement. Remove unselected terminal links. All methods see identical subsets. |
| distance.csv, distance_summary.csv | Same 50 origins, one goal each time. Compare the nearest by walking cost with one uniformly sampled destination at least 1.5 km away by air. Randomize case order. Distance and street geometry change together. |
| ablation.csv | Four feasible HUST cases. Each timed attempt has a five-second limit. Stop on interruption, otherwise take three timings and run separate expansion and peak allocation checks. Missing metrics indicate interruption. |
| landmarks.json | Section 6.7. Eight farthest-first landmarks, preprocessing time, storage and consistency checks. |
| pareto.csv, pareto_summary.csv | Tables 8 and 9, Figure 8. Each feasible listing appears once per query. The front flag marks nondominated listings and kept records the application’s junction rule. The summary includes queries without a route. |
| interval.csv | Section 6.8. Resample 24 origins with their profiles 5,000 times (seed 3160). Divide affected queries by feasible queries in each draw. |
| alt_sizes.csv, alt_sizes_summary.csv | Table 10. Five shuffled builds per size and paired searches with 4, 8 and 16 landmarks. |
| policy.csv | Table 11. Replay recorded medians on 71 feasible profiles and 100 single-goal cases. Use full-scan A* only for a single goal at least 1.5 km away by air. Selection overhead is excluded. |
| expansions.json | Figure 4. Adjacency edges, road coordinates, expanded vertices and paths on the default query. Counts include the virtual start, drawn separately. |

Table 6 compares UCS, A*, IDA* and five A* variants in the same shuffled rounds. The hybrid uses the maximum of the indexed Haversine and ALT bounds. Each query has three warm-ups and 20 timed calls per method. Timings include any per-query sorting and index construction. P95 uses inclusive interpolation over 71 successful query medians. R² describes a linear fit of those medians against expansions with an intercept. The consistency checks for ALT and the hybrid run separately on every query edge. Landmark construction is a one-time cost. Reported storage excludes Python containers.

The synthetic and HUST comparisons also use three warm-ups and 20 timed rounds. Greedy and the IDA* ablation are separate diagnostics. Only route costs, counts and completion outcomes from those diagnostics enter the report’s comparisons.

The robustness script reads the submitted pareto_summary.csv, origins.csv and distance.csv for the interval, query list and policy replay. It times the three landmark sizes afresh. Compare their times within this run. The policy is exploratory because its threshold follows the distant-goal sampling rule.

The two controlled A* experiments remove price and rating restrictions and use a nonbinding 100 km cap. These are diagnostics, separate from the 72 user profiles. Randomize method order each round, discard three warm-ups, then take the median of 20 searches per method. Each returned route is checked against UCS. The code times the search call, including goal checks and any index construction. Input preparation, map loading and rendering are excluded. Summary speedup is the median of per-origin UCS time divided by variant time. Values above one favour the variant. The 95% percentile intervals resample origins 5,000 times. They describe variation across these origins on one map. The two studies have separate timings. Machine load can affect both.

For IDA*, path and cache reject cycles on the current path and keep the smallest pending cutoff for each node. Cache adds a per-query heuristic table. Best uses the unmodified application, including best arrivals and corresponding cutoff management per pass. Ordered also sorts successors by step cost plus heuristic. Within-pass repeats count all re-expansions. Only the best-cost variants require each revisit to improve the arrival cost. See the trace and memory status columns before comparing instrumented runs.
