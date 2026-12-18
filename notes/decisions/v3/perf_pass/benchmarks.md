# Performance Pass Benchmarks (18 Dec 2026)

All measurements ran on the MacBook (Darwin arm64, M5 Pro, 15 physical cores, 24.0 GiB RAM) on AC Power (`90%`, `pmset -g batt`), Python `.venvs/py-j130` (`torch 2.14.1`, `sb3 2.9.0`, `sb3-contrib 2.9.0`, `balatro_native` jackdaw 1.3.0 `8a26e59a`, sha256 `e27ded40...`), comparing a read-only `git archive` of **`main` at `f1009eb2`** against **`perf-pass` (`8ab6b9fb`, Package A + Package B)**. Note: `8ab6b9fb` defaulted `OMP_NUM_THREADS` to `args.torch_threads` (`2`); commit `2a9ff71f` changed that default to `1` (both use `os.environ.setdefault`, so an inherited environment variable wins). Memory is reported in exact binary `MiB` / `GiB` from macOS `ru_maxrss` (`/usr/bin/time -l`, bytes / `1024^2`).

---

## 1. Training (`scripts/train_ppo_baseline.py`, exact `NO_AO` recipe)

### 1.1 Interleaved 1-Copy Comparison (`32,768` steps = 4 rollouts, seed 1, `--torch-threads 2 --native-threads 3`)

Three alternating pairs (`Base`, `After`, `Base`, `After`, `Base`, `After`) launched at 15:38 SGT (load avg `7.25`, CPU `90.6%` idle, `8.1 GB` available per `machine.py`):

| Side | Run 0 (`train` / wall steps/s) | Run 1 (`train` / wall steps/s) | Run 2 (`train` / wall steps/s) | Median `train` steps/s (range) | Median wall steps/s (range) | Peak RSS (median, range) |
|---|---|---|---|---|---|---|
| **Baseline (`main` `f1009eb2`)** | 837 / 812.0 | 852 / 825.5 | 814 / 790.1 | **837.0** (814–852) | **812.0** (790.1–825.5) | **5,272.2 MiB = 5.15 GiB** (5,268–5,390) |
| **`perf-pass` (Package A + B)** | 1,050 / 1,006.0 | 1,002 / 961.0 | 1,028 / 984.9 | **1,028.0** (1,002–1,050) | **984.9** (961.0–1,006.0) | **1,111.5 MiB = 1.09 GiB** (1,109–1,112) |
| **Delta** | | | | **+22.8%** (`1.23×`) | **+21.3%** (`1.21×`) | **−78.9%** (`4.74×` less RAM, `−4.06 GiB`) |

*(Note: Package A alone before Package B measured `906.6 steps/s` (+11.6%) and `4,617.5 MiB` (`4.51 GiB`, −14.9%) over `49,152` steps with strictly `0.0` bit-identical weights.)*

### 1.2 Multi-Copy Scaling on `perf-pass` (Production `train_ppo_baseline.py`, `49,152` or `32,768` steps/copy)

