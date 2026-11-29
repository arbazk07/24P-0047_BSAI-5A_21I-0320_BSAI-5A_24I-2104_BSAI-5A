
def generate_incidents(rng, count=20, scenario=1, tier="S"):
    if count < 10:
        raise ValueError("At least 10 alarms are required")

    incidents = []

    for index in range(count):
        priority = [1, 2, 3, 4, 5, 6][index] if index < 6 else rng.randint(1, 10)

        if tier in ("M", "L", "X"):
            tick = int(index / 1.5)
        else:
            tick = 0

        incidents.append({
            "alarm_id": index + 1,
            "tick": tick,
            "priority": priority,
        })

    return incidents


def validate_incidents(incidents, tier="S"):
    if len(incidents) < 10:
        return False

    ids = [x["alarm_id"] for x in incidents]
    if len(ids) != len(set(ids)):
        return False

    ticks = [x["tick"] for x in incidents]
    if ticks != sorted(ticks) or ticks[0] != 0:
        return False

    if any(not 1 <= x["priority"] <= 10 for x in incidents):
        return False

    priorities = {x["priority"] for x in incidents}
    if 1 not in priorities or len(priorities) < 6:
        return False

    if tier in ("M", "L", "X"):
        density = len(incidents) / (ticks[-1] + 1)
        if not 1.2 <= density <= 1.8:
            return False

    return True

