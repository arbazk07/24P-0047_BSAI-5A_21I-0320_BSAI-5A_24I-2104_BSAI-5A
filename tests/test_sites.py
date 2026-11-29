
import random

from generator.modules.sites import (
    generate_sites,
    generate_tour,
    tour_length,
    validate_tour,
)


def test_site_coordinates_are_unique():
    sites = generate_sites(random.Random(19), 10)
    coordinates = [(x["x"], x["y"]) for x in sites]

    assert len(coordinates) == len(set(coordinates))


def test_site_ids_are_consecutive():
    sites = generate_sites(random.Random(19), 10)
    assert [x["site_no"] for x in sites] == list(range(10))


def test_tour_is_a_valid_permutation():
    sites = generate_sites(random.Random(19), 10)
    tour = generate_tour(random.Random(20), sites)

    assert validate_tour(sites, tour)


def test_tour_length_is_positive():
    sites = generate_sites(random.Random(19), 10)
    tour = generate_tour(random.Random(20), sites)
    order = [x["site_no"] for x in sorted(tour, key=lambda x: x["step"])]

    assert tour_length(sites, order) > 0

