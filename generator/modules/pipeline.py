
def generate_pipeline_dimensions(rng, stages=5):
    if stages < 4:
        raise ValueError("At least 4 pipeline stages are required")

    return [
        {
            "idx": index,
            "dim": rng.randint(2, 100),
        }
        for index in range(stages + 1)
    ]


def validate_pipeline_dimensions(dimensions):
    if len(dimensions) < 5:
        return False

    if [x["idx"] for x in dimensions] != list(range(len(dimensions))):
        return False

    return all(2 <= x["dim"] <= 100 for x in dimensions)

