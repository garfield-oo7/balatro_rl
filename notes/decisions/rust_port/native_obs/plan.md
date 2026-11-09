# Native observation (decision 21): plan

10 Nov 2026, branch `rust-native-obs`. Facts: `facts.md` (3e46849). Advisor: the built-in advisor tool (Fable) on the
facts; a fresh GPT-6.1-Sol review of this plan (`advisor/sol_plan_r*.md`). Owner decision 22: no approval gate unless a
question blocks; build with parallel Opus 5.5 sub-agents; the gate is unchanged.

## 1. Target

**Today's observation, bit-equal** (coordinator, 10 Nov; owner A9): every observation key and value, the action space,
the action table, the mask, the reward, term, trunc and the info keys the stack produces, equal to the current Rust
route's (the Python stack of `evaluate.make_env(honest_menu=True)` for run07 and
`(honest_menu=True, discard_menu=True, actions=640)` for run10, plus the training stack's `TRAIN` prefix and
`reward_shaping=True`, which RunWrapper discards). Only that keeps run07, run10 and shop02 checkpoints usable. If any
field cannot be reproduced, the build stops and the owner is asked before a different vector exists anywhere.

The reference is the Python stack on **both** wheels (official 0.2.3, dict route; patched 0.2.3+scoreapi, API route).
Where the two Python routes disagree on a recorded step, that step is an owner finding (diagnosed, not chosen).

## 2. Architecture

- **Our own crate owns the game** (facts 4, option a): `native/` in this repo, a Cargo workspace with one crate
  `balatro_native` (rlib + cdylib), PyO3 0.30.1 abi3-py312, Rust 1.98.1, jackdaw's release profile (fat LTO, one
  codegen unit, `panic = "unwind"`) and mimalloc repeated. Python module `balatro_native` (maturin), built on the Mac.
  No edit to jackdaw (`python/jackdaw/**` or crates); no upstream change needed.
- **Dependencies:** jackdaw-core, jackdaw-data, jackdaw-env by path to `native/third_party/jackdaw` (git-ignored), a
  copy of `score-api/v0.2.3` at **cb107f4** (v0.2.3 + 597d581, which is on no remote). `native/fetch_jackdaw.sh` makes
  the copy from the local jackdaw worktree or the Mac copy and refuses any other sha.
- **Reused from jackdaw:** `Game` (`new_run`, `clone`, `step_in_place`, `gs` reads, `snapshot`/`from_snapshot`),
  597d581's `set_roll_bound` and three setters, `ActionMask`, `FactoredAction::to_engine`, `Encoder::encode`,
  `StateSummary`/`Transition`. Not reused: `GymEnv`, `VectorEnv`, jackdaw's table and sampler (not the project's).
- **Our env, per step, in Rust:** step the engine (BalatroEnvironment semantics: seed strings, episode counter,
  600-step cap, NotPorted → truncated, refusal raises, end on win), base keys from the encoder (entity padding and row
  truncation as `_build_obs`), ObsCompat, the [232] fix, the project's action table and mask (numpy PCG64 and
  `choice` ported), the honest what-if boards, summary and menus, run10's discard menu, RunWrapper's reward and info.
- **Python surface:**
  1. `scripts/native_env.py: NativeEnv(gymnasium.Env)`, single env: `reset(seed)`, `step`, `action_masks`, the
     **identical** `gymnasium.spaces.Dict` (same keys, shapes, dtypes, bounds) and `Discrete(500|640)`; observation
     arrays are views into one Rust-written buffer. Exists from piece A on, so the oracle can drive it.
  2. `NativeVecEnv(VecEnv)` (piece F): N envs stepped in Rust on a thread pool (our copy of jackdaw's `pool.rs`
     pattern, MIT), GIL released, zero-copy into numpy; **SB3's protocol**: same-step autoreset with
     `info["terminal_observation"]`, `seed(s)` seeding worker i's first reset with `s+i` and later resets unseeded
     (`f"{prefix}_{n}"`, `_np_rng` continuing), `env_method("action_masks")` and `get_attr`/`set_attr` as
     sb3-contrib's `get_action_masks` and our scripts use them, `step_async`/`step_wait`, `reset`, `close`.
- **Face-down boards (F2):** Rust-side snapshot → drop the face-down cards from the hand array → `from_snapshot`,
  then the same edits and `roll_bound` boards as the API route. If the oracle shows a difference against the dict
  route's stream-searched low board, the build stops: which "low" is right is an owner question. Porting the stream
  search is a decision, not a patch.
