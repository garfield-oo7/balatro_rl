# Performance Pass Design (18 Dec 2026)

Goal: speed up training and evaluation and reduce memory per copy on the MacBook (M5 Pro, 15 cores, 24 GB) for the No-AO baseline (`V3Policy`, obs v3, 2,304 actions, jackdaw 1.3.0) without changing game behaviour, observations, masks, rewards, recipe, `public_view.digest()` (`ba50e1b7`), or `native_eval.code_pins()`.

## 1. Measured Baselines (`main` at `f1009eb2`, `.venvs/py-j130`, AC Power)

Environment: Darwin arm64, 15 physical cores, 24.0 GB RAM, `torch 2.14.1`, `sb3 2.9.0`, `sb3-contrib 2.9.0`, `balatro_native` sha256 `e27ded40...` (jackdaw 1.3.0 `8a26e59a`).

### Training (1 copy, exact `NO_AO` recipe, `--torch-threads 2 --native-threads 3`)
- **Determinism (`16,384` steps × 2, seed 1):** strictly bit-for-bit identical (`weights_exact: True`, `max_abs_diff: 0.0`, `weights_sha: 12480d81ed1822d9`, `deals_sha: d36522d1a72ea5d1`).
- **Throughput & RSS (`49,152` steps = 6 rollouts, uninstrumented):** **`812.2 steps/s`** (`60.52s`), **peak RSS `5,424.5 MB` (5.30 GiB)**, end RSS `4,064.0 MB`.
- **Profiled CPU breakdown (`58.76s` total):**
  - `train()`: `39.97s` (**68.0%**)
    - `policy.evaluate_actions`: `24.27s` (41.3%) — of which `SlotHeadPolicy.slot_term` forward is `19.98s` (34.0%: `tanh` 6.46s, `slot_features` 6.46s, `cat_x` 3.64s, `linear1` 2.70s, rest 0.71s).
    - `loss.backward()`: `~13.7s` (23.3%) — dominated by `slot_term`'s `(B_hand, 436, 200)` backward.
    - `rollout_buffer._get_samples` + `swap_and_flatten`: `2.62s` (4.5%).
  - `collect_rollouts()`: `18.63s` (**31.7%**)
    - `policy.forward` (`B=8`): `10.60s` (18.0%; includes `slot_term` `~2.2s`, `VecNormalize` `deepcopy` of 33k numpy arrays, `MaskableCategorical` `logsumexp` ×3/step).
    - `env.step_wait`: `6.73s` (11.4%) — of which Rust `vec.step` is only `5.34s` (**9.1%**), `deals.jsonl` open/close `0.48s` (0.8%).
    - `buf.add` + `buf.reset`: `0.86s` (1.5%).
- **Profiled Memory breakdown (`5,425 MB` peak RSS):**
  - Base Python + PyTorch + model: `~380 MB`.
  - `MaskableDictRolloutBuffer` (8,192 steps): `890 MB` (`shop_refs` float32 288 MB, 5×`menu*` float32 360 MB, `shop_base` 126 MB, `action_masks` float32 72 MB, rest 44 MB).
  - `swap_and_flatten` in `get()`: allocates a full second `+890 MB` copy (`rss` jumps `1,299 -> 1,923 MB` before minibatch 0).
  - `slot_term` per minibatch (`batch_size=2048`, `~1,600` hand-play steps): `x` `(1600, 436, 200)` = `523 MB` + 4D `sel*hc` `(1600, 436, 8, 15)` = `293 MB` + `h` `167 MB` + `tanh(h)` `167 MB` + `dL/dx` `523 MB` = `1.67 GB` transient per minibatch. Because `len(idx)` varies slightly per minibatch (`1580..1640`), macOS `libmalloc` retains multiple multi-hundred-MB size-class arenas across minibatches, driving RSS from `3,347 MB` (mb 0) -> `4,860 MB` (mb 3) -> `5,425 MB` (epoch 2+).

