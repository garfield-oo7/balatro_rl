# AO cut: design (18 Dec 2026)

Goal: training and evaluation of no-AO arms run on code that holds no scripted rule, and the retired files go
(`brief.md`). This page is the design checkpoint that Astra and Neon review before the code lands.

Sources: read-only maps of the code at 50f606de, written 18 Dec by seven readers (kept outside the repo). The line
ranges they cite are checked again against the source as each part is ported.

## 1. What the current V3 evaluation really runs

`v3_eval.play` -> `rust_shop_panel.run_job` -> `rust_scripted_shop.play_seed` with `ShopController("V3")`.
`ARMS["V3"] = dict(scripted=False, money=False)`. For V3:

- `ShopController.act` returns None at its first line; `restrict` returns the env's own mask. The only policy call is
  `model.predict(obs, action_masks=mask, deterministic=True)`. No rule function runs; the rule modules only build
  about ten tracker objects per game. No RNG is used.
- What the controller still does is bookkeeping that ends up in the per-game row:
  - a `visits` entry (22 fields) each time the game enters the shop from outside the shop phases;
  - visit counters: rerolls, reroll spend, Joker and Planet buys, Joker picks from packs, packs opened;
  - `interest` at each CashOut;
  - one `events` row per agent action in the shop phases.
- The other streams (`blinds`, `hands`, `game_end`, `mech`, `joker_order`, `hand_events`) come from wrappers around the
  env, not from the controller.
- Every rule gate is off. Four environment variables (`ROUND29/30/31/32_ADMISSION`) can still change a V3 run (extra
  keys, a crash, or every game refused) and the old reserved-deal refusals run three times per game; none of them
  touches the V3 blocks (1,100,000-1,400,999).

## 2. Target shape

### 2.1 `scripts/v3_play.py` (new): the games of a no-reorder evaluation

One module that plays the network's own moves and records them, with no arm table and no import of any rule module.
It holds what `v3_eval` used from `rust_shop_panel` and `rust_scripted_shop`, cut down to the V3 path:

