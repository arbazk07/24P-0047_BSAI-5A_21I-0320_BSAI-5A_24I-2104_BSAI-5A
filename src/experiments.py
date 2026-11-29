"""Reproducible Phase 2 timing and memory experiments.

Experiments deliberately use fixed representative cases from each tier. Exact
exponential references are only benchmarked on Tier S; large cases use the
documented scalable algorithms or heuristics from the command engine.
"""

from __future__ import annotations

import csv
from pathlib import Path
from statistics import median
from time import perf_counter_ns
import tracemalloc

from src.data_loader import load_cases
from src.decisions.cable import kruskal, prim
from src.decisions.cargo import greedy_value_per_weight, solve_knapsack
from src.decisions.operations import greedy_rations, solve_tour, solve_vertex_cover, subset_sum_rations
from src.decisions.pipeline import matrix_chain_order, rod_cut
from src.decisions.radio import kmp_occurrences, levenshtein_distance
from src.decisions.routing import dijkstra, fewest_roads
from src.decisions.scheduling import earliest_finish_greedy, weighted_interval_schedule


ROOT = Path(__file__).resolve().parents[1]
FIELDS = [
    "case_id", "tier", "module", "algorithm", "run", "elapsed_ms",
    "peak_kib", "objective", "baseline_objective", "exact", "notes",
]


def _measure(action):
    tracemalloc.start()
    started = perf_counter_ns()
    output = action()
    elapsed_ms = (perf_counter_ns() - started) / 1_000_000
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return output, elapsed_ms, peak / 1024


def _value(output, key, fallback=""):
    return output.get(key, fallback) if isinstance(output, dict) else fallback


def _record(rows, case, module, algorithm, action, objective_key, exact, baseline_objective="", notes="", repeats=3):
    for run in range(1, repeats + 1):
        output, elapsed_ms, peak_kib = _measure(action)
        rows.append({
            "case_id": case["case"]["case_id"],
            "tier": case["case"]["tier"],
            "module": module,
            "algorithm": algorithm,
            "run": run,
            "elapsed_ms": f"{elapsed_ms:.6f}",
            "peak_kib": f"{peak_kib:.3f}",
            "objective": _value(output, objective_key),
            "baseline_objective": baseline_objective,
            "exact": exact,
            "notes": notes,
        })


def _case_rows(case, repeats):
    rows, info = [], case["case"]
    tier = info["tier"]
    text = "".join(row["text"] for row in sorted(case["radio_log"], key=lambda row: row["part"]))
    cargo = solve_knapsack(case["crates"], info["capacity"])
    _record(rows, case, "cargo", "knapsack_dp", lambda: solve_knapsack(case["crates"], info["capacity"]), "value", True, repeats=repeats)
    _record(rows, case, "cargo", "value_per_weight_greedy", lambda: greedy_value_per_weight(case["crates"], info["capacity"]), "value", False, cargo["value"], repeats=repeats)
    _record(rows, case, "routing", "dijkstra", lambda: dijkstra(len(case["locations"]), case["roads"]), "", True, notes="minimum travel time", repeats=repeats)
    _record(rows, case, "routing", "bfs_fewest_roads", lambda: fewest_roads(len(case["locations"]), case["roads"]), "", False, notes="minimum road count", repeats=repeats)
    windows = weighted_interval_schedule(case["windows"], "value")
    _record(rows, case, "windows", "weighted_interval_dp", lambda: weighted_interval_schedule(case["windows"], "value"), "objective", True, repeats=repeats)
    _record(rows, case, "windows", "earliest_finish_greedy", lambda: {"objective": len(earliest_finish_greedy(case["windows"]))}, "objective", False, windows["objective"], notes="maximizes count, not value", repeats=repeats)
    _record(rows, case, "radio", "kmp", lambda: {"count": len(kmp_occurrences(text, case["radio_patterns"][0]["pattern"]))}, "count", True, repeats=repeats)
    _record(rows, case, "radio", "edit_distance_dp", lambda: {"distance": levenshtein_distance(case["radio_reports"]["report_a"], case["radio_reports"]["report_b"])}, "distance", True, repeats=repeats)
    cable = kruskal(len(case["locations"]), case["roads"])
    _record(rows, case, "cable", "kruskal", lambda: kruskal(len(case["locations"]), case["roads"]), "cost", cable["connected"], repeats=repeats)
    _record(rows, case, "cable", "prim", lambda: prim(len(case["locations"]), case["roads"]), "cost", cable["connected"], cable["cost"], repeats=repeats)
    _record(rows, case, "pipeline", "matrix_chain_dp", lambda: matrix_chain_order(case["pipeline_dims"]), "cost", True, repeats=repeats)
    _record(rows, case, "drums", "rod_cut_dp", lambda: rod_cut(case["drum_prices"]), "revenue", True, repeats=repeats)
    tour = solve_tour(case["sites"], exact_limit=10)
    _record(rows, case, "tour", tour["method"], lambda: solve_tour(case["sites"], exact_limit=10), "length", tour["optimal"], notes="Held-Karp for <=10 sites; nearest-neighbor otherwise", repeats=repeats)
    cover = solve_vertex_cover(case["sensor_edges"], info["sensor_nodes"], exact_limit=15)
    _record(rows, case, "sensor_cover", cover["method"], lambda: solve_vertex_cover(case["sensor_edges"], info["sensor_nodes"], exact_limit=15), "size", cover["optimal"], notes="exact for <=15 nodes; greedy otherwise", repeats=repeats)
    rations = subset_sum_rations(case["rations"], info["rations_target"])
    _record(rows, case, "rations", "subset_sum_dp", lambda: subset_sum_rations(case["rations"], info["rations_target"]), "total", True, repeats=repeats)
    _record(rows, case, "rations", "descending_value_greedy", lambda: greedy_rations(case["rations"], info["rations_target"]), "total", False, rations["total"], repeats=repeats)
    return rows


