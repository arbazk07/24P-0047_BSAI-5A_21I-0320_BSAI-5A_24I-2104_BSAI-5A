
from generator.case_builder import build_case
from generator.global_checks import check_global_variety


def test_case_builder_creates_case():
    case = build_case(0, 19)

    assert case["cases"]["case_id"] == "19-00"
    assert case["cases"]["scenario"] == 1
    assert len(case["crates"]) >= 8
    assert len(case["locations"]) >= 6
    assert len(case["roads"]) >= len(case["locations"]) - 1


def test_case_builder_is_reproducible():
    first = build_case(0, 19)
    second = build_case(0, 19)

    assert first == second


def test_scenario_five_has_path_graph():
    case = build_case(4, 19)

    assert len(case["roads"]) == len(case["locations"]) - 1
    assert case["cases"]["scenario"] == 5


def test_trap_46_has_monotonic_fields():
    case = build_case(46, 19)
    crates = sorted(case["crates"], key=lambda x: x["crate_id"])

    assert all(
        crates[i]["value"] <= crates[i + 1]["value"]
        for i in range(len(crates) - 1)
    )

    assert all(
        crates[i]["expiry"] <= crates[i + 1]["expiry"]
        for i in range(len(crates) - 1)
    )

    assert all(
        crates[i]["serial"] <= crates[i + 1]["serial"]
        for i in range(len(crates) - 1)
    )


def test_trap_49_has_repeated_log():
    case = build_case(49, 19)
    text = "".join(x["text"] for x in case["radio_log"])

    assert len(text) >= 50000
    assert set(text) == {"A"}

