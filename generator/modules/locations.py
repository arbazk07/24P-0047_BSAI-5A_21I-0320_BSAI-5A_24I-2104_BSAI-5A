
import math


def generate_locations(rng, count=8):
    """
    Generate locations for a case.

    Location 0 is always the HQ.
    At least 40% of locations have penalty >= 2.
    At least three locations are shelters or hospitals.
    """

    if count < 4:
        raise ValueError("At least 4 locations are required")

    high_penalty_count = math.ceil(0.40 * count)

    high_penalty_ids = set(
        rng.sample(range(1, count), high_penalty_count)
    )

    locations = []

    for loc_id in range(count):

        if loc_id == 0:
            location_type = "D"
            penalty = 0

        else:
            if loc_id == 1:
                location_type = "S"
            elif loc_id == 2:
                location_type = "H"
            elif loc_id == 3:
                location_type = "S"
            else:
                location_type = rng.choice(["S", "H", "J"])

            if loc_id in high_penalty_ids:
                penalty = rng.choice([2, 4, 6])
            else:
                penalty = rng.choice([0, 1])

        locations.append({
            "loc_id": loc_id,
            "type": location_type,
            "penalty": penalty,
        })

    return locations

