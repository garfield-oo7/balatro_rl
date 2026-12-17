# Main clean-up, 17 Dec 2026: done (landed on `main` 18 Dec 2026, about 00:05 SGT)

The owner set this order on 17 Dec, about 20:20 SGT: the GitHub branch clean-up, then this `main` clean-up, then a
performance pass, then the No-AO baseline. The goal is a `main` that holds only what current and planned work needs,
or what keeps recorded results readable.

## Result

The owner approved every recommendation on 17 Dec at about 23:40 SGT ("yes I agree with all your recommendation go
ahead"). What landed on `main` (merge `22a97ba1`, pushed):
- Batches 1a (172 files) and 1b (12 files, 40 allowlist rows), the allowlist fix for `scripts/branch_inventory.py`,
  the five text patches and the removal of `requirements.txt`: 185 files removed in all.
- `jackdaw-rust-upgrade` (b751e99e) merged; the branch is deleted on GitHub and locally, and kept as the pushed
  annotated tag `archive/jackdaw-rust-upgrade`. The tree before the clean-up is the pushed tag
  `archive/main-pre-cleanup-2026-12-17` (2bd9b28b). The home checkout is on `main` and tracks `origin/main`.
- The branch tools now treat `main` as the only durable branch.
- Not done, as decided: batch 1c and the second pass (after a2 merges; the AO and scripted-shop cut, decided on a2 at
  23:40), and the stale worktree `wt-a2` (after a2 merges). `site/project_overview.html` and
  `site/step1_simulator.html` stay.

Checks after each batch and the history rewrite that removed an environment dump from the test logs before the push:
`checks.md`. Reviews of the applied work: `notes/decisions/advisor/main_cleanup_applied_{neon,astra}.md` (Neon PASS;
Astra two blockers, both fixed, then PASS in `main_cleanup_applied_recheck_astra.md`). The local `proposal/` tags stay
local; two of them are the only refs to their test merges.

## Proposal (as approved)

| Step | What | List |
|---|---|---|
| 1a | Remove 172 files (71 scripts, 101 tests) of closed experiments | `remove-1a.txt` |
| Fix | Add the `reader_audit.tsv` row for `scripts/branch_inventory.py`. Minimum test 6 already fails on `main` without it; needed whatever else is approved | |
| 1b | Remove 12 files (4 scripts, 8 tests) with their 40 rows in `notes/decisions/data_csv_gz/reader_audit.tsv`. Independent of 1a: with 1b kept, the closure gives the same 1a list | `remove-1b.txt` |
| 1c | 60 tests of code that stays, retired by judgement. Recommended: defer to the second pass | `remove-1c.txt` |
| Text | Edits to AGENTS.md, README.md, `notes/campaign_protocol.md`, `notes/decisions/handoff.md` and `site/index.html`; remove `requirements.txt` (retired Python-engine pins; only the README section being replaced cites it) | `proposed_text/*.patch`, `proposed_text/remove_with_text.txt` |
| Branches | `main` becomes the only trunk (needs the owner's word to push). Sequence below. | |
| Later | Second pass after `a2-two-step-tarot` merges: 73 retired files that the v3 code still imports, plus 1c | `decisions.tsv` rows `second-pass` |

Branch sequence, in order: (1) plain-merge `jackdaw-rust-upgrade` (b751e99e) into `main` and push; (2) check that
`origin/main` contains b751e99e; (3) create and push the annotated tag `archive/jackdaw-rust-upgrade` on b751e99e and
check that the remote tag peels to it; (4) check that the home checkout `~/personal_projects/balatro_rl` is clean and
idle (`git status`, `lsof +D`), switch it to `main` and fast-forward it; (5) apply
`proposed_text/branch_tools_after_topology.patch` and commit it on `main`; (6) delete the remote branch with
`git push --force-with-lease=jackdaw-rust-upgrade:b751e99e origin :jackdaw-rust-upgrade`, then the local branch with
`git branch -d`.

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
