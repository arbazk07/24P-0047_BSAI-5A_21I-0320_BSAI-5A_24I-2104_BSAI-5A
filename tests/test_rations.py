
import random

from generator.modules.rations import (
    generate_rations,
    validate_rations,
)


def test_rations_are_valid():
    rows, target = generate_rations(random.Random(19), 12)
    assert validate_rations(rows, target)


def test_planted_total_matches_target():
    rows, target = generate_rations(random.Random(19), 12)

    actual = sum(
        row["value"]
        for row in rows
        if row["planted"] == 1
    )

    assert actual == target


def test_ration_values_are_positive():
    rows, _ = generate_rations(random.Random(19), 20)
    assert all(row["value"] > 0 for row in rows)


def test_rations_are_reproducible():
    a = generate_rations(random.Random(19), 12)
    b = generate_rations(random.Random(19), 12)
    assert a == b

