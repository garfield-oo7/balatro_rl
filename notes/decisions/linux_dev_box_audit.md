# Audit: the training process on the Linux dev box, and the handoff with the MacBook

19 Oct 2026. Machine: AMD Ryzen 7 5825U (8 cores / 16 threads, Zen 3 mobile), 14.5 GB usable RAM,
4 GB swap file, NVMe, Ubuntu with kernel 7.0, CPU governor `performance` on mains power, an RTX 3050
Laptop GPU (4 GB). Until 18 Oct every run trained on the MacBook (Apple M5 Pro, 5 performance + 10
efficiency cores, 24 GB); the run08 panel work of 19 Oct was the first on this box. Every number below
was measured here with `.balatro/bin/python` (Python 3.13.16, torch 2.14.1, SB3 and sb3-contrib
2.9.0, gymnasium 1.4.0, numpy 2.5.4, jackdaw ca0c061); raw logs in `logs/audit_linux_2026-10-19/`.

## What was wrong, in order of consequence

1. **The learner would have trained on the GPU by accident.** The training script built MaskablePPO
   without a `device`, so SB3's default `auto` picks CUDA when torch sees one. On the Mac `auto` means
   CPU, so runs 01–08 are CPU runs; here the same command printed `Using cuda device`. The 19 Oct
   panel work avoided this by exporting `CUDA_VISIBLE_DEVICES=` by hand before every command (run08
   decision log, setup row), which a future session could forget. Measured, run07's recipe with
   `--subproc`, 16,384 steps: CUDA 1,095–1,135 steps/s against CPU 1,049–1,106, no gain for a 64-unit
   MLP with batch 1,024 (each rollout step moves one observation to the GPU and back), and the CUDA
   context added 0.9 GB to the learner. Fix: `--device cpu` is the default, also on `--resume`, and a
   test pins it. Running without the environment variable now prints `Using cpu device`.
2. **Memory.** A run08-style run (8 env workers, 4 hand-pool helpers each, learner) peaked at 3.8 GB
   of proportional set size, as the pre-registration measured on the Mac. On this box with about
   5 GB taken by the desktop, the browser and T3, three such runs plus a panel would not fit, and the
   19 Oct decision log already records two swap-thrash incidents (panel workers plus other programs).
   Where the memory went: each env worker held about 310 MB, and `import torch` alone costs 468 MB in
   a fresh process while all the project's own modules together cost 36 MB. The workers load torch
   because SB3's `SubprocVecEnv` runs its worker loop from a module whose import pulls in torch; the
   workers never call it (the hand summary is numpy). Fix: before the first worker starts, the script
   registers that module (and `__main__`, the default) as forkserver preloads, so the forkserver
   imports torch once and every worker forks from it, sharing the pages copy-on-write. Measured:
   plain run 3,086 → 1,412 MB, run08-style 3,817 → 1,967 MB; steps/s unchanged (1,077–1,194 against
   1,049–1,106); the trained model is bit-identical (same seed, every policy parameter equal, every
   logged metric equal). The hand-pool helpers use `spawn` and were already small (23 MB each).
