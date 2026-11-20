"""Load Phase 1 workbooks and the official Phase 2 master release.

The staff release is a ZIP of large CSV tables. ``iter_master_cases`` streams
the tables in case order so the complete release never needs to be unpacked or
held in memory. Its case dictionaries match workbook cases and add provenance.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook

from generator.export_excel import SHEETS


PROVENANCE_COLUMNS = ("group_no", "orig_case_id")
INT_COLUMNS = {
    "group_seed", "case_no", "scenario", "capacity", "target_0", "target_1",
    "target_2", "edit_bound", "tour_length", "sensor_nodes", "sensor_k",
    "safety_vars", "rations_target", "crate_id", "cat", "weight", "value",
    "expiry", "serial", "loc_id", "penalty", "road_no", "u", "v", "minutes",
    "cable", "wave_no", "part", "pattern_no", "count", "window_id", "start",
    "finish", "alarm_id", "tick", "priority", "site_no", "x", "y", "step",
    "idx", "dim", "length", "price", "node", "rule_no", "lit_1", "lit_2",
    "lit_3", "switch", "planted", "item", "cargo_opt", "window_count_opt",
    "window_value_opt", "drum_opt", "tour_opt", "cover_min",
}


def _normalise_row(row):
    return {key: int(value) if key in INT_COLUMNS and value not in ("", None) else value for key, value in row.items()}


def load_workbook_cases(path):
    """Read a Phase 1 XLSX workbook into plain case dictionaries."""
    path = Path(path)
    workbook = load_workbook(path, read_only=True, data_only=True)
    if workbook.sheetnames != list(SHEETS):
        raise ValueError("Workbook sheet names/order do not match the Phase 1 schema")
    tables = {}
    for name, headers in SHEETS.items():
        ws = workbook[name]
        actual = next(ws.iter_rows(min_row=1, max_row=1, values_only=True))
        if tuple(actual) != tuple(headers):
            raise ValueError(f"{name}: unexpected headers")
        tables[name] = [dict(zip(headers, row)) for row in ws.iter_rows(min_row=2, values_only=True) if any(value is not None for value in row)]
    cases = {row["case_id"]: {"case": row, "provenance": {"group_no": str(row["group_seed"]), "orig_case_id": row["case_id"]}} for row in tables["cases"]}
    for name, rows in tables.items():
        if name in ("cases", "claims"):
            continue
        for row in rows:
            if name == "radio_reports":
                cases[row["case_id"]][name] = {key: value for key, value in row.items() if key != "case_id"}
            else:
                cases[row["case_id"]].setdefault(name, []).append({key: value for key, value in row.items() if key != "case_id"})
    for row in tables["claims"]:
        cases[row["case_id"]]["claims"] = {key: value for key, value in row.items() if key != "case_id"}
    return [cases[case_id] for case_id in sorted(cases)]


def _master_table_rows(archive, table):
    raw = archive.open(f"{table}.csv")
    reader = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8", newline=""))
    try:
        for row in reader:
            yield _normalise_row(row)
    finally:
        raw.close()


def _grouped(rows):
    """Yield successive case-ID groups; master tables are staff-sorted."""
    current_id, group = None, []
    for row in rows:
        case_id = row["case_id"]
        if current_id is None:
            current_id = case_id
        if case_id != current_id:
            yield current_id, group
            current_id, group = case_id, []
        group.append(row)
    if current_id is not None:
        yield current_id, group


def _strip_master_columns(row):
    """Drop the case key and master-only provenance columns from a module row."""
    return {key: value for key, value in row.items() if key not in ("case_id", *PROVENANCE_COLUMNS)}


def _case_from_master(row):
    case = {key: row[key] for key in SHEETS["cases"]}
    return {"case": case, "provenance": {key: row[key] for key in PROVENANCE_COLUMNS}}


def iter_master_cases(path, case_ids=None, limit=None):
    """Stream official-release cases, optionally selecting IDs without unpacking."""
    wanted = set(case_ids) if case_ids else None
    if limit is not None and limit <= 0:
        return
    emitted = 0
    with ZipFile(path) as archive:
        case_order = [row["case_id"] for row in _master_table_rows(archive, "cases")]
        positions = {case_id: index for index, case_id in enumerate(case_order)}
        if len(positions) != len(case_order):
            raise ValueError("Master cases.csv contains duplicate case IDs")
        if wanted is not None:
            unknown = wanted - positions.keys()
            if unknown:
                raise ValueError(f"Case IDs not in master release: {sorted(unknown)}")
        table_names = [name for name in SHEETS if name not in ("cases", "claims")]
        streams = {name: iter(_grouped(_master_table_rows(archive, name))) for name in table_names}
        buffered = {name: next(stream, (None, [])) for name, stream in streams.items()}
        claim_stream = iter(_grouped(_master_table_rows(archive, "claims")))
        buffered_claim = next(claim_stream, (None, []))

        def claim_position(claim_id):
            if claim_id not in positions:
                raise ValueError(f"claims.csv references unknown case ID {claim_id!r}")
            return positions[claim_id]

        for metadata in _master_table_rows(archive, "cases"):
            case_id = metadata["case_id"]
            position = positions[case_id]
            selected = wanted is None or case_id in wanted
            output = _case_from_master(metadata) if selected else None
            # Every table is sorted in cases.csv order, so each stream advances
            # exactly one group per case, whether or not the case is selected.
            for name, stream in streams.items():
                group_id, rows = buffered[name]
                if group_id != case_id:
                    raise ValueError(f"Master table {name}.csv is missing or misordered for {case_id}")
                if selected:
                    clean_rows = [_strip_master_columns(item) for item in rows]
                    output[name] = clean_rows[0] if name == "radio_reports" else clean_rows
                buffered[name] = next(stream, (None, []))
            # Claims are optional per case: drop stale groups, consume a match.
            while buffered_claim[0] is not None and claim_position(buffered_claim[0]) < position:
                buffered_claim = next(claim_stream, (None, []))
            if buffered_claim[0] == case_id:
                if selected:
                    output["claims"] = _strip_master_columns(buffered_claim[1][0])
                buffered_claim = next(claim_stream, (None, []))
            if not selected:
                continue
            emitted += 1
            yield output
            if limit is not None and emitted >= limit:
                return
            if wanted is not None and emitted >= len(wanted):
                return


def load_master_cases(path, case_ids=None, limit=None):
    return list(iter_master_cases(path, case_ids=case_ids, limit=limit))


def master_tier_sample_ids(path):
    """Return the first case ID of every tier in the release's case order."""
    samples = {}
    with ZipFile(path) as archive:
        for row in _master_table_rows(archive, "cases"):
            samples.setdefault(row["tier"], row["case_id"])
            if len(samples) == 4:
                break
    if set(samples) != {"S", "M", "L", "X"}:
        raise ValueError("Master release does not contain all four tiers")
    return samples


def load_cases(path, case_ids=None, limit=None):
    """Load a workbook or official master-release ZIP."""
    path = Path(path)
    if path.suffix.lower() == ".zip":
        return load_master_cases(path, case_ids=case_ids, limit=limit)
    cases = load_workbook_cases(path)
    if case_ids is not None:
        cases = [case for case in cases if case["case"]["case_id"] in set(case_ids)]
    return cases[:limit] if limit is not None else cases


GROUP_SEED = 19  # our group number (members.txt); Section 4.3 sample rule


def seed_sample_ids(path, n, seed=GROUP_SEED, tiers=("S", "M", "L", "X")):
    """Section 4.3 samples: per tier, the cases at positions s mod 7,
    s mod 7 + 7, s mod 7 + 14, ... in master order, taking the first ``n``."""
    by_tier = {tier: [] for tier in tiers}
    with ZipFile(path) as archive:
        for row in _master_table_rows(archive, "cases"):
            if row["tier"] in by_tier:
                by_tier[row["tier"]].append(row["case_id"])
    offset = seed % 7
    return {tier: ids[offset::7][:n] for tier, ids in by_tier.items()}
