# shop10 blast radius, part B: registry, `check_pair` capability, `shop10_check.py`

Sub-agent B of the shop10 build thread, 14 Nov 2026. Plan: `rust_port/../shop09_next_plan.md` sections 3, 4.1, 4.3, 6.
Static reading on the Linux box (git and edits only); every run is on the Mac and recorded in `../build/B_report.md`.

## 1. What changes

| File | Change | Default behaviour |
|---|---|---|
| `scripts/reevaluate.py` | `ROWS` gains `shop10v_sK+ov2` and `shop08c_sK+ov2` (panel-only, `obs_version: v2`); `TRAINED_OBS_VERSION` gains `shop10v_sK/final.zip: v2` and `shop08c_sK/final.zip: v1` | every existing row and entry unchanged |
| `scripts/rust_shop_panel.py` | `identity()`: for a model under a `shop10v_sK` run folder, read the training `manifest.json` (beside `final.zip`, or the run folder of a `ckpt/` checkpoint) and refuse a missing manifest or a manifest `obs_version` (`args.obs_version`, v1 by absence, and `engine.obs_version`) that disagrees with the registry. No identity field is added | every non-shop10v path returns byte-identical identities |
| `scripts/obs_version.py` | `check_pair(..., *, cross_trained=None)`: a keyword-only capability. Without it the function body is the old one, unchanged. With it, a separate function decides; `allow_pinned` together with `cross_trained` is refused | unchanged for every caller |
| `scripts/shop10_check.py` (new) | stage-one pins, the shop09 freeze check, the stage-two finals check, validity (deal range a parameter), record from the validated bytes, readouts R1-R3 and R4 diagnostics | new file |
| `tests/test_shop10_registry.py`, `tests/test_shop10_check.py` (new) | unit tests, synthetic data, no engine except the optional real-model tests | new |
| `tests/test_shop09_versioning.py` | **one assertion changed** (see 3.1) | |

None of these files is in `public_view.V2_SOURCES` or the native crate, so the v2 digest `7d6e2895...` cannot move
(`scripts/public_view.py:438-460`).

## 2. Every caller

- **`obs_version.check_pair`**: one production caller, `scripts/shop09_check.py:751` (`allow_pinned=pinned`, no new
  keyword). Tests: `tests/test_shop09_check.py:671-686`. After the change the only caller passing `cross_trained=` is
  `scripts/shop10_check.py`; a static test enforces that no other file under `scripts/` or `logs/` contains
  `cross_trained=`.
- **`reevaluate.TRAINED_OBS_VERSION`**: read only by `rust_shop_panel.identity` (`:151-158`) and
  `tests/test_shop09_versioning.py:67-70`.
- **`reevaluate.ROWS`**: `rust_shop_panel.agent_row` (greedy rows), `reevaluate.select_rows` (a full re-evaluation
  excludes `obs_version` rows, `:170-171`), `evaluate_row` (refuses `obs_version` rows, `:232-234`). Tests that read
  ROWS: `test_reevaluate_modes.py` (see 3.2),
  `test_rs_first_campaign.py`, `test_shop09_versioning.py` (`test_rows_flags_are_forwarded_or_panel_only`,
  `test_full_reevaluation_excludes_ov2_rows`), `test_slot_head.py`, `test_shop01_tooling.py`, `test_shop01b_lanes.py`.
- **`rust_shop_panel.identity`**: `run_job` (`:172`, every panel job), `shop09_check.expected_identities`,
  `tests/test_shop09_versioning.py:76-100`, `tests/test_shop09_check.py:559-575`, and the identity tests of
  `test_rs_shop_panel.py`, `test_shop07_ao.py`, `test_shop06_recorder.py`, `test_shop08_check.py`,
  `test_shop09_h6_chunking.py`.

## 3. What the edits could break, and the regression for each

1. **`test_trained_version_registry_covers_ov2_models`** (`tests/test_shop09_versioning.py:67-70`) asserts every
   `obs_version: v2` row was trained on v1. The plan's registry adds v2-trained rows, so this assertion must change: the
   build makes it `v2` for `shop10v_` paths and `v1` for every other path. This is the only edit to an existing test,
   reported as a deviation.
2. **`test_reevaluate_modes.test_agents_without_modes_selects_only_greedy_rows`** asserts
   `len(select_rows(None, None)) == len(ROWS)`. shop09 already added `obs_version` rows that a full re-evaluation
   excludes, so this test already depends on how it is run; the build runs it on the Mac and records the result, and
   changes nothing in it.
3. **A full re-evaluation** never plays the new rows (`select_rows` excludes `obs_version`), and `evaluate_row` refuses
   them: the same panel-only mechanism as shop09's rows. Regression: `test_full_reevaluation_excludes_ov2_rows`,
   `test_evaluate_row_refuses_an_unforwarded_flag`, plus a new test over all four new row families.
4. **Panel identities of every existing agent.** The manifest read is gated on the run folder name `shop10v_sK`; for
   every other path the code path is the old one. Regression: `test_v1_identity_equals_the_recorded_one` (six recorded
   identities) and the shop09 freeze check below (six recorded v2 identities, regenerated after the edit).
5. **`check_pair` default.** The old body is kept verbatim; regression `tests/test_shop09_check.py::test_check_pair`
   and the shop09 verdict tests (`test_keep_base_end_to_end` and the rest of `test_shop09_check.py`), plus new tests
   that call without the keyword and get the old refusals for v2-vs-v1-trained pairs.