3. **Panel scripts sized for the Mac.** `scripted_shop.py` and `shop_sample_size.py` defaulted to 12
   workers, `reevaluate.py` and `baselines.py` to 8. One evaluation worker peaks at 645 MB (torch, a
   model, an env), so 12 workers are 7.7 GB, which is most of what is free here. Fix: the default is
   now `scripts/machine.py`'s recommendation, min(physical cores, (available memory − 1.5 GB) / 0.75 GB),
   printed at start so the log says what ran: 8 on this box now, 15 on the Mac. `--workers N` still
   overrides. Results do not depend on the worker count (each panel seed is one process's game).
4. **Concurrency.** Two training runs side by side run at 474–476 steps/s each, against about 1,050
   alone: the 8 env workers of one run already fill the 8 physical cores, and hyper-threads add
   little for busy Python interpreters. A three-seed sweep here therefore runs the seeds one after the
   other, same total time, a third of the memory. (On the Mac three at once cost about 10%, entry 13.)
   Three at once collapse to 156–170 steps/s each, about 480 in total, less than one run alone: 27
   processes plus three learners' thread pools on 16 hardware threads. Never three at once here.
5. **Handoff was a manual copy.** The working branch `exp/run04-run05-5M` has no upstream and is 49
   commits ahead of `origin/main`; the repository arrived here as a copy of the Mac's folder, including
   a registration for a Mac worktree under `/Users/garfield007/...` (pruned; its branch was merged).
   The git-ignored folders the project needs on both sides (`runs/`, 5.2 GB; `logs/`; `runs_*.log`;
   `.claude/skills/`, the 30 project skills AGENTS.md routes to) have no documented way across.
   `requirements.txt` pinned nothing but jackdaw; the two venvs match today (same versions recorded
   in the notebook) by luck. Fixes: every package pinned; `scripts/sync_machines.sh` moves the ignored
   artefacts in either direction (rsync, dry run by default, never overwrites a newer file, never
   deletes, never the venv); README and AGENTS.md describe the two machines. Not done, owner's call:
   whether to commit `.claude/skills/` (520 KB) instead of syncing it. The branch was pushed and
   merged into `main` the same day at the owner's request.

## What was checked and left alone

- **Evaluation threads.** Every panel worker used torch's default thread count (8 here). Six
  concurrent `evaluate.py` runs of 40 seeds took 10 s each with the default and 10 s with
  `OMP_NUM_THREADS=1`, same blinds (8.18): single-observation inference never fans out, so there is
  nothing to tune and no reason to touch a setting the recorded panels ran with.
- **Start methods.** `SubprocVecEnv` uses `forkserver` on both platforms. The panel scripts' pools
  use Python's default, `fork` on Linux and `spawn` on macOS; the 900-game cross-platform replay in
  entry 27 shows the results agree, and `fork` is the lighter of the two here. Python 3.14 changes
  the Linux default to `forkserver`; nothing in the scripts depends on `fork`.
- **`DummyVecEnv` default.** Single-process training runs at 518–555 steps/s here against 1,050 with
  `--subproc` (the Mac's fast single core made the default fine there: run07 at 1,122–1,156). The
  default flag is unchanged because each run's command is recorded as given; the README now says
  `--subproc` on this box.
- **The CUDA build of torch.** PyPI's Linux torch pulls 3.2 GB of nvidia wheels and 0.9 GB of triton;
  the venv is 5.4 GB and `import torch` takes 1.9 s. With the device fixed it is harmless. The CPU
  build (`torch==2.14.1+cpu` from the PyTorch CPU index) is a one-line swap recorded in
  `requirements.txt`. Installed later the same day at the owner's request: venv 5.4 GB → 0.96 GB,
  `torch.cuda.is_available()` False, training smoke 1,050 steps/s, full test suite rerun
  (`logs/audit_linux_2026-10-19/pytest_cpuwheel.log`).
- **The hand summary, scorer and wrappers** hold no process-wide state beyond jackdaw's combo budget
  and `pure_score`'s rng mode, both set per process by the env factory; no platform-specific code.
- **Swap.** 4 GB file, swappiness 10, 1 GB in use at the time of the audit from earlier incidents.
  With the memory fixes above a run08-style run plus an 8-worker panel is about 7 GB, inside the
  9.3 GB available; keep other programs in mind before launching.
- **Simulator speed.** Random agent 1,534 steps/s (`sim_smoke.py 10`), one core. jackdaw is pure
  Python, so the Linux box's slower single core is why `DummyVecEnv` is slower here.

## Measurements

run07's recipe (`--honest-menu`, 8 envs, 16,384 steps, seed 0), steps/s per rollout after the first,
and peak proportional set size over the whole process tree:

| Configuration | steps/s | peak PSS | processes |
|---|---|---|---|
| `--subproc`, device auto (CUDA) | 1,095 / 1,135 / 1,120 | 3,960 MB | 11 |
| `--subproc`, CPU, torch default threads | 1,106 / 1,078 / 1,049 | 3,086 MB | 11 |
| `--subproc`, CPU, `--torch-threads 1` | 1,083 / 1,020 / 951 | 3,086 MB | 11 |
| default `DummyVecEnv`, CPU, 1 thread | 555 / 532 / 518 | 744 MB | 1 |
| `--subproc`, CPU, **forkserver preload** (now the code) | 1,194 / 1,163 / 1,077 | **1,412 MB** | 11 |
| run08 recipe (`--shop C --shop-pool 4 --torch-threads 1`), 4,096 steps, before | 838 (first rollout) | 3,817 MB | 43 |
| run08 recipe, **with preload** | 878 (first rollout) | **1,967 MB** | 43 |
| two `--subproc` CPU runs at once | 474–476 each | | |
| three `--subproc` CPU runs at once | 156–170 each (about 480 in total) | | |

The run08 first-rollout figures are not the trained visit rate (early episodes rarely reach a shop);
the pre-registration's 127 agent steps/s alone was measured on the Mac at the trained rate and has no
counterpart here yet. The first hour of the next shop-in-loop run on this box gives the number.

Import cost in a fresh process (PSS): numpy 22 MB, `jackdaw.env` 34 MB, all project modules 36 MB,
`torch` 468 MB, `sb3_contrib` 481 MB. One `evaluate.py` worker (run07_s1, 40 seeds): 645 MB peak.

## Files changed

- `scripts/train_ppo_baseline.py`: `--device` (default `cpu`, also on resume), `preload_forkserver()`,
  `build_parser()` split out so tests can read the defaults.
- `scripts/machine.py` (new), and `--workers` defaults in `scripted_shop.py`, `shop_sample_size.py`,
  `reevaluate.py`, `baselines.py`.
- `scripts/sync_machines.sh` (new). `requirements.txt` pinned. `README.md`, `AGENTS.md`.
- `tests/test_machine_and_launch.py` (new, 4 tests). Full suite: see `logs/audit_linux_2026-10-19/pytest.log`.

## Speed audit (same day, after the memory fixes)

Where a training step of run07's recipe goes on this box, 8 env workers, `--subproc`, measured with
timers around SB3's `collect_rollouts` and `train` and with cProfile on one env (scripts and raw
output in `logs/audit_linux_2026-10-19/speed/`):

| Part of one rollout (4,096 agent steps, 512 vector steps) | Time | Share |
|---|---|---|
| collect: env step round trip, the slowest of 8 workers each vector step | 3.64 ms × 512 = 1.86 s | 44% |
| collect: policy forward for the 8 observations | 0.75 ms × 512 = 0.38 s | 9% |
| collect: `action_masks` round trip to the workers | 0.30 ms × 512 = 0.15 s | 4% |
| collect: SB3 bookkeeping (observations to tensors, rollout buffer, dict stacking) | about 1.5 ms × 512 = 0.8 s | 19% |
| train: 10 epochs × 40 minibatches of 1,024 | 1.0 s | 24% |

Torch threads for the update: 8 (default) and 4 are equal, 2 costs 7%; left at the default. The
pickled observation is 9.3 KB per env per step, so the pipes are not the cost; the lockstep wait is.

Inside one env step (1.58 ms on average in a worker; cProfile over 3,000 random steps):

| Component | Per step | Note |
|---|---|---|
| jackdaw `_enumerate_actions`: itertools over the hand's 218 combinations, twice, then 452 `FactoredAction` objects | 0.60 ms | **cached now**, see below |
| honest menu: `score_hand` on every structural combo of the hand (about 5 per playing decision) | 0.58 ms | the feature itself |
| `pure_score` thaw per scored combo (pickle round trip so the live game is never touched) | 0.28 ms | by design (entry 19) |
| jackdaw observation encoding (`encode_global_context`, enum attribute access) | 0.20 ms | upstream |
| hand summary and honest menus (`compute_features`, `compute_honest_menus`) | 0.16 ms | |
| `RunWrapper.action_masks` (two passes over the 500-entry table) | 0.03 ms | |

**Change made: `install_fast_enumeration()` in `scripts/balatro_wrappers.py`**, called by `make_base_env`
in every process. The combination list is a pure function of (legal card indices, min, max): cached
with `lru_cache` (10 distinct keys in 3,000 steps). `FactoredAction` is a frozen dataclass: interned,
so the 452 objects per step are looked up, not built. Jackdaw's module names are replaced in its
namespace, as `set_combo_budget` already does for the budget. The legacy 200-combo dropout still
samples from the same list with the same rng. `BALATRO_FAST_ENUM=0` turns it off.

Checks: action tables identical element for element over 3,000 random steps with and without the
cache; a 16,384-step training run with the same seed gives a bit-identical model (every parameter
equal) with it on and off; the test suite passes (`pytest_fastenum.log`).

Measured gain: one env step 696 → 873 steps/s single process (+25%); end to end, SB3's `fps` per
rollout 999–1,032 → 1,292–1,368 (+30%), the whole 16,384-step smoke 944 → 1,201 steps/s. The run08
recipe gains less in proportion: its time is in the shop's valuation (pooled, entry 27), which this
does not touch, and which was not re-profiled because the next experiment is not a shop-in-loop run.

Left on the table, in order of size, none behavior-free enough to do without a reason:
- SB3's per-step bookkeeping (about 19%): a leaner collect loop would mean copying MaskablePPO
  internals; upstream code, not ours.
- The lockstep wait (the slowest of 8 envs sets the pace; mean step 1.1 ms after the cache, round trip
  2.6 ms): an asynchronous vector env changes which transitions land in which rollout, so it is a
  recipe change, not a speedup.
- The `action_masks` round trip (4%): the masks could ride along in `info`; it touches the mask path,
  which the dead-end guard and the Cerulean Bell fix live on, for a 4% gain.
- The honest menu's scoring (about 35% of an env step): the feature, scored through jackdaw's
  `score_hand`; faster only by changing upstream code.
