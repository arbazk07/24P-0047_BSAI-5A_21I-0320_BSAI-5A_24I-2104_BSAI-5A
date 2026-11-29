
import random

import pytest

from generator.modules.crates import (
    CATEGORY_NAMES,
    calculate_capacity,
    generate_crates,
)


def test_crate_count():
    rng = random.Random(19)

    crates = generate_crates(
        rng,
        count=12,
        scenario=1
    )

    assert len(crates) == 12


def test_crate_ids_are_unique_and_consecutive():
    rng = random.Random(19)

    crates = generate_crates(
        rng,
        count=20,
        scenario=2
    )

    crate_ids = [
        crate["crate_id"]
        for crate in crates
    ]

    assert crate_ids == list(range(1, 21))


def test_crate_fields_are_within_valid_ranges():
    rng = random.Random(19)

    crates = generate_crates(
        rng,
        count=30,
        scenario=3
    )

    for crate in crates:
        assert crate["cat"] in CATEGORY_NAMES
        assert 1 <= crate["weight"] <= 20
        assert 10 <= crate["value"] <= 100
        assert 0 <= crate["expiry"] <= 999
        assert 10_000_000 <= crate["serial"] <= 99_999_999


def test_serial_numbers_are_unique():
    rng = random.Random(19)

    crates = generate_crates(
        rng,
        count=100,
        scenario=4
    )

    serials = [
        crate["serial"]
        for crate in crates
    ]

    assert len(serials) == len(set(serials))


def test_delta_flood_has_at_least_55_percent_food_and_water():
    rng = random.Random(19)

    crates = generate_crates(
        rng,
        count=20,
        scenario=1
    )

    food_and_water = sum(
        1
        for crate in crates
        if crate["cat"] in (0, 1)
    )

    assert food_and_water >= 0.55 * len(crates)


def test_capacity_is_between_10_and_70_percent():
    rng = random.Random(19)

    crates = generate_crates(
        rng,
        count=20,
        scenario=2
    )

    capacity_rng = random.Random(20)

    capacity = calculate_capacity(
        crates,
        capacity_rng
    )

    total_weight = sum(
        crate["weight"]
        for crate in crates
    )

    assert capacity >= 0.10 * total_weight
    assert capacity <= 0.70 * total_weight


def test_crate_generation_is_reproducible():
    crates_a = generate_crates(
        random.Random(123),
        count=20,
        scenario=1
    )

    crates_b = generate_crates(
        random.Random(123),
        count=20,
        scenario=1
    )

    assert crates_a == crates_b


def test_capacity_rejects_empty_crates():
    with pytest.raises(ValueError):
        calculate_capacity([], random.Random(19))


def test_invalid_crate_count_is_rejected():
    with pytest.raises(ValueError):
        generate_crates(
            random.Random(19),
            count=5,
            scenario=1
        )


def test_invalid_scenario_is_rejected():
    with pytest.raises(ValueError):
        generate_crates(
            random.Random(19),
            count=12,
            scenario=7
        )