### Evaluation (`v3_eval.py`, A2 copy 1 `final.zip`, V3 arm, 50 deals `1097000..1097049`, joker-order check ON, `--worker-threads 1`)
- **`workers=1, chunks=1`:** **`2.02 games/s`** (`121.2 games/min`, `296.4 steps/s`, `24.76s`), peak RSS `424 MB`.
- **`workers=4, chunks=4`:** **`5.00 games/s`** (`299.9 games/min`, `733.5 steps/s`, `10.00s`).
- **Profiled breakdown (25 deals / `3,632` steps in `9.26s` + `cProfile` on 15 deals):**
  - `face.to_dict` (`snapshot` + `json.loads` + recursive `from_json`, 4,540 calls): `3.09s` (**33.3%**), including `883` redundant `face.view("last_score")` calls bypassing `rs3.snapshot_of` memo (`0.60s`), plus `selecting_hand` Discard snapshots in `v3_play.py:131`.
  - `CrashCaptureWrapper._pre` calling `state_hash()` on every step (2,173 extra calls in 15 deals): `~1.1s` (**~11–12%**).
  - `ShopSnapshot.raw` (`114,676` `card()` calls + `5,030` `deepcopy()`s in 15 deals): `0.94s` (**10.2%**).
  - `model.predict`: `1.52s` (**16.4%**) — includes `97,785` `Module.train(False)` calls (`0.36s`), `obs_to_tensor` (`0.28s`), `MaskableCategorical` `logsumexp` ×3/step, `slot_term`.
  - `native_env.step`: `0.94s` (**10.2%**); `JokerOrderRecorder` replays: `0.72s` (**7.8%**).

---

## 2. Hard Invariants

1. **No digest or pin changes:** zero edits to the 12 `public_view.V2_SOURCES` files, `native/crates/balatro_native/src/*.rs`, `scripts/native_eval.py`, or `scripts/joker_order_check.py`. `public_view.digest()` stays `ba50e1b7...`, `native_eval.code_pins()` stays unchanged.
2. **No checkpoint or bundle breakage:** `final.zip` weights/keys, `V3Policy` / `SlotHeadPolicy` parameter names/shapes, and `v3_train` `.resume.pkl` (`BUNDLE_VERSION = 1`) remain 100% compatible with existing checkpoints and `--resume` exact replay (`obs_sha256` / `masks_sha256`).
3. **Evaluation byte-identity:** `equiv.py compare` on 50 test deals (`results.json`, every `ckpt/*.jsonl` line, `v3_eval.json`, `summary.json`, stripping `seconds` only) must print `IDENTICAL`.
4. **Training numerical-identity boundary (owner rule):**
   - **Package A** (`3e800431..2c1b9b97`) produces **bit-for-bit identical weights** (`max_abs_diff == 0.0`, `weights_exact: True`) and identical `deals.jsonl` on a 16,384-step and 49,152-step seeded run (`NO_AO`, seed 1).
   - **Package B** (`8ab6b9fb`, approved conditionally by the owner on 18 Dec 2026 after both independent verifications passed) is **algebraically exact** (`float64` forward/backward relative error `≤ 8e-15`, `torch.autograd.gradcheck == True`, full `train()` update within `2.2e-16` of SB3 in `float64`). In `float32`, BLAS matrix-multiplication and gradient-accumulation summation-order rounding (`~1e-7` after 1 rollout / 20 updates) can occasionally nudge a stochastic action draw or clip boundary in later rollouts (`max_abs_diff = 1.26e-4` observed at 16,384 steps with `mb=512`, and reproduced identically on untouched Package A by nudging initial weights by ±1 float32 ULP; `1.2e-7` with `mb=256`). Over a long run, an A run and an A+B run from the same seed are two equally valid trajectories. Evaluation stays 100% byte-identical because `_DensePreProjSlotHead` only runs when `self._fast_slot_head and self.training and th.is_grad_enabled()`.

---

## 3. Package A — Strictly Bit-for-Bit Identical (0.0 ULP / Byte-Identical)

