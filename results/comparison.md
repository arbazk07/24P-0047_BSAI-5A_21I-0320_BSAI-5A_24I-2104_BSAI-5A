# Phase 2 Experiment Comparison

Fixed representative cases: 19-00 (S), 19-20 (M), 19-40 (L), and 19-46 (X). Each algorithm was measured three times with `perf_counter_ns` and `tracemalloc`; the CSV retains every run.

| Tier | Median per-measurement runtime (ms) |
|---|---:|
| S | 0.086900 |
| M | 0.657650 |
| L | 11.200600 |
| X | 11.414200 |

Exact dynamic programs are used where their state space is practical. Tour and cover rows explicitly label heuristic results on larger cases; their objectives are feasible outcomes, not optimality certificates.

