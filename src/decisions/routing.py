"""Weighted shortest path and minimum-road BFS."""

from heapq import heappop, heappush
from collections import deque


def _adjacency(node_count, roads, weight_key, closed_roads=()):
    closed = set(closed_roads)
    graph = [[] for _ in range(node_count)]
    for road in roads:
        if road["road_no"] in closed:
            continue
        u, v, weight = road["u"], road["v"], road[weight_key]
        if not (0 <= u < node_count and 0 <= v < node_count) or u == v or weight < 0:
            raise ValueError("Invalid road endpoint or negative road weight")
        graph[u].append((v, weight, road["road_no"]))
        graph[v].append((u, weight, road["road_no"]))
    return graph


def dijkstra(node_count, roads, source=0, closed_roads=()):
    if not 0 <= source < node_count:
        raise ValueError("Source is outside the graph")
    graph = _adjacency(node_count, roads, "minutes", closed_roads)
    distance = [float("inf")] * node_count
    previous = [None] * node_count
    distance[source] = 0
    queue = [(0, source)]
    while queue:
        cost, node = heappop(queue)
        if cost != distance[node]:
            continue
        for other, edge_cost, road_no in graph[node]:
            candidate = cost + edge_cost
            if candidate < distance[other]:
                distance[other] = candidate
                previous[other] = (node, road_no)
                heappush(queue, (candidate, other))
    paths = {}
    for target, cost in enumerate(distance):
        if cost == float("inf"):
            paths[target] = {"minutes": None, "path": [], "road_nos": []}
            continue
        nodes, edges, current = [target], [], target
        while current != source:
            parent, road_no = previous[current]
            edges.append(road_no); nodes.append(parent); current = parent
        paths[target] = {"minutes": cost, "path": list(reversed(nodes)), "road_nos": list(reversed(edges))}
    return paths


def fewest_roads(node_count, roads, source=0, closed_roads=()):
    graph = _adjacency(node_count, roads, "minutes", closed_roads)
    distance = [None] * node_count
    previous = [None] * node_count
    distance[source] = 0
    queue = deque([source])
    while queue:
        node = queue.popleft()
        for other, _, road_no in graph[node]:
            if distance[other] is None:
                distance[other] = distance[node] + 1
                previous[other] = (node, road_no)
                queue.append(other)
    results = {}
    for target, hops in enumerate(distance):
        if hops is None:
            results[target] = {"roads": None, "path": [], "road_nos": []}
            continue
        nodes, edges, current = [target], [], target
        while current != source:
            parent, road_no = previous[current]
            nodes.append(parent); edges.append(road_no); current = parent
        results[target] = {"roads": hops, "path": list(reversed(nodes)), "road_nos": list(reversed(edges))}
    return results

