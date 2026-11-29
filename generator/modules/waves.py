
def generate_waves(roads, rng, wave_count=3, scenario=1):
    """
    Assign road closures to disjoint closure waves.

    Each road can appear in at most one wave.
    """

    if wave_count < 2 or wave_count > 5:
        raise ValueError("Wave count must be between 2 and 5")

    if not roads:
        raise ValueError("Road list cannot be empty")

    max_per_wave = max(1, len(roads) // 4)

    required_waves = 3 if scenario in (1, 3, 5) else 2
    if wave_count < required_waves:
        raise ValueError(
            f"Scenario {scenario} requires at least {required_waves} waves"
        )

    road_numbers = [road["road_no"] for road in roads]
    if len(road_numbers) != len(set(road_numbers)):
        raise ValueError("Road numbers must be unique")

    shuffled = road_numbers[:]
    rng.shuffle(shuffled)

    waves = []
    cursor = 0

    for wave_no in range(1, wave_count + 1):
        remaining_waves = wave_count - wave_no
        remaining_roads = len(shuffled) - cursor

        # Ensure each remaining wave gets at least one road.
        maximum = min(max_per_wave, remaining_roads - remaining_waves)
        if maximum < 1:
            raise ValueError("Not enough roads for requested waves")

        size = rng.randint(1, maximum)
        selected = shuffled[cursor:cursor + size]
        cursor += size

        for road_no in selected:
            waves.append({
                "wave_no": wave_no,
                "road_no": road_no,
            })

    return waves


def validate_waves(roads, waves):
    road_ids = {road["road_no"] for road in roads}
    used = set()
    wave_sizes = {}

    for item in waves:
        road_no = item["road_no"]
        wave_no = item["wave_no"]

        if road_no not in road_ids:
            return False

        if road_no in used:
            return False

        if not 1 <= wave_no <= 5:
            return False

        used.add(road_no)
        wave_sizes[wave_no] = wave_sizes.get(wave_no, 0) + 1

    maximum = max(1, len(roads) // 4)

    return all(size <= maximum for size in wave_sizes.values())

