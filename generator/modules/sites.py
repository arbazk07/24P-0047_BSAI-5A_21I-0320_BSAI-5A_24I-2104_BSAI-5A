
def generate_sites(rng, count=7):
    if count < 5:
        raise ValueError("At least 5 relief sites are required")

    sites = []
    coordinates = set()

    for site_no in range(count):
        while True:
            x = rng.randint(0, 999)
            y = rng.randint(0, 999)

            if (x, y) not in coordinates:
                coordinates.add((x, y))
                break

        sites.append({
            "site_no": site_no,
            "x": x,
            "y": y,
        })

    return sites


def manhattan_distance(a, b):
    return abs(a["x"] - b["x"]) + abs(a["y"] - b["y"])


def tour_length(sites, order):
    if len(order) != len(sites):
        raise ValueError("Tour must contain every site exactly once")

    lookup = {site["site_no"]: site for site in sites}

    if set(order) != set(lookup):
        raise ValueError("Tour must be a permutation of all site IDs")

    total = 0

    for index in range(len(order)):
        current = lookup[order[index]]
        following = lookup[order[(index + 1) % len(order)]]
        total += manhattan_distance(current, following)

    return total


def generate_tour(rng, sites):
    if not sites:
        raise ValueError("Sites cannot be empty")

    remaining = sites[1:]
    rng.shuffle(remaining)

    order = [0] + [site["site_no"] for site in remaining]

    return [
        {"step": index + 1, "site_no": site_no}
        for index, site_no in enumerate(order)
    ]


def validate_tour(sites, tour):
    order = [item["site_no"] for item in sorted(tour, key=lambda x: x["step"])]

    return (
        len(order) == len(sites)
        and order[0] == 0
        and len(order) == len(set(order))
        and set(order) == {site["site_no"] for site in sites}
    )

