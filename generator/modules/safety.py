
import math


def generate_safety(rng, variable_count=8):
    if variable_count < 3:
        raise ValueError("At least 3 safety variables are required")

    planted = {
        switch: rng.randint(0, 1)
        for switch in range(1, variable_count + 1)
    }

    minimum_rules = math.ceil(2.5 * variable_count)
    maximum_rules = 6 * variable_count
    rule_count = rng.randint(minimum_rules, maximum_rules)

    rules = []

    for rule_no in range(1, rule_count + 1):
        switches = rng.sample(
            range(1, variable_count + 1),
            3,
        )

        literals = []

        for switch in switches:
            literals.append(
                switch if planted[switch] == 1 else -switch
            )

        rules.append({
            "rule_no": rule_no,
            "lit_1": literals[0],
            "lit_2": literals[1],
            "lit_3": literals[2],
        })

    planted_rows = [
        {"switch": switch, "value": value}
        for switch, value in sorted(planted.items())
    ]

    return rules, planted_rows


def literal_is_true(literal, assignment):
    switch = abs(literal)
    value = assignment[switch]

    return value == 1 if literal > 0 else value == 0


def validate_safety(rules, planted_rows, variable_count):
    assignment = {
        x["switch"]: x["value"]
        for x in planted_rows
    }

    if set(assignment) != set(range(1, variable_count + 1)):
        return False

    if any(value not in (0, 1) for value in assignment.values()):
        return False

    if not math.ceil(2.5 * variable_count) <= len(rules) <= 6 * variable_count:
        return False

    for rule in rules:
        literals = [
            rule["lit_1"],
            rule["lit_2"],
            rule["lit_3"],
        ]

        switches = [abs(x) for x in literals]

        if len(set(switches)) != 3:
            return False

        if any(not 1 <= x <= variable_count for x in switches):
            return False

        if not any(literal_is_true(x, assignment) for x in literals):
            return False

    return True

