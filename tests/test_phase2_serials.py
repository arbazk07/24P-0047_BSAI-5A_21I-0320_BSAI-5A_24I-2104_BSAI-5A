import random

import pytest

from src.decisions.serials import (
    closest_serial_pair,
    closest_serial_pair_bruteforce,
    grade_school_multiply,
    karatsuba_multiply,
)


def test_sort_and_scan_matches_bruteforce_reference():
    rng = random.Random(19)
    for count in range(2, 20):
        serials = rng.sample(range(10_000_000, 99_999_999), count)
        crates = [{"crate_id": index + 1, "serial": serial} for index, serial in enumerate(serials)]
        assert closest_serial_pair(crates) == closest_serial_pair_bruteforce(crates)


def test_closest_pair_handles_empty_and_singleton_cases():
    assert closest_serial_pair([])["difference"] is None
    assert closest_serial_pair([{"crate_id": 1, "serial": 12}])["crate_ids"] == []


def test_multiplication_algorithms_match_python_integers():
    rng = random.Random(19)
    values = [(0, 7), (-99, 7), (12_345_678, 87_654_321)]
    values.extend((rng.randint(-10**30, 10**30), rng.randint(-10**30, 10**30)) for _ in range(20))
    for left, right in values:
        assert grade_school_multiply(left, right) == left * right
        assert karatsuba_multiply(left, right, cutoff_digits=2) == left * right


def test_serial_operations_reject_invalid_input():
    with pytest.raises(TypeError):
        grade_school_multiply("7", 2)
    with pytest.raises(ValueError):
        karatsuba_multiply(1, 2, cutoff_digits=0)

