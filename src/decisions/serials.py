"""Serial-number operations: closest pair and integer multiplication.

The Phase 1 dataset stores eight-digit crate serials.  This module treats a
serial as an integer identifier; it does not alter the original identifiers.
"""


def closest_serial_pair(crates):
    """Return the two closest serials using sort-and-scan in O(n log n)."""
    if len(crates) < 2:
        return {"difference": None, "crate_ids": [], "serials": []}
    ordered = sorted((row["serial"], row["crate_id"]) for row in crates)
    best = min(
        ((right[0] - left[0], left, right) for left, right in zip(ordered, ordered[1:])),
        key=lambda item: (item[0], item[1][0], item[2][0]),
    )
    difference, left, right = best
    return {
        "difference": difference,
        "crate_ids": [left[1], right[1]],
        "serials": [left[0], right[0]],
    }


def closest_serial_pair_bruteforce(crates):
    """Reference implementation used for small correctness tests."""
    if len(crates) < 2:
        return {"difference": None, "crate_ids": [], "serials": []}
    candidates = []
    for position, left in enumerate(crates):
        for right in crates[position + 1:]:
            first, second = sorted((left, right), key=lambda row: (row["serial"], row["crate_id"]))
            candidates.append((second["serial"] - first["serial"], first, second))
    difference, left, right = min(candidates, key=lambda item: (item[0], item[1]["serial"], item[2]["serial"]))
    return {
        "difference": difference,
        "crate_ids": [left["crate_id"], right["crate_id"]],
        "serials": [left["serial"], right["serial"]],
    }


def _validate_integer(value):
    if not isinstance(value, int):
        raise TypeError("Only integer multiplication is supported")


def grade_school_multiply(left, right):
    """Multiply signed integers using digit-array grade-school multiplication."""
    _validate_integer(left)
    _validate_integer(right)
    sign = -1 if (left < 0) ^ (right < 0) else 1
    digits_left = [int(digit) for digit in str(abs(left))]
    digits_right = [int(digit) for digit in str(abs(right))]
    output = [0] * (len(digits_left) + len(digits_right))
    for index_left in range(len(digits_left) - 1, -1, -1):
        for index_right in range(len(digits_right) - 1, -1, -1):
            offset = index_left + index_right + 1
            output[offset] += digits_left[index_left] * digits_right[index_right]
            output[offset - 1] += output[offset] // 10
            output[offset] %= 10
    value = int("".join(map(str, output)).lstrip("0") or "0")
    return sign * value


def karatsuba_multiply(left, right, cutoff_digits=32):
    """Multiply signed integers using Karatsuba recursion beyond a cutoff."""
    _validate_integer(left)
    _validate_integer(right)
    if cutoff_digits < 1:
        raise ValueError("cutoff_digits must be positive")
    sign = -1 if (left < 0) ^ (right < 0) else 1

    def multiply(a, b):
        if a == 0 or b == 0:
            return 0
        digits = max(len(str(a)), len(str(b)))
        if digits <= cutoff_digits:
            return a * b
        split = digits // 2
        power = 10 ** split
        high_a, low_a = divmod(a, power)
        high_b, low_b = divmod(b, power)
        z0 = multiply(low_a, low_b)
        z2 = multiply(high_a, high_b)
        z1 = multiply(low_a + high_a, low_b + high_b) - z2 - z0
        return z2 * power * power + z1 * power + z0

    return sign * multiply(abs(left), abs(right))

