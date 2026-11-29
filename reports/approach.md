# LIFELINE Phase 1: Data Generation Approach

## 1. From the story to numbers

The generator maps six emergency settings to measurable signals in a 50-case dataset. The case number fixes the scenario and tier, while SHA-256-derived random streams keep every module reproducible and independent. Tier S, M and L use progressively larger ranges; Tier X uses L ranges with trap-specific overrides.

Delta Flood (1) uses a sparse connected road network, at least 40% high-penalty locations, three or more closure waves, and at least 55% Food and Water crates. Mountain Earthquake (2) raises Medicine and Tool crates to at least 45% and keeps mean alarm priority at least six. Coastal Cyclone (3) provides at least 25% shelters, multiple closures, overlapping service windows and a radio log containing the legal alphabet. Urban Flash Flood (4) builds denser roads and adds Rare cargo for M/L cases. Landslide Corridor (5) uses a path-like road network, a distant shelter and a closure on the corridor. Outbreak Camp (6) prioritizes Medicine and Water, short expiry times and a repeated radio symbol.

Tier sizes follow the assignment ranges. Generation uses per-case/per-module random seeds so adding a draw in one component does not silently change the others. The exporter writes plain values to the required 20 worksheet schema; the validator reads the workbook back and checks its contents independently.

## 2. Planted objects and claims

Every case contains a connected road graph, a closure-wave assignment, a radio log split into cells of no more than 10,000 symbols, six patterns with overlapping occurrence counts, two reports, scheduling windows, alarms, sites and a closed tour. The sensor generator first chooses a cover, then constructs edges so every edge touches that cover. Safety literals are generated against a planted binary assignment. Ration values are positive and a 0/1 selection defines the target exactly.

The Tier S claims sheet records computed cargo knapsack, non-overlapping window count/value, rod-cutting, exact closed-tour and minimum sensor-cover optima. The small Tier S instances keep exact methods tractable: dynamic programming for knapsack, weighted interval scheduling and rod cutting; Held-Karp for the short tours; and subset enumeration for minimum cover. The validator separately checks planted feasibility and workbook structure.

## 3. Deliberate traps

Case 19-46 (dock-order) makes weight, value, expiry and serial monotonic in crate order while retaining allowed field ranges. Case 19-47 (best-looking crate) makes a value-per-kilogram greedy choice return no more than 60% of the exact knapsack optimum. Case 19-48 (shortest looks cheapest) adds an expensive direct road alongside a cheap multi-road route. Case 19-49 (near-miss) repeats a short block throughout the radio log, supplies present repeated-symbol patterns and keeps an absent pattern.

## 4. Hard relief decisions

**Delta Flood:** choose cargo under a tight capacity while trading high-value medicine against food/water needs; select safe routes after staged closures when high-penalty locations compete with reachable shelters. **Mountain Earthquake:** prioritize alarms when many urgent events arrive together; balance scarce medicine/tools against uncertain route costs. **Coastal Cyclone:** schedule overlapping deliveries before weather windows close; locate radio patterns across split log cells without missing boundary matches. **Urban Flash Flood:** route through a dense network while minimizing travel time and cable cost; select cargo when rare supplies are valuable but capacity is limited. **Landslide Corridor:** decide whether to reroute or wait after a bridge closure disconnects the far target; compare shortest-hop plans with weighted travel cost. **Outbreak Camp:** deliver medicines and water before expiry; distinguish repeated signal blocks from genuine near-matches while handling high symbol repetition.

The generator produces inputs and known feasible constructions; it does not claim to implement the operational relief algorithms. Phase 2 will compare exact methods with baselines and heuristics on these inputs.

