"""Exact 0/1 knapsack and value-per-weight greedy baseline."""


def solve_knapsack(crates, capacity):
    if capacity < 0:
        raise ValueError("Capacity must be nonnegative")
    values = [0] * (capacity + 1)
    decisions = []
    ordered = sorted(crates, key=lambda x: x["crate_id"])
    for crate in ordered:
        weight, value = crate["weight"], crate["value"]
        if weight <= 0 or value < 0:
            raise ValueError("Crate weight must be positive and value nonnegative")
        chosen = 0
        if weight <= capacity:
            for room in range(capacity, weight - 1, -1):
                candidate = values[room - weight] + value
                if candidate > values[room]:
                    values[room] = candidate
                    chosen |= 1 << room
        decisions.append(chosen)
    selected = []
    room = capacity
    for crate, chosen in zip(reversed(ordered), reversed(decisions)):
        if (chosen >> room) & 1:
            selected.append(crate["crate_id"])
            room -= crate["weight"]
    selected.reverse()
    return {"value": values[capacity], "weight": sum(x["weight"] for x in ordered if x["crate_id"] in set(selected)), "crate_ids": selected}


def greedy_value_per_weight(crates, capacity):
    remaining = capacity
    chosen = []
    for crate in sorted(crates, key=lambda x: (-(x["value"] / x["weight"]), x["crate_id"])):
        if crate["weight"] <= remaining:
            remaining -= crate["weight"]
            chosen.append(crate["crate_id"])
    lookup = {x["crate_id"]: x for x in crates}
    return {"value": sum(lookup[i]["value"] for i in chosen), "weight": sum(lookup[i]["weight"] for i in chosen), "crate_ids": chosen}

