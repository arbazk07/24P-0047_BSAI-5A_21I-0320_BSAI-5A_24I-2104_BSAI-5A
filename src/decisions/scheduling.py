"""Weighted interval scheduling with earliest-finish greedy baseline."""

from bisect import bisect_right


def weighted_interval_schedule(windows, objective="value"):
    if objective not in ("value", "count"):
        raise ValueError("objective must be 'value' or 'count'")
    rows = sorted(windows, key=lambda x: (x["finish"], x["start"], x["window_id"]))
    finishes = [x["finish"] for x in rows]
    dp = [0] * (len(rows) + 1)
    take = [False] * (len(rows) + 1)
    predecessors = [0] * (len(rows) + 1)
    for i, row in enumerate(rows, 1):
        previous = bisect_right(finishes, row["start"], 0, i - 1)
        score = 1 if objective == "count" else row["value"]
        with_row = dp[previous] + score
        without_row = dp[i - 1]
        take[i] = with_row > without_row
        predecessors[i] = previous
        dp[i] = max(with_row, without_row)
    chosen = []
    i = len(rows)
    while i:
        if take[i]:
            chosen.append(rows[i - 1]["window_id"])
            i = predecessors[i]
        else:
            i -= 1
    chosen.reverse()
    return {"objective": dp[-1], "window_ids": chosen, "count": len(chosen), "value": sum(x["value"] for x in rows if x["window_id"] in set(chosen))}


def earliest_finish_greedy(windows):
    chosen, finish = [], -1
    for row in sorted(windows, key=lambda x: (x["finish"], x["start"], x["window_id"])):
        if row["start"] >= finish:
            chosen.append(row["window_id"]); finish = row["finish"]
    return chosen

