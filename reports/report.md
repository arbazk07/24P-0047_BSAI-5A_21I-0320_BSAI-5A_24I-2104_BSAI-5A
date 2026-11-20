<div class="title">
<h1>LIFELINE: a relief-command engine</h1>
<div class="sub">Iteration 2 final project report · Design and Analysis of Algorithms</div>
<table>
<tr><th>Group</th><td>19, section BSAI-5A</td></tr>
<tr><th>Members</th><td>Arbaz Khan (24P-0047, BSAI-5A)<br>Izen Ali (21I-0320, BSAI-5A)<br>Umar Jamil (24I-2104, BSAI-5A)</td></tr>
<tr><th>Dataset</th><td>master_release_v1 (2026-11-12), 3,622 cases</td></tr>
<tr><th>Group seed</th><td>19</td></tr>
<tr><th>Date</th><td>3 December 2026</td></tr>
</table>
</div>

## Abstract

This report presents LIFELINE, a relief-command engine that the group built in Python and evaluated on the official master dataset (`master_release_v1`, 3,622 cases from 75 groups). The engine verifies the release against its 20 SHA-256 checksums, streams cases directly from the ZIP archive, and answers nine planning questions: what to load on the truck, which route to drive, which rescue windows to staff, the order in which to release alarms, how to search, compare and compress radio traffic, where to lay cable, how to bracket a matrix pipeline and cut a drum, four hard questions (tour, sensor cover, safety rules, rations), and the closest relief sites and the product of two long serial numbers. Every module has a primary algorithm and a baseline that run on the same input, and every output is checked against its invariants. A coordinator plays the seven-day campaign of the statement on seven cases chosen by the seed-19 sample rule, including one large case and one case of each trap. Eighteen experiments follow the measurement protocol of Section 7.3: five geometric sizes, a warm-up and the median of five runs, operation counts, memory, and least-squares growth fits with 95 percent confidence intervals. Twenty-seven of the thirty predicted growth rates fell within their tolerance; the report explains the three that did not. A web interface (bonus) exposes all of this to a first-time user.

<!-- pagebreak -->

## 1. Introduction

LIFELINE models a disaster sector: a depot (the HQ, location 0), shelters, hospitals and junctions joined by roads that close in waves, a truck that is too small, rescue windows, a stream of alarms, a radio that never stops, and a few planning problems that nobody knows how to solve quickly. Iteration 1 generated and validated 50 such cases. In Iteration 2 the group implemented the decision engine, tested it, measured it and ran it on the merged master dataset.

The nine decision modules (A to I) are summarised in Table 1. The report is organised as follows: Section 2 describes the data, Section 3 the algorithms, Section 4 the system design, Section 5 the tests, Section 6 the experiments, Section 7 the seven-day campaign, Section 8 the screenshots and the interface, Section 9 the recommendation, and Section 10 the limitations. Section 11 gives the work division and Section 12 the references.

## 2. Data

**Case studies.** Each case belongs to one of six case studies (Delta Flood, Mountain Earthquake, Coastal Cyclone, Urban Flash Flood, Landslide Corridor and Outbreak Camp), chosen by case number k as (k mod 6) + 1. Cases 00 to 19 are tier S, 20 to 39 tier M, 40 to 45 tier L, and 46 to 49 tier X, four hostile traps: dock order (46), best-looking crate (47), shortest-looks-cheapest (48) and near miss (49) [1].

**Master dataset.** The release `master_release_v1` holds 3,622 validated cases from 75 groups (S 1,429, M 1,461, L 440, X 292) in 20 CSV tables with the columns of the Iteration 1 workbook plus `group_no` and `orig_case_id`. The archive's SHA-256 is `5d514fd9…85078`. Three tables exceed Excel's row limit, so the engine never converts the release: `src/data_loader.py` reads every table from inside the ZIP and advances all twenty streams one case at a time. Group 19 is not part of the release.

**Samples.** With seed s = 19, the sample cases of a tier are those at positions 5, 12, 19, ... in master order. The first sample of each tier is S `1-05`, M `1-25` and L `1-45`; the first four X samples are `2-47`, `4-46`, `6-49` and `8-48`, which is one case of each trap.