6. **`logs/shop01c_primary.py`** (not edited): it checks names only (`+ov2` on both sides or neither). It would pair
   `shop10v_sK+ov2+shopAO` with `shop04c_sK+ov2+shopAO` and print a `VERDICT` line from rows alone, without validity or
   identities. Open issue for the panel thread: do not use it for R1-R3; `shop10_check.py readout` is the readout.
7. **`rust_shop_panel.record` defaults to `reevaluate.data_dir()`** (the checkout's real `data/jackdaw_0.2.3`). The
   tests of `shop10_check.py record` always pass an explicit output folder.
8. **devB clone on the Mac**: `runs/jackdaw_0.2.3+scoreapi.597d581` there is a symlink into `~/jru/wt_launch/runs`.
   No test or command writes under `runs/`; manifest fixtures live under `tmp_path`.

## 4. Interfaces the stage-two finals check reads (A's lane writes them; matched to A's code at `5f9e462`)

The check refuses anything missing or in another shape.

- Run folder `RUNS/shop10v_sK/` (`RUNS = runs/jackdaw_0.2.3+scoreapi.597d581`): `final.zip`, `manifest.json`,
  `ckpt/ppo_<milestone>_steps.{zip,json}`.
- Gate folder `RUNS/shop10v_sK.gates/`: `untrunk_sK_<t>.pass`, `health_sK_<t>.pass`, `stop_sK_<t>.pass` for
  t = START + 250,000 / 500,000 / 750,000, `untrunk_sK_final.pass`, `lane_done` (the shop08 lane's names, kept in
  `scripts/shop10_mac_lanes.sh`). Any `RUNS/shop10v_gate_*.fired`, `RUNS/shop10v_gate_*.waived` or
  `RUNS/shop10v_sK_stopped_*` refuses, because a waived gate also leaves a `.pass`.
- Recovery records, as `scripts/shop10_mac_lanes.sh:239,265` writes them:
  - `RUNS/shop10v_sK.recovery_attempt`, written under the copy lock before the `--resume` trainer starts. It is one
    line: `attempt <time> lane_pid P checkpoint PATH milestone M num_timesteps C sha256 S target T start START
    recoveries_before N`. The check requires checkpoint, milestone, C, sha256, target, START and `recoveries_before 0`
    to equal the manifest's recovery entry and the frozen values. An optional `complete_milestones M1,M2,...` key is
    honoured when present: the checkpoint must be the highest listed.
  - `RUNS/shop10v_sK.recovery_reconciled` (JSON, written after the trainer's load): `manifest_recovery_index` 0 and
    the same checkpoint path, counter and sha256.
  - At most one `shop10v_sK.recovery_attempt*` file. An attempt file with no manifest entry, or a manifest entry with
    no attempt file, refuses.
- **"Latest completed milestone" rests on the lane's code.** A resumed run re-saves every later milestone, so the run
  folder alone cannot show which checkpoints existed at the attempt. The attempt line records the lane's
  `latest_ckpt` choice (`scripts/shop10_mac_lanes.sh:173-181,199`), and a trainer resumed by hand writes no attempt
  line and is refused. If the lane adds `complete_milestones` to the line, the check proves "latest"; the build thread
  can then make the key required.

## 5. The safety fact, and the proof (Mac, devB clone)

**The fact:** every caller outside shop10 sees the same behaviour as before. For any model not under a `shop10v_sK`
run folder, `rust_shop_panel.identity` returns the same identity. `check_pair` without `cross_trained` runs its old
body. Proof level 4 (real code run on real models and data):

- **Freeze check of the six recorded shop09 v2 cells.** Identities regenerated from the shop04c finals equal the
  recorded `identity.json` (minus `model`, `thresholds`) and the shop09 expected file. All six are equal before the
  edits (`c3ee263`, `../pins/freeze_check_shop09.txt`) and after them (`6b9ef5a`,
  `../pins/freeze_check_shop09_after_edits.txt`).
- **`test_v1_identity_equals_the_recorded_one`** (six recorded v1 identities) and the rest of
  `test_shop09_check.py` / `test_shop09_versioning.py` pass after the edits (`../build/B_test_logs/`).
- **The identity-reading suites** (`test_rs_shop_panel`, `test_shop07_ao`, `test_shop06_recorder`,
  `test_shop08_check`, `test_shop09_h6_chunking`, `test_panel_compare`) give 167 passed and 24 skipped both at
  `37279dc` and at the baseline `c3ee263`. The ROWS readers fail the same 11 tests before and after; those failures
  are pre-existing (`../build/B_report.md`).
- **The v2 digest is unchanged** after the edits: `7d6e2895...` (`../pins/v2_digest.txt`).

The new path also ran on real files:

- `expect-smoke` on A's three smoke shop10v models read trained v2 from each manifest. Each smoke identity equals its
  stage-one template except for the model hash. The six shop08c identities equal the stage-one pin.
- With a manifest stripped of `obs_version`, the identity refuses: "registry says trained on obs v2 but the training
  manifest says v1" (`../build/B_test_logs/expect_smoke_real_models.txt`).
- `finals` on A's smoke runs refused only the smoke-budget items (`../build/B_finals_on_smoke_runs.txt`).
