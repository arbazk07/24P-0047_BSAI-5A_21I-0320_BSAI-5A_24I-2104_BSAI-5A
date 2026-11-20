"""Module F, network planning: cable over all reachable locations.

Output (Section 5, F): a set of open roads linking every location reachable
from the HQ (location 0) with minimum total cable cost, i.e. a minimum
spanning tree of the HQ's component in today's open-road network.

* Primary: Kruskal with our merge sort and a union-find with path halving
  and union by rank, O(E log E). ``ops`` = edges examined + find steps +
  unions (+ sort comparisons and moves).
* Baseline: Prim with our binary heap, O(E log V). ``ops`` = edges examined +
  queue operations.
"""

from src.decisions.common import BinaryHeap, OpCounter, merge_sort


def _component_roads(node_count, roads, source, closed_roads):
    closed = set(closed_roads)
    graph = [[] for _ in range(node_count)]
    open_roads = []
    for road in roads:
        if road["road_no"] in closed:
            continue
        u, v = road["u"], road["v"]
        if not (0 <= u < node_count and 0 <= v < node_count) or u == v or road["cable"] < 0:
            raise ValueError("Invalid cable edge")
        graph[u].append(v); graph[v].append(u)
        open_roads.append(road)
    seen = {source}
    stack = [source]
    while stack:
        for other in graph[stack.pop()]:
            if other not in seen:
                seen.add(other); stack.append(other)
    return sorted(seen), [road for road in open_roads if road["u"] in seen]


def kruskal(node_count, roads, source=0, closed_roads=()):
    reachable, edges = _component_roads(node_count, roads, source, closed_roads)
    ops = OpCounter()
    parent = {node: node for node in reachable}
    rank = {node: 0 for node in reachable}

    def find(node):
        while parent[node] != node:
            ops.add(1)
            parent[node] = parent[parent[node]]
            node = parent[node]
        ops.add(1)
        return node

    selected, total = [], 0
    for road in merge_sort(edges, key=lambda row: (row["cable"], row["road_no"]), ops=ops):
        ops.add(1)
        a, b = find(road["u"]), find(road["v"])
        if a == b:
            continue
        if rank[a] < rank[b]:
            a, b = b, a
        parent[b] = a
        if rank[a] == rank[b]:
            rank[a] += 1
        ops.add(1)
        selected.append(road["road_no"]); total += road["cable"]
        if len(selected) == len(reachable) - 1:
            break
    return {"cost": total, "road_nos": selected, "reachable": reachable, "ops": ops.count}


def prim(node_count, roads, source=0, closed_roads=()):
    reachable, edges = _component_roads(node_count, roads, source, closed_roads)
    graph = {node: [] for node in reachable}
    for road in edges:
        graph[road["u"]].append((road["cable"], road["road_no"], road["v"]))
        graph[road["v"]].append((road["cable"], road["road_no"], road["u"]))
    ops = OpCounter()
    heap = BinaryHeap(ops)
    visited, chosen, total = {source}, [], 0
    for edge in graph[source]:
        ops.add(1); heap.push(edge)
    while len(heap) and len(visited) < len(reachable):
        cable, road_no, node = heap.pop()
        if node in visited:
            continue
        visited.add(node); chosen.append(road_no); total += cable
        for edge in graph[node]:
            ops.add(1)
            if edge[2] not in visited:
                heap.push(edge)
    return {"cost": total, "road_nos": chosen, "reachable": reachable, "ops": ops.count}


def spans(reachable, roads, chosen_road_nos):
    """Invariant: chosen roads form a spanning tree of ``reachable``."""
    lookup = {road["road_no"]: road for road in roads}
    if len(chosen_road_nos) != max(len(reachable) - 1, 0):
        return False
    parent = {node: node for node in reachable}

    def find(node):
        while parent[node] != node:
            node = parent[node]
        return node

    for road_no in chosen_road_nos:
        road = lookup[road_no]
        if road["u"] not in parent or road["v"] not in parent:
            return False
        a, b = find(road["u"]), find(road["v"])
        if a == b:
            return False
        parent[a] = b
    return True
