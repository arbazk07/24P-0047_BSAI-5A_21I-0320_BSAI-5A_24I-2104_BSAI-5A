"""Module B, route planning: Dijkstra (primary) and fewest-roads BFS (baseline).

Costs follow Section 4.4 exactly: every road gives two directed steps and the
step u -> v costs ``minutes(u, v) + penalty(v)``; the penalty belongs to the
destination, so costs are directed. Closed roads are removed for the day.

* Dijkstra with our binary heap, O((V + E) log V). Returns, for every
  location, a cheapest route and its cost or ``None`` (no route), plus the
  set of locations reachable from the source.
* Fewest-roads route: breadth-first search level by level, visiting
  neighbours in ascending location id (Section 4.4), O(V + E). Its route is
  then costed with the same directed costs, so the two can be compared.

``ops`` (Map exploration family) = nodes visited + edges examined +
relaxations attempted + queue operations.
"""

from src.decisions.common import BinaryHeap, OpCounter


def _penalties(locations):
    if isinstance(locations, int):
        return [0] * locations
    ordered = sorted(locations, key=lambda row: row["loc_id"])
    if [row["loc_id"] for row in ordered] != list(range(len(ordered))):
        raise ValueError("Location ids must run 0 to V - 1")
    return [row["penalty"] for row in ordered]


def build_graph(locations, roads, closed_roads=()):
    """Adjacency lists ``(neighbour, minutes, road_no)`` sorted by neighbour id."""
    penalties = _penalties(locations)
    count = len(penalties)
    closed = set(closed_roads)
    graph = [[] for _ in range(count)]
    for road in roads:
        if road["road_no"] in closed:
            continue
        u, v, minutes = road["u"], road["v"], road["minutes"]
        if not (0 <= u < count and 0 <= v < count) or u == v or minutes < 0:
            raise ValueError("Invalid road endpoint or negative road minutes")
        graph[u].append((v, minutes, road["road_no"]))
        graph[v].append((u, minutes, road["road_no"]))
    for edges in graph:
        edges.sort()  # ascending neighbour id; no repeated pairs in the data
    return penalties, graph


def step_cost(penalties, minutes, destination):
    return minutes + penalties[destination]


def route_cost(locations, roads, path):
    """Directed cost of a location path under Section 4.4."""
    penalties = _penalties(locations)
    lookup = {}
    for road in roads:
        lookup[(road["u"], road["v"])] = road["minutes"]
        lookup[(road["v"], road["u"])] = road["minutes"]
    return sum(lookup[(a, b)] + penalties[b] for a, b in zip(path, path[1:]))


def _trace(previous, source, target):
    nodes, edges, current = [target], [], target
    while current != source:
        parent, road_no = previous[current]
        nodes.append(parent); edges.append(road_no); current = parent
    return list(reversed(nodes)), list(reversed(edges))


def dijkstra(locations, roads, source=0, closed_roads=()):
    penalties, graph = build_graph(locations, roads, closed_roads)
    count = len(graph)
    if not 0 <= source < count:
        raise ValueError("Source is outside the graph")
    ops = OpCounter()
    heap = BinaryHeap(ops)
    distance = [None] * count
    previous = [None] * count
    done = [False] * count
    distance[source] = 0
    heap.push((0, source))
    while len(heap):
        cost, node = heap.pop()
        if done[node]:
            continue
        done[node] = True
        ops.add(1)  # node visited
        for other, minutes, road_no in graph[node]:
            ops.add(2)  # edge examined + relaxation attempted
            candidate = cost + minutes + penalties[other]
            if distance[other] is None or candidate < distance[other]:
                distance[other] = candidate
                previous[other] = (node, road_no)
                heap.push((candidate, other))
    paths = {}
    for target in range(count):
        if distance[target] is None:
            paths[target] = {"cost": None, "path": [], "road_nos": []}
        else:
            nodes, edges = _trace(previous, source, target)
            paths[target] = {"cost": distance[target], "path": nodes, "road_nos": edges}
    reachable = [node for node in range(count) if distance[node] is not None]
    return {"paths": paths, "reachable": reachable, "ops": ops.count}


def fewest_roads(locations, roads, source=0, closed_roads=()):
    penalties, graph = build_graph(locations, roads, closed_roads)
    count = len(graph)
    if not 0 <= source < count:
        raise ValueError("Source is outside the graph")
    ops = 0
    hops = [None] * count
    previous = [None] * count
    hops[source] = 0
    queue, head = [source], 0
    while head < len(queue):
        node = queue[head]; head += 1
        ops += 2  # dequeue + node visited
        for other, _, road_no in graph[node]:  # ascending neighbour id
            ops += 1
            if hops[other] is None:
                hops[other] = hops[node] + 1
                previous[other] = (node, road_no)
                queue.append(other)
                ops += 1
    results = {}
    for target in range(count):
        if hops[target] is None:
            results[target] = {"roads": None, "cost": None, "path": [], "road_nos": []}
            continue
        nodes, edges = _trace(previous, source, target)
        cost = 0
        for a, b in zip(nodes, nodes[1:]):
            minutes = next(m for n, m, _ in graph[a] if n == b)
            cost += minutes + penalties[b]
        results[target] = {"roads": hops[target], "cost": cost, "path": nodes, "road_nos": edges}
    reachable = [node for node in range(count) if hops[node] is not None]
    return {"paths": results, "reachable": reachable, "ops": ops}