| Part | Comes from | Notes |
|---|---|---|
| `play_game(env, model, seed, events)` | `rss._play_seed` | the loop of section 1: reset with `seed=`, one mask and one step per decision, the hand counters, visits, interest, events; the 22-key row in the same key order |
| `VISIT` record (22 fields) | `rss.VisitStats` | same field order and defaults (the three `best_*` fields stay NaN, the timing fields 0.0) so rows stay byte-identical |
| `item(card)` | `rss.item` | used by the loop and by `MechanicsWrapper` |
| `MechanicsWrapper`, `pack_kind`, `MECH_VERSION` and its constants | `v3_eval` | moved here: it is part of the game record (its version is in every game's identity) |
| `HandEventWrapper` (native face only) | `rsp.HandEventWrapper`, `snapshot_hand_event` | without the Python-route branch and the Round 29 `step` key |
| `reader_stack` | `rsp.reader_stack` | same wrapper order: HandEvent > Mechanics > BlindRecorder > JokerOrderRecorder > CrashCapture > face |
| `identity` | `rsp.identity` (native branch) | the same 9 keys in the same order and from the same sources |
| `run_job`, `chunk_jobs`, `merge_chunks`, `_run_job_ckpt` | `rsp` | same checkpoint file names, line keys and order, resume rules (thresholds plus identity match; a torn line stops; same thresholds with another identity stops), job dict keys, `ld_log` last |
| `training_run_dir`, `manifest_obs_version`, `refuse_scripted_policy` | `rsp` | unchanged logic |
| `THRESHOLDS` | `asdict(rss.THRESHOLDS)` | a frozen literal. No code reads it for play; it stays in every checkpoint line and `results.json` so outputs stay identical and resume keeps matching |

Dropped knowingly (none reachable for V3, all scripted-shop machinery): the controller and its trackers, the
admission environment variables, the reserved-deal refusals of shop20-Round 30, `strict`, side records, capture,
trace, offers logging, exposure, the Python-route env, `agent_row`/`reevaluate` lookups.

The empty bookkeeping keys stay (`offers`, `offer_log`, `ao_log`, `lh_log`, `af_changes`, `af_sales`, `ld_log`), so a
`results.json` written by the new path has the same shape and bytes as one from the old path. `ao_check` reads
`ao_log` for every arm.

### 2.2 `scripts/v3_eval.py`

Keeps copies, pin, CLI and readout. `play` calls `v3_play` instead of `rsp`/`rss`; `copy_spec` and `copy_name` call
`v3_play.training_run_dir`/`manifest_obs_version`. It imports `v3_play` at module level (`v3_play` imports nothing
from `v3_eval`). `--summary-only`, `summarize`, `readout`, `game_records` are untouched.

### 2.3 `scripts/arm_records.py` (new): the constants old records need

Play-free names that old results carry, in one place:
- `ARM_BY_JOKER_LAYER = {"ao1": "V3AO1", None: "V3"}` (moved from `v3_eval`; `V3AO1` stays a readable arm name so
  v3.0, A, A2 and v3.1 still read).
- `AO_ARMS` (the 42 arms that reordered jokers, frozen as of 16 Dec 2026), `LEGACY_NO_REORDER_ARMS` (16) and
  `NO_REORDER_ARMS = {"V3"}` (moved from `ao_check`; `ao_check` imports them, names unchanged).
- `STAGE_C_ARMS` (5) and `AO1_ANTES = (1..8)` (for the Stage C half of `test_ao_rule`).

`ao_check.reorder_flags` and `REORDER_FLAGS` read `rust_scripted_shop.ARMS` flag dicts; with no flag table left they
go, and `test_ao_rule` checks the frozen name sets instead.

### 2.4 Training

- `train_ppo_baseline.py`: `--joker-layer` stays as an option so old manifests' args still parse, and `check_args`
  refuses it with a clear message (AO retired 16 Dec 2026). The layer wiring goes (`main` 1059-1062, 1085-1086,
  1199-1200, `check_resume_joker_layer`). `check_effective_v3` keeps the keys `joker_layer` and `joker_exposure` as
  `None` in both `have` and `want`, so No-AO manifests are unchanged. The `jl/*` readout keys go.
- `v3_train.py`: `capture` always writes `"joker_layer": None` (the key stays, `BUNDLE_VERSION` stays 1, so No-AO
  bundles written before the cut still load). `restore` refuses a bundle whose `joker_layer` is not None, before any
  replay. `RecordingNativeVecEnv.step_one_scripted` and the list-move branch of `replay` go (a list move is refused).
- `native_vec_env.NativeVecEnv.step_one_scripted` goes (only AO called it; the Rust method stays in `native/`).
- No reward, observation, mask or recipe change. `NO_AO` in `tests/test_v3_trainer.py` keeps its exact content
  (the prelaunch check diffs it against `env.sh`).

### 2.5 Files that must not change

`native/`, the 12 `public_view.V2_SOURCES` files (digest ba50e1b7), and also `native_eval.py` and
`joker_order_check.py`: their sha256 are in every game's identity (`native_eval.code_pins`). Editing either (even the
`native_eval` docstring that names `play_seed`) would change the identity and break the identity half of the proof.
Their stale docstring mentions stay.

## 3. The proof

