FAIL — 1 blocker

Deletion commit review (read-only, blockers only) of branch `ao-cut` at `03e14710` (`git diff 3f848fba..03e14710`, plus files added since `047efb36`).

## Blockers

### 1. Standing minimum test #6 (`tests/test_data_csv_gz.py`) fails on `03e14710` (45 unaudited lines)

- **Observed failure:**
  - `.venvs/py-j130/bin/python -m pytest -q tests/test_data_csv_gz.py` -> `1 failed, 31 passed` (`FAILED tests/test_data_csv_gz.py::test_repo_has_no_unaudited_stream_csv_lines`, lines 275–281).
  - `.venvs/py-j130/bin/python scripts/gzip_data_csv.py audit` -> exits `1` (`audit: 45 unaudited lines`).
- **Cause:** `scripts/gzip_data_csv.py:217,241-243,254-272` scans all git-tracked `.py`, `.sh`, and `.patch` files under `scripts/`, `tests/`, `notes/`, and `logs/` (excluding `GUARD_FILES` and blob-pinned entries in `notes/decisions/data_csv_gz/frozen.tsv`). After `047efb36`, commits `58b3d467`, `4cef3183`, and `a54eb2d5` tracked two deletion-rehearsal files under `notes/decisions/v3/ao_cut/deletion/`:
  - `notes/decisions/v3/ao_cut/deletion/edit_subcommands.py:73` (1 unaudited line quoting `<agent>+shopAF/runs.csv`),
  - `notes/decisions/v3/ao_cut/deletion/kept_edits.patch` (44 unaudited lines, e.g. lines 28, 44–47, …, 764–772, from the diff hunks of `README.md`, `reader_audit.tsv`, `shop06_check.py`, and `test_data_csv_gz.py`).
- **Why the rehearsal missed it:** The rehearsal ran on a scratch copy of `047efb36` before those two files were tracked in `git ls-files`, so `test_repo_has_no_unaudited_stream_csv_lines` was absent from `deletion/rehearsal_failures.txt` and `deletion/branch_failures.txt`.
- **Impact:** `tests/test_data_csv_gz.py` is minimum test #6 (`notes/minimum_tests.md:21-24`, `AGENTS.md` "Per-game CSVs gzipped") and `notes/decisions/v3/ao_cut/design.md:131` requires "nothing kept may newly fail". Merging `03e14710` as-is leaves that standing gate red before and after every panel record, masking real CSV-guard bypasses behind 45 failures.
- **Fix:** Add `notes/decisions/v3/ao_cut/deletion/edit_subcommands.py` and `notes/decisions/v3/ao_cut/deletion/kept_edits.patch` (with their git blob IDs) to `notes/decisions/data_csv_gz/frozen.tsv`, matching the existing precedent for `notes/decisions/disk/scratch_edits/shop14_work_build/changes.patch` (`notes/decisions/data_csv_gz/frozen.tsv:4`), and re-verify `pytest -q tests/test_data_csv_gz.py` (`32 passed`) and `scripts/gzip_data_csv.py audit` (exit 0).

---

## Other checks (no blockers found)

1. **`scripts/train_ppo_baseline.py` (No-AO recipe, resume, and retired flags/manifests)**
   - `diff` of `notes/decisions/v3/noao_baseline/env.sh:39-48` (`recipe_args 1`) against `tests/test_v3_trainer.py`'s `NO_AO` (without `--stop-at 07:40`, plus `--keep-ckpt-at 15000000`) passed with no diff.
   - `vars(build_parser().parse_args(NO_AO))` (54 keys) is identical between `3f848fba` and `03e14710`.
   - `RETIRED_TEACHER` (`train_ppo_baseline.py:523`), `RETIRED_MANIFEST_KEYS` (`train_ppo_baseline.py:793`), the post-`check_v3_args` flag refusal (`train_ppo_baseline.py:720-727`), and the `--resume` retired-manifest check (`train_ppo_baseline.py:965-970`) refuse all retired shop-era flags and manifest keys without affecting No-AO v3 runs or resumes.
   - `tests/test_v3_trainer.py -k "recipe_command_lines or no_ao or shop_era"` passed (`10 passed`); `tests/test_v3_trainer.py -k "not emulated"` (including real 768-step stop-and-resume N4 checks), `tests/test_jackdaw_pin.py`, `tests/test_ao_rule.py`, and `tests/test_v3_play.py` passed (`77 passed, 3 skipped, 2 deselected`).
   - `public_view.digest()` is `ba50e1b769a765ba650aa894289d0a41ed4853210969e2133f03d46a11f625cd`; `native/`, `data/`, `native_eval.py`, `joker_order_check.py`, and all 12 `public_view.V2_SOURCES` files are untouched in `03e14710`.

