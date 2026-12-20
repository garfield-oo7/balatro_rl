# Performance detour handoff

Branch `perf-detour-astra-blitz`, archive reference `77565a0b`. Keep all measured code on this branch. Each benchmark runs alone on the Mac with AC power. The raw commands, harnesses, per-process outputs and power log live in `/tmp/perf_detour_bench/`. See [results.md](results.md) for numbers and [blueprint.md](blueprint.md) for the original hypotheses.

## Verified

- W1, `463a40d0`, pushed. Kept the per-user Metal lock, parallel staging, order-preserving shop and column reductions and fused loss on the no-KL path. Strictly concurrent blocks in `w1_strict`, `m1_strict` and `w1_ablate_strict`. Parity evidence in `w1_verify.log`, `w1_eval_same.log`, `w1tests.log` and `w1_finaltests.log`.

- W2, `b0daddd8`, pushed. Kept the retention-aware checkpoint cadence, atomic streaming writer, buffered deal logs and the exact built-in callback, reward and advantage path. Check `w2_strict`, `w2_steady`, `p1_cross`, `w2_clean_tests.log`, `w2_clean_verify.log`, `w2_sweep.log`, `w2_retention.log`, `w2_eval.log` and `w2stock.log`. All 19 full-suite failures reproduce on the archive.

- W3, `83911afb`, pushed. Kept the four-row Accelerate transpose and parallel, reusable shop inputs. Fresh three-copy paired gain over W2 was +2.48% across both workloads. Evidence in `w3_gate.log`, `w3_verify.log`, `w3_sweep.log`, `w3_eval.log`, `w3_bench`, `w3_nested`, `w3_screen`, `w3_candidates.log` and `c1/`.

- Callback correction, `2560ba5b`, pushed. Keep arbitrary, nested and patched callbacks on the full path. See `registry-red.log`, `registry-green.log` and `registry-isolated.log`.

## Rejected

- Reordering the shop reductions changed deal streams during shop stress. Preserving accumulation order fixed it.
- Two-stage slot reduction and the coalesced shop-output kernel did not improve three-copy time consistently. Both remain out.

- W3 rejected split products (slower, still allocated), BNNS (rounding), NEON multiplication (slower), preprojecting shop prefixes (no material gain), sharing biased Play and Discard sums (changed log probabilities) and an exact partial slot variant (−3.38% in the nested test).

The full phase times, measured and lifetime memory peaks, confidence intervals and exact flags for the last accepted version are in the opening table and methods of `results.md`. The W3 benchmark labeled the live checkout `work` and its archive control `base`.

## W4 progress

Dropped R1. The same-build comparison gave +0.37%, below the 2% threshold. The installed comparison gave +3.24%. The three Rust hypotheses passed parity, but the gain did not survive the rebuild control. Evidence in `w3_profile`, `r1_gate.log`, `r1_replaycheck.log`, `r1-release.log`, `r1-lint-compare.log`, `r1_ab` and `r1_matched`. The pinned Clippy reports three existing lint errors on the archive and R1. The worktree wheel and scripts are in `builds/r1`, `build_native.sh` and `compare_build.py` under the scratch root.

### R2 verification

The two shared-pool candidates missed 2%. Their source is saved in `r2a.patch` and `driver_experiment.py` under the scratch directory. Evidence in `r2b_ab`, `r2b_gate.log`, `r2c_ab`, `r2c_gate.log`, `r2ball.log`, `r2ball-stock.log`, `r2b-pins.log`, `r2b-lint-compare.log` and the timing tables in the report. Keep the signed smoke outputs intact.

## Batch A Final (Tier A — `27814332`, pushed; 0.0 ULP exact FP32, `64cabfd4…` digest preserved)

- **Dropped R2d:** Passed 100% parity (272 core Python tests, 0.0 ULP across 3 seeds × 3 workloads, resume, V3_SMOKE), but same-wheel 3-copy paired gain (`r2d_ab`) was `-0.22%` Step-0 / `+4.10%` 100M = `+1.92%` pooled (< 2% bar, `+11.2 ms` Step-0 train, `+42 MiB` RSS) and mutates `public_view.digest()` (`64cabfd4…` → `ca60c1f1…`). Cleanly reverted; code archived in `/tmp/perf_detour_bench/r2d-{tracked.patch,new/}`.
- **Phase 3 audit hardening:** 0 blockers on W1–W3 (`phase3_audit_gpu.md`, `phase3_audit_pyrust.md`). Folded in `alignas(64)` on `trunk_gemm` scratch, L1 single-read `vf_flat` copy in `pack_ln`, convergent SIMD guard + `do_z` safety in `col_sum_split_p1`, `_bound_slabs` reset on `m_stride` failure, and `.tmp` cleanup + `with_name` safety in `save_zip`/`save_bundle`.

