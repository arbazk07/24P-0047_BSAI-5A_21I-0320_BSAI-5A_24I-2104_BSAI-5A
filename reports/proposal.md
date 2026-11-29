# LIFELINE Algorithm Selection Proposal

## Page 1: Algorithm modules

| Module | Problem, inputs, outputs, objective and variables | Candidates and complexity | Primary / baseline | Assumptions and failure cases |
|---|---|---|---|---|
| A. Cargo | 0/1 crate weights/values and capacity; choose binary crate variables to maximize value. | Knapsack DP O(nW); exhaustive O(2^n); value/kg greedy O(n log n). | 0/1 DP / value/kg greedy. | DP is pseudo-polynomial in capacity; greedy is not exact and is challenged by 19-47. |
| B. Roads | Weighted undirected graph, source and targets; return minimum travel-time paths and reachable status. | Dijkstra O((V+E)logV); BFS O(V+E) for hop count; Bellman-Ford O(VE). | Dijkstra / BFS fewest-road route. | Nonnegative travel times; closures may disconnect targets. BFS optimizes hops, not time. |
| C. Windows | Service intervals and values; choose compatible intervals to maximize count or value. | Greedy interval scheduling O(n log n); weighted interval DP O(n log n). | Weighted interval DP / earliest-finish greedy. | Compatibility uses finish <= next start. Greedy does not maximize value. |
| D. Alarms | Alarm tick/priority stream; repeatedly emit the highest-priority available alarm. | Max-heap O(log n) per update; linear scan O(n) per selection. | Max-heap / scan. | Tie-breaking must be deterministic; a heap does not resolve equal-priority policy. |
| E. Radio | Text parts, patterns and two reports; count overlapping matches and compare reports within an edit bound. | KMP O(n+m) per pattern; naive O(nm); edit-distance DP O(ab). | KMP plus edit-distance DP / naive matching. | Match across part boundaries by joining parts; full edit DP costs memory O(ab). |
| F. Cable | Weighted graph; connect required locations with minimum total cable. | Kruskal O(E log E); Prim O(E log V) with a heap. | Kruskal / Prim. | Requires an undirected graph; disconnected graphs yield a forest, not a spanning tree. |
| G. Pipeline/drums | Matrix dimensions and rod prices; minimize multiplication cost and maximize cut revenue. | Matrix-chain DP O(n^3); rod-cutting DP O(L^2); exhaustive partitions exponential. | Both dynamic programs / recursive enumeration on small inputs. | Matrix dimensions must align; rod model assumes integer cuts and no additional cutting cost. |
| H. Tours, cover, safety | Site coordinates, sensor graph, 3-SAT clauses; minimize tour length/cover size and find a satisfying assignment. | Held-Karp O(n^2 2^n), nearest neighbor O(n^2); vertex-cover subset search O(2^V E), greedy O(E); DPLL exponential worst case. | Exact small-instance DP/search, then nearest-neighbor or greedy baselines. | Heuristics do not certify optimality. Large L/X tours need approximation or local search; this is an explicit Phase 2 decision. |
| I. Serials | Eight-digit crate serials; order/compare numbers or find closest pair under the assignment's metric. | Sort-and-scan O(n log n); all-pairs O(n^2); grade-school multiplication O(d^2). | Sort-and-scan / all-pairs baseline. | The current Phase 1 workbook stores serials but the assignment must specify whether the task is closest pair, multiplication, or another operation before implementing module I. |

## Page 2: Work division

| Member (roll number, section) | Iteration 1 contribution recorded in project | Proposed Iteration 2 responsibility |
|---|---|---|
| Arbaz Khan (24P-0047), BSAI-5A | Repository history records the group’s project setup, deterministic seeds, generator modules, tests and integration. Individual allocation is not recorded. | Integrate algorithm modules, reproducibility, final benchmarking and submission coordination. |
| Izen Ali (21I-0320), BSAI-5A | Repository history records the group’s completed generator and test suite; it does not attribute individual files or tasks. | Cargo, routing, scheduling and alarm implementations with test cases and complexity measurements. |
| Umar Jamil (24I-2104), BSAI-5A | Repository history records the group’s completed generator and test suite; it does not attribute individual files or tasks. | Tour, cable, pipeline/drum, safety and ration algorithms with baselines and result analysis. |

Iteration 1 commits are all attributed to the same GitHub account, so the project cannot support a truthful person-by-person contribution split. Confirm and replace these team-level summaries with each member’s actual work before submission. Iteration 2 responsibilities above are proposals. The exact definition of serial-number module I and the accepted approach for large L/X tours require instructor clarification.