*(Baseline 3-copy and 6-copy runs were not launched in daytime because 3 × 5.15 GiB = 15.5 GiB and 6 × 5.15 GiB = 30.9 GiB would force swap on the 24 GiB MacBook alongside desktop apps; A2's recorded 3-copy baseline average on 0.2.3 was `688 steps/s` per copy.)*

| Copies | Settings | Steps / copy | Per-copy `train` steps/s (median, range) | Aggregate wall steps/s | Peak RSS / copy (range) | Total peak RSS |
|---:|---|---:|---|---|---|---:|
| **3** (`run 0`) | `tt=2, nt=3`, `mb=256`, `VECLIB=1` | 49,152 | **750.0** (742–751) | **2,186.4** | 1,101–1,335 MiB | **3,640.7 MiB (3.56 GiB)** |
| **3** (`run 1`) | `tt=2, nt=3`, `mb=256`, `VECLIB=1` | 49,152 | **714.0** (710–715) | **2,091.1** | 1,043–1,335 MiB | **3,500.1 MiB (3.42 GiB)** |
| **6** (`OMP=2`) | `tt=2, nt=2`, `mb=256`, `VECLIB=1` | 49,152 | **397.0** (396–405) | **2,343.9** | 996–1,347 MiB | **6,742.4 MiB (6.58 GiB)** |
| **6** (`OMP=1`) | `tt=2, nt=2`, `mb=256`, `VECLIB=1` | 32,768 | **441.5** (439–444) | **2,566.7** | 960–1,172 MiB | **6,231.4 MiB (6.09 GiB)** |

**Key findings on concurrency & limiters:**
- **Memory headroom:** 3 copies now use **3.4–3.6 GiB total** out of 24 GiB RAM (down from ~15.5 GiB baseline), leaving ~20.5 GiB for macOS and other processes instead of ~8.5 GiB (keep the existing swap guard). **6 copies use 6.1–6.6 GiB total** (barely more than 1 baseline copy).
- **Thread contention:** In our 6-copy runs, `OMP_NUM_THREADS=1` (32,768 steps/copy) ran at `441.5 steps/s` per copy vs `397.0 steps/s` with `OMP_NUM_THREADS=2` (49,152 steps/copy). Because the step budget differed between those two runs, that +11.2% does not isolate OpenMP alone; `train_ppo_baseline.py` (`2a9ff71f`) sets `OMP_NUM_THREADS=1` via `setdefault` alongside `VECLIB_MAXIMUM_THREADS=1`, and neither row clears the 495 steps/s pairing bar.
- **Decision row 59 (`495 steps/s` bar for pairing two 3-copy versions/night):** Under full production `train_ppo_baseline.py` (with callbacks, TensorBoard, bundle/zip saves, and warm CPU after consecutive runs), 6 copies reached `441.5 steps/s` per copy (`2,567` aggregate), below the `495 steps/s` bar. A dedicated 10-minute cold-start trial would be needed before pairing two versions/night; meanwhile 3 copies finish a single 3-copy version faster per copy (`714–750 steps/s`, ~11.1–11.7 h for 30M steps, cutting night 2 from ~3.5 h to ~2.3–2.9 h), and 6 copies fit comfortably in RAM for 6-copy confirmatory waves.
- **Remaining training limiter:** At `1,028 steps/s` (1 copy), `train()` is bounded by ~832M exact float32 `tanh` evaluations and contiguous BLAS GEMMs across 436 hand-combo slots per rollout (`~50%`), plus `collect_rollouts()` (`policy.forward` at `B=8` + Rust `vec.step` `~15%`).

---

## 2. Evaluation (`scripts/v3_eval.py`, 50 test deals `1097000–1097049`)

A2 copy 1 `final.zip` played on arm `V3` (no AO), joker-order check **on**, `--worker-threads 1`, `7,337` total steps across 50 deals. Three alternating pairs (`Base`, `After`) per worker count launched at 15:35 SGT (load avg `5.48`, CPU `75.8%` idle, `7.2 GB` available):

| Workers / Chunks | Baseline median (`main` `f1009eb2`) | `perf-pass` median (`8ab6b9fb`) | Speedup | Per-worker peak RSS | Byte-identity (`equiv.py`) |
|---:|---|---|---:|---:|---|
| **1 / 1** | **2.48 games/s** (`148.8/min`, `20.16s`, range 20.04–20.43s) | **3.68 games/s** (`220.8/min`, `13.59s`, range 13.47–14.14s) | **1.48× (+48.4%)** | 458 MiB (unchanged) | **IDENTICAL** |
| **4 / 4** | **7.37 games/s** (`442.2/min`, `6.78s`, range 6.70–7.01s) | **10.24 games/s** (`614.7/min`, `4.88s`, range 4.88–5.07s) | **1.39× (+39.0%)** | 460 MiB (unchanged) | **IDENTICAL** |
| **8 / 8** | **9.69 games/s** (`581.5/min`, `5.16s`, range 5.03–5.68s) | **12.66 games/s** (`759.6/min`, `3.95s`, range 3.89–4.21s) | **1.31× (+30.6%)** | 461 MiB (unchanged) | not run (checked at 1w, 4w) |

*(At 8 workers over only 50 deals, ~1.5s of the 3.95s is one-time worker spawn + model load; on a full 1,000-deal / 3,000-game `V3_DEV` evaluation startup amortizes to <1%, so sustained speedup approaches the single-worker `1.48×` — ~3–4 minutes total at 12 workers.)*

**Remaining evaluation limiter:** `native_eval.FaceGame.to_dict` (`snapshot` JSON serialize + `json.loads` + recursive `from_json`) on shop/pack/PlayHand steps (which is pinned inside `native_eval.code_pins()` and `native/`), plus `native_env.step` and `JokerOrderRecorder.replay_play_orders`.

---

## 3. Behaviour & Numerical Identity Summary

- **Evaluation:** `equiv.py compare` printed `IDENTICAL` on both `w=1` and `w=4` (`5,541,477` chars JSONL, `5,476,717` chars `results.json`, `summary.json`, `v3_eval.json`).
- **Package A training (`f1009eb2..2c1b9b97`):** `0.0` ULP bit-identical weights and `deals.jsonl` at 16,384 and 49,152 steps (`NO_AO`, seed 1), verified independently by both Neon and Opus 5.5.
- **Package B training (`8ab6b9fb`):** Algebraically exact (`float64` slot-head relative error `≤ 1e-12` in `tests/test_v3_perf.py` and `≤ 8e-15` / `2.3e-15` in Opus and Astra diagnostics; `gradcheck == True`; full `train()` update within `2.2e-16` in Opus's prototype check and `2.78e-17` clipped gradient diff in Astra's `2a9ff71f` check); split-minibatch stop+resume equals uninterrupted training bit-for-bit (`tests/test_v3_perf.py`); pre-B checkpoints resume with `microbatch_size = 0` and `_fast_slot_head = False`; evaluation and `no_grad` calls always use the untouched dense path (with Package A's bit-identical gathered features).
- **Hard pins:** `public_view.digest()` = `ba50e1b769a765ba650aa894289d0a41ed4853210969e2133f03d46a11f625cd`; `native_eval.code_pins()` unchanged; `native/`, `data/`, `jobs/`, `archive/`, `.venvs/` untouched.
