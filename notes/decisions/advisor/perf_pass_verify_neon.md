# Performance Pass Independent Verification (Gemini 4 Neon, 18 Dec 2026)

Independent read-only verification of `perf-pass` (`f1009eb2..2c1b9b97`, Package A) and the proposed Package B (`notes/decisions/v3/perf_pass/design.md` + scratch prototype `bench_pkgB.py`), plus a full audit of all reported numbers.

- **Verdict on Package A (`2c1b9b97`):** **PASS** (with 2 minor non-blocking notes). Strictly bit-identical training (`0.0` diff) and byte-identical evaluation (`IDENTICAL`), all hard invariants preserved, all 8 Astra design-review blockers cleanly addressed in code.
- **Verdict on Package B (prototype):** **ALGEBRAICALLY EXACT & SOUND** (`float64` `gradcheck` passes; `~1e-15` relative error vs dense reference). **Needs 5 concrete fixes** before landing in tracked code (none architectural).
- **Recommendation for the owner:** **Option (a) — Keep Package A + Package B** (after applying the 5 fixes below and running clean apples-to-apples interleaved benchmarks).

---

## 1. Hard Invariants & Test Checks (Verified Directly on `.venvs/py-j130`)

| Check | Result | Evidence |
|---|---|---|
| `public_view.digest()` | **PASS** | `ba50e1b769a765ba650aa894289d0a41ed4853210969e2133f03d46a11f625cd` (exact match) |
| `native_eval.code_pins()` & `native/` | **PASS** | `git diff --name-only f1009eb2..2c1b9b97 -- scripts/native_eval.py scripts/joker_order_check.py native/` is empty; pins unchanged (`native_eval.py: bfd5239a...`, `joker_order_check.py: 6ccb82b5...`) |
| `scripts/gzip_data_csv.py check` | **PASS** | `every shop_baseline CSV is gzipped, no pairs, no temp files` |
| No scripted play anywhere | **PASS** | Zero changes to game logic, observations, masks, rewards, or action selection |
| Pytest (11 relevant suites) | **PASS** | `335 passed, 4 skipped, 0 failed` (`test_ao_rule`, `test_data_csv_gz`, `test_v3_play`, `test_v3_eval`, `test_crash_capture`, `test_native_eval`, `test_v3_policy_refs`, `test_rs_slot_head`, `test_v31_policy`, `test_v31_hand_cap`, `test_v3_trainer` incl. `--resume` replay) |
| `_slot_features_fast` vs `slot_features` | **PASS** | `th.equal == True` (`max_diff = 0.0`) across all 36 layouts |
| `V3RolloutBuffer` vs SB3 | **PASS** | Exact match on all observations, masks, actions, values, log_probs, advantages, returns (env-order `values`/`returns` identical) |
| Eval byte-identity (`equiv.py compare`) | **PASS** | `IDENTICAL` for both `eval_base_c1` vs `eval_pkgA_w1` (`5,541,477` chars JSONL, `5,476,717` chars `results.json`) and `eval_base_c4` vs `eval_cap_w4` |

---

## 2. Package A Code Review (`git diff f1009eb2..2c1b9b97`)

All 10 changed/added scripts were read line by line (`blind_recorder.py`, `crash_capture.py`, `machine.py`, `slot_head.py`, `train_ppo_baseline.py`, `v3_buffer.py`, `v3_eval.py`, `v3_play.py`, `v3_policy.py`, `v3_train.py`).

