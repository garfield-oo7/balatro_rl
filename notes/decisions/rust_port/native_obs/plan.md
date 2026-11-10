# Native observation (decision 21): plan

10 Nov 2026, branch `rust-native-obs`. Facts: `facts.md` (3e46849). Advisor: the built-in advisor tool (Fable) on the
facts; a fresh GPT-6.1-Sol review of this plan (`advisor/sol_plan_r*.md`). Owner decision 22: no approval gate unless a
question blocks; build with parallel Opus 5.5 sub-agents; the gate is unchanged.

## 1. Target

**Today's observation, bit-equal** (coordinator, 10 Nov; owner A9): every observation key and value, the action space,
the action table, the mask, the reward, term, trunc and the info keys the stack produces, equal to the current Rust
route's (the Python stack of `evaluate.make_env(honest_menu=True)` for run07 and
`(honest_menu=True, discard_menu=True, actions=640)` for run10, plus the training stack's `TRAIN` prefix and
`reward_shaping=True`, which RunWrapper discards). Only that keeps the trained checkpoints usable: run07 and run10 at this milestone, shop02/shop03 once piece S (the shop rows, §10.5) passes. If any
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
     arrays are freshly allocated on every call (superseded wording; see §10.1). Exists from piece A on, so the oracle can drive it.
  2. `NativeVecEnv(VecEnv)` (piece F): N envs stepped in Rust on a thread pool (our copy of jackdaw's `pool.rs`
     pattern, MIT), GIL released, zero-copy into numpy; **SB3's protocol**: same-step autoreset with
     `info["terminal_observation"]`, `seed(s)` seeding worker i's first reset with `s+i` and later resets unseeded
     (`f"{prefix}_{n}"`, `_np_rng` continuing), `env_method("action_masks")` and `get_attr`/`set_attr` as
     sb3-contrib's `get_action_masks` and our scripts use them, `step_async`/`step_wait`, `reset`, `close`.
- **Face-down boards (F2):** Rust-side snapshot → drop the face-down cards from the hand array → `from_snapshot`,
  then the same edits and `roll_bound` boards as the API route. If the oracle shows a difference against the dict
  route's stream-searched low board, the build stops: which "low" is right is an owner question. Porting the stream
  search is a decision, not a patch.
- **Shop rows: piece S, in scope, after run10 passes** (§10.5). **Out of scope:** the legacy summaries (`hand_features=True`, `scored_menu`), `full_combos=False`,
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
| G3 coverage (supplementary; acceptance is G9, §10.4) | minimum exercised counts: face-down hand in play ≥ 50 decisions, non-deterministic boards ≥ 500, discard menu active ≥ 2,000 steps, The Hook ≥ 20, Cerulean Bell ≥ 20, The Tooth ≥ 20, 9+ card subsample ≥ 20, dead end and NotPorted as they occur | a class below its count gets more seeds (785601+); a class still at 0 is reported as unproven, never as passed |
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
| A rare class unexercised | G9 named branches, injection, owner scope question (§10.4) |
| Snapshot fixture not equal to the live state (runtime fields: highlights, roll bound) | G1 is a development aid; G3 is the judge |
| libm differs across machines | G6 before Linux trains |
| Python int/int division vs f64 | exact port with big-integer fallback (§10.7) |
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

## 10. Amendments after the Sol review, round 1 (`advisor/sol_plan_r1.md`; every point checked against the code)

These override the sections above where they differ.

1. **Returned arrays are owned (Sol 1, blocking).** `NativeEnv` and `NativeVecEnv` return freshly allocated numpy
   arrays on every `reset`/`step`/`action_masks` (Rust may write straight into the new allocation); no buffer that a
   later call overwrites is ever handed out. MaskablePPO stores `_last_obs` after the next `env.step`
   (`sb3_contrib/ppo_mask/ppo_mask.py:233, 262-270`) and DummyVecEnv keeps the terminal observation by reference.
   Tests: retained results unchanged after later steps, resets and close; terminal observation through DummyVecEnv;
   a short real MaskablePPO rollout (G7) whose rollout buffer (observations, masks, rewards, returns, advantages) is
   compared between the Python stack and the native env.
2. **Transactional live step (Sol 2, blocking; verified `jackdaw-core/src/action.rs:196-227`,
   `jd:env/balatro_env.py:215-248`).** The live game uses `Game::step` (commit on success). NotPorted and Vetoed leave
   the game unchanged, still advance the counters and truncate; Illegal raises. Trial boards may step in place on
   discarded clones and propagate errors as Python does. An error-path test with a constructed refusal is required.
3. **Sequence gate G8 (Sol 3, blocking).** For run07 and run10, on both wheels, and on the training factory
   (`train_ppo_baseline.make_env`, `reward_shaping=True`, prefix `TRAIN<k>x<w>`): explicit reset → steps that consume the
   table RNG (9+ card hands, table overflow) → several unseeded resets → explicit reseed → unseeded reset; several
   worker prefixes; compared after every boundary: resolved game seed, episode and step counters, the full PCG64
   state including the buffered u32, ObsCompat's fields, the memo, `_scored`, `score_check`, RunWrapper's fields.
   The recorder records the full wrapper state before and after each step (pre/post tagged); stateful pieces replay from
   an episode reset, never from a snapshot plus partial state. The memo cases (absent, positive, zero, stale across a
   blind) and the ObsCompat transitions (shop, pack, voucher, the [21] reroll rule, game over) are named branches of G9.
