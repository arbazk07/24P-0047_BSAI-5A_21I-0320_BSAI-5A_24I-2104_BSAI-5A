# LIFELINE Phase 2 Final Report

## Overview

Phase 2 turns the validated Phase 1 workbook into a relief-command engine. The system reads only validated workbook data, selects decisions for all 50 cases, preserves infeasible outcomes as warnings, and exports reproducible campaign and benchmark evidence. The core entry point is `python -m src.campaign`.

## Architecture and validation

`src.data_loader` maps each of the 20 worksheets into one case dictionary. `src.validation` calls the independent Phase 1 validator before the campaign starts. `src.campaign` coordinates cargo, roads, scheduling, alarms, radio, cable, pipeline/drums, tours/covers/safety/rations, and serials. It returns JSON-safe records so decisions can be inspected without rerunning the engine.

The coordinator processes every closure wave cumulatively. It records unreachable relief targets instead of rerouting through closed roads. It also records when the fewest-road route costs more than the shortest-time route, when a greedy baseline loses value, and when an output is heuristic rather than certified optimal.

## Algorithms and selection

Cargo uses 0/1 knapsack DP, with value-per-weight greedy as a comparison. Dijkstra returns travel-time-optimal routes on the nonnegative road network; BFS is retained for road-count comparison. Weighted interval scheduling maximizes value or count, while earliest-finish greedy is the count-oriented baseline. Alarm dispatch uses a max-heap with deterministic alarm-ID tie breaking.

Radio processing uses KMP for overlapping matches and a row-memory Levenshtein DP for report distance. Kruskal and Prim compute the cable minimum spanning tree/forest independently. Matrix-chain DP and rod-cutting DP solve pipeline ordering and drum revenue. Held-Karp and vertex-cover enumeration are used only on small cases; nearest-neighbor and max-degree greedy are used above configured limits. DPLL finds a safety assignment, and subset-sum DP finds an exact ration selection. Serial processing uses sorted nearest-neighbor comparison, with all-pairs reference tests.

These choices follow the original algorithm sources: Dijkstra’s shortest-path method [Dijkstra, 1959](https://doi.org/10.1007/BF01386390), Kruskal’s spanning-tree method [Kruskal, 1956](https://www.ams.org/journals/proc/1956-007-01/S0002-9939-1956-0078686-7/), KMP string matching [Knuth, Morris, and Pratt, 1977](https://doi.org/10.1137/0206024), and Held-Karp dynamic programming [Held and Karp, 1962](https://doi.org/10.1137/0110015).

## Verification

Unit tests compare primary algorithms with small reference implementations: exhaustive knapsack reasoning, all-pairs serials, naive matrix-chain and rod-cutting, Prim versus Kruskal, and naive KMP checks. Integration tests load all 50 cases, verify Tier S results against exported claims, execute every module, and confirm deterministic results aside from timing. Fault-injection tests pass corrupted workbooks to the validator and inject an invalid cargo weight into an in-memory case; both are rejected.

Run the full suite with `python -m pytest -q`.

## Experiment method and results

The benchmark uses fixed cases 19-00, 19-20, 19-40, and 19-46 to represent S/M/L/X. Each selected algorithm runs three times. `perf_counter_ns` measures elapsed time; `tracemalloc` captures peak Python allocation. Individual observations are retained in `results/results.csv`, including the algorithm, tier, run number, objective, baseline objective, exactness label, elapsed milliseconds, and peak KiB.

Measured median per-measurement runtime was 0.086900 ms for S, 0.657650 ms for M, 11.200600 ms for L, and 11.414200 ms for X. The increase follows the intended scale-up in data sizes. Results are shown in `results/runtime_by_tier.svg`; baseline objective comparisons are shown in `results/baseline_gaps.svg`.

## Recommendations and limits

Use exact outputs for Tier S when response time permits and an optimum is important. Use Dijkstra rather than road-count BFS for operational routing. For L/X tours and cover decisions, use the reported heuristic output as a feasible recommendation and review it before deployment. The dataset has static travel times and no uncertainty model; the engine does not replace live field command judgement.

## Reproducibility

Install `requirements.txt`, then run the validator, campaign, experiments, tests, and `package_phase2.py` in the README order. All generated outputs come from the repository’s fixed Phase 1 workbook and deterministic case ordering.

