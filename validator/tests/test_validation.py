from pathlib import Path

from validator.validate import validate_workbook


ROOT = Path(__file__).resolve().parents[2]


def test_valid_workbook_fixtures_pass():
    for path in (ROOT / "validator/tests/valid_cases").glob("*.xlsx"):
        assert not any(validate_workbook(path).values())


def test_corrupted_fixtures_are_rejected_by_multiple_groups():
    for path in (ROOT / "validator/tests/invalid_cases").glob("*.xlsx"):
        failed = [name for name, messages in validate_workbook(path).items() if messages]
        assert len(failed) >= 5

