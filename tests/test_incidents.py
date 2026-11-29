
import random

from generator.modules.incidents import (
    generate_incidents,
    validate_incidents,
)


def test_incidents_are_valid():
    incidents = generate_incidents(random.Random(19), 40, 1, "S")
    assert validate_incidents(incidents)


def test_priorities_include_six_distinct_values():
    incidents = generate_incidents(random.Random(19), 40, 1, "S")
    priorities = {x["priority"] for x in incidents}

    assert len(priorities) >= 6
    assert 1 in priorities


def test_alarm_ids_are_unique():
    incidents = generate_incidents(random.Random(19), 40, 1, "S")
    ids = [x["alarm_id"] for x in incidents]

    assert len(ids) == len(set(ids))


def test_ticks_are_nondecreasing():
    incidents = generate_incidents(random.Random(19), 300, 1, "M")
    ticks = [x["tick"] for x in incidents]

    assert ticks == sorted(ticks)
    assert ticks[0] == 0

