# Balatro RL Systems Performance Blitz — Phase 1 Blueprint

- **Branch:** `perf-detour-astra-blitz` (experimental, branched from `origin/main` `77565a0ba942e99715a31885a05557acc95661b3`)
- **Hardware:** Apple M5 Pro (`Mac17,9`, 15 CPU cores [5 Super + 10 Performance], 16-core Metal 4 GPU, 24 GiB unified RAM, macOS 27.0.1, AC Power)
- **Target Recipe (Frozen):** Exact `NO_AO` V3 (`--policy v3 --native --discard-menu --shop-actions --obs-version v3 --actions 2304 --max-steps 1000 --shop-visit-cap 30 --reward v3 --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 --gamma 0.99 --gae-lambda 0.95 --norm-reward --seed-in-prefix --keep-ckpt 2 --torch-threads 2 --native-threads 3`, `BALATRO_PINGPONG=1`, `BALATRO_AMX_THREADS=2`, `BALATRO_METAL_TRAIN=1`, **zero scripted play anywhere**).
- **Phase 1 Raw Reports & Prototypes (Gemini 4 Neon Swarm):**
  - 3-Run Log Forensics: [log_forensics/report.md](file:///Users/garfield007/.t3/userdata/providers/antigravity/ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32/antigravity-acp/brain/937f306b-0633-420c-b511-d977e3443d46/scratch/log_forensics/report.md)
  - Rollout & "Leave Python" Profile: [rollout_prof/report.md](file:///Users/garfield007/.t3/userdata/providers/antigravity/ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32/antigravity-acp/brain/937f306b-0633-420c-b511-d977e3443d46/scratch/rollout_prof/report.md)
  - Metal 4 GPU & Concurrency Profile + Scratch Prototypes: [metal_prof/report.md](file:///Users/garfield007/.t3/userdata/providers/antigravity/ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32/antigravity-acp/brain/937f306b-0633-420c-b511-d977e3443d46/scratch/metal_prof/report.md) (`v3_metal_proto_v2.mm` in same folder)
  - Prior-Perf Audit & Falsifiable Parity Oracle: [parity_auditor/report.md](file:///Users/garfield007/.t3/userdata/providers/antigravity/ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32/antigravity-acp/brain/937f306b-0633-420c-b511-d977e3443d46/scratch/parity_auditor/report.md)

---

## 1. Executive Summary: Five Hidden Bottlenecks Uncovered

Live hardware profiling on both **Step-0** (`73–79%` Hand, `2–3%` Shop) and **real 100M trained policy** (`v3_noao100m_s1/final.zip`: `34–35%` Hand, **`40–41%` Shop+Pack**, where >90% of a 100M–200M run actually executes) revealed five high-leverage **Tier A (exact FP32 / zero-RL-drift)** bottlenecks that were either invisible at Step-0 or hidden in 3-copy dynamics:

1. **3-Copy GPU Convoy Lockstep (`-79 to -175 ms` convoy latency; `+16.7%` live 3-copy throughput standalone, `+22.8%` with Metal kernels — PROVEN in scratch):**
   Uncoordinated 3-copy training drifts into a stable GPU-overlap attractor (`47.7%–94.6%` multi-copy GPU overlap, inflating `train()` from `125–146 ms` to `214–310 ms` and masking GPU kernel speedups). Wrapping ONLY `metal_trainer_run_minibatches()` in a 10-line cross-process `fcntl.flock` (unlocked during staging, sync, and CPU rollouts) breaks convoys on rollout 1 and self-locks all 3 copies into exact anti-phase (`2.6%–3.3%` overlap, **`52,585 → 61,369 st/s`** baseline, **`64,592 st/s`** with Tier A Metal kernels, **0.0 ULP / 0 RL drift**).
2. **100M Shop-Backward Metal GPU Under-Occupancy Bomb (`-37.72 ms` / `-25.9%` on 100M `train()`, `-10.15 ms` on Step-0 — PROVEN in `v3_metal_proto_v2.mm`):**
   At 100M (`n_sh_dec = 848/mb`), `shop_offer_grad_w` dispatches **1 single threadgroup (`16×16`)** on a 16-core GPU (15 cores idle!), exploding `10f_shop_ctx_bwd_off_emb_csr` from **`1.72 → 29.18 ms` (21.5% of entire GPU!)**, while `col_sum_opt_z` dispatches 1–4 TGs (`9.60 ms`), `row_w_emb_bwd` does strided reads, and `stage_rollout` Pass 2 runs serially (`0.41 → 3.85 ms`). Fixing these + fusing `fused_logits_cat_ppo_fwd_bwd` (0.0 ULP) cuts 100M `train()` from **`145.75 → 104.6–108.0 ms`** with `da53f784` Safe+Precise 100% preserved (`max_param_diff = 1.19e-7`, `det_ulp = 0`).
3. **AMX `cblas_sgemm` `malloc_large_huge` Trap + Serial Shop Mallocs + Redundant Play/Discard `slot_head` (`-65 to -90 ms/rollout` in `v3_amx.cpp`):**
   - `sample` caught **80% of `pi_lin1` and 60% of `act_net` samples** inside `cblas_sgemm → posix_memalign → _xzm_malloc_large_huge → mach_vm_reclaim` (**4,096 alloc/free pairs/rollout** in `B=4+4` ping-pong, costing `24–36 ms`).
   - Serial `shop_critic + shop_head` surges `7×` at 100M (`3.9 → 27.1 ms`, 20.2% of AMX) with ~20k `std::vector` mallocs/rollout (`-16–24 ms` at 100M).
   - `slot_head` computes 5-card `cp_b` sum and `pm @ W_max` twice per hand (Play + identical Discard) and multiplies ~420 dense zero menu columns (`-24–35 ms` Step-0 / `-11–13 ms` 100M).
4. **"Leave Python" Settled Empirically (`-35.1 ms` 1-copy / `-48.1 ms` 3-copy Step-0; `-25.9 ms` 1c 100M):**
   - **Half of it (`-16–23 ms`) is ~50 LOC:** `collect_rollouts` copies a 70-var `locals()` dict × 4 callbacks × 1,024 steps (`14.8–19.9 ms`!), runs Python GAE (`2.05 ms` vs `0.006 ms` in C++), and makes 1,024 `ctypes` `vecnorm` calls (`1.3–1.7 ms` vs `0.038 ms` batched once at rollout end).
   - **The remaining `+17–28 ms`** comes from a full **Rust+C++ Fused Rollout Driver** (direct C ABI call from Rust `NativeVecEnv` to `v3_amx.dylib` across all 1,024 steps on a unified thread pool, returning to Python ONCE per 8,192-step rollout, eliminating 2,048 `ctypes` + 2,048 PyO3 crossings AND 3-copy dual-pool spin contention).
5. **Hidden 325 GiB Ephemeral Checkpoint Write-Amplification Bomb (`-10.5 to -15.0 ms/rollout`, `-95%` SSD wear):**
   `ckpt_updates` defaults to `6` (every `49,152` steps ≈ 3 s), synchronously writing **4,070** `28.9 MB` zips/copy in 200M (`325.3 GiB` across 3 copies), reading each zip back **twice** (SHA256 + `z.testzip()`), calling `24,423` `fsync()`s, and immediately deleting **95.0%** of them! Aligning default `--ckpt-updates` to `keep_ckpt_every` (plus exact `--keep-ckpt-at`/`--stop-at` milestones), streaming SHA256 (skipping redundant readbacks), raising `log_interval` (`1 → 10`), and block-buffering `deals.jsonl` recovers `~11–15 ms/rollout` with 0.0 ULP and exact `--resume` parity.

---

## 2. 100%-Accounted Baseline Numbers (`77565a0b`, AC Power)

### 2.1 Historical 3-Run Production Forensics (`v3_noao100m`, `v3_jm100m`, `v3_noao200m`)

| Run | Steps | Mean st/s / copy | Wall `dt` / rollout | Clean `dt` | Ckpt Amort. | Ep/copy (ep/s) | V3_DEV WR (3,000g) | Why Throughput Differed |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `v3_noao100m` | 100M | `15,663` | `523.0 ms` | `513.7 ms` | `+9.4 ms` | `973k` (`152.4`) | `22.10%` | Same binary as `200m`; **~24 ms** daytime host contention (`14:42–16:29 SGT`, swap `755–819 MB`) |
| `v3_noao200m` | 200M | `16,499` | `496.5 ms` | `487.5 ms` | `+9.1 ms` | `1,796k` (`148.2`) | **`27.10%`** | Evening run (quiet `475–484 ms`, zero thermal throttling over 3.4 h; `0–10M` is `30 ms` slower than `20–160M`) |
| `v3_jm100m` | 100M | `17,173` | `477.0 ms` | `467.5 ms` | `+9.5 ms` | `680k` (`116.7`) | `17.00%` | Workload mix only: 30.4% of PPO steps are cheap 3-step `MoveJoker` sub-steps (`-30.2%` resets, `-23%` ep/s) |

### 2.2 Live `77565a0b` Full-Cycle Breakdown (`8,192` steps/rollout, `nt=3, tt=2, amx=2, pp=1`)

| Component | 1-Copy Step-0 (ckpt ON) | 3-Copy Step-0 (ckpt ON) | 1-Copy 100M (ckpt OFF) | 3-Copy 100M (ckpt OFF) |
|---|---:|---:|---:|---:|
| **AMX `v3_amx.cpp`** (`B=4+4` overlapped) | `177.5 ms` | `219.7 ms` | `142.5 ms` | `~185 ms` |
| **Rust exposed wait** (`finish_a+b`; pure `nt=3`: `74.8` / `106.7 ms`) | `9.9 ms` | `13.1 ms` | `48.9 ms` | `~90 ms` |
| **Python / PyO3 / `ctypes` / callbacks / GAE** | `28.8 ms` *(+9.5 ctypes inside AMX = 35.9 total)* | `39.4 ms` *(48.9 total)* | `21.6 ms` *(26.7 total)* | `~37 ms` |
| **`collect_rollouts` total** | **`218.5 ms`** (56.3%) | **`266.2 ms`** (52.2%) | **`213.0 ms`** (59.0%) | **`312.2 ms`** (52.2%) |
| **Metal 4 `train()`** (isolated GPU: `125.0` / `136.2 ms`) | **`152.3 ms`** (39.2%) | **`218.2 ms`** (42.8%) *(convoy!)* | **`145.5 ms`** (40.3%) | **`275.8 ms`** (46.1%) *(convoy!)* |
| **`_dump_logs` (stdout + TB)** | `2.5 ms` | `3.8 ms` | `2.5 ms` | `3.2 ms` |
| **Synchronous checkpointing (amortized ÷ 6)** | `14.8 ms` | `15.8 ms` | *(+~15 ms w/ ckpt)* | *(+~16 ms w/ ckpt)* |
| **Total / rollout (`st/s` per copy / agg)** | **`388.1 ms`** (`21.1k`) | **`509.7 ms`** (`16.1k` / **`48.2k`**) | **`361.0 ms`** (`22.7k`) | **`598.3 ms`** (`13.7k` / **`41.1k`**) |

---

## 3. Amdahl-Ranked Optimization Plan (Phase 2 — GPT-6.3-Astra)

### Strict Classification
- **Tier A-0 (Auto-build — strictly 0.0 ULP bit-identical to `77565a0b`):** Exact game states, RNG, masks, obs, rewards, deals, FP32 PPO math, `da53f784` Safe+Precise + NaN guards, and `--stop-at`/`--resume`.
- **Tier A-1 (Auto-build — exact FP32 algebra, `≤1e-6` associativity/BLAS order only, `det_ulp = 0` intra-branch, `0.0 ULP` `--resume`):** Same exact FP32 arithmetic in wider parallel reductions or zero-alloc FMA microkernels; preserves `da53f784` `MTLMathModeSafe` + `MTLMathFloatingPointFunctionsPrecise` and all NaN guards untouched.
- **Tier B (DO NOT AUTO-LAND — requires explicit owner decision):** Bounded-ULP fast transcendentals, `jackdaw` fork repins, recipe/action-space changes, or off-policy overlap.
- **FORBIDDEN:** Dropping `MTLMathModeSafe` + `Precise`, dropping NaN guards, changing RNG order, altering Balatro rules, adding any scripted play, or modifying `.venvs/`.

### Ordered Phase 2 Execution Waves (Build, Parity-Verify & Interleaved A/B Benchmark After Each Wave!)

| Wave | ID | Optimization | Tier | Files | Est. Saved (3c Step-0) | Est. Saved (**3c 100M**) | Prototype Status |
|---:|---|---|---|---|---:|---:|---|
| **W1** | **M1** | **Cross-process anti-convoy `fcntl.flock`** around `metal_trainer_run_minibatches()` only (`BALATRO_GPU_FLOCK=1` default on, lock path in `/tmp/balatro_metal_gpu.lock` or env; unlocked during stage & sync) | **Tier A-0** (`0.0 ULP`) | `scripts/v3_metal_train.py` | **`-79 to -175 ms`** (`+16.7%` live!) | **`-120 to -160 ms`** | **PROVEN** (`52.6k → 61.4k st/s`) |
| **W1** | **M2** | **100M Metal Shop-Backward + Under-Occupancy Kernels:** `shop_offer_grad_w_fast` (256 TGs) + TG-cached `row_w_emb_bwd_fast` + `n_sh_dec`-only `critic_csr_seg_bwd_fast` + 2-stage `slot_red` + 2-stage `col_sum_split` (all 7 sites) + coalesced `shop_out_mid_grad_reduce` + parallel `stage_rollout` Pass 2 (4 GCD chunks) | **Tier A-1** (`≤1.19e-7`, `det_ulp=0`) | `scripts/v3_metal_train.mm` | **`-7.6 ms`** | **`-40.3 ms`** (`-28%` GPU!) | **PROVEN** in `scratch/metal_prof/v3_metal_proto_v2.mm` |
| **W1** | **M3** | **Fused `fused_logits_cat_ppo_fwd_bwd`** on `!check_kl` path (keeps separate `fwd`/`bwd` when `target_kl` set; eliminates `eff_lg` 756 MB/rollout + 2nd masks + 2nd `exp`) | **Tier A-0** (`0.0 ULP`) | `scripts/v3_metal_train.mm` | **`-3.4 ms`** | **`-2.1 ms`** | **PROVEN** (`0.00e+00` diff!) |
| **W2** | **I1** | **Eliminate 95% Ephemeral Checkpoint Write-Amplification + Bookkeeping:** align default `--ckpt-updates` (`6 → 61` or `122` matching `keep_ckpt_every`, always saving exact `--keep-ckpt-at` / `--stop-at` / `final.zip`), single-pass streaming SHA256 + skip redundant `z.testzip()` readback on freshly written zips (or async background writer thread joined before next save/`--stop-at`), raise default `log_interval` (`1 → 10`), block-buffer `deals.jsonl` (`buffering=65536`, flushed on `capture()`/`close()`) | **Tier A-0** (`0.0 ULP`) | `scripts/train_ppo_baseline.py`, `scripts/v3_train.py`, `scripts/native_vec_env.py` | **`-12 to -16 ms`** (`-95%` SSD!) | **`-12 to -16 ms`** (`-95%` SSD!) | Measured across all 9 prod logs |
| **W2** | **P1** | **Python Rollout Hot-Loop Fast-Path + C++ GAE + Batched End-of-Rollout `vecnorm`:** stop copying 70-var `locals()` × 4 callbacks × 1,024 steps (dispatch `on_step` fast-path preserving exact `done_events` / `--stop-at` / `PruneCheckpoints`), move GAE to `cpp_gae_f32` (with fp64 promotion / exact parity), batch `vecnorm_step_reward` once at end of rollout over `(1024, 8)` slab (0.0 ULP identical!) | **Tier A-0** (`0.0 ULP`) | `scripts/v3_buffer.py`, `scripts/v3_amx.{cpp,py}`, `scripts/train_ppo_baseline.py` | **`-21 to -23 ms`** | **`-15 to -18 ms`** | Microbenchmarked (`0.006 ms` GAE, `0.038 ms` vecnorm) |
| **W3** | **C1** | **Fix `cblas_sgemm` `malloc_large_huge` Trap in `v3_amx.cpp` `trunks_gemm`** (`pi_lin1`, `vf_lin1`, `act_net`): first test zero-alloc Accelerate layout/flags (`0.0 ULP`), else zero-alloc NEON `4×16` FMA microkernel (`≤1–2 ULP` exact FP32, `det_ulp=0`) | **Tier A-1** *(A-0 if Accelerate layout fixes it)* | `scripts/v3_amx.cpp` | **`-31 to -36 ms`** | **`-28 to -32 ms`** | Caught live in `sample_amx_t2.txt` (80% of `pi_lin1` in `xzm_malloc`!) |
| **W3** | **C2** | **Parallel + Zero-Alloc `v3_amx.cpp` `shop_critic` + `shop_head`:** thread-local reusable scratch buffers (eliminates ~20k `std::vector` mallocs/rollout), NEON 16-wide zero-skip on `shop_refs_u8`, pre-project `shop_base`/`shop_cards`, `pool_for` across shop envs | **Tier A-0 / A-1** | `scripts/v3_amx.cpp` | **`-3 ms`** | **`-20 to -24 ms`** | Measured `3.9 → 27.1 ms` at 100M |
| **W3** | **C3** | **Share Play/Discard `slot_head` in `v3_amx.cpp`:** tree DP `card_sum` (210 adds vs 1,498), compute `pm @ W_max` ONCE per hand instead of twice, sparse `menu @ W_menu` (~10 nonzero slots vs 436) — keeping exact `VVTANHF` intact! | **Tier A-1** *(A-0 if same add order)* | `scripts/v3_amx.cpp` | **`-31 to -35 ms`** | **`-11 to -13 ms`** | Measured `slot_chunk_sgemm + gather = 69 CPU-ms` |
| **W4** | **R1** | **Rust `DiscardBatchScorer` Zero-Fork-Repin Turbo:** skip `out.sort_unstable()` when only `max()` is taken (`combos.rs`/`bounds.rs`), cache `public_pool_sort_ids` per deck `sort_id` signature (`discard.rs`), reduce `Arc::make_mut` allocations (`JACKDAW_SHA` stays `02635fb9`!) | **Tier A-0** (`0.0 ULP`) | `native/crates/balatro_native/src/{bounds,combos,discard}.rs` | **`~15 ms`** pure Rust *(unblocks W3!)* | **`~15–20 ms`** pure Rust | Caught in `sample_rust_nt1.txt` |
| **W4** | **R2** | **Full "Leave Python" Rust+C++ Fused Rollout Driver** *(only if W2–W3 profiling confirms remaining `ctypes`/PyO3/dual-pool spin is still `>15 ms` on 3-copy)*: Rust `NativeVecEnv::collect_rollout_fused` invokes `v3_amx` via C ABI for all 1,024 steps on a unified thread pool, returning to Python ONCE per rollout | **Tier A-0** (`0.0 ULP`) | `native/crates/balatro_native/src/{py_vec,vector,pool}.rs`, `scripts/v3_amx.{cpp,py}`, `scripts/v3_buffer.py` | **`+25 to +28 ms`** *(over P1)* | **`+15 to +20 ms`** *(over P1)* | Settled empirically (`48.1 ms` total Python/FFI/glue 3c) |

### Expected Cumulative Tier A Trajectory (3-Copy Concurrent, AC Power)
- **Baseline (`77565a0b`, prod `0.4s` stagger, ckpt ON):**
  - Step-0: **`~510 ms/rollout` (`~48.2k–50.6k st/s` agg)** | 100M Policy: **`~607 ms/rollout` (`~40.5k st/s` agg)**
- **After W1 + W2 (Metal 4 + `flock` + I/O + Python fast-path — zero Rust rebuilds!):**
  - Step-0: **`~340–360 ms/rollout` (`~68k–72k st/s` agg, `~1.4×`)**
  - 100M Policy: **`~375–400 ms/rollout` (`~61k–66k st/s` agg, `~1.55×`)**
- **After W3 (AMX `trunks_gemm` + `shop_head` + shared `slot_head`):**
  - Step-0: **`~265–290 ms/rollout` (`~85k–93k st/s` agg, `~1.8×`)**
  - 100M Policy: **`~285–315 ms/rollout` (`~78k–86k st/s` agg, `~2.0×`)** *(now Rust-limited at 100M!)*
- **After W4 (Rust zero-repin turbo + Leave-Python fused driver, if net positive on 3-copy):**
  - Step-0: **`~220–245 ms/rollout` (`~100k–112k st/s` agg, `~2.1–2.3×`)**
  - 100M Policy: **`~245–275 ms/rollout` (`~89k–100k st/s` agg, `~2.2–2.5×`)** — cutting a 3×100M run from **~107 min → ~48–55 min**!

---

## 4. Tier B Candidates (DEFERRED — Requires Owner Decision Before Building)

| ID | Candidate | Est. Extra Gain | Why Tier B (Not Auto-Built) |
|---|---|---:|---|
| **B1** | Clamped `metal::fast::tanh` in `slot_fwd_paired_f2` ONLY (`select(fast::tanh(clamp(x,-10,10)), x, isnan(x))`) | `-6.0 ms` Step-0 / `-3.5 ms` 100M | Uses `fast::tanh` inside `[-10, 10]` (`2.38e-7` max error vs `np.tanh`, passes `44/±50/NaN` guards); departs from global `Precise` `tanh`. |
| **B2** | NEON Padé `[13/12]` `tanhf` replacing `libvMisc` `VVTANHF` in `v3_amx.cpp` | **`-28–32 ms`** Step-0 / **`-14–16 ms`** 100M | `<1.5 ULP` NaN-preserving rational approx, NOT 0.0 ULP bit-identical to `VVTANHF`; huge win if owner approves bounded-ULP CPU rollout `tanh`. |
| **B3** | `jackdaw` fork repin (`P12+`) for scaling-joker undo-buffer in `DiscardBatchScorer` | **`-25–35 ms`** exposed at 100M | 0.0 ULP game-exact, but requires updating pinned `JACKDAW_SHA` beyond `02635fb9`. |
| **B4** | 1-step direct joker swap/move action space for future `--joker-moves` runs | `+30–40%` episodes/step on `jm` | Changes action space & RL recipe (directly addresses `v3_jm100m`'s `-5.1 pp` WR dilution). |
| **B5** | 1-step lag async rollout/train overlap | Up to `-100 ms` 1-copy | Off-policy staleness ($\theta_t$ instead of $\theta_{t+1}$); breaks synchronous PPO parity. |

---

## 5. Dead Ends (DO NOT RE-TRY in Phase 2)

1. **Single-CB / Epoch-CB Metal batching (`cb_batch=20` or `4`):** `+12.2 ms` / `+1.8 ms` regression (`RING=4` already has `8.8 µs` inter-CB gap / `99.1%` GPU util!).
2. **2-SIMDgroup 64-thread SlotHead (`slot_fwd`/`slot_bwd` 1-dim/lane) or `simdgroup_float8x8`:** `+8.1 ms` to `+27 ms` slower than shipped 32-lane paired `float2`.
3. **Fewer `slot_bwd` buckets (`256/512`):** `+5.3–6.8 ms` slower due to hand-size load imbalance.
4. **Scalar Split-K `dW` GEMMs:** `+3.4 ms` slower at 100M vs MPS.
5. **Register-cached `sparse_ln_gather` / `float4` `flat_adam_step`:** noise (`≤0.16 ms`), already bandwidth-saturated.
6. **Rank-2 on-the-fly `P_PI_LIN1_W_ZERO` in Adam:** `-0.33 ms` + **data race bug** with `P_PI_LN0_W/B`.
7. **Metal 4 MPP `fp16`/`bf16` GEMMs / PyTorch MPS AMP / `fp16` `h_out`:** `3–4e-3` drift for `<8 ms` (or slower).
8. **Global Metal fast-math or `MTLMathModeSafe` without `Precise`:** triggers the `v3_noao_s1` `tanh` cliff (`0.0` on `[43.67, 44.36]`, `NaN` past `44.36`).
9. **`BALATRO_AMX_THREADS=3` on 3-copy:** hurts 3-copy `train()` by `+41 ms` (15-thread spin contention); keep default `2` for 3-copy.
10. **`pipe2x4` dual-env split, Rust PGO, `mimalloc` v3 (always use `mimalloc_v2`!), `th.mps.empty_cache()`, `jackdaw` `reset()` repin.**

---

## 6. Mandatory Build Hygiene, Parity Oracle & Benchmark Protocol (Phase 2)

### 6.1 `.venvs/py-j130` & `native/` Isolation (CRITICAL)
- **NEVER run `maturin develop` into `.venvs/py-j130`!** `.venvs` is a symlink to `~/personal_projects/balatro_rl/.venvs`, whose `balatro_native.pth` points to the untouched `77565a0b` main build.
- For W1–W3 (no `native/` edits): run `.venvs/py-j130/bin/python` directly WITHOUT `PYTHONPATH` so it loads the stock `77565a0b` `_native.abi3.so`.
- For W4 (`native/` edits): hydrate `native/third_party/jackdaw` from `/Users/garfield007/personal_projects/balatro_rl/archive/upstream_jackdaw/jackdaw_v1.3.0_turbo_02635fb9.bundle`, build an isolated release wheel with `PATH="$HOME/.cargo/bin:$PATH" CARGO_BUILD_JOBS=4 RUSTFLAGS="-C target-cpu=native" .venvs/py-j130/bin/maturin build ... -o native/dist`, extract ONLY `_native.abi3.so` into `$WORKTREE/native/python/balatro_native/` (git-ignored), and load with `PYTHONPATH="$WORKTREE/native/python"`. Unsetting `PYTHONPATH` gives an instant A/B oracle against `77565a0b`!
- Note: any edit to `native/crates/balatro_native/src/*.rs` changes `public_view.digest()` (`64cabfd4...`); report the new digest clearly and verify mixed `import jackdaw, balatro_native` (`mimalloc_v2` safety).

### 6.2 Falsifiable Parity Gate (Run After EVERY Landed Wave)
1. **Unit & Invariant Suite:**
   ```bash
   OMP_NUM_THREADS=2 .venvs/py-j130/bin/python -m pytest -q \
     tests/test_v3_metal_nan.py tests/test_v3_mps.py tests/test_v3_amx.py \
     tests/test_v3_perf.py tests/test_v3_eval_perf.py tests/test_v3_trainer.py \
     tests/test_v3_parity.py tests/test_ao_rule.py tests/test_jackdaw_pin.py \
     tests/test_data_csv_gz.py
   .venvs/py-j130/bin/python scripts/gzip_data_csv.py check
   ```
   *(Plus `cargo test --manifest-path native/Cargo.toml --release`, `cargo clippy ... -D warnings`, and `test_native_*` + `test_v3_eval` + `test_v3_play` whenever `native/` changes.)*
2. **Oracle 1 (32,768-step `NO_AO` golden vs `77565a0b`):**
   - Pure Tier A-0 rollout/I/O/sim changes: **0.0 ULP** (`torch.equal` weights, identical obs/masks/actions/rewards/values/advantages/returns/VecNormalize fp64/`deals.jsonl`).
   - Tier A-1 Metal/AMX exact-FP32 changes: `grad_cos >= 0.999999`, `max_param_diff <= 1e-6` vs CPU `V3Policy`+`Adam` and vs `77565a0b` Metal trainer, **0.0 ULP** intra-branch determinism across two runs, plus `menu_w_init=12.0` shop-heavy stress test.
3. **Oracle 2 (`--stop-at` / `--resume`):** 0.0 ULP `torch.equal` weights + byte-identical `deals.jsonl` + strict manifest backend enforcement.
4. **Oracle 3 (`V3_SMOKE` eval + `ao_check.py`):** byte-identical `results.json`/`summary.json` (minus `seconds`) + `ao_check.py` PASS (`0` firings, `0` masked taken, `0` order errors).
5. **`da53f784` NaN/Inf Guards:** `MTLMathModeSafe` + `MTLMathFloatingPointFunctionsPrecise` intact, `tanh(44/±50)` finite, clipped `+inf` ratio 0-grad, non-finite rollout/grad-norm skip & poison without mutating CPU policy, AMX `ValueError` on non-finite logits/values/`n_leg==1`, `shop_refs` clamping.

### 6.3 Honest Interleaved A/B Benchmark Protocol (AC Power Only!)
- Always verify `pmset -g batt` shows `'AC Power'` before benchmarking.
- Benchmark BOTH **Step-0** and **100M policy (`--resume` or loaded weights from `/Users/garfield007/personal_projects/balatro_rl/jobs/v3noao100m/run/runs/jackdaw_1.3.0/v3_noao100m_s1/final.zip` — read-only!)**, at BOTH **1-copy** and **3-copy concurrent** (`scripts/train_ppo_baseline.py` exact `NO_AO` recipe, interleaved `A → B → A → B` against `git archive 77565a0b`), reporting:
  - `collect_ms`, `train_ms`, `dump+ckpt_ms`, total `ms/rollout`, steady `steps/s` (per-copy and aggregate)
  - Peak RSS / `ri_phys_footprint`, thermal state, and `pmset -g batt`
- **Keep ONLY optimizations that deliver real net wall-clock speedup on 3-copy concurrent without violating parity or memory safety.**
