
import hashlib
import random


def get_case_id(group_seed, case_no):
    """Return a case ID such as 19-00."""
    return f"{group_seed}-{case_no:02d}"


def get_tier(case_no):
    """Return the tier assigned to a case number."""
    if not 0 <= case_no <= 49:
        raise ValueError("Case number must be between 0 and 49")

    if case_no <= 19:
        return "S"
    elif case_no <= 39:
        return "M"
    elif case_no <= 45:
        return "L"
    else:
        return "X"


def get_scenario(case_no):
    """Return the scenario number from 1 to 6."""
    if not 0 <= case_no <= 49:
        raise ValueError("Case number must be between 0 and 49")

    return (case_no % 6) + 1


def make_rng(group_seed, case_no, module_name):
    """
    Create a reproducible random generator.

    Each case and module receives its own random sequence.
    """
    seed_text = f"{group_seed}:{case_no}:{module_name}"

    digest = hashlib.sha256(
        seed_text.encode("utf-8")
    ).hexdigest()

    numeric_seed = int(digest, 16)

    return random.Random(numeric_seed)

