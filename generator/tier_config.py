
import random


# Inclusive minimum and maximum values.
# The ranges follow the LIFELINE assignment specification.

TIER_RANGES = {
    "S": {
        "crates": (8, 20),
        "locations": (6, 12),
        "radio_symbols": (200, 500),
        "report_length": (10, 30),
        "windows": (8, 20),
        "alarms": (10, 40),
        "sites": (5, 9),
        "pipeline_stages": (4, 8),
        "drum_length": (5, 14),
        "sensor_nodes": (6, 14),
        "safety_vars": (6, 15),
        "rations": (8, 20),
    },
    "M": {
        "crates": (40, 200),
        "locations": (30, 150),
        "radio_symbols": (2000, 10000),
        "report_length": (30, 150),
        "windows": (50, 300),
        "alarms": (200, 1000),
        "sites": (10, 16),
        "pipeline_stages": (15, 60),
        "drum_length": (40, 200),
        "sensor_nodes": (20, 40),
        "safety_vars": (20, 50),
        "rations": (24, 40),
    },
    "L": {
        "crates": (500, 1500),
        "locations": (500, 2000),
        "radio_symbols": (20000, 100000),
        "report_length": (200, 1000),
        "windows": (1000, 3000),
        "alarms": (2000, 5000),
        "sites": (200, 500),
        "pipeline_stages": (100, 300),
        "drum_length": (500, 2000),
        "sensor_nodes": (100, 400),
        "safety_vars": (20, 50),
        "rations": (50, 100),
    },
}


def get_case_tier(case_no):
    if not 0 <= case_no <= 49:
        raise ValueError("Case number must be between 0 and 49")

    if case_no <= 19:
        return "S"
    if case_no <= 39:
        return "M"
    if case_no <= 45:
        return "L"
    return "X"


def get_case_sizes(case_no, rng):
    tier = get_case_tier(case_no)
    base_tier = "L" if tier == "X" else tier

    sizes = {
        key: rng.randint(low, high)
        for key, (low, high) in TIER_RANGES[base_tier].items()
    }

    # Special trap-case overrides.
    if case_no == 46:
        sizes["crates"] = rng.randint(1500, 3000)

    elif case_no == 47:
        sizes["crates"] = 12

    elif case_no == 48:
        sizes["locations"] = rng.randint(1500, 3000)

    elif case_no == 49:
        sizes["radio_symbols"] = rng.randint(50000, 100000)

    return sizes