- **Out of scope:** the legacy summaries (`hand_features=True`, `scored_menu`), `full_combos=False`,
  `mask_idle=False`. **Milestone boundary, said plainly:** run07/run10 native does **not** yet serve shop03's warm
  start. shop03 trains on `--shop-actions --discard-menu --actions 640` with its own shop in the loop, so it also needs
  the shop rows (`rust_shop_view.py`, `PER_FRAME_FIELDS`), the shop actions and the shop-in-loop natively; those live
  on `jackdaw-rust-upgrade` (Stage 3) and are a follow-up piece planned against Stage 3's recorded outputs once the
  run10 env passes. Stage 3's plan is not changed.

## 3. The proof

**3.1 Recorder** (`native_obs/build/record_steps.py`, Python, any env object): per reset and step: seed, step index,
action; per observation key sha256 of `key|dtype|shape|bytes` (raw arrays for 1 game in 20); sha256 of
`action_masks()`; the action table (list of factored actions); reward `repr`; term; trunc; canonical JSON of info
(arrays by bytes, `run/action_counts` sorted); and **class flags**: face-down card in hand during play,
non-deterministic board, discard menu active, The Hook, Cerulean Bell, The Tooth, 9+ cards subsampled, table
overflow, dead end, NotPorted, episode end won/lost/truncated. The driver is a checkpoint (`MaskablePPO.load`,
deterministic) or sampled play, the same on both routes. `compare_steps.py`: first differing step per game naming the
key, and the class counts.

**3.2 Fixtures for the pieces:** the recorder also writes, per step, `game.snapshot()` and every Python-computed
intermediate (bounds list, summary, menus, discard arrays and its seed, the table, the mask, ObsCompat inputs: phase,
previous hands/discards, action type, the memo value). Each piece's Rust test loads the state with
`Game::from_snapshot` (lossless including the RNG) and asserts its output bit-equal; stateful pieces replay the
sequence.

**3.3 Gates**

| Gate | What | Pass |
|---|---|---|
| G0 | `Game::new_run` vs `_core.Game.new("b_red",1,s)` state digest, 20 seeds | equal |
| G1 per piece | the piece's fixture test on the fixture set | 0 differences |
| G2 spaces | `NativeEnv.observation_space == python.observation_space`, `action_space` equal; `MaskablePPO.load(run07_s1, env=native)`, `(run10_s1, env=native)` load and predict | equal, load |
| G3 end to end | recorder on Python (both wheels) and native, run07_s1 and run10_s1 driving, 300 games each, seeds 785001-785300; plus sampled play 300 games each, 785301-785600; plus the oracle's recorded inputs (C's 761001-761300 replay, T tapes) as a reuse | every step equal on every recorded field; class counts reported |
| G3 coverage | minimum exercised counts: face-down hand in play ≥ 50 decisions, non-deterministic boards ≥ 500, discard menu active ≥ 2,000 steps, The Hook ≥ 20, Cerulean Bell ≥ 20, The Tooth ≥ 20, 9+ card subsample ≥ 20, dead end and NotPorted as they occur | a class below its count gets more seeds (785601+); a class still at 0 is reported as unproven, never as passed |
| G4 vector | `NativeVecEnv(n=8)` vs `DummyVecEnv([NativeEnv]*8)` with a fixed action script over autoresets, and vs `SubprocVecEnv` of the Python stack | equal obs, masks, rewards, dones, infos incl. `terminal_observation` |
| G5 suite | existing `pytest` (Rust-route tests) still pass; new tests pass | pass |
| G6 libm (precondition for Linux training only) | the G3 run07 subset on Linux once Linux runs are allowed again | equal |

A difference is diagnosed with the `diagnosing-bugs` skill and taken to the owner; nothing is patched around.

## 4. Pieces and order

Phase 1 (this thread): Mac setup (§6), `fetch_jackdaw.sh`, the recorder and fixtures (§3.1-3.2), the reference
recordings on both wheels, G0. **Piece A** (one sub-agent, first): crate skeleton, workspace profile, PyO3 module,
`NativeEnv` with the base keys, BalatroEnvironment step semantics, reward and info, and the shared interfaces as stubs
(`Bounds`, table entry type, `nprng` module with the numpy test vectors) so B-E can start.

Phase 2, in parallel (one Opus 5.5 sub-agent each, own worktree, own Mac build folder):