**Pooled instances.** Where an experiment needs more elements than one case holds, consecutive master cases starting at a sample case are joined as Section 4.3 prescribes: crates are appended and renumbered, windows of the i-th case are shifted by 1,440 i minutes, alarm ticks continue after the previous case, site coordinates are shifted by (1000 (i mod 100), 1000 floor(i / 100)), and logs are joined with one underscore. Networks are not pooled; routing and cable experiments use synthetic connected graphs from seed 19 (a random spanning tree plus extra roads to E = 2V, minutes uniform in 1 to 60, penalties from {0, 1, 2, 4, 6}).

## 3. Algorithm selection and design

Table: Modules, algorithms and the outcome of the Iteration 1 proposal.

| Module | Problem | Primary (time) | Baseline (time) | Proposal |
|---|---|---|---|---|
| A cargo | 0/1 knapsack, n crates, capacity W | DP, O(nW) | value/weight greedy, O(n log n) | retained; exact fractions added |
| B routing | cheapest route, step u→v costs minutes(u,v) + penalty(v) | Dijkstra with own heap, O((V+E) log V) | BFS fewest roads, O(V+E) | retained; penalty and tie rule corrected |
| C windows | compatible windows of maximum value | weighted interval DP, O(n log n) | earliest-finish greedy, O(n log n) | retained |
| D alarms | release order, one alarm per tick | binary heap, O(m log m) | linear scan, O(m^2) | retained; per-tick simulation added |
| E radio | occurrences; edit distance and script; prefix-free code | KMP O(n+m); edit DP O(ab); Huffman | naive O(nm); two-row DP; fixed length | changed: script and code added |
| F cable | minimum cable over the HQ component | Kruskal + union-find, O(E log E) | Prim + heap, O(E log V) | retained; restricted to open roads |
| G pipeline | matrix chain; rod cutting | DPs, O(n^3) and O(L^2) | plain recursion, exponential | retained |
| H hard | tour; cover of size ≤ k; 3-SAT; subset sum | Held-Karp O(n^2 2^n) to 12 sites, then NN + 2-opt; bounded search O(2^k E); DPLL; DP O(nT) | NN; max-degree greedy; brute force 2^n; greedy | changed: 2-opt and bounded search |
| I sites, numbers | closest pair; long product | divide and conquer O(n log n); Karatsuba O(d^1.585) | all pairs O(n^2); grade school O(d^2) | changed: module defined by statement |

The reasons for each change are recorded in the README (Section 8). Two corrections came from re-reading the statement during the final review: the route cost of a step includes the penalty of the location entered, which makes costs directed, and BFS must visit neighbours in ascending id. Both are now covered by reference tests (Section 5). The key steps of the primary algorithms are as follows.

```
KNAPSACK(crates, W)                      # A, O(nW) time, n·(W+1) bytes of choices
  best[0..W] = 0
  for each crate i with weight w, value v:
      for c = W down to w: if best[c-w]+v > best[c]: best[c] = best[c-w]+v; take[i][c] = 1
  walk take[][] backwards from c = W to list the crates
DIJKSTRA(G, source)                      # B, edge u→v costs minutes(u,v) + penalty(v)
  dist[source] = 0; heap = {(0, source)}
  while heap: (d, u) = pop-min; skip if stale
      for (v, road) in adj[u] in ascending v: relax dist[v] with d + minutes + penalty(v)
WEIGHTED-INTERVALS(windows)              # C, touching windows are compatible
  sort by finish; p(i) = last j with finish_j <= start_i (binary search)
  best[i] = max(best[i-1], value_i + best[p(i)]); trace back
ALARMS(alarms)                           # D, one alarm released per tick
  for tick = 0, 1, ...: push every alarm with arrival tick <= tick
      if heap not empty: release pop-min by (-priority, tick, alarm_id)
KRUSKAL(roads, HQ)                       # F, open roads of the HQ component only
  sort roads by (cable, road_no); add a road when FIND(u) != FIND(v); UNION by rank
HELD-KARP(sites)                         # H, cost[S][j] over subsets S containing site 0
  cost[{0,j}][j] = d(0,j); cost[S][j] = min over k in S−{j} of cost[S−{j}][k] + d(k,j)
BOUNDED-COVER(G, k)                      # H, Buss kernel then branch on an uncovered edge (u,v)
  for size = 0..k: search(G, size): take u or take v, size−1; vertices of degree > size are forced
KARATSUBA(x, y)                          # I, below 32 digits use grade school
  split at m; z0 = x0·y0; z2 = x1·y1; z1 = (x0+x1)(y0+y1) − z0 − z2
  return z2·10^(2m) + z1·10^m + z0
```

