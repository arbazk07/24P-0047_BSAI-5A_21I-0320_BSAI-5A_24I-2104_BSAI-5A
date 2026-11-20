# Phase 2 Prediction Log

How this log works (Section 7.3): before each experiment round we write, for every experiment, which algorithm we expect to win, a numerical prediction with a tolerance and the reasoning. After the run we record what we got wrong and why. Growth predictions are the exponent of a log-log fit of median time against size (or, for exponential algorithms, the base of a semi-log fit: the factor by which time grows per added element). The machine-readable copy of the numbers is `results/predictions.json`; the measured values and relative errors are in `results/fits.csv`.

Honesty notes:
- Round 0 (below) was written before the first Phase 2 benchmark on the Phase 1 Group 19 workbook. That benchmark used an older experiment design (four cases, three repetitions) and is superseded; its entry is kept unchanged as history.
- The timestamps below are the real local times (PKT, UTC+5) at which the entries were written. The experiment run started at 22:39:57 PKT (creation time of its log) and finished at 22:58:51 PKT (`run_at` in `results/environment.json`).

---

## Round 0 — first benchmark on the Phase 1 workbook (superseded)

Written before the original benchmark (date not recorded at the time). Predictions: runtime and memory rise with tier size; knapsack DP equals or beats value/weight greedy; Dijkstra differs from fewest-road BFS on routing traps; KMP counts agree with declared counts; exact Held-Karp and exact cover suit only small cases; Landslide closures create unreachable targets; exact subset sum finds the planted ration target. The four-case results were later replaced by Round 1, which follows the Section 7.3 protocol.

---

## Round 1 — Section 7.3 experiments on master_release_v1

**Written:** 2026-12-03 22:39 PKT, before running `python -m src.experiments`.
**Setup:** five geometric sizes per experiment; one warm-up then median of 5; pools from our seed-19 sample cases (tier M sample `1-25`, tier S sample `1-05`); synthetic graphs from seed 19 for routing and cable; DNF at 300 s.

