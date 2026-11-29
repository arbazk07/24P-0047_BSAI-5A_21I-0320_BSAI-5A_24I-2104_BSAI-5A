"""Build two valid and two deliberately corrupted workbook fixtures."""

from pathlib import Path
from shutil import copy2

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[2]
VALID = Path(__file__).resolve().parent / "valid_cases"
INVALID = Path(__file__).resolve().parent / "invalid_cases"


def build():
    source = ROOT / "data" / "cases.xlsx"
    VALID.mkdir(parents=True, exist_ok=True)
    INVALID.mkdir(parents=True, exist_ok=True)
    for name in ("valid_a.xlsx", "valid_b.xlsx"):
        copy2(source, VALID / name)
    for name, variant in (("invalid_a.xlsx", 0), ("invalid_b.xlsx", 1)):
        target = INVALID / name
        copy2(source, target)
        wb = load_workbook(target)
        # Five independent faults in each copy, across V1-V6.
        wb["cases"]["E2"] = 6 if variant == 0 else 5
        wb["crates"]["D2"] = 99 if variant == 0 else 0
        wb["crates"]["G3"] = wb["crates"]["G2"].value
        wb["roads"]["C2"] = 999999
        wb["waves"]["C2"] = 999999
        wb["radio_patterns"]["D2"] = -1
        row = 2
        while wb["safety_planted"].cell(row, 1).value == "19-00":
            wb["safety_planted"].cell(row, 3).value = 9
            row += 1
        wb.save(target)


if __name__ == "__main__":
    build()