### Astra Design-Review Blockers (`perf_pass_design_astra.md`) — All Resolved
- **Blockers 1 & 2 (menu slicing gradient & `V31Policy` width):** Dropped; `scripts/scored_menu.py` is untouched.
- **Blocker 3 (direct masked argmax vs `MaskableCategorical.mode()`):** Dropped; SB3's exact greedy path is untouched.
- **Blocker 4 (stale `_cached_shop_rows` across calls):** Properly scoped inside `try/finally` in `V3Policy.forward()` and `V3Policy.evaluate_actions()`, cleared on `_bias_inputs()` and on consumption in `V3CriticExtractor.pool_rows()` and `V3Policy._logits_from_latent()`. Standalone `extract_features()` never populates the cache (`_cache_shop_rows` defaults `False`).
- **Blocker 5 (skipping `preprocess_obs`):** Dropped; single `preprocess_obs` call preserved, `test_v3_policy_refs.py` passes. Also verified `shop_rows()` works directly on `uint8` `shop_refs` in PyTorch 2.14.1.
- **Blocker 6 (`layout_tables()` return arity):** Preserved `(sel, kind)`; derived tensors live in `_fast_layout_tables()`.
- **Blocker 8A (`explained_variance` float32 order):** `V3RolloutBuffer.get()` still calls `swap_and_flatten` on the small scalar arrays (`actions`, `values`, `log_probs`, `advantages`, `returns`), so `explained_variance` is bit-identical to SB3.
- **Blockers 7 & 8B:** Pertain to Package B (reviewed in Section 3 below).

### Eval Helpers & Wrappers
- `v3_play.py`: `item_from_dict`, `_set_from_dict`, `_round_interest_d`, `_event_from_dict`, and `_count_action_from_dict` match `rust_shop_state.card()` / `rust_view.adapt()` / `round_interest(..., rental_paid=True)` field-for-field. Reading `obs["v3"][V3_HAND]` for `cards_over_8` when `size <= 8` is exact because `obs["v3"][V3_HAND]` clips at 16 (`> 8`).
- `v3_eval.py`: `MechanicsWrapper` area mapping (`shop_booster`, `consumables`, `shop_jokers`, `shop_vouchers`) matches `rust_shop_state.AREAS`.
- `blind_recorder.py`: On `RunFace`, `self._snap()["sim"]["last_score"]` is identical to `FaceGame.view("last_score")` (`scripts/native_eval.py:61-64`) while reusing the per-step snapshot memo.
- `crash_capture.py`: On `RunFace`, `_pre()` uses `(rw.native.episode_count, rw.native.step_count, rw._phase())` and `_capture()` preserves `candidate` logic when `state_hash` is absent from `pre`.
- `v3_train.py`: `RecordingNativeVecEnv` keeps one line-buffered handle (`buffering=1`), flushes in `env_record()` and `replay()`, and closes in `close()`.
- `v3_buffer.py`: `FastVecNormalize` skips `copy.deepcopy(obs)` when `not self.norm_obs`; verified safe for `NativeVecEnv` and `LateStartLayer` (both return newly allocated arrays).

### Non-Blocking Notes on Package A
1. **`train_ppo_baseline.py:235-237` (`2c1b9b97`) sets `VECLIB_MAXIMUM_THREADS=1` unconditionally whenever `--torch-threads` is nonzero.** That helps multi-copy parallel runs (`425 -> 512 steps/s` on 6 copies) by preventing Accelerate thread oversubscription, but **slows 1-copy training** by ~3–15% depending on setup (see Section 4). Consider making it conditional or explicitly documenting the single-copy vs multi-copy trade-off.
2. **`V3RolloutBuffer.add()` (`scripts/v3_buffer.py:405-406`):** Because `reset()` reuses `self.action_masks` without refilling `True`, a caller passing `action_masks=None` on rollout 2+ would retain stale masks from rollout 1. Not hit by `MaskablePPO` (which always passes `action_masks`), but adding `else: self.action_masks[pos] = True` closes the edge case cleanly.

---

## 3. Package B Verification (`bench_pkgB.py` + `design.md`)

### B1: `DensePreProjSlotHead` Forward & Backward Algebra
Checked every weight slice (`w_sum [0:15]`, `w_max [15:30]`, `w_sel [30:47]`, `w_kept [47:64]`, `w_lay [64:67]`, `w_menu [67:72]`, `w_lat [72:200]`), biases `b1, b2`, `m_valid = (kind > 0)`, and the backward tanh derivative `dh.mul_(h_flat.mul(h_flat).neg_().add_(1.0))` (safe: `h_flat.mul(h_flat)` allocates a new tensor before `.neg_().add_(1.0)`, so saved `h` is not mutated).