## Batch B Final (Opt-In Toggled, Default OFF, Manifest-Enforced on `--resume`)

- **B1 (`476fd056`, pushed — `BALATRO_METAL_FAST_TANH=1`, default `0`):** Clamped `select(metal::fast::tanh(clamp(x, -10, 10)), x, isnan(x))` in `slot_fwd_paired_f2` ONLY (global `MTLMathModeSafe` + `Precise` intact) + O-4 parallel `shop_offer_grad_w_par` & `col_sum_split_p1/p2_par`. Cut `train_ms` on 12/12 pairs (`-5.5 to -11.9 ms`, `+2.56%` net 3-copy), `1.19e-7` max param diff vs archive, 0.0 ULP intra-branch repeatability & `--resume`, `44/±50/NaN` guards PASS, bidirectional `manifest["v3"]["metal_fast_tanh"]` `--resume` enforcement.
- **B2 (`cf31e02c`, pushed — `BALATRO_AMX_FAST_TANH=1`, default `0`):** Estrin Gauss Padé `[13/12]` `tanhf` + `vrecpeq + 2 NR` at all 4 `vvtanhf` sites (`max_abs = 3.42e-7`, exact `±0/±1/±Inf`, exact `NaN→NaN`) + O-2 paired Play+Discard `slot_head` (C++17 aligned thread-local `HandPrep`, in-place tree-DP `card_sum`, single `pm@W_max` GEMM, non-finite-safe sparse menu, fused `tanh+dot(w2)`). Cut AMX replay `-35.0 ms` Step-0 / `-12.3 ms` 100M; `+12.9%` Step-0 3-copy / `+5.84%` net 3-copy over B1 (`b2_ab_v2`), bidirectional `manifest["v3"]["amx_fast_tanh"]` `--resume` enforcement. **Repeatability vs archive parity:** B1+B2 is **0.0 ULP repeatable** (`det_ulp = 0`, 0.0 ULP `--resume`), NOT archive-trajectory-identical — vs `77565a0b`, `0_1c` has 0 action-hash diffs (`1.19e-7` first-update max param diff), `stress_1c` diverges on rollout 4 (`0c95a8e2` vs `f2ce8b9f`), and `100m_1c` diverges on rollout 1 (`ace4db8b` vs `8d2b8da1`, `3.08e-4` first-update max param diff). Archive 0.0 ULP trajectory identity holds for Batch A (default OFF).
- **B3 (`notes/decisions/v3/perf_detour/jackdaw_b3_undo.patch`):** 0.0 ULP game-exact reversible scaling-joker + boss-blind + RollBound Lucky Card undo-buffer for `jackdaw-core` (`-6.1%` pure 100M Rust vs same-compiler `r0`, `-16.1 ms` vs stock; 71 Rust tests + 24,576 transitions 0.0 ULP exact; `+1.59%` 100M / `+0.79%` pooled 3-copy vs `r0`). Saved as optional upstream patch; `native/` and `JACKDAW_SHA` (`02635fb9`) remain untouched on the branch.
- **Final Matched Matrix (`final_matrix`, AC Power 96/96):**
  - Step-0 3-copy: `50,506` (`77565a0b`) → `58,940` (Batch A, `+16.7%`) → `60,817` (+B1) → **`68,355 st/s`** (+B1+B2, **`+35.3%`**, p95 `-170 ms`, footprint `-60 MiB`).
  - 100M 3-copy: `46,884` (`77565a0b`) → `62,476` (Batch A, `+33.3%`) → `62,992` (+B1) → **`65,268 st/s`** (+B1+B2, **`+39.2%`**, p95 `-198 ms`, footprint `-57 MiB`).
- **Final Verification:** Core pytest suite PASS (including Astra Blocker 1 C++17 `-Wover-aligned` + `__ZnamSt11align_val_t` check and Blocker 2 sparse-menu non-finite weight parity check), `gzip_data_csv.py check` PASS, `v2_digest = 64cabfd4…` untouched, `native_eval.code_pins()` untouched, default-OFF 0.0 ULP exact vs `77565a0b`; `V3_SMOKE` evaluation-actor parity check (1,000 games via `v3_eval_amx.cpp`, regular vs `--fast-amx`, not B2 rollout actor: `221/1000` wins, `13.684` mean blinds, 0 per-game diffs, `ao_check.py` PASS on both).
