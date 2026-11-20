"""Trusted reference implementations used only by the tests (Section 7.2:
verification code is kept separate from the submitted implementation)."""

from fractions import Fraction
from itertools import combinations


def knapsack_exhaustive(crates, capacity):
    best = 0
    for size in range(len(crates) + 1):
        for subset in combinations(crates, size):
            if sum(c["weight"] for c in subset) <= capacity:
                best = max(best, sum(c["value"] for c in subset))
    return best


def ratio_greedy_reference(crates, capacity):
    order = sorted(crates, key=lambda c: (-Fraction(c["value"], c["weight"]), c["crate_id"]))
    chosen, room = [], capacity
    for crate in order:
        if crate["weight"] <= room:
            chosen.append(crate["crate_id"]); room -= crate["weight"]
    return chosen


def bellman_ford(locations, roads, source=0, closed=()):
    """Directed costs minutes + penalty(destination); O(VE) reference."""
    penalty = {row["loc_id"]: row["penalty"] for row in locations}
    distance = {node: None for node in penalty}
    distance[source] = 0
    steps = []
    for road in roads:
        if road["road_no"] in set(closed):
            continue
        steps.append((road["u"], road["v"], road["minutes"] + penalty[road["v"]]))
        steps.append((road["v"], road["u"], road["minutes"] + penalty[road["u"]]))
    for _ in range(len(penalty)):
        for a, b, cost in steps:
            if distance[a] is not None and (distance[b] is None or distance[a] + cost < distance[b]):
                distance[b] = distance[a] + cost
    return distance


def bfs_levels_ascending(locations, roads, source=0, closed=()):
    """Level-by-level BFS visiting neighbours in ascending id; returns parents."""
    count = len(locations)
    neighbours = [[] for _ in range(count)]
    for road in roads:
        if road["road_no"] not in set(closed):
            neighbours[road["u"]].append(road["v"]); neighbours[road["v"]].append(road["u"])
    parent, frontier = {source: None}, [source]
    while frontier:
        nxt = []
        for node in frontier:
            for other in sorted(neighbours[node]):
                if other not in parent:
                    parent[other] = node; nxt.append(other)
        frontier = nxt
    return parent


def alarm_release_reference(incidents):
    """Tick-by-tick simulation with a plain sorted list."""
    pending = sorted(incidents, key=lambda a: (a["tick"], a["alarm_id"]))
    waiting, order, tick = [], [], None
    while pending or waiting:
        if not waiting:
            tick = pending[0]["tick"] if tick is None else max(tick, pending[0]["tick"])
        while pending and pending[0]["tick"] <= tick:
            waiting.append(pending.pop(0))
        waiting.sort(key=lambda a: (-a["priority"], a["tick"], a["alarm_id"]))
        order.append((waiting.pop(0)["alarm_id"], tick))
        tick += 1
    return order


def windows_exhaustive(windows, objective):
    best = 0
    for size in range(len(windows) + 1):
        for subset in combinations(windows, size):
            rows = sorted(subset, key=lambda w: w["start"])
            if all(a["finish"] <= b["start"] for a, b in zip(rows, rows[1:])):
                best = max(best, len(rows) if objective == "count" else sum(w["value"] for w in rows))
    return best


def mst_exhaustive(nodes, roads):
    """Minimum spanning tree cost over ``nodes`` by trying every edge subset."""
    best = None
    edges = [r for r in roads if r["u"] in nodes and r["v"] in nodes]
    for subset in combinations(edges, len(nodes) - 1):
        parent = {n: n for n in nodes}

        def find(n):
            while parent[n] != n:
                n = parent[n]
            return n

        ok = True
        for road in subset:
            a, b = find(road["u"]), find(road["v"])
            if a == b:
                ok = False; break
            parent[a] = b
        if ok:
            cost = sum(r["cable"] for r in subset)
            best = cost if best is None else min(best, cost)
    return best


def huffman_cost_reference(text):
    """Minimum total code length via repeated merging of the two smallest."""
    weights = sorted(text.count(s) for s in set(text))
    if len(weights) == 1:
        return weights[0]
    total = 0
    while len(weights) > 1:
        a, b = weights.pop(0), weights.pop(0)
        total += a + b
        weights.append(a + b); weights.sort()
    return total


def edit_distance_reference(a, b):
    if not a or not b:
        return len(a) + len(b)
    from functools import lru_cache

    @lru_cache(None)
    def d(i, j):
        if i == 0 or j == 0:
            return i + j
        return min(d(i - 1, j) + 1, d(i, j - 1) + 1, d(i - 1, j - 1) + (a[i - 1] != b[j - 1]))

    return d(len(a), len(b))
