"""Integration tests: module report and the seven-day campaign."""

from copy import deepcopy

import pytest

from src.campaign import CALENDAR, InvariantError, day_world, play_day, run_case, seven_day_campaign
from src.data_loader import load_cases
from src.validation import require_valid_dataset


@pytest.fixture(scope="module")
def cases():
    return load_cases("data/cases.xlsx")


def _without_timing(result):
    output = deepcopy(result)
    output.pop("timings_ns")
    return output


def test_tier_s_module_report_matches_claims(cases):
    result = run_case(cases[0])
    assert result["claims_check"] and all(value is True for value in result["claims_check"].values())
    assert not [w for w in result["warnings"] if "mismatch" in w]


def test_module_report_is_deterministic_except_for_timing(cases):
    assert _without_timing(run_case(cases[0])) == _without_timing(run_case(cases[0]))


def test_fault_injection_rejects_bad_crate_weight(cases):
    damaged = deepcopy(cases[0])
    damaged["crates"][0]["weight"] = 0
    with pytest.raises(ValueError):
        run_case(damaged)


def test_invalid_workbook_is_rejected_before_campaign_execution():
    with pytest.raises(ValueError):
        require_valid_dataset("validator/tests/invalid_cases/invalid_a.xlsx")


def test_day_world_applies_the_calendar(cases):
    case = cases[0]
    storm = day_world(case, CALENDAR[1])
    base_minutes = {r["road_no"]: r["minutes"] for r in case["roads"]}
    assert all(r["minutes"] == -(-3 * base_minutes[r["road_no"]] // 2) for r in storm["roads"])  # ceil(1.5 m)
    assert storm["added_alarm"]["priority"] == 9 and storm["added_alarm"]["tick"] == 0
    tools = {c["crate_id"]: c["value"] for c in case["crates"]}
    assert all(c["value"] == tools[c["crate_id"]] * (2 if c["cat"] == 3 else 1) for c in storm["crates"])
    assert all((w["window_id"] + 2) % 5 for w in storm["windows"])
    danger = day_world(case, CALENDAR[3])
    base_penalty = {l["loc_id"]: l["penalty"] for l in case["locations"]}
    assert all(l["penalty"] == (2 * base_penalty[l["loc_id"]] if base_penalty[l["loc_id"]] >= 2 else base_penalty[l["loc_id"]]) for l in danger["locations"])
    flood = day_world(case, CALENDAR[5])
    assert flood["closed"] == sorted(r["road_no"] for r in case["waves"])
    waves = sorted({r["wave_no"] for r in case["waves"]})
    medical = day_world(case, CALENDAR[4])
    assert medical["wave"] == waves[3 % len(waves)]  # wave i means wave (i mod number of waves)
    assert medical["destination"] == case["case"]["target_1"]


def test_seven_day_campaign_runs_and_checks_constraints(cases):
    for case in (cases[0], cases[25], next(c for c in cases if c["case"]["case_no"] == 47)):
        result = seven_day_campaign(case)
        assert [d["day"] for d in result["days"]] == list(range(1, 8))
        evacuation = result["days"][6]
        assert evacuation["loading"] is None and evacuation["route"]["back_cost"] is None  # no loading, one-way
        for day in result["days"]:
            assert day["constraints_checked"]
            if day["outcome"] != "trip made":
                assert day["loading"] is None  # skipped trip: nothing loaded
            if day["loading"]:
                assert day["loading"]["value"] >= day["loading"]["baseline_value"]


def test_campaign_refuses_an_invalid_output(cases, monkeypatch):
    import src.campaign as campaign
    real = campaign.solve_knapsack

    def overloaded(crates, capacity):
        result = real(crates, capacity)
        return {**result, "weight": capacity + 1}

    monkeypatch.setattr(campaign, "solve_knapsack", overloaded)
    with pytest.raises(InvariantError):
        play_day(cases[0], CALENDAR[0])
