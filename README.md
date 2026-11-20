# LIFELINE relief-command engine (Group 19, BSAI-5A)

Members: Arbaz Khan (24P-0047), Izen Ali (21I-0320), Umar Jamil (24I-2104). Repository: see `repository.txt`.

LIFELINE reads the official master dataset, checks it, and answers the nine planning questions of the project statement (modules A to I). Each module has a primary algorithm and a baseline that runs on the same input. A coordinator plays the seven-day campaign of Section 7.4, and an experiment runner carries out the measurement protocol of Section 7.3. The final report is `report.pdf`.

## 1. Setup and dependencies

- Python 3.10 or newer (measured on Python 3.14.3, Windows 11).
- `pip install -r requirements.txt` installs the only two packages: `openpyxl` (reads the Iteration 1 workbook) and `pytest` (tests).
- `reports/build_report.py` and `reports/make_screenshots.py` print the report and the screenshots with a locally installed Microsoft Edge or Google Chrome in headless mode. They are not needed to run the engine.

## 2. Run command

```powershell
python run_all.py
```

This one command runs the project from the master dataset (`data/master_release_v1.zip`):

1. checks the release: the 20 SHA-256 checksums in its `CHECKSUMS.txt` and the exact header of every CSV;
2. plays the seven-day campaign on the seed-19 sample cases and writes `results/campaign/`;
3. runs every module, primary and baseline, on the same cases and writes `results/module_report.ndjson` and `results/sample_outputs/`;
4. runs the Section 7.3 experiments and writes `results/results.csv`, `results/fits.csv`, `results/comparison.md`, `results/environment.json` and `results/plots/*.svg` (about 20 minutes, most of it the brute-force safety runs, one of which is stopped at the 300 s limit);
5. runs the test suite.

`python run_all.py --skip-experiments` leaves out step 4. Single steps:

```powershell
python -m src.campaign --case-id 2-47 --output results/demo
python -m src.campaign --module-report --case-id 1-05 --output results/demo
python -m src.experiments
python -m pytest -q
```

## 3. Data, version and seeds

- Dataset: `master_release_v1` (LIFELINE master dataset, release v1, 2026-11-12), 3,622 cases from 75 groups, 20 CSV tables. SHA-256 of the archive: `5d514fd980f7c573c8d692b22196b209d8b4d3c685b59fe4f451ccd69aa85078`. Details in `data/MASTER_DATASET.md`.
- The ZIP is read in place and streamed one case at a time (`src/data_loader.py`). Three tables are larger than Excel's row limit, so the release is never converted.
- Group 19 is not in the release. With seed s = 19 the sample cases are the cases of each tier at positions s mod 7 = 5, 12, 19, ... in master order (Section 4.3): S `1-05`, M `1-25`, L `1-45`, and X `2-47`, `4-46`, `6-49`, `8-48` (one case of each trap: 46 dock-order, 47 best-looking crate, 48 shortest-looks-cheapest, 49 near-miss).
- Every pool and synthetic instance is fixed by seed 19. Experiment pools are consecutive cases of a tier starting at the sample case (`consecutive_cases` in `src/experiments.py`). The synthetic road networks for routing and cable use `random.Random(19 * 1000003 + V)`.
- The campaign is played on S `1-05`, M `1-25`, L `1-45` and the traps `2-47`, `4-46`, `6-49`, `8-48`.

## 4. Problem definitions

n = number of items in the input of a module, m = number of alarms or pattern length, V and E = locations and roads, W = truck capacity, T = ration target, L = drum length, d = digits.