4. **Branch gate G9 replaces the coverage counts as the acceptance rule (Sol 4, blocking).** A list of named branches
   (from `scratch/wrappers.md` and Sol 4: all cards face down; face-down debuffed ratio; face-down outside play;
   oversized entity rows; Aura with and without edition; per-type and whole-table subsample; idle-only fallback and
   Bell filtering after it; every early return of the discard menu, short and empty deck, tied best plays, skipped
   slots; each chance family (Lucky, Glass, Misprint, Bloodstone, Space Joker, Business Card, Reserved Parking,
   8 Ball, The Wheel) and copy/retrigger combinations seen; Hook, Bell, Tooth; win, loss, the 600 cap, term and trunc
   together, dead end, NotPorted, Vetoed). Each branch needs at least one passing Python-vs-native step. Instances
   come from natural play first: the native env scans seeds 785001-789999 for each branch (cheap once it runs) and
   the Python reference is recorded on the seeds found. A branch with no natural instance gets an injected state
   (the same debug-setter sequence applied to the live game on both routes, the whole stack re-run). **Acceptance
   needs every applicable branch passing; a branch that can be neither found nor injected goes to the owner as a
   scope question before the milestone ships.** Counts stay as supplementary evidence.
5. **Shop rows: piece S (Sol 5, blocking).** The plan no longer claims shop02 compatibility from run10 equality.
   Decision 21 covers "whatever else the training env computes in Python per step", and shop02/shop03 train on
   `--shop-actions --discard-menu --actions 640`, so the `shop_actions` key (`rust_shop_view.py` on
   `jackdaw-rust-upgrade`, with `PER_FRAME_FIELDS`) is piece S, built after run10 passes G3, against Stage 3's
   reference stack (its scripts read from `jackdaw-rust-upgrade`, not changed) with its own G2 (`shop02_s1/final.zip`
   loads and predicts on the native env) and G3/G9. The shop-in-loop and scripted shop drivers stay Python policy
   code unless the profile says otherwise. No owner question: this is ordering, not a scope cut.
6. **Face-down boards (Sol 6).** The board is built as the dict route builds it: `clone` + a port of jackdaw-py's
   `replace_state` (keeps the runtime, rebuilds highlights; `crates/jackdaw-py/src/lib.rs:146-201`, MIT) when the
   phase is unchanged, else `from_snapshot`. Fixtures exercise the live path (G3 from a live reset), not only
   snapshot imports. The dict route's `BoundsRouteError` is part of the contract: the reference records exceptions;
   a native step must raise where Python raises. A step where the dict and API routes differ (score or exception)
   stops the build for the owner.
7. **Exact integer arithmetic (Sol 7).** `int(total)` and int/int true division are ported exactly: a fast path when
   both operands are below 2^53, otherwise correctly rounded big-integer division; inf/nan raise as Python raises.
   Large-value and rounding-boundary unit tests. G6 (Linux libm) covers run07 and run10.
8. **SB3 contract (Sol 8).** `NativeVecEnv` implements: same-step autoreset with `terminal_observation`,
   `TimeLimit.truncated = truncated and not terminated`, `reset_infos`, `seed(s)` applying to the next explicit reset
   (`s+i` per env), reset options, `env_method`/`get_attr`/`set_attr`/`has_attr` with indices (sb3-contrib's
   `get_action_masks` calls `has_attr` then `env_method`), `step_async`/`step_wait`, `close`; independent env
   instances. G4 tests n=1 and n=8, both action counts, forced term/trunc combinations, repeated reseeds, varied
   worker completion order; G2 load/predict through `NativeVecEnv`; G7 the rollout check with callbacks
   (`train_ppo_baseline.py:130-133`) before any speed work. Versions pinned (SB3, sb3-contrib, numpy, gymnasium, torch
   from the Mac venv's freeze).
9. **Ownership before fan-out (Sol 9).** Piece A freezes: engine, base observation and counters (A); the RNG (A's
   `nprng`; the table RNG owned by the env and passed to E; D seeds its own per decision); the scorer, structural
   combos and the ordered bounds records (C; D consumes them); the pre-action hooks (pending check, mismatch reasons,
   memo) and post-step counters (O); a serializable `WrapperState`. D develops against recorded draws and scores but
   its G1 reruns on C's and E's real code. Each piece builds and installs into its own venv; the tested `.so` sha256 is
   recorded. Integration reruns every G1 on the real implementations.
10. **Oracle hardening (Sol 10).** The recorder adds: Python container and scalar types in info (`score/last` is a
    tuple), exception records (type, message) per step, pre/post tags for tables and state, resolved game seeds,
    provenance (repo commit, crate and wheel sha256, numpy/SB3/torch versions), action tapes with a separately seeded
    driver for sampled play, and only observational hooks (it never calls `_enumerate_actions` or the augmentation
    again). Historical tapes are inputs; their richer reference output is regenerated. **Negative controls:** one
    float bit, one mask bit, table order, an info field, the reward, a term/trunc flag, the reset seed and the buffered
    RNG state are corrupted in turn in a copy of a native recording; each must fail the comparison.

Updated gate list: G0, G1, G2, G3 (natural play, both wheels), G4, G5, G6 (Linux, before Linux trains), G7 (rollout
buffer), G8 (sequences), G9 (branches), and piece S's G2/G3/G9 for the shop rows.
