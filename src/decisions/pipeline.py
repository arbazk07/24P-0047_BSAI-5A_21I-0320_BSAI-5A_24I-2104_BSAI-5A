"""Dynamic programs for pipeline matrix ordering and drum cutting."""


def _dimensions(values):
    """Normalize workbook dimension rows or a simple sequence of dimensions."""
    if not values:
        raise ValueError("At least two dimensions are required")
    if isinstance(values[0], dict):
        rows = sorted(values, key=lambda row: row["idx"])
        if [row["idx"] for row in rows] != list(range(len(rows))):
            raise ValueError("Dimension indexes must start at zero and be consecutive")
        values = [row["dim"] for row in rows]
    dimensions = list(values)
    if len(dimensions) < 2 or any(not isinstance(value, int) or value <= 0 for value in dimensions):
        raise ValueError("Dimensions must contain at least two positive integers")
    return dimensions


def matrix_chain_order(values):
    """Find the minimum scalar multiplication order by dynamic programming.

    ``values`` may be a list of dimensions ``[p0, p1, ...]`` or the
    ``pipeline_dims`` rows emitted by the Phase 1 workbook.
    """
    dimensions = _dimensions(values)
    count = len(dimensions) - 1
    costs = [[0] * count for _ in range(count)]
    split = [[None] * count for _ in range(count)]
    ops = 0

    for chain_length in range(2, count + 1):
        for start in range(count - chain_length + 1):
            end = start + chain_length - 1
            costs[start][end] = float("inf")
            for middle in range(start, end):
                ops += 1
                candidate = (
                    costs[start][middle]
                    + costs[middle + 1][end]
                    + dimensions[start] * dimensions[middle + 1] * dimensions[end + 1]
                )
                if candidate < costs[start][end]:
                    costs[start][end] = candidate
                    split[start][end] = middle

    def parenthesization(start, end):
        if start == end:
            return f"A{start + 1}"
        middle = split[start][end]
        return f"({parenthesization(start, middle)} × {parenthesization(middle + 1, end)})"

    return {
        "cost": costs[0][count - 1],
        "matrix_count": count,
        "order": parenthesization(0, count - 1),
        "ops": ops,
    }


def matrix_chain_naive_cost(values):
    """Exponential baseline used only on small benchmark/reference inputs."""
    dimensions = _dimensions(values)

    def solve(start, end):
        if start == end:
            return 0
        return min(
            solve(start, middle)
            + solve(middle + 1, end)
            + dimensions[start] * dimensions[middle + 1] * dimensions[end + 1]
            for middle in range(start, end)
        )

    return solve(0, len(dimensions) - 2)


def matrix_chain_memo_free_ops(values, deadline=None):
    """Exponential baseline (plain recursion) with an operation count."""
    dimensions = _dimensions(values)
    calls = 0

    def solve(start, end):
        nonlocal calls
        calls += 1
        if deadline:
            deadline.tick()
        if start == end:
            return 0
        return min(
            solve(start, middle) + solve(middle + 1, end)
            + dimensions[start] * dimensions[middle + 1] * dimensions[end + 1]
            for middle in range(start, end)
        )

    return {"cost": solve(0, len(dimensions) - 2), "ops": calls}


def _price_lookup(price_rows):
    if not price_rows:
        raise ValueError("At least one drum price is required")
    prices = {}
    for row in price_rows:
        length, price = row["length"], row["price"]
        if not isinstance(length, int) or not isinstance(price, int) or length <= 0 or price <= 0:
            raise ValueError("Drum lengths and prices must be positive integers")
        if length in prices:
            raise ValueError("Drum lengths must be unique")
        prices[length] = price
    return prices


def rod_cut(price_rows, length=None):
    """Maximize revenue from a drum/rod using available integral cuts."""
    prices = _price_lookup(price_rows)
    target = max(prices) if length is None else length
    if not isinstance(target, int) or target <= 0:
        raise ValueError("Target length must be a positive integer")
    if any(piece not in prices for piece in range(1, target + 1)):
        raise ValueError("Prices must be available for every length through the target")

    revenue = [0] * (target + 1)
    first_cut = [0] * (target + 1)
    ops = 0
    for current in range(1, target + 1):
        ops += current
        options = [(prices[cut] + revenue[current - cut], cut) for cut in range(1, current + 1)]
        best_revenue = max(value for value, _ in options)
        # Prefer the shorter first cut on ties for reproducible plans.
        revenue[current], first_cut[current] = min(
            (value, cut) for value, cut in options if value == best_revenue
        )

    cuts = []
    remaining = target
    while remaining:
        cut = first_cut[remaining]
        cuts.append(cut)
        remaining -= cut
    return {"revenue": revenue[target], "length": target, "cuts": cuts, "ops": ops}


def rod_cut_naive_revenue(price_rows, length):
    """Exponential reference baseline for small inputs."""
    prices = _price_lookup(price_rows)
    if any(piece not in prices for piece in range(1, length + 1)):
        raise ValueError("Prices must be available for every length through the target")

    def solve(current):
        if current == 0:
            return 0
        return max(prices[cut] + solve(current - cut) for cut in range(1, current + 1))

    return solve(length)


def rod_cut_naive_ops(price_rows, length, deadline=None):
    """Exponential baseline (plain recursion) with an operation count."""
    prices = _price_lookup(price_rows)
    calls = 0

    def solve(current):
        nonlocal calls
        calls += 1
        if deadline:
            deadline.tick()
        if current == 0:
            return 0
        return max(prices[cut] + solve(current - cut) for cut in range(1, current + 1))

    return {"revenue": solve(length), "ops": calls}
