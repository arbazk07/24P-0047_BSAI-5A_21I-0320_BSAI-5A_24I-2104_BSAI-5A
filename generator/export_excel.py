"""Export generated cases to the assignment's fixed 20-sheet workbook."""

from pathlib import Path
from datetime import datetime
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
import re

from openpyxl import Workbook


SHEETS = {
    "cases": ["case_id", "group_seed", "case_no", "tier", "scenario", "capacity", "target_0", "target_1", "target_2", "edit_bound", "tour_length", "sensor_nodes", "sensor_k", "safety_vars", "rations_target"],
    "crates": ["case_id", "crate_id", "cat", "weight", "value", "expiry", "serial"],
    "locations": ["case_id", "loc_id", "type", "penalty"],
    "roads": ["case_id", "road_no", "u", "v", "minutes", "cable"],
    "waves": ["case_id", "wave_no", "road_no"],
    "radio_log": ["case_id", "part", "text"],
    "radio_patterns": ["case_id", "pattern_no", "pattern", "count"],
    "radio_reports": ["case_id", "report_a", "report_b"],
    "windows": ["case_id", "window_id", "start", "finish", "value"],
    "incidents": ["case_id", "alarm_id", "tick", "priority"],
    "sites": ["case_id", "site_no", "x", "y"],
    "tour": ["case_id", "step", "site_no"],
    "pipeline_dims": ["case_id", "idx", "dim"],
    "drum_prices": ["case_id", "length", "price"],
    "sensor_edges": ["case_id", "u", "v"],
    "sensor_cover": ["case_id", "node"],
    "safety_rules": ["case_id", "rule_no", "lit_1", "lit_2", "lit_3"],
    "safety_planted": ["case_id", "switch", "value"],
    "rations": ["case_id", "item", "value", "planted"],
    "claims": ["case_id", "cargo_opt", "window_count_opt", "window_value_opt", "drum_opt", "tour_opt", "cover_min"],
}


def _claim_values(case):
    crates = case["crates"]
    capacity = case["cases"]["capacity"]
    dp = [0] * (capacity + 1)
    for crate in crates:
        for cap in range(capacity, crate["weight"] - 1, -1):
            dp[cap] = max(dp[cap], dp[cap - crate["weight"]] + crate["value"])
    windows = sorted(case["windows"], key=lambda x: (x["finish"], x["start"], x["window_id"]))
    count_dp, value_dp = [0], [0]
    for i, win in enumerate(windows, 1):
        compatible = max((j for j, prev in enumerate(windows[:i-1], 1) if prev["finish"] <= win["start"]), default=0)
        count_dp.append(max(count_dp[-1], count_dp[compatible] + 1))
        value_dp.append(max(value_dp[-1], value_dp[compatible] + win["value"]))
    drum = [0] * (len(case["drum_prices"]) + 1)
    prices = {x["length"]: x["price"] for x in case["drum_prices"]}
    for length in range(1, len(drum)):
        drum[length] = max(prices[cut] + drum[length-cut] for cut in range(1, length+1))
    sites = {x["site_no"]: x for x in case["sites"]}
    tour = case["cases"]["tour_length"]
    n = len(sites)
    # Held-Karp exact closed tour, practical for Tier S (at most 9 sites).
    if n <= 18:
        costs = {(1, 0): 0}
        for mask in range(1 << n):
            if not mask & 1:
                continue
            for end in range(n):
                current = costs.get((mask, end))
                if current is None:
                    continue
                for nxt in range(1, n):
                    if mask & (1 << nxt):
                        continue
                    dist = abs(sites[end]["x"] - sites[nxt]["x"]) + abs(sites[end]["y"] - sites[nxt]["y"])
                    key = (mask | (1 << nxt), nxt)
                    costs[key] = min(costs.get(key, 10**18), current + dist)
        full = (1 << n) - 1
        tour = min(costs[(full, end)] + abs(sites[end]["x"] - sites[0]["x"]) + abs(sites[end]["y"] - sites[0]["y"]) for end in range(1, n))
    nodes = case["cases"]["sensor_nodes"]
    edges = [(x["u"], x["v"]) for x in case["sensor_edges"]]
    cover = next(k for k in range(nodes + 1) if any(all(u in s or v in s for u, v in edges) for s in __import__("itertools").combinations(range(nodes), k)))
    return [dp[capacity], count_dp[-1], value_dp[-1], drum[-1], tour, cover]


def export_cases(cases, path):
    wb = Workbook()
    wb.remove(wb.active)
    grouped = {name: [] for name in SHEETS}
    for case in sorted(cases, key=lambda x: x["cases"]["case_id"]):
        cid = case["cases"]["case_id"]
        for sheet, headers in SHEETS.items():
            if sheet == "claims":
                if case["cases"]["tier"] == "S":
                    grouped[sheet].append([cid, *_claim_values(case)])
            elif sheet == "cases":
                grouped[sheet].append([case["cases"][key] for key in headers])
            elif sheet == "radio_reports":
                report = case[sheet]
                grouped[sheet].append([cid, report["report_a"], report["report_b"]])
            elif sheet == "safety_planted":
                grouped[sheet].extend([[cid, row["switch"], row["value"]] for row in case[sheet]])
            else:
                rows = case.get(sheet, [])
                if sheet == "sensor_cover":
                    rows = case["sensor_cover"]
                for row in rows:
                    grouped[sheet].append([cid, *[row[key] for key in headers[1:]]])
    for name, headers in SHEETS.items():
        ws = wb.create_sheet(name)
        ws.append(headers)
        for row in grouped[name]:
            ws.append(row)
    fixed_time = datetime(2000, 1, 1, 0, 0, 0)
    wb.properties.created = fixed_time
    wb.properties.modified = fixed_time
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    wb.save(destination)
    # openpyxl otherwise stamps each ZIP member with the current time.
    # Normalize member timestamps to make identical data byte reproducible.
    normalized = destination.with_name(destination.name + ".normalized")
    with ZipFile(destination, "r") as source, ZipFile(normalized, "w", ZIP_DEFLATED, compresslevel=6) as target:
        for name in sorted(source.namelist()):
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            payload = source.read(name)
            if name == "docProps/core.xml":
                payload = re.sub(rb'(<dcterms:modified[^>]*>)[^<]*(</dcterms:modified>)', rb'\g<1>2000-01-01T00:00:00Z\g<2>', payload)
            target.writestr(info, payload, compress_type=ZIP_DEFLATED, compresslevel=6)
    normalized.replace(destination)
    return destination

