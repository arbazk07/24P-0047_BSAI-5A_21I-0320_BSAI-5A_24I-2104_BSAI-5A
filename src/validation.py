"""Phase 2 input validation adapter."""

from pathlib import Path

from validator.validate import validate_workbook


def validate_dataset(path):
    """Return every Phase 1 validation error without repairing the input."""
    errors = validate_workbook(Path(path))
    return errors


def require_valid_dataset(path):
    errors = validate_dataset(path)
    failures = [f"{group}: {message}" for group, messages in errors.items() for message in messages]
    if failures:
        raise ValueError("Dataset validation failed:\n" + "\n".join(failures))
    return True

