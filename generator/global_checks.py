
import hashlib
import json


def module_fingerprint(case_data, module_name):
    value = case_data[module_name]
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def check_unique_cases(cases):
    """
    Check that modules with at least eight records
    do not repeat identically across cases.
    """

    module_names = [
        "crates",
        "locations",
        "roads",
        "waves",
        "radio_log",
        "radio_patterns",
        "windows",
        "incidents",
        "sites",
        "pipeline_dims",
        "drum_prices",
        "sensor_edges",
        "safety_rules",
        "rations",
    ]

    errors = []

    for module_name in module_names:
        fingerprints = {}

        for case in cases:
            if len(case[module_name]) < 8:
                continue

            fingerprint = module_fingerprint(case, module_name)
            case_id = case["cases"]["case_id"]

            if fingerprint in fingerprints:
                errors.append(
                    f"{module_name} repeated in {case_id} "
                    f"and {fingerprints[fingerprint]}"
                )
            else:
                fingerprints[fingerprint] = case_id

    return errors


def check_safety_density(cases):
    """
    For M and L cases, check rules per safety variable.
    """

    ratios = []

    for case in cases:
        row = case["cases"]

        if row["tier"] not in ("M", "L"):
            continue

        variable_count = row["safety_vars"]
        rule_count = len(case["safety_rules"])
        ratio = rule_count / variable_count

        ratios.append(ratio)

        if not 2.5 <= ratio <= 6.0:
            return [
                f"{row['case_id']}: safety density {ratio:.2f} "
                "is outside 2.5-6.0"
            ]

    return []


def check_global_variety(cases):
    errors = []

    if len(cases) != 50:
        errors.append(f"Expected 50 cases, found {len(cases)}")

    errors.extend(check_unique_cases(cases))
    errors.extend(check_safety_density(cases))

    greedy_cases = 0
    for case in cases:
        if case["cases"]["tier"] != "S":
            continue
        capacity = case["cases"]["capacity"]
        dp = [0] * (capacity + 1)
        for crate in case["crates"]:
            for room in range(capacity, crate["weight"] - 1, -1):
                dp[room] = max(dp[room], dp[room-crate["weight"]] + crate["value"])
        remaining = capacity
        greedy = 0
        for crate in sorted(case["crates"], key=lambda row: row["value"] / row["weight"], reverse=True):
            if crate["weight"] <= remaining:
                greedy += crate["value"]
                remaining -= crate["weight"]
        greedy_cases += greedy < dp[capacity]
    if greedy_cases < 5:
        errors.append(f"Only {greedy_cases} Tier S cases defeat value/kg greedy")

    route_cases = 0
    for case in cases:
        if not 5 <= case["cases"]["case_no"] <= 9:
            continue
        edges = {frozenset((row["u"], row["v"])): row for row in case["roads"]}
        direct = edges.get(frozenset((0, 2)))
        first = edges.get(frozenset((0, 1)))
        second = edges.get(frozenset((1, 2)))
        if direct and first and second and direct["minutes"] >= 1.5 * (first["minutes"] + second["minutes"]):
            route_cases += 1
    if route_cases < 5:
        errors.append(f"Only {route_cases} Tier S cases have an expensive fewest-road route")

    return errors