Direct numerical verification vs the untouched dense `SlotHeadPolicy.slot_term` across varied layouts (`lay_i` covering empty/partial/full hands and play/discard combinations):
- **Float64 comparison vs dense reference:**
  - `out max_abs = 3.38e-14`
  - `grad_latent`: `rel = 4.68e-15` (`max_abs = 3.41e-13`)
  - `grad_w1`: `rel = 2.33e-15` (all 7 slices `gw_sum..gw_lat` `max_abs <= 2.49e-13`)
  - `grad_b1`: `rel = 2.75e-15`, `grad_w2`: `rel = 1.01e-15`, `grad_b2`: `0.0`
- **`torch.autograd.gradcheck(DenseFn64, ..., fast_mode=True)`:** **`True` (PASS)**.
- **Float32 single-batch comparison:** `out max_abs = 3.62e-5`, gradient rel diffs `7e-7` to `5.6e-6` — pure float32 BLAS reduction-order rounding.

### Why `max_abs_diff = 1.26e-4` Appeared After 16,384 Steps
Independently isolated at **8,192 steps** (1 full rollout + 5 epochs × 4 minibatches = 20 Adam updates) against Package A reference (`NO_AO`, seed 1):
- **B2-only (`mb=512`):** `max_abs_diff = 1.192e-7` (`1 ULP` of 1.0), `acts_eq = True`.
- **B1 + B2 (`DensePreProjSlotHead` + `mb=512`):** `max_abs_diff = 1.192e-7` (`slot_head.2.weight` diff `3.8e-8`), `acts_eq = True`.
- **At 16,384 steps (rollout 2):** Top diffs are `action_net.weight = 1.258e-4`, `action_net.bias = 2.81e-5`, `policy_net.1.weight = 1.91e-5`, `slot_head.2.weight = 1.14e-5`.

**Conclusion:** The `1.26e-4` jump between 8k and 16k steps (and `deals_sha` divergence by 49k steps) is **not a bug**. After rollout 1, a `~1e-7` float32 rounding difference nudges action probabilities by `~1e-7`, which flips a single stochastic `torch.multinomial` draw during rollout 2 (`8,192..16,384`), causing standard chaotic RL trajectory divergence. The underlying math is 100% identical to baseline.

### B2: `V3MaskablePPO.train()` & Checkpoint Compatibility
Compared `V3MaskablePPO.train()` line by line against installed `sb3_contrib` 2.9.0 `MaskablePPO.train()`:
- Advantage normalization runs once over the full 2,048-sample minibatch (exact SB3 semantics).
- Loss accumulation scales each microbatch by `1 / bs` (`(pg_per.sum() + ent_coef * ent_per.sum() + vf_coef * vf_per.sum()) / bs`), yielding exact full-minibatch gradient accumulation (up to float32 summation order).
- Detached per-sample terms (`log_ratio`, `ratio`, `pg`, `vf`, `ent`) are concatenated in sample order and reduced once across the full 2,048 minibatch before `target_kl` checking and logging (cleanly resolves Astra Blocker 8B).
- **Save/load cross-compatibility tested directly:**
  - `MaskablePPO.load(V3MaskablePPO.zip)` -> **OK** (`v3_play.py:313` works unchanged).
  - `V3MaskablePPO.load(V3MaskablePPO.zip)` -> **OK** (preserves `microbatch_size`).
  - `V3MaskablePPO.load(MaskablePPO.zip)` -> **OK**, *but* defaults `microbatch_size` to `512` unless explicitly overridden to `0` for pre-B checkpoints!

