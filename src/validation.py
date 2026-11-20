"""Input validation adapters for workbooks and the staff master release."""

from __future__ import annotations

import csv
import hashlib
import io
from pathlib import Path
from zipfile import ZipFile

from generator.export_excel import SHEETS
from validator.validate import validate_workbook


MASTER_PROVENANCE = ["group_no", "orig_case_id"]


def validate_master_release(path):
    """Check release checksums and exact CSV headers without unpacking it."""
    errors = []
    try:
        with ZipFile(path) as archive:
            if "CHECKSUMS.txt" not in archive.namelist():
                return ["master release has no CHECKSUMS.txt"]
            entries = [line.split() for line in archive.read("CHECKSUMS.txt").decode("utf-8").splitlines() if line.strip()]
            expected_files = {f"{name}.csv" for name in SHEETS}
            supplied_files = {name for _, name in entries}
            if supplied_files != expected_files:
                errors.append("CHECKSUMS.txt table set does not match the expected master schema")
            for expected_hash, name in entries:
                if name not in archive.namelist():
                    errors.append(f"missing archive member: {name}")
                    continue
                digest = hashlib.sha256()
                with archive.open(name) as member:  # stream: some tables are ~85 MB
                    for chunk in iter(lambda: member.read(1 << 20), b""):
                        digest.update(chunk)
                if digest.hexdigest() != expected_hash.lower():
                    errors.append(f"checksum mismatch: {name}")
                    continue
                table = Path(name).stem
                if table not in SHEETS:
                    errors.append(f"unexpected archive table: {name}")
                    continue
                with archive.open(name) as member:
                    headers = next(csv.reader(io.TextIOWrapper(member, encoding="utf-8")))
                if headers != list(SHEETS[table]) + MASTER_PROVENANCE:
                    errors.append(f"unexpected headers: {name}")
    except Exception as exc:
        errors.append(f"cannot read master release: {exc}")
    return errors


def validate_dataset(path):
    """Return validation errors without repairing the input."""
    path = Path(path)
    if path.suffix.lower() == ".zip":
        return {"master_release": validate_master_release(path)}
    return validate_workbook(path)


def require_valid_dataset(path):
    errors = validate_dataset(path)
    failures = [f"{group}: {message}" for group, messages in errors.items() for message in messages]
    if failures:
        raise ValueError("Dataset validation failed:\n" + "\n".join(failures))
    return True
