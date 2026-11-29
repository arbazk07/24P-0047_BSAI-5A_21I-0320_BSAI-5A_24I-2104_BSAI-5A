from openpyxl import load_workbook
from pathlib import Path

from generator.case_builder import build_case
from generator.export_excel import SHEETS, export_cases


def test_export_has_exact_sheet_order_headers_and_tier_s_claims():
    cases = [build_case(i, 19) for i in range(20)]
    output = Path(__file__).resolve().parents[1] / "data" / "_test_cases.xlsx"
    try:
        export_cases(cases, output)
        workbook = load_workbook(output, data_only=False)
        assert workbook.sheetnames == list(SHEETS)
        for name, headers in SHEETS.items():
            assert [cell.value for cell in workbook[name][1]] == headers
            assert not any(cell.data_type == "f" for row in workbook[name].iter_rows() for cell in row)
        assert {row[0] for row in workbook["claims"].iter_rows(min_row=2, values_only=True)} == {f"19-{i:02d}" for i in range(20)}
    finally:
        output.unlink(missing_ok=True)

