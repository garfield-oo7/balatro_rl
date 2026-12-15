# Council Review — v3.1 Code (`3b928da6..9bbb7132`), Gemini 4 Neon (council step 2, 15 Dec 2026)

Saved by the v3.1 thread from the delegate's final message; links shortened to repository-relative paths.
Coordinator's notes: `notes/decisions/v3/v31/council.md`.

Reviewed against the contract in `build_plan.md` (amendments 1–3: `hand_cap=32`, sentinel `33`, and amendment 2's policy/eval changes), `hypothesis.md`, `council.md`, and the committed diff `3b928da6..HEAD` (`9bbb7132`).

## Verdicts

1. **Correctness:** **Pass.** `hand_refs` matches the action table bit-for-bit on both native (`table.rs:255-276`) and Python (`public_view.py:362-384`) routes for 1–8 cards (`layout_tables`), subsampled 9–32-card hands (including under a second table RNG seed), and >32-card hands with sentinel `33` and `hand/ref_overflow`; `hand_cap=8` is byte-identical to obs v3 (with `scrub_card_rows` properly sliced to `base.entity_mut(0)` at `public.rs:541` and `public.rs:717`), and no hidden information leaks past position 8.
2. **Policy:** **Pass.** `V31Policy` (`v31_policy.py:197-262`) scores populated `hand_refs` slots from their selected cards + encoder outputs + menu bias (replacing `action_net`), populated `shop_refs` slots via `shop_head` (`NEG` elsewhere in shop/pack), and remaining actions via `action_net + menu_bias`; menu bias starts at `(0.5, 0.5, 0, 0, 0)`, empty/partial/full sets produce finite outputs and gradients (verified under `torch.autograd.detect_anomaly()`), actor/critic extractors and trunks are isolated, and save/load/resume reproduce actions and values across `forward`, `evaluate_actions`, `get_distribution`, and `predict_values`.
3. **Trainer / evaluator / provenance:** **Pass.** `--policy v31 --hand-cap 32` is enforced in CLI validation, resume flag checks, `check_effective_v3`, manifest provenance (`args`, `v3.policy`, `v3.module_sha256`, `engine.v2_digest`), update-boundary replay (`obs_sha256` hashes `hand_card (32,15)` and `hand_refs (436,6)`), and `v3_eval.py` (`ENV_ARGS`, `env_flags`, `identity.flags`, `v3_eval.json`, A7, hand-size stratification, and `hand_ref_overflow`).
4. **Launch scripts:** **Pass (for a 3-lane run), with minor prelaunch/monitoring gaps.** `supervisor_v31.sh`, `env.sh`, `guard_v31.sh`, and `install_run.sh` launch three copies immediately on AC power, resume dead copies from the newest `artifacts.jsonl`-verified `.zip` + `.resume.pkl` (skipping cut saves, stopping restarts on `Traceback`), drop `--stop-at` and nightly stops (keeping only a 7-day outer safety bound), halt everything on `logs/guard.STOPPED`, and run the 1,000-deal `V3_DEV` eval plus 5M–final 200-deal curve points at completion.

---

## Blockers

None.

---

## Other Findings (Ranked)

1. **`prelaunch_check.sh` skips the v3.1 recipe equality test it claims to run.**
   - `prelaunch_check.sh:16` runs `pytest -q tests/test_v3_trainer.py -k recipe_command_lines`, which matches only `test_recipe_command_lines_parse` (`RECIPE`, `ABLATION_A`, `ABLATION_A2`) and deselects `test_v31_recipe_is_a2_with_the_policy_and_hand_cap` (`test_v3_trainer.py:276`), contradicting `prelaunch_check.sh:4-5`.
   - **Fix:** Use `-k "recipe_command_lines or v31_recipe_is_a2"`.

2. **No lane-concurrency cap in `supervisor_v31.sh` if S1 picks 2 lanes over 3.**
   - `supervisor_v31.sh:68-78` launches every unfinished seed in `SEEDS="1 2 3"` concurrently. If the S1 lane smoke chooses 2 lanes (e.g. `TORCH_THREADS=4`, `NATIVE_THREADS=4`, matching the running `smoke_v31_B_s{1,2}`), running `supervisor_v31.sh` unchanged would start all 3 copies at once and oversubscribe the 15-core MacBook.
   - **Fix:** If S1 chooses 2 lanes, gate `launch`/`restart` on a `MAX_LANES` count of live copies (and skip `final_ok` copies so copy 3 starts automatically once one of the first two finishes).

3. **`hand_ref_overflow_total` is logged by the trainer but omitted from `hb.sh` and `gate_a6.sh`.**
   - `train_ppo_baseline.py:86-87` adds `hand/ref_overflow -> balatro/hand_ref_overflow_total` to `GATE_TOTAL_KEYS`, but neither `hb.sh:11` nor `gate_a6.sh:11` reads or prints it.
   - **Fix:** Print `hand_ref_overflow_total` in `gate_a6.sh` and append it after `dead_ends` in `hb.sh` (keeping `guard_v31.sh:36`'s `ref_overflow`/`subsampled` match intact if a >32-card hand should remain non-fatal).

4. **`V31Policy.hand_logits` re-encodes `obs["hand_card"]` over the full batch `B`.**
   - `v31_policy.py:244` calls `self.pi_features_extractor.encode("hand_card", hc)` on all `B` rows even though `V31Extractor.forward` already encoded `hand_card` and only hand-play rows (`b`) use it. Deterministically identical and harmless for correctness; only worth caching/slicing if S1 speed is tight against 200 steps/s.

5. **Minor provenance & hygiene nits.**
   - `train_ppo_baseline.py:666` checks `env.observation_space["hand_card"].shape[0]` in `check_effective_v3`; adding `[vec.hand_cap(i) for i in range(n)]` (matching `reward_mode` and `shop_visit_cap`) verifies the Rust side per env directly.
   - `v31_policy.py:131`, `:139` and `:155` omit `device=...` on `th.arange(...)` (fine for CPU-only Mac training, matching `v3_policy.py:136`, but would error on MPS/CUDA).
   - `guard_v31.sh:9` comment still references `install_night.sh` instead of `install_run.sh`.

---

## What I Checked / Could Not Check

- **Checked (read-only, 1 core):** Full diff `3b928da6..9bbb7132` across native Rust (`env.rs`, `native.rs`, `public.rs`, `py.rs`, `py_vec.rs`, `table.rs`, `types.rs`, `balatro_native/__init__.py`), Python env/routes (`v3_shapes.py`, `public_view.py`, `hand_features.py`, `compat_env.py`, `native_env.py`, `native_vec_env.py`, `evaluate.py`, `balatro_wrappers.py`, `rust_shop_state.py`, `rust_shop_panel.py`), policy (`v31_policy.py` vs `v3_policy.py`, `slot_head.py`, `scored_menu.py`, plus `jackdaw-env/src/observation.rs` col-0 center-key scaling for jokers/consumables/shop items), trainer/evaluator (`train_ppo_baseline.py`, `v3_train.py`, `v3_eval.py`), all v3.1 launch scripts diffed against A2's originals, and `test_v31_*.py`/`test_v3_*.py`.
- **Executed (read-only, `OMP_NUM_THREADS=1`, `-p no:cacheprovider`):**
  - `tests/test_v31_policy.py`, `tests/test_v31_policy_real.py`, `tests/test_v31_launch_e1.py`: **30 passed**.
  - `tests/test_v31_hand_cap.py`: **100 passed**.
  - `tests/test_v3_trainer.py -k "v31 or hand_cap or recipe_command_lines"` and `tests/test_v3_eval.py -k "hand_cap or hand_sizes or above_8"`: **15 passed, 1 skipped** (the pre-Track-N guard test).
  - Read-only Python probes: `V31Policy` all-empty entity sets and `pool` negative-value/empty-set backward pass under `torch.autograd.detect_anomaly()`, exact `menu_weights` init `[0.5, 0.5, 0, 0, 0]`, `recipe_args 1` diff against `V31`, `bash -n` on all `notes/decisions/v3/v31/*.sh`, and `ps -o comm=` matching `python` on the live `uv` Python smoke processes.
- **Could not check:** Final S1 speed/RSS numbers (the 2-lane smoke `smoke_v31_B_s{1,2}` was still running during review, observed at ~2.17 GB RSS/lane); running `dryrun.sh` or `golden_v123.py` (skipped to avoid extra CPU load / writing files during the live smoke; verified by code inspection and `launch_log.tsv`); uncommitted working-tree edits made after `9bbb7132` were excluded.

---

## Score: **9 / 10** for "launch once the speed smoke passes"

The implementation cleanly satisfies all Step 1 council amendments and Amendment 3 (`hand_cap=32`, sentinel `33`), with thorough route parity, determinization, policy invariance, resume replay, and official-wheel evaluation tests all passing. Fixing Finding 1 (`prelaunch_check.sh:16` `-k` filter), adding `hand_ref_overflow_total` visibility to `hb.sh`/`gate_a6.sh` (Finding 3), and adding a `MAX_LANES` cap in `supervisor_v31.sh` if S1 selects 2 lanes (Finding 2) would raise this to **9.5 / 10**.
