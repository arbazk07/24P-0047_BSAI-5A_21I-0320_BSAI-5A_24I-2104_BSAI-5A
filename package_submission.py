"""Build the shareable Phase 1 submission archive."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent
INCLUDE = ["README.md", "members.txt", "repository.txt", "requirements.txt", "validation_report.txt", "data", "generator", "validator", "tests", "reports"]
SKIP_PARTS = {"__pycache__", ".pytest_cache", ".git", ".venv"}


def build_archive():
    output = ROOT / "submission.zip"
    files = []
    for item in INCLUDE:
        path = ROOT / item
        if path.is_file():
            files.append(path)
        elif path.is_dir():
            files.extend(p for p in path.rglob("*") if p.is_file() and not any(part in SKIP_PARTS for part in p.parts))
    with ZipFile(output, "w", ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(set(files)):
            archive.write(path, path.relative_to(ROOT))
    return output


if __name__ == "__main__":
    print(build_archive())

