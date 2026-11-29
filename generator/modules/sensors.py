
def generate_sensor_graph(rng, node_count=10):
    if node_count < 6:
        raise ValueError("At least 6 sensor nodes are required")

    cover_size = rng.randint(2, node_count // 2)
    cover = set(rng.sample(range(node_count), cover_size))

    edges = set()

    # Connect every non-cover node to a cover node.
    for node in range(node_count):
        if node not in cover:
            chosen = rng.choice(sorted(cover))
            edges.add(tuple(sorted((node, chosen))))

    # Connect the cover nodes to one another.
    cover_list = sorted(cover)

    for index in range(1, len(cover_list)):
        edges.add((cover_list[index - 1], cover_list[index]))

    # Add more edges while preserving the planted cover.
    possible = [
        (u, v)
        for u in range(node_count)
        for v in range(u + 1, node_count)
        if (u, v) not in edges
        and (u in cover or v in cover)
    ]

    rng.shuffle(possible)

    target_edges = max(node_count - 1, node_count + rng.randint(0, node_count))

    for edge in possible:
        if len(edges) >= target_edges:
            break
        edges.add(edge)

    edge_rows = [
        {"u": u, "v": v}
        for u, v in sorted(edges)
    ]

    cover_rows = [
        {"node": node}
        for node in sorted(cover)
    ]

    return edge_rows, cover_rows


def validate_sensor_cover(edges, cover_rows, node_count):
    cover = {x["node"] for x in cover_rows}

    if not 2 <= len(cover) <= node_count // 2:
        return False

    if any(not 0 <= node < node_count for node in cover):
        return False

    for edge in edges:
        if edge["u"] not in cover and edge["v"] not in cover:
            return False

    return True

