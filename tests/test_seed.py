
import pytest

from generator.seed import (
    get_case_id,
    get_tier,
    get_scenario,
    make_rng,
)


def test_case_id():
    assert get_case_id(19, 0) == "19-00"
    assert get_case_id(19, 9) == "19-09"
    assert get_case_id(19, 49) == "19-49"


def test_tiers():
    assert get_tier(0) == "S"
    assert get_tier(19) == "S"
    assert get_tier(20) == "M"
    assert get_tier(39) == "M"
    assert get_tier(40) == "L"
    assert get_tier(45) == "L"
    assert get_tier(46) == "X"
    assert get_tier(49) == "X"


def test_scenarios():
    assert get_scenario(0) == 1
    assert get_scenario(5) == 6
    assert get_scenario(6) == 1
    assert get_scenario(49) == 2


def test_invalid_case_numbers():
    with pytest.raises(ValueError):
        get_tier(50)

    with pytest.raises(ValueError):
        get_scenario(-1)


def test_random_generator_reproducibility():
    rng1 = make_rng(19, 0, "crates")
    rng2 = make_rng(19, 0, "crates")

    sequence1 = [rng1.randint(1, 100) for _ in range(10)]
    sequence2 = [rng2.randint(1, 100) for _ in range(10)]

    assert sequence1 == sequence2


def test_modules_have_independent_seeds():
    rng1 = make_rng(19, 0, "crates")
    rng2 = make_rng(19, 0, "roads")

    sequence1 = [rng1.randint(1, 100) for _ in range(10)]
    sequence2 = [rng2.randint(1, 100) for _ in range(10)]

    assert sequence1 != sequence2