### 5 Required Fixes Before Shipping Package B
1. **Fix `menu is None` call in `fast_train_slot_term` (`bench_pkgB.py:112`):** Call `ScoredMenuPolicy._bias_inputs(self, obs)` (matching `scripts/slot_head.py:163`), **not** `self._bias_inputs(obs)`. On `V3Policy`, `self._bias_inputs(obs)` mutates `self._shop_obs`, `self._slot_obs`, and clears `self._cached_shop_rows`.
2. **Remove hardcoded `64` and `436` in `DensePreProjSlotHead.backward` (`bench_pkgB.py:80,86`):** Use `h.shape[-1]` and `slot_head.N_SLOTS` instead of literals `64` and `436`.
3. **Guard `V3MaskablePPO.train()` buffer type & `target_kl` cleanup:** Fall back to `super().train()` if `not isinstance(buf, V3RolloutBuffer)` (since lines 149–152 only `swap_and_flatten` scalar arrays), and call `self.policy.optimizer.zero_grad(set_to_none=True)` when `target_kl` early-stops so stale accumulated `.grad` buffers don't linger.
4. **Safe `--resume` and `v3_eval.py` manifest contract (Astra Blocker 7):**
   - `train_ppo_baseline.py` must use `V3MaskablePPO` on both fresh start and `load_for_resume` for v3 runs.
   - When resuming a pre-B checkpoint whose saved `data` / `manifest.json` has no `microbatch_size`, default to `microbatch_size=0` (or explicit CLI flag) so pre-B runs don't silently change update arithmetic.
   - If a CLI flag (e.g. `--microbatch-size`) is added to `train_ppo_baseline.py`, add it to `TRAIN_ARGS` in `scripts/v3_eval.py:255` — otherwise `v3_eval.py` will refuse to evaluate any trained copy (`manifest_arm` rejects unknown manifest args).
5. **Add Package B tests:** Float64 `gradcheck` + dense equivalence test for `DensePreProjSlotHead`, eval-mode dense-path guarantee test, and a split-minibatch (`batch_size > microbatch_size`) uninterrupted-vs-resumed exact continuation test in `tests/test_v3_trainer.py`.

---

## 4. Audit of All Reported Numbers (`design.md` & Owner Summary)

### Numbers Verified Accurate Against Raw Logs
- **`design.md` Section 1 baseline & profile:** `49,152 / 60.515s = 812.2 steps/s`; `5,424.5 MiB = 5.30 GiB`; every profiling percentage (`68.0%`, `41.3%`, `34.0%`, `23.3%`, `4.5%`, `31.7%`, `18.0%`, `11.4%`, `9.1%`, `0.8%`, `1.5%`) matches `dt / 58.76s`. Buffer math (`shop_refs` 288 -> 72 MiB, `5× menu*` 360 -> 68.1 MiB, `shop_base` 126 MiB, `action_masks` 72 -> 18 MiB) checks out.
- **Individual training rows match raw task logs:**
  - Baseline 1-copy (`task-125`): `812.2 steps/s`, peak `5,424.5 MiB`, `weights_sha = ac63d0a89ae0e2a4`, `deals_sha = 6d94b3e260d0fcf5`.
  - Package A 1-copy (`task-202`, at `8560d483`): `906.6 steps/s` (`+11.6%`), peak `4,617.5 MiB` (`-14.9%`, `-807 MiB`), **identical** `weights_sha` (`ac63d0a89ae0e2a4`) and `deals_sha` (`6d94b3e260d0fcf5`) at 49,152 steps, and `max_abs_diff = 0.0` at 16,384 steps.
  - Package A+B 1-copy `mb=512` (`task-226`): `1,005.8 steps/s` (`+23.8%`), peak `1,348.2 MiB` (`-75.1%`).
  - Package A+B 3-copy `mb=256 VECLIB=1 OMP=1` (`task-233`, 32,768 steps): per-copy `[691.8, 688.7, 681.8]`, mean `687.4`, wall `49.28s` -> total `1,994.6 steps/s`; RSS `[947.8, 1141.9, 751.6]` -> sum `2,841.3 MiB`.
  - Package A+B 6-copy `mb=256 VECLIB=1 OMP=1 nt=2` (`task-233`, 32,768 steps): per-copy `[514.9, 511.5, 512.5, 509.5, 514.2, 509.7]`, mean `512.1`, wall `65.98s` -> total `2,979.6 steps/s` (`496.6 steps/s/copy` incl. ~2s startup); RSS `[977.8, 1008.2, 761.7, 875.4, 941.2, 1086.8]` -> sum `5,651.1 MiB`.
- **Eval rows match raw logs:** 1w `24.76s -> 14.76s` (`2.02 -> 3.39 games/s`, `1.68×`); 4w `10.00s -> 5.08s` (`5.00 -> 9.84 games/s`, `1.97×`); 8w `4.08s` (`12.24 games/s`, `734.4 games/min`, unrounded `dt ≈ 4.085s`).

