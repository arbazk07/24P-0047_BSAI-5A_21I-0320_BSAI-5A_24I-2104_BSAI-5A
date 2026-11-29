"""KMP overlapping matching and memory-efficient Levenshtein distance."""


def kmp_occurrences(text, pattern):
    if not pattern:
        return list(range(len(text) + 1))
    prefix = [0] * len(pattern)
    j = 0
    for i in range(1, len(pattern)):
        while j and pattern[i] != pattern[j]:
            j = prefix[j - 1]
        if pattern[i] == pattern[j]:
            j += 1
        prefix[i] = j
    found, j = [], 0
    for i, char in enumerate(text):
        while j and char != pattern[j]:
            j = prefix[j - 1]
        if char == pattern[j]:
            j += 1
        if j == len(pattern):
            found.append(i - len(pattern) + 1)
            j = prefix[j - 1]
    return found


def levenshtein_distance(left, right):
    if len(right) > len(left):
        left, right = right, left
    previous = list(range(len(right) + 1))
    for i, a in enumerate(left, 1):
        current = [i]
        for j, b in enumerate(right, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (a != b)))
        previous = current
    return previous[-1]

