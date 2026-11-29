
import random

from generator.modules.windows import (
    generate_windows,
    overlap_count,
    validate_windows,
)


def test_windows_are_valid():
    windows = generate_windows(random.Random(19), 20, 1)
    assert validate_windows(windows)


def test_two_touching_pairs_exist():
    windows = generate_windows(random.Random(19), 20, 1)

    touching_pairs = sum(
        1
        for a in windows
        for b in windows
        if a["window_id"] < b["window_id"]
        and (a["finish"] == b["start"] or b["finish"] == a["start"])
    )

    assert touching_pairs >= 2


def test_coastal_windows_overlap():
    windows = generate_windows(random.Random(19), 20, 3)
    assert overlap_count(windows) > 0


def test_window_ids_are_unique():
    windows = generate_windows(random.Random(19), 20, 1)
    ids = [x["window_id"] for x in windows]
    assert len(ids) == len(set(ids))

