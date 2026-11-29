
import random

from generator.modules.waves import generate_waves, validate_waves


def sample_roads(count=20):
    return [
        {"road_no": i, "u": i, "v": i + 1}
        for i in range(count)
    ]


def test_waves_are_generated():
    roads = sample_roads()
    waves = generate_waves(roads, random.Random(19), 3, 1)

    assert len(waves) >= 3
    assert validate_waves(roads, waves)


def test_road_is_not_repeated():
    roads = sample_roads()
    waves = generate_waves(roads, random.Random(20), 3, 2)

    ids = [item["road_no"] for item in waves]
    assert len(ids) == len(set(ids))


def test_wave_size_limit():
    roads = sample_roads()
    waves = generate_waves(roads, random.Random(21), 3, 1)

    counts = {}
    for item in waves:
        counts[item["wave_no"]] = counts.get(item["wave_no"], 0) + 1

    assert all(value <= 5 for value in counts.values())


def test_invalid_wave_count():
    import pytest

    with pytest.raises(ValueError):
        generate_waves(sample_roads(), random.Random(19), 1, 1)

