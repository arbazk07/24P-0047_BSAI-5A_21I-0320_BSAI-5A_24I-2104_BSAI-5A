
import math

from generator.seed import make_rng
from generator.modules.locations import generate_locations
from generator.modules.roads import generate_roads, is_connected


def create_first_case():
    locations_rng = make_rng(19, 0, "locations")
    roads_rng = make_rng(19, 0, "roads")

    locations = generate_locations(locations_rng, count=8)
    roads = generate_roads(locations, roads_rng, edge_count=10)

    return locations, roads


def test_location_requirements():
    locations, _ = create_first_case()

    assert len(locations) == 8

    assert locations[0]["type"] == "D"
    assert locations[0]["penalty"] == 0

    types = [location["type"] for location in locations]

    assert "S" in types
    assert "H" in types

    targets = sum(
        1 for location in locations
        if location["type"] in ("S", "H")
    )

    assert targets >= 3

    high_penalty = sum(
        1 for location in locations
        if location["penalty"] >= 2
    )

    assert high_penalty >= math.ceil(0.40 * len(locations))


def test_road_requirements():
    locations, roads = create_first_case()

    assert len(roads) == 10

    average_degree = 2 * len(roads) / len(locations)

    assert 2.2 <= average_degree <= 3.2

    assert is_connected(locations, roads)


def test_road_ids_and_edges():
    locations, roads = create_first_case()

    assert [road["road_no"] for road in roads] == list(range(10))

    edges = [(road["u"], road["v"]) for road in roads]

    assert len(edges) == len(set(edges))

    for road in roads:
        assert road["u"] < road["v"]
        assert 1 <= road["minutes"] <= 60
        assert 1 <= road["cable"] <= 100


def test_generation_is_reproducible():
    locations1, roads1 = create_first_case()
    locations2, roads2 = create_first_case()

    assert locations1 == locations2
    assert roads1 == roads2


def test_invalid_location_count():
    import pytest

    rng = make_rng(19, 0, "locations")

    with pytest.raises(ValueError):
        generate_locations(rng, count=3)


def test_invalid_road_count():
    import pytest

    locations, _ = create_first_case()
    rng = make_rng(19, 0, "roads")

    with pytest.raises(ValueError):
        generate_roads(locations, rng, edge_count=3)

