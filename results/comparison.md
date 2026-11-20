# Phase 2 experiment comparison

Dataset `master_release_v1`; pools start at our seed-19 tier-M sample case `1-25`; routing and cable use synthetic graphs from seed 19. Times are medians of 5 runs after a discarded warm-up (IQR in `results.csv`). Fits: log-log least squares for polynomial growth (slope = exponent), semi-log for exponential growth (base per added element). CI is the 95 percent interval of the fitted slope.

## Largest size: primary versus baseline

| Module | Experiment | n | Primary | time (s) | Baseline | time (s) | Speed-up | Objective (primary / baseline) |
|---|---|---:|---|---:|---|---:|---:|---|
| A | cargo_load | 800 | knapsack_dp | 0.2923 | ratio_greedy | 0.005704 | 0.0195x | 26338 / 26337 |
| B | route_planning | 8000 | dijkstra_binary_heap | 0.05406 | bfs_fewest_roads | 0.03947 | 0.73x | 1169548 / 1548586 |
| C | rescue_windows | 4000 | weighted_interval_dp | 0.01477 | earliest_finish_greedy | 0.00973 | 0.659x | 21703 / 17753 |
| D | alarm_queue | 8000 | binary_heap | 0.05075 | linear_scan | 1.785 | 35.2x | 22552238 / 22552238 |
| E | phrase_search | 200000 | kmp | 0.02025 | naive_scan | 0.1441 | 7.11x | 0 / 0 |
| E | report_compare | 1024 | edit_dp_full_table_script | 0.1267 | edit_dp_two_rows | 0.1235 | 0.975x | 91 / 91 |
| E | compact_code | 200000 | huffman | 0.009491 | fixed_length | 0.001199 | 0.126x | 865081 / 1200000 |
| F | cable_layout | 8000 | kruskal_union_find | 0.06409 | prim_binary_heap | 0.08086 | 1.26x | 236237 / 236237 |
| G | matrix_chain | 256 | matrix_chain_dp | 0.3336 | - | - | - | 1351198 / - |
| G | matrix_chain_small | 16 | matrix_chain_dp | 0.0001173 | plain_recursion | 4.521 | 3.85e+04x | 495439 / 495439 |
| G | drum_cut | 2000 | rod_cut_dp | 0.2617 | - | - | - | 14493 / - |
| G | drum_cut_small | 14 | rod_cut_dp | 2.71e-05 | plain_recursion | 0.006351 | 234x | 147 / 147 |
| H | tour | 16 | held_karp | 0.4481 | nearest_neighbor | 4e-05 | 8.93e-05x | 8416 / 9550 |
| H | sensor_cover | 196 | bounded_search_tree | 0.9121 | max_degree_greedy | 0.001604 | 0.00176x | 57 / 57 |
| H | safety_rules | 55 | dpll | 0.002635 | brute_force | DNF | - | 1 / - |
| H | rations | 325 | subset_sum_dp | 0.08737 | descending_value_greedy | 0.0005988 | 0.00685x | 1 / 0 |
| I | closest_sites | 4000 | divide_and_conquer | 0.02942 | all_pairs | 2.822 | 95.9x | 1 / 1 |
| I | long_multiplication | 4096 | karatsuba | 0.1746 | grade_school | 0.7835 | 4.49x | 8192 / 8192 |

## Growth fits

