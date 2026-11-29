
from generator.case_builder import build_case
from generator.global_checks import (
    check_global_variety,
    check_safety_density,
)


def test_safety_density_is_valid_for_one_medium_case():
    case = build_case(20, 19)
    ratio = len(case["safety_rules"]) / case["cases"]["safety_vars"]

    assert 2.5 <= ratio <= 6.0


def test_global_checks_detect_wrong_case_count():
    assert check_global_variety([])


def test_global_checks_accept_empty_safety_density_list():
    # No M/L cases means there are no density violations to report.
    assert check_safety_density([]) == []

