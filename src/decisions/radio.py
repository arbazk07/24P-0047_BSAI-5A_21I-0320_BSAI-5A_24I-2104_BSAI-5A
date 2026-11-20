"""Module E, radio logs: phrase search, report comparison, compact code.

* Phrase search. Primary: Knuth-Morris-Pratt, O(n + m), every start
  position, overlaps included. Baseline: naive window-by-window comparison,
  O(n m). ``ops`` = character comparisons (+ failure-table entries built).
* Report comparison. Primary: Levenshtein DP with the full (a+1)(b+1) table,
  O(ab) time and memory, which also yields an edit script (insert, delete,
  replace, keep). Baseline: two-row DP, O(ab) time, O(min(a, b)) memory,
  distance only. ``ops`` = table cells computed.
* Compact transmission. Primary: Huffman coding with our binary heap,
  O(n + s log s) for n log symbols over s distinct symbols; gives a
  prefix-free binary code of minimum total length. Baseline: fixed-length
  code with ceil(log2 s) bits per symbol.
"""

from src.decisions.common import BinaryHeap, OpCounter


def failure_table(pattern, ops=None):
    prefix = [0] * len(pattern)
    j = 0
    for i in range(1, len(pattern)):
        while j and pattern[i] != pattern[j]:
            if ops: ops.add(1)
            j = prefix[j - 1]
        if ops: ops.add(1)
        if pattern[i] == pattern[j]:
            j += 1
        prefix[i] = j
    if ops: ops.add(len(pattern))
    return prefix


def kmp_search(text, pattern):
    if not pattern:
        raise ValueError("Pattern must be nonempty")
    ops = OpCounter()
    prefix = failure_table(pattern, ops)
    found, j, m = [], 0, len(pattern)
    for i, char in enumerate(text):
        while j and char != pattern[j]:
            ops.add(1)
            j = prefix[j - 1]
        ops.add(1)
        if char == pattern[j]:
            j += 1
            if j == m:
                found.append(i - m + 1)
                j = prefix[j - 1]
    return {"positions": found, "ops": ops.count}


def kmp_occurrences(text, pattern):
    return kmp_search(text, pattern)["positions"]


def naive_search(text, pattern):
    if not pattern:
        raise ValueError("Pattern must be nonempty")
    found, ops, m = [], 0, len(pattern)
    for start in range(len(text) - m + 1):
        k = 0
        while k < m:
            ops += 1
            if text[start + k] != pattern[k]:
                break
            k += 1
        if k == m:
            found.append(start)
    return {"positions": found, "ops": ops}


def edit_script(left, right):
    """Minimum edit distance with one optimal script (full DP table)."""
    rows, cols = len(left) + 1, len(right) + 1
    table = [list(range(cols))] + [[i] + [0] * (cols - 1) for i in range(1, rows)]
    for i in range(1, rows):
        above, row, a = table[i - 1], table[i], left[i - 1]
        for j in range(1, cols):
            row[j] = min(above[j] + 1, row[j - 1] + 1, above[j - 1] + (a != right[j - 1]))
    script, i, j = [], len(left), len(right)
    while i or j:
        if i and j and table[i][j] == table[i - 1][j - 1] + (left[i - 1] != right[j - 1]):
            op = "keep" if left[i - 1] == right[j - 1] else "replace"
            script.append((op, i - 1, left[i - 1], right[j - 1])); i -= 1; j -= 1
        elif i and table[i][j] == table[i - 1][j] + 1:
            script.append(("delete", i - 1, left[i - 1], "")); i -= 1
        else:
            script.append(("insert", i, "", right[j - 1])); j -= 1
    script.reverse()
    edits = [step for step in script if step[0] != "keep"]
    return {"distance": table[-1][-1], "script": edits, "ops": (rows - 1) * (cols - 1)}


def apply_script(left, script):
    """Verifier: replay an edit script (positions refer to ``left``)."""
    output, position = [], 0
    for op, index, old, new in script:
        output.append(left[position:index]); position = index
        if op == "replace":
            output.append(new); position += 1
        elif op == "delete":
            position += 1
        else:
            output.append(new)
    output.append(left[position:])
    return "".join(output)


def levenshtein_distance(left, right):
    """Two-row baseline: distance only, O(min(a, b)) memory."""
    if len(right) > len(left):
        left, right = right, left
    previous = list(range(len(right) + 1))
    for i, a in enumerate(left, 1):
        current = [i]
        for j, b in enumerate(right, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (a != b)))
        previous = current
    return previous[-1]


def huffman_code(text):
    """Prefix-free binary code of minimum total length for ``text``."""
    if not text:
        return {"code": {}, "total_bits": 0, "ops": 0}
    frequency = {}
    for symbol in text:
        frequency[symbol] = frequency.get(symbol, 0) + 1
    ops = OpCounter()
    ops.add(len(text))
    if len(frequency) == 1:
        (symbol, count), = frequency.items()
        return {"code": {symbol: "0"}, "total_bits": count, "ops": ops.count}
    heap = BinaryHeap(ops)
    # Ties broken by the smallest symbol in the subtree, so codes are reproducible.
    for symbol in sorted(frequency):
        heap.push((frequency[symbol], symbol, symbol))
    while len(heap) > 1:
        weight_a, key_a, tree_a = heap.pop()
        weight_b, key_b, tree_b = heap.pop()
        heap.push((weight_a + weight_b, min(key_a, key_b), (tree_a, tree_b)))
    code = {}

    def walk(tree, prefix):
        if isinstance(tree, str):
            code[tree] = prefix
            return
        walk(tree[0], prefix + "0")
        walk(tree[1], prefix + "1")

    walk(heap.pop()[2], "")
    total = sum(frequency[symbol] * len(bits) for symbol, bits in code.items())
    return {"code": code, "total_bits": total, "ops": ops.count}


def fixed_length_code(text):
    symbols = sorted(set(text))
    width = max(1, (len(symbols) - 1).bit_length())
    code = {symbol: format(index, f"0{width}b") for index, symbol in enumerate(symbols)}
    return {"code": code, "total_bits": width * len(text), "ops": len(text)}


def is_prefix_free(code):
    words = sorted(code.values())
    return all(not later.startswith(earlier) for earlier, later in zip(words, words[1:]))
