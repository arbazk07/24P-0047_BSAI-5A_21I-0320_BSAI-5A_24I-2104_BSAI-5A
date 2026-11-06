# LIFELINE Phase 1

Reproducible synthetic relief-planning dataset, Excel export, workbook validator and Phase 1 reports for group 19 (BSAI-5A).

## Requirements

Python 3.10+ and the packages in `requirements.txt`. On Windows, use the project virtual environment when present:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Generate and validate

```powershell
python -m generator.generate
python -m validator.validate
```

Generation uses group seed 19 and writes `data/cases.xlsx`. Validation is read-only and writes `validation_report.txt`; it returns a nonzero exit code if any validation group fails. The workbook contains the required 20 sheets in the specified order. Tier S claims use exact dynamic programming/search on the small instances.

## Tests and fixtures

```powershell
python -m pytest -v
```

`validator/tests/valid_cases` contains valid workbook fixtures and `validator/tests/invalid_cases` contains deliberately corrupted copies. Rebuild them after regenerating the workbook with:

```powershell
python validator/tests/build_fixtures.py
```

## Reports and submission

The source reports are `reports/approach.md` and `reports/proposal.md`; their two-page PDFs are also included. Run `python reports/render_reports.py` to regenerate the PDFs. `submission.zip` packages the project source, dataset, validation output, team roster and reports while excluding Git metadata and the virtual environment.

Phase 1 produces the dataset and planted feasibility evidence. It does not implement the operational algorithms proposed for Phase 2.
