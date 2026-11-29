
def generate_windows(rng, count=12, scenario=1):
    if count < 8:
        raise ValueError("At least 8 windows are required")

    windows = []

    # For the coastal cyclone scenario, use clustered windows
    # so that many windows overlap.
    if scenario == 3:
        for index in range(count):
            start = rng.randint(300, 700)
            duration = rng.randint(60, 180)
            windows.append({
                "window_id": index + 1,
                "start": start,
                "finish": min(1440, start + duration),
                "value": rng.randint(1, 100),
            })
    else:
        for index in range(count):
            start = rng.randint(0, 1430)
            duration = rng.randint(5, min(480, 1440 - start))
            windows.append({
                "window_id": index + 1,
                "start": start,
                "finish": start + duration,
                "value": rng.randint(1, 100),
            })

    # Guarantee at least two touching pairs.
    windows[0]["start"] = 100
    windows[0]["finish"] = 150
    windows[1]["start"] = 150
    windows[1]["finish"] = 200

    windows[2]["start"] = 300
    windows[2]["finish"] = 350
    windows[3]["start"] = 350
    windows[3]["finish"] = 400

    return windows


def overlap_count(windows):
    total = 0

    for i, first in enumerate(windows):
        for j, second in enumerate(windows):
            if i == j:
                continue

            if first["start"] < second["finish"] and second["start"] < first["finish"]:
                total += 1

    return total


def validate_windows(windows):
    if len(windows) < 8:
        return False

    for item in windows:
        if not 0 <= item["start"] < item["finish"] <= 1440:
            return False

        duration = item["finish"] - item["start"]
        if not 5 <= duration <= 480:
            return False

        if not 1 <= item["value"] <= 100:
            return False

    return True

