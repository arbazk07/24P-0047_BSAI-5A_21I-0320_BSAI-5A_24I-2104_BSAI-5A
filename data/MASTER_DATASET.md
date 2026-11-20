# Master dataset used

| Item | Value |
|---|---|
| Release (version) | `master_release_v1`, LIFELINE master dataset, release v1 (2026-11-12) |
| Source archive name | `master_release_v1.zip` |
| Copy in this submission | `data/master_release_v1.zip` (byte-for-byte copy) |
| SHA-256 of the archive | `5d514fd980f7c573c8d692b22196b209d8b4d3c685b59fe4f451ccd69aa85078` |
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
