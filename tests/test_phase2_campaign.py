from copy import deepcopy

import pytest

from src.campaign import run_case
from src.data_loader import load_cases
from src.validation import require_valid_dataset


@pytest.fixture(scope="module")
def cases():
    return load_cases("data/cases.xlsx")


def _without_timing(result):
    output = deepcopy(result)
    output.pop("timings_ns")
    return output


def test_loader_exposes_every_phase_one_case(cases):
    assert len(cases) == 50
    assert cases[0]["case"]["case_id"] == "19-00"
    assert {case["case"]["tier"] for case in cases} == {"S", "M", "L", "X"}
    assert all("radio_reports" in case and "crates" in case and "safety_rules" in case for case in cases)


def test_tier_s_engine_results_match_exported_claims(cases):
    case = cases[0]
    result = run_case(case)
    claims = case["claims"]
    assert result["cargo"]["primary"]["value"] == claims["cargo_opt"]
    assert result["windows"]["by_count"]["objective"] == claims["window_count_opt"]
    assert result["windows"]["by_value"]["objective"] == claims["window_value_opt"]
    assert result["drums"]["revenue"] == claims["drum_opt"]
    assert result["tour"]["optimal"]
    assert result["tour"]["length"] == claims["tour_opt"]
    assert result["sensor_cover"]["optimal"]
    assert result["sensor_cover"]["size"] == claims["cover_min"]
    assert result["safety"]["satisfiable"]
    assert result["rations"]["primary"]["feasible"]
    assert result["serials"]["multiplication"]["matches"]


def test_landslide_closures_surface_unreachable_target(cases):
    case = next(case for case in cases if case["case"]["scenario"] == 5)
    result = run_case(case)
    final_phase = result["routes"][-1]
    assert any(plan["fastest"]["minutes"] is None for plan in final_phase["targets"])
    assert any("unreachable" in warning for warning in result["warnings"])


def test_case_execution_is_deterministic_except_for_measurements(cases):
    first = _without_timing(run_case(cases[0]))
    second = _without_timing(run_case(cases[0]))
    assert first == second


def test_fault_injection_rejects_bad_crate_weight(cases):
    damaged = deepcopy(cases[0])
    damaged["crates"][0]["weight"] = 0
    with pytest.raises(ValueError):
        run_case(damaged)


def test_invalid_workbook_is_rejected_before_campaign_execution():
    with pytest.raises(ValueError):
        require_valid_dataset("validator/tests/invalid_cases/invalid_a.xlsx")

