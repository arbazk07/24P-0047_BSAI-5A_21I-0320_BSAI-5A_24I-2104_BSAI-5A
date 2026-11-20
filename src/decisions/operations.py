"""Module H, hard planning questions: tour, sensor cover, safety rules, rations.

Exact algorithms are used while their state space is practical and certify
their answer; above a stated limit the engine switches to a labelled
heuristic (``optimal: False``) instead of returning a plausible-looking but
unproven answer. ``ops`` (Hard problems family) counts states or search
nodes, as documented per function.

* Tour (closed, from site 0, Manhattan). Primary: Held-Karp DP,
  O(n^2 2^n), for n <= 12; above that nearest neighbour improved by 2-opt
  (heuristic). Baseline: nearest neighbour, O(n^2). ops = DP states / distance
  evaluations.
* Sensor cover with at most k nodes. Primary: bounded search tree with Buss
  kernel, O(2^k E) (exact; a search-node budget turns it into "undecided").
  Baseline: max-degree greedy (no guarantee). ops = search nodes.
* Safety rules (3-SAT). Primary: DPLL with unit propagation. Baseline: brute
  force over 2^n assignments (refuses above max_variables; experiments
  stop it at 300 s). ops = assignments tried / search nodes.
* Rations (exact subset sum). Primary: DP over reachable sums,
  O(n * target). Baseline: descending-value greedy (may miss). ops = sums
  evaluated.
"""

from __future__ import annotations

from itertools import product

from src.decisions.common import OpCounter, merge_sort


# ------------------------------------------------------------------- tours
def _site_lookup(sites):
    lookup = {site["site_no"]: site for site in sites}
    if len(lookup) != len(sites):
        raise ValueError("Site IDs must be unique")
    if not lookup:
        raise ValueError("At least one site is required")
    return lookup


def _distance(left, right):
    return abs(left["x"] - right["x"]) + abs(left["y"] - right["y"])


def tour_length(sites, order):
    """Closed Manhattan length of a site-number permutation."""
    lookup = _site_lookup(sites)
    if len(order) != len(lookup) or set(order) != set(lookup):
        raise ValueError("Tour order must visit every site exactly once")
    return sum(_distance(lookup[order[i]], lookup[order[(i + 1) % len(order)]]) for i in range(len(order)))


def nearest_neighbor_tour(sites, start=0):
    lookup = _site_lookup(sites)
    if start not in lookup:
        raise ValueError("Tour start is not a site")
    order, remaining, ops = [start], set(lookup) - {start}, 0
    while remaining:
        current = lookup[order[-1]]
        best = None
        for item in remaining:
            ops += 1
            candidate = (_distance(current, lookup[item]), item)
            if best is None or candidate < best:
                best = candidate
        order.append(best[1]); remaining.remove(best[1])
    return {"method": "nearest_neighbor", "optimal": False, "order": order, "length": tour_length(sites, order), "ops": ops}


def two_opt(sites, order, max_passes=50):
    """Improve a closed tour with 2-opt moves until no move helps."""
    lookup = _site_lookup(sites)
    points = [(lookup[site]["x"], lookup[site]["y"]) for site in order]
    n, ops = len(points), 0

    def dist(a, b):
        return abs(a[0] - b[0]) + abs(a[1] - b[1])

    improved, passes = True, 0
    while improved and passes < max_passes:
        improved, passes = False, passes + 1
        for i in range(1, n - 1):
            a, b = points[i - 1], points[i]
            for j in range(i + 1, n):
                c, d = points[j], points[(j + 1) % n]
                ops += 1
                if dist(a, c) + dist(b, d) < dist(a, b) + dist(c, d):
                    points[i:j + 1] = reversed(points[i:j + 1])
                    order[i:j + 1] = reversed(order[i:j + 1])
                    b = points[i]
                    improved = True
    return order, ops


def held_karp_tour(sites, start=0, max_sites=12, deadline=None):
    lookup = _site_lookup(sites)
    if start not in lookup:
        raise ValueError("Tour start is not a site")
    if len(lookup) > max_sites:
        raise ValueError(f"Held-Karp is limited to {max_sites} sites")
    ids = [start] + sorted(site for site in lookup if site != start)
    count = len(ids)
    if count == 1:
        return {"method": "held_karp", "optimal": True, "order": ids, "length": 0, "ops": 0}
    dist = [[_distance(lookup[a], lookup[b]) for b in ids] for a in ids]
    full = 1 << count
    inf = float("inf")
    cost = [[inf] * count for _ in range(full)]
    parent = [[-1] * count for _ in range(full)]
    for end in range(1, count):
        cost[1 | (1 << end)][end] = dist[0][end]
    ops = 0
    for mask in range(1, full, 2):  # masks that contain the start
        if deadline:
            deadline.tick()
        row = cost[mask]
        for end in range(1, count):
            base = row[end]
            if base == inf:
                continue
            for nxt in range(1, count):
                if mask & (1 << nxt):
                    continue
                ops += 1
                new_mask = mask | (1 << nxt)
                candidate = base + dist[end][nxt]
                if candidate < cost[new_mask][nxt]:
                    cost[new_mask][nxt] = candidate
                    parent[new_mask][nxt] = end
    last = full - 1
    end = min(range(1, count), key=lambda e: (cost[last][e] + dist[e][0], e))
    length = cost[last][end] + dist[end][0]
    order, mask = [], last
    while end != -1 and end != 0:
        order.append(end)
        previous = parent[mask][end]
        mask &= ~(1 << end)
        end = previous
    order.append(0)
    order.reverse()
    return {"method": "held_karp", "optimal": True, "order": [ids[i] for i in order], "length": length, "ops": ops}


