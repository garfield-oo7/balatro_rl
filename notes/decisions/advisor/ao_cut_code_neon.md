PASS

Code checkpoint review (read-only, blockers only) of branch `ao-cut` at `65d88c33` (`git diff 50f606de..HEAD`).

No blockers found.

## Checks performed

1. **Equivalence of the new evaluation path (`scripts/v3_play.py`, `scripts/v3_eval.py`) against the old path (`scripts/rust_shop_panel.py`, `scripts/rust_scripted_shop.py`)**
   - Audited `v3_play.py` line by line against `rust_scripted_shop._play_seed` / `ShopController` / `event` / `item` / `VisitStats` and `rust_shop_panel.run_job` / `identity` / `HandEventWrapper` / `snapshot_hand_event` / `reader_stack` / `chunk_jobs` / `merge_chunks` for arm `V3` on the native route (`obs_version="v3"`).
   - Confirmed identical 22-key game rows, 22-key `VISIT` defaults (including `NaN` placeholders), `event` / `count_action` / `HandEventWrapper` key sets and ordering, `GAME_STREAMS` and `STREAMS` (including trailing `ld_log`), 9-key `identity` dict and key order, `THRESHOLDS`, and `ActionType` constants (`CASH_OUT=4, REROLL=5, BUY=8, SELL_JOKER=9, USE_CONSUMABLE=11, OPEN=13, PICK=14`).
   - Verified edge cases not exercised by the 50-deal proof:
     - **Chunk counts & merge**: `chunk_jobs` and `merge_chunks` handle `chunks=1`, `chunks > n`, uneven splits (e.g., 1000 / 12, 200 / 12), multi-copy merges, stable deal-order stream sorting, and cross-chunk identity mismatches identically to `rust_shop_panel`.
     - **Resume & cache**: tested `v3_play.cached_games` directly on skipped non-matching thresholds, duplicate seeds (keeps last), torn JSON lines (refused before model load), mismatched identities with matching thresholds (refused), and missing `GAME_STREAMS` keys (refused). Verified `joker_order=False` writes `joker_order: []` and pins `identity["joker_order"]["on"] == False`, matching the old path.
     - **Forced exits, truncation, dead ends, out-of-table actions**: `play_game` and `reader_stack` (`HandEventWrapper > MechanicsWrapper > BlindRecorder > JokerOrderRecorder > CrashCaptureWrapper > RunFace`) preserve the exact step loop, `info` reads (`run/dead_end`, `run/forced_exits`, `run/agent_steps`, `hand/ref_overflow`), and `masked_taken` / `out_of_table` handling.
   - `tests/test_v3_play.py`, `tests/test_v3_eval.py`, `tests/test_native_eval.py`, and `tests/test_joker_order_check.py` all passed (103 + 6 tests).

2. **Training AO refusal and No-AO resume (`scripts/train_ppo_baseline.py`, `scripts/v3_train.py`, `scripts/native_vec_env.py`)**
   - `--joker-layer` remains parseable for recorded historical command lines and is refused in `train_ppo_baseline.check_args`.
   - `check_effective_v3` keeps `"joker_layer": None, "joker_exposure": None` in `have` (manifests match pre-cut No-AO manifests) without comparing them in `want`.
   - `v3_train.capture` keeps `"joker_layer": None` and `BUNDLE_VERSION = 1`; `v3_train.restore` refuses any bundle with `bundle["joker_layer"] is not None` before replay; `RecordingNativeVecEnv.replay` replays integer moves only and raises `TypeError` on a list move.
   - `tests/test_v3_trainer.py -k "recipe_command_lines or no_ao or refused or resume or bundle"` (14 passed, 2 skipped) and `tests/test_v3_integration.py` (6 passed) all passed.

3. **No-AO recipe and prelaunch checks (`notes/decisions/v3/noao_baseline/`)**
   - `NO_AO` in `tests/test_v3_trainer.py` matches `env.sh`'s `recipe_args 1` (exact `diff -u` pass).
   - No kept script under `scripts/` or `notes/decisions/v3/noao_baseline/` references removed symbols (`reorder_flags`, `REORDER_FLAGS`, `step_one_scripted`, `check_resume_joker_layer`, `joker_order_layer`).
   - `tests/test_ao_rule.py`, `tests/test_jackdaw_pin.py`, and `scripts/gzip_data_csv.py check` passed; `tests/test_noao_smoke_check.py` passed 15/16 with only the known worktree `.pth` path failure (`test_a_smoke_shaped_run_passes`).

4. **Frozen invariants and no scripted game decisions**
   - `git diff 50f606de..HEAD -- native` is empty; none of `public_view.V2_SOURCES`, `native_eval.py`, `joker_order_check.py`, `native_env.py`, `v3_shapes.py`, `blind_recorder.py`, or `crash_capture.py` changed.
   - `public_view.digest()` returns `ba50e1b769a765ba650aa894289d0a41ed4853210969e2133f03d46a11f625cd`.
   - `tests/test_v3_reward.py` (including the moved `test_reward_code_unchanged` sha256 pins) passed.
   - `scripts/v3_play.py` executes only greedy `model.predict(obs, action_masks=mask, deterministic=True)` on the env's own mask and imports no rule module (`tests/test_v3_play.py` verifies this in a fresh interpreter); `scripts/arm_records.py` holds frozen name sets only.

PASS
