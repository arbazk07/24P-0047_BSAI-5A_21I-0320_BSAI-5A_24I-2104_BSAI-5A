
import math


# Crate category codes:
# 0 = Food
# 1 = Water
# 2 = Medicine
# 3 = Tool
# 4 = Rare

CATEGORY_NAMES = {
    0: "Food",
    1: "Water",
    2: "Medicine",
    3: "Tool",
    4: "Rare",
}


def generate_crates(rng, count=12, scenario=1):
    """
    Generate crates for one LIFELINE case.

    Parameters:
        rng: Random generator created using make_rng().
        count: Number of crates to generate.
        scenario: Scenario number from 1 to 6.

    Returns:
        A list of crate dictionaries.
    """

    if count < 8:
        raise ValueError("At least 8 crates are required")

    if scenario not in range(1, 7):
        raise ValueError("Scenario must be between 1 and 6")

    # Start with a balanced distribution across all five categories.
    categories = [
        index % 5
        for index in range(count)
    ]

    # Delta Flood requires at least 55% Food + Water crates.
    if scenario == 1:
        required_count = math.ceil(0.55 * count)

        categories[:required_count] = [
            rng.choice([0, 1])
            for _ in range(required_count)
        ]

    # Shuffle so categories are not grouped by ID.
    rng.shuffle(categories)

    # Generate unique 8-digit serial numbers.
    serial_numbers = rng.sample(
        range(10_000_000, 100_000_000),
        count
    )

    crates = []

    for index in range(count):
        crates.append({
            "crate_id": index + 1,
            "cat": categories[index],
            "weight": rng.randint(1, 20),
            "value": rng.randint(10, 100),
            "expiry": rng.randint(0, 999),
            "serial": serial_numbers[index],
        })

    return crates


def calculate_capacity(crates, rng):
    """
    Calculate a reproducible cargo capacity.

    Capacity must be between 10% and 70% of
    the total weight of all crates.
    """

    if not crates:
        raise ValueError("Cannot calculate capacity without crates")

    total_weight = sum(
        crate["weight"]
        for crate in crates
    )

    lower_bound = max(
        1,
        math.ceil(total_weight * 0.10)
    )

    upper_bound = math.floor(
        total_weight * 0.70
    )

    if lower_bound > upper_bound:
        raise ValueError("Unable to calculate a valid cargo capacity")

    return rng.randint(lower_bound, upper_bound)

