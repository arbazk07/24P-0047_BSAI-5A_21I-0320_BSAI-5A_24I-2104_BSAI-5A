# LIFELINE Relief-Command Engine

LIFELINE is a reproducible relief-planning command engine built on the Phase 1, 50-case workbook. Phase 2 validates that workbook, loads it into an application model, produces relief decisions, records decision warnings, and evaluates the selected algorithms.

## Setup

Python 3.10+ is required. The project uses only `openpyxl` and `pytest`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run

```powershell
python -m validator.validate
python -m src.campaign --workbook data/cases.xlsx --output results
python -m src.experiments
python -m pytest -q
python package_phase2.py
```

The campaign command validates the input first. It writes a full machine-readable result at `results/campaign_results.json`, a summary, and one JSON sample for each of S, M, L, and X. The experiment command overwrites `results/results.csv`, `results/comparison.md`, and the SVG plots with fixed-case, repeated measurements.

## Decision modules

| Area | Primary algorithm | Baseline or fallback | Result |
|---|---|---|---|
| Cargo | 0/1 knapsack DP | value/weight greedy | selected crates maximizing value under capacity |
| Roads | Dijkstra | BFS by road count | fastest and fewest-road routes through each closure wave |
| Windows | weighted interval DP | earliest-finish greedy | highest-value and highest-count compatible windows |
| Alarms | max-heap | linear scan | deterministic priority dispatch order |
| Radio | KMP and Levenshtein DP | declared workbook count | overlapping occurrences and report-distance check |
| Cable | Kruskal | Prim | minimum cable spanning tree or forest |
| Pipeline and drums | matrix-chain DP, rod-cutting DP | small reference tests | minimum multiplication work and maximum drum revenue |
| Tours, cover, safety, rations | Held-Karp/exact cover/DPLL/subset-sum DP | nearest-neighbor, greedy cover, descending-value ration greedy | feasible decisions, with optimality when certified |
| Serials | sort-and-scan closest pair | all-pairs reference | closest numeric serial pair; grade-school/Karatsuba support multiplication experiments |

## Recommendation

Use exact dynamic programming/search for Tier S inputs when an optimum is operationally valuable. For larger tours and sensor covers, use the deterministic nearest-neighbor and max-degree greedy outputs as recommendations, clearly marked as heuristic. Dijkstra should drive travel-time routing; BFS is retained only to demonstrate why minimizing road count can cost more. Treat every engine warning as command-review input: it identifies unreachable targets, heuristic results, or a baseline quality gap.

## Known limitations

- Travel times and cable costs are static; the engine does not forecast demand, weather, or road repair time.
- Held-Karp and exact vertex cover are intentionally limited to small cases. Larger results are feasible heuristics, not proofs of optimality.
- DPLL returns one satisfying safety assignment and does not optimize secondary safety preferences.
- Serial processing assumes numeric closeness is the intended operational comparison because the supplied Phase 1 data only defines serial IDs.
- Runtime measurements are local Python measurements and should be reproduced on the marking machine if hardware comparisons matter.

## Tests, validation, and reproducibility

`tests/` holds unit, integration, reference, and fault-injection tests. `validator/tests/invalid_cases` contains deliberately corrupted workbooks that must be rejected. Generation and exports use the fixed group seed 19. The Phase 1 workbook remains deterministic; the Phase 2 campaign and experiments use fixed case selection and repeat counts.

## Sources

- E. W. Dijkstra, “A note on two problems in connexion with graphs,” *Numerische Mathematik*, 1959. https://doi.org/10.1007/BF01386390
- J. B. Kruskal, “On the shortest spanning subtree of a graph and the traveling salesman problem,” *Proceedings of the AMS*, 1956.
- D. Knuth, J. Morris, and V. Pratt, “Fast Pattern Matching in Strings,” *SIAM Journal on Computing*, 1977. https://doi.org/10.1137/0206024
- M. Held and R. M. Karp, “A Dynamic Programming Approach to Sequencing Problems,” 1962. https://doi.org/10.1137/0110015

The repository link is recorded in [repository.txt](repository.txt). The final archive is created by `package_phase2.py`.
UI check marker.

