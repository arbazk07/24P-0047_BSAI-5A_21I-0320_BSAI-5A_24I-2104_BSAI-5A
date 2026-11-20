"""Unit, boundary, reference and invariant tests for modules A to I."""

import random

import pytest

from src.decisions.alarms import fifo_alarms, linear_scan_alarms, prioritize_alarms
from src.decisions.cable import kruskal, prim, spans
from src.decisions.cargo import greedy_value_per_weight, solve_knapsack
from src.decisions.common import BinaryHeap, merge_sort
from src.decisions.radio import (
    apply_script, edit_script, fixed_length_code, huffman_code, is_prefix_free,
    kmp_search, levenshtein_distance, naive_search,
)
from src.decisions.routing import dijkstra, fewest_roads, route_cost
from src.decisions.scheduling import compatible, earliest_finish_greedy, weighted_interval_schedule
from src.decisions.serials import (
    closest_pair, closest_pair_bruteforce, grade_school_multiply, karatsuba_multiply, serial_numbers,
)
from tests import reference

RNG = random.Random(19)


# ------------------------------------------------------------- shared parts
def test_heap_and_merge_sort_match_sorted():
    values = [RNG.randint(0, 50) for _ in range(300)]
    heap = BinaryHeap()
    for value in values:
        heap.push(value)
    assert [heap.pop() for _ in values] == sorted(values)
    assert merge_sort(values) == sorted(values)
    with pytest.raises(IndexError):
        heap.pop()


# ---------------------------------------------------------------------- A
def _crates(n, seed):
    rng = random.Random(seed)
    return [{"crate_id": i, "weight": rng.randint(1, 20), "value": rng.randint(10, 100), "cat": rng.randint(0, 4)} for i in range(1, n + 1)]


@pytest.mark.parametrize("seed", range(25))
def test_knapsack_matches_exhaustive_and_respects_capacity(seed):
    crates = _crates(RNG.randint(1, 11), seed)
    capacity = random.Random(seed).randint(0, sum(c["weight"] for c in crates))
    result = solve_knapsack(crates, capacity)
    assert result["value"] == reference.knapsack_exhaustive(crates, capacity)
    chosen = [c for c in crates if c["crate_id"] in result["crate_ids"]]
    assert sum(c["weight"] for c in chosen) == result["weight"] <= capacity
    assert sum(c["value"] for c in chosen) == result["value"]
    assert len(set(result["crate_ids"])) == len(result["crate_ids"])


def test_knapsack_boundaries():
    assert solve_knapsack([], 10)["value"] == 0
    assert solve_knapsack(_crates(5, 1), 0)["crate_ids"] == []  # insufficient capacity
    with pytest.raises(ValueError):
        solve_knapsack([{"crate_id": 1, "weight": 0, "value": 5}], 10)
    with pytest.raises(ValueError):
        solve_knapsack(_crates(2, 1), -1)


def test_ratio_greedy_uses_exact_fractions_and_id_ties():
    # Equal fractions fall back to crate_id; a ratio that is larger only beyond
    # float precision must still come first.
    equal = [{"crate_id": 2, "weight": 999999999, "value": 333333333}, {"crate_id": 1, "weight": 3, "value": 1}]
    assert greedy_value_per_weight(equal, 10**9 + 10)["crate_ids"] == [1, 2]
    close = [{"crate_id": 1, "weight": 3, "value": 1}, {"crate_id": 2, "weight": 999999999999999998, "value": 333333333333333333}]
    assert greedy_value_per_weight(close, 10**18 + 10)["crate_ids"] == [2, 1]
    for seed in range(20):
        crates = _crates(30, seed)
        assert greedy_value_per_weight(crates, 60)["crate_ids"] == reference.ratio_greedy_reference(crates, 60)


# ---------------------------------------------------------------------- B
def _network(v, seed, extra=1.0):
    rng = random.Random(seed)
    locations = [{"loc_id": 0, "penalty": 0}] + [{"loc_id": i, "penalty": rng.choice((0, 1, 2, 4, 6))} for i in range(1, v)]
    pairs = set()
    for i in range(1, v):
        j = rng.randrange(i); pairs.add((j, i))
    while len(pairs) < int(v * (1 + extra)) and len(pairs) < v * (v - 1) // 2:
        a, b = rng.sample(range(v), 2); pairs.add((min(a, b), max(a, b)))
    roads = [{"road_no": n, "u": a, "v": b, "minutes": rng.randint(1, 60), "cable": rng.randint(1, 100)} for n, (a, b) in enumerate(sorted(pairs))]
    return locations, roads


