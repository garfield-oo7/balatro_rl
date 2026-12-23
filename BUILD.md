# Build and test from a clean clone

Run on 23 Dec 2026 on Linux x86_64 (8 cores, 14.5 GB RAM), Python 3.13.16, uv 0.13.1, Rust 1.98.1, git, no GPU.
Run every command from the repository root. Times are from that machine.

You need `git`, [uv](https://docs.astral.sh/uv/) and [rustup](https://rustup.rs/). `native/rust-toolchain.toml` pins
Rust 1.98.1, which rustup installs on first use. Clone with git: training manifests and one test read `git` state.
Disk: 0.95 GB for `.venv`, 0.25 GB for the release build, 1.9 GB more for `cargo test` (see step 4).

## 1. Python environment

```bash
uv venv --python 3.13 .venv
# Linux only: the CPU build. Without this line uv picks the default CUDA build, which is several GB.
uv pip install --python .venv/bin/python --index-url https://download.pytorch.org/whl/cpu "torch==2.14.1+cpu"
uv pip install --python .venv/bin/python -r requirements-rust.txt
```

Observed: 18 s and 6 s the first time, under 1 s each on a rerun from uv's cache.

## 2. Simulator source and the env crate

```bash
native/fetch_jackdaw.sh https://github.com/garfield-oo7/jackdaw-balatro.git
uv pip install --python .venv/bin/python ./native
.venv/bin/python -c "import torch, balatro_native as b; print(torch.__version__, b.JACKDAW_SHA)"
```

Observed:

```
third_party/jackdaw at 8eb474efd23f21eb12bc4f68648512a808fdfdcd                      (5 s; 17 s on the first fetch)
Built balatro-native @ native ... Installed 1 package                                 (80 s)
2.14.1+cpu 8eb474efd23f21eb12bc4f68648512a808fdfdcd
```

## 3. Python tests

```bash
OMP_NUM_THREADS=4 .venv/bin/python -m pytest -q -rs @tests/current.txt
```

Observed: 1,003 passed, 268 skipped, 0 failed, in a fresh `--depth 1` clone with `HOME` set to an empty folder. The
trainer tests write large checkpoints to the temporary folder. If `/tmp` is a small tmpfs or has a quota, set `TMPDIR`
to a folder on disk; otherwise they fail with `Disk quota exceeded`.

`tests/current.txt` lists the tests of the current agent. The other 27 `test_*.py` files cover the October and November
agents. Some of those fail outside the original machines, because they need old models or a frozen checkout, and a few
no longer match the current simulator version. They are kept as a record.

What the 268 skips are:

| Skips | Reason |
|---|---|
| 179 | Apple Silicon only: Metal trainer, MPS, Accelerate/AMX actor and evaluator |
| 40 | no driver model (below) |
| 22 | v1 observation leaks and Aura cases that jackdaw 1.3.0 changed |
| 16 | need old checkpoints that are not published |
| 9 | need recorded fixtures that are not in the repository |
| 2 | refusal tests for options this build has |

40 tests play games with a trained network and skip unless you name one. It must be an obs v3 model trained without
`--joker-moves`, with its `manifest.json` beside it:

```bash
BALATRO_DRIVER_MODEL=path/to/final.zip .venv/bin/python -m pytest -q tests/test_joker_order_check.py \
  tests/test_native_eval.py tests/test_native_replay.py tests/test_v3_eval.py tests/test_v3_eval_perf.py tests/test_v3_play.py
```

Observed with a 30M-step model that is not published: `118 passed, 7 skipped` (177 s). With a 4,096-step model from step 5 (without the
joker-move options): `7 failed, 111 passed, 7 skipped`. The 7 failures are minimum-coverage checks: an untrained network
does not reach the later antes they need.

## 4. Rust tests

```bash
(cd native && cargo test --locked)
```

Observed: 83 passed, 0 failed, 1 ignored (84 s). `CARGO_PROFILE_DEV_DEBUG=0` cuts the debug build from about 1.9 GB to
0.4 GB. 13 checks print `SKIPPED: no fixture files` (visible with `-- --nocapture`) and still count as passed; they
replay recorded games that are not in the repository.

## 5. Train a tiny model

This is the recipe of the best v3 runs, cut to 4,096 steps.

```bash
.venv/bin/python scripts/train_ppo_baseline.py --policy v3 --obs-version v3 --reward v3 --native \
  --discard-menu --shop-actions --actions 2304 --max-steps 1000 --shop-visit-cap 30 \
  --timesteps 4096 --n-envs 8 --n-steps 256 --batch-size 512 --n-epochs 5 \
  --lr 0.0003 --lr-schedule linear --lr-final 3e-05 --schedule-steps 4096 \
  --ent-coef 0.03 --ent-schedule linear --ent-final 0.005 \
  --gamma 0.99 --gae-lambda 0.95 --norm-reward \
  --joker-moves --slot-act silu --jm-substep-gamma 0.997 --jm-substep-lambda 0.95 \
  --seed-in-prefix --torch-threads 4 --native-threads 3 --log-interval 1 \
  --seed 1 --run-name smoke_s1
```

Observed (28 s): `done: 4096 steps in 0.4 min (160 steps/s incl. training); model at runs/jackdaw_1.3.0/smoke_s1/final.zip`

The full runs (`v3-ent100-jm-silu-200m`) used `--timesteps 200000000 --n-steps 1024 --batch-size 2048
--schedule-steps 200000000 --ent-schedule-steps 100000000 --torch-threads 2 --log-interval 10 --keep-ckpt 2
--keep-ckpt-at 100000000 150000000`, seeds 1 to 3, with the Mac fast paths on.

## 6. Evaluate, check, build the results page

```bash
.venv/bin/python scripts/v3_eval.py --models runs/jackdaw_1.3.0/smoke_s1/final.zip --block V3_SMOKE --n 10 --workers 2 --out runs/eval_smoke
.venv/bin/python scripts/ao_check.py runs/eval_smoke
.venv/bin/python scripts/finalize_panel.py runs/eval_smoke
.venv/bin/python scripts/build_results_page.py
```

Observed (evaluation 2.6 s): 10 games, 0 wins, 0 masked actions, 0 dead ends; `runs/eval_smoke: PASS`;
`wrote site/results_dashboard.html`, which is a tracked file. A 4,096-step network does not win; this only shows the pipeline runs.

A result is three training seeds on `--block V3_DEV` (1,000 deals each). `scripts/panel_valid.py` then checks the output,
and `scripts/export_v3_rows.py OUT RECIPE STEPS CODE --append data/jackdaw_1.3.0/v3_dev_eval.csv` records it. Both refuse
anything else, including this smoke.

## Platform limits

- **Fast paths are Apple Silicon only.** `scripts/v3_metal_train.*`, `v3_mps.py`, `v3_amx.*` and `v3_eval_amx.*` compile
  on demand on macOS and turn themselves off elsewhere. On Linux the trainer uses PyTorch on the CPU and `--fast-amx`
  falls back to the normal evaluator.
- **Linux is for building, testing and small runs.** A rough extrapolation from the smoke's 160 steps/s puts a 200M-step
  run at about two weeks.
- **`engine.official` is `false` in Linux manifests.** The code lists only the macOS wheel hash for jackdaw 1.3.0. The
  flag is a record and blocks nothing.
- **Keep the hashed sources unchanged if you want to evaluate a published model.** `public_view.digest()` hashes 12
  Python files and every `native/crates/balatro_native/src/*.rs`, comments included. The evaluator refuses a model whose
  manifest has another digest.
- Not tested here: macOS, Windows, Linux on ARM (`requirements-rust.txt` has no wheel line for the last two).