| Experiment | Algorithm | Fit | Measured | 95% CI | R^2 | Predicted | Relative error |
|---|---|---|---:|---|---:|---:|---:|
| cargo_load | knapsack_dp | slope | 2.0308 | [1.8813, 2.1803] | 0.9984 | 2.0 | 0.0154 |
| cargo_load | ratio_greedy | slope | 1.1215 | [1.0482, 1.1949] | 0.9987 | 1.1 | 0.0196 |
| route_planning | bfs_fewest_roads | slope | 1.0367 | [0.8724, 1.2011] | 0.9926 | 1.1 | 0.0575 |
| route_planning | dijkstra_binary_heap | slope | 1.1434 | [1.1296, 1.1571] | 1.0 | 1.1 | 0.0394 |
| rescue_windows | earliest_finish_greedy | slope | 1.1093 | [1.056, 1.1625] | 0.9993 | 1.1 | 0.0084 |
| rescue_windows | weighted_interval_dp | slope | 1.1165 | [1.096, 1.1369] | 0.9999 | 1.1 | 0.015 |
| alarm_queue | binary_heap | slope | 1.1658 | [1.1411, 1.1905] | 0.9999 | 1.1 | 0.0598 |
| alarm_queue | linear_scan | slope | 1.9317 | [1.8709, 1.9925] | 0.9997 | 2.0 | 0.0342 |
| compact_code | fixed_length | slope | 0.9875 | [0.8057, 1.1692] | 0.9901 | 1.0 | 0.0125 |
| compact_code | huffman | slope | 0.9751 | [0.9244, 1.0258] | 0.9992 | 1.0 | 0.0249 |
| phrase_search | kmp | slope | 0.8507 | [0.6747, 1.0268] | 0.9875 | 1.0 | 0.1493 |
| phrase_search | naive_scan | slope | 0.6792 | [0.274, 1.0843] | 0.9046 | 1.0 | 0.3208 |
| report_compare | edit_dp_full_table_script | slope | 2.0652 | [1.9568, 2.1737] | 0.9992 | 2.0 | 0.0326 |
| report_compare | edit_dp_two_rows | slope | 2.0642 | [1.9863, 2.1421] | 0.9996 | 2.0 | 0.0321 |
| cable_layout | kruskal_union_find | slope | 1.1131 | [1.0898, 1.1363] | 0.9999 | 1.1 | 0.0119 |
| cable_layout | prim_binary_heap | slope | 1.1519 | [1.1287, 1.1752] | 0.9999 | 1.1 | 0.0472 |
| drum_cut | rod_cut_dp | slope | 2.0299 | [1.9692, 2.0906] | 0.9997 | 2.0 | 0.015 |
| drum_cut_small | plain_recursion | base | 1.9508 | [1.8569, 2.0494] | 0.9984 | 2.0 | 0.0246 |
| drum_cut_small | rod_cut_dp | base | 1.1514 | [1.1142, 1.1898] | 0.9842 | - | - |
| matrix_chain | matrix_chain_dp | slope | 2.8622 | [2.712, 3.0123] | 0.9992 | 3.0 | 0.0459 |
| matrix_chain_small | matrix_chain_dp | base | 1.2757 | [1.2019, 1.354] | 0.9826 | - | - |
| matrix_chain_small | plain_recursion | base | 2.9821 | [2.9204, 3.0451] | 0.9999 | 3.0 | 0.006 |
| rations | descending_value_greedy | slope | 1.1845 | [1.1419, 1.227] | 0.9996 | 1.1 | 0.0768 |
| rations | subset_sum_dp | slope | 3.0284 | [1.3718, 4.6851] | 0.9186 | 2.0 | 0.5142 |
| safety_rules | brute_force | base | 1.9853 | [1.9019, 2.0723] | 1.0 | 2.0 | 0.0074 |
| safety_rules | dpll | base | 1.0818 | [1.0747, 1.089] | 0.9979 | - | - |
| sensor_cover | bounded_search_tree | base | 1.0509 | [1.0287, 1.0736] | 0.9481 | 1.05 | 0.0009 |
| sensor_cover | max_degree_greedy | base | 1.022 | [1.0062, 1.038] | 0.8681 | - | - |
| tour | held_karp | base | 2.3545 | [2.2728, 2.4391] | 0.9995 | 2.4 | 0.019 |
| tour | nearest_neighbor | base | 1.1745 | [1.141, 1.2089] | 0.9905 | - | - |
| closest_sites | all_pairs | slope | 2.0264 | [1.9478, 2.1051] | 0.9996 | 2.0 | 0.0132 |
| closest_sites | divide_and_conquer | slope | 1.1389 | [1.0784, 1.1994] | 0.9992 | 1.15 | 0.0096 |
| long_multiplication | grade_school | slope | 2.0537 | [1.9677, 2.1398] | 0.9995 | 2.0 | 0.0269 |
| long_multiplication | karatsuba | slope | 1.6437 | [1.58, 1.7075] | 0.9996 | 1.58 | 0.0403 |