| Piece | Replaces (Python) | Fixture test |
|---|---|---|
| **E** table + mask | `compat_env._enumerate_actions`, `_orig/_unfiltered_card_actions`, `_subsample`, `py_idle_entries`, `_is_aura`, `RunWrapper.action_masks`; `nprng` (SeedSequence → PCG64, `choice` Floyd + shuffle, Lemire, buffered u32) | table and mask per step, `_np_rng` state carried |
| **O** ObsCompat + [232] + reward/info | `obs_compat.ObsCompat` (all classes, [21] rule), `honest_view.hide_in_base_obs`, RunWrapper reward and `run/*`, `balatro/*`, `score/*` counters, the score check | `global` and reward/info per step over sequences |
| **B** honest summary | `compute_honest_features`, `features_from`, `deck_features` (float32 sums), `draw_gaps` | `hand_summary` per step from the snapshot and the recorded bounds |
| **C** what-if boards + menus | `honest_view.score_bounds`, `structural_combos`, `rust_score.Scorer` (honest view, API semantics, face-down route), `compute_honest_menus` | bounds list and the three menus |
| **D** discard menu | `compute_discard_menu`, `DiscardsLeftMemo`, `keep_sets`, `_state_seed` (repr + crc32), `best_low` (discard view, `debug_set_hand`, Tooth) | the two arrays and the seed per step |

Phase 3 (this thread): integration into `NativeEnv`, G2, G3, G5. Phase 4: **piece F** `NativeVecEnv` + SB3 adapter, G4.
Phase 5: speed (§5), a fresh GPT-6.1-Sol review of the build (Fast), the write-up, milestone messages. Then the shop
follow-up plan (§2).

Each sub-agent's brief: goal, the exact Python functions replaced (with `scratch/wrappers.md` sections), the fixture
test, paths, the Mac queue rules (§6), no Fable, no edits outside its files, commit on its worktree branch only, no
push, report the fixture result. This thread merges and owns the oracle.

## 5. Speed

Same benchmark as the score API thread (`score_api/build/bench_driver.py`, `speed_mac.sh` method): checkpoint-driven
run07_s1 and run10_s1, 10,000 steps, 3 repeats, arms interleaved, one process at a time, seeds 785001+. Arms: 42404f6,
Python stack on the patched wheel (API route; control, re-measured the same session), native single env. Then training
throughput: `train_ppo_baseline.py`-equivalent short runs (50k steps, no checkpoint kept) with SubprocVecEnv(8) on the
Python stack vs `NativeVecEnv(8)`, splitting time into env, inference and PPO update. **Estimates (not measurements):**
run07 native env-only a few thousand steps/s per core (30-40 trial plays of about 5 us each plus the encoder); run10 a
few hundred to a thousand (the discard menu's draws dominate when it is active). Training throughput is then bounded by
inference and the PPO update, which this work does not change.

## 6. Mac rules and the build queue

- At most 4 Mac processes across this thread and all sub-agents: `~/jru/native_obs/q.sh <slot-name> <cmd>` takes one of
  4 `mkdir` lock slots (`~/jru/native_obs/locks/s{1..4}`), waits for a free one, records start/end in
  `~/jru/native_obs/queue.log`; every cargo, maturin, pytest or recorder run on the Mac goes through it.
  `CARGO_BUILD_JOBS=4` per job. No builds or runs on Linux.
- Folders: `~/jru/native_obs/{jackdaw-src, venv, agents/<piece>, data, runs}`. Venv `~/jru/native_obs/venv`: Python 3.13,
  the packages of `py-rust023-sapi-patched` plus maturin, torch and sb3-contrib as in the checkpoint venv. Reference
  recordings use the read-only venvs `py-rust023` and `py-rust023-sapi-patched`. Nothing is written into
  `~/jru/wt_sapi`, `wt`, `wt_A`, `wt_B`.
- Seeds: new games 785001-789999; a seed check on every data file (`check_seeds_native.py`, refuses 100000-100299,
  200000-200029, 780001-784999, 790001-799999).

## 7. Risks

| Risk | Handling |
|---|---|
| Dict vs API route differ on a recorded step | owner finding (§1) |
| Face-down low board differs from the stream search | stop, owner (§2) |
| A rare class unexercised | G3 coverage counts; reported as unproven |
| Snapshot fixture not equal to the live state (runtime fields: highlights, roll bound) | G1 is a development aid; G3 is the judge |
| libm differs across machines | G6 before Linux trains |
| Python int/int division vs f64 | equal below 2^53, which holds through Ante 8; asserted in Rust (panic, never silent) |
| `MAX_ACTIONS` process-global in Python | the native env carries A per instance; the Python reference still runs one A per process |
| Parallel sub-agents conflict | interfaces fixed by piece A first; each piece owns separate modules |
| The Mac's other users (coordinator processes) | the 4-slot queue; speed rows record the load |

## 8. Cost

Agent time, estimate: Phase 1 half a day; Phase 2 one day in parallel; integration and G3 half a day (recordings about
1-2 h on the Mac); F half a day; speed and review half a day. About 3 days. No owner time unless a gate stops.

## 9. Owner questions

None blocking now. Two things the owner and the coordinator should know: (1) the native env serves run07/run10-style
training first; shop03's warm start needs the shop follow-up; (2) any case where the two Python routes, or the
face-down low board, disagree will come back as a "Decision needed".
