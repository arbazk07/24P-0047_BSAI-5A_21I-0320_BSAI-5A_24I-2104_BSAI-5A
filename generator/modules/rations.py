
def generate_rations(rng, count=12):
    if count < 8:
        raise ValueError("At least 8 ration items are required")

    values = [
        rng.randint(1, 100)
        for _ in range(count)
    ]

    planted_indices = set(
        rng.sample(range(count), max(1, count // 2))
    )

    rows = [
        {
            "item": index,
            "value": values[index],
            "planted": int(index in planted_indices),
        }
        for index in range(count)
    ]

    target = sum(
        row["value"]
        for row in rows
        if row["planted"] == 1
    )

    return rows, target


def validate_rations(rows, target):
    if not rows:
        return False

    if any(not 1 <= row["value"] <= 1000 for row in rows):
        return False

    if any(row["planted"] not in (0, 1) for row in rows):
        return False

    planted_total = sum(
        row["value"]
        for row in rows
        if row["planted"] == 1
    )

    return target > 0 and planted_total == target

