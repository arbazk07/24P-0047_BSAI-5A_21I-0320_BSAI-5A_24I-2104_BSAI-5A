
import random

from generator.modules.radio import (
    count_overlapping,
    edit_distance,
    generate_radio_log,
    generate_radio_patterns,
    generate_radio_reports,
    join_radio_log,
)


def test_log_parts_are_limited():
    parts = generate_radio_log(random.Random(19), 25000)
    assert len(parts) == 3
    assert all(len(part["text"]) <= 10000 for part in parts)


def test_log_is_reproducible():
    a = generate_radio_log(random.Random(19), 500)
    b = generate_radio_log(random.Random(19), 500)
    assert a == b


def test_overlapping_occurrences():
    assert count_overlapping("AAAA", "AA") == 3


def test_patterns_have_six_required_lengths():
    parts = generate_radio_log(random.Random(19), 500)
    text = join_radio_log(parts)
    patterns = generate_radio_patterns(random.Random(20), text)

    assert [len(x["pattern"]) for x in patterns] == [2, 4, 8, 12, 20, 40]
    assert any(x["count"] > 0 for x in patterns)
    assert any(x["count"] == 0 for x in patterns)


def test_edit_distance():
    assert edit_distance("kitten", "sitting") == 3


def test_reports_respect_edit_bound():
    result = generate_radio_reports(random.Random(19), 20)
    distance = edit_distance(result["report_a"], result["report_b"])

    assert distance <= result["edit_bound"]

