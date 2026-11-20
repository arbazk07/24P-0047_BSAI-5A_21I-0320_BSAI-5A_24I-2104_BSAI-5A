"""Campaign coordinator: the seven-day campaign (Section 7.4) and module report.

Seven-day campaign. Seven days are played on one master case. Each day the
player starts at the HQ (location 0). The calendar (Section 7.4):

  Day 1 Normal            no change                              open        target_0
  Day 2 Storm             minutes x1.5 rounded up; tools (cat 3)  wave 0      target_1
                          x2; alarm of priority 9 at tick 0
  Day 3 Food shortage     food (cat 0) x2                         wave 1      target_2
  Day 4 Dangerous area    every penalty >= 2 doubled              wave 2      target_0
  Day 5 Medical emergency medicine (cat 2) x3; alarm of priority  wave 3      target_1
                          10 at tick 0
  Day 6 Flood             no change                               all waves   target_2
                                                                  (and stays)
  Day 7 Evacuation        no loading; one-way trip HQ->target_0   all waves   target_0

"Wave i" means wave (i mod number of waves); values are floor(base *
multiplier). Each day, the coordinator applies the changes, checks whether
the destination is reachable (otherwise the trip is skipped), chooses the
route (B), loads the truck on days 1 to 6 only if the trip is made (A),
chooses rescue windows, excluding those whose window_id + day is divisible by
5 (C), releases the alarm stream one alarm per tick (D) and lays cable over
the locations reachable today (F). The baseline of every module runs on the
same day and the differences are reported. Every output is checked against
its invariants before it is accepted.

Trip cost: days 1 to 6 are round trips (HQ -> destination -> HQ, each leg
the cheapest directed route); day 7 is the one-way evacuation trip.

Module report. ``run_case`` runs every module once on a case's unmodified
data and compares tier S results with the release's certified claims; it is
used for bounded or full streaming runs over the release.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from time import perf_counter_ns

from src.data_loader import GROUP_SEED, iter_master_cases, load_cases, seed_sample_ids
from src.decisions.alarms import fifo_alarms, linear_scan_alarms, prioritize_alarms
from src.decisions.cable import kruskal, prim, spans
from src.decisions.cargo import greedy_value_per_weight, solve_knapsack
from src.decisions.operations import (
    assignment_satisfies, greedy_rations, greedy_vertex_cover, is_vertex_cover,
    nearest_neighbor_tour, solve_safety_rules, solve_tour, solve_vertex_cover,
    subset_sum_rations, tour_length,
)
from src.decisions.pipeline import matrix_chain_order, rod_cut
from src.decisions.radio import edit_script, fixed_length_code, huffman_code, is_prefix_free, kmp_search, apply_script
from src.decisions.routing import dijkstra, fewest_roads
from src.decisions.scheduling import compatible, earliest_finish_greedy, weighted_interval_schedule
from src.decisions.serials import closest_pair, karatsuba_multiply, serial_numbers
from src.validation import require_valid_dataset

ROOT = Path(__file__).resolve().parents[1]
MASTER_RELEASE = ROOT / "data" / "master_release_v1.zip"
# The official Phase 2 source is the master release; the Phase 1 workbook is
# only a fallback for checkouts that do not include the release ZIP.
DEFAULT_DATASET = MASTER_RELEASE if MASTER_RELEASE.is_file() else ROOT / "data" / "cases.xlsx"

CALENDAR = [
    {"day": 1, "event": "Normal", "wave": None, "target": 0},
    {"day": 2, "event": "Storm", "wave": 0, "target": 1, "minutes_x1_5": True, "multipliers": {3: 2}, "alarm": 9},
    {"day": 3, "event": "Food shortage", "wave": 1, "target": 2, "multipliers": {0: 2}},
    {"day": 4, "event": "Dangerous area", "wave": 2, "target": 0, "double_penalties": True},
    {"day": 5, "event": "Medical emergency", "wave": 3, "target": 1, "multipliers": {2: 3}, "alarm": 10},
    {"day": 6, "event": "Flood", "wave": "all", "target": 2},
    {"day": 7, "event": "Evacuation", "wave": "all", "target": 0, "no_loading": True, "one_way": True},
]


class InvariantError(AssertionError):
    """An output broke its contract; the campaign refuses to accept it."""


def _require(condition, message):
    if not condition:
        raise InvariantError(message)


# -------------------------------------------------------------- the world
def day_world(case, spec):
    """Apply one calendar day to the case and return that day's inputs."""
    waves = {}
    for row in case["waves"]:
        waves.setdefault(row["wave_no"], []).append(row["road_no"])
    wave_ids = sorted(waves)
    if spec["wave"] is None:
        closed, wave_used = [], None
    elif spec["wave"] == "all":
        closed, wave_used = sorted(r for ids in waves.values() for r in ids), "all"
    else:
        wave_used = wave_ids[spec["wave"] % len(wave_ids)] if wave_ids else None
        closed = sorted(waves.get(wave_used, []))
    roads = case["roads"]
    if spec.get("minutes_x1_5"):
        roads = [{**road, "minutes": (3 * road["minutes"] + 1) // 2} for road in roads]  # ceil(1.5 m)
    locations = case["locations"]
    if spec.get("double_penalties"):
        locations = [{**loc, "penalty": loc["penalty"] * 2 if loc["penalty"] >= 2 else loc["penalty"]} for loc in locations]
    multipliers = spec.get("multipliers", {})
    crates = [{**crate, "value": crate["value"] * multipliers.get(crate["cat"], 1)} for crate in case["crates"]]
    incidents = list(case["incidents"])
    added = None
    if spec.get("alarm"):
        added = {"alarm_id": max((a["alarm_id"] for a in incidents), default=0) + 1, "tick": 0, "priority": spec["alarm"]}
        incidents.append(added)
    windows = [row for row in case["windows"] if (row["window_id"] + spec["day"]) % 5 != 0]
    return {
        "roads": roads, "locations": locations, "crates": crates, "incidents": incidents,
        "windows": windows, "closed": closed, "wave": wave_used, "added_alarm": added,
        "destination": case["case"][f"target_{spec['target']}"],
        "unavailable_windows": len(case["windows"]) - len(windows),
    }


# ---------------------------------------------------------- one campaign day
def _check_route(route, roads, closed, destination):
    if route["cost"] is None:
        return
    open_roads = {road["road_no"]: road for road in roads if road["road_no"] not in set(closed)}
    path = route["path"]
    _require(path[0] == 0 and path[-1] == destination, "route does not run from the HQ to the destination")
    for (a, b), road_no in zip(zip(path, path[1:]), route["road_nos"]):
        road = open_roads.get(road_no)
        _require(road is not None and {road["u"], road["v"]} == {a, b}, f"route uses closed or wrong road {road_no}")


def play_day(case, spec):
    world = day_world(case, spec)
    capacity = case["case"]["capacity"]
    destination = world["destination"]
    checks = []

    # B: route out (and back, except on the one-way evacuation day)
    out = dijkstra(world["locations"], world["roads"], 0, world["closed"])
    out_bfs = fewest_roads(world["locations"], world["roads"], 0, world["closed"])
    route = out["paths"][destination]
    hop = out_bfs["paths"][destination]
    reachable = route["cost"] is not None
    _require(set(out["reachable"]) == set(out_bfs["reachable"]), "Dijkstra and BFS disagree on reachability")
    _check_route(route, world["roads"], world["closed"], destination)
    checks.append("route uses only open roads from HQ to destination")
    back = back_bfs = None
    if reachable and not spec.get("one_way"):
        back = dijkstra(world["locations"], world["roads"], destination, world["closed"])["paths"][0]
        back_bfs = fewest_roads(world["locations"], world["roads"], destination, world["closed"])["paths"][0]
    trip_cost = None if not reachable else route["cost"] + (back["cost"] if back else 0)
    bfs_cost = None if not reachable else hop["cost"] + (back_bfs["cost"] if back_bfs else 0)
    if reachable:
        _require(trip_cost <= bfs_cost, "cheapest route costs more than the fewest-roads route")
        checks.append("cheapest route never costs more than the fewest-roads route")

    # A: load the truck (days 1-6, only if the trip is made)
    loading = None
    if reachable and not spec.get("no_loading"):
        load = solve_knapsack(world["crates"], capacity)
        greedy = greedy_value_per_weight(world["crates"], capacity)
        _require(load["weight"] <= capacity and greedy["weight"] <= capacity, "load exceeds capacity")
        _require(load["value"] >= greedy["value"], "exact load is worse than the greedy load")
        checks.append("loads respect the capacity; exact load >= greedy load")
        loading = {
            "value": load["value"], "weight": load["weight"], "crates": len(load["crate_ids"]),
            "baseline_value": greedy["value"], "baseline_crates": len(greedy["crate_ids"]),
            "value_gap": load["value"] - greedy["value"],
            "baseline_share_of_optimum": round(greedy["value"] / load["value"], 4) if load["value"] else None,
        }

    # C: rescue windows (windows with (window_id + day) % 5 == 0 unavailable)
    best = weighted_interval_schedule(world["windows"], "value")
    most = weighted_interval_schedule(world["windows"], "count")
    greedy_windows = earliest_finish_greedy(world["windows"])
    lookup = {row["window_id"]: row for row in world["windows"]}
    for chosen in (best, most, greedy_windows):
        rows = [lookup[window_id] for window_id in chosen["window_ids"]]
        _require(compatible(rows), "chosen windows overlap")
        _require(all((row["window_id"] + spec["day"]) % 5 for row in rows), "an unavailable window was chosen")
    _require(most["count"] == greedy_windows["count"], "earliest-finish greedy should reach the maximum count")
    checks.append("windows are pairwise compatible and available today")

    # D: alarm stream, one release per tick
    heap = prioritize_alarms(world["incidents"])
    scan = linear_scan_alarms(world["incidents"])
    fifo = fifo_alarms(world["incidents"])
    _require(heap["release_order"] == scan["release_order"], "heap and scan release orders differ")
    _require(len(set(heap["release_ticks"])) == len(heap["release_ticks"]), "two alarms released in one tick")
    checks.append("one alarm per tick, identical urgency order from heap and scan")
    alarms = {
        "count": heap["count"], "first_released": heap["release_order"][:5],
        "added_alarm": world["added_alarm"], "last_release_tick": heap["last_tick"],
        "priority_weighted_wait": heap["priority_weighted_wait"], "max_wait": heap["max_wait"],
        "heap_ops": heap["ops"], "scan_ops": scan["ops"],
        "fifo_priority_weighted_wait": fifo["priority_weighted_wait"],
    }

    # F: cable over the locations reachable today
    cable = kruskal(len(case["locations"]), world["roads"], 0, world["closed"])
    cable_base = prim(len(case["locations"]), world["roads"], 0, world["closed"])
    _require(cable["cost"] == cable_base["cost"], "Kruskal and Prim cable costs differ")
    _require(spans(cable["reachable"], world["roads"], cable["road_nos"]), "cable does not span the reachable locations")
    checks.append("cable connects every reachable location (Kruskal = Prim)")

    return {
        "day": spec["day"], "event": spec["event"],
        "input": {
            "destination": destination, "closed_wave": world["wave"], "closed_roads": len(world["closed"]),
            "value_multipliers": {str(k): v for k, v in spec.get("multipliers", {}).items()},
            "minutes_x1_5": bool(spec.get("minutes_x1_5")), "penalties_doubled": bool(spec.get("double_penalties")),
            "unavailable_windows": world["unavailable_windows"], "alarms": len(world["incidents"]),
        },
        "outcome": "trip made" if reachable else "trip skipped: destination unreachable",
        "route": {
            "reachable_locations": len(out["reachable"]),
            "out_cost": route["cost"], "out_roads": len(route["road_nos"]), "path_head": route["path"][:12],
            "back_cost": back["cost"] if back else None, "trip_cost": trip_cost,
            "baseline_fewest_roads_trip_cost": bfs_cost, "baseline_out_roads": hop["roads"],
            "cost_gap": None if trip_cost is None else bfs_cost - trip_cost,
        },
        "loading": loading,
        "windows": {
            "available": len(world["windows"]), "best_value": best["value"], "best_value_count": best["count"],
            "max_count": most["count"], "baseline_greedy_count": greedy_windows["count"],
            "baseline_greedy_value": greedy_windows["value"], "value_gap": best["value"] - greedy_windows["value"],
        },
        "alarms": alarms,
        "cable": {"reachable": len(cable["reachable"]), "cost": cable["cost"], "roads": len(cable["road_nos"])},
        "constraints_checked": checks,
    }


def seven_day_campaign(case):
    days = [play_day(case, spec) for spec in CALENDAR]
    delivered = sum(day["loading"]["value"] for day in days if day["loading"])
    baseline_delivered = sum(day["loading"]["baseline_value"] for day in days if day["loading"])
    return {
        "case_id": case["case"]["case_id"], "tier": case["case"]["tier"], "scenario": case["case"]["scenario"],
        "provenance": case.get("provenance"), "days": days,
        "totals": {
            "trips_made": sum(day["outcome"] == "trip made" for day in days),
            "trips_skipped": sum(day["outcome"] != "trip made" for day in days),
            "value_delivered": delivered, "baseline_value_delivered": baseline_delivered,
            "route_cost": sum(day["route"]["trip_cost"] or 0 for day in days),
            "baseline_route_cost": sum(day["route"]["baseline_fewest_roads_trip_cost"] or 0 for day in days),
            "window_value": sum(day["windows"]["best_value"] for day in days),
            "baseline_window_value": sum(day["windows"]["baseline_greedy_value"] for day in days),
            "alarm_weighted_wait": sum(day["alarms"]["priority_weighted_wait"] for day in days),
            "fifo_alarm_weighted_wait": sum(day["alarms"]["fifo_priority_weighted_wait"] for day in days),
        },
    }


def campaign_text(result):
    """Readable command-line report for one case's campaign."""
    lines = [f"=== Seven-day campaign, case {result['case_id']} (tier {result['tier']}, scenario {result['scenario']}) ==="]
    for day in result["days"]:
        inp, route = day["input"], day["route"]
        lines.append(f"Day {day['day']} {day['event']}: destination {inp['destination']}, closed wave {inp['closed_wave']} ({inp['closed_roads']} roads), "
                     f"multipliers {inp['value_multipliers'] or '-'}, minutes x1.5={inp['minutes_x1_5']}, penalties doubled={inp['penalties_doubled']}")
        lines.append(f"  outcome: {day['outcome']}; reachable locations {route['reachable_locations']}")
        if route["trip_cost"] is not None:
            lines.append(f"  route: trip cost {route['trip_cost']} (out {route['out_cost']} over {route['out_roads']} roads) vs fewest-roads {route['baseline_fewest_roads_trip_cost']} (gap {route['cost_gap']})")
        if day["loading"]:
            load = day["loading"]
            lines.append(f"  load: value {load['value']} ({load['crates']} crates, {load['weight']} kg) vs ratio greedy {load['baseline_value']} (gap {load['value_gap']})")
        w, a = day["windows"], day["alarms"]
        lines.append(f"  windows: best value {w['best_value']} ({w['best_value_count']} windows), most windows {w['max_count']}; greedy {w['baseline_greedy_count']} windows worth {w['baseline_greedy_value']}")
        lines.append(f"  alarms: {a['count']} released one per tick, weighted wait {a['priority_weighted_wait']} (FIFO {a['fifo_priority_weighted_wait']}); heap ops {a['heap_ops']} vs scan ops {a['scan_ops']}")
        lines.append(f"  cable: {day['cable']['roads']} roads, cost {day['cable']['cost']} over {day['cable']['reachable']} reachable locations")
        lines.append(f"  checked: {'; '.join(day['constraints_checked'])}")
    t = result["totals"]
    lines.append(f"Totals: trips {t['trips_made']} made / {t['trips_skipped']} skipped; value {t['value_delivered']} vs greedy {t['baseline_value_delivered']}; "
                 f"route cost {t['route_cost']} vs fewest-roads {t['baseline_route_cost']}; window value {t['window_value']} vs greedy {t['baseline_window_value']}")
    return "\n".join(lines)


# ------------------------------------------------------------ module report
def _timed(timings, name, action):
    started = perf_counter_ns()
    value = action()
    timings[name] = perf_counter_ns() - started
    return value


def _check_claims(claims, cargo, windows_by_count, windows_by_value, drums, tour, cover):
    """Compare with certified tier S claims; ``None`` marks heuristic output."""
    if not claims:
        return {}
    return {
        "cargo_opt": cargo["value"] == claims["cargo_opt"],
        "window_count_opt": windows_by_count["objective"] == claims["window_count_opt"],
        "window_value_opt": windows_by_value["objective"] == claims["window_value_opt"],
        "drum_opt": drums["revenue"] == claims["drum_opt"],
        "tour_opt": tour["length"] == claims["tour_opt"] if tour["optimal"] else None,
        "cover_min": cover["size"] == claims["cover_min"] if cover.get("optimal") else None,
    }


def run_case(case):
    """Run every module once on the case's unmodified (day 1) data."""
    metadata, timings, warnings = case["case"], {}, []
    cargo = _timed(timings, "A_knapsack", lambda: solve_knapsack(case["crates"], metadata["capacity"]))
    cargo_base = _timed(timings, "A_ratio_greedy", lambda: greedy_value_per_weight(case["crates"], metadata["capacity"]))
    if cargo_base["value"] < cargo["value"]:
        warnings.append(f"ratio greedy load loses {cargo['value'] - cargo_base['value']} value units")
    targets = [metadata[f"target_{i}"] for i in range(3)]
    routes = _timed(timings, "B_dijkstra", lambda: dijkstra(case["locations"], case["roads"]))
    hops = _timed(timings, "B_bfs", lambda: fewest_roads(case["locations"], case["roads"]))
    route_rows = []
    for target in targets:
        best, hop = routes["paths"][target], hops["paths"][target]
        route_rows.append({"target": target, "cost": best["cost"], "roads": len(best["road_nos"]), "fewest_roads": hop["roads"], "fewest_roads_cost": hop["cost"]})
        if best["cost"] is None:
            warnings.append(f"target {target} is unreachable")
        elif hop["cost"] > best["cost"]:
            warnings.append(f"fewest-roads route to target {target} costs {hop['cost']} versus {best['cost']}")
    by_value = _timed(timings, "C_dp_value", lambda: weighted_interval_schedule(case["windows"], "value"))
    by_count = _timed(timings, "C_dp_count", lambda: weighted_interval_schedule(case["windows"], "count"))
    greedy_windows = _timed(timings, "C_earliest_finish", lambda: earliest_finish_greedy(case["windows"]))
    alarms = _timed(timings, "D_heap", lambda: prioritize_alarms(case["incidents"]))
    alarm_scan = _timed(timings, "D_scan", lambda: linear_scan_alarms(case["incidents"]))
    if alarms["release_order"] != alarm_scan["release_order"]:
        warnings.append("heap and scan alarm release orders disagree")
    text = "".join(row["text"] for row in sorted(case["radio_log"], key=lambda row: row["part"]))
    patterns = []
    for row in sorted(case["radio_patterns"], key=lambda row: row["pattern_no"]):
        found = kmp_search(text, row["pattern"])["positions"]
        patterns.append({"pattern_no": row["pattern_no"], "declared": row["count"], "found": len(found), "first_positions": found[:5]})
        if len(found) != row["count"]:
            warnings.append(f"pattern {row['pattern_no']} declared {row['count']} but found {len(found)}")
    reports = case["radio_reports"]
    edits = _timed(timings, "E_edit_script", lambda: edit_script(reports["report_a"], reports["report_b"]))
    if apply_script(reports["report_a"], edits["script"]) != reports["report_b"]:
        warnings.append("edit script does not reproduce report_b")
    if edits["distance"] > metadata["edit_bound"]:
        warnings.append(f"edit distance {edits['distance']} exceeds edit bound {metadata['edit_bound']}")
    huffman = _timed(timings, "E_huffman", lambda: huffman_code(text))
    fixed = fixed_length_code(text)
    cable = _timed(timings, "F_kruskal", lambda: kruskal(len(case["locations"]), case["roads"]))
    cable_base = _timed(timings, "F_prim", lambda: prim(len(case["locations"]), case["roads"]))
    if cable["cost"] != cable_base["cost"]:
        warnings.append("Kruskal and Prim cable costs disagree")
    pipeline = _timed(timings, "G_matrix_chain", lambda: matrix_chain_order(case["pipeline_dims"]))
    drums = _timed(timings, "G_rod_cut", lambda: rod_cut(case["drum_prices"]))
    tour = _timed(timings, "H_tour", lambda: solve_tour(case["sites"]))
    tour_base = nearest_neighbor_tour(case["sites"])
    cover = _timed(timings, "H_cover", lambda: solve_vertex_cover(case["sensor_edges"], metadata["sensor_nodes"], metadata["sensor_k"], budget=20_000))
    cover_base = greedy_vertex_cover(case["sensor_edges"], metadata["sensor_nodes"])
    safety = _timed(timings, "H_dpll", lambda: solve_safety_rules(case["safety_rules"], metadata["safety_vars"]))
    rations = _timed(timings, "H_subset_sum", lambda: subset_sum_rations(case["rations"], metadata["rations_target"]))
    rations_base = greedy_rations(case["rations"], metadata["rations_target"])
    sites = _timed(timings, "I_closest_pair", lambda: closest_pair(case["sites"]))
    numbers = serial_numbers(case["crates"])
    product = _timed(timings, "I_karatsuba", lambda: karatsuba_multiply(*numbers)) if numbers else None
    for label, ok in (
        ("cover does not touch every sensor edge", is_vertex_cover(case["sensor_edges"], cover["nodes"]) or not cover["nodes"]),
        ("safety assignment breaks a rule", not safety["satisfiable"] or assignment_satisfies(case["safety_rules"], safety["assignment"])),
        ("Huffman code is not prefix-free", is_prefix_free(huffman["code"])),
    ):
        if not ok:
            warnings.append(label)
    if not tour["optimal"]:
        warnings.append(f"tour uses {tour['method']} (heuristic, not certified optimal)")
    if not cover.get("optimal"):
        warnings.append("sensor cover search exceeded its budget; greedy cover is a heuristic")
    elif not cover.get("within_k"):
        warnings.append(f"no sensor cover with at most k = {metadata['sensor_k']} nodes")
    if not safety["satisfiable"]:
        warnings.append("safety rules are unsatisfiable")
    if not rations["feasible"]:
        warnings.append("no ration selection hits the target exactly")
    if rations["feasible"] and not rations_base["feasible"]:
        warnings.append("descending-value ration greedy misses the exact target")
    claim_check = _check_claims(case.get("claims"), cargo, by_count, by_value, drums, tour, cover)
    warnings.extend(f"certified claim mismatch: {name}" for name, ok in claim_check.items() if ok is False)
    return {
        "case_id": metadata["case_id"], "tier": metadata["tier"], "scenario": metadata["scenario"],
        "provenance": case.get("provenance"), "claims_check": claim_check,
        "A_cargo": {"value": cargo["value"], "weight": cargo["weight"], "crates": len(cargo["crate_ids"]), "baseline_value": cargo_base["value"]},
        "B_routes": {"reachable": len(routes["reachable"]), "targets": route_rows},
        "C_windows": {"best_value": by_value["value"], "max_count": by_count["count"], "baseline_count": greedy_windows["count"], "baseline_value": greedy_windows["value"]},
        "D_alarms": {"count": alarms["count"], "first_released": alarms["release_order"][:10], "priority_weighted_wait": alarms["priority_weighted_wait"], "heap_ops": alarms["ops"], "scan_ops": alarm_scan["ops"]},
        "E_radio": {"symbols": len(text), "patterns": patterns, "edit_distance": edits["distance"], "edit_bound": metadata["edit_bound"], "edit_script_head": edits["script"][:10], "huffman_bits": huffman["total_bits"], "fixed_length_bits": fixed["total_bits"]},
        "F_cable": {"cost": cable["cost"], "roads": len(cable["road_nos"]), "reachable": len(cable["reachable"])},
        "G_chain_cut": {"chain_cost": pipeline["cost"], "chain_order": pipeline["order"] if len(pipeline["order"]) <= 400 else pipeline["order"][:400] + "...", "drum_revenue": drums["revenue"], "drum_cuts": drums["cuts"][:20]},
        "H_hard": {
            "tour": {"method": tour["method"], "optimal": tour["optimal"], "length": tour["length"], "baseline_nn_length": tour_base["length"]},
            "cover": {"method": cover["method"], "optimal": cover.get("optimal"), "size": cover["size"], "k": metadata["sensor_k"], "baseline_greedy_size": cover_base["size"]},
            "safety": {"satisfiable": safety["satisfiable"], "search_nodes": safety["ops"]},
            "rations": {"feasible": rations["feasible"], "items": rations["item_ids"], "baseline_feasible": rations_base["feasible"]},
        },
        "I_sites_numbers": {"closest_sites": sites["site_nos"], "squared_distance": sites["squared_distance"], "digits": [len(n) for n in numbers] if numbers else None, "product_digits": len(product["product"]) if product else None, "product_head": product["product"][:40] if product else None},
        "warnings": warnings, "timings_ns": timings,
    }


# ------------------------------------------------------------------ drivers
def _dataset_metadata(path, is_master):
    if not is_master:
        return {"dataset": "phase1_workbook", "source_file": path.name}
    return {
        "dataset": "master_release_v1", "release": "LIFELINE master dataset, release v1 (2026-11-12)",
        "source_file": path.name, "release_cases": 3622, "release_groups": 75,
        "checksums_verified": True,  # require_valid_dataset raised otherwise
    }


def campaign_case_ids(path, seed=GROUP_SEED):
    """Section 4.3 seed sample: the first S, M and L case and the first four
    X cases at positions s mod 7, s mod 7 + 7, ... of each tier. With s = 19
    the four X cases are one of each trap (46, 47, 48, 49)."""
    samples = seed_sample_ids(path, 4, seed)
    return [samples["S"][0], samples["M"][0], samples["L"][0], *samples["X"][:4]]


def run_seven_day(dataset=DEFAULT_DATASET, output_dir=ROOT / "results", case_ids=None):
    dataset, output_dir = Path(dataset), Path(output_dir)
    require_valid_dataset(dataset)
    is_master = dataset.suffix.lower() == ".zip"
    case_ids = list(case_ids) if case_ids else (campaign_case_ids(dataset) if is_master else None)
    cases = load_cases(dataset, case_ids=case_ids)
    target = output_dir / "campaign"
    target.mkdir(parents=True, exist_ok=True)
    for stale in target.glob("*"):
        stale.unlink()
    results, text = [], []
    for case in cases:
        result = {"dataset": _dataset_metadata(dataset, is_master)["dataset"], **seven_day_campaign(case)}
        (target / f"campaign_{result['case_id']}.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        results.append(result)
        text.append(campaign_text(result))
    (target / "campaign_report.txt").write_text("\n\n".join(text) + "\n", encoding="utf-8")
    summary = {
        **_dataset_metadata(dataset, is_master), "seed": GROUP_SEED, "case_ids": [r["case_id"] for r in results],
        "totals": {r["case_id"]: r["totals"] for r in results},
    }
    (target / "campaign_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return results, summary, "\n\n".join(text)


def run_module_report(workbook=DEFAULT_DATASET, output_dir=ROOT / "results", case_ids=None, limit=None):
    """Stream ``run_case`` over the release (NDJSON) or a workbook (JSON)."""
    workbook, output_dir = Path(workbook), Path(output_dir)
    require_valid_dataset(workbook)
    output_dir.mkdir(parents=True, exist_ok=True)
    samples_dir = output_dir / "sample_outputs"
    samples_dir.mkdir(exist_ok=True)
    is_master = workbook.suffix.lower() == ".zip"
    dataset = _dataset_metadata(workbook, is_master)
    cases = iter_master_cases(workbook, case_ids=case_ids, limit=limit) if is_master else iter(load_cases(workbook, case_ids=case_ids, limit=limit))
    report_path = output_dir / ("module_report.ndjson" if is_master else "module_report.json")
    for stale in samples_dir.glob("*_case_*.json"):
        stale.unlink()
    results, found_tiers, run_ids, warning_count, claim_mismatches = [], set(), [], 0, 0
    with report_path.open("w", encoding="utf-8") as handle:
        for case in cases:
            result = {"dataset": dataset["dataset"], **run_case(case)}
            run_ids.append(result["case_id"])
            warning_count += len(result["warnings"])
            claim_mismatches += sum(1 for ok in result["claims_check"].values() if ok is False)
            if is_master:
                handle.write(json.dumps(result, sort_keys=True) + "\n")
            else:
                results.append(result)
            if result["tier"] not in found_tiers:
                (samples_dir / f"{result['tier'].lower()}_case_{result['case_id']}.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
                found_tiers.add(result["tier"])
        if not is_master:
            handle.write(json.dumps(results, indent=2, sort_keys=True) + "\n")
    summary = {
        **dataset, "case_count": len(run_ids), "case_ids": run_ids,
        "selection": {"case_ids": list(case_ids) if case_ids else None, "limit": limit},
        "warning_count": warning_count, "claim_mismatch_count": claim_mismatches,
        "module_report": report_path.name,
        "sample_outputs": sorted(path.name for path in samples_dir.glob("*_case_*.json")),
    }
    (output_dir / "module_report_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return results, summary


def main():
    parser = argparse.ArgumentParser(description="LIFELINE relief-command engine (Phase 2)")
    parser.add_argument("--workbook", "--dataset", dest="dataset", type=Path, default=DEFAULT_DATASET, help="master release ZIP (official) or Phase 1 workbook")
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    parser.add_argument("--case-id", action="append", dest="case_ids", help="case to run; repeat for more")
    parser.add_argument("--limit", type=int, help="module report: run no more than this many cases")
    parser.add_argument("--module-report", action="store_true", help="run every module once per case instead of the seven-day campaign")
    args = parser.parse_args()
    if args.module_report:
        _, summary = run_module_report(args.dataset, args.output, case_ids=args.case_ids, limit=args.limit)
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        _, _, text = run_seven_day(args.dataset, args.output, case_ids=args.case_ids)
        print(text)


if __name__ == "__main__":
    main()