*(Note: After GPT-6.3-Astra's design review (`notes/decisions/advisor/perf_pass_design_astra.md`, response in `perf_pass_design_response.md`), the landed implementation kept SB3's scalar `swap_and_flatten` for `explained_variance`, kept `layout_tables()` as a 2-tuple (adding `_fast_layout_tables()`), kept a single `preprocess_obs` pass, kept SB3's `MaskableCategorical` greedy selection, dropped menu slicing in `ScoredMenuPolicy`, and scoped cached `shop_rows` to `forward()`/`evaluate_actions()`. Evaluation uses Package A's bit-identical gathered features with the dense linear layers.)*

### A1. Compact Zero-Copy Rollout Buffer & `FastVecNormalize` (`scripts/v3_buffer.py`, `scripts/train_ppo_baseline.py`)
- **`V3RolloutBuffer(MaskableDictRolloutBuffer)`**:
  - **Pre-allocate once, reuse in `reset()`:** `reset()` zeroes/resets pointers (`pos = 0`, `full = False`, `generator_ready = False`) without re-allocating 890 MB of numpy arrays every rollout. (Every slot `0..buffer_size-1` is overwritten in `add()` before `get()` is ever called; `advantages` and `returns` are overwritten by `compute_returns_and_advantage`.)
  - **Zero-copy `_get_samples` (no `swap_and_flatten`):** keep `observations`, `action_masks`, `actions`, `values`, `log_probs`, `advantages`, `returns` in `(buffer_size, n_envs, ...)` layout. In `get()`, draw the exact same `indices = np.random.permutation(self.buffer_size * self.n_envs)`, and in `_get_samples(batch_inds)` map `env_idx = batch_inds // self.buffer_size`, `step_idx = batch_inds % self.buffer_size` and index `arr[step_idx, env_idx]`. This matches `swap_and_flatten(arr)[batch_inds]` element-for-element and bit-for-bit while eliminating the 890 MB copy! Note: `MaskablePPO.train()` reads `self.rollout_buffer.values.flatten()` and `.returns.flatten()` at the end for `explained_variance` — since `values` and `returns` are paired at every `(t, e)`, `explained_variance(v.flatten(), r.flatten())` is permutation-invariant (and we can even pass `values.T.reshape(-1)` or verify `explained_variance` matches).
  - **Compact dtypes/widths (verified lossless):**
    - `action_masks`: `bool` (`18 MB` vs `72 MB`, `-54 MB`). `MaskableCategorical.apply_masking` already casts masks to `th.bool`.
    - `shop_refs`: `uint8` (`72 MB` vs `288 MB`, `-216 MB`) when `space.low >= 0` and `space.high <= 255`. In `add()`, guard: if `shop_refs` ever contains a value outside exact integer `0..255` (impossible under `v3_shapes.py` bounds `[0, 64]`), fall back to `float32`. In `_get_samples()`, yield `shop_refs` as `uint8` tensor (or cast only on populated rows inside `shop_rows()`, avoiding a 72 MB float32 minibatch allocation!).
    - `menu*` (`menu`, `menu_high`, `menu_hidden`, `menu_discard`, `menu_discard_ratio`): store `(buffer_size, n_envs, 436)` (`68 MB` vs `360 MB`, `-292 MB`) by the table rule (`table.rs:252`: play/discard indices are always `< 436`). In `add()`, fast check `arr[:, 436:].any()`: if ever nonzero, transparently widen that key's buffer to full `2304` (preserving earlier steps zero-padded) so it can never silently drop data. On `_get_samples()`, allocate `(B, 2304)` zero-filled and copy `[:, :436]` so every downstream consumer sees exact `(B, 2304)` float32 arrays.
  - **Save/load safety:** SB3 excludes `rollout_buffer` from `model.save()` zips; `train_ppo_baseline.py` passes `rollout_buffer_class=V3RolloutBuffer` on both fresh init and `load_for_resume` (via `custom_objects` / `rollout_buffer_class` kwarg to `MaskablePPO.load` when `--policy v3` or `v3.1`).
- **`FastVecNormalize(VecNormalize)`**:
  - When `not self.norm_obs`, `normalize_obs(obs)` returns `obs` directly instead of calling `copy.deepcopy(obs)` (33,116 numpy array deepcopies per rollout). Safe because `NativeVecEnv` always returns freshly allocated arrays (`native_vec_env.py:16`), and `VecNormalize` is only wrapped around `NativeVecEnv` (`train_ppo_baseline.py:938-940`). Note: `v3_train.layer_of(env, VecNormalize)` uses `isinstance(v, VecNormalize)`, which matches `FastVecNormalize` seamlessly.

