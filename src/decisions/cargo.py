"""Module A, relief inventory: exact 0/1 knapsack and ratio-greedy baseline.

Problem: n crates with integer weight w_i and value v_i, capacity W. Choose a
subset of total weight at most W with maximum total value.

* Primary: bottom-up 0/1 knapsack DP, O(nW) time, O(nW) bytes for the choice
  table (needed to reconstruct the crates). ``ops`` = table cells computed.
* Baseline: ratio greedy, O(n log n). Crates are ordered by exact value/weight
  descending, ties by crate_id (Section 4.4: cross-multiplication, never a
  float), and taken while they fit. ``ops`` = sort comparisons + moves plus
  items examined.
"""

from src.decisions.common import OpCounter, merge_sort, ratio_key


def _check(crates, capacity):
    if not isinstance(capacity, int) or capacity < 0:
        raise ValueError("Capacity must be a nonnegative integer")
    for crate in crates:
        if crate["weight"] <= 0 or crate["value"] < 0:
            raise ValueError("Crate weight must be positive and value nonnegative")


def solve_knapsack(crates, capacity):
    _check(crates, capacity)
    ordered = merge_sort(crates, key=lambda crate: crate["crate_id"])
    values = [0] * (capacity + 1)
    choices = []
    cells = 0
    for crate in ordered:
        weight, value = crate["weight"], crate["value"]
        if weight > capacity:
            choices.append(None)
            continue
        # Row update from the previous row only, so each crate is used once:
        # best[r] = max(best[r], best[r - weight] + value) for r >= weight.
        previous = values
        pairs = list(zip(previous[weight:], previous))
        choices.append(bytes(take + value > skip for skip, take in pairs))
        values = previous[:weight] + [skip if skip >= take + value else take + value for skip, take in pairs]
        cells += capacity + 1 - weight
    selected, room = [], capacity
    for crate, chosen in zip(reversed(ordered), reversed(choices)):
        if chosen is not None and room >= crate["weight"] and chosen[room - crate["weight"]]:
            selected.append(crate["crate_id"])
            room -= crate["weight"]
    selected.reverse()
    chosen_set = set(selected)
    return {
        "value": values[capacity],
        "weight": sum(crate["weight"] for crate in ordered if crate["crate_id"] in chosen_set),
        "crate_ids": selected,
        "ops": cells,
    }


def greedy_value_per_weight(crates, capacity):
    _check(crates, capacity)
    ops = OpCounter()
    remaining, chosen, value, weight = capacity, [], 0, 0
    for crate in merge_sort(crates, key=ratio_key, ops=ops):
        ops.add(1)
        if crate["weight"] <= remaining:
            remaining -= crate["weight"]
            chosen.append(crate["crate_id"])
            value += crate["value"]
            weight += crate["weight"]
    return {"value": value, "weight": weight, "crate_ids": chosen, "ops": ops.count}