def solve_tour(sites, start=0, exact_limit=12):
    if len(sites) <= exact_limit:
        return held_karp_tour(sites, start=start, max_sites=exact_limit)
    base = nearest_neighbor_tour(sites, start=start)
    order, ops = two_opt(sites, list(base["order"]))
    return {"method": "nearest_neighbor+2opt", "optimal": False, "order": order, "length": tour_length(sites, order), "ops": base["ops"] + ops}


# ------------------------------------------------------------------ covers
def _validate_edges(edges, node_count):
    normalized, seen = [], set()
    for edge in edges:
        left, right = edge["u"], edge["v"]
        if not (0 <= left < node_count and 0 <= right < node_count) or left == right:
            raise ValueError("Sensor edge contains an invalid endpoint")
        pair = (min(left, right), max(left, right))
        if pair not in seen:
            normalized.append(pair); seen.add(pair)
    return normalized


def is_vertex_cover(edges, cover):
    chosen = set(cover)
    return all(edge["u"] in chosen or edge["v"] in chosen for edge in edges)


def bounded_vertex_cover(edges, node_count, k, budget=2_000_000, deadline=None):
    """Exact decision: a cover of at most k nodes, or None if there is none.

    Buss kernel (a node of degree > k must be chosen) plus branching on a
    max-degree node v: either v is in the cover, or all its neighbours are.
    Also finds the smallest such cover by iterative deepening on k.
    """
    pairs = _validate_edges(edges, node_count)
    ops = OpCounter()

    class Budget(Exception):
        pass

    def search(edge_set, limit):
        ops.add(1)
        if deadline:
            deadline.tick()
        if ops.count > budget:
            raise Budget
        if not edge_set:
            return []
        if limit <= 0:
            return None
        degree = {}
        for a, b in edge_set:
            degree[a] = degree.get(a, 0) + 1
            degree[b] = degree.get(b, 0) + 1
        node = min(degree, key=lambda item: (-degree[item], item))
        if degree[node] > limit:  # Buss rule: forced
            rest = search({e for e in edge_set if node not in e}, limit - 1)
            return None if rest is None else [node] + rest
        if len(edge_set) > limit * degree[node]:  # k nodes cover at most k*maxdeg edges
            return None
        with_node = search({e for e in edge_set if node not in e}, limit - 1)
        if with_node is not None:
            return [node] + with_node
        neighbours = sorted({b if a == node else a for a, b in edge_set if node in (a, b)})
        if len(neighbours) > limit:
            return None
        remaining = {e for e in edge_set if e[0] not in neighbours and e[1] not in neighbours}
        rest = search(remaining, limit - len(neighbours))
        return None if rest is None else neighbours + rest

    try:
        best = None
        for size in range(0, k + 1):  # smallest cover of size <= k
            found = search(set(pairs), size)
            if found is not None:
                best = sorted(set(found))
                break
    except Budget:
        return {"method": "bounded_search", "optimal": False, "decided": False, "nodes": [], "size": None, "ops": ops.count}
    return {
        "method": "bounded_search", "optimal": True, "decided": True,
        "nodes": best or [], "size": len(best) if best is not None else None,
        "within_k": best is not None, "ops": ops.count,
    }


def greedy_vertex_cover(edges, node_count):
    uncovered = set(_validate_edges(edges, node_count))
    chosen, ops = [], 0
    while uncovered:
        degree = [0] * node_count
        for left, right in uncovered:
            degree[left] += 1; degree[right] += 1; ops += 1
        node = min(range(node_count), key=lambda item: (-degree[item], item))
        chosen.append(node)
        uncovered = {edge for edge in uncovered if node not in edge}
    return {"method": "max_degree_greedy", "optimal": False, "nodes": sorted(chosen), "size": len(chosen), "ops": ops}


def solve_vertex_cover(edges, node_count, k=None, budget=2_000_000):
    """Exact smallest cover of size <= k when decidable within the budget,
    otherwise the greedy cover labelled as a heuristic."""
    k = node_count if k is None else k
    exact = bounded_vertex_cover(edges, node_count, k, budget=budget)
    if exact["decided"]:
        return exact
    fallback = greedy_vertex_cover(edges, node_count)
    fallback["within_k"] = fallback["size"] <= k
    fallback["ops"] += exact["ops"]
    return fallback


