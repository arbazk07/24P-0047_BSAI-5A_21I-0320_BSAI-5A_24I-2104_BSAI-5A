"""Deterministic max-priority alarm dispatch."""

import heapq


def prioritize_alarms(incidents):
    by_tick = {}
    for alarm in incidents:
        by_tick.setdefault(alarm["tick"], []).append(alarm)
    output = []
    for tick in sorted(by_tick):
        heap = [(-a["priority"], a["alarm_id"], a) for a in by_tick[tick]]
        heapq.heapify(heap)
        while heap:
            output.append(heapq.heappop(heap)[2])
    return output


def linear_scan_alarms(incidents):
    remaining = list(incidents)
    result = []
    while remaining:
        earliest = min(a["tick"] for a in remaining)
        candidates = [a for a in remaining if a["tick"] == earliest]
        selected = min(candidates, key=lambda a: (-a["priority"], a["alarm_id"]))
        result.append(selected); remaining.remove(selected)
    return result

