"""Deliberate fault injection (Section 7.2).

Each test builds a mutant of the submitted code by editing one line of its
source (a wrong boundary condition, a wrong tie rule, a missing validation
check, a wrong cost rule), runs the same checks the main suite uses, and
asserts that the checks FAIL on the mutant while they pass on the real code.
"""

import inspect
import random
import types

import pytest

import src.decisions.alarms as alarms
import src.decisions.cargo as cargo
import src.decisions.routing as routing
import src.decisions.scheduling as scheduling
from tests import reference


def mutant(module, old, new):
    """Copy ``module`` with one source edit applied (must change the code)."""
    source = inspect.getsource(module)
    assert old in source, f"mutation target not found: {old!r}"
    copy = types.ModuleType(module.__name__ + "_mutant")
    exec(compile(source.replace(old, new, 1), module.__file__ + " (mutant)", "exec"), copy.__dict__)
    return copy


# ---- checks shared by real code and mutants --------------------------------
def check_windows(module):
    for seed in range(30):
        rng = random.Random(seed)
        rows = []
        for i in range(1, 9):
            start = rng.randrange(0, 60, 10)  # multiples of 10: many touching windows
            rows.append({"window_id": i, "start": start, "finish": start + rng.choice((10, 20)), "value": rng.randint(1, 9)})
        for objective in ("value", "count"):
            assert module.weighted_interval_schedule(rows, objective)["objective"] == reference.windows_exhaustive(rows, objective)


def check_alarms(module):
    for seed in range(30):
        rng = random.Random(seed)
        items = [{"alarm_id": i, "tick": rng.randint(0, 5), "priority": rng.randint(1, 3)} for i in range(1, 25)]
        result = module.prioritize_alarms(items)
        assert list(zip(result["release_order"], result["release_ticks"])) == reference.alarm_release_reference(items)


def check_cargo_validation(module):
    with pytest.raises(ValueError):
        module.solve_knapsack([{"crate_id": 1, "weight": 0, "value": 50}], 10)


def check_routes(module):
    for seed in range(10):
        rng = random.Random(seed)
        locations = [{"loc_id": 0, "penalty": 0}] + [{"loc_id": i, "penalty": rng.choice((0, 2, 6))} for i in range(1, 12)]
        roads = [{"road_no": i - 1, "u": rng.randrange(i), "v": i, "minutes": rng.randint(1, 9)} for i in range(1, 12)]
        roads += [{"road_no": 11 + j, "u": a, "v": b, "minutes": rng.randint(1, 9)} for j, (a, b) in enumerate([(0, 5), (2, 9), (3, 11), (1, 7)])]
        expected = reference.bellman_ford(locations, roads)
        result = module.dijkstra(locations, roads)
        assert all(result["paths"][n]["cost"] == c for n, c in expected.items())


def check_ratio_ties(module):
    # 333333333333333333/999999999999999998 is slightly above 1/3 but equal as a float
    crates = [{"crate_id": 1, "weight": 3, "value": 1}, {"crate_id": 2, "weight": 999999999999999998, "value": 333333333333333333}]
    assert module.greedy_value_per_weight(crates, 10**18 + 10)["crate_ids"] == [2, 1]


# ---- the real code passes ---------------------------------------------------
def test_real_code_passes_all_checks():
    check_windows(scheduling)
    check_alarms(alarms)
    check_cargo_validation(cargo)
    check_routes(routing)
    check_ratio_ties(cargo)


# ---- each mutant is caught ----------------------------------------------------
def test_wrong_boundary_condition_is_caught():
    # touching windows treated as overlapping (< instead of <=)
    broken = mutant(scheduling, "if finishes[middle] <= row[\"start\"]:", "if finishes[middle] < row[\"start\"]:")
    with pytest.raises(AssertionError):
        check_windows(broken)


def test_wrong_tie_rule_is_caught():
    # equal priority broken by alarm_id descending instead of tick, then id ascending
    broken = mutant(alarms, 'return (-alarm["priority"], alarm["tick"], alarm["alarm_id"])', 'return (-alarm["priority"], -alarm["alarm_id"], 0)')
    with pytest.raises(AssertionError):
        check_alarms(broken)


def test_missing_validation_check_is_caught():
    broken = mutant(cargo, 'if crate["weight"] <= 0 or crate["value"] < 0:', 'if False:')
    with pytest.raises((AssertionError, pytest.fail.Exception)):
        check_cargo_validation(broken)


def test_wrong_cost_rule_is_caught():
    # destination penalty forgotten: cost = minutes only
    broken = mutant(routing, "candidate = cost + minutes + penalties[other]", "candidate = cost + minutes")
    with pytest.raises(AssertionError):
        check_routes(broken)


def test_float_ratio_is_caught():
    # value/weight compared as floats instead of exact fractions
    broken_common = mutant(__import__("src.decisions.common", fromlist=["x"]),
                           'return (-Fraction(crate["value"], crate["weight"]), crate["crate_id"])',
                           'return (-(crate["value"] / crate["weight"]), crate["crate_id"])')
    broken = mutant(cargo, "from src.decisions.common import OpCounter, merge_sort, ratio_key", "")
    broken.OpCounter, broken.merge_sort, broken.ratio_key = broken_common.OpCounter, broken_common.merge_sort, broken_common.ratio_key
    with pytest.raises(AssertionError):
        check_ratio_ties(broken)
