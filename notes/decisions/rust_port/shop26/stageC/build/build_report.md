# shop26 Stage C build report (25 Nov 2026, about 05:35 SGT)

Build of the frozen plan `shop26/stageC_prereg.md` (v3, sha256 d2e8fd03...) with `stageC/freeze_receipt.md`, by the
build thread (Opus 5.5 high, poteto-mode; workers Opus 5.5 high in their own worktrees). The runs go to a run thread.

## Heads and pins

| What | Value |
|---|---|
| Code head (frozen for the runs) | `7cbf560a9` on `shop26-stageC-build`. Later commits are notes only: `git diff 7cbf560a9 HEAD -- scripts native tests` is empty |
| Stage C native module (Mac) | `_native*.so` sha256 7c3228bbe1750bee4caf035c2c6efccb1cda10615af218bd5186b493b243ccae (`MODULE_SHA256` for the lanes), built from native tree 47a5bafd at 31ae81474, installed in `jobs/shop26c/module/venv` |
| Base module (native at 948b553ba) | 92012fb36810f290dfd3073b7e80d14320769962f7bbd218649753fd5143abe2 |
| obs v2 digest | c700a58e56d1d9420650a4a437edf54a75a7f05ab9ba25c00f47b800b051a342 (was 7d6e2895; `public_view.digest()` hashes `native/crates/balatro_native/src/*.rs`) |
| jackdaw | crate cb107f4; wheel `jackdaw-0.2.3+scoreapi.597d581` (macOS arm64) |
| Parents | shop13c_s1/s2/s3 `final.zip` 164f0d2c / e0a25f7e / 68de30e4 (match the pins) |

## What was built (item to file)

1. Native `step_one_scripted(i, a, sort_id)`: SwapJokersLeft by sort id, base table, Shop phase only, fail-closed;
   no reward, no episode end, cap +1 (reset restores it). `native/crates/balatro_native/src/{native.rs,obscompat.rs,py_vec.rs}`,
   `scripts/native_vec_env.py`. Idle mask, the shop-swap flag and the 62 columns unchanged (T1-T3, T7).
2. `scripts/joker_order_layer.py` (modes `ao1`, `record`): one AO1 attempt per sampled NextRound in Antes 1-8, swaps
   through `step_one_scripted`, NextRound re-resolved in the final table; PPO stores the sampled action.
   `scripts/joker_order_rule.py` gains `ANTES_AO1`, `decide()` and `sid_moves()`; legacy AO output byte-identical.
3. The OT teacher: `scripts/shop26_bank.py` (listing 27c9887a, fit 1e30f81c, probe 9d7c85f1, re-derived byte for
   byte; floors), `scripts/shop_teacher.py`, trainer flags `--shop-teacher OUT_ROOT --shop-teacher-lineage sK`
   (masked CE, coefficient 1.0, updates 1-195, at least half Blueprint rows with Blueprint sale and buy rows in every
   batch).
4. The recorder and opportunity trace (prereg 5.1, 5.3): `scripts/shop26_stage_c.py`.
5. The probe tool: `scripts/shop26_probe.py` (check, probe, took, stayed; saved-state check first).
6. Arms `AO1C` (recorder) and `AO1SC` (parent scan), both `ao=True` with `ao_antes` = Antes 1-8, in
   `scripts/rust_scripted_shop.py`. The Stage C route in `scripts/rust_shop_panel.py` (`--stage-c-manifest`) is checked before the
   generic `--deal-list` path; Stage B's fences and pins unchanged. Lanes: `scripts/shop26c_mac_lanes.sh` (C1 P, O, OT;
   C2-O and C2 seed slots behind their family receipts). Rows in `scripts/reevaluate.py`.
7. Tests: `tests/test_shop26c_{native,teacher,eval,t8,lanes,launch,admission,close,c2,probe_beside}.py`, fixtures
   under `tests/fixtures/shop26c/`, `golden_w1.py` (T6), `tests/closed_round_digest.py`.

## Reviews

