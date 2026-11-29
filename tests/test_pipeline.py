
import random

from generator.modules.pipeline import (
    generate_pipeline_dimensions,
    validate_pipeline_dimensions,
)
from generator.modules.drums import (
    generate_drum_prices,
    validate_drum_prices,
)


def test_pipeline_dimensions_are_valid():
    dims = generate_pipeline_dimensions(random.Random(19), 10)
    assert len(dims) == 11
    assert validate_pipeline_dimensions(dims)


def test_pipeline_dimensions_are_reproducible():
    a = generate_pipeline_dimensions(random.Random(19), 10)
    b = generate_pipeline_dimensions(random.Random(19), 10)
    assert a == b


def test_drum_prices_are_valid():
    prices = generate_drum_prices(random.Random(19), 20)
    assert validate_drum_prices(prices)


def test_drum_prices_are_not_proportional():
    prices = generate_drum_prices(random.Random(19), 20)
    ratios = {x["price"] / x["length"] for x in prices}
    assert len(ratios) > 1

