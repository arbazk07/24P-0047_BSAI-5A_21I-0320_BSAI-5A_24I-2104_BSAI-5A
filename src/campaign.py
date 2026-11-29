"""Coordinate Phase 2 relief decisions for one case or the full campaign.

The coordinator preserves infeasibility and disagreement information as
warnings.  It never alters the Phase 1 workbook or silently substitutes a
different input.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from time import perf_counter_ns

from src.data_loader import load_cases
from src.decisions.alarms import linear_scan_alarms, prioritize_alarms
from src.decisions.cable import kruskal, prim
from src.decisions.cargo import greedy_value_per_weight, solve_knapsack
from src.decisions.operations import (
    greedy_rations,
    solve_safety_rules,
    solve_tour,
    solve_vertex_cover,
    subset_sum_rations,
)
from src.decisions.pipeline import matrix_chain_order, rod_cut
from src.decisions.radio import kmp_occurrences, levenshtein_distance
from src.decisions.routing import dijkstra, fewest_roads
from src.decisions.scheduling import earliest_finish_greedy, weighted_interval_schedule
from src.decisions.serials import (
    closest_serial_pair,
    grade_school_multiply,
    karatsuba_multiply,
)
from src.validation import require_valid_dataset


ROOT = Path(__file__).resolve().parents[1]


def _timed(timings, name, action):
    started = perf_counter_ns()
    value = action()
    timings[name] = perf_counter_ns() - started
    return value


def _closed_roads(case, wave):
    return sorted(
        row["road_no"]
        for row in case["waves"]
        if row["wave_no"] <= wave
    )


def _route_minutes(roads, road_nos):
    lookup = {road["road_no"]: road["minutes"] for road in roads}
    return sum(lookup[road_no] for road_no in road_nos)


def _route_decisions(case, timings, warnings):
    metadata = case["case"]
    node_count = len(case["locations"])
    targets = [metadata[f"target_{index}"] for index in range(3)]
    wave_numbers = sorted({row["wave_no"] for row in case["waves"]})
    phases = [0, *wave_numbers]
    phases = list(dict.fromkeys(phases))
    outputs = []
    for wave in phases:
        closed = _closed_roads(case, wave)
        fastest = _timed(
            timings,
            f"routing_dijkstra_wave_{wave}",
            lambda: dijkstra(node_count, case["roads"], closed_roads=closed),
        )
        fewest = _timed(
            timings,
            f"routing_bfs_wave_{wave}",
            lambda: fewest_roads(node_count, case["roads"], closed_roads=closed),
        )
        target_plans = []
        for target in targets:
            best = fastest[target]
            hop = fewest[target]
            hop_minutes = None if hop["roads"] is None else _route_minutes(case["roads"], hop["road_nos"])
            target_plans.append(
                {
                    "target": target,
                    "fastest": best,
                    "fewest_roads": hop,
                    "fewest_roads_minutes": hop_minutes,
                }
            )
            if best["minutes"] is None:
                warnings.append(f"wave {wave}: target {target} is unreachable")
            elif hop_minutes is not None and hop_minutes > best["minutes"]:
                warnings.append(
                    f"wave {wave}: fewest-road route to target {target} costs "
                    f"{hop_minutes} minutes versus {best['minutes']} minutes"
                )
        outputs.append({"wave": wave, "closed_road_nos": closed, "targets": target_plans})
    return outputs


def _radio_decision(case, timings, warnings):
    text = "".join(row["text"] for row in sorted(case["radio_log"], key=lambda row: row["part"]))
    patterns = []
    for row in sorted(case["radio_patterns"], key=lambda row: row["pattern_no"]):
        positions = _timed(
            timings,
            f"radio_kmp_pattern_{row['pattern_no']}",
            lambda pattern=row["pattern"]: kmp_occurrences(text, pattern),
        )
        count = len(positions)
        patterns.append(
            {
                "pattern_no": row["pattern_no"],
                "pattern": row["pattern"],
                "declared_count": row["count"],
                "computed_count": count,
                "first_positions": positions[:10],
            }
        )
        if count != row["count"]:
            warnings.append(f"radio pattern {row['pattern_no']} has declared count {row['count']} but computed count {count}")
    reports = case["radio_reports"]
    distance = _timed(
        timings,
        "radio_edit_distance",
        lambda: levenshtein_distance(reports["report_a"], reports["report_b"]),
    )
    if distance > case["case"]["edit_bound"]:
        warnings.append(f"radio report distance {distance} exceeds edit bound {case['case']['edit_bound']}")
    return {"symbols": len(text), "patterns": patterns, "edit_distance": distance, "edit_bound": case["case"]["edit_bound"]}


def run_case(case):
    """Run every selected Phase 2 decision algorithm for one loaded case."""
    metadata = case["case"]
    timings, warnings = {}, []
    cargo = _timed(
        timings,
        "cargo_knapsack",
        lambda: solve_knapsack(case["crates"], metadata["capacity"]),
    )
    cargo_baseline = _timed(
        timings,
        "cargo_greedy",
        lambda: greedy_value_per_weight(case["crates"], metadata["capacity"]),
    )
    if cargo_baseline["value"] < cargo["value"]:
        warnings.append(
            f"value-per-weight cargo baseline loses {cargo['value'] - cargo_baseline['value']} value units"
        )

    routes = _route_decisions(case, timings, warnings)

    windows_by_value = _timed(
        timings,
        "windows_weighted_value",
        lambda: weighted_interval_schedule(case["windows"], "value"),
    )
    windows_by_count = _timed(
        timings,
        "windows_weighted_count",
        lambda: weighted_interval_schedule(case["windows"], "count"),
    )
    earliest = _timed(timings, "windows_earliest_finish", lambda: earliest_finish_greedy(case["windows"]))

    alarm_order = _timed(timings, "alarms_heap", lambda: prioritize_alarms(case["incidents"]))
    alarm_baseline = _timed(timings, "alarms_scan", lambda: linear_scan_alarms(case["incidents"]))
    if [row["alarm_id"] for row in alarm_order] != [row["alarm_id"] for row in alarm_baseline]:
        warnings.append("heap and scan alarm dispatch orders disagree")

    radio = _radio_decision(case, timings, warnings)

    cable = _timed(
        timings,
        "cable_kruskal",
        lambda: kruskal(len(case["locations"]), case["roads"]),
    )
    cable_baseline = _timed(
        timings,
        "cable_prim",
        lambda: prim(len(case["locations"]), case["roads"]),
    )
    if not cable["connected"]:
        warnings.append(f"cable network is a forest with {cable['components']} components")
    if cable["cost"] != cable_baseline["cost"]:
        warnings.append("Kruskal and Prim cable costs disagree")

    pipeline = _timed(timings, "pipeline_matrix_chain", lambda: matrix_chain_order(case["pipeline_dims"]))
    drums = _timed(timings, "drums_rod_cut", lambda: rod_cut(case["drum_prices"]))
    tour = _timed(timings, "tour", lambda: solve_tour(case["sites"], exact_limit=10))
    cover = _timed(
        timings,
        "sensor_cover",
        lambda: solve_vertex_cover(case["sensor_edges"], metadata["sensor_nodes"], exact_limit=15),
    )
    safety = _timed(
        timings,
        "safety_dpll",
        lambda: solve_safety_rules(case["safety_rules"], metadata["safety_vars"]),
    )
    rations = _timed(
        timings,
        "rations_subset_sum",
        lambda: subset_sum_rations(case["rations"], metadata["rations_target"]),
    )
    ration_baseline = _timed(
        timings,
        "rations_greedy",
        lambda: greedy_rations(case["rations"], metadata["rations_target"]),
    )
    serials = _timed(timings, "serial_closest_pair", lambda: closest_serial_pair(case["crates"]))
    if serials["serials"]:
        left, right = serials["serials"]
        grade_school = _timed(timings, "serial_grade_school", lambda: grade_school_multiply(left, right))
        karatsuba = _timed(timings, "serial_karatsuba", lambda: karatsuba_multiply(left, right, cutoff_digits=2))
        serials["multiplication"] = {
            "left": left,
            "right": right,
            "grade_school": grade_school,
            "karatsuba": karatsuba,
            "matches": grade_school == karatsuba,
        }
        if grade_school != karatsuba:
            warnings.append("grade-school and Karatsuba serial multiplication disagree")

    if not tour["optimal"]:
        warnings.append("tour is a nearest-neighbor heuristic; its length is not certified optimal")
    if not cover["optimal"]:
        warnings.append("sensor cover is a greedy heuristic; its size is not certified minimum")
    if not safety["satisfiable"]:
        warnings.append("safety rules are unsatisfiable")
    if not rations["feasible"]:
        warnings.append("no exact ration selection was found")
    if rations["feasible"] and not ration_baseline["feasible"]:
        warnings.append("descending-value ration baseline misses the exact target")

    return {
        "case_id": metadata["case_id"],
        "tier": metadata["tier"],
        "scenario": metadata["scenario"],
        "cargo": {"primary": cargo, "baseline": cargo_baseline, "optimal": True},
        "routes": routes,
        "windows": {
            "by_value": windows_by_value,
            "by_count": windows_by_count,
            "earliest_finish_window_ids": earliest,
        },
        "alarms": {
            "count": len(alarm_order),
            "dispatch_order": [row["alarm_id"] for row in alarm_order],
            "baseline_matches": [row["alarm_id"] for row in alarm_order] == [row["alarm_id"] for row in alarm_baseline],
        },
        "radio": radio,
        "cable": {"primary": cable, "baseline": cable_baseline, "optimal": cable["connected"]},
        "pipeline": pipeline,
        "drums": drums,
        "tour": tour,
        "sensor_cover": cover,
        "safety": safety,
        "rations": {"primary": rations, "baseline": ration_baseline},
        "serials": serials,
        "warnings": warnings,
        "timings_ns": timings,
    }


def run_campaign(workbook=ROOT / "data" / "cases.xlsx", output_dir=ROOT / "results"):
    """Validate, run all 50 cases, and write campaign and tier samples as JSON."""
    workbook, output_dir = Path(workbook), Path(output_dir)
    require_valid_dataset(workbook)
    cases = load_cases(workbook)
    results = [run_case(case) for case in cases]
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "sample_outputs").mkdir(exist_ok=True)
    campaign_path = output_dir / "campaign_results.json"
    campaign_path.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    for tier in ("S", "M", "L", "X"):
        sample = next(result for result in results if result["tier"] == tier)
        (output_dir / "sample_outputs" / f"{tier.lower()}_case_{sample['case_id']}.json").write_text(
            json.dumps(sample, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    summary = {
        "case_count": len(results),
        "case_ids": [result["case_id"] for result in results],
        "warning_count": sum(len(result["warnings"]) for result in results),
        "campaign_results": str(campaign_path),
    }
    (output_dir / "campaign_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return results, summary


def main():
    parser = argparse.ArgumentParser(description="Run the LIFELINE Phase 2 command engine")
    parser.add_argument("--workbook", type=Path, default=ROOT / "data" / "cases.xlsx")
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    _, summary = run_campaign(args.workbook, args.output)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

