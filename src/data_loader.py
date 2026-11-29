"""Read the Phase 1 workbook into plain case dictionaries."""

from pathlib import Path

from openpyxl import load_workbook

from generator.export_excel import SHEETS


def load_cases(path):
    path = Path(path)
    workbook = load_workbook(path, read_only=True, data_only=True)
    if workbook.sheetnames != list(SHEETS):
        raise ValueError("Workbook sheet names/order do not match the Phase 1 schema")
    tables = {}
    for name, headers in SHEETS.items():
        ws = workbook[name]
        actual = next(ws.iter_rows(min_row=1, max_row=1, values_only=True))
        if tuple(actual) != tuple(headers):
            raise ValueError(f"{name}: unexpected headers")
        tables[name] = [dict(zip(headers, row)) for row in ws.iter_rows(min_row=2, values_only=True) if any(v is not None for v in row)]
    cases = {row["case_id"]: {"case": row} for row in tables["cases"]}
    scalar_sheets = {"radio_reports"}
    for name, rows in tables.items():
        if name in ("cases", "claims"):
            continue
        for row in rows:
            cid = row["case_id"]
            if cid not in cases:
                raise ValueError(f"{name}: unknown case ID {cid!r}")
            key = name
            if name in scalar_sheets:
                cases[cid][key] = {k: v for k, v in row.items() if k != "case_id"}
            else:
                cases[cid].setdefault(key, []).append({k: v for k, v in row.items() if k != "case_id"})
    for row in tables["claims"]:
        cases[row["case_id"]]["claims"] = {k: v for k, v in row.items() if k != "case_id"}
    return [cases[cid] for cid in sorted(cases)]

