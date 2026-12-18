# Checkpoint 1 Review: jackdaw 0.2.3 -> 1.3.0 (Gemini 4 Neon)

Reviewed commits `da28e623`, `ab384f1d`, and `074ff32e` on `a2-two-step-tarot` (`d2a8184a`), read-only.

## Blockers

**None for Units 0–4.** Judgment: the native crate build on jackdaw 1.3.0 (`8a26e59a`) is sound for training; no regression was found in the No-AO baseline code path (v3 observations, native env, masks, reward, trainer).

## Question 1: Units 0–4 verification

- **Both Rust fixes are right.**
  - `native/crates/balatro_native/src/engine.rs:109` (`ScoreTrace { enabled: old.trace.enabled, ..Default::default() }`) clears `play`, `discard`, and `cash_out` while preserving `enabled`, matching upstream `jackdaw-core/src/game.rs:278-288` (`keep_runtime`). Our copy still drops `roll_bound`, which remains safe because its only callers either set the bound after (`bounds.rs:128,187`) or use no bound (`native.rs:425`).
  - `native/crates/balatro_native/src/table.rs:217` (`if needs && card.center.key() != AURA_KEY`) routes Aura into the editionless-hand branch; `consumable_maxes` (`:290`) and the Cerulean Bell filter (`:317-335`) remain consistent. Rust `E_inject` passes 8/8 and both native cases in `test_shop09_aura_boundary.py` pass.
- **v3 observations outside Wheel/House/Mark/Fish are unchanged.** Direct diff of `jackdaw-cb107f4` vs `jackdaw` (`jackdaw-env/src/observation.rs`, `observation/analysis.rs`, `mask.rs`, `centers.json`) confirms every `Encoder::encode` change is one of the four player-view changes; `public::scrub_card_rows` and `public::scatter_global` already performed the `times_played` and Stone scrubs, and `centers.json` is byte-identical.
  - *Minor edge case (non-blocker):* In Wheel/House/Mark/Fish rounds when `hidden_mode == HiddenMode::Open` (after a play, no discard, no face-down hand card; or Chicot-disabled), `public.rs:467-507` leaves 1.3.0's blanked `global[159:211]` and `deck+discard` `global[230:232]` intact *unless* a Stone is in `discard` (re-populates `HIST`) or in `deck`/face-up `hand` (recomputes `OUTS` over `deck` only). The boss probe never tested Stones (`plan.md:505`). No hidden info leaks (under a live boss in `Open` mode, cards in `discard` were played face-up), and training starts from scratch on 1.3.0, so judgment: non-blocker, worth noting.
- **No 0.2.3 clone or wheel is loaded by `py-j130`.** Verified: `jackdaw` 1.3.0 (`ACTION_VERSION 3`, wheel sha256 `8c0598e5...`, `official: True`), `balatro_native._native` sha256 `c30b17b9...`, `JACKDAW_SHA` and `native/third_party/jackdaw` HEAD both `8a26e59a9675eb4bb63a3ae94ca9cf43f1e6e975` (clean), `Cargo.lock` on 1.3.0. `jackdaw-cb107f4` is unused; as `plan.md:160-163` notes, `py-v3co` now loads the 1.3.0 `.so` via its editable `.pth` and must not be reused.

## Question 2: Triage of the 21 pytest failures

None of the 21 failures in `g2/pytest_130.log` is a regression in No-AO baseline code (all `test_v3_*`, `test_v31_*`, `test_ao_rule.py`, and score-route tests pass). Four adjustments to the proposed triage:

1. **Count and scope in `tests/test_shop09_aura_boundary.py`:** There are **3** failures, not 5 (`:132`, `:133`, `:174`), all Python-lane (`compat_env.py:347` lacks the Aura guard). Both `native` cases pass—skip only the Python-lane cases, not the whole file.
2. **`tests/test_rs_first_campaign.py:370`** (`test_lane_fails_closed_when_a_required_milestone_is_missing`) is **not** a 0.2.3 version assert: it failed with exit 127 because `_lane()` (`:294`) hardcodes Linux `/bin/true`, absent on macOS (`/usr/bin/true`). Skipping as a closed 0.2.3 round test is fine, with the real reason recorded.
3. **`tests/test_rs_first_campaign.py:79,98,125`** test active trainer helpers (`engine_provenance`, `run_manifest`, `output_dir`). Judgment: update these to `1.3.0` rather than skipping as closed.
4. **`tests/test_rs_scripts.py:121-122`:** Updating `WHEEL_VERSION` at `:116` alone will still fail at `:122` because 1.3.0 bumped `ACTION_VERSION` from `2` to `3`.

The remaining 11 failures (`test_native_base.py:136` [1], `test_shop09_native.py:61` [10, v1 leak "red evidence" now fixed upstream by 1.3.0]) are pure v1-encoder pins; skipping them on 1.3.0 while keeping `test_native_v2_pair_identical` and propagation tests active is right.

Also note two tests outside `g2/pytest_130.log`: `tests/test_native_E_inject.py` now gets past `debug_set_hand` but fails on `aura_hand` due to unpatched `compat_env.py:347` (skip on 1.3.0); `tests/closed_round_digest.py` fails on new digest `fc77fda5...` (expected until Unit 5/6 re-pin).

## Question 3: Watch-outs for Units 6–8

- **Unit 6 (adapter + joker-order check):**
  - Sever `v3_eval.py` completely from `evaluate.make_env` (`v3_eval.py:249-256,303`) and `CompatGymEnv`; any fallback to the retired, Aura-unguarded Python lane would crash on an editioned-hand Aura.
  - `BlindRecorder._hand` (`blind_recorder.py:118`) expects `view("last_score")` with non-finite floats decoded (`{"$f": ...}`). `PyNativeEnv` currently exposes `snapshot()` JSON, not `view("last_score")`.
  - Any `native/crates/balatro_native/src/*.rs` additions (e.g., native `view` or clone-replay for joker-order check) change `public_view.digest()`, so land them plus G7 (`JACKDAW_SHA` enforcement in `v3_eval` and HEAD test) *before* final digest re-pin and training.
- **Unit 7 (checklist):** Update `reevaluate.py:250` (`VERSIONS`), `export_win_panel.py:55`, `build_results_page.py:361,718`, `closed_round_digest.py`, `test_rs_scripts.py:122` (`ACTION_VERSION 3`), and skip `test_native_E_inject.py` on 1.3.0.
- **Unit 8 (launch scripts):** `plan.md:428-429` expects `official: True` in the smoke manifest, but `train_ppo_baseline.py:974-975` overwrites `m["engine"]` with `native_provenance(args)` (which has no `official` key). Assert `jackdaw_source_commit`, `v2_digest`, `module_sha256`, and `native_dirty: False` on the manifest, and check `engine_provenance()["official"]` in `prelaunch_check.sh`. Also drop `plan.md:430-431`'s stale Python-lane `dict`-route eval wording in favor of Unit 6's native `v3_eval`, and ensure `jobs/v3noao/run` does not copy `jackdaw-cb107f4` or point `py-v3noao`'s `.pth` at this worktree.
