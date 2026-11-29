
import math


def apply_trap(case_no, case_data):
    crates = case_data["crates"]

    if case_no == 46:
        # At least three monotonic fields:
        # value, expiry, serial and value/weight.
        # Weight stays within the required 1-20 range.
        crates.sort(key=lambda x: x["crate_id"])

        for index, crate in enumerate(crates):
            crate["weight"] = 1
            crate["value"] = 10 + min(index, 90)
            crate["expiry"] = min(index, 999)
            crate["serial"] = 10_000_000 + index
	# Recalculate capacity after changing all crate weights to 1.
        case_data["cases"]["capacity"] = max(
            1,
            int(len(crates) * 0.50)
        )

    elif case_no == 47:
        if len(crates) < 12:
            raise ValueError("Trap 47 requires at least 12 crates")

        for crate in crates:
            crate["weight"] = 20
            crate["value"] = 10

        crates[0].update({"weight": 10, "value": 50})
        crates[1].update({"weight": 20, "value": 100})
        case_data["cases"]["capacity"] = max(1, (sum(x["weight"] for x in crates) + 9) // 10)

    elif case_no == 48:
        # Add an expensive one-road shortcut from node 0 to node 2.
        # The two-road route 0 -> 1 -> 2 costs much less.
        locations = case_data["locations"]

        if len(locations) < 500:
            raise ValueError("Trap 48 needs at least 500 locations")

        next_road_no = max(
            road["road_no"] for road in case_data["roads"]
        ) + 1

        case_data["roads"].append({
            "road_no": next_road_no,
            "u": 0,
            "v": 2,
            "minutes": 60,
            "cable": 100,
        })

    elif case_no == 49:
        # A one-symbol block repeated throughout the log.
        parts = case_data["radio_log"]
        total = sum(len(x["text"]) for x in parts)
        repeated = "A" * total

        cursor = 0
        for part in parts:
            size = len(part["text"])
            part["text"] = repeated[cursor:cursor + size]
            cursor += size

        patterns = case_data["radio_patterns"]

        # Four present patterns and one absent pattern.
        for index, pattern in enumerate(patterns):
            if index == 4:
                pattern["pattern"] = "B" * 20
                pattern["count"] = 0
            else:
                length = len(pattern["pattern"])
                pattern["pattern"] = "A" * length
                pattern["count"] = max(0, total - length + 1)

    return case_data


def apply_global_challenges(case_no, case_data):
    """Plant five small-instance cargo and weighted-routing counterexamples."""
    if case_no < 5:
        crates = case_data["crates"]
        for crate in crates:
            crate["weight"], crate["value"] = 20, 10
        crates[0].update({"weight": 10, "value": 50})
        crates[1].update({"weight": 20, "value": 100})
        total = sum(crate["weight"] for crate in crates)
        case_data["cases"]["capacity"] = max(1, (total + 9) // 10)

    if 5 <= case_no <= 9:
        roads = case_data["roads"]
        for u, v, minutes in ((0, 1, 1), (1, 2, 1), (0, 2, 60)):
            existing = next((r for r in roads if {r["u"], r["v"]} == {u, v}), None)
            if existing:
                existing["minutes"] = minutes
            else:
                roads.append({"road_no": max((r["road_no"] for r in roads), default=-1) + 1, "u": u, "v": v, "minutes": minutes, "cable": 100})
        case_data["locations"][2]["type"] = "S"
        case_data["cases"]["target_0"] = 2
        # Scenario 4 has a density floor; add unrelated roads without
        # changing the planted routes between locations 0, 1 and 2.
        if case_data["cases"]["scenario"] == 4:
            n = len(case_data["locations"])
            used = {tuple(sorted((r["u"],r["v"]))) for r in roads}
            for u in range(3, n):
                for v in range(u + 1, n):
                    if len(roads) >= math.ceil(1.75*n): break
                    if (u,v) not in used:
                        used.add((u,v)); roads.append({"road_no": max(r["road_no"] for r in roads)+1, "u":u,"v":v,"minutes":20,"cable":100})
                if len(roads) >= math.ceil(1.75*n): break
    return case_data