1. **Old path vs new path, same model and deals.** The old code runs from a read-only export of 50f606de's
   `scripts/` (`git archive`) into a scratch folder; the new code runs from this worktree. Both use the same
   `balatro_native` build.
   - Model: A2 copy 1's `final.zip` (the trained network the unit-6 tests already play as arm V3), copied into a
     scratch run folder with a manifest that has no joker layer and this checkout's engine block, so `copy_spec`
     takes it as a V3 copy. A trained network reaches shops, rerolls, buys and packs; a fresh one would not.
   - Deals: a scratch block `TEST` at 1,097,000 added to `v3_eval.BLOCKS` the same way on both sides, n = 50 (no
     panel deal). Driven through `v3_eval.play`, so the pin, the chunking and the merge are compared too.
   - Compared as JSON text after removing every `seconds` field: `results.json` (rows, all streams, identity,
     thresholds, key order, `NaN` tokens), every checkpoint line, and `v3_eval.json`.
   - Coverage: the run fails unless shop visits, rerolls, Joker and Planet buys, pack picks, CashOut interest, events
     rows, hand events and joker-order rows are all above zero.
   - Legs: one chunk; four chunks; a cross-path resume (the old path's output with its last ten checkpoint lines
     and `results.json` removed, finished by the new path, must equal the old path's straight run).
   - Budget: 2 cores, about 10 minutes.
   - After review: the export holds `scripts/` and `native/` (the digest reads the Rust sources next to `scripts/`),
     and spawn workers were measured to load the old export's modules (`advisor/ao_cut_design_response.md`).
     Planet buys are reported, not required: the network buys shop Planets with BuyAndUse, never BuyCard (251 to 0
     on the 50 deals); a unit test covers the BuyCard count. Result: `proof/equivalence_cp2.txt`.
2. **Old results still read.** For v3.0, A, A2 and v3.1 (`jobs/{v3,v3a,v3a2,v31}/run/eval/*_30M_dev`, read only), the
   readings taken with the old code before any edit (`proof/old_panels.sh`) are repeated with the new code and must be
   identical: the `--summary-only` output, the `panel_valid` verdict, and the `export_rows.py` rows of v3.0, A and A2,
   which must also equal `data/v3/v3_dev_eval.csv` in columns 1-29.
3. **At the final code, once:** the unit suite against the merged-a2 baseline (the 25 known failures; tests retired by
   the cut are listed, not counted as passes), `gzip_data_csv.py check`, `tests/test_ao_rule.py`, the No-AO dry run
   (19 scenarios, 117 CHECK ok), `public_view.digest()` = ba50e1b7, and the real-Python lines of
   `noao_baseline/prelaunch_check.sh` that the dry run does not cover: the `NO_AO` diff against `env.sh`,
   `pytest tests/test_v3_trainer.py -k "recipe_command_lines or no_ao"` (a real 512-step stop and resume of the No-AO
   recipe), and `pytest tests/test_jackdaw_pin.py tests/test_ao_rule.py tests/test_noao_smoke_check.py`.

The code pin (`native_eval.code_pins`) does not cover `v3_play.py`, as it never covered `rust_shop_panel.py` or
`rust_scripted_shop.py`. The performance pass will edit `v3_play.py`; its own equivalence check has to cover that.

## 4. Tests

Every kept test that the cut touches is rewritten or put on the owner's list; nothing kept may newly fail.

- `test_ao_rule.py` (minimum test 5): drops the `rust_scripted_shop` import. Tests 1, 4-11, 13-20 are unchanged. Test
  2 checks `arm_records.AO_ARMS == AO_ARMS_16DEC` and that the three sets are disjoint. Test 3 (the scan of the old
  routes) becomes: every arm `v3_eval` maps to is in `AO_ARMS` or `NO_REORDER_ARMS`, and `v3_play` plays only `V3`.
  Test 12 keeps the Stage C names in `AO_ARMS`. This changes a test that guards an owner rule; it is on the owner's
  list.
- `test_data_csv_gz.py` (minimum test 6): the stream-list guard reads `v3_play.py` instead of `rust_shop_panel.py`;
  the two tests of `rust_shop_panel.record` (the old shop-era CSV recorder) retire with it; the `reader_audit.tsv`
  rows of deleted files go in the same commit.
- New `tests/test_v3_play.py`: `v3_play` and `v3_eval` load no rule module (checked in a fresh interpreter), only the
  policy acts, and `ao_check` passes the output as a no-reorder arm (the intent of `test_v3_ao1.py`'s two V3 tests).
- Driven through `rsp`/`rss` today, moved to `v3_play`: `test_v3_eval` (6 tests and the T7 subprocess string; the
  V3AO1 Python-route legs retire), `test_native_eval` (`driver_games`), `test_joker_order_check` (`play_games` and
  three tests), `test_shop10_registry` (its `importorskip("rust_shop_panel")` would turn 5 tests into silent skips).
- Training: `test_v3_trainer` (drop the `joker_order_rule` import; `BASE` loses `--joker-layer ao1` the way `NO_AO`
  does; the recipe lists that record A2's command lines keep ao1 as history and only parse, so the refusal sits in
  `check_args` behind a separate check they do not reach, or they assert the refusal; `NO_AO` keeps its exact
  content; the scripted-swap replay test retires), `test_v3_integration` (AO fixture becomes No-AO; the ao1 refusal
  test uses a hand-written ao1 manifest), `test_v3_reward` (the AO1 forced-exit test retires; the two reward-code
  sha256 pins of `test_shop26c_native.test_t4_reward_code_unchanged` move here so they survive).
- One test or line each: `test_disk_retention` (the `--record-from` reader test retires), `test_shop09_versioning`
  (5 `rust_shop_panel` tests retire), `test_shop09_transitions` (the `joker_order_rule.fire` test retires),
  `test_rs_first_campaign` (the `hand_drift` test retires), `test_rs_scripts` (the two `sim_smoke` tests retire),
  `test_rs_slot_head` (an unused import of `test_rs_players_support` goes), `test_upgrade_tooling` (two deleted
  file names leave its list), `test_shop_head` (its import of `test_shop_view` goes or the test retires).

## 5. Deletions and owner decisions (after the code checkpoint)

The decision page lists each group with its reason and today's importers, and asks these separately:

- A. The 73 `second-pass` rows, minus three that kept code still needs: `tests/test_rs_support.py` (5 kept tests import
  it), `scripts/shop_swap_rule.py` (the fingerprint file `balatro_wrappers.py` imports it lazily; it is an agent mask
  rule, not a scripted move), and `scripts/pure_score.py` with `tests/test_pure_score.py` (pinned by the a2 plan; skips
  on this setup). Recommended: keep those three.
- B. `rust_shop_panel.py` and `rust_scripted_shop.py`. Deleting the first also removes `--record-from`, the re-export
  of old shop-era panels (none of them v3; their CSVs are already in `data/`). AGENTS.md line 108 and the
  `finalize_panel.py` docstring describe it and change with it.
- C. The 60 1c tests, plus the AO-only and orphaned tests the cut leaves (`test_v3_ao1`, `test_shop26c_native`,
  `test_rs_players_support`, `tests/s3_records.py`, `test_shop_view` and others).
- D. Scripts the owner kept on 17 Dec that stop importing once their imports go: `board_matched`, `failure_analysis`,
  `shop_sample_size`, `round30_closeout`, `round31_closeout`, `shop19_check` (with `test_shop19`'s 11 readout tests),
  and the subcommands that break in `round28_record` and `shop06_check`. Three data READMEs name `round27_record`,
  `round29_record` and `round31_closeout` as reproduction steps; `data/` does not change, so those READMEs stay as
  they are and git history keeps the scripts.
- E. Text edits: README script table, AGENTS.md, `notes/minimum_tests.md` if a named test moves.

### 5.1 After the rehearsal (18 Dec 2026)

The deletion was rehearsed on a scratch copy of the branch (`deletion/`: the path lists, the scripts that made the
kept-file edits, `kept_edits.patch`, and the per-test comparison). It changed the plan above in these places:

- **Trainer flags (new owner question).** `train_ppo_baseline.py` imports six of the deleted modules inside functions,
  behind shop-era flags (`--shop C`, `--shop-pool`, `--spectral-nudge`, `--pack-rules`, `--am-rule`, `--teacher-*`,
  `--shop-teacher`). Keeping them working would keep 43 of the listed files. Proposed: the options stay in the parser
  with their defaults, so recorded manifests read the same; `check_args` refuses them; their code goes; a resume of a
  run that trained with one of them is refused. The v3 recipe already refused all of them.
- **Group C2 (15 files):** `test_rs_players_support`, `test_rs_shop_panel`, `test_shop06_recorder`, `test_shop_view`,
  the orphaned `tests/s3_records.py`, and the shop26 Stage C fixtures that only deleted tests read.
- **Group D gains two scripts:** `record_shop_labels.py` and `record_teacher.py` record scripted shop C as a teacher.
- **Kept, not deleted:** `diagnose_hand_play.py`, which `test_pure_score.py` imports; `test_pure_score.py` stays
  untouched, so the A2 plan's reference to its line 281 stays right. The 12 `scripts/*_lanes.sh` stay:
  `test_rs_first_campaign` dry-runs the shop03 lane.
- **Tests:** `test_shop19` keeps its 4 trainer-flag tests and retires 12 (the readout statistics and the two lane
  tests), not 11. `test_shop01b` retires one test that used `test_shop_head._shop_obs`. 30 test functions retire in
  all; a new `test_v3_trainer` test checks the refusals.
- **Subcommands:** `round28_record.py build` and `shop06_check.py exposure` go with `round28_check.py` and
  `fading_ban_rule.py`; `round28_record.py check` still passes on the committed pairs.
- **`reader_audit.tsv`:** 30 rows whose line is gone (`deletion/prune_audit.py`).
