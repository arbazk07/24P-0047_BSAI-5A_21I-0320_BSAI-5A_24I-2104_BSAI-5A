"""Build the Phase 2 submission archive without altering earlier archives."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "LIFELINE_Phase2_Group19.zip"
INCLUDE = [
    "README.md", "prediction_log.md", "members.txt", "repository.txt", "requirements.txt",
    "validation_report.txt", "data", "generator", "validator", "src", "tests", "results", "reports",
    "package_phase2.py",
]
SKIP = {"__pycache__", ".pytest_cache", ".git", ".venv"}


def build_archive():
    files = []
    for item in INCLUDE:
        source = ROOT / item
        if source.is_file():
            files.append(source)
        elif source.is_dir():
            files.extend(path for path in source.rglob("*") if path.is_file() and not any(part in SKIP for part in path.parts))
    with ZipFile(OUTPUT, "w", ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(set(files)):
            archive.write(path, path.relative_to(ROOT))
    return OUTPUT


if __name__ == "__main__":
    print(build_archive())

