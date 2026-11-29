
import string


ALPHABET = string.ascii_uppercase + string.digits + "_-"
PATTERN_LENGTHS = [2, 4, 8, 12, 20, 40]


def generate_radio_log(rng, symbol_count=300, repeated_block=None):
    if symbol_count < 100:
        raise ValueError("Radio log must contain at least 100 symbols")

    if repeated_block:
        if not 1 <= len(repeated_block) <= 8:
            raise ValueError("Repeated block must have 1 to 8 symbols")

        repeats = (symbol_count + len(repeated_block) - 1) // len(repeated_block)
        text = (repeated_block * repeats)[:symbol_count]
    else:
        text = "".join(rng.choice(ALPHABET) for _ in range(symbol_count))

    # Each cell/part must contain no more than 10,000 symbols.
    return [
        {
            "part": index,
            "text": text[index:index + 10000],
        }
        for index in range(0, len(text), 10000)
    ]


def join_radio_log(parts):
    return "".join(part["text"] for part in sorted(parts, key=lambda x: x["part"]))


def count_overlapping(text, pattern):
    if not pattern:
        return 0

    count = 0
    start = 0

    while True:
        index = text.find(pattern, start)
        if index == -1:
            break
        count += 1
        start = index + 1

    return count


def generate_radio_patterns(rng, log_text):
    if len(log_text) < 100:
        raise ValueError("Radio log is too short")

    patterns = []

    # Four patterns are selected from the actual log.
    for length in PATTERN_LENGTHS[:4]:
        start = rng.randint(0, len(log_text) - length)
        pattern = log_text[start:start + length]
        patterns.append(pattern)

    # A pattern that does not occur.
    absent = None
    for _ in range(10000):
        candidate = "".join(
            rng.choice(ALPHABET)
            for _ in range(PATTERN_LENGTHS[4])
        )
        if count_overlapping(log_text, candidate) == 0:
            absent = candidate
            break

    if absent is None:
        # Guaranteed absent pattern by using a unique sentinel search.
        for char in ALPHABET:
            candidate = char * PATTERN_LENGTHS[4]
            if count_overlapping(log_text, candidate) == 0:
                absent = candidate
                break

    if absent is None:
        raise ValueError("Could not construct an absent radio pattern")

    patterns.append(absent)

    # Last pattern: length 40, taken from the log.
    start = rng.randint(0, len(log_text) - PATTERN_LENGTHS[5])
    patterns.append(log_text[start:start + PATTERN_LENGTHS[5]])

    return [
        {
            "pattern_no": index + 1,
            "pattern": pattern,
            "count": count_overlapping(log_text, pattern),
        }
        for index, pattern in enumerate(patterns)
    ]


def edit_distance(a, b):
    previous = list(range(len(b) + 1))

    for i, char_a in enumerate(a, start=1):
        current = [i]

        for j, char_b in enumerate(b, start=1):
            current.append(min(
                current[-1] + 1,
                previous[j] + 1,
                previous[j - 1] + (char_a != char_b),
            ))

        previous = current

    return previous[-1]


def generate_radio_reports(rng, report_length=20, edit_bound=None):
    if report_length < 2:
        raise ValueError("Report length must be at least 2")

    report_a = "".join(rng.choice(ALPHABET) for _ in range(report_length))
    report_b = list(report_a)

    # Apply one guaranteed edit.
    position = rng.randrange(report_length)
    replacement = rng.choice(ALPHABET.replace(report_a[position], ""))
    report_b[position] = replacement
    report_b = "".join(report_b)

    distance = edit_distance(report_a, report_b)

    if edit_bound is None:
        edit_bound = max(distance, 1)

    if edit_bound < distance or edit_bound > len(report_a) + len(report_b):
        raise ValueError("Invalid edit bound")

    return {
        "report_a": report_a,
        "report_b": report_b,
        "edit_bound": edit_bound,
    }