All of these, together with the binary heap and merge sort they use, are the group's own code; Python's `fractions.Fraction` provides exact ratio comparison and `itertools.product` enumerates the brute-force baseline. Built-in big integers appear only in the tests.

## 4. System design and implementation

Figure 1 shows the architecture. The validation layer checks the release before anything else runs; the loader streams cases; the coordinator applies the calendar to a case, calls the decision modules in the order route → load → windows → alarms → cable, and checks every output with `_require` before accepting it. A broken invariant raises `InvariantError` and stops the run rather than producing a plausible but invalid answer. The experiment runner and the web interface call the same decision modules.

![Architecture and data flow. Arrows show which component calls which.](figures/architecture.svg)

The one documented command, `python run_all.py`, verifies the release, plays the campaign on the seven sample cases, writes the module report, runs the experiments and runs the tests. Every random choice uses seed 19.

## 5. Testing

The suite has 236 tests (`python -m pytest`), all passing; Figure 8 shows the run. They fall into five groups.

- **Unit and reference tests** (`tests/test_phase2_modules.py`) compare every module on random small inputs with a simpler exact method kept in `tests/reference.py`: exhaustive knapsack, Bellman-Ford with directed penalties, level-by-level BFS, a tick-by-tick alarm simulation, exhaustive window subsets, exhaustive spanning trees, an independent Huffman cost and a plain edit-distance table. Boundary cases include capacity 0, a crate heavier than the truck, touching windows, an empty alarm queue, an isolated HQ and an unreachable destination.
- **Claims.** On every one of the 1,429 tier S cases the engine reproduced all certified claims (cargo, window count and value, drum, tour and minimum cover). The suite repeats this on the S sample cases, and the module report on the seven campaign cases found 0 mismatches.
- **Trap tests** run the X samples: the ratio greedy reaches at most 60 percent of the optimum on the best-looking-crate trap, the fewest-roads route costs at least 1.5 times the cheapest on the shortest-looks-cheapest trap, KMP reproduces the declared counts on the near-miss trap, and the dock-order trap completes the campaign.
- **Integration tests** play the seven-day campaign, check the calendar changes day by day and confirm that a deliberately invalid module output is refused.
- **Fault injection** (`tests/test_fault_injection.py`) builds five mutants of the submitted source, each with a one-line fault: a strict instead of non-strict window boundary, a reversed alarm tie rule, a missing knapsack validation, a route cost without the penalty, and a float ratio in the greedy key. The same checks pass on the real code and fail on every mutant. The float mutant is caught by two crates whose value/weight ratios differ by less than float precision.

Malformed input is covered by the Iteration 1 validator tests and by release tests that corrupt a checksum or remove `CHECKSUMS.txt`. During development the tests exposed four real faults that were fixed: a loader that lost every later claim after skipping a case, a text-typed `item` column, the missing penalty in route costs and the float greedy key.

## 6. Experiments and analysis

**Method.** Each experiment uses five geometrically spaced sizes and runs the primary and baseline algorithm on identical inputs. Timing is single-threaded wall clock (`time.perf_counter`) with one discarded warm-up and the median of five runs plus the interquartile range; memory is the `tracemalloc` peak in one extra run; data loading is excluded. A run over 300 s is stopped and recorded as DNF. Machine: Intel64 Family 6 Model 186 laptop, Windows 11, CPython 3.14.3. The growth predictions were written in `prediction_log.md` and `results/predictions.json` at 22:39 PKT; the run took place from 22:40 to 22:58 PKT. All 170 runs are in `results/results.csv`, one row per run.

