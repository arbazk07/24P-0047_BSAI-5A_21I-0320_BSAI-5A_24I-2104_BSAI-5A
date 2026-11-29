"""Tour, sensor-cover, safety-rule, and ration-selection decisions.

The exact algorithms are selected for small inputs, where they certify an
optimum. Larger cases use deterministic heuristics so the campaign remains
responsive while clearly reporting that the result is not certified optimal.
"""

from itertools import combinations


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
    """Return the closed Manhattan-tour length for a site-ID permutation."""
    lookup = _site_lookup(sites)
    if len(order) != len(lookup) or set(order) != set(lookup):
        raise ValueError("Tour order must visit every site exactly once")
    return sum(
        _distance(lookup[order[index]], lookup[order[(index + 1) % len(order)]])
        for index in range(len(order))
    )


def nearest_neighbor_tour(sites, start=0):
    """Return a deterministic nearest-neighbor closed-tour heuristic."""
    lookup = _site_lookup(sites)
    if start not in lookup:
        raise ValueError("Tour start is not a site")
    order, remaining = [start], set(lookup) - {start}
    while remaining:
        current = lookup[order[-1]]
        next_site = min(remaining, key=lambda item: (_distance(current, lookup[item]), item))
        order.append(next_site)
        remaining.remove(next_site)
    return {
        "method": "nearest_neighbor",
        "optimal": False,
        "order": order,
        "length": tour_length(sites, order),
    }


def held_karp_tour(sites, start=0, max_sites=18):
    """Solve a small closed Manhattan TSP exactly using Held-Karp DP."""
    lookup = _site_lookup(sites)
    if start not in lookup:
        raise ValueError("Tour start is not a site")
    if len(lookup) > max_sites:
        raise ValueError(f"Held-Karp is limited to {max_sites} sites")
    ids = [start] + sorted(site_id for site_id in lookup if site_id != start)
    count = len(ids)
    if count == 1:
        return {"method": "held_karp", "optimal": True, "order": ids, "length": 0}
    distances = [[_distance(lookup[first], lookup[second]) for second in ids] for first in ids]
    states = {(1, 0): (0, None)}
    for end in range(1, count):
        states[(1 | (1 << end), end)] = (distances[0][end], 0)
    for mask in range(1, 1 << count):
        if not mask & 1:
            continue
        for end in range(1, count):
            key = (mask, end)
            if end == 0 or key not in states:
                continue
            cost, _ = states[key]
            for next_index in range(1, count):
                if mask & (1 << next_index):
                    continue
                candidate_key = (mask | (1 << next_index), next_index)
                candidate_cost = cost + distances[end][next_index]
                current = states.get(candidate_key)
                if current is None or candidate_cost < current[0]:
                    states[candidate_key] = (candidate_cost, end)
    all_sites = (1 << count) - 1
    end = min(range(1, count), key=lambda index: states[(all_sites, index)][0] + distances[index][0])
    length = states[(all_sites, end)][0] + distances[end][0]
    indices = []
    mask, current = all_sites, end
    while current is not None:
        indices.append(current)
        _, parent = states[(mask, current)]
        mask &= ~(1 << current)
        current = parent
    indices.reverse()
    order = [ids[index] for index in indices]
    return {"method": "held_karp", "optimal": True, "order": order, "length": length}


def solve_tour(sites, start=0, exact_limit=15):
    """Use exact Held-Karp at or below the configured size threshold."""
    if len(sites) <= exact_limit:
        return held_karp_tour(sites, start=start, max_sites=exact_limit)
    return nearest_neighbor_tour(sites, start=start)


def _validate_edges(edges, node_count):
    if node_count < 0:
        raise ValueError("Node count must be nonnegative")
    normalized = []
    seen = set()
    for edge in edges:
        left, right = edge["u"], edge["v"]
        if not (0 <= left < node_count and 0 <= right < node_count) or left == right:
            raise ValueError("Sensor edge contains an invalid endpoint")
        pair = tuple(sorted((left, right)))
        if pair not in seen:
            normalized.append(pair)
            seen.add(pair)
    return normalized


def is_vertex_cover(edges, cover):
    chosen = set(cover)
    return all(edge["u"] in chosen or edge["v"] in chosen for edge in edges)


def exact_vertex_cover(edges, node_count, max_nodes=24):
    """Find a minimum cover by subset enumeration for small sensor networks."""
    normalized = _validate_edges(edges, node_count)
    if node_count > max_nodes:
        raise ValueError(f"Exact cover is limited to {max_nodes} nodes")
    for size in range(node_count + 1):
        for subset in combinations(range(node_count), size):
            chosen = set(subset)
            if all(left in chosen or right in chosen for left, right in normalized):
                return {"method": "exact_enumeration", "optimal": True, "nodes": list(subset), "size": size}
    raise RuntimeError("No cover found for a finite graph")