| Module | Input | Output and objective |
|---|---|---|
| A cargo | n crates (weight, value after the day's multipliers), capacity W | a set of crates with total weight at most W and maximum value |
| B routing | V locations with penalties, E undirected roads with minutes, closed roads, source 0 | for each location the cheapest route, where the step u to v costs minutes(u, v) + penalty(v), or "no route"; the reachable set; a fewest-roads route (neighbours in ascending id) |
| C windows | n windows (start, finish, value) | a set of pairwise compatible windows (finish <= next start is compatible) of maximum value, and of maximum count |
| D alarms | m alarms (tick, priority), one released per tick | the release order by priority, then tick, then alarm_id |
| E radio | log of n symbols, a pattern of m symbols, two reports, symbol frequencies | all overlapping occurrences; minimum edit distance with an edit script; a prefix-free binary code of minimum total length |
| F cable | V locations, E roads with cable cost, closed roads | a minimum-cost set of open roads connecting every location reachable from HQ |
| G pipeline | n + 1 matrix dimensions; drum prices up to length L | the bracketing with fewest scalar multiplications; the cuts of a drum of length L with maximum price |
| H operations | sites; sensor graph and k; 3-SAT safety rules; ration items and target T | shortest closed Manhattan tour from site 0; at most k nodes touching every edge, or none; a satisfying assignment, or none; items summing exactly to T, or none |
| I serials and sites | sites as points; crate serials | the two sites at minimum squared Euclidean distance; the product of the two long numbers built from the serials (first half concatenated, second half concatenated) |

## 5. Algorithms

| Module | Primary (complexity) | Baseline (complexity) |
|---|---|---|
| A | 0/1 knapsack DP, O(nW) time, O(nW) bytes for reconstruction | value/weight greedy with exact fractions, O(n log n) |
| B | Dijkstra with our binary heap, O((V + E) log V) | BFS fewest roads, O(V + E) |
| C | weighted interval DP with binary search, O(n log n) | earliest-finish greedy, O(n log n) |
| D | binary heap, O(m log m) | linear scan of the waiting list, O(m^2) worst case; FIFO shown for reference |
| E | KMP, O(n + m); edit DP with full table and script, O(ab); Huffman, O(n + s log s) | naive scan, O(nm); two-row edit DP (distance only); fixed-length code |
| F | Kruskal with union-find, O(E log E) | Prim with our binary heap, O(E log V) |
| G | matrix-chain DP, O(n^3); rod-cutting DP, O(L^2) | plain recursion, exponential |
| H | Held-Karp, O(n^2 2^n), up to 12 sites, then nearest neighbour + 2-opt; bounded search tree with Buss kernel, O(2^k E); DPLL; subset-sum DP, O(nT) | nearest neighbour; max-degree greedy; brute force over 2^n assignments; descending-value greedy |
| I | closest pair by divide and conquer, O(n log n); Karatsuba, O(d^1.585) | all pairs, O(n^2); grade-school, O(d^2) |

All core algorithms, including the heap and the merge sort, are our own code in `src/decisions/`.

## 6. Operation counts

One family per module, as in Section 7.3. The `ops` value of every run is in `results/results.csv`.

| Module | Family | What `ops` counts |
|---|---|---|
| A | Selection and tabulation | DP: table cells computed. Greedy: merge-sort comparisons and moves plus items examined |
| B | Map exploration | nodes visited, edges examined, relaxations attempted and queue operations (heap comparisons and moves for Dijkstra, dequeues for BFS) |
| C | Selection and tabulation | sort comparisons and moves, binary-search probes, table cells computed |
| D | Queues | heap: key comparisons and moves (a swap counts 2). Scan: comparisons plus element shifts of the list |
| E | String matching | character comparisons, with KMP failure-table entries built counted as preprocessing; edit DP: table cells; Huffman: heap comparisons and moves plus symbols counted |
| F | Cable layout | Kruskal: edges examined, find steps and unions. Prim: edges examined and heap operations |
| G | Selection and tabulation | split points or cut options evaluated; for the recursion, calls |
| H | Hard problems | Held-Karp states, search-tree nodes, DPLL decisions and propagations, assignments tried, sums evaluated |
| I | Selection / arithmetic | distance evaluations (plus sort comparisons for divide and conquer); single-digit multiplications |

## 7. Library use

- `fractions.Fraction` (standard library) compares value/weight ratios exactly inside the greedy key, so no float rounding can change the order.
- `itertools.product` enumerates assignments in the brute-force safety baseline.
- `tracemalloc` and `time.perf_counter` measure memory and time in the experiments.
- `zipfile`, `csv` and `hashlib` read and check the release; `openpyxl` reads the Iteration 1 workbook.
- Python's built-in big integers are used only in tests, to check our Karatsuba and grade-school products. Verification code lives in `tests/reference.py`, separate from `src/`.

## 8. Changes after the proposal

| Module | Proposal | Final | Retained or changed, and why |
|---|---|---|---|
| A | knapsack DP / ratio greedy | same | retained; the greedy key now uses exact fractions because near-equal ratios ordered wrongly with floats (fault-injection test 5) |
| B | Dijkstra / BFS | same, with the penalty of the entered location in the cost and BFS neighbours in ascending id | retained; costs and tie order corrected to the statement's definition |
| C | interval DP / earliest finish | same | retained |
| D | max-heap / scan | same, simulated one release per tick | retained; the first version ranked all alarms at once, which ignores arrival ticks |
| E | KMP + edit DP / naive | added the edit script and a Huffman code with a fixed-length baseline | changed; the statement asks for the script and the prefix-free code |
| F | Kruskal / Prim | same, on the HQ component over open roads only | retained; the first version used every road |
| G | both DPs / recursion | same | retained |
| H | exact on small cases, then heuristics | Held-Karp up to 12 sites, then nearest neighbour + 2-opt; the exact cover became a bounded search tree for "at most k" with a node budget | changed; 2-opt improves the heuristic tour, and the bounded search answers the "at most k, or none" question |
| I | sort-and-scan over serials | closest pair of sites (divide and conquer) and long multiplication of the serial numbers (Karatsuba) | changed; the statement defines module I as closest sites and long numbers, which the proposal left open |

## 9. Recommendation (Problem N)

For the lead designer of the relief command. Each line cites an experiment in `results/comparison.md` and `results/fits.csv`.

| Module | Ship | Evidence (our measurements) | Assumption | Wrong when, and the measurement that warns you |
|---|---|---|---|---|
| A cargo | 0/1 knapsack DP | `cargo_load`: slope 2.03 (n x W), 0.29 s at 800 crates; in the campaign on trap `2-47` the greedy loaded less on all six loading days (952 vs 600 in total) | the capacity W stays in the thousands, so n x W cells fit in time and memory | W grows into the millions (a larger truck or grams instead of kilograms). Watch n x W: we measured about 7 million cells per second and 1.3 bytes per cell, so above about 10^8 cells the DP passes 15 s and 130 MB; then switch to the ratio greedy plus a bound |
| B routing | Dijkstra with a binary heap | `route_planning`: slope 1.14, 0.054 s at 8,000 locations; fewest-roads routes cost 32% more at that size and 1,068 more minutes over the `4-46` campaign | minutes and penalties are never negative | a negative cost appears (for example a "bonus" for passing a depot). Check the minimum step cost in the loaded data; any value below 0 means Dijkstra's answers can be wrong |
| C windows | weighted interval DP | `rescue_windows`: slope 1.12, only 1.5x slower than greedy, and 22% more value at n = 4,000 (21,703 vs 17,753) | windows have fixed start and finish times and one team | windows need several teams at once or a travel time between them. Watch for overlapping windows in the chosen set when teams > 1 is introduced; the DP has no notion of it |
| D alarms | binary heap | `alarm_queue`: 35x faster than the scan at 8,000 alarms (slope 1.17 vs 1.93) | the release rule stays one alarm per tick by priority, tick, id | priorities change while alarms wait (ageing). Watch the maximum wait: if a low-priority alarm's wait keeps growing every day, the rule, not the structure, must change |
| E radio | KMP; full-table edit DP; Huffman | `phrase_search`: KMP 7.1x faster than naive at 200k symbols; `compact_code`: Huffman 28% fewer bits | the symbol alphabet is small (38 symbols) and logs fit in memory | the edit DP on two reports of 20,000 symbols needs 4 x 10^8 cells: at our measured 8 million cells per second and 28 bytes per cell that is about a minute and over 10 GB. Watch report length: above about 5,000 symbols use the two-row DP for the distance and drop the script |
| F cable | Kruskal with union-find | `cable_layout`: 1.26x faster than Prim at 8,000 locations, equal costs | the network is sparse (E about 2V) | the network becomes dense (E near V^2/2). Watch E / V: above about 50, Prim with an array is the better choice |
| G pipeline | matrix-chain DP and rod-cutting DP | `matrix_chain`: slope 2.86, 0.33 s at 256 matrices; `matrix_chain_small`: plain recursion 38,500x slower at 16 | chains stay in the hundreds and drums in the thousands | chains of several thousand matrices (n^3 = 10^10). Watch chain length: above about 1,000 the DP takes minutes |
| H operations | Held-Karp up to 12 sites, then nearest neighbour + 2-opt; bounded search for covers; DPLL; subset-sum DP | `tour`: base 2.35 per site, 0.45 s at 16; `safety_rules`: DPLL under 3 ms where brute force needs 70 hours (predicted, 42 switches); `sensor_cover`: 0.91 s at k = 57 | rules are planted-satisfiable and covers need small k | an unsatisfiable or adversarial rule set, or k above about 60. Watch DPLL search nodes and cover search nodes: a jump of 100x from one day to the next means the exponential case has arrived |
| I sites, numbers | closest pair by divide and conquer; Karatsuba | `closest_sites`: 96x faster than all pairs at 4,000 sites; `long_multiplication`: 4.5x faster at 4,096 digits | numbers have hundreds to thousands of digits | numbers below about 100 digits, where the recursion overhead dominates. Watch the digit count; below the cutoff Karatsuba already falls back to grade school |

**The three failure modes that worry us most, ranked:**

1. **Closures that cut the HQ off.** On three of our seven campaign cases (`4-46`, `6-49`, `8-48`) five of seven trips were skipped because a closure wave (and on days 6 and 7 the union of all waves) cuts the destination off; on `6-49` the HQ could reach only 1 or 2 locations on four of those days. The engine reports this correctly, but no algorithm can deliver over a cut network. Signal: the number of locations reachable from the HQ (reported every day); a drop below the number of targets means relief stops.
2. **Pseudo-polynomial blow-up in cargo and rations.** Both DPs grow with a number (capacity, target), not with the item count. A data change that multiplies the capacity or target by 1,000 multiplies time and memory by 1,000 with no change in the input size. Signal: n x W and n x T before solving.
3. **Heuristic answers mistaken for optimal ones.** Above 12 sites the tour, and the sensor cover when its node budget runs out, are heuristics. The engine labels them (`optimal: false`, warnings in the module report), but a planner who reads only the number may treat it as the best possible. Signal: the `optimal` flag and the gap to the nearest-neighbour baseline; on L and X cases the 2-opt tour is not proven.

## 10. Bonus: web interface

```powershell
python -m src.ui.server
```

opens `http://127.0.0.1:8019/` in the browser (standard library only, no extra packages). A first-time user picks a tier and a case (the seed-19 sample cases are one click away) and presses **Load case**, then:

- **Run modules**: tick any of modules A to I and pick a calendar day; each module shows our algorithm next to its baseline with a chart and a table, and every infeasible situation (unreachable target, no exact ration sum, unsatisfiable rules, a heuristic answer) appears as a plain message;
- **Map and routes**: the road network of the case for any day, with the cheapest and fewest-roads routes, closed roads, unreachable locations and the cable layout, plus the relief sites with the tour and the closest pair;
- **Seven-day campaign**: plays all seven days with charts of every decision against its baseline and the constraints checked each day;
- **Experiments**: the plots, run table and growth fits from `results/`.

Work runs in the background with a live timer, so the page never freezes; invalid case IDs, an empty module selection or a bad day give a clear message. Deep links open a view directly, for example `/?case=2-47&tab=campaign` or `/?case=1-25&tab=map&day=2&target=1&cable=1`. The interface calls the same modules as the command line (`src/ui/engine.py`) and is tested in `tests/test_ui.py`.

## 11. Known limitations

- Only tier S has certified claims. M, L and X results are checked against invariants, baselines and exact methods on small inputs, not against certified optima.
- Above 12 sites the tour is a heuristic (nearest neighbour + 2-opt) and is labelled `optimal: false`. The bounded cover search reports "undecided" when its node budget runs out.
- Knapsack time and memory grow with the capacity W; a capacity in the millions would need a different method.
- Day 1 to 6 trips are costed as round trips (HQ to destination and back on the same day's map). The statement does not say this; it is our reading.
- Timings come from one Windows laptop with Python 3.14.3. Absolute times will differ elsewhere; the slopes should not.