Fresh Sol (gpt-6.2-sol, high) code reviews r1 (5 blocking), r2 (5), r3 (6): `advisor/shop26_stageC_code_review_sol_r{1,2,3}.md`.
All fixed (381ec0638, 797b57e4c, 69b346c7d and 31ae81474). After r3 the route in `review_route.md` applied: named
regression tests for each r3 finding (red before the fix), no fourth round. Digest-test choice: Sol quick check
`advisor/shop26_stageC_digest_tests_sol.md` (DISAGREE with a looser version; its narrower option B was built).

## Acceptance checks

- **Linux:** at 69b346c7d, 413 tests passed: the Stage C suite, `test_ao_rule` and the shared tests it touches. The
  closed-round tests passed too (4 tests, bf08c57d2). Since then, only the T8 test and its golden have changed (both
  commits below; T8 at head equals the 948b553ba golden on Linux).
- **Mac clean-clone tests** (job copy `jobs/shop26c/build` at 31ae81474, `.venvs/py-rust023` + the Stage C module):
  785 passed, 4 failed, 28 skipped (`jobs/shop26c/module/tests.log`).
  - T8 identity failed because the identity carries the machine's jackdaw wheel and Python/torch build tags. It was
    fixed (deviation 1) and re-run on the Mac at 7cbf560a9: 2 passed.
  - The other three failures are the known Mac-only, pre-existing failures:
    - `test_round29::test_checker_reference_worlds_and_lists`: Linux archive layout.
    - `test_round30::test_real_games_pass_every_unstubbed_checker_gate`: the test passes `platform = "linux"`.
    - `test_round30::test_cli_smoke_launch_writes_the_manifest_the_checker_accepts`: `'mac' == 'linux'`.
  - The skip lines for `../../../tests/...` come from `__pycache__` files the job copy cloned from the home checkout.
    The source is unchanged, so this is cosmetic.
- **T6 golden** (`mac_build.sh`): base module and Stage C module each imported from their own folder, each asserted by
  path and sha256. 1,509 records each, sha256 2c085ca3... for both, the same file as Linux's: GOLDEN IDENTICAL.

## Smokes at the final code (Mac, on AC, job copy at 7cbf560a9)

| Smoke | When (SGT) | Result |
|---|---|---|
| OT lane `shop26cot 1`, 50k steps, alone | 05:23-05:24 | Gates pass (untrunk, health; S1-S3 readouts). Deals 81-85, prefix TRAIN81x: match. Completion record written; 901 steps/s including training. Provenance: module 7c3228bb, obs v2, digest c700a58e, git 7cbf560a9. Teacher: 276 labels of s1, every batch 256 rows with 129 Blueprint (58 sale, 71 buy). CE 3.36 then 3.19 at updates 19-20. AO1 fired on every sampled exit (`jl/firings` = `jl/exits` = 13.4 per episode). |
| P lane `shop26cp 1` and O lane `shop26co 1`, 50k each, side by side | 05:27-05:29 | Both pass gates, deals and completion record. 765 and 763 steps/s. P (record mode): 0 firings, 0 changes; O: ao1. |
| Fixture evaluation, parents x {AO1C, AO1SC}, deals 989000/989007/989008 (manifest 472c5432) | 05:23 | 18 games, 0 masked actions, 0 dead ends; `ao_check` PASS (17 reorder events per arm, including Antes 1 and 2); AO1SC side streams written. |
| Fixture evaluation of the three smoke finals (`shop26c{p,o,ot}_s1+ov2`) x AO1C (manifest ceaa2079) | 05:30 | 9 games, 0 masked, 0 dead ends; `ao_check` PASS. A copy trained at digest c700a58e loads and plays. |
| Probe tool `probe --model` on the OT smoke final, lineage s1 | 05:28 | Saved-state check passed, bound to update 20 (final); every probe class read out (8 s). |

The steps/s figures come from short runs and include start-up. Production waves run three lanes side by side, so
use the 763-765 figure from the paired run as the nearer guide, not 901.

## Deviations (logged)

1. **T8 identity projection.** T8 compares legacy arms' panel identities with a golden written at 948b553ba. The
   comparison now leaves out:
   - `s26.code`: the code sha256s Stage C edits by design;
   - `obs.v2_digest`: it moves with `native/`;
   - `engine`: the installed jackdaw wheel;
   - `s26.deps`: Python and torch build tags.

   The last two differ between the Linux box and the Mac. That matches how Sol r3 F4's close compares identities.
   Firings and game traces are still compared byte for byte. The golden was recomputed on a `git archive` of 948b553ba
   (52 arms equal at head on Linux). Commits c72b0bed0 and 7cbf560a9 came after Sol r3 and were not re-reviewed.
