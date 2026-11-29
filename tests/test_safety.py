
import random

from generator.modules.safety import (
    generate_safety,
    validate_safety,
)


def test_safety_assignment_satisfies_all_rules():
    rules, planted = generate_safety(random.Random(19), 8)
    assert validate_safety(rules, planted, 8)


def test_safety_has_three_distinct_switches_per_rule():
    rules, _ = generate_safety(random.Random(19), 8)

    for rule in rules:
        switches = {
            abs(rule["lit_1"]),
            abs(rule["lit_2"]),
            abs(rule["lit_3"]),
        }
        assert len(switches) == 3


def test_safety_rule_count():
    rules, _ = generate_safety(random.Random(19), 8)
    assert 16 <= len(rules) <= 48


def test_safety_is_reproducible():
    a = generate_safety(random.Random(19), 8)
    b = generate_safety(random.Random(19), 8)
    assert a == b

