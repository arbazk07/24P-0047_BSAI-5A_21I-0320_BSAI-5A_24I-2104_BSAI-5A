import pytest

from src.decisions.pipeline import (
    matrix_chain_naive_cost,
    matrix_chain_order,
    rod_cut,
    rod_cut_naive_revenue,
)


def test_matrix_chain_classic_reference_and_workbook_rows():
    dimensions = [30, 35, 15, 5, 10, 20, 25]
    result = matrix_chain_order(dimensions)
    assert result["cost"] == 15125
    assert result["matrix_count"] == 6
    assert matrix_chain_naive_cost(dimensions) == result["cost"]
    rows = [{"idx": index, "dim": value} for index, value in enumerate(dimensions)]
    assert matrix_chain_order(rows)["cost"] == 15125


def test_matrix_chain_rejects_invalid_dimensions():
    with pytest.raises(ValueError):
        matrix_chain_order([10])
    with pytest.raises(ValueError):
        matrix_chain_order([10, 0, 5])
    with pytest.raises(ValueError):
        matrix_chain_order([{"idx": 0, "dim": 10}, {"idx": 2, "dim": 5}])


def test_rod_cut_matches_classic_reference_and_naive_baseline():
    prices = [1, 5, 8, 9, 10, 17, 17, 20]
    rows = [{"length": index + 1, "price": price} for index, price in enumerate(prices)]
    result = rod_cut(rows)
    assert result["revenue"] == 22
    assert sum(result["cuts"]) == 8
    assert rod_cut_naive_revenue(rows, 8) == result["revenue"]
    assert rod_cut(rows, 4)["revenue"] == 10


def test_rod_cut_rejects_incomplete_or_invalid_price_table():
    with pytest.raises(ValueError):
        rod_cut([{"length": 1, "price": 2}, {"length": 3, "price": 4}], 3)
    with pytest.raises(ValueError):
        rod_cut([{"length": 1, "price": 2}, {"length": 1, "price": 3}])
    with pytest.raises(ValueError):
        rod_cut([{"length": 1, "price": 0}])