Table: Primary versus baseline at the largest size (median seconds). "Ratio" is baseline time divided by primary time.

| Exp. | Size | Primary | s | Baseline | s | Ratio | Objective (primary / baseline) |
|---|---:|---|---:|---|---:|---:|---|
| cargo_load | 800 | knapsack DP | 0.292 | ratio greedy | 0.0057 | 0.02 | 26,338 / 26,337 |
| route_planning | 8,000 | Dijkstra | 0.054 | BFS | 0.039 | 0.73 | cost 1,169,548 / 1,548,586 |
| rescue_windows | 4,000 | interval DP | 0.015 | earliest finish | 0.0097 | 0.66 | 21,703 / 17,753 |
| alarm_queue | 8,000 | binary heap | 0.051 | linear scan | 1.785 | 35.2 | same order |
| phrase_search | 200k | KMP | 0.020 | naive | 0.144 | 7.1 | same (no match) |
| report_compare | 1,024 | full-table DP | 0.127 | two-row DP | 0.124 | 0.98 | 91 / 91 |
| compact_code | 200k | Huffman | 0.0095 | fixed length | 0.0012 | 0.13 | 865,081 / 1,200,000 bits |
| cable_layout | 8,000 | Kruskal | 0.064 | Prim | 0.081 | 1.26 | equal cost |
| matrix_chain_small | 16 | DP | 0.00012 | recursion | 4.52 | 38,500 | equal |
| drum_cut_small | 14 | DP | 0.000027 | recursion | 0.0064 | 234 | equal |
| tour | 16 | Held-Karp | 0.448 | nearest neighbour | 0.00004 | – | length 8,416 / 9,550 |
| sensor_cover | 196 | bounded search | 0.912 | greedy | 0.0016 | – | 57 / 57 |
| safety_rules | 55 | DPLL | 0.0026 | brute force | DNF | – | satisfied / – |
| rations | 325 | subset-sum DP | 0.087 | greedy | 0.0006 | – | exact / missed |
| closest_sites | 4,000 | D&C | 0.029 | all pairs | 2.822 | 95.9 | same pair |
| long_multiplication | 4,096 | Karatsuba | 0.175 | grade school | 0.784 | 4.5 | same product |

Table: Growth fits (log-log slope, or semi-log base per element) with 95 percent confidence intervals, against the prediction.

| Experiment / algorithm | Fit | Measured [95% CI] | R^2 | Predicted | Rel. error |
|---|---|---|---:|---:|---:|
| cargo_load / knapsack DP | slope | 2.03 [1.88, 2.18] | 0.998 | 2.0 | 1.5% |
| route_planning / Dijkstra | slope | 1.14 [1.13, 1.16] | 1.000 | 1.1 | 3.9% |
| alarm_queue / heap; scan | slope | 1.17; 1.93 | 1.000 | 1.1; 2.0 | 6.0%; 3.4% |
| phrase_search / KMP; naive | slope | 0.85 [0.67, 1.03]; 0.68 [0.27, 1.08] | 0.99; 0.90 | 1.0 | 15%; 32% |
| report_compare / full DP | slope | 2.07 [1.96, 2.17] | 0.999 | 2.0 | 3.3% |
| cable_layout / Kruskal; Prim | slope | 1.11; 1.15 | 1.000 | 1.1 | 1.2%; 4.7% |
| matrix_chain / DP | slope | 2.86 [2.71, 3.01] | 0.999 | 3.0 | 4.6% |
| matrix_chain_small / recursion | base | 2.98 [2.92, 3.05] | 1.000 | 3.0 | 0.6% |
| drum_cut_small / recursion | base | 1.95 [1.86, 2.05] | 0.998 | 2.0 | 2.5% |
| tour / Held-Karp | base | 2.35 [2.27, 2.44] | 0.999 | 2.4 | 1.9% |
| sensor_cover / bounded search | base | 1.051 [1.029, 1.074] | 0.948 | 1.05 | 0.1% |
| safety_rules / brute force | base | 1.985 [1.902, 2.072] | 1.000 | 2.0 | 0.7% |
| rations / subset-sum DP | slope | 3.03 [1.37, 4.69] | 0.919 | 2.0 | 51% |
| closest_sites / D&C; all pairs | slope | 1.14; 2.03 | 0.999 | 1.15; 2.0 | 1.0%; 1.3% |
| long_multiplication / Karatsuba | slope | 1.64 [1.58, 1.71] | 1.000 | 1.58 | 4.0% |

