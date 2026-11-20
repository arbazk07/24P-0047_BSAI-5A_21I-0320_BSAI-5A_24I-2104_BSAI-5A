"""Build the Iteration 2 submission folder and ZIP (Section 10 layout).

Output, in a separate folder so no earlier archive is ever touched:

    final_submission/24P-0047_BSAI-5A_21I-0320_BSAI-5A_24I-2104_BSAI-5A/
    final_submission/24P-0047_BSAI-5A_21I-0320_BSAI-5A_24I-2104_BSAI-5A.zip

The ZIP and its top folder use the RollNoSection pattern of Section 10. The
official master release is copied byte-for-byte to
``data/master_release_v1.zip``. The project-root archives
(``LIFELINE_Phase2_Group19.zip``, ``submission.zip`` and the old roll-number
archive in the project root) are never read or written.

    python package_master_submission.py [--release data/master_release_v1.zip]
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

ROOT = Path(__file__).resolve().parent
NAME = "24P-0047_BSAI-5A_21I-0320_BSAI-5A_24I-2104_BSAI-5A"
OUTPUT_DIR = ROOT / "final_submission"
FILES = ["README.md", "prediction_log.md", "members.txt", "repository.txt", "requirements.txt",
         "run_all.py", "package_master_submission.py", "report.pdf"]
# generator/ and validator/ are imported by src/ (schema and Phase 1 validator).
DIRS = ["src", "tests", "results", "generator", "validator"]
EXTRA = {
    "data/cases.xlsx": "data/cases.xlsx",                      # Iteration 1 workbook
    "validation_report.txt": "data/validation_report.txt",    # Iteration 1 validator output
    "reports/approach.md": "data/approach.md",                # Iteration 1 approach note
    "reports/approach.pdf": "data/approach.pdf",
    "reports/proposal.pdf": "proposal/proposal.pdf",          # Iteration 1 proposal
    "reports/proposal.md": "proposal/proposal.md",
    "reports/report.md": "reports/report.md",                 # report source and build scripts
    "reports/build_report.py": "reports/build_report.py",
    "reports/make_screenshots.py": "reports/make_screenshots.py",
}
EXTRA_DIRS = {"reports/figures": "reports/figures"}
SKIP_PARTS = {"__pycache__", ".pytest_cache", ".git", ".venv"}
SKIP_SUFFIXES = {".pyc", ".pyo"}


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _wanted(path):
    return not (SKIP_PARTS & set(path.parts) or path.suffix in SKIP_SUFFIXES)


def _copy_tree(source, destination):
    for path in source.rglob("*"):
        if path.is_file() and _wanted(path.relative_to(source)):
            target = destination / path.relative_to(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)


def _master_dataset_md(release, copied):
    return f"""# Master dataset used

| Item | Value |
|---|---|
| Release (version) | `master_release_v1`, LIFELINE master dataset, release v1 (2026-11-12) |
| Source archive name | `{release.name}` |
| Copy in this submission | `data/master_release_v1.zip` (byte-for-byte copy) |
| SHA-256 of the archive | `{_sha256(copied)}` |
| Contents | 3,622 validated cases from 75 groups (S 1,429, M 1,461, L 440, X 292), 20 CSV tables |
| Checksum verification | PASSED: all 20 CSV SHA-256 hashes in the release's `CHECKSUMS.txt` match, and every CSV has the expected Phase 1 headers plus `group_no` and `orig_case_id` (`src/validation.py`). |

Cite this dataset as `master_release_v1`.

## Why the data stays a ZIP

The release is about 83 MB compressed and about 370 MB as CSV, and
`incidents.csv`, `windows.csv` and `roads.csv` each have more rows than
Excel's 1,048,576-row limit. The engine reads the CSV tables directly from
inside the ZIP and streams them one case at a time
(`src.data_loader.iter_master_cases`), so the release is never unpacked and
never held in memory as a whole. Keeping the original archive also keeps it
verifiable against its own `CHECKSUMS.txt`.

## Group 19 and the samples we use

Group 19 is not part of the release (there is no case `19-00`). Following
Section 4.3, our samples are the cases of each tier at positions
19 mod 7 = 5, 12, 19, ... in master order: tier S `1-05`, M `1-25`, L `1-45`,
X `2-47`, `4-46`, `6-49`, `8-48` (one of each trap: 46 dock-order, 47 best-looking crate,
48 shortest-looks-cheapest, 49 near-miss). Pools for the experiments
start at these sample cases.

## Iteration 1 files in this folder

`cases.xlsx` (our 50-case Group 19 workbook, seed 19), `validation_report.txt`
and the approach note. They document Iteration 1; the Phase 2 results use only
`master_release_v1`. The generator and validator are at the top level because
the Phase 2 code imports the schema and the Phase 1 validator from them.
"""


def build(release):
    sys.path.insert(0, str(ROOT))
    from src.validation import validate_master_release

    release = Path(release).resolve()
    errors = validate_master_release(release)
    if errors:
        raise SystemExit("Master release failed validation: " + "; ".join(errors))
    OUTPUT_DIR.mkdir(exist_ok=True)
    target = OUTPUT_DIR / NAME
    archive_path = OUTPUT_DIR / f"{NAME}.zip"
    assert target.parent == OUTPUT_DIR and archive_path.parent == OUTPUT_DIR
    if target.exists():
        shutil.rmtree(target)
    target.mkdir()
    for name in FILES:
        shutil.copy2(ROOT / name, target / name)
    for name in DIRS:
        _copy_tree(ROOT / name, target / name)
    for source, destination in EXTRA.items():
        (target / destination).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / source, target / destination)
    for source, destination in EXTRA_DIRS.items():
        _copy_tree(ROOT / source, target / destination)
    copied = target / "data" / "master_release_v1.zip"
    if release != copied.resolve():
        shutil.copy2(release, copied)
    if _sha256(copied) != _sha256(release):
        raise SystemExit("Copied master release does not match the source archive")
    (target / "data" / "MASTER_DATASET.md").write_text(_master_dataset_md(release, copied), encoding="utf-8")
    if archive_path.exists():
        archive_path.unlink()
    with ZipFile(archive_path, "w", ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(p for p in target.rglob("*") if p.is_file()):
            arcname = path.relative_to(OUTPUT_DIR).as_posix()
            archive.write(path, arcname, compress_type=ZIP_STORED if path == copied else ZIP_DEFLATED)
    return target, archive_path


def main():
    parser = argparse.ArgumentParser(description="Build the Section 10 submission folder and ZIP")
    parser.add_argument("--release", type=Path, default=ROOT / "data" / "master_release_v1.zip", help="official master release ZIP")
    args = parser.parse_args()
    target, archive_path = build(args.release)
    print(target)
    print(archive_path)


if __name__ == "__main__":
    main()