@pytest.mark.parametrize("seed", range(15))
def test_dijkstra_matches_bellman_ford_with_directed_penalties(seed):
    locations, roads = _network(25, seed)
    closed = set(random.Random(seed).sample([r["road_no"] for r in roads], 8))
    result = dijkstra(locations, roads, 0, closed)
    expected = reference.bellman_ford(locations, roads, 0, closed)
    for node, cost in expected.items():
        assert result["paths"][node]["cost"] == cost
        if cost is not None:
            path = result["paths"][node]["path"]
            assert route_cost(locations, roads, path) == cost
            open_ids = {r["road_no"] for r in roads} - closed
            assert set(result["paths"][node]["road_nos"]) <= open_ids  # routes use available roads
    assert set(result["reachable"]) == {n for n, c in expected.items() if c is not None}


def test_costs_are_directed_penalty_of_destination():
    locations = [{"loc_id": 0, "penalty": 0}, {"loc_id": 1, "penalty": 6}]
    roads = [{"road_no": 0, "u": 0, "v": 1, "minutes": 10}]
    assert dijkstra(locations, roads, 0)["paths"][1]["cost"] == 16
    assert dijkstra(locations, roads, 1)["paths"][0]["cost"] == 10


@pytest.mark.parametrize("seed", range(10))
def test_fewest_roads_visits_neighbours_in_ascending_id(seed):
    locations, roads = _network(30, seed, extra=2.0)
    result = fewest_roads(locations, roads)
    parents = reference.bfs_levels_ascending(locations, roads)
    for node, parent in parents.items():
        if parent is not None:
            assert result["paths"][node]["path"][-2] == parent


def test_unreachable_destination_reports_no_route():
    locations, roads = _network(6, 3)
    everything = {r["road_no"] for r in roads}
    result = dijkstra(locations, roads, 0, everything)
    assert result["reachable"] == [0]
    assert result["paths"][5] == {"cost": None, "path": [], "road_nos": []}
    assert fewest_roads(locations, roads, 0, everything)["paths"][5]["roads"] is None
    with pytest.raises(ValueError):
        dijkstra(locations, [{"road_no": 0, "u": 0, "v": 1, "minutes": -1}])


# ---------------------------------------------------------------------- C
def _windows(n, seed):
    rng = random.Random(seed)
    rows = []
    for i in range(1, n + 1):
        start = rng.randint(0, 100)
        rows.append({"window_id": i, "start": start, "finish": start + rng.randint(5, 40), "value": rng.randint(1, 100)})
    return rows


@pytest.mark.parametrize("seed", range(20))
def test_interval_dp_matches_exhaustive_and_windows_are_compatible(seed):
    rows = _windows(9, seed)
    lookup = {r["window_id"]: r for r in rows}
    for objective in ("value", "count"):
        result = weighted_interval_schedule(rows, objective)
        assert result["objective"] == reference.windows_exhaustive(rows, objective)
        assert compatible([lookup[i] for i in result["window_ids"]])
    greedy = earliest_finish_greedy(rows)
    assert greedy["count"] == reference.windows_exhaustive(rows, "count")


def test_touching_windows_are_compatible():
    rows = [{"window_id": 1, "start": 0, "finish": 10, "value": 5}, {"window_id": 2, "start": 10, "finish": 20, "value": 5}]
    assert weighted_interval_schedule(rows, "count")["window_ids"] == [1, 2]
    assert weighted_interval_schedule([], "value")["objective"] == 0
    with pytest.raises(ValueError):
        weighted_interval_schedule([{"window_id": 1, "start": 5, "finish": 5, "value": 1}])


# ---------------------------------------------------------------------- D
@pytest.mark.parametrize("seed", range(20))
def test_alarm_release_matches_simulation_reference(seed):
    rng = random.Random(seed)
    tick, alarms = 0, []
    for i in range(1, 60):
        tick += rng.choice((0, 0, 1, 2))
        alarms.append({"alarm_id": i, "tick": tick, "priority": rng.randint(1, 10)})
    expected = reference.alarm_release_reference(alarms)
    for solver in (prioritize_alarms, linear_scan_alarms):
        result = solver(alarms)
        assert list(zip(result["release_order"], result["release_ticks"])) == expected
        assert len(set(result["release_ticks"])) == len(alarms)  # one per tick


def test_alarm_urgency_ties_and_empty_queue():
    alarms = [{"alarm_id": 1, "tick": 0, "priority": 5}, {"alarm_id": 2, "tick": 0, "priority": 9},
              {"alarm_id": 3, "tick": 0, "priority": 9}, {"alarm_id": 4, "tick": 5, "priority": 1}]
    result = prioritize_alarms(alarms)
    assert result["release_order"] == [2, 3, 1, 4]
    assert result["release_ticks"] == [0, 1, 2, 5]  # idle gap: time jumps to the next arrival
    assert prioritize_alarms([])["release_order"] == []
    assert fifo_alarms(alarms)["release_order"] == [1, 2, 3, 4]
    with pytest.raises(ValueError):
        prioritize_alarms([{"alarm_id": 1, "tick": 0, "priority": 11}])


