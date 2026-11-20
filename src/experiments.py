"""Experiments of Section 7.3 on the master release (``master_release_v1``).

Protocol
* Inputs come from the master release only. Element pools join the same data
  of consecutive master cases, starting at our tier-M sample case (seed
  s = 19, Section 4.3), and renumber ids from 1: crates are appended; windows
  of the i-th case are shifted by 1440 * i minutes; alarm ticks are shifted
  past the last tick of the previous case; site coordinates are shifted by
  (1000 * (i mod 100), 1000 * floor(i / 100)); logs are joined by one
  underscore. Road networks are never pooled: routing and cable use synthetic
  connected graphs from seed s (random spanning tree plus extra roads,
  minutes 1 to 60, penalties from {0, 1, 2, 4, 6}, cable 1 to 100).
* Every module is measured on five input sizes spaced geometrically; the
  primary algorithm and its baseline run on identical inputs.
* Time: one discarded warm-up run, then the median of 5 runs and their
  interquartile range, single-threaded, excluding data loading and input
  construction (``perf_counter``). Memory: peak bytes allocated during one
  extra run (``tracemalloc``), i.e. memory beyond the input.
* Operations: each algorithm returns ``ops`` as defined in the README.
* DNF: a run longer than 300 s is stopped and recorded as DNF; larger sizes of
  the same series are then recorded as DNF without being run.

Outputs: ``results/results.csv`` (one row per size and algorithm, columns of
Section 7.3), ``results/fits.csv`` (least-squares growth fits),
``results/comparison.md`` and one SVG plot per experiment.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import platform
import random
import sys
import tracemalloc
from datetime import datetime
from pathlib import Path
from statistics import median
from time import perf_counter

from src.data_loader import GROUP_SEED, iter_master_cases, seed_sample_ids
from src.decisions.alarms import linear_scan_alarms, prioritize_alarms
from src.decisions.cable import kruskal, prim
from src.decisions.cargo import greedy_value_per_weight, solve_knapsack
from src.decisions.common import Deadline
from src.decisions.operations import (
    bounded_vertex_cover, brute_force_safety, greedy_rations, greedy_vertex_cover,
    held_karp_tour, nearest_neighbor_tour, solve_safety_rules, subset_sum_rations,
)
from src.decisions.pipeline import matrix_chain_memo_free_ops, matrix_chain_order, rod_cut, rod_cut_naive_ops
from src.decisions.radio import edit_script, fixed_length_code, huffman_code, kmp_search, levenshtein_distance, naive_search
from src.decisions.routing import dijkstra, fewest_roads
from src.decisions.scheduling import earliest_finish_greedy, weighted_interval_schedule
from src.decisions.serials import closest_pair, closest_pair_bruteforce, grade_school_multiply, karatsuba_multiply
from src.validation import require_valid_dataset

ROOT = Path(__file__).resolve().parents[1]
MASTER_RELEASE = ROOT / "data" / "master_release_v1.zip"
DEFAULT_DATASET = MASTER_RELEASE
FIELDS = ["module", "experiment", "algorithm", "instance", "size", "size2", "time_s", "time_iqr_s", "ops", "mem_bytes", "status", "note"]
DNF_SECONDS = 300
REPEATS = 5
POOL_CASES = 80  # consecutive master cases loaded for pooling
SMALL_POOL_CASES = 40  # consecutive tier-S cases for exponential experiments
SMALL_POOL_EXPERIMENTS = {"matrix_chain_small", "drum_cut_small", "tour", "sensor_cover", "safety_rules", "rations"}


# ----------------------------------------------------------------- pooling
def consecutive_cases(path, start_id, count, tier=None):
    """``count`` consecutive master cases from ``start_id`` (optionally only
    those of one tier, still in master order)."""
    cases, started = [], False
    for case in iter_master_cases(path):
        started = started or case["case"]["case_id"] == start_id
        if started and (tier is None or case["case"]["tier"] == tier):
            cases.append(case)
            if len(cases) == count:
                break
    return cases


def pool_crates(cases, n):
    out = []
    for case in cases:
        for crate in sorted(case["crates"], key=lambda c: c["crate_id"]):
            out.append({**crate, "crate_id": len(out) + 1})
            if len(out) == n:
                return out
    raise ValueError("not enough crates in the pool")


def pool_windows(cases, n):
    out = []
    for i, case in enumerate(cases):
        for row in sorted(case["windows"], key=lambda r: r["window_id"]):
            out.append({**row, "window_id": len(out) + 1, "start": row["start"] + 1440 * i, "finish": row["finish"] + 1440 * i})
            if len(out) == n:
                return out
    raise ValueError("not enough windows in the pool")


def pool_alarms(cases, n):
    out, offset = [], 0
    for case in cases:
        rows = sorted(case["incidents"], key=lambda r: r["alarm_id"])
        for row in rows:
            out.append({**row, "alarm_id": len(out) + 1, "tick": row["tick"] + offset})
            if len(out) == n:
                return out
        offset = out[-1]["tick"] + 1
    raise ValueError("not enough alarms in the pool")


def pool_sites(cases, n):
    out = []
    for i, case in enumerate(cases):
        dx, dy = 1000 * (i % 100), 1000 * (i // 100)
        for row in sorted(case["sites"], key=lambda r: r["site_no"]):
            out.append({"site_no": len(out), "x": row["x"] + dx, "y": row["y"] + dy})
            if len(out) == n:
                return out
    raise ValueError("not enough sites in the pool")


def pool_log(cases):
    return "_".join("".join(r["text"] for r in sorted(c["radio_log"], key=lambda r: r["part"])) for c in cases)


def pool_reports(cases, n):
    left = "_".join(c["radio_reports"]["report_a"] for c in cases)
    right = "_".join(c["radio_reports"]["report_b"] for c in cases)
    if len(left) < n or len(right) < n:
        raise ValueError("not enough report text in the pool")
    return left[:n], right[:n]


def pool_dims(cases, matrices):
    dims = []
    for case in cases:
        dims.extend(r["dim"] for r in sorted(case["pipeline_dims"], key=lambda r: r["idx"]))
        if len(dims) >= matrices + 1:
            return dims[:matrices + 1]
    raise ValueError("not enough pipeline dimensions in the pool")


def pool_whole(cases, measure, build, at_least):
    """Join whole cases until ``measure`` reaches ``at_least`` (for instances
    such as rule sets that cannot be cut without changing their meaning)."""
    chosen = []
    for case in cases:
        chosen.append(case)
        if measure(chosen) >= at_least:
            return build(chosen)
    raise ValueError("pool too small")


def pooled_safety(cases):
    rules, offset = [], 0
    for case in cases:
        for rule in case["safety_rules"]:
            rules.append({key: (rule[key] + offset if rule[key] > 0 else rule[key] - offset) for key in ("lit_1", "lit_2", "lit_3")})
        offset += case["case"]["safety_vars"]
    return rules, offset


def pooled_sensors(cases):
    edges, offset, k = [], 0, 0
    for case in cases:
        edges.extend({"u": e["u"] + offset, "v": e["v"] + offset} for e in case["sensor_edges"])
        offset += case["case"]["sensor_nodes"]; k += case["case"]["sensor_k"]
    return edges, offset, k


def pooled_rations(cases):
    items, target = [], 0
    for case in cases:
        for row in sorted(case["rations"], key=lambda r: r["item"]):
            items.append({"item": len(items), "value": row["value"]})
        target += case["case"]["rations_target"]
    return items, target


def synthetic_network(vertices, seed=GROUP_SEED):
    """Connected graph from seed s: random spanning tree plus extra roads."""
    rng = random.Random(seed * 1_000_003 + vertices)
    locations = [{"loc_id": 0, "type": "D", "penalty": 0}] + [
        {"loc_id": i, "type": "J", "penalty": rng.choice((0, 1, 2, 4, 6))} for i in range(1, vertices)
    ]
    pairs = set()
    order = list(range(vertices)); rng.shuffle(order)
    for index in range(1, vertices):
        u, v = order[index], order[rng.randrange(index)]
        pairs.add((min(u, v), max(u, v)))
    while len(pairs) < 2 * vertices:
        u, v = rng.randrange(vertices), rng.randrange(vertices)
        if u != v:
            pairs.add((min(u, v), max(u, v)))
    roads = [{"road_no": i, "u": u, "v": v, "minutes": rng.randint(1, 60), "cable": rng.randint(1, 100)} for i, (u, v) in enumerate(sorted(pairs))]
    return locations, roads


# --------------------------------------------------------------- measuring
def measure(action, deadline_seconds=None):
    """Warm-up, 5 timed runs, 1 memory run; returns a result dict."""
    def once():
        deadline = Deadline(deadline_seconds) if deadline_seconds else None
        started = perf_counter()
        output = action(deadline)
        return perf_counter() - started, output

    try:
        once()  # discarded warm-up
        times, output = [], None
        for _ in range(REPEATS):
            elapsed, output = once()
            times.append(elapsed)
        tracemalloc.start()
        action(None)
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
    except TimeoutError:
        if tracemalloc.is_tracing():
            tracemalloc.stop()
        return {"status": "DNF", "time_s": "", "time_iqr_s": "", "ops": "", "mem_bytes": "", "output": None}
    ordered = sorted(times)
    q1, q3 = _quantile(ordered, 0.25), _quantile(ordered, 0.75)
    return {"status": "OK", "time_s": median(times), "time_iqr_s": q3 - q1, "ops": output.get("ops", ""), "mem_bytes": peak, "output": output}


def _quantile(ordered, q):
    position = (len(ordered) - 1) * q
    low, high = math.floor(position), math.ceil(position)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


# -------------------------------------------------------------- experiments
def build_experiments(pool, small, seed=GROUP_SEED):
    """Each experiment: module, name, size label, sizes, an input builder
    and the algorithms (name, role, callable(input, deadline)).

    ``pool`` holds consecutive master cases from our tier-M sample case;
    ``small`` holds consecutive tier-S cases from our tier-S sample case and
    feeds the exponential experiments, whose sizes must stay small. Phrase
    search uses the logs from the first near-miss trap case (case number 49)
    in the pool onward, with that case's 40-symbol pattern: the hostile input
    for which naive search is slowest."""
    trap_at = next(i for i, c in enumerate(pool) if c["case"]["case_no"] == 49)
    log = pool_log(pool[trap_at:])
    trap_log = pool_log(pool[trap_at:trap_at + 1])
    # The trap's most hostile pattern: the one that costs naive search the most
    # character comparisons on the trap log (chosen before any timing).
    pattern = max((r["pattern"] for r in pool[trap_at]["radio_patterns"]), key=lambda p: (naive_search(trap_log, p)["ops"], p))
    drum_case = max(pool, key=lambda c: len(c["drum_prices"]))
    small_drum = max(small, key=lambda c: len(c["drum_prices"]))
    serial_pool = "".join(str(c["serial"]) for c in pool_crates(pool, 1200))

    def crates_input(n):
        crates = pool_crates(pool, n)
        return {"crates": crates, "capacity": max(1, (3 * sum(c["weight"] for c in crates)) // 10)}

    networks = {}

    def network(v):
        if v not in networks:
            networks[v] = synthetic_network(v, seed)
        return networks[v]

    return [
        {"module": "A", "experiment": "cargo_load", "unit": "crates n", "size2": "capacity W = 30% of total weight", "sizes": [50, 100, 200, 400, 800],
         "build": crates_input, "size2_of": lambda x: x["capacity"],
         "algorithms": [("knapsack_dp", "primary", lambda x, d: solve_knapsack(x["crates"], x["capacity"])),
                        ("ratio_greedy", "baseline", lambda x, d: greedy_value_per_weight(x["crates"], x["capacity"]))],
         "objective": lambda out: out["value"]},
        {"module": "B", "experiment": "route_planning", "unit": "locations V (E = 2V)", "size2": "roads E", "sizes": [500, 1000, 2000, 4000, 8000],
         "build": network, "size2_of": lambda x: len(x[1]),
         "algorithms": [("dijkstra_binary_heap", "primary", lambda x, d: dijkstra(x[0], x[1])),
                        ("bfs_fewest_roads", "baseline", lambda x, d: fewest_roads(x[0], x[1]))],
         "objective": lambda out: sum(p["cost"] for p in out["paths"].values() if p["cost"] is not None)},
        {"module": "C", "experiment": "rescue_windows", "unit": "windows n", "size2": "", "sizes": [250, 500, 1000, 2000, 4000],
         "build": lambda n: pool_windows(pool, n), "size2_of": lambda x: "",
         "algorithms": [("weighted_interval_dp", "primary", lambda x, d: weighted_interval_schedule(x, "value")),
                        ("earliest_finish_greedy", "baseline", lambda x, d: earliest_finish_greedy(x))],
         "objective": lambda out: out["value"]},
        {"module": "D", "experiment": "alarm_queue", "unit": "alarms m", "size2": "last tick", "sizes": [500, 1000, 2000, 4000, 8000],
         "build": lambda n: pool_alarms(pool, n), "size2_of": lambda x: x[-1]["tick"],
         "algorithms": [("binary_heap", "primary", lambda x, d: prioritize_alarms(x)),
                        ("linear_scan", "baseline", lambda x, d: linear_scan_alarms(x))],
         "objective": lambda out: out["priority_weighted_wait"]},
        {"module": "E", "experiment": "phrase_search", "unit": "log symbols n", "size2": "pattern length m", "sizes": [12500, 25000, 50000, 100000, 200000],
         "build": lambda n: log[:n], "size2_of": lambda x: len(pattern),
         "algorithms": [("kmp", "primary", lambda x, d: kmp_search(x, pattern)),
                        ("naive_scan", "baseline", lambda x, d: naive_search(x, pattern))],
         "objective": lambda out: len(out["positions"])},
        {"module": "E", "experiment": "report_compare", "unit": "report length n (both reports)", "size2": "", "sizes": [64, 128, 256, 512, 1024],
         "build": lambda n: pool_reports(pool, n), "size2_of": lambda x: "",
         "algorithms": [("edit_dp_full_table_script", "primary", lambda x, d: edit_script(x[0], x[1])),
                        ("edit_dp_two_rows", "baseline", lambda x, d: {"distance": levenshtein_distance(x[0], x[1]), "ops": len(x[0]) * len(x[1])})],
         "objective": lambda out: out["distance"]},
        {"module": "E", "experiment": "compact_code", "unit": "log symbols n", "size2": "distinct symbols", "sizes": [12500, 25000, 50000, 100000, 200000],
         "build": lambda n: log[:n], "size2_of": lambda x: len(set(x)),
         "algorithms": [("huffman", "primary", lambda x, d: huffman_code(x)),
                        ("fixed_length", "baseline", lambda x, d: fixed_length_code(x))],
         "objective": lambda out: out["total_bits"]},
        {"module": "F", "experiment": "cable_layout", "unit": "locations V (E = 2V)", "size2": "roads E", "sizes": [500, 1000, 2000, 4000, 8000],
         "build": network, "size2_of": lambda x: len(x[1]),
         "algorithms": [("kruskal_union_find", "primary", lambda x, d: kruskal(len(x[0]), x[1])),
                        ("prim_binary_heap", "baseline", lambda x, d: prim(len(x[0]), x[1]))],
         "objective": lambda out: out["cost"]},
        {"module": "G", "experiment": "matrix_chain", "unit": "matrices n", "size2": "", "sizes": [16, 32, 64, 128, 256],
         "build": lambda n: pool_dims(pool, n), "size2_of": lambda x: "",
         "algorithms": [("matrix_chain_dp", "primary", lambda x, d: matrix_chain_order(x))],
         "objective": lambda out: out["cost"]},
        {"module": "G", "experiment": "matrix_chain_small", "unit": "matrices n", "size2": "", "sizes": [4, 6, 8, 11, 16],
         "build": lambda n: pool_dims(small, n), "size2_of": lambda x: "", "growth": "exponential",
         "algorithms": [("matrix_chain_dp", "primary", lambda x, d: matrix_chain_order(x)),
                        ("plain_recursion", "baseline", lambda x, d: matrix_chain_memo_free_ops(x, d))],
         "objective": lambda out: out["cost"]},
        {"module": "G", "experiment": "drum_cut", "unit": "drum length L", "size2": "", "sizes": [125, 250, 500, 1000, 2000],
         "build": lambda n: [r for r in drum_case["drum_prices"] if r["length"] <= n], "size2_of": lambda x: "",
         "algorithms": [("rod_cut_dp", "primary", lambda x, d: rod_cut(x))],
         "objective": lambda out: out["revenue"]},
        {"module": "G", "experiment": "drum_cut_small", "unit": "drum length L", "size2": "", "sizes": [4, 6, 8, 11, 14], "size_of": lambda x: max(r["length"] for r in x),
         "build": lambda n: [r for r in small_drum["drum_prices"] if r["length"] <= n], "size2_of": lambda x: "", "growth": "exponential",
         "algorithms": [("rod_cut_dp", "primary", lambda x, d: rod_cut(x)),
                        ("plain_recursion", "baseline", lambda x, d: rod_cut_naive_ops(x, max(r["length"] for r in x), d))],
         "objective": lambda out: out["revenue"]},
        {"module": "H", "experiment": "tour", "unit": "sites n", "size2": "", "sizes": [4, 6, 8, 11, 16],
         "build": lambda n: pool_sites(small, n), "size2_of": lambda x: "", "growth": "exponential",
         "algorithms": [("held_karp", "primary", lambda x, d: held_karp_tour(x, max_sites=32, deadline=d)),
                        ("nearest_neighbor", "baseline", lambda x, d: nearest_neighbor_tour(x))],
         "objective": lambda out: out["length"]},
        {"module": "H", "experiment": "sensor_cover", "unit": "sensor nodes n (pooled graphs)", "size2": "k (sum of planted k)", "sizes": [12, 24, 48, 96, 192],
         "build": lambda n: pool_whole(small, lambda cs: sum(c["case"]["sensor_nodes"] for c in cs), pooled_sensors, n),
         "size_of": lambda x: x[1], "size2_of": lambda x: x[2], "growth": "exponential",
         "algorithms": [("bounded_search_tree", "primary", lambda x, d: _cover_or_dnf(x, d)),
                        ("max_degree_greedy", "baseline", lambda x, d: greedy_vertex_cover(x[0], x[1]))],
         "objective": lambda out: out["size"]},
        {"module": "H", "experiment": "safety_rules", "unit": "switches n (pooled rule sets)", "size2": "rules", "sizes": [10, 20, 30, 40, 50],
         "build": lambda n: pool_whole(small, lambda cs: sum(c["case"]["safety_vars"] for c in cs), pooled_safety, n),
         "size_of": lambda x: x[1], "size2_of": lambda x: len(x[0]), "growth": "exponential",
         "algorithms": [("dpll", "primary", lambda x, d: solve_safety_rules(x[0], x[1])),
                        ("brute_force", "baseline", lambda x, d: brute_force_safety(x[0], x[1], max_variables=64, deadline=d))],
         "objective": lambda out: int(out["satisfiable"])},
        {"module": "H", "experiment": "rations", "unit": "ration items n (pooled)", "size2": "target T", "sizes": [20, 40, 80, 160, 320],
         "build": lambda n: pool_whole(small, lambda cs: sum(len(c["rations"]) for c in cs), pooled_rations, n),
         "size_of": lambda x: len(x[0]), "size2_of": lambda x: x[1],
         "algorithms": [("subset_sum_dp", "primary", lambda x, d: subset_sum_rations(x[0], x[1])),
                        ("descending_value_greedy", "baseline", lambda x, d: greedy_rations(x[0], x[1]))],
         "objective": lambda out: int(out["feasible"])},
        {"module": "I", "experiment": "closest_sites", "unit": "sites n", "size2": "", "sizes": [250, 500, 1000, 2000, 4000],
         "build": lambda n: pool_sites(pool, n), "size2_of": lambda x: "",
         "algorithms": [("divide_and_conquer", "primary", lambda x, d: closest_pair(x)),
                        ("all_pairs", "baseline", lambda x, d: closest_pair_bruteforce(x))],
         "objective": lambda out: out["squared_distance"]},
        {"module": "I", "experiment": "long_multiplication", "unit": "digits d (each number)", "size2": "", "sizes": [256, 512, 1024, 2048, 4096],
         "build": lambda n: (serial_pool[:n], serial_pool[n:2 * n]), "size2_of": lambda x: "",
         "algorithms": [("karatsuba", "primary", lambda x, d: karatsuba_multiply(x[0], x[1])),
                        ("grade_school", "baseline", lambda x, d: grade_school_multiply(x[0], x[1]))],
         "objective": lambda out: len(out["product"])},
    ]


def _cover_or_dnf(x, deadline):
    result = bounded_vertex_cover(x[0], x[1], x[2], budget=10**12, deadline=deadline)
    return result


# ---------------------------------------------------------------- analysis
T_975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447}


def fit(xs, ys):
    """Least squares y = a + b x; slope, 95% CI half-width and R^2."""
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx
    intercept = my - slope * mx
    residual = sum((y - intercept - slope * x) ** 2 for x, y in zip(xs, ys))
    total = sum((y - my) ** 2 for y in ys)
    r2 = 1 - residual / total if total else 1.0
    se = math.sqrt(residual / (n - 2) / sxx) if n > 2 else float("nan")
    return {"slope": slope, "intercept": intercept, "ci95": T_975.get(n - 2, 2.0) * se, "r2": r2, "points": n}


def growth_fits(rows, experiments, predictions):
    out = []
    growth = {e["experiment"]: e.get("growth", "polynomial") for e in experiments}
    keys = sorted({(r["module"], r["experiment"], r["algorithm"]) for r in rows})
    for module, experiment, algorithm in keys:
        ok = [r for r in rows if (r["module"], r["experiment"], r["algorithm"]) == (module, experiment, algorithm) and r["status"] == "OK" and float(r["time_s"]) > 0]
        kind = growth[experiment]
        if kind == "exponential":
            xs = [float(r["size"]) for r in ok]
            ys = [math.log2(float(r["time_s"])) for r in ok]
        else:
            xs = [math.log2(float(r["size"])) for r in ok]
            ys = [math.log2(float(r["time_s"])) for r in ok]
        result = fit(xs, ys)
        predicted = predictions.get(f"{experiment}/{algorithm}")
        row = {"module": module, "experiment": experiment, "algorithm": algorithm, "fit": "semi-log (log2 time vs n)" if kind == "exponential" else "log-log (log2 time vs log2 n)", "points": len(ok)}
        if result:
            measured = 2 ** result["slope"] if kind == "exponential" else result["slope"]
            low = 2 ** (result["slope"] - result["ci95"]) if kind == "exponential" else result["slope"] - result["ci95"]
            high = 2 ** (result["slope"] + result["ci95"]) if kind == "exponential" else result["slope"] + result["ci95"]
            row.update({"quantity": "base" if kind == "exponential" else "slope", "measured": round(measured, 4), "ci95_low": round(low, 4), "ci95_high": round(high, 4), "r2": round(result["r2"], 4)})
            if predicted:
                row.update({"predicted": predicted, "relative_error": round(abs(measured - predicted) / predicted, 4)})
        out.append(row)
    return out


# ------------------------------------------------------------------- plots
COLORS = ["#2563eb", "#d97706", "#059669", "#9333ea"]


def svg_plot(path, title, xlabel, series, caption, semilog=False):
    """Log-log (or semi-log) line plot with labelled axes, legend and caption."""
    width, height, left, right, top, bottom = 760, 470, 90, 210, 50, 110
    points = [(x, y) for s in series for x, y in s["points"]]
    if not points:
        return
    xs = [x if semilog else math.log10(x) for x, _ in points]
    ys = [math.log10(y) for _, y in points]
    x0, x1 = min(xs), max(xs)
    y0, y1 = math.floor(min(ys)), math.ceil(max(ys))
    if y0 == y1:
        y1 += 1
    if x0 == x1:
        x1 += 1
    pw, ph = width - left - right, height - top - bottom

    def px(x):
        return left + ((x if semilog else math.log10(x)) - x0) / (x1 - x0) * pw

    def py(y):
        return top + ph - (math.log10(y) - y0) / (y1 - y0) * ph

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="Arial, sans-serif">',
           f'<rect width="{width}" height="{height}" fill="white"/>',
           f'<text x="{left + pw / 2}" y="28" text-anchor="middle" font-size="16" font-weight="bold">{title}</text>',
           f'<line x1="{left}" y1="{top + ph}" x2="{left + pw}" y2="{top + ph}" stroke="#111"/>',
           f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + ph}" stroke="#111"/>']
    for exponent in range(y0, y1 + 1):
        y = top + ph - (exponent - y0) / (y1 - y0) * ph
        out.append(f'<line x1="{left - 4}" y1="{y}" x2="{left + pw}" y2="{y}" stroke="#e5e7eb"/>')
        out.append(f'<text x="{left - 8}" y="{y + 4}" text-anchor="end" font-size="11">1e{exponent}</text>')
    tick_values = sorted({x for x, _ in points})
    for value in tick_values:
        x = px(value)
        out.append(f'<line x1="{x}" y1="{top + ph}" x2="{x}" y2="{top + ph + 4}" stroke="#111"/>')
        out.append(f'<text x="{x}" y="{top + ph + 18}" text-anchor="middle" font-size="11">{value:g}</text>')
    out.append(f'<text x="{left + pw / 2}" y="{top + ph + 40}" text-anchor="middle" font-size="13">{xlabel}{" (linear axis)" if semilog else " (log scale)"}</text>')
    out.append(f'<text transform="translate(22,{top + ph / 2}) rotate(-90)" text-anchor="middle" font-size="13">median time, seconds (log scale)</text>')
    for index, s in enumerate(series):
        color = COLORS[index % len(COLORS)]
        coords = [(px(x), py(y)) for x, y in s["points"]]
        if len(coords) > 1:
            out.append('<polyline fill="none" stroke="{}" stroke-width="2" points="{}"/>'.format(color, " ".join(f"{a:.1f},{b:.1f}" for a, b in coords)))
        for a, b in coords:
            out.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="4" fill="{color}"/>')
        ly = top + 20 + index * 22
        out.append(f'<line x1="{left + pw + 15}" y1="{ly}" x2="{left + pw + 40}" y2="{ly}" stroke="{color}" stroke-width="3"/>')
        out.append(f'<text x="{left + pw + 46}" y="{ly + 4}" font-size="12">{s["label"]}</text>')
    words, line, lines = caption.split(), "", []
    for word in words:
        if len(line) + len(word) > 110:
            lines.append(line); line = word
        else:
            line = (line + " " + word).strip()
    lines.append(line)
    for index, text in enumerate(lines):
        out.append(f'<text x="{left}" y="{top + ph + 64 + index * 15}" font-size="11" fill="#333">{text}</text>')
    out.append("</svg>")
    Path(path).write_text("\n".join(out), encoding="utf-8")


# ------------------------------------------------------------------- driver
def load_predictions(path=ROOT / "results" / "predictions.json"):
    return json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).is_file() else {}


def environment():
    return {
        "python": sys.version.split()[0], "implementation": platform.python_implementation(),
        "platform": platform.platform(), "processor": platform.processor(),
        "timer": "time.perf_counter (wall clock), single thread", "memory": "tracemalloc peak during one extra run",
        "repeats": f"1 discarded warm-up + {REPEATS} timed runs; median and interquartile range",
        "dnf_limit_s": DNF_SECONDS, "seed": GROUP_SEED, "dataset": "master_release_v1",
        "run_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }


def run_experiments(dataset=DEFAULT_DATASET, output_dir=ROOT / "results", only=None):
    dataset, output_dir = Path(dataset), Path(output_dir)
    require_valid_dataset(dataset)
    samples = seed_sample_ids(dataset, 1)
    start, small_start = samples["M"][0], samples["S"][0]
    pool = consecutive_cases(dataset, start, POOL_CASES)
    small = consecutive_cases(dataset, small_start, SMALL_POOL_CASES, tier="S")
    experiments = build_experiments(pool, small)
    small_kinds = SMALL_POOL_EXPERIMENTS
    if only:
        experiments = [e for e in experiments if e["experiment"] in only]
    output_dir.mkdir(parents=True, exist_ok=True)
    plots = output_dir / "plots"
    plots.mkdir(exist_ok=True)
    rows = []
    for experiment in experiments:
        dnf = set()
        for size in experiment["sizes"]:
            data = experiment["build"](size)
            actual = experiment.get("size_of", lambda x: size)(data)
            outputs = {}
            for name, role, action in experiment["algorithms"]:
                note = role
                if name in dnf:
                    result = {"status": "DNF", "time_s": "", "time_iqr_s": "", "ops": "", "mem_bytes": "", "output": None}
                    note += "; not run: a smaller size already exceeded 300 s"
                else:
                    result = measure(lambda d, action=action, data=data: action(data, d), DNF_SECONDS)
                    if result["status"] == "DNF":
                        dnf.add(name)
                        note += "; stopped at 300 s"
                if result["output"] is not None:
                    outputs[name] = experiment["objective"](result["output"])
                    note += f"; objective {outputs[name]}"
                rows.append({
                    "module": experiment["module"], "experiment": experiment["experiment"], "algorithm": name,
                    "instance": (f"synthetic seed {GROUP_SEED}" if experiment["module"] in "BF" else
                                 f"master_release_v1 tier-S pool from {small_start}" if experiment["experiment"] in small_kinds else
                                 f"master_release_v1 pool from {start}"),
                    "size": actual, "size2": experiment["size2_of"](data), "time_s": result["time_s"], "time_iqr_s": result["time_iqr_s"],
                    "ops": result["ops"], "mem_bytes": result["mem_bytes"], "status": result["status"], "note": note,
                })
                print(f"{experiment['experiment']:>20} {name:>28} n={actual:<7} {result['status']} {result['time_s'] if result['time_s'] == '' else round(result['time_s'], 6)}", flush=True)
    with (output_dir / "results.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader(); writer.writerows(rows)
    fits = growth_fits(rows, experiments, load_predictions(output_dir / "predictions.json"))
    fit_fields = ["module", "experiment", "algorithm", "fit", "points", "quantity", "measured", "ci95_low", "ci95_high", "r2", "predicted", "relative_error"]
    with (output_dir / "fits.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fit_fields)
        writer.writeheader(); writer.writerows(fits)
    for number, experiment in enumerate(experiments, 1):
        series = []
        for name, role, _ in experiment["algorithms"]:
            pts = [(float(r["size"]), float(r["time_s"])) for r in rows if r["experiment"] == experiment["experiment"] and r["algorithm"] == name and r["status"] == "OK" and float(r["time_s"]) > 0]
            series.append({"label": f"{name} ({role})", "points": pts})
        dnfs = [r for r in rows if r["experiment"] == experiment["experiment"] and r["status"] == "DNF"]
        caption = (f"Module {experiment['module']}, {experiment['experiment']}: median of 5 timed runs after one warm-up, master_release_v1 "
                   f"({'synthetic connected graphs from seed 19' if experiment['module'] in 'BF' else 'pooled consecutive master cases from ' + start}). ")
        if dnfs:
            caption += "DNF (over 300 s, not plotted): " + ", ".join(f"{r['algorithm']} at n={r['size']}" for r in dnfs) + "."
        svg_plot(plots / f"{experiment['experiment']}.svg", f"{experiment['module']}: {experiment['experiment'].replace('_', ' ')}",
                 experiment["unit"], series, caption, semilog=experiment.get("growth") == "exponential")
    (output_dir / "environment.json").write_text(json.dumps(environment(), indent=2) + "\n", encoding="utf-8")
    _comparison(output_dir, rows, fits, start)
    return rows, fits


def _comparison(output_dir, rows, fits, start):
    lines = ["# Phase 2 experiment comparison", "",
             f"Dataset `master_release_v1`; pools start at our seed-19 tier-M sample case `{start}`; routing and cable use synthetic graphs from seed 19. "
             "Times are medians of 5 runs after a discarded warm-up (IQR in `results.csv`). Fits: log-log least squares for polynomial growth (slope = exponent), "
             "semi-log for exponential growth (base per added element). CI is the 95 percent interval of the fitted slope.", "",
             "## Largest size: primary versus baseline", "", "| Module | Experiment | n | Primary | time (s) | Baseline | time (s) | Speed-up | Objective (primary / baseline) |", "|---|---|---:|---|---:|---|---:|---:|---|"]
    by_exp = {}
    for r in rows:
        by_exp.setdefault(r["experiment"], []).append(r)
    for experiment, items in by_exp.items():
        largest = max(float(r["size"]) for r in items)
        here = [r for r in items if float(r["size"]) == largest]
        primary = next((r for r in here if r["note"].startswith("primary")), None)
        base = next((r for r in here if r["note"].startswith("baseline")), None)

        def fmt(r):
            return "DNF" if r is None or r["status"] != "OK" else f"{float(r['time_s']):.4g}"

        def objective(r):
            return r["note"].split("objective ")[-1] if r and "objective" in r["note"] else "-"

        speed = "-"
        if primary and base and primary["status"] == base["status"] == "OK" and float(primary["time_s"]) > 0:
            speed = f"{float(base['time_s']) / float(primary['time_s']):.3g}x"
        lines.append(f"| {items[0]['module']} | {experiment} | {int(largest)} | {primary['algorithm'] if primary else '-'} | {fmt(primary)} | {base['algorithm'] if base else '-'} | {fmt(base) if base else '-'} | {speed} | {objective(primary)} / {objective(base)} |")
    lines += ["", "## Growth fits", "", "| Experiment | Algorithm | Fit | Measured | 95% CI | R^2 | Predicted | Relative error |", "|---|---|---|---:|---|---:|---:|---:|"]
    for f in fits:
        if "measured" not in f:
            lines.append(f"| {f['experiment']} | {f['algorithm']} | {f['fit']} | too few finished sizes ({f['points']}) | | | {f.get('predicted', '-')} | |")
            continue
        lines.append(f"| {f['experiment']} | {f['algorithm']} | {f['quantity']} | {f['measured']} | [{f['ci95_low']}, {f['ci95_high']}] | {f['r2']} | {f.get('predicted', '-')} | {f.get('relative_error', '-')} |")
    (output_dir / "comparison.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Run the LIFELINE Section 7.3 experiments on master_release_v1")
    parser.add_argument("--dataset", "--workbook", dest="dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    parser.add_argument("--only", action="append", help="run only this experiment (repeatable)")
    args = parser.parse_args()
    run_experiments(args.dataset, args.output, args.only)


if __name__ == "__main__":
    main()