The full table of 35 fits is in `results/fits.csv`. Figures 2 to 5 show four of the eighteen plots; all are in `results/plots/`.

![Module A: knapsack DP grows as n·W (slope 2.03) while the greedy stays near n log n; the DP's value was never below the greedy's.](../results/plots/cargo_load.svg){half}

![Module D: the linear scan's quadratic growth (slope 1.93) against the heap's n log n (1.17); 35 times slower at 8,000 alarms.](../results/plots/alarm_queue.svg){half}

![Module H: brute force on the safety rules doubles per switch (base 1.985) and is DNF from 42 switches; DPLL stays below 3 ms.](../results/plots/safety_rules.svg){half}

![Module I: closest pair by divide and conquer against all pairs; the gap grows from 8 times at 250 sites to 96 times at 4,000.](../results/plots/closest_sites.svg){half}

**Trends and crossovers.** Theory and measurement agree on 27 of the 30 predicted rates. The slopes of n log n algorithms come out at 1.11 to 1.17, as the log factor adds about 0.1 over this range. Karatsuba was already faster than grade school at 256 digits, earlier than predicted, because the grade-school routine pays the interpreter's per-digit cost d^2 times. The two-row edit DP gave no time advantage (2.5 percent) despite its smaller memory, since both versions spend their time in the same n^2 loop. Held-Karp finished 16 sites in 0.45 s, but the base of 2.35 per site predicts about 7 minutes at 24 sites, which is why the engine switches to nearest neighbour plus 2-opt above 12.

**Clashes between prediction and measurement.** Three fits (both phrase-search algorithms and the ration DP) are poor, and the group reports them instead of replacing the inputs. In *phrase_search* the pooled log begins with the trap-49 text, where the naive scan makes 35 comparisons per symbol, and continues with ordinary text, where it makes about one; time per symbol therefore falls as n grows and the slopes drop below 1. In *rations* the DP stops as soon as the exact target is reached, so its work depends on the item order of each pooled instance (116 sums at n = 20, 1.7 million at n = 325) and the five points do not lie on a line. **DNF.** Brute force finished 30 switches in 67 s; the fit predicts about 70 hours at 42 switches and 59 years at 55.

## 7. Campaign results

The campaign plays the seven days of Section 7.4 on each case: day 2 multiplies minutes by 1.5 (rounded up), doubles tools and adds a priority-9 alarm; day 3 doubles food; day 4 doubles penalties of 2 or more; day 5 triples medicine and adds a priority-10 alarm; days 6 and 7 close every wave, and day 7 is a one-way evacuation without loading. Days 2 to 5 close wave (day − 2) mod the number of waves. Windows whose id plus the day is divisible by 5 are unavailable. Each day the coordinator checks reachability (an unreachable destination skips the trip), routes the trip as a round trip (days 1 to 6), loads the truck, staffs windows, releases the alarm stream and lays cable, and runs every baseline on the same day.

Table: Seven-day totals per case. Value is the total loaded value; route cost sums the trips made.

