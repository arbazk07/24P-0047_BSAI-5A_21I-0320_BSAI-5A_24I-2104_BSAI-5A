"""Module I, nearest sites and checksums.

Closest sites: two relief sites at minimum squared Euclidean distance
(x1 - x2)^2 + (y1 - y2)^2 (Section 4.4). Ties are broken by the smaller
(site_no, site_no) pair so every correct implementation agrees.

* Primary: divide and conquer (Shamos-Hoey), O(n log n). ``ops`` = distance
  evaluations + merge comparisons.
* Baseline: all pairs, O(n^2). ``ops`` = distance evaluations.

Long numbers: the statement asks for "the product of two long decimal numbers
built from the serials" without fixing the construction, so we define it (and
record the choice in the README): with crates in crate_id order, the left
number concatenates the 8-digit serials of the first ceil(n/2) crates and the
right number those of the remaining crates.

* Primary: Karatsuba on decimal digit arrays, O(d^1.585), with grade-school
  multiplication below 32 digits. ``ops`` = single-digit multiplications.
* Baseline: grade-school (long) multiplication, O(d^2). Same ``ops``.
"""

from src.decisions.common import OpCounter, merge_sort


# ---------------------------------------------------------------- closest pair
def _squared(a, b):
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def _points(sites):
    points = [(row["x"], row["y"], row["site_no"]) for row in sites]
    if len({(x, y) for x, y, _ in points}) != len(points):
        raise ValueError("Two sites share coordinates")
    return points


def _better(candidate, best):
    return best is None or candidate < best


def closest_pair_bruteforce(sites):
    points = _points(sites)
    best, ops = None, 0
    for i in range(len(points)):
        for j in range(i + 1, len(points)):
            ops += 1
            a, b = sorted((points[i][2], points[j][2]))
            candidate = (_squared(points[i], points[j]), a, b)
            if _better(candidate, best):
                best = candidate
    return _pair_result(best, ops)


def closest_pair(sites):
    points = _points(sites)
    if len(points) < 2:
        return _pair_result(None, 0)
    ops = OpCounter()
    by_x = merge_sort(points, ops=ops)

    def solve(chunk):
        """Return (points of chunk sorted by y, best (d2, a, b))."""
        if len(chunk) <= 3:
            best = None
            for i in range(len(chunk)):
                for j in range(i + 1, len(chunk)):
                    ops.add(1)
                    a, b = sorted((chunk[i][2], chunk[j][2]))
                    candidate = (_squared(chunk[i], chunk[j]), a, b)
                    if _better(candidate, best):
                        best = candidate
            return merge_sort(chunk, key=lambda p: (p[1], p[0]), ops=ops), best
        middle = len(chunk) // 2
        mid_x = chunk[middle][0]
        left_y, left_best = solve(chunk[:middle])
        right_y, right_best = solve(chunk[middle:])
        best = min(item for item in (left_best, right_best) if item is not None)
        merged, i, j = [], 0, 0
        while i < len(left_y) and j < len(right_y):
            ops.add(1)
            if (right_y[j][1], right_y[j][0]) < (left_y[i][1], left_y[i][0]):
                merged.append(right_y[j]); j += 1
            else:
                merged.append(left_y[i]); i += 1
        merged.extend(left_y[i:]); merged.extend(right_y[j:])
        # Strip of points that could beat (or tie) the best distance so far.
        strip = [p for p in merged if (p[0] - mid_x) ** 2 <= best[0]]
        for i, point in enumerate(strip):
            for other in strip[i + 1:]:
                if (other[1] - point[1]) ** 2 > best[0]:
                    break
                ops.add(1)
                a, b = sorted((point[2], other[2]))
                candidate = (_squared(point, other), a, b)
                if _better(candidate, best):
                    best = candidate
        return merged, best

    _, best = solve(by_x)
    return _pair_result(best, ops.count)


def _pair_result(best, ops):
    if best is None:
        return {"squared_distance": None, "site_nos": [], "ops": ops}
    return {"squared_distance": best[0], "site_nos": [best[1], best[2]], "ops": ops}


# ------------------------------------------------------------ long numbers
def serial_numbers(crates):
    """The two long decimal numbers defined in the module docstring."""
    ordered = [str(row["serial"]) for row in sorted(crates, key=lambda row: row["crate_id"])]
    if len(ordered) < 2:
        return None
    half = (len(ordered) + 1) // 2
    return "".join(ordered[:half]), "".join(ordered[half:])


def _digits(text):
    if not text or not text.isdigit():
        raise ValueError("Long numbers must be nonempty strings of decimal digits")
    return [int(char) for char in reversed(text)]  # little-endian


def _text(digits):
    text = "".join(map(str, reversed(digits))).lstrip("0")
    return text or "0"


def _normalise(digits):
    carry = 0
    for index in range(len(digits)):
        total = digits[index] + carry
        digits[index], carry = total % 10, total // 10
    while carry:
        digits.append(carry % 10); carry //= 10
    return digits


def _school(a, b, ops):
    result = [0] * (len(a) + len(b))
    for i, x in enumerate(a):
        if x == 0:
            continue
        for j, y in enumerate(b):
            result[i + j] += x * y
        ops.add(len(b))
    return _normalise(result)


def _add(a, b):
    if len(a) < len(b):
        a, b = b, a
    result = list(a)
    for index, value in enumerate(b):
        result[index] += value
    return _normalise(result)


def _sub(a, b):
    """a - b for a >= b (digit arrays, little-endian)."""
    result, borrow = list(a), 0
    for index in range(len(result)):
        value = result[index] - borrow - (b[index] if index < len(b) else 0)
        borrow = 1 if value < 0 else 0
        result[index] = value + 10 if value < 0 else value
    while len(result) > 1 and result[-1] == 0:
        result.pop()
    return result


def _karatsuba(a, b, ops, cutoff):
    if min(len(a), len(b)) <= cutoff:
        return _school(a, b, ops)
    half = max(len(a), len(b)) // 2
    a0, a1 = a[:half] or [0], a[half:] or [0]
    b0, b1 = b[:half] or [0], b[half:] or [0]
    z0 = _karatsuba(a0, b0, ops, cutoff)
    z2 = _karatsuba(a1, b1, ops, cutoff)
    z1 = _sub(_sub(_karatsuba(_add(a0, a1), _add(b0, b1), ops, cutoff), z2), z0)
    result = [0] * (len(a) + len(b) + 2)
    for shift, part in ((0, z0), (half, z1), (2 * half, z2)):
        for index, value in enumerate(part):
            result[index + shift] += value
    return _normalise(result)


def grade_school_multiply(left, right):
    ops = OpCounter()
    product = _school(_digits(left), _digits(right), ops)
    return {"product": _text(product), "ops": ops.count}


def karatsuba_multiply(left, right, cutoff_digits=32):
    if cutoff_digits < 1:
        raise ValueError("cutoff_digits must be positive")
    ops = OpCounter()
    product = _karatsuba(_digits(left), _digits(right), ops, cutoff_digits)
    return {"product": _text(product), "ops": ops.count}
