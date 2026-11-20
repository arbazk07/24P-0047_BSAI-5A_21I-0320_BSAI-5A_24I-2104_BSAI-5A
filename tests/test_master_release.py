"""Tests for the official master-release ZIP loader and validator.

Most tests build a small master-style ZIP from the Phase 1 workbook so they
run anywhere. Tests marked ``needs_release`` use the real staff archive when
it is available (``LIFELINE_MASTER_ZIP``, ``data/master_release_v1.zip`` or
the original download path) and are skipped otherwise. The real archive is
only ever read, never copied or modified by the tests.
"""

import csv
import hashlib
import io
import os
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pytest
from openpyxl import load_workbook

from generator.export_excel import SHEETS
from src.data_loader import iter_master_cases, load_cases, master_tier_sample_ids
from src.validation import require_valid_dataset, validate_dataset, validate_master_release

ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = ROOT / "data" / "cases.xlsx"
SAMPLE_IDS = {"S": "1-00", "M": "1-20", "L": "1-40", "X": "1-46"}


def _release_path():
    candidates = [
        os.environ.get("LIFELINE_MASTER_ZIP"),
        ROOT / "data" / "master_release_v1.zip",
        Path.home() / "Downloads" / "archive (3).zip",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return Path(candidate)
    return None


RELEASE = _release_path()
needs_release = pytest.mark.skipif(RELEASE is None, reason="official master release ZIP not available")


def _workbook_tables(case_ids):
    workbook = load_workbook(WORKBOOK, read_only=True, data_only=True)
    tables = {}
    for name, headers in SHEETS.items():
        rows = workbook[name].iter_rows(min_row=2, values_only=True)
        tables[name] = [list(row) for row in rows if row[0] in case_ids]
    return tables


def _csv_value(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _build_release(path, case_ids, drop_claims=(), corrupt=None):
    """Write a master-format ZIP for ``case_ids`` taken from the workbook."""
    tables = _workbook_tables(set(case_ids))
    order = {case_id: index for index, case_id in enumerate(case_ids)}
    members = {}
    for name, headers in SHEETS.items():
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(list(headers) + ["group_no", "orig_case_id"])
        rows = sorted(tables[name], key=lambda row: order[row[0]])
        for row in rows:
            if name == "claims" and row[0] in drop_claims:
                continue
            writer.writerow([_csv_value(value) for value in row] + [row[0].split("-")[0], row[0]])
        members[f"{name}.csv"] = buffer.getvalue().encode("utf-8")
    checksums = "".join(f"{hashlib.sha256(data).hexdigest()}  {member}\n" for member, data in members.items())
    if corrupt:
        members[corrupt] = members[corrupt] + b"\n"
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        archive.writestr("CHECKSUMS.txt", checksums)
        for member, data in members.items():
            archive.writestr(member, data)
    return path


@pytest.fixture(scope="module")
def workbook_cases():
    return {case["case"]["case_id"]: case for case in load_cases(WORKBOOK)}


@pytest.fixture
def mini_release(tmp_path, workbook_cases):
    # Deliberately non-lexical order, as in the real release (e.g. "43R-00").
    case_ids = ["19-20", "19-00", "19-40", "19-46", "19-01"]
    return _build_release(tmp_path / "mini.zip", case_ids), case_ids


def test_synthetic_release_validates(mini_release):
    path, _ = mini_release
    assert validate_master_release(path) == []
    assert validate_dataset(path) == {"master_release": []}
    assert require_valid_dataset(path)


def test_checksum_mismatch_is_reported(tmp_path):
    path = _build_release(tmp_path / "bad.zip", ["19-00"], corrupt="crates.csv")
    assert validate_master_release(path) == ["checksum mismatch: crates.csv"]
    with pytest.raises(ValueError, match="checksum mismatch"):
        require_valid_dataset(path)


def test_missing_checksum_file_is_reported(tmp_path):
    path = tmp_path / "nochecksums.zip"
    with ZipFile(path, "w") as archive:
        archive.writestr("cases.csv", "case_id\n")
    assert validate_master_release(path) == ["master release has no CHECKSUMS.txt"]


def test_streamed_cases_match_workbook_and_follow_release_order(mini_release, workbook_cases):
    path, case_ids = mini_release
    streamed = list(iter_master_cases(path))
    assert [case["case"]["case_id"] for case in streamed] == case_ids
    for case in streamed:
        case_id = case["case"]["case_id"]
        assert case["provenance"] == {"group_no": "19", "orig_case_id": case_id}
        expected = dict(workbook_cases[case_id])
        expected.pop("provenance")
        actual = dict(case)
        actual.pop("provenance")
        assert actual == expected


def test_provenance_columns_are_stripped_from_module_rows(mini_release):
    path, _ = mini_release
    case = next(iter_master_cases(path))
    for name in SHEETS:
        if name == "cases" or name not in case:
            continue
        rows = case[name] if isinstance(case[name], list) else [case[name]]
        for row in rows:
            assert not {"case_id", "group_no", "orig_case_id"} & set(row)


def test_selection_and_limit(mini_release):
    path, _ = mini_release
    assert [c["case"]["case_id"] for c in load_cases(path, case_ids=["19-40"])] == ["19-40"]
    assert [c["case"]["case_id"] for c in load_cases(path, case_ids=["19-46", "19-00"])] == ["19-00", "19-46"]
    assert [c["case"]["case_id"] for c in load_cases(path, limit=2)] == ["19-20", "19-00"]
    assert load_cases(path, limit=0) == []
    with pytest.raises(ValueError, match="not in master release"):
        load_cases(path, case_ids=["99-99"])


def test_claims_survive_skipped_cases(tmp_path):
    # Skipping a case that has a claim must not lose the claims of later cases.
    path = _build_release(tmp_path / "claims.zip", ["19-00", "19-01", "19-02"], drop_claims={"19-01"})
    cases = load_cases(path, case_ids=["19-02"])
    assert "claims" in cases[0]
    everything = load_cases(path)
    assert ["claims" in case for case in everything] == [True, False, True]


def test_tier_samples_use_release_order(mini_release):
    path, _ = mini_release
    assert master_tier_sample_ids(path) == {"M": "19-20", "S": "19-00", "L": "19-40", "X": "19-46"}


def test_workbook_loader_still_supports_phase_one(workbook_cases):
    assert len(workbook_cases) == 50
    assert workbook_cases["19-00"]["provenance"] == {"group_no": "19", "orig_case_id": "19-00"}


@needs_release
def test_official_release_checksums_and_headers():
    assert validate_master_release(RELEASE) == []


@needs_release
def test_official_release_representative_cases():
    assert master_tier_sample_ids(RELEASE) == SAMPLE_IDS
    cases = load_cases(RELEASE, case_ids=list(SAMPLE_IDS.values()))
    assert [(c["case"]["case_id"], c["case"]["tier"]) for c in cases] == [(v, k) for k, v in SAMPLE_IDS.items()]
    for case in cases:
        assert case["provenance"] == {"group_no": "1", "orig_case_id": case["case"]["case_id"]}
        assert case["crates"] and case["locations"]
        # The release publishes certified claims for tier S cases only.
        assert ("claims" in case) == (case["case"]["tier"] == "S")


def test_master_module_report_streams_ndjson_with_metadata(mini_release, tmp_path):
    import json

    from src.campaign import run_module_report

    path, _ = mini_release
    output = tmp_path / "out"
    (output / "sample_outputs").mkdir(parents=True)
    (output / "sample_outputs" / "s_case_stale-00.json").write_text("{}", encoding="utf-8")
    results, summary = run_module_report(path, output, case_ids=["19-00", "19-46"])
    assert results == []  # master results are streamed, not held in memory
    assert summary["dataset"] == "master_release_v1"
    assert summary["case_ids"] == ["19-00", "19-46"]
    assert summary["claim_mismatch_count"] == 0
    lines = [json.loads(line) for line in (output / "module_report.ndjson").read_text(encoding="utf-8").splitlines()]
    assert [line["case_id"] for line in lines] == ["19-00", "19-46"]
    assert all(line["dataset"] == "master_release_v1" for line in lines)
    assert lines[0]["provenance"] == {"group_no": "19", "orig_case_id": "19-00"}
    assert lines[0]["claims_check"] and all(lines[0]["claims_check"].values())
    assert sorted(p.name for p in (output / "sample_outputs").iterdir()) == ["s_case_19-00.json", "x_case_19-46.json"]


def test_seed_sample_rule(mini_release):
    from src.data_loader import seed_sample_ids

    path, _ = mini_release
    # tiers in mini release order: S = [19-00, 19-01]; with s = 19, s mod 7 = 5 is past the end
    assert seed_sample_ids(path, 2) == {"S": [], "M": [], "L": [], "X": []}
    assert seed_sample_ids(path, 2, seed=7) == {"S": ["19-00"], "M": ["19-20"], "L": ["19-40"], "X": ["19-46"]}


TRAPS = ["2-47", "4-46", "6-49", "8-48"]


@pytest.fixture(scope="module")
def trap_cases():
    if RELEASE is None:
        pytest.skip("official master release ZIP not available")
    return {c["case"]["case_id"]: c for c in load_cases(RELEASE, case_ids=TRAPS)}


@needs_release
def test_seed_sample_of_the_release():
    from src.data_loader import seed_sample_ids

    samples = seed_sample_ids(RELEASE, 4)
    assert samples["S"][0] == "1-05" and samples["M"][0] == "1-25" and samples["L"][0] == "1-45"
    assert samples["X"] == TRAPS


@needs_release
def test_best_looking_crate_trap(trap_cases):
    from src.decisions.cargo import greedy_value_per_weight, solve_knapsack

    case = trap_cases["2-47"]
    exact = solve_knapsack(case["crates"], case["case"]["capacity"])
    greedy = greedy_value_per_weight(case["crates"], case["case"]["capacity"])
    assert greedy["value"] <= 0.6 * exact["value"]  # the trap rule, caught by the exact DP


@needs_release
def test_shortest_looks_cheapest_trap(trap_cases):
    from src.decisions.routing import dijkstra, fewest_roads

    case = trap_cases["8-48"]
    best = dijkstra(case["locations"], case["roads"])["paths"]
    hops = fewest_roads(case["locations"], case["roads"])["paths"]
    targets = [case["case"][f"target_{i}"] for i in range(3)]
    assert any(hops[t]["cost"] >= 1.5 * best[t]["cost"] for t in targets)


@needs_release
def test_near_miss_trap_kmp_counts(trap_cases):
    from src.decisions.radio import kmp_search, naive_search

    case = trap_cases["6-49"]
    text = "".join(r["text"] for r in sorted(case["radio_log"], key=lambda r: r["part"]))
    assert len(text) >= 50_000
    for row in case["radio_patterns"]:
        fast, slow = kmp_search(text, row["pattern"]), naive_search(text, row["pattern"])
        assert len(fast["positions"]) == row["count"] and fast["positions"] == slow["positions"]


@needs_release
def test_dock_order_trap_runs_in_campaign(trap_cases):
    from src.campaign import seven_day_campaign

    result = seven_day_campaign(trap_cases["4-46"])
    assert len(result["days"]) == 7 and result["totals"]["trips_skipped"] >= 1
