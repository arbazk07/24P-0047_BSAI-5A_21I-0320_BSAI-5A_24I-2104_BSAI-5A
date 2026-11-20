"""Shared building blocks implemented by the group.

The statement (Section 7.1) asks that the core algorithms be our own code, so
the priority queue and the comparison sort used inside evaluated algorithms
are written here instead of using ``heapq`` or ``sorted``. Both count the
operations defined in the README (key comparisons and element moves; a swap
counts as two moves).
"""

from __future__ import annotations

from fractions import Fraction


class OpCounter:
    """Counts one family of operations; ``count`` is reported as ``ops``."""

    __slots__ = ("count",)

    def __init__(self):
        self.count = 0

    def add(self, amount=1):
        self.count += amount


class BinaryHeap:
    """Array-based binary min-heap over comparable keys.

    ``push``/``pop`` are O(log n). ``ops`` counts key comparisons plus element
    moves (a swap is two moves), the Queues family of Section 7.3.
    """

    def __init__(self, ops: OpCounter | None = None):
        self.items = []
        self.ops = ops or OpCounter()

    def __len__(self):
        return len(self.items)

    def push(self, item):
        items, ops = self.items, self.ops
        items.append(item)
        ops.add(1)
        index = len(items) - 1
        while index:
            parent = (index - 1) >> 1
            ops.add(1)
            if items[index] < items[parent]:
                items[index], items[parent] = items[parent], items[index]
                ops.add(2)
                index = parent
            else:
                break

    def pop(self):
        items, ops = self.items, self.ops
        if not items:
            raise IndexError("pop from an empty heap")
        last = items.pop()
        ops.add(1)
        if not items:
            return last
        top, items[0] = items[0], last
        ops.add(2)
        index, size = 0, len(items)
        while True:
            left = 2 * index + 1
            if left >= size:
                break
            child = left
            if left + 1 < size:
                ops.add(1)
                if items[left + 1] < items[left]:
                    child = left + 1
            ops.add(1)
            if items[child] < items[index]:
                items[child], items[index] = items[index], items[child]
                ops.add(2)
                index = child
            else:
                break
        return top


def merge_sort(values, key=None, ops: OpCounter | None = None):
    """Stable merge sort, O(n log n); counts key comparisons and moves.

    ``key`` maps an element to a comparable key (it may return a tuple or a
    ``Fraction`` for exact ratio ordering).
    """
    ops = ops or OpCounter()
    keyed = [(key(value) if key else value, value) for value in values]

    def sort(items):
        if len(items) <= 1:
            return items
        middle = len(items) // 2
        left, right = sort(items[:middle]), sort(items[middle:])
        merged, i, j = [], 0, 0
        while i < len(left) and j < len(right):
            ops.add(1)
            if right[j][0] < left[i][0]:
                merged.append(right[j]); j += 1
            else:
                merged.append(left[i]); i += 1
            ops.add(1)
        merged.extend(left[i:]); merged.extend(right[j:])
        ops.add(len(left) - i + len(right) - j)
        return merged

    return [value for _, value in sort(keyed)]


def ratio_key(crate):
    """Exact value/weight ratio, descending, ties by crate_id (Section 4.4).

    ``Fraction`` compares a/b < c/d by cross-multiplication of integers, so no
    floating-point rounding can reorder two crates.
    """
    return (-Fraction(crate["value"], crate["weight"]), crate["crate_id"])


class Deadline:
    """Cooperative time limit for exponential algorithms (Section 7.3 DNF rule).

    ``tick()`` is cheap; every 1024 calls it reads the clock and raises
    ``TimeoutError`` once ``seconds`` have passed. ``None`` disables it.
    """

    __slots__ = ("limit", "calls")

    def __init__(self, seconds=None):
        from time import perf_counter
        self.limit = None if seconds is None else perf_counter() + seconds
        self.calls = 0

    def tick(self):
        if self.limit is None:
            return
        self.calls += 1
        if self.calls & 1023 == 0:
            from time import perf_counter
            if perf_counter() > self.limit:
                raise TimeoutError("run exceeded its time limit (DNF)")
