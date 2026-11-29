
import math

from generator.modules.radio import ALPHABET, count_overlapping


def apply_scenario(case_data, scenario):
    locations = case_data["locations"]
    crates = case_data["crates"]
    incidents = case_data["incidents"]
    windows = case_data["windows"]
    roads = case_data["roads"]
    waves = case_data["waves"]
    radio_parts = case_data["radio_log"]

    if scenario == 1:
        required = math.ceil(0.40 * len(locations))
        high = [
            x for x in locations
            if x["loc_id"] != 0 and x["penalty"] >= 2
        ]

        for location in locations:
            if len(high) >= required:
                break
            if location["loc_id"] != 0 and location not in high:
                location["penalty"] = 2
                high.append(location)

        required_crates = math.ceil(0.55 * len(crates))
        for index in range(required_crates):
            crates[index]["cat"] = index % 2

    elif scenario == 2:
        required = math.ceil(0.45 * len(crates))
        for index in range(required):
            crates[index]["cat"] = 2 + (index % 2)

        for index, alarm in enumerate(incidents):
            # Preserve case-specific random variation while raising the mean.
            alarm["priority"] = 1 if index == 0 else max(7, alarm["priority"])

    elif scenario == 3:
        required = math.ceil(0.25 * len(locations))
        shelters = [x for x in locations if x["type"] == "S"]

        for location in locations:
            if len(shelters) >= required:
                break
            if location["loc_id"] != 0 and location["type"] != "S":
                location["type"] = "S"
                shelters.append(location)

        if len({x["wave_no"] for x in waves}) < 3:
            raise ValueError("Scenario 3 requires at least three waves")

        # Make all windows overlap substantially.
        for index, window in enumerate(windows):
            start = 400 + (index % 10) * 5
            window["start"] = start
            window["finish"] = start + 180

        # Ensure all 38 legal radio symbols appear.
        full_log = "".join(x["text"] for x in radio_parts)
        if len(full_log) < len(ALPHABET):
            raise ValueError("Radio log is too short for alphabet requirement")

        full_log = ALPHABET + full_log[len(ALPHABET):]
        cursor = 0

        for part in radio_parts:
            size = len(part["text"])
            part["text"] = full_log[cursor:cursor + size]
            cursor += size

    elif scenario == 4:
        required = math.ceil(0.10 * len(crates))
        for index in range(required):
            crates[index]["cat"] = 4

    elif scenario == 5:
        if len(roads) != len(locations) - 1:
            raise ValueError("Scenario 5 requires a path graph")

        # Make the far end a relief target.
        locations[-1]["type"] = "S"
        case_data["cases"]["target_2"] = locations[-1]["loc_id"]

        # Any closed edge in this path disconnects the far end. Keep the
        # originally generated waves intact so each wave remains populated.
        if len({item["wave_no"] for item in waves}) < 3:
            raise ValueError("Scenario 5 requires at least three nonempty waves")

    elif scenario == 6:
        required = math.ceil(0.55 * len(crates))
        for index in range(required):
            crates[index]["cat"] = 1 if index % 2 == 0 else 2

        expiry_required = math.ceil(len(crates) / 2)
        for index in range(expiry_required):
            crates[index]["expiry"] = min(crates[index]["expiry"], 300)

        full_log = "".join(x["text"] for x in radio_parts)
        if full_log:
            count = math.ceil(0.25 * len(full_log))
            full_log = "A" * count + full_log[count:]

            cursor = 0
            for part in radio_parts:
                size = len(part["text"])
                part["text"] = full_log[cursor:cursor + size]
                cursor += size

    return case_data