| # | Experiment | Expected winner (time) | Numerical prediction (tolerance) | Reasoning |
|---|---|---|---|---|
| 1 | A cargo_load (n = 50..800, W = 30% of total weight) | ratio greedy, by more than 10x at n = 800 | DP slope 2.0 (±0.3); greedy slope 1.1 (±0.2); DP value >= greedy value at every size | DP fills n x W cells and W grows with n, so time ~ n^2; greedy is a sort plus one pass. |
| 2 | B route_planning (V = 500..8000, E = 2V) | BFS, 1.5x to 3x faster | Dijkstra slope 1.1 (±0.15); BFS slope 1.1 (±0.2); BFS route costs higher than Dijkstra's | Dijkstra is (V + E) log V with our heap; BFS is V + E, but costing every BFS route adds path-length work. |
| 3 | C rescue_windows (n = 250..4000) | earliest-finish greedy, about 1.5x | both slope 1.1 (±0.15); DP value > greedy value | Both are dominated by the same O(n log n) sort; the DP adds one binary search per window. |
| 4 | D alarm_queue (m = 500..8000) | binary heap, by more than 50x at m = 8000 | heap slope 1.1 (±0.15); scan slope 2.0 (±0.2) | Alarms arrive at 1.2 to 1.8 per tick but leave at 1 per tick, so the queue grows linearly and each scan costs O(queue). |
| 5 | E phrase_search (n = 12.5k..200k, trap-49 log, 40-symbol pattern) | KMP, 5x to 20x | both slope 1.0 (±0.1) | KMP is O(n + m); naive is O(n m) worst case, but on this log each window fails after a bounded number of symbols, so it stays linear with a larger constant. |
| 6 | E report_compare (n = 64..1024) | two-row DP, about 1.5x, and far less memory | both slope 2.0 (±0.15); full-table memory slope 2.0, two-row memory slope 1.0 | Same n^2 cells; the full table is needed for the edit script. |
| 7 | E compact_code (n = 12.5k..200k) | fixed-length code (time); Huffman (bits) | both slope 1.0 (±0.1); Huffman uses 10% to 25% fewer bits | Counting symbols is linear; only 38 symbols enter the heap. |
| 8 | F cable_layout (V = 500..8000) | about equal, within 2x | Kruskal slope 1.1 (±0.15); Prim slope 1.1 (±0.15); equal costs | E log E sort versus E log V heap on sparse graphs. |
| 9 | G matrix_chain (n = 16..256) | (DP only) | slope 3.0 (±0.2) | n^3 / 6 split evaluations. |
| 10 | G matrix_chain_small (n = 4..16) | DP, by more than 1000x at n = 16 | plain recursion base 3.0 per matrix (±0.6) | Unmemoised recursion revisits subchains roughly 3^n times. |
| 11 | G drum_cut (L = 125..2000) | (DP only) | slope 2.0 (±0.2) | L^2 / 2 options. |
| 12 | G drum_cut_small (L = 4..14) | DP | plain recursion base 2.0 per unit length (±0.3) | The recursion explores all 2^(L-1) compositions. |
| 13 | H tour (n = 4..16 sites) | nearest neighbour (time); Held-Karp (length) | Held-Karp base 2.4 per site (±0.4); Held-Karp finishes n = 16 under 300 s | n^2 2^n states; over this range the n^2 factor pushes the base above 2. |
| 14 | H sensor_cover (pooled graphs, 16..196 nodes) | greedy | bounded search base 1.05 per node (±0.03); bounded search finishes all sizes | Time is exponential in k, and pooled k grows about 0.3 per node; the Buss kernel and degree branching keep the base small. |
| 15 | H safety_rules (pooled, 11..55 switches) | DPLL, by orders of magnitude | brute force base 2.0 per switch (±0.3) and DNF from about 30 switches; DPLL under 1 s at every size | Planted instances are satisfiable and unit propagation solves them almost without branching; brute force enumerates 2^n. |
| 16 | H rations (pooled, 20..325 items) | greedy (time); DP (feasibility) | DP slope 2.0 (±0.3); greedy slope 1.1 (±0.2); greedy misses the exact target at most sizes | DP is O(n T) and the pooled target T grows with n. |
| 17 | I closest_sites (n = 250..4000) | divide and conquer, more than 20x at n = 4000 | D&C slope 1.15 (±0.15); all pairs slope 2.0 (±0.1) | n log n versus n^2 distance evaluations. |
| 18 | I long_multiplication (d = 256..4096 digits) | Karatsuba from about 512 digits | Karatsuba slope 1.58 (±0.1); grade school slope 2.0 (±0.1) | log2 3 versus 2; the 32-digit cutoff delays the crossover. |

### Round 1 results and what we got wrong

**Written:** 2026-12-03, after the run finished (run from 22:40 to 22:58 PKT). Measured values, intervals and relative errors are copied from `results/fits.csv`; times from `results/comparison.md`.