### Discrepancies & Caveats Found in the Audit (Important for the Owner)
1. **Confounded `VECLIB_MAXIMUM_THREADS=1` / `mb` comparison across rows of the training table:**
   - Row 2 (`Package A`, `906.6 steps/s`, labeled `committed 2c1b9b97`) was measured at `8560d483` **without** `VECLIB_MAXIMUM_THREADS=1` (via `bench_train.py`, which does not invoke `train_ppo_baseline.main()`). When `VECLIB=1 OMP=1` was enabled (`task-237`), Package A 16k dropped from `871.1` to `841.5 steps/s` (`-3.4%`).
   - Row 3 (`Package A+B`, `1,005.8 steps/s`, `+23.8%`) was measured at `mb=512` **without** `VECLIB=1`. Under the `mb=256, VECLIB=1, OMP=1` config used in Rows 4 & 5, 1-copy Package A+B was **`846.9 steps/s` (`+4.3%` vs baseline, peak `1,108 MiB`)**, not `1,005.8` (`+23.8%`).
   - Conversely, on 6 copies, `mb=512` without `VECLIB=1` got only `425.2 steps/s` per copy (`7,949 MiB` total), whereas `mb=256` with `VECLIB=1` jumped to `512.1 steps/s` (`5,651 MiB` total).
   - **Takeaway:** `VECLIB=1` is a huge win for 3–6 parallel copies (`+20%`), at a cost of slower 1-copy runs. The final interleaved benchmark should test the exact committed settings apples-to-apples for 1, 3, and 6 copies.
2. **The `495 steps/s` 6-copy bar (decision row 59) is not yet formally passed:**
   - Decision row 59 requires a **10-minute speed trial** at `>= 495 steps/s` per copy before pairing two 3-copy versions per night.
   - The measured `512.1 steps/s` (`496.6` wall-clock including startup) was over only **32,768 steps (~64 seconds)** — a `3.4%` margin above `495` that could narrow under 10-minute MacBook thermal load. A real 10-minute 6-copy trial is still needed before scheduling 2 versions/night.
3. **Minor unit/arithmetic nitpicks:**
   - Binary vs decimal GB: `ru_maxrss / 1024²` gives `MiB`. So `5,651 MiB` is `5.52 GiB` (reported as `5.65 GB`), and baseline `5,425 MiB` is `5.30 GiB` (reported as `5.42 GB`).
   - `design.md:25` transient tensor estimates for `B=1600` (`523 / 293 / 167 MB`) are slightly below exact `MiB` (`532 / 319 / 170 MiB`); immaterial to the design.

---

## 5. Verdict & Recommendation: Option (a) vs Option (b)

**Recommendation: Option (a) — Keep Package A + Package B** (with the 5 fixes in Section 3 applied before merging).

**Plain-language reasoning:**
1. **RAM is the binding constraint on the 24 GB MacBook.** Under Package A alone, each training copy peaks at `4.6 GiB` — 3 copies already consume `13.5 GiB` (tight alongside macOS), and 6 copies (`~27 GiB`) cannot fit without swap thrashing and tripping the swap guard. Package B cuts per-copy peak memory by **~4–5×** (`~0.9–1.3 GiB` per copy; 6 copies together use `5.5 GiB`, barely more than a single baseline copy). That unlocks both 6-copy confirmatory runs (decision D7) and potentially two 3-copy versions per night.
2. **The numerical difference is scientifically harmless.** Evaluation still runs the untouched dense path (`100%` byte-identical, verified across all 5.54M chars). In training, `DensePreProjSlotHead` + `V3MaskablePPO` computes the exact same mathematical formula (`~1e-15` error in `float64`, `gradcheck` passes). The `1.26e-4` weight difference after 16k steps comes purely from float32 addition order nudging a stochastic action sample — identical in nature to changing PyTorch thread counts or CPU BLAS versions, and negligible compared to normal training-seed variance.
3. **Low implementation cost, clean rollback.** All 5 required fixes are small, localized, and directly testable via unit tests + a split-minibatch resume round-trip test.