# ------------------------------------------------------------------ safety
def _clauses_from_rules(rules):
    clauses = []
    for rule in rules:
        literals = (rule["lit_1"], rule["lit_2"], rule["lit_3"]) if isinstance(rule, dict) else tuple(rule)
        if any(not isinstance(literal, int) or literal == 0 for literal in literals):
            raise ValueError("Safety rule literals must be nonzero integers")
        clauses.append(tuple(literals))
    return clauses


def _simplify(clauses, assignment):
    result = []
    for clause in clauses:
        unresolved, satisfied = [], False
        for literal in clause:
            variable, wanted = abs(literal), int(literal > 0)
            if variable not in assignment:
                unresolved.append(literal)
            elif assignment[variable] == wanted:
                satisfied = True
                break
        if satisfied:
            continue
        if not unresolved:
            return None
        result.append(tuple(unresolved))
    return result


def solve_safety_rules(rules, variable_count=None):
    """DPLL with unit propagation; branching on the most frequent switch."""
    clauses = _clauses_from_rules(rules)
    largest = max((abs(literal) for clause in clauses for literal in clause), default=0)
    variable_count = largest if variable_count is None else variable_count
    if variable_count < largest:
        raise ValueError("Variable count is smaller than a rule literal")
    ops = OpCounter()

    def dpll(current, assignment):
        ops.add(1)
        current = _simplify(current, assignment)
        if current is None:
            return None
        while True:
            units = [clause[0] for clause in current if len(clause) == 1]
            if not units:
                break
            for literal in units:
                variable, value = abs(literal), int(literal > 0)
                if assignment.get(variable, value) != value:
                    return None
                assignment[variable] = value
            current = _simplify(current, assignment)
            if current is None:
                return None
        if not current:
            return assignment
        scores = {}
        for clause in current:
            for literal in clause:
                scores[abs(literal)] = scores.get(abs(literal), 0) + 1
        variable = min(scores, key=lambda item: (-scores[item], item))
        for value in (1, 0):
            found = dpll(current, {**assignment, variable: value})
            if found is not None:
                return found
        return None

    assignment = dpll(clauses, {})
    if assignment is None:
        return {"method": "dpll", "satisfiable": False, "assignment": {}, "ops": ops.count}
    complete = {variable: assignment.get(variable, 0) for variable in range(1, variable_count + 1)}
    return {"method": "dpll", "satisfiable": True, "assignment": complete, "ops": ops.count}


def brute_force_safety(rules, variable_count, max_variables=40, deadline=None):
    if variable_count > max_variables:
        raise ValueError(f"Brute force is limited to {max_variables} switches")
    clauses = _clauses_from_rules(rules)
    ops = 0
    for values in product((0, 1), repeat=variable_count):
        ops += 1
        if deadline:
            deadline.tick()
        if all(any(values[abs(lit) - 1] == (lit > 0) for lit in clause) for clause in clauses):
            return {"method": "brute_force", "satisfiable": True, "assignment": {i + 1: v for i, v in enumerate(values)}, "ops": ops}
    return {"method": "brute_force", "satisfiable": False, "assignment": {}, "ops": ops}


def assignment_satisfies(rules, assignment):
    return all(any(assignment.get(abs(lit)) == int(lit > 0) for lit in clause) for clause in _clauses_from_rules(rules))


# ----------------------------------------------------------------- rations
def subset_sum_rations(items, target):
    """Exact subset sum by DP over reachable totals, O(n * target)."""
    if target < 0:
        raise ValueError("Ration target must be nonnegative")
    ordered = merge_sort(items, key=lambda row: row["item"])
    if len({row["item"] for row in ordered}) != len(ordered):
        raise ValueError("Ration item IDs must be unique")
    # came_from[t] = index of the item that first reached total t
    came_from = [-2] * (target + 1)
    came_from[0] = -1
    reached = [0]
    ops = 0
    for index, row in enumerate(ordered):
        value = row["value"]
        if value <= 0:
            raise ValueError("Ration values must be positive")
        new = []
        for total in reached:
            ops += 1
            nxt = total + value
            if nxt <= target and came_from[nxt] == -2:
                came_from[nxt] = index
                new.append(nxt)
        reached.extend(new)
        if came_from[target] != -2:
            break
    if came_from[target] == -2:
        return {"method": "subset_sum_dp", "feasible": False, "item_ids": [], "total": 0, "ops": ops}
    chosen, total = [], target
    while total:
        index = came_from[total]
        chosen.append(ordered[index]["item"])
        total -= ordered[index]["value"]
    return {"method": "subset_sum_dp", "feasible": True, "item_ids": sorted(chosen), "total": target, "ops": ops}


def greedy_rations(items, target):
    remaining, chosen, ops = target, [], 0
    for row in merge_sort(items, key=lambda item: (-item["value"], item["item"])):
        ops += 1
        if row["value"] <= remaining:
            remaining -= row["value"]; chosen.append(row["item"])
    return {"method": "descending_value_greedy", "feasible": remaining == 0, "item_ids": chosen, "total": target - remaining, "ops": ops}