def greedy_vertex_cover(edges, node_count):
    """Choose max-degree endpoints until all sensor edges are covered."""
    uncovered = set(_validate_edges(edges, node_count))
    chosen = []
    while uncovered:
        degree = [0] * node_count
        for left, right in uncovered:
            degree[left] += 1
            degree[right] += 1
        node = min(range(node_count), key=lambda item: (-degree[item], item))
        chosen.append(node)
        uncovered = {edge for edge in uncovered if node not in edge}
    return {"method": "max_degree_greedy", "optimal": False, "nodes": chosen, "size": len(chosen)}


def solve_vertex_cover(edges, node_count, exact_limit=22):
    if node_count <= exact_limit:
        return exact_vertex_cover(edges, node_count, max_nodes=exact_limit)
    return greedy_vertex_cover(edges, node_count)


def _clauses_from_rules(rules):
    clauses = []
    for rule in rules:
        if isinstance(rule, dict):
            literals = (rule["lit_1"], rule["lit_2"], rule["lit_3"])
        else:
            literals = tuple(rule)
        if any(not isinstance(literal, int) or literal == 0 for literal in literals):
            raise ValueError("Safety rule literals must be nonzero integers")
        clauses.append(tuple(literals))
    return clauses


def _simplify(clauses, assignment):
    result = []
    for clause in clauses:
        unresolved = []
        satisfied = False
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


def _dpll(clauses, assignment):
    clauses = _simplify(clauses, assignment)
    if clauses is None:
        return None
    while True:
        units = [clause[0] for clause in clauses if len(clause) == 1]
        if not units:
            break
        for literal in units:
            variable, value = abs(literal), int(literal > 0)
            if variable in assignment and assignment[variable] != value:
                return None
            assignment[variable] = value
        clauses = _simplify(clauses, assignment)
        if clauses is None:
            return None
    if not clauses:
        return assignment
    scores = {}
    for clause in clauses:
        for literal in clause:
            scores[abs(literal)] = scores.get(abs(literal), 0) + 1
    variable = min(scores, key=lambda item: (-scores[item], item))
    for value in (1, 0):
        candidate = _dpll(clauses, {**assignment, variable: value})
        if candidate is not None:
            return candidate
    return None


def solve_safety_rules(rules, variable_count=None):
    """Find a satisfying binary switch assignment with deterministic DPLL."""
    clauses = _clauses_from_rules(rules)
    largest = max((abs(literal) for clause in clauses for literal in clause), default=0)
    if variable_count is None:
        variable_count = largest
    if variable_count < largest:
        raise ValueError("Variable count is smaller than a rule literal")
    assignment = _dpll(clauses, {})
    if assignment is None:
        return {"method": "dpll", "satisfiable": False, "assignment": {}}
    complete = {variable: assignment.get(variable, 0) for variable in range(1, variable_count + 1)}
    return {"method": "dpll", "satisfiable": True, "assignment": complete}


def assignment_satisfies(rules, assignment):
    for clause in _clauses_from_rules(rules):
        if not any(assignment.get(abs(literal)) == int(literal > 0) for literal in clause):
            return False
    return True


def subset_sum_rations(items, target):
    """Find an exact 0/1 ration subset with dynamic programming."""
    if target < 0:
        raise ValueError("Ration target must be nonnegative")
    ordered = sorted(items, key=lambda row: row["item"])
    if len({row["item"] for row in ordered}) != len(ordered):
        raise ValueError("Ration item IDs must be unique")
    reachable = {0: []}
    for row in ordered:
        value = row["value"]
        if value <= 0:
            raise ValueError("Ration values must be positive")
        for subtotal, chosen in sorted(list(reachable.items()), reverse=True):
            next_total = subtotal + value
            if next_total <= target and next_total not in reachable:
                reachable[next_total] = chosen + [row["item"]]
    selected = reachable.get(target)
    return {
        "method": "subset_sum_dp",
        "feasible": selected is not None,
        "item_ids": selected or [],
        "total": target if selected is not None else 0,
    }


def greedy_rations(items, target):
    """A deterministic descending-value baseline that may miss a solution."""
    remaining, chosen = target, []
    for row in sorted(items, key=lambda item: (-item["value"], item["item"])):
        if row["value"] <= remaining:
            remaining -= row["value"]
            chosen.append(row["item"])
    return {"method": "descending_value_greedy", "feasible": remaining == 0, "item_ids": chosen, "total": target - remaining}