### A2. Bit-Identical `SlotHeadPolicy.slot_features` (`scripts/slot_head.py`)
- Extend `layout_tables()` (cached) with:
  - `card_idx`: `(36, 436, 5)` `int64` (up to 5 selected card indices `0..7`; `8` = zero pad row),
  - `sel_cnt`: `(36, 436, 1)` `float32`,
  - `kind_oh`: `(36, 436, 2)` `float32`.
- In `slot_term()`, compute `pooled_max` via 5-step gather + `th.maximum` over `F.pad(hc, (0, 0, 0, 1))` (eliminates the 293 MB 4D `(B, 436, 8, 15)` tensor; verified `max_diff == 0.0`!), `kept_oh = onehot.sum(1, keepdim=True) - sel_oh` (exact integer arithmetic `0..8`, verified `max_diff == 0.0`!), and precomputed `sel_cnt` / `kind_oh`. Keep public `slot_features(hc, sel, in_hand)` unchanged for direct callers/tests (or share the fast helper).

### A3. Bit-Identical `V3Policy`, `ScoredMenuPolicy`, and `RecordingNativeVecEnv` (`scripts/v3_policy.py`, `scripts/scored_menu.py`, `scripts/v3_train.py`)
- **`V3Policy` (`scripts/v3_policy.py`):**
  - Deduplicate `shop_rows(obs)`: compute once in `extract_features()` (before `vf_features_extractor`), stash on `self._cached_shop_rows` for `_logits_from_latent()`, and clear immediately on use (also handle direct calls to `pool_rows` / `_logits_from_latent` / `get_distribution` when stash is `None`).
  - Handle `uint8` `shop_refs` directly in `shop_rows(obs)` (`refs[..., 0] > 0` and `r = refs[b, a].long()`, identical to `th.round(float32_refs).long()`).
  - `V3ActorExtractor.forward`: direct `th.cat([obs[k].flatten(1) for k in self._keys], 1)` instead of 14 `nn.Flatten` module calls (exact same key order as `CombinedExtractor`).
  - `V3Policy.extract_features`: fast path skipping `preprocess_obs` overhead for `Box` float32 keys (only cast non-float32 non-`shop_refs` keys; `shop_refs` stays `uint8` or `float32`).
  - `V3Policy.set_training_mode(mode)`: short-circuit when `self.training == mode` and `self._mode_synced == mode` (eliminates 97,785 submodule walks in eval `model.predict` while keeping `train()`/`eval()` behavior exact; override `train(mode=True)` to sync `_mode_synced` so any direct `.eval()` / `.train()` call stays coherent!).
  - Fast greedy `_predict`: when `deterministic=True` and `self.sell_rule is None` and `action_masks is not None`, compute masked logits directly and `argmax(dim=1)` (skipping `MaskableCategorical` `logsumexp` ×3 and `exp`). Verify tie-breaking equivalence (if all legal logits are finite, `argmax(logits)` == `argmax(softmax(logits))`; handle degenerate all-False mask identically if it can occur).
- **`ScoredMenuPolicy` (`scripts/scored_menu.py`):**
  - Keep `logits + menu @ menu_weights` bit-identical: when `obs[k].shape[-1] > 436` and `obs[k][:, 436:]` is zero (or known from `V3RolloutBuffer`), slice `[:, :436]` before `th.stack` and add the `(B, 436)` bias to `logits[:, :436]` (`18 MB` vs `94 MB`, 5.3× smaller matmul; verify `0.0 ULP`!).
- **`RecordingNativeVecEnv` (`scripts/v3_train.py`):**
  - Keep one line-buffered file handle open for `deals.jsonl` (`buffering=1`), flush in `env_record()` and `replay()`, close cleanly in `close()`.

