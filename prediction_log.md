# Phase 2 Prediction Log

Predictions were recorded before the benchmark command was run. The run used fixed representative cases 19-00 (S), 19-20 (M), 19-40 (L), and 19-46 (X), three repetitions each, `perf_counter_ns` for elapsed time, and `tracemalloc` for peak Python allocation.

| Prediction | Actual observation | Status |
|---|---|---|
| Runtime and peak allocation will rise with tier size. | Median measured runtime increased from 0.086900 ms (S) to 11.200600 ms (L) and 11.414200 ms (X) per algorithm measurement. | Supported |
| Knapsack DP will equal or beat value/weight greedy. | DP matched or exceeded the greedy objective. The deliberate counterexample cases are reported as cargo-quality warnings. | Supported |
| Dijkstra may differ from fewest-road BFS on the planted routing traps. | The campaign emitted fewest-road cost warnings where a lower-time route exists. | Supported |
| KMP counts will agree with the validated workbook pattern counts. | No count-mismatch warnings were emitted for the validated workbook. | Supported |
| Exact Held-Karp and exact cover will be suitable only for small cases. | S cases use exact methods; M/L/X use nearest-neighbor or max-degree greedy under the configured thresholds and are marked as heuristic. | Supported |
| Landslide closures will create an operationally unreachable target. | Closure-wave routing reports unreachable target warnings for Landslide Corridor cases. | Supported |
| Exact subset-sum will find the planted ration target. | The solver found a feasible exact selection for the validated campaign. | Supported |

Detailed raw measurements are in `results/results.csv`; aggregate observations are in `results/comparison.md`.

