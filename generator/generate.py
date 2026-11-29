"""Generate the reproducible LIFELINE workbook."""

from pathlib import Path

from generator.case_builder import build_case
from generator.config import GROUP_NUMBER
from generator.export_excel import export_cases
from generator.global_checks import check_global_variety


def generate(output_path=None):
    cases = [build_case(case_no, GROUP_NUMBER) for case_no in range(50)]
    errors = check_global_variety(cases)
    if errors:
        raise ValueError("Generated cases failed global checks:\n" + "\n".join(errors))
    destination = Path(output_path) if output_path else Path(__file__).resolve().parents[1] / "data" / "cases.xlsx"
    export_cases(cases, destination)
    return destination


if __name__ == "__main__":
    print(f"Generated {generate()}")