# ---------------------------------------------------------------------- E
def test_kmp_matches_naive_with_overlaps():
    for _ in range(60):
        text = "".join(RNG.choice("AB_") for _ in range(80))
        pattern = "".join(RNG.choice("AB") for _ in range(RNG.randint(1, 4)))
        expected = [i for i in range(len(text) - len(pattern) + 1) if text.startswith(pattern, i)]
        assert kmp_search(text, pattern)["positions"] == naive_search(text, pattern)["positions"] == expected
    assert kmp_search("AAAA", "AA")["positions"] == [0, 1, 2]
    assert kmp_search("AB", "ABC")["positions"] == []
    with pytest.raises(ValueError):
        kmp_search("AB", "")


def test_edit_script_is_minimal_and_reproduces_target():
    for _ in range(40):
        a = "".join(RNG.choice("ABC") for _ in range(RNG.randint(0, 9)))
        b = "".join(RNG.choice("ABC") for _ in range(RNG.randint(0, 9)))
        result = edit_script(a, b)
        assert result["distance"] == reference.edit_distance_reference(a, b) == levenshtein_distance(a, b)
        assert len(result["script"]) == result["distance"]
        assert apply_script(a, result["script"]) == b


def test_huffman_is_prefix_free_and_minimum_length():
    for _ in range(30):
        text = "".join(RNG.choice("ABCDEFG_") for _ in range(RNG.randint(1, 200)))
        result = huffman_code(text)
        assert is_prefix_free(result["code"])
        assert sum(len(result["code"][s]) for s in text) == result["total_bits"] == reference.huffman_cost_reference(text)
        assert result["total_bits"] <= fixed_length_code(text)["total_bits"]
    assert huffman_code("AAAA")["total_bits"] == 4
    assert huffman_code("")["total_bits"] == 0


# ---------------------------------------------------------------------- F
@pytest.mark.parametrize("seed", range(10))
def test_cable_spans_reachable_locations_at_minimum_cost(seed):
    locations, roads = _network(7, seed, extra=0.6)
    closed = {roads[0]["road_no"], roads[3]["road_no"]}
    open_roads = [r for r in roads if r["road_no"] not in closed]
    result = kruskal(len(locations), roads, 0, closed)
    baseline = prim(len(locations), roads, 0, closed)
    assert result["cost"] == baseline["cost"] == reference.mst_exhaustive(set(result["reachable"]), open_roads)
    assert spans(result["reachable"], roads, result["road_nos"])
    assert set(result["reachable"]) == set(dijkstra(locations, roads, 0, closed)["reachable"])


def test_cable_with_isolated_hq():
    roads = [{"road_no": 0, "u": 1, "v": 2, "cable": 5}]
    assert kruskal(3, roads)["road_nos"] == [] and kruskal(3, roads)["reachable"] == [0]


# ---------------------------------------------------------------------- I
def test_closest_pair_matches_all_pairs():
    for n in (2, 3, 5, 17, 60, 200):
        points = RNG.sample([(x, y) for x in range(60) for y in range(60)], n)
        sites = [{"site_no": i, "x": x, "y": y} for i, (x, y) in enumerate(points)]
        fast, slow = closest_pair(sites), closest_pair_bruteforce(sites)
        assert (fast["squared_distance"], fast["site_nos"]) == (slow["squared_distance"], slow["site_nos"])
    assert closest_pair([{"site_no": 0, "x": 1, "y": 1}])["site_nos"] == []
    with pytest.raises(ValueError):
        closest_pair([{"site_no": 0, "x": 1, "y": 1}, {"site_no": 1, "x": 1, "y": 1}])


def test_long_multiplication_matches_integer_product():
    for digits in (1, 2, 7, 31, 32, 33, 100, 257):
        a = str(RNG.randint(10 ** (digits - 1), 10 ** digits - 1))
        b = str(RNG.randint(10 ** (digits - 1), 10 ** digits - 1))
        expected = str(int(a) * int(b))  # Python integers as independent verification
        assert grade_school_multiply(a, b)["product"] == expected
        assert karatsuba_multiply(a, b, cutoff_digits=4)["product"] == expected
    assert karatsuba_multiply("0", "12345")["product"] == "0"
    crates = [{"crate_id": i, "serial": 10_000_000 + i} for i in (3, 1, 2)]
    assert serial_numbers(crates) == ("1000000110000002", "10000003")
    with pytest.raises(ValueError):
        grade_school_multiply("12a", "3")
    with pytest.raises(ValueError):
        karatsuba_multiply("1", "2", cutoff_digits=0)
