# Stage 1 step 8: speed table of the plain env (measurement, not a gate)

9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_speed.md`); the harness refused the report write, so the coordinator
saved this text (condensed; every number kept). Worktree HEAD `fa4678a`; frozen checkout `pre-rust-port` at `38087c5`
(jackdaw 42404f6 in `py-42404f6`). sha256 (12 chars): this worktree `balatro_wrappers.py` 8c5ff9832d2d, `compat_env.py`
555f3f85ed49, `obs_compat.py` a65b92afa352; frozen `balatro_wrappers.py` 766db06866bc; Mac copies match.

## Verdict

On the plain env (random play, Ante 1) the 0.2.3 compat env is **2.5x** 42404f6 on the Linux box (6,974 vs 2,771 steps/s)
and **3.2x** on the Mac (17,155 vs 5,301). Both engines play the same games (identical action sequence at every config on
both machines). The fast path (upstream defaults, a different env) is about 6x the compat env. 640 slots cost at most 3%;
budget 200 is slower than 218 on both engines (subsampler draw). This is not the training env: training adds run07's honest
menu and shop C, which entry 37 found dominate the step; Stage 2's honest-menu table forecasts training speed.

## Table

Random play over the legal mask, 20,000 steps per run, one process, no network. Linux: core 4, `OMP_NUM_THREADS=1`, 5
repeats interleaved; the brief's number is the median of repeats 1-3. Mac: one process at a time, 3 interleaved repeats.

| Row | Env | Slots / budget | Linux median of 3 | Linux median of 5 [range] | Mac median of 3 [range] | Steps/ep | Episodes |
|---|---|---|---|---|---|---|---|
| 1 | 42404f6 plain (`RunWrapper(make_base_env)`) | 500 / 218 (training default) | **2,771** | 2,735 [2,689-2,784] | 5,301 [5,268-5,301] | 8.88 | 2,252 |
| 2 | 0.2.3 compat (`RunWrapper(make_base_env)`) | 500 / 218 | **6,974** | 6,871 [6,644-6,981] | 17,155 [17,060-17,259] | 8.88 | 2,252 |
| 1b | 42404f6 plain | 640 / 218 (run10) | 2,703 | 2,703 [2,660-2,728] | 5,266 [5,263-5,313] | 8.88 | 2,252 |
| 2b | 0.2.3 compat | 640 / 218 | 6,858 | 6,844 [6,738-6,930] | 17,220 [17,132-17,279] | 8.88 | 2,252 |
| 1c | 42404f6 plain | 500 / 200 (legacy) | 2,473 | 2,473 [2,451-2,499] | 4,833 [4,828-4,873] | 8.87 | 2,255 |
| 2c | 0.2.3 compat | 500 / 200 | 5,486 | 5,470 [5,424-5,646] | 13,392 [13,304-13,434] | 8.87 | 2,255 |
| 3 | 0.2.3 fast path (`BalatroGymnasiumEnv(DirectAdapter)`, upstream defaults) | Rust table | **41,354** | 41,142 [40,605-42,564] | 107,088 [106,929-107,485] | 9.22 | 2,170 |
| 3' | same, 200,000 steps | Rust table | 42,117 | 41,978 [40,578-42,163] | 108,483 [107,989-109,189] | 9.18 | 21,776 |

Ratios (Linux / Mac): compat over 42404f6 2.52x / 3.24x (500/218), 2.54x / 3.27x (640/218), 2.22x / 2.77x (500/200);
fast path over compat 5.9x / 6.2x. Rows 1x and 2x have the same trajectory; every run had 0 truncations, 0 dead ends, 0
wins; repeats give the same episode count and trajectory hash. Rows 1-2 settings: `max_steps=600`, `seed_prefix="BENCH"`,
`mask_idle=True`, `full_combos` from the budget, `actions` from the slots (`evaluate.make_env`'s plain env, entry 37's
`base`). Row 3: upstream's env, no `RunWrapper` (idle not masked, `max_free_moves=10`, `on_refusal="truncate"`,
`max_steps=10000`, `b_red` stake 1 per `rust_gym.py:160-161`): scale only, not a comparison.

## Per-step cost (Linux, 500/218)

| Row | `action_masks` | `step` | `reset` | loop overhead |
|---|---|---|---|---|
| 42404f6 | 5.5% | 64.7% | 23.9% | about 6% |
| compat | 12.6% | 63.5% | 9.9% | about 14% |
| fast path | 4.2% | 29.1% | 16.7% | about 50% |

cProfile (one run per row, not used for speed numbers; `profile_*.txt`):
- **42404f6** (18.6 s): `encode_observation` 6.2 s (33%; `encode_global_context` 3.8 s), Python `game.step` 3.9 s (21%),
  reset 4.5 s (24%), `_enumerate_actions` 0.76 s (4%), `RunWrapper.action_masks` 0.59 s (3%). Limiter: the pure-Python
  observation encoder and engine.
- **compat** (5.0 s): `compat_env._enumerate_actions` 1.07 s (21%), Rust step via `game_interface.step` 0.52 s (10%),
  `_build_obs` 0.32 s + `ObsCompat.apply` 0.28 s (12%), `RunWrapper.action_masks` 0.45 s (9%), `game_state` reads 0.34 s (7%;
  3.3 calls per step), reset 0.45 s (9%), `json` in upstream's `encode_action` 0.10 s. Limiter: Python glue spread across
  table, mask, observation, state reads; the Rust engine is about a tenth.
- **fast path** (0.72 s): Rust `GymEnv.step` 0.089 s (12%). Limiter: the harness; 41k steps/s is a lower bound.

## Load at measurement time

Linux (05:01:27-05:04:43 +08): load 0.84-1.81 on 16 threads; Balatro under Proton 35.7% of one core, `balatrollm` 3.3%, T3,
browser and Claude sessions 1-4% each; no shop03 or helper training process visible; core 4 `performance`, 2.97-4.27 GHz;
`machine.py`: x86_64, 8 physical cores (16 threads), 14.5 GB, 9.1 GB available, 8 workers. Mac (05:01:47-05:02:43): Apple
M5 Pro, load 1.44-1.74 on 15 cores, no process above 2.5%; `machine.py`: arm64, 15 cores, 24.0 GB, 9.7 GB available, 10
workers.

## Commands

```bash
# Linux: speed/run_linux.sh (rows interleaved, 5 rounds, then 3 cProfile runs)
taskset -c 4 env OMP_NUM_THREADS=1 ~/.cache/jdvenvs/py-42404f6/bin/python -I bench_speed.py ~/.t3/worktrees/balatro_rl/pre-rust-port plain 500 218 20000 <rep>
taskset -c 4 env OMP_NUM_THREADS=1 ~/.cache/jdvenvs/py-rust023/bin/python -I bench_speed.py ~/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade plain 500 218 20000 <rep>
taskset -c 4 env OMP_NUM_THREADS=1 ~/.cache/jdvenvs/py-rust023/bin/python -I bench_speed.py ~/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade fast 0 0 20000 <rep>
# also 640 218, 500 200, fast 200000; append "profile" for cProfile. Mac: ~/jru/speed/run_mac.sh. Table-size probe: probe_tables.py <checkout>
```

Seeds 720001 upwards (plain rows to 722256; 200,000-step fast row to 741777); actions from `default_rng(0)`. Engine label from
package metadata (`reevaluate.jackdaw_commit()` raises on the wheel, as expected). Files: `bench_speed.py`,
`probe_tables.py`, `run_linux.sh`, `run_mac.sh`, `run_linux.log`, `linux.jsonl` (40 rows), `mac.jsonl` (24), `mac_raw.txt`,
`machine.txt`, `load_*.txt`, `profile_{py42404f6,compat,fast}.txt`.

## Benchmark checklist

1. Why not double: limiters named above; in the compat env the Rust engine is about 10% of the step, the table build 21%;
   the next factor would come from moving the table to Rust (outside Stage 1).
2. Tuned: rows 1 and 2 share factory arguments, wrapper, slots, budget, seeds and action stream; all three configs on both
   engines. Honest-menu and shop C envs not measured (Stage 2-3 tables).
3. Limits: episode counts and trajectories match, so 2.5x is the same work done faster.
4. Errors: 64 runs, 0 truncations, 0 dead ends, 0 empty masks.
5. Reproduces: Linux spread at most 5%, Mac under 1%; trajectory hashes identical across repeats. Entry 37 measured
   42404f6 at 2,269 steps/s on this box, today 2,771 (+22%); likely cause: entry 37's `cpu.txt` recorded `powersave` (57%
   clock), today `performance` (untested). Compare rows only within this table.
6. Matters: partly. Plain env random play (8.9 steps per game, no shop) runs only the base env; training adds the hand
   summary, honest menu and network (entry 37: run07's env 813 steps/s vs the plain env's 2,269). End-to-end training gain is
   smaller than 2.5x and not measured here.
7. Happened: 8.88 steps per episode matches entry 37 (about 8.9) and the smoke test (9.1); identical 20,000-action sequences
   on both engines at each config, on both machines (a weak parity side-check, not the T gate).

Side observations: 640 slots change the trajectory relative to 500 (6 of 20,000 steps have tables over 500 entries, largest
546, median 452, identical on both engines); budget 200 adds an `rng.choice` draw and a sort on every 8-card hand-play step
(218 combos > 200).
