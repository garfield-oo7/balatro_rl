# Review brief: the `main` clean-up proposal (17 Dec 2026)

You are one of two independent reviewers (Gemini 4 Neon and GPT-6.3-Astra, effort high). The owner wants the whole
proposal checked before they see it. Report **blockers only**: a problem that would break current or planned work,
make a recorded result unreadable or untrustworthy, lose something that exists nowhere else, or cause a merge conflict
with the `a2-two-step-tarot` branch. Style and wording preferences are not blockers.

## What the owner asked for

`main` should hold only the code, tests and notes that the current and planned work needs, or that keep recorded
results readable. Retired work leaves the tree; it stays in git history and an `archive/main-pre-cleanup-2026-12-17` tag.

- Current work: v3 networks that make every decision themselves (`scripts/v3_train.py`, `v3_eval.py`, `v3_policy.py`,
  `v3_shapes.py`, `native_env.py`, `native_vec_env.py`, `train_ppo_baseline.py`).
- Planned work, on `a2-two-step-tarot` (pushed; merges into `main` later): jackdaw 1.3.0, the No-AO baseline, then
  Hand moves, Joker moves, Tarot targets and Play order (`notes/decisions/v3/two_step_tarot/build_plan.md` on a2).
- Retired: the Python engine (even as a cross-check), all scripted play (AO, lookahead, scripted shops, rules,
  teachers), the Linux box, and closed experiments (rounds 24-34, shop01-shop26, run04-run10, ft01, slot01, teacher01,
  gapw01, c3).
- Never touch: the 12 files in `scripts/public_view.py` `V2_SOURCES` and `native/` (model fingerprint), any file a2
  changes, `data/`, the lab notebook, the primer. `notes/minimum_tests.md` must keep passing.

## The proposal (all under `notes/decisions/disk/main_cleanup/`, branch `main-cleanup`)

- `README.md`: summary. `decisions.tsv`: one row per file or folder with its proposal and evidence.
- `remove-1a.txt` (172 files), `remove-1b.txt` (12 files, removed with their 40 rows in
  `notes/decisions/data_csv_gz/reader_audit.tsv`, plus one new row for `scripts/branch_inventory.py`),
  `remove-1c.txt` (60 tests of kept code; recommended to defer).
- `proposed_text/*.patch`: exact edits to AGENTS.md, README.md and `notes/campaign_protocol.md`.
- Tools: `inventory.py` (import graph), `consolidate.py` (verdicts and closure). Raw pool output: `pool_result.json.gz`.
- Built commits (objects in this repository, not on any branch):
  - `11db0fa02bfef0539c4bd4afd66468cf7c213019`: `main-cleanup` HEAD minus 1a and 1b, with the allowlist edits;
  - `f721e53fe13fed4e2f3bffd08f24cdb9f953c92f`: the same, also minus 1c;
  - `97f4f3f7ee46b35896184093cf4264dc1ebc7b14` and `cc0f46607daff3b6c1271b929c14295264fa3be8`: each merged with
    `a2-two-step-tarot` (`git merge-tree`: clean).
- Branch topology: `main` becomes the only trunk; `jackdaw-rust-upgrade`'s 7 record commits are merged into `main`,
  then the branch is tagged `archive/jackdaw-rust-upgrade` and deleted.

## Evidence so far

- Collected tests on `main`: 4,394 before; 1,237 with 1a+1b; 851 with 1a+1b+1c. On a2 merged: 5,090 → 1,926 (1a+1b),
  1,540 (all three). No new collection error (the one known error, `tests/test_native_W2.py`, exists before).
- An earlier dry run (1a+1c, 235 files) ran the full suite: 943 passed, 319 skipped, 14 failed; the same 14 fail on
  the untouched commit (`dry_run_pytest.txt`). A per-test comparison of all three batches is running.
- `public_view.digest()` unchanged; `scripts/build_results_page.py` output byte-identical; `gzip_data_csv.py audit`
  passes with the allowlist edits.

## Questions to check

1. Is any file in `remove-1a.txt` or `remove-1b.txt` still needed by current work, planned work on a2, a record
   reader, a minimum test, or a citation a reader would follow (README results table, lab notebook, data READMEs)?
   Look for dependencies an import graph misses: subprocess calls, file reads by path, globs, hash lists, pytest
   collection, `importlib`, launch scripts under `/Users/garfield007/personal_projects/balatro_rl/jobs/v3a2/`.
2. Do the text patches state anything false, contradict an owner decision in `notes/decisions/v3/decisions.md` (read
   it on a2: `git show a2-two-step-tarot:notes/decisions/v3/decisions.md`), or conflict with a2's versions of the same
   files?
3. Is the decision to keep everything in `data/`, `notes/`, `logs/` and `site/` right, or is something there actively
   misleading for a newcomer?
4. Is the branch topology proposal safe (nothing on `jackdaw-rust-upgrade` lost; the home checkout at
   `/Users/garfield007/personal_projects/balatro_rl` is on that branch today)?

## Limits

- Read-only. Write only your own review file: `notes/decisions/advisor/main_cleanup_review_<neon|astra>.md`. No other
  edits, no commits, no `git checkout`, `git stash`, `git worktree`, branch or tag commands that change anything.
- Memory: the Mac also runs test suites right now. Use at most 2 cores. Never read every branch's files at once and
  never `git grep` across all refs; one ref at a time (`git grep <pattern> a2-two-step-tarot -- <paths>`) is fine.
- No training, evaluation, smoke runs or full test runs. Running one or two named test files is fine.
- Output: blockers first (each with file:line evidence and a concrete fix), then "checked and fine" in a few lines.
