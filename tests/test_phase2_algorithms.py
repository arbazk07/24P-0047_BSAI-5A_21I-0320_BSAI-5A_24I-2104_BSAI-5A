from itertools import combinations
import random

import pytest

from src.decisions.alarms import linear_scan_alarms, prioritize_alarms
from src.decisions.cable import kruskal, prim
from src.decisions.cargo import greedy_value_per_weight, solve_knapsack
from src.decisions.radio import kmp_occurrences, levenshtein_distance
from src.decisions.routing import dijkstra, fewest_roads
from src.decisions.scheduling import earliest_finish_greedy, weighted_interval_schedule


def test_knapsack_matches_exhaustive_reference():
    crates = [{"crate_id": i, "weight": w, "value": v} for i, (w, v) in enumerate([(2, 5), (3, 7), (4, 8)], 1)]
    result = solve_knapsack(crates, 5)
    reference = max(sum(c["value"] for c in subset) for k in range(4) for subset in combinations(crates, k) if sum(c["weight"] for c in subset) <= 5)
    assert result["value"] == reference == 12
    assert result["weight"] <= 5
    assert len(result["crate_ids"]) == len(set(result["crate_ids"]))


def test_greedy_baseline_and_invalid_cargo():
    crates = [{"crate_id":1,"weight":10,"value":50},{"crate_id":2,"weight":20,"value":100}]
    assert greedy_value_per_weight(crates, 20)["value"] == 50
    with pytest.raises(ValueError):
        solve_knapsack([{"crate_id":1,"weight":0,"value":5}], 10)


def test_dijkstra_and_bfs_objectives_differ():
    roads = [{"road_no":0,"u":0,"v":2,"minutes":50},{"road_no":1,"u":0,"v":1,"minutes":1},{"road_no":2,"u":1,"v":2,"minutes":1}]
    assert dijkstra(3, roads)[2]["minutes"] == 2
    assert fewest_roads(3, roads)[2]["road_nos"] == [0]
    assert dijkstra(3, roads, closed_roads={0})[2]["minutes"] == 2
    assert dijkstra(3, roads, closed_roads={0,1,2})[2]["minutes"] is None


def test_route_rejects_negative_weight():
    with pytest.raises(ValueError):
        dijkstra(2, [{"road_no":0,"u":0,"v":1,"minutes":-1}])


def test_weighted_schedule_matches_subset_reference():
    rows = [{"window_id":1,"start":0,"finish":2,"value":3},{"window_id":2,"start":2,"finish":4,"value":4},{"window_id":3,"start":0,"finish":4,"value":10}]
    result = weighted_interval_schedule(rows)
    assert result["objective"] == 10
    assert result["window_ids"] == [3]
    count = weighted_interval_schedule(rows, "count")
    assert count["objective"] == 2
    assert len(earliest_finish_greedy(rows)) == 2


def test_alarm_heap_matches_scan_and_ties_are_stable():
    alarms = [{"alarm_id":i,"tick":t,"priority":p} for i,(t,p) in enumerate([(0,2),(0,8),(0,8),(1,1)],1)]
    assert prioritize_alarms(alarms) == linear_scan_alarms(alarms)
    assert [x["alarm_id"] for x in prioritize_alarms(alarms)[:3]] == [2,3,1]


def test_kmp_overlaps_match_naive_reference():
    rng = random.Random(19)
    for _ in range(50):
        text = "".join(rng.choice("ABC") for _ in range(30))
        pattern = "".join(rng.choice("ABC") for _ in range(4))
        expected = [i for i in range(len(text)-len(pattern)+1) if text.startswith(pattern,i)]
        assert kmp_occurrences(text, pattern) == expected
    assert levenshtein_distance("kitten", "sitting") == 3


def test_kruskal_matches_prim_and_exhaustive_small_graph():
    roads = [{"road_no":0,"u":0,"v":1,"cable":5},{"road_no":1,"u":1,"v":2,"cable":2},{"road_no":2,"u":0,"v":2,"cable":9},{"road_no":3,"u":2,"v":3,"cable":4}]
    assert kruskal(4, roads)["cost"] == prim(4, roads)["cost"] == 11
    assert kruskal(4, roads)["connected"]


def test_cable_handles_disconnected_network_as_forest():
    result = kruskal(3, [{"road_no":0,"u":0,"v":1,"cable":2}])
    assert result["components"] == 2 and not result["connected"]

