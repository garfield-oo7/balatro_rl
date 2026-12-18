# AO cut: response to the deletion reviews (18 Dec 2026, SGT)

Reviews of commit 03e14710 (the owner-approved deletion of 154 paths and the 20 kept-file edits, diff against 3f848fba):
GPT-6.3-Astra (high) `ao_cut_deletion_astra.md`, PASS with one noted red gate; Gemini 4 Neon `ao_cut_deletion_neon.md`,
FAIL with one blocker. Both describe the same finding.

## The finding: the CSV reader audit failed (verified, fixed)

- Claim: `tests/test_data_csv_gz.py::test_repo_has_no_unaudited_stream_csv_lines` (minimum test 6) fails with 45
  unaudited lines, 44 in `notes/decisions/v3/ao_cut/deletion/kept_edits.patch` and 1 in
  `deletion/edit_subcommands.py`.
- Verified: the full suite at 03e14710 shows that failure, and `gzip_data_csv.audit()` lists exactly those 45 lines
  (`scan_files` reads every tracked `.py`, `.sh` and `.patch` under `notes/`).
- Why the rehearsal missed it: the rehearsal copy was made from 65d88c33, before these two record files were committed
  (58b3d467, 4cef3183, a54eb2d5). The fault is in the method. A rehearsal must run on the commit it stands in for,
  notes included.
- Fix (a5adcef5): pin both files by git blob id in `notes/decisions/data_csv_gz/frozen.tsv`.
  - This is Neon's proposed fix, and it follows the precedent of `notes/decisions/disk/scratch_edits/.../changes.patch`.
  - Allowlist rows were not an option: some patch lines contain tabs, and `reader_audit.tsv` is tab-separated.
  - The README's "Frozen scripts" item names the two new pins.
- Result: `tests/test_data_csv_gz.py`: 32 passed. `gzip_data_csv.py audit`: 0 unaudited lines. `check` passes.

No second review round. The fix adds two rows to a list and does not touch code.

## Other review claims (checked)

- Both reviews confirm that No-AO training is unchanged.
  - Neon compared `vars(parse_args(NO_AO))` across 3f848fba and 03e14710: 54 identical keys.
  - Astra compared the fresh and resume arguments for the three copies and the smoke.
  - The prelaunch recipe line and the NO_AO tests pass at a5adcef5 (`notes/decisions/v3/ao_cut/proof/final_checks.txt`).
- The remaining references to deleted scripts are expected and need no action.
  - `diagnose_hand_play.py:95`: its `--player` option still imports `baselines`. The owner chose to keep this file
    unchanged (question 4).
  - The 12 old `shop*_lanes.sh` scripts: these were left alone on purpose (design.md 5.1).
  - Neither is on the training, evaluation or finalisation path.