| Case | Tier | Trips (made/skipped) | Value DP / greedy | Route Dijkstra / BFS | Windows DP / greedy | Alarm wait heap / FIFO |
|---|---|---|---|---|---|---|
| 1-05 | S | 6 / 1 | 2,953 / 2,953 | 689 / 727 | 1,697 / 1,287 | 1,259 / 2,506 |
| 1-25 | M | 6 / 1 | 13,292 / 13,183 | 959 / 959 | 6,323 / 5,421 | 2.61 M / 4.62 M |
| 1-45 | L | 7 / 0 | 361,091 / 361,091 | 2,181 / 2,801 | 24,939 / 18,052 | 54.4 M / 125.0 M |
| 2-47 | X | 7 / 0 | 952 / 600 | 3,180 / 3,317 | 25,871 / 18,232 | 10.5 M / 29.4 M |
| 4-46 | X | 2 / 5 | 169,713 / 169,692 | 16,952 / 18,020 | 10,545 / 6,724 | 58.6 M / 127.8 M |
| 6-49 | X | 2 / 5 | 29,245 / 29,221 | 1,087 / 1,087 | 25,635 / 19,935 | 62.0 M / 105.8 M |
| 8-48 | X | 2 / 5 | 93,786 / 93,762 | 12 / 240 | 22,338 / 18,425 | 6.8 M / 21.1 M |

All invariants held on all 49 days. Across the seven cases the primary algorithms never did worse than their baselines; the window DP gained 17 to 57 percent and the priority heap cut the priority-weighted waiting time by 41 to 68 percent against first-come, first-served.

**Difficult scenario: the best-looking-crate trap (`2-47`).** The truck holds 24 kg and the case has 12 crates. The ratio greedy takes the crate with the best value per kilogram (crate 1, 13 kg, value 75), after which the two crates of 12 kg that together are worth 136 no longer fit. The greedy therefore delivers 55 percent of the optimum on five of the six loading days and 600 against 952 over the week. The knapsack DP finds the 136 load every day. The remaining limitation is that the DP's cost grows with the capacity: it is cheap at 24 kg, but a capacity in the millions would need a different method. A second difficult scenario is the Landslide-like closures of `6-49` and `8-48`: from day 2 the HQ reaches only a handful of locations, five trips are skipped, and no routing algorithm can change that; the engine reports the skipped trip and lays cable over the reachable part only.

## 8. Screenshots of outputs and interface

All screenshots were produced by `reports/make_screenshots.py` from the program's own output on the master release.

![Release check from the command line: all 20 checksums and every CSV header match.](figures/shot_validation.png)

![Command-line campaign on trap case 2-47 (first days). For each day it shows the input changes, the decisions of every module against the baseline, and the constraints checked.](figures/shot_campaign.png)

![The full test suite: 236 tests pass, including reference, trap, integration, interface and fault-injection tests.](figures/shot_tests.png)

The bonus web interface (`python -m src.ui.server`) lets a first-time user choose a case, run any modules on any day, see the map and play the campaign. Long work runs in the background with a live timer, and invalid or infeasible situations are explained in plain messages.

![Interface: case 2-47 loaded, with its size and parameters. The seed-19 sample cases are one click away on the left.](figures/ui_overview.png){half}

