
def generate_roads(locations, rng, edge_count=10):
    """
    Generate a connected, undirected road network.

    A random spanning tree guarantees connectivity.
    Additional edges increase the network density.
    """

    node_count = len(locations)
    max_edges = node_count * (node_count - 1) // 2

    if not node_count >= 2:
        raise ValueError("At least 2 locations are required")

    if not node_count - 1 <= edge_count <= min(3 * node_count, max_edges):
        raise ValueError("Invalid number of roads")

    edges = []

    # First create a connected spanning tree.
    for v in range(1, node_count):
        u = rng.randrange(v)
        edges.append((u, v))

    used_edges = set(edges)

    # Generate additional unique roads.
    possible_edges = [
        (u, v)
        for u in range(node_count)
        for v in range(u + 1, node_count)
        if (u, v) not in used_edges
    ]

    rng.shuffle(possible_edges)

    extra_needed = edge_count - len(edges)

    edges.extend(possible_edges[:extra_needed])

    roads = []

    for road_no, (u, v) in enumerate(edges):

        roads.append({
            "road_no": road_no,
            "u": u,
            "v": v,
            "minutes": rng.randint(1, 60),
            "cable": rng.randint(1, 100),
        })

    return roads


def is_connected(locations, roads):
    """Check whether all locations are reachable from location 0."""

    if not locations:
        return False

    adjacency = {
        location["loc_id"]: []
        for location in locations
    }

    for road in roads:
        u = road["u"]
        v = road["v"]

        if u not in adjacency or v not in adjacency:
            return False

        adjacency[u].append(v)
        adjacency[v].append(u)

    visited = {0}
    stack = [0]

    while stack:
        current = stack.pop()

        for neighbor in adjacency[current]:
            if neighbor not in visited:
                visited.add(neighbor)
                stack.append(neighbor)

    return len(visited) == len(locations)