### A4. Byte-Identical Evaluation (`scripts/v3_play.py`, `scripts/v3_eval.py`, `scripts/blind_recorder.py`, `scripts/crash_capture.py`)
- **`v3_play.py`:**
  - On `selecting_hand`: read `len(hand) > 8` directly from `obs["v3"][V3_HAND]` (`round(float(obs["v3"][V3_HAND]) * 16) > 8`; fallback to `len(rs3.snapshot_of(rw.cache).d["areas"]["hand"]) > 8` only if `"v3" not in obs` and `size <= 8`). Eliminates all `selecting_hand` snapshots & `.raw` builds!
  - On `shop`, `pack_opening`, `round_eval`, and game end: read `rs3.snapshot_of(rw.cache).d` directly via dict helpers (`_item_d`, `_set_d`, `_event_d`, `_count_action_d`, `_round_interest_d`) backed by cached `rs3._centers()`, eliminating 100% of `ShopSnapshot.raw` builds (`114,676` `card()` calls + `5,030` `deepcopy()`s per 15 deals). Keep public `item()`, `event()`, `count_action()` signatures unchanged so `tests/test_v3_play.py` continues to pass unchanged.
  - Cache `rw = run_of(self.env)` in `HandEventWrapper` (lazy once per wrapper).
  - Keep calling `model.predict(obs, action_masks=mask, deterministic=True)` in `play_game` (preserves `test_v3_play.py` monkeypatch contract).
- **`v3_eval.py` (`MechanicsWrapper`):**
  - Cache `rw = run_of(self.env)` lazily; read `rs3.snapshot_of(rw.cache).d` directly in `_count()` and `_hand_size()` (zero `ShopSnapshot.raw` builds!).
- **`blind_recorder.py` (`BlindRecorder`):**
  - Cache `rw = run_of(self.env)` lazily.
  - In `_hand(rw)`: when `isinstance(rw, RunFace)`, read `self._snap()["sim"]["last_score"]` instead of `rw.cache.game.view("last_score")`. Because `JokerOrderRecorder` already snapshotted the post-step state (and `native_eval.FaceGame.view("last_score")` is literally `self.to_dict()["sim"]["last_score"]`), this gets a 100% memo cache hit and eliminates `883` redundant `to_dict()` calls per 25 deals without editing `native_eval.py`!
- **`crash_capture.py` (`CrashCaptureWrapper`):**
  - Cache `rw = run_of(self.env)` lazily.
  - When `isinstance(rw, RunFace)`: `_pre()` records `{"episode_count": rw.native.episode_count, "step_count": rw.native.step_count, "phase": rw._phase()}` (`0.002 ms`) instead of calling `rw.cache.game.state_hash()` (`0.42 ms`!), matching `native_pre` (`crash_capture.py:23-27`). In `_capture()`, compute `candidate` from `(episode_count, step_count)` equality when `state_hash` is absent in `pre`, while still recording post-error `state_hash`, `table_entry`, `mask_bit`, and `snapshot`! Python-route (`RunWrapper`) behavior and all `test_crash_capture.py` tests remain untouched.

---

## 4. Package B — Algebraically Exact Pre-Projected Slot Head + Microbatching (Landed)

Because Package A still runs the dense `(B_hand, 436, 200)` `slot_head[0]` layer on `batch_size = 2048` in one shot, `slot_term` remained ~50% of training time and ~3.5 GiB of peak RSS under Package A alone. Package B removes that bottleneck using exact linear algebra and microbatch gradient accumulation:

