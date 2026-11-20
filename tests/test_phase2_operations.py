import pytest

from src.decisions.operations import (
    assignment_satisfies,
    bounded_vertex_cover,
    greedy_rations,
    greedy_vertex_cover,
    held_karp_tour,
    is_vertex_cover,
    nearest_neighbor_tour,
    solve_safety_rules,
    solve_tour,
    solve_vertex_cover,
    subset_sum_rations,
    tour_length,
)


def test_held_karp_finds_exact_closed_manhattan_tour():
    sites = [
        {"site_no": 0, "x": 0, "y": 0},
        {"site_no": 1, "x": 1, "y": 0},
        {"site_no": 2, "x": 1, "y": 1},
        {"site_no": 3, "x": 0, "y": 1},
    ]
    result = held_karp_tour(sites)
    assert result["optimal"] and result["length"] == 4
    assert result["order"][0] == 0
    assert tour_length(sites, result["order"]) == 4


def test_tour_heuristic_is_valid_and_large_solver_selects_it():
    sites = [{"site_no": index, "x": index, "y": index % 2} for index in range(5)]
    result = nearest_neighbor_tour(sites)
    assert not result["optimal"]
    assert set(result["order"]) == set(range(5))
    assert solve_tour(sites, exact_limit=3)["method"] == "nearest_neighbor+2opt"
    with pytest.raises(ValueError):
        tour_length(sites, [0, 0, 1, 2, 3])


def test_exact_and_greedy_vertex_cover_cover_every_edge():
    edges = [{"u": 0, "v": 1}, {"u": 1, "v": 2}, {"u": 2, "v": 0}]
    exact = bounded_vertex_cover(edges, 3, k=3)
    greedy = greedy_vertex_cover(edges, 3)
    assert exact["size"] == 2 and exact["optimal"]
    assert is_vertex_cover(edges, exact["nodes"])
    assert is_vertex_cover(edges, greedy["nodes"])
    assert solve_vertex_cover(edges, 3, k=2)["method"] == "bounded_search"
    assert bounded_vertex_cover(edges, 3, k=1)["within_k"] is False  # "or none"


def test_vertex_cover_rejects_bad_edges():
    with pytest.raises(ValueError):
        bounded_vertex_cover([{ "u": 0, "v": 3}], 3, k=1)


def test_dpll_solves_rules_and_reports_unsatisfiable_formula():
    rules = [
        {"lit_1": 1, "lit_2": -2, "lit_3": 3},
        {"lit_1": -1, "lit_2": 2, "lit_3": 3},
    ]
    result = solve_safety_rules(rules, 3)
    assert result["satisfiable"]
    assert assignment_satisfies(rules, result["assignment"])
    unsat = solve_safety_rules([(1,), (-1,)], 1)
    assert not unsat["satisfiable"]


def test_subset_sum_beats_greedy_counterexample():
    items = [
        {"item": 0, "value": 8},
        {"item": 1, "value": 6},
        {"item": 2, "value": 4},
    ]
    optimal = subset_sum_rations(items, 10)
    baseline = greedy_rations(items, 10)
    assert optimal["feasible"] and optimal["item_ids"] == [1, 2]
    assert not baseline["feasible"]
    assert not subset_sum_rations(items, 1)["feasible"]


def test_ration_dp_rejects_invalid_rows():
    with pytest.raises(ValueError):
        subset_sum_rations([{"item": 0, "value": 0}], 0)
