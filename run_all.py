"""One documented command that runs the whole project from the master dataset.

    python run_all.py [--dataset data/master_release_v1.zip] [--skip-experiments]

Steps (all deterministic; the group seed is 19 and every pool, sample and
synthetic graph is derived from it):
1. verify the release (20 SHA-256 checksums and exact CSV headers);
2. play the seven-day campaign on the seed-19 sample cases
   (results/campaign/);
3. run the module report on the same cases (results/module_report.ndjson,
   results/sample_outputs/);
4. run the Section 7.3 experiments (results/results.csv, fits.csv,
   comparison.md, plots/), unless --skip-experiments is given;
5. run the test suite.
"""

import argparse
import subprocess
import sys
from pathlib import Path

from src.campaign import DEFAULT_DATASET, campaign_case_ids, run_module_report, run_seven_day
from src.experiments import run_experiments
from src.validation import validate_master_release

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--skip-experiments", action="store_true")
    args = parser.parse_args()
    errors = validate_master_release(args.dataset)
    print("1. release check:", "PASSED" if not errors else errors)
    if errors:
        sys.exit(1)
    ids = campaign_case_ids(args.dataset)
    _, summary, _ = run_seven_day(args.dataset, ROOT / "results", ids)
    print("2. seven-day campaign:", ", ".join(summary["case_ids"]), "-> results/campaign/")
    _, report = run_module_report(args.dataset, ROOT / "results", case_ids=ids)
    print(f"3. module report: {report['case_count']} cases, {report['claim_mismatch_count']} claim mismatches")
    if not args.skip_experiments:
        rows, _ = run_experiments(args.dataset, ROOT / "results")
        print(f"4. experiments: {len(rows)} rows -> results/results.csv")
    code = subprocess.call([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=ROOT)
    print("5. tests:", "PASSED" if code == 0 else "FAILED")
    sys.exit(code)


if __name__ == "__main__":
    main()
