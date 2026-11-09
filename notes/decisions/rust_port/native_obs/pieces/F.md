# Piece F: the native vector env and its SB3 adapter

10 Nov 2026, Opus 5.5 sub-agent, branch `worktree-agent-a2188c8ae528c192b` (from `rust-native-obs` 1e5a5de, "Recorder:
native game seed accessor"). Spec: `../plan.md` section 10, amendments 1 and 8.

## Result in one paragraph

`NativeVecEnv` steps N native envs in Rust on a thread pool with the GIL released and speaks SB3's `VecEnv`
protocol exactly as `DummyVecEnv` over Python `NativeEnv`s does. **G4** passes bit for bit (observations, rewards,
dones, infos with `terminal_observation` and `TimeLimit.truncated`, `reset_infos`, masks; types and key order
included): against `DummyVecEnv` of single native envs for n = 1 and 8, actions 500 and 640, with and without the
discard menu, 1/3/8 threads, step caps 6 and 60 (24 cases, 36,720 env steps); against `DummyVecEnv` of the **Python
stack** (`train_ppo_baseline.make_env`) for run07 and run10, n = 4 (2,880 env steps). **G2**: run07_s1 and run10_s1
load on `NativeVecEnv` and their deterministic actions equal those on the Python stack for 600 env steps each. **G7**:
one real `MaskablePPO.learn` rollout (64 steps x 2 envs) plus one update from each checkpoint gives the same rollout
buffer and the same parameters after the update, bit for bit, on both routes. The retained-result test passes. Speed
(one measurement, Mac, section 5): with the checkpoint in the loop `NativeVecEnv(8)` makes 14,300 (run07) and 6,200
(run10) env steps/s at 4 or 8 threads, against 2,160 and 655 for `SubprocVecEnv(8)` of the Python stack (6.6x and
9.4x). Thread scaling stops near 4 threads; the measured cause is load imbalance between envs, plus allocator
contention (section 5).

## 1. What was built

| Path | What |
|---|---|
| `native/crates/balatro_native/src/pool.rs` | jackdaw's vector-env thread pool, copied from `crates/jackdaw-env/src/pool.rs` at cb107f4 (MIT, attribution in the header; jackdaw keeps the module private). Changes: header, thread name, the child test's env var. Its 8 unit tests pass in this crate |
| `native/crates/balatro_native/src/vector.rs` | `NativeVecEnv { envs: Vec<Mutex<NativeEnv>>, pool }`: `map` (threads claim envs from an atomic counter, so the caller alone finishes a job if no worker joins), `step(actions)` (step; if terminated or truncated, `reset(None)`: DummyVecEnv's autoreset), `reset(seeds)`, `action_masks(indices)`, `env(i)` |
| `native/crates/balatro_native/src/py_vec.rs` | PyO3 class `balatro_native._native.NativeVecEnv`: `reset(seeds)` and `step(actions)` run under `py.detach` (GIL released); stacked observations as one fresh `bytearray` per key (`n x len` float32); terminal observations and reset infos per env; `action_masks_all(indices)`; per-index `reset_one`, `step_one`, `action_masks_one`, `table_tuples_one`, `wrapper_state_json`, `snapshot`, `state_hash`, `phase`, `game_seed`, `episode_count`, `step_count`, `actions`, `np_rng_state` get/set; `close()` drops the envs and joins the pool |
| `scripts/native_vec_env.py` | `NativeVecEnv(VecEnv)`, `NativeEnvSlot` (a `native_env.NativeEnv` whose Rust half is env i of the vector), `make_native_vec_env(n_envs, seed_prefix="TRAIN", honest_menu=True, discard_menu=False, actions=500, max_steps=600, threads=None)`; env i plays prefix `f"{seed_prefix}{i}"` as `train_ppo_baseline.make_env(i, ...)` (pass `seed_prefix=f"TRAIN{seed}x"` for `--seed-in-prefix`). `threads=None` means min(N, cpu count) |
| `native/crates/balatro_native/tests/F_vector.rs` | Rust G4 (vector vs independent envs) and an ignored speed test (`F_speed_rust_only`) |
| `tests/test_native_F.py` | Python G4 (native and Python stack), attribute protocol, retained results, G2, G7, negative controls of the comparison |
| `tests/test_native_F_bench.py` | the speed measurement (a script; pytest collects nothing) |

### The SB3 contract, point by point (`dummy_vec_env.py`, `base_vec_env.py`, SB3 2.9.0 in the Mac venv)

| DummyVecEnv behaviour | NativeVecEnv |
|---|---|
| `step_wait`: `buf_rews` float32, `buf_dones = term or trunc`, `info["TimeLimit.truncated"] = trunc and not term`; when done `info["terminal_observation"] = obs` then `env.reset()` (no seed, no options), `reset_infos[i]` = its info | same; info keys in the same order (env keys, `TimeLimit.truncated`, `terminal_observation`) |
| obs via `deepcopy(buf_obs)` (an `OrderedDict` in `obs_space_info` key order), `np.copy` of rewards and dones, `deepcopy` of infos | every array new per call (`np.frombuffer` over a new bytearray, or a new numpy array), `OrderedDict` in the same key order |
| `reset()`: `env.reset(seed=self._seeds[i], options only if non-empty)`, then `_reset_seeds`, `_reset_options` | same; options reach no env (the single `NativeEnv.reset` ignores them too) |
| `seed(s)`, `set_options` | inherited from `VecEnv` |
| `get_attr`/`set_attr`/`env_method`/`env_is_wrapped` over `self.envs` (`get_wrapper_attr`) | the same bodies over `NativeEnvSlot`s; `has_attr` inherited. `env_method("action_masks")` (sb3-contrib `get_action_masks`) takes one Rust call; `NativeVecEnv.action_masks()` returns the stacked `(n, A)` array. `env_method("step", a, indices=[i])` steps env i alone (no autoreset), as DummyVecEnv calls the env |
| `metadata = env.metadata`; `render_mode` from `get_attr` | same |
| `close()`: `env.close()` per env | same, then the Rust envs and pool threads are dropped; earlier arrays stay valid |

**One difference (errors only):** an engine error (IllegalActionError and the like) in env i raises the lowest
failing index's error after **all** envs were stepped; DummyVecEnv stops at env i and leaves envs after it unstepped.
Training never sends an illegal action (MaskablePPO samples within the mask), so this only matters for scripts that
catch the error and continue.

## 2. Shared-file changes (for the coordinator)

All additive; no behaviour of existing code changes.

- `src/lib.rs`: `pub mod pool; pub mod vector;` (after `pub mod table;`), `#[cfg(feature = "python")] mod py_vec;`
  (after `mod py;`), and "F: `pool`, `vector`, `py_vec`" in the module doc.
- `src/py.rs`: `pub(crate)` on `err`, `bool_bytes`, `obs_dict`, `info_dict`, `table_list`, `RngTuple`, `rng_tuple`,
  `rng_from_tuple`, `make_base` (were private); in `mod _native`:
  `#[pymodule_export] use crate::py_vec::PyNativeVecEnv;`.
- No `Cargo.toml` change: the pool is a copy (no rayon), arrays cross as bytearrays (no rust-numpy).
  `python/balatro_native/__init__.py` is unchanged; `native_vec_env.py` imports `balatro_native._native.NativeVecEnv`.
  The coordinator may add it to `__init__`'s import list.

## 3. Tests and their numbers (Mac, release, 10 Nov)

Tested `.so`: `~/jru/native_obs/agents/F/venv/.../balatro_native/_native.abi3.so` sha256
`e69e766a953e2e96068f92c8773a212dfe591c08118ba26059d5a2efb9bd6aab` (wheel `78c11522...b6d5a`), default features
(system allocator), built from this branch's `src/` (commit below). Versions: numpy 2.5.4, gymnasium 1.4.0, SB3 and
sb3-contrib 2.9.0, torch 2.14.1 (the shared `req_nojd.txt`). Game seeds 785601-785899.

| Test | What it drives | Result |
|---|---|---|
| `F_vector.rs` `F_vector_equals_independent_envs` | Rust `NativeVecEnv` vs n independent `NativeEnv`s, run07 and run10, (n, threads) = (1,1), (8,1), (8,4), (8,8); per-env caps 600/5/6/25+13i; dead-end actions; two seeded rounds of 150 steps with unseeded autoresets. Compared every step: obs, reward bits, term, trunc, info, autoreset obs+info, masks, table RNG state, game seed, episode count | 15,000 env steps, 0 differences; per n=8 case 329 autoresets, 100 truncated by the cap, 4 terminated and truncated in the same step |
| `test_G4_vec_equals_dummy_of_native_envs` | `NativeVecEnv` vs `DummyVecEnv([NativeEnv(prefix i)])`, n = 1 (1 thread) and 8 (3 and 8 threads), (discard menu, actions) in {(no, 500), (yes, 640), (no, 640), (yes, 500)}, caps 6 and 60; `seed(785701)`+`reset`, 90 steps, `seed(785751)`+`reset`, 90 steps, unseeded `reset`, 90 steps; script = hash-picked legal action, dead end on a per-env schedule | 24 cases, 36,720 env steps, all equal (n=8, cap 60: 268 episode ends of which 54 truncated, 54 dead ends, 214 terminated) |
| `test_G4_vec_equals_dummy_of_python_stack` | `NativeVecEnv(4)` (4 threads) vs `DummyVecEnv` of `train_ppo_baseline.make_env(i, True, cap, wrapped=True, honest_menu=True, discard_menu, actions, seed_prefix="FVP")`, run07 and run10 each in its own process, caps 60 and 6, seeds (785831, 785841, unseeded) and (785871, unseeded, 785875), 60 steps per phase | 2 x 1,440 env steps, all equal; per env config 211 episode ends (125 truncated, 38 of them dead ends) |
| `test_attribute_protocol` | n = 4 (run10 flags): spaces, `render_mode`, `metadata`, `has_attr` (incl. a missing name), `get_attr`/`set_attr` with index lists, `env_method("action_masks")` with list and int indices, stacked masks, `table_tuples`, state hashes, RNG states, wrapper state JSON, `env_is_wrapped(Monitor)`, `env_method("step")` and `env_method("reset", seed=)` on one env, a vector step after them, `set_options` + `reset`; `reset()` after `close()` raises | all equal to DummyVecEnv |
| `test_retained_results_are_never_overwritten` | 3 envs, cap 20: every reset obs, mask array and step tuple kept by reference and deep-copied; 120 steps (in-place reward edit as MaskablePPO's bootstrap does), a reseed and reset midway, then `close()` | every kept object equals its copy (terminal observations included) |
| `test_G2_load_and_predict` | `MaskablePPO.load(run07_s1 / run10_s1, env=...)` on `NativeVecEnv(4)` and on `DummyVecEnv` of the Python stack; seed 785851; 150 vector steps of deterministic `predict` with `get_action_masks` | actions and step outputs equal for 600 env steps each (68 and 71 distinct actions; 5 episode ends each) |
| `test_G7_rollout_and_update` | per route: `torch.set_num_threads(1)`, `MaskablePPO.load(ckpt, env, n_steps=64, batch_size=64, n_epochs=1)`, `set_random_seed(785861)`, `learn(128, callback=[train_ppo_baseline.stats_callback()])`; 2 envs | rollout buffer (observations per key, actions, action masks, rewards, episode starts, values, log probs, returns, advantages), the 13 parameter tensors after the update (319,416 values run07, 546,118 run10; all 13 changed by the update) and the callback's counters equal bit for bit. 128 rollout steps; episode starts 5 (run07) and 3 (run10) |
| `test_same_is_strict` | negative controls of the comparison: one float32 bit, key order, int vs float, last bit of a float64 | each fails |

The rest of the suite on the same build: `cargo test --release` (with `NOBS_FX_DIR`) all pass; `pytest
tests/test_native_*.py` 52 passed, 3 skipped (they need `NOBS_FX_DIR` or `NOBS_E_CKPT_DIR`, not set in that run).

Not covered: NotPorted and Vetoed steps inside the vector (no natural instance; the single env's paths are reused
unchanged), an engine error inside a vector step (section 1), more than 8 envs, and Linux (no build there).

## 4. How to rerun

```bash
rsync -a --delete --exclude=.git --exclude=__pycache__ --exclude=target --exclude=third_party ./ mac:jru/native_obs/agents/F/wt/
ssh mac; cd ~/jru/native_obs; export CARGO_TARGET_DIR=~/jru/native_obs/agents/F/target
./q.sh F bash -c "cd agents/F/wt/native && cargo test --release --test F_vector -- --nocapture"
./q.sh F bash -c "cd agents/F/wt/native && ../../venv/bin/maturin build --release -i ../../venv/bin/python --out ../../dist"
UV_CACHE_DIR=agents/F/uvcache /opt/homebrew/bin/uv pip install --python agents/F/venv/bin/python --no-deps --force-reinstall agents/F/dist/*.whl
./q.sh F bash -c "cd agents/F/wt && ../venv/bin/python -m pytest -q tests/test_native_F.py"     # G2/G7 read ~/jru/stage2_1113/ckpt
./q.sh F bash -c "cd agents/F/wt && ../venv/bin/python tests/test_native_F_bench.py ../bench.json 5000 native4:ckpt07,subproc:ckpt07"
```

## 5. Speed (one measurement, not repeated)

Mac (15 cores), 10 Nov 02:38-02:42. 8 envs, 5,000 vector steps (40,000 env steps) per row after a seeded reset;
steps/s = env steps / wall time of the loop (`get_action_masks`, the driver, `step`). Driver "random": uniform over
the legal actions (random play loses the first blind in about 9 steps, so it measures mostly blind-select and
hand-play states); "ckpt": run07_s1 / run10_s1 deterministic `predict`, torch 1 thread. No other queue job held a
slot during the rows (`other_queue_slots_busy_at_end` 0 for all), but the Mac's 1-minute load average was 5.3-6.9
from processes outside the queue. Raw rows: `~/jru/native_obs/agents/F/bench_all.json`.

| Route | random run07 | random run10 | ckpt run07 | ckpt run10 |
|---|---|---|---|---|
| `SubprocVecEnv(8)`, Python stack (8 processes) | 2,861 | 683 | 2,161 | 655 |
| `NativeVecEnv(1)` (1 env, 1 thread) | 17,340 | 4,718 | 4,431 | 2,523 |
| `NativeVecEnv(8)`, 1 thread | 23,302 | 5,013 | 12,204 | 4,098 |
| `NativeVecEnv(8)`, 4 threads | 38,182 | 9,143 | 14,253 | 6,274 |
| `NativeVecEnv(8)`, 8 threads | 36,475 | 8,902 | 14,315 | 6,174 |
| best native / Subproc | 13.3x | 13.4x | 6.6x | 9.4x |

Verdict: faster, a ballpark from one run per row (benchmark checklist: not repeated, so no range; quote the ratios
as "about 7-13x"). Same work on every route: each driver ended the same number of episodes on every route (random
4,522, ckpt run07 531, ckpt run10 559), as it must when the games are equal; no row raised. Both sides ran as
training runs them (8 envs, the training factory, `SubprocVecEnv` with the forkserver preload). With the checkpoint
in the loop, `step` is about half the time at 4-8 threads (ckpt run07, 8 threads: 1.34 s of 2.79 s inside `step`;
the forward pass and `get_action_masks` take the other 1.45 s). The Python half of `step` (info dicts and arrays)
costs roughly 0.05-0.15 ms per vector step (Python `step` time minus the Rust-only time below; different action
scripts, so approximate).

**Why 8 threads are no faster than 4** (Rust only, `F_speed_rust_only`, same script for all rows; no other queue job held a
slot at its start or end):

| | threads 1 | 2 | 4 | 8 | ceiling from imbalance |
|---|---|---|---|---|---|
| run07, system allocator (env steps/s) | 30,080 | 44,950 | 59,455 | 64,917 | 4.4-4.9x |
| run07, mimalloc v2 | 33,813 | 53,169 | 76,444 | 100,822 | 4.3-4.4x |
| run10, system allocator | 5,267 | 7,672 | 10,595 | 11,269 | 2.9-3.1x |
| run10, mimalloc v2 | 5,841 | 10,017 | 13,492 | 13,362 | 2.9-3.0x |

"Ceiling from imbalance" = (sum of the envs' own step times) / (sum over vector steps of the slowest env's step
time): a vector step lasts as long as its slowest env, so with one env per thread no thread count beats it. For run10
it is about 3x: the discard-menu states cost much more than the others, and in most vector steps one env holds the
rest up. Second limiter: the system allocator. The envs' summed own step time grows with threads (run10: 7.5 s at 1
thread, 10.4 s at 8; with mimalloc v2 6.8 s to 8.6 s), so allocation contends across threads; mimalloc v2 is 10-27%
faster at 1-4 threads here.

What this means for the next steps (proposals, not done): more envs than threads per vector (16 envs on 8 threads
evens out the slow states) or overlapping the policy's forward pass with the env step would lift the imbalance
ceiling; the allocator choice (A.md section 6) is worth revisiting with these numbers (mimalloc v2 passed piece A's
mixed-process test). The `SubprocVecEnv` comparison is one run per row under a background load of about 6; repeat it
on an idle machine before quoting the ratio as a result.

## 6. Notes for the coordinator

- `threads` default: `make_native_vec_env(threads=None)` uses min(N, cpu count). The data above says 4 threads equal
  8 and allocator contention grows with threads; for training on the Linux box (8 cores, shared with the learner's
  torch threads) pass `threads=4` until the imbalance ceiling is addressed.

- Commit: see the final reply (this file is in it).
- The Mac folder holds `agents/F/{wt,venv,target,dist,uvcache,bench_le4.json,bench_all.json,bench_probe.json}`;
  cargo used the shared `~/.cargo/registry` (no new crates).
- The Python stack's `set_action_space` is process-wide, so the Python-stack comparisons run each env config in its
  own process (`python tests/test_native_F.py pystack|g2|g7 run07|run10`, called by the pytest tests).
