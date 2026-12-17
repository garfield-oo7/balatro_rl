# Main clean-up, 17 Dec 2026: proposal (nothing removed yet)

The owner set this order on 17 Dec, about 20:20 SGT: the GitHub branch clean-up, then this `main` clean-up, then a
performance pass, then the No-AO baseline. The goal is a `main` that holds only what current and planned work needs,
or what keeps recorded results readable.

## Proposal (waits for the owner's approval of each path list)

| Step | What | List |
|---|---|---|
| 1a | Remove 172 files (71 scripts, 101 tests) of closed experiments | `remove-1a.txt` |
| 1b | Remove 12 files (4 scripts, 8 tests) with their 40 rows in `notes/decisions/data_csv_gz/reader_audit.tsv`. In the same commit, add the row for `scripts/branch_inventory.py`. Minimum test 6 already fails on `main` without that row. | `remove-1b.txt` |
| 1c | 60 tests of code that stays, retired by judgement. Recommended: defer to the second pass | `remove-1c.txt` |
| Text | Edits to AGENTS.md, README.md, `notes/campaign_protocol.md` and `notes/decisions/handoff.md` | `proposed_text/*.patch` |
| Branches | `main` becomes the only trunk. Merge `jackdaw-rust-upgrade`'s 7 record commits into `main`, push, check that `origin/main` contains them, tag `archive/jackdaw-rust-upgrade`, then retire the branch. In the same change, apply `proposed_text/branch_tools_after_topology.patch`. | |
| Later | Second pass after `a2-two-step-tarot` merges: 73 retired files that the v3 code still imports, plus 1c | `decisions.tsv` rows `second-pass` |

Before any removal, tag the `main` tip as `archive/main-pre-cleanup-2026-12-17`. Merge with a plain merge. Push only
when the owner says.

## Files

| File | What it is |
|---|---|
| `inventory.py` | Import and file-name graph of every script and test on `main` and `a2-two-step-tarot`, one file at a time (about 80 MB, 7 s). Writes `code_inventory.tsv`, `edges.tsv`, `area_inventory.tsv`. |
| `pool_result.json.gz` | The classification pool's raw output: five Opus 5.5 (high) classifiers and four refuters. The refuters overturned 19 of the 281 "retired" calls they checked. |
| `consolidate.py` | Merges the pool's classes and the refuters' verdicts into `decisions.tsv` and writes `remove-1{a,b,c}.txt`. It keeps a file when a kept file imports it, names it in code, or a CSV-gzip record lists it, or when a2's plans cite it (`PLANNED`). It repeats until the set stops changing. |
| `decisions.tsv` | One row per file or folder: proposal, class, refuter verdict, purpose, evidence, what holds it. |
| `review_brief.md` | The brief for the Gemini 4 Neon and GPT-6.3-Astra reviews (`notes/decisions/advisor/main_cleanup_review_*.md`). |
| `checks.md` | The checks run on the proposed trees, with their results. |
| `dry_run_pytest.txt` | An earlier dry run (1a and 1c as they stood then, 235 files). It is superseded by `checks.md`. |

The proposed commits are kept as local tags `proposal/main-cleanup-<sha>` until the clean-up lands: `11db0fa` (1a+1b),
`f721e53` (1a+1b+1c), and their merges with a2, `97f4f3f` and `cc0f466`.