2. **Closed-round digest tests** (`tests/closed_round_digest.py`, bf08c57d2). Round 29 and 30 tests accept the
   frozen digest 7d6e2895, or c700a58e only while `native/` equals Stage C's tree at 7db4fe359. Archived identities
   are checked against 7d6e2895 first.
3. **C2 deal blocks.** `STAGE_BLOCKS` follow prereg 5.4. The design note had given 934000-938999 to the scan only.

## Merge into jackdaw-rust-upgrade: held

The planning thread's rule: before the merge, check the log for any live experiment that pins the digest. One does:
**Round 32** (live; Phase 1 review NOT SOUND, fix F in progress).
- `round32_check.identity_failures` compares each game's identity with `round29_check.want_identity`, through
  `round27_check.gameplay`. That function drops only model, thresholds and engine, so the recorded identity's
  `obs.v2_digest` 7d6e2895 stays pinned (`data/shop25_rr_964000/shop_baseline/*/identity.json`).
- Any checkout holding Stage C's `native/` reports c700a58e. Before `closed_round_digest`, this build's own
  `test_round29` arm-identity test went red for exactly that reason.

So the merge waits until Round 32 closes, and the Stage C runs launch from `shop26-stageC-build` at 7cbf560a9. At the
merge:
- Round 32's tests and checker paths that call `want_identity` need the `closed_round_digest` treatment, after a Sol
  check, whichever branch lands first.
- `git merge-tree` shows one conflict, at the AO `jor.in_scope` line in `rust_scripted_shop.py`. Keep both sides.

Lifting the hold while Round 32 is live needs a council.

## For the run thread

- Make the production copy `jobs/shop26c/run` as an APFS clone at a pushed head whose code equals 7cbf560a9
  (`move_home.md`). Do not run from `jobs/shop26c/build`: it holds the seed-81 smoke folders. Copy in by explicit
  `cp` with sha256 check:
  - the parents from `archive/jru/shop19_work/aov/runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/{final.zip,manifest.json}`;
  - the drift states `runs/jackdaw_0.2.3/drift_states/s{1,2,3}.npz`, from `jobs/shop26c/build`.
- Lanes: `PY=<home>/jobs/shop26c/module/venv/bin/python MODULE_SHA256=7c3228bb...` and, for OT,
  `KK_OUT=<home>/jobs/shop26c/kk_out` (KkAO2_tranche and KkAO2_rest, cloned from the verified Stage B backup).
- **Seed search:** the smoke folders in `jobs/shop26c/build/runs/jackdaw_0.2.3+scoreapi.597d581/shop26c{p,o,ot}_s1`
  used PPO seed 81 and prefix TRAIN81x, which are the C1 production seeds for lineage 1. They are Stage C's own smokes
  in the build copy (50k steps, no counted game). Exclude them from the collision search by path.
- The C1 evaluation needs each lane folder's completion record and artifact ledger beside its `final.zip`
  (`shop26_stage_c.lane_copy`).
- The Linux W1 seed-81 smoke runs (agent worktree `agent-a10a744508044741e`) are on the removal list, not in a run path.

## Removal request (Agam's approval needed; nothing removed)

Every path below is clean, and its head is on `origin/shop26-stageC-build`. The `runs/` folders hold copied parents
(other copies in `archive/`) and smoke runs.
- Linux worktrees, about 4.1-4.5 GB each, about 37 GB in all:
  `~/personal_projects/balatro_rl/.claude/worktrees/agent-{a10a744508044741e,a370d60edd4ace160,a40512c80451e0797,a47828b349dd62f5d,a63bec5ab64af88cf,a7a1ca1d98af36482,ab676ba015c73d542,ade0905280f156f50}`
  (this includes the W1 smokes `agent-a10a744508044741e/runs/jackdaw_0.2.3/w1_smoke_{ao1,ao1b,off,record}`).
- Their local branches `shop26-stageC-w{1,2,3}` and `worktree-agent-*` are kept unless Agam says otherwise.
