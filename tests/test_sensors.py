
import random

from generator.modules.sensors import (
    generate_sensor_graph,
    validate_sensor_cover,
)


def test_sensor_graph_has_enough_edges():
    edges, cover = generate_sensor_graph(random.Random(19), 12)
    assert len(edges) >= 11


def test_planted_cover_covers_every_edge():
    edges, cover = generate_sensor_graph(random.Random(19), 12)
    assert validate_sensor_cover(edges, cover, 12)


def test_sensor_edges_have_no_duplicates():
    edges, _ = generate_sensor_graph(random.Random(19), 12)
    pairs = [(x["u"], x["v"]) for x in edges]

    assert len(pairs) == len(set(pairs))


def test_edges_have_no_self_loops():
    edges, _ = generate_sensor_graph(random.Random(19), 12)
    assert all(x["u"] < x["v"] for x in edges)

