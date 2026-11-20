"""Module C, rescue scheduling: weighted interval DP and earliest-finish greedy.

Windows are compatible when they do not overlap; touching windows (one
finishes exactly when the other starts) are compatible.

* Primary: weighted interval scheduling DP, O(n log n): sort by finish, find
  each window's last compatible predecessor by binary search, then
  best[i] = max(best[i-1], score(i) + best[p(i)]). ``objective="count"``
  scores every window 1 (most windows); ``"value"`` uses window values.
* Baseline: earliest-finish greedy, O(n log n). It is optimal for the count
  but ignores value.

``ops`` (Selection and tabulation family) = sort comparisons and moves +
binary-search probes + table cells computed.
"""

from src.decisions.common import OpCounter, merge_sort


def _finish_order(windows, ops):
    for row in windows:
        if not 0 <= row["start"] < row["finish"]:
            raise ValueError("Window start must be before its finish")
    return merge_sort(windows, key=lambda x: (x["finish"], x["start"], x["window_id"]), ops=ops)


def weighted_interval_schedule(windows, objective="value"):
    if objective not in ("value", "count"):
        raise ValueError("objective must be 'value' or 'count'")
    ops = OpCounter()
    rows = _finish_order(windows, ops)
    finishes = [row["finish"] for row in rows]
    best = [0] * (len(rows) + 1)
    take = [False] * (len(rows) + 1)
    predecessor = [0] * (len(rows) + 1)
    for i, row in enumerate(rows, 1):
        low, high = 0, i - 1  # number of earlier windows finishing <= start
        while low < high:
            middle = (low + high) // 2
            ops.add(1)
            if finishes[middle] <= row["start"]:
                low = middle + 1
            else:
                high = middle
        score = 1 if objective == "count" else row["value"]
        with_row, without_row = best[low] + score, best[i - 1]
        take[i] = with_row > without_row
        predecessor[i] = low
        best[i] = with_row if take[i] else without_row
        ops.add(1)
    chosen, i = [], len(rows)
    while i:
        if take[i]:
            chosen.append(rows[i - 1]["window_id"])
            i = predecessor[i]
        else:
            i -= 1
    chosen.reverse()
    lookup = {row["window_id"]: row for row in rows}
    return {
        "objective": best[-1],
        "window_ids": chosen,
        "count": len(chosen),
        "value": sum(lookup[window_id]["value"] for window_id in chosen),
        "ops": ops.count,
    }


def earliest_finish_greedy(windows):
    ops = OpCounter()
    chosen, value, finish = [], 0, None
    for row in _finish_order(windows, ops):
        ops.add(1)
        if finish is None or row["start"] >= finish:
            chosen.append(row["window_id"]); value += row["value"]; finish = row["finish"]
    return {"objective": len(chosen), "window_ids": chosen, "count": len(chosen), "value": value, "ops": ops.count}


def compatible(windows):
    """Invariant check: no two chosen windows overlap (touching is allowed)."""
    rows = sorted(windows, key=lambda x: (x["start"], x["finish"]))
    return all(left["finish"] <= right["start"] for left, right in zip(rows, rows[1:]))