### B1. Dense Pre-Projected `SlotHeadPolicy.slot_term` (`_DensePreProjSlotHead` in `scripts/slot_head.py`)
- Decomposes `self.slot_head[0]` (`Linear(200, 64)`, keeping the exact same `nn.Linear` parameter tensors so `state_dict()` and `final.zip` are 100% unchanged):
  - `W_sum = W[:, 0:15]`, `W_max = W[:, 15:30]`, `W_sel = W[:, 30:47]`, `W_kept = W[:, 47:64]`, `W_lay = W[:, 64:67]`, `W_menu = W[:, 67:72]`, `W_lat = W[:, 72:]`.
  - Computes per-card projection `(B_h, 8, 64)` = `hc @ W_sum.T + oh @ (W_sel - W_kept).T` (54× smaller than projecting 436 slots) and per-decision projection `(B_h, 64)` = `latent_pi @ W_lat.T + oh.sum(1) @ W_kept.T` (436× smaller).
  - Keeps dense contiguous `(B_h, 436, 64)` layout via `torch.bmm(sel, card_proj)` + in-place broadcast adds (`dec_proj`, `lay_proj`, `F.linear(pm, W_max)`, `F.linear(menu, W_menu)`) + in-place `tanh_()`, avoiding the fancy-index gather/scatter overhead that slowed an earlier valid-only gather prototype on 91.4%-valid hands.
  - Custom `autograd.Function` backward uses contiguous BLAS GEMMs and `dh *= (1 - h^2)` without ever allocating `(B_h, 436, 200)` or its backward gradient tensor.
  - **Evaluation safety:** Gated strictly on `self._fast_slot_head and self.training and th.is_grad_enabled()`. Evaluation, `v3_play.py`, `agreement_readout.py`, `collect_rollouts`, and any `no_grad` call always run the exact untouched dense path.

### B2. Exact Microbatched PPO Update (`V3MaskablePPO` in `scripts/v3_buffer.py`, `V3_MICROBATCH_SIZE = 256`)
- Subclasses `MaskablePPO` (`V3MaskablePPO`), used by `train_ppo_baseline.py` on both fresh v3 starts and `--resume`:
  - Splits each `batch_size = 2048` PPO minibatch into 8 microbatches of `microbatch_size = 256` (keeps `h` L2-cache resident and caps peak per-copy RSS at `~1.0–1.3 GiB`).
  - Computes advantage normalization ONCE across all 2,048 samples; accumulates gradients across microbatches scaled by `1 / bs`; reduces detached per-sample `log_ratio`, `ratio`, `pg`, `vf`, `ent` ONCE across the full 2,048 minibatch in sample order before `target_kl` checking and logging; clears grads on `target_kl` early stop; runs `clip_grad_norm_` and `optimizer.step()` ONCE per 2,048 minibatch.
  - Records `manifest["v3"]["microbatch_size"]` (`256` for fresh runs). Resuming a pre-B run (no `"microbatch_size"` in its first manifest) sets `microbatch_size = 0` and `_fast_slot_head = False`, preserving pre-B arithmetic without silently switching modes.
  - Sets `model.rollout_buffer_class = None` after `_setup_model()` so saved `final.zip` checkpoints load cleanly with plain `MaskablePPO.load` even on older checkouts without `v3_buffer.py`.

---

## 5. Verification Plan

1. **Astra Design Review** (`notes/decisions/advisor/perf_pass_design_astra.md`, blockers only).
2. **Implement Package A** unit-by-unit (`A4` eval -> `A1` buffer/VecNormalize -> `A2` slot_features -> `A3` policy/recorder), verifying unit tests + identity after each unit:
   - Eval: `equiv.py compare` on 50 deals (`c1` and `c4`) -> `IDENTICAL`.
   - Train: `bench_train.py` 16,384 steps vs baseline `base_det_16k.pt` -> `weights_exact: True`, `max_abs_diff == 0.0`, identical `deals_sha`.
   - Resume: `--resume` exact replay test (`tests/test_v3_trainer.py`).
3. **Measure Package A** (interleaved before/after runs per `benchmark-checklist`: training 1 copy, eval 1w & 4w, RSS).
4. **Prototype & measure Package A + B** on a temporary check (or feature flag) to get exact Package A vs Package A+B numbers (1 copy, 3 copies, 6 copies side-by-side speed & peak RSS), then **stop and ask the owner** before keeping Package B.
5. **Final checks & Astra Diff Review** (`notes/decisions/advisor/perf_pass_diff_astra.md`): full pytest baseline comparison, `scripts/gzip_data_csv.py check`, `tests/test_ao_rule.py`, `public_view.digest()` == `ba50e1b7`, `native_eval.code_pins()` unchanged, `notes/decisions/v3/noao_baseline/dryrun.sh` all CHECK ok, HTML visual at `~/scratch/visuals/balatro_rl/perf-pass.html`.