![Interface: modules A and B on day 1 of 2-47. The knapsack load of 136 against the greedy's 75 is shown as a chart, a table and a message.](figures/ui_modules.png){half}

![Interface: the road network of 1-25 on day 2 (Storm). Closed roads are dashed red, the cheapest route is blue, the cable layout green and unreachable locations grey.](figures/ui_map.png){half}

![Interface: an infeasible situation. On day 6 of 1-05 all waves are closed, target_1 cannot be reached, and the interface says that the trip would be skipped.](figures/ui_unreachable.png){half}

![Interface: the seven-day campaign on 2-47 with every decision charted against its baseline and the totals at the top.](figures/ui_campaign.png)

## 9. Recommendation

The full recommendation for the lead designer, with one row per module, is in the README (Section 9). In short, the group would ship the primary algorithm of every module. The knapsack DP should drive loading, because the best-looking-crate trap cost the greedy 37 percent of the week's value; it depends on capacities staying in the thousands, and the designer should watch n·W, which above about 10^8 cells makes the DP slower than 15 s. Dijkstra should drive routing, because fewest-roads routes cost 32 percent more on large networks; it depends on non-negative costs. The heap is necessary for alarms (35 times faster at 8,000 alarms). The exact methods of module H are safe only while the instance stays small or planted: the designer should watch DPLL and cover search nodes, where a hundredfold jump marks the exponential case.

The three failure modes of the whole engine that worry the group most are, in order: (1) closures that cut the HQ off, which skipped five of seven trips on three cases and which no algorithm can repair; (2) pseudo-polynomial blow-up of the cargo and ration DPs when a capacity or target grows without any change in the number of items; and (3) heuristic answers (tours above 12 sites, covers past their node budget) being read as optimal, although the engine labels them.

## 10. Limitations and conclusion

What does not work: tours above 12 sites and covers past their budget are not proven optimal; the knapsack and subset-sum DPs are pseudo-polynomial; tiers M to X have no certified optima, so their results are checked by invariants, baselines and exact methods on small inputs only; the round-trip costing of days 1 to 6 is the group's reading of the statement; and the map in the interface is drawn only for cases of up to 600 locations. The phrase-search and ration experiments should be repeated on inputs of uniform difficulty. What could be improved: a branch-and-bound tour for 13 to 25 sites, a memory-light knapsack for large capacities, and a test of the engine on all 3,622 cases rather than the S and M tiers. What the group learned: measurements expose details that theory hides (the log factor, interpreter overhead, early exits), a prediction written before a run is worth more than a good fit, and most real failures were in the reading of the problem definition rather than in the algorithms.

## 11. Work division

The division follows the plan of the Iteration 1 proposal; every member can explain the whole project.

Table: Work division.

| Member | Modules and code | Tests and experiments | Report sections |
|---|---|---|---|
| Arbaz Khan (24P-0047, BSAI-5A) | data loader, validation layer, campaign coordinator, experiment runner, `run_all.py`, packaging, web interface | master-release and campaign tests, experiment runs, interface tests | 1, 2, 4, 6, 8 |
| Izen Ali (21I-0320, BSAI-5A) | modules A, B, C, D and E | reference and boundary tests for A to E, fault-injection tests | 3 (A to E), 5 |
| Umar Jamil (24I-2104, BSAI-5A) | modules F, G, H and I | tests for F to I, trap tests, prediction log analysis | 3 (F to I), 7, 9, 10 |

## 12. References

1. LIFELINE project statement and Iteration 1 document, Design and Analysis of Algorithms, 2026; master dataset `master_release_v1` (2026-11-12).
2. T. H. Cormen, C. E. Leiserson, R. L. Rivest and C. Stein, *Introduction to Algorithms*, 4th ed., MIT Press, 2022 (knapsack, interval scheduling, heaps, Kruskal, Prim, matrix chain, rod cutting).
3. J. Kleinberg and É. Tardos, *Algorithm Design*, Pearson, 2006 (weighted interval scheduling, closest pair, bounded search trees).
4. E. W. Dijkstra, "A note on two problems in connexion with graphs," *Numerische Mathematik* 1, 1959.
5. J. B. Kruskal, "On the shortest spanning subtree of a graph and the traveling salesman problem," *Proc. AMS* 7, 1956.
6. D. E. Knuth, J. H. Morris and V. R. Pratt, "Fast pattern matching in strings," *SIAM J. Computing* 6, 1977.
7. R. A. Wagner and M. J. Fischer, "The string-to-string correction problem," *J. ACM* 21, 1974.
8. D. A. Huffman, "A method for the construction of minimum-redundancy codes," *Proc. IRE* 40, 1952.
9. M. Held and R. M. Karp, "A dynamic programming approach to sequencing problems," *J. SIAM* 10, 1962.
10. J. F. Buss and J. Goldsmith, "Nondeterminism within P," *SIAM J. Computing* 22, 1993 (kernel for vertex cover).
11. M. Davis, G. Logemann and D. Loveland, "A machine program for theorem-proving," *Comm. ACM* 5, 1962.
12. A. Karatsuba and Yu. Ofman, "Multiplication of multidigit numbers on automata," *Soviet Physics Doklady* 7, 1963.
13. M. I. Shamos and D. Hoey, "Closest-point problems," *Proc. 16th IEEE FOCS*, 1975.