2. **`tests/test_v3_trainer.py:677-685` (`test_the_shop_era_flags_are_refused`)**
   - Covers all 7 retired flag groups (`--shop C`, `--shop-pool`, `--spectral-nudge`, `--pack-rules`, `--am-rule`, `--teacher-labels`, `--shop-teacher`/`--shop-teacher-lineage`) and passes.

3. **30 retired test functions in 11 kept test files**
   - Audited all 30 removed functions across `test_data_csv_gz.py` (1), `test_disk_retention.py` (1), `test_rs_first_campaign.py` (1), `test_rs_scripts.py` (2), `test_shop01b.py` (1), `test_shop09_transitions.py` (1), `test_shop09_versioning.py` (5), `test_shop10_registry.py` (4), `test_shop19.py` (12), `test_shop_head.py` (1), and `test_upgrade_tooling.py` (1). Every removed test exercised a deleted module or closed shop-era policy/lane; none guarded live v3 / No-AO code.
   - Kept tests in `test_disk_retention.py`, `test_shop09_transitions.py`, `test_shop19.py`, `test_upgrade_tooling.py`, `test_shop01b.py`, and `test_shop_head.py` passed (`54 passed, 2 skipped`).

4. **`scripts/gzip_data_csv.py check` and `tests/test_data_csv_gz.py` guard logic**
   - `scripts/gzip_data_csv.py check` exited 0 (`check: every shop_baseline CSV is gzipped, no pairs, no temp files`).
   - `test_guard_stream_list_covers_every_recorded_stream` (`tests/test_data_csv_gz.py:308-312`) and `test_allowlist_has_no_stale_rows` (`tests/test_data_csv_gz.py:315-317`) pass. Only `test_repo_has_no_unaudited_stream_csv_lines` fails (Blocker #1 above).

5. **`scripts/round28_record.py` and `scripts/shop06_check.py` remaining subcommands**
   - `scripts/round28_record.py check` exited 0 (`388 pairs`, `check: PASS`, all recomputed numbers match `stage1_readout.json` to `1e-9`).
   - `scripts/shop06_check.py` `gates` and `readout` verified cleanly (`--help`, `labels()` parsing 35 `XMULT` and 2 `COPY` keys from `notes/decisions/rust_port/shop06/facts/board_facts.py`, and synthetic `gates()` / `readout()` execution).

6. **Deleted-path references in kept code**
   - Verified the 154 deleted paths in `03e14710` match `notes/decisions/v3/ao_cut/deletion/paths.txt` exactly.
   - Transitive AST import check across `train_ppo_baseline.py`, `v3_train.py`, `v3_eval.py`, `v3_play.py`, `v3_policy.py`, `v31_policy.py`, `ao_check.py`, `finalize_panel.py`, `panel_valid.py`, `arm_records.py`, `round28_record.py`, `shop06_check.py`, `gzip_data_csv.py`, and all scripts under `notes/decisions/v3/noao_baseline/` and `notes/decisions/v3/ablation_a/`: zero imports or invocations of deleted paths.
   - `tests/test_v3_eval.py`, `tests/test_v3_integration.py`, and `tests/test_v3_reward.py` passed (`91 passed`).
   - Non-blocking note: `scripts/diagnose_hand_play.py:95` retains a lazy `from baselines import ScriptedPlayer` under `--player` (deliberately left untouched for `test_pure_score.py` per `design.md:191`; unused by v3 training/eval), and the kept historical `scripts/shop*_lanes.sh` scripts retain calls to deleted shop-era scripts (`design.md:192-193`).