| # | Experiment | Winner as predicted? | Measured (95% CI, R^2) | Inside tolerance? |
|---|---|---|---|---|
| 1 | cargo_load | yes: greedy 51x faster at n = 800 (0.0057 s vs 0.292 s); DP value 26,338 vs greedy 26,337 | DP 2.03 [1.88, 2.18], R^2 0.998; greedy 1.12 [1.05, 1.19] | both yes |
| 2 | route_planning | yes: BFS 1.37x faster at V = 8000; BFS routes cost 32% more (1,548,586 vs 1,169,548) | Dijkstra 1.14 [1.13, 1.16]; BFS 1.04 [0.87, 1.20] | both yes |
| 3 | rescue_windows | yes: greedy 1.52x faster; DP value 21,703 vs 17,753 | DP 1.12; greedy 1.11 | both yes |
| 4 | alarm_queue | partly: heap won by 35x at m = 8000, not the 50x we predicted | heap 1.17 [1.14, 1.19]; scan 1.93 [1.87, 1.99] | slopes yes, ratio no |
| 5 | phrase_search | yes: KMP 7.1x faster at n = 200k | KMP 0.85 [0.67, 1.03], R^2 0.988; naive 0.68 [0.27, 1.08], R^2 0.905 | no for both (poor fit, see below) |
| 6 | report_compare | no: the two-row DP was only 2.5% faster, not 1.5x | both 2.06 | slopes yes, ratio no |
| 7 | compact_code | yes: fixed-length 7.9x faster; Huffman uses 865,081 bits vs 1,200,000 (28% fewer) | Huffman 0.98; fixed 0.99 | slopes yes; saving 28% just above our 10% to 25% range |
| 8 | cable_layout | yes: Kruskal 1.26x faster than Prim, equal costs | Kruskal 1.11; Prim 1.15 | both yes |
| 9 | matrix_chain | (DP only) | 2.86 [2.71, 3.01] | yes |
| 10 | matrix_chain_small | yes: DP 38,500x faster at n = 16 | recursion base 2.98 [2.92, 3.05] | yes |
| 11 | drum_cut | (DP only) | 2.03 [1.97, 2.09] | yes |
| 12 | drum_cut_small | yes | recursion base 1.95 [1.86, 2.05] | yes |
| 13 | tour | yes: Held-Karp 8,416 vs nearest neighbour 9,550 at 16 sites; Held-Karp finished n = 16 in 0.45 s | Held-Karp base 2.35 [2.27, 2.44] | yes |
| 14 | sensor_cover | yes: greedy faster; same size 57 at 196 nodes | bounded search base 1.051 [1.029, 1.074], R^2 0.948 | yes |
| 15 | safety_rules | yes: DPLL under 3 ms at every size; brute force DNF at 42 and 55 switches | brute force base 1.985 [1.902, 2.072] (3 points) | yes |
| 16 | rations | yes: greedy faster, and it missed the target at 4 of 5 sizes | DP 3.03 [1.37, 4.69], R^2 0.919; greedy 1.18 | DP no (poor fit, see below) |
| 17 | closest_sites | yes: divide and conquer 96x faster at n = 4000 | D&C 1.14 [1.08, 1.20]; all pairs 2.03 [1.95, 2.11] | both yes |
| 18 | long_multiplication | yes: Karatsuba 4.5x faster at 4096 digits and already 1.4x at 256 | Karatsuba 1.64 [1.58, 1.71]; grade school 2.05 | both yes (Karatsuba 1.64 is inside 1.58 ± 0.1; its CI only just includes 1.58) |

What we got wrong, and why:

1. **Phrase search (E).** Both slopes came out below 1 with wide intervals. The pooled log starts with the trap-49 case, whose text is built to make naive search slow, and continues with ordinary cases. The naive scan made 35 comparisons per symbol on the first 12,500 symbols but only about 1 per symbol beyond 100,000, so time per symbol fell as n grew: the instance mixes two regimes. KMP shows a milder version of the same effect (2.0 comparisons per symbol at the start, 1.36 overall). A fair growth test needs a text of uniform hostility, for example the trap log repeated; we kept the measured result and report it as an unexpected result instead of rerunning with a friendlier input.
2. **Rations (H).** The DP slope of 3.03 has a very wide interval and R^2 0.92. The DP stops as soon as the exact target is reached, and how early that happens depends on the item order of each pooled instance (116 sums evaluated at n = 20, 1.7 million at n = 325). Time therefore follows n times the reached sum rather than n times T, and the five points do not lie on one line. Our prediction assumed the full table is always filled.
3. **Alarm queue (D).** The heap's slope (1.17) was slightly above our 1.1, and the scan slope slightly below 2. Early on the waiting list is short, so the scan's quadratic part is not yet dominant; the advantage at 8,000 alarms was 35x, below the 50x we expected. The prediction was right in direction and in shape.
4. **Edit DP memory versus time (E).** We expected the two-row version to be 1.5x faster because it allocates less. In Python both versions spend their time in the same n^2 inner loop, so the two-row version is only 2.5% faster; its real advantage is memory (the full table is needed only for the edit script).
5. **Karatsuba crossover (I).** We expected grade school to win below about 512 digits. Karatsuba was already faster at 256 digits (0.0019 s vs 0.0027 s), because our grade-school routine pays Python's per-digit loop cost d^2 times while the 32-digit cutoff keeps Karatsuba's recursion shallow.

**DNF points (Section 7.3).** Brute force on the safety rules finished at 30 switches (67.0 s) and was stopped at 42 and 55 switches. With the fitted base of 1.985 per switch, the predicted times are 67.0 x 1.985^12 = about 2.5 x 10^5 s (70 hours) at 42 switches and about 1.9 x 10^9 s (59 years) at 55 switches.