def _svg_bar_chart(path, title, labels, values, color="#0f766e"):
    width, height, left, bottom = 760, 360, 110, 65
    maximum = max(values) if max(values) else 1
    space = (width - left - 40) / max(len(values), 1)
    bars = []
    for index, (label, value) in enumerate(zip(labels, values)):
        bar_height = (height - bottom - 60) * value / maximum
        x, y = left + index * space + 15, height - bottom - bar_height
        bars.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{space - 30:.1f}" height="{bar_height:.1f}" fill="{color}"/>')
        bars.append(f'<text x="{x + (space - 30)/2:.1f}" y="{height - 38}" text-anchor="middle" font-size="13">{label}</text>')
        bars.append(f'<text x="{x + (space - 30)/2:.1f}" y="{y - 7:.1f}" text-anchor="middle" font-size="12">{value:.3f}</text>')
    content = "\n".join(bars)
    path.write_text(
        f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<rect width="100%" height="100%" fill="white"/><text x="{width/2}" y="30" text-anchor="middle" font-family="Arial" font-size="18" font-weight="bold">{title}</text>
<line x1="{left}" y1="55" x2="{left}" y2="{height-bottom}" stroke="#334155"/><line x1="{left}" y1="{height-bottom}" x2="{width-30}" y2="{height-bottom}" stroke="#334155"/>{content}</svg>\n''',
        encoding="utf-8",
    )


def run_experiments(workbook=ROOT / "data" / "cases.xlsx", output_dir=ROOT / "results", repeats=3):
    """Run fixed representative experiments and write CSV, table and SVGs."""
    cases = load_cases(workbook)
    samples = [next(case for case in cases if case["case"]["tier"] == tier) for tier in ("S", "M", "L", "X")]
    rows = [row for case in samples for row in _case_rows(case, repeats)]
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "results.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader(); writer.writerows(rows)
    summary = {}
    for tier in ("S", "M", "L", "X"):
        tier_rows = [row for row in rows if row["tier"] == tier]
        summary[tier] = median(float(row["elapsed_ms"]) for row in tier_rows)
    _svg_bar_chart(output_dir / "runtime_by_tier.svg", "Median Decision Runtime by Tier (ms)", list(summary), [summary[tier] for tier in summary])
    gaps = {}
    for module in ("cargo", "windows", "rations"):
        primary = [row for row in rows if row["module"] == module and row["baseline_objective"] == ""]
        baseline = [row for row in rows if row["module"] == module and row["baseline_objective"] != ""]
        if primary and baseline:
            gaps[module] = max(float(row["baseline_objective"] or 0) - float(row["objective"] or 0) for row in baseline)
    _svg_bar_chart(output_dir / "baseline_gaps.svg", "Largest Baseline Objective Gap", list(gaps), list(gaps.values()), "#b45309")
    lines = ["# Phase 2 Experiment Comparison", "", "Fixed representative cases: 19-00 (S), 19-20 (M), 19-40 (L), and 19-46 (X). Each algorithm was measured three times with `perf_counter_ns` and `tracemalloc`; the CSV retains every run.", "", "| Tier | Median per-measurement runtime (ms) |", "|---|---:|"]
    lines.extend(f"| {tier} | {value:.6f} |" for tier, value in summary.items())
    lines.extend(["", "Exact dynamic programs are used where their state space is practical. Tour and cover rows explicitly label heuristic results on larger cases; their objectives are feasible outcomes, not optimality certificates.", ""])
    (output_dir / "comparison.md").write_text("\n".join(lines), encoding="utf-8")
    return rows, summary


if __name__ == "__main__":
    run_experiments()

