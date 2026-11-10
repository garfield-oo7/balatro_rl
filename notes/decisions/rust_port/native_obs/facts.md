# Native observation (decision 21): facts

10 Nov 2026, thread on branch `rust-native-obs` (from `jackdaw-score-api` 532ab7a). Facts only; the plan is `plan.md`.
Detailed evidence, with file:line references, is in three companion notes written by Opus 5.5 sub-agents and read
in full by this thread:
- `scratch/wrappers.md`: the Python stack of the run07 and run10 envs (layers, every observation key, table, mask,
  reward, info, randomness, crossings, state carried across steps, precision).
- `scratch/jackdaw_rust.md`: what jackdaw's Rust crates offer and how another crate can use them.
- `scratch/oracle.md`: the equality tooling that exists and what it lacks; the current route; seed ranges.

Paths: `scripts/` is this worktree; `jd:` is jackdaw's Python package 0.2.3; `rs:` is
`~/personal_projects/jackdaw-wt/score-api-023/crates/` (v0.2.3 + score API commit 597d581).

## 1. What "the current Rust route" is

- No training venv runs Rust yet: `requirements.txt:9` still pins the Python engine 42404f6 on main, on
  `jackdaw-rust-upgrade` and here. Rust runs in separate venvs (Mac `~/jru/venvs/py-rust023` official 0.2.3,
  `py-rust023-sapi-patched` the score API wheel `0.2.3+scoreapi.597d581`).
- Which wheel the first Rust training uses is an open owner question on `jackdaw-rust-upgrade`
  (`first_campaign/plan.md` Q4, tip 0717e9e: A official 0.2.3, recommended; B the score API wheel).
- The two wheels give the run07/run10 observation through two scoring routes in `scripts/rust_score.py`: the dict
  route (official wheel; `to_dict`, edit, `replace_state`, a stream search for the low board) and the API route
  (patched wheel; `clone`, three setters, `roll_bound` boards). Gate 4.2 found them content-equal on every recorded
  call: suite, T, and C's 6 x 300 games (`score_api/build.md`, "Gates 4.1 and 4.2"). That is evidence on recorded
  cases, not a proof on all states (`scratch/wrappers.md` F1).
- Two differences in behaviour remain: the dict route can raise `BoundsRouteError` (fail closed, no caller catches it,
  so the env raises); and on the patched wheel a hand with a face-down card still takes the dict route
  (`rust_score.py:590-591`).
- Consequence for the native route: its reference is the Python stack on both wheels. Where the two agree (all
  recorded cases so far), the native route must equal both. A case where they differ would be a finding for the
  owner, not something the native route chooses silently.

## 2. The Python per step today (run07, run10)

Stack, outermost first (`evaluate.py:24-37`; training adds `reward_shaping=True`, which RunWrapper discards, and the
`TRAIN<k>x<w>` seed prefix):

| Layer | File | Per step |
|---|---|---|
| HandSummaryWrapper | `hand_features.py:188-342` | `hand_summary` (61), `menu`/`menu_high`/`menu_hidden` (A each), run10 `menu_discard`/`menu_discard_ratio` (A each), `global[232]` fix on a copy, the score check counters in `info` |
| RunWrapper | `balatro_wrappers.py:167-305` | reward, `run/*` info, idle and Cerulean Bell masking, dead-end handling, StateCache |
| CompatGymEnv + ObsCompat | `compat_env.py:185-333`, `obs_compat.py:167-277` | the project's action table (five edits to jackdaw's, numpy `default_rng` subsampling), entity padding, the out-of-round `global` rebuild (classes A-D, H, [21]) |
| BalatroEnvironment, PyAdapter | `jd:env/balatro_env.py`, `jd:env/game_interface.py` | seed string, factored to engine action, step, `env_view` (Rust encoder v1), max_steps 600, refusals |
| `_core.Game` | Rust | the engine |

Observation keys (SB3 concatenates them in sorted key order): `consumable` (2,7), `entity_counts` (5), `global`
(235), `hand_card` (8,15), `hand_summary` (61), `joker` (5,15), `menu` (A), `menu_discard` (A, run10),
`menu_discard_ratio` (A, run10), `menu_hidden` (A), `menu_high` (A), `pack_card` (5,15), `shop_item` (10,9); all
float32; A = 500 (run07) or 640 (run10). Already computed in Rust: the base keys (encoder v1). Computed in Python:
everything else, plus the ObsCompat and [232] edits to `global` (`scratch/wrappers.md` section 2).

What each Python piece reads and computes (details and the exact formulas: `scratch/wrappers.md` sections 2-4):
- **Honest summary** (`honest_view.compute_honest_features`): the draw pile's rank and suit counts (float32
  accumulation), pile size, the face-down count, and from the what-if boards the best low and high score per hand
  type over `structural_combos`, divided by `need`, plus draw gaps.
- **What-if boards** (`honest_view.score_bounds` → `rust_score.Scorer`, view "honest"): per structural combo, a clone
  of a board (face-down cards dropped, The Hook disabled, Cerulean Bell's forced selection cleared) plays the combo
  for real and reads `last_score`; non-deterministic boards play on a `roll_bound` low and a high board.
- **Menus**: low/high bounds per PlayHand slot of the action table, `menu_hidden` for combos touching a face-down card.
- **Discard menu** (run10): gated by a stale `discards_left` memo, by no face-down card and by the best low below
  `need`; per keep set, 6 draws from the deck with `numpy.default_rng(crc32(repr(state)))`, each scored by a Scorer
  on a board whose hand is set with `debug_set_hand` (view "discard": Tooth precharge cancelled).
- **Action table** (`compat_env._enumerate_actions`): the menu slots depend on it. Budget 218 per type, 500 or 640
  overall, idle types from 42404f6 legality, Aura expanded, no sells at round eval, no types 21/22; numpy subsample
  when a hand has more than 8 cards or the table overflows.
- **Mask**: prefix mask, then RunWrapper drops idle types and enforces the Cerulean Bell forced card.
- **Reward**: -0.02 per step, +1 per blind beaten, +1 per new ante, +10 win / -1 loss at the end, 0 on truncation.
- **info**: `action_mask` (the base prefix mask), `not_ported`, `balatro/*` and `run/*` at episode end, `run/dead_end`,
  `score/*` counters and `score/last`.
- **State carried across steps** (the observation is a function of history, not of the state alone): ObsCompat's
  round record, the discard memo, `_np_rng` (kept across unseeded resets), the episode counter (unseeded game seed
  `f"{prefix}_{n}"`), RunWrapper's previous phase and max ante, `_scored` for the next step's check.
- **Randomness in Python**: only the numpy table subsample and the discard menu draws. The numpy `SeedSequence` →
  PCG64 derivation and `Generator.choice(n, k, replace=False)` (Floyd plus shuffle, Lemire 32-bit draws, a buffered
  high half) were written out and checked bit for bit against numpy 2.5.4 (0 mismatches over 5 seeds x 12 (n, k) x 3
  calls; `scratch/wrappers.md` 5.1-5.2, test vectors there).
- **Precision**: float64 arithmetic rounded once to float32, except the deck sums (float32 accumulation); `score/need`
  is int/int division (exact through Ante 8); `log2`/`log1p` use the platform libm, so the oracle must also run on
  Linux before Linux trains on it.

Other `make_env` variants (`scratch/wrappers.md` section 9): legacy `hand_features`, `scored_menu` (runs before
run07), `full_combos=False`, `mask_idle=False` — not used by run07, run10 or shop03; out of scope. `shop_actions`:
the shop rows. On this branch `shop_view.py` is broken on 0.2.3; the working version is `rust_shop_view.py` on
`jackdaw-rust-upgrade` (Stage 3 step 9), with `PER_FRAME_FIELDS` in the shop rows. shop03 trains on
`--shop-actions --discard-menu --actions 640` (`scripts/shop02_lanes.sh:23`), i.e. the run10 env plus the shop rows,
so the warm start of shop03 needs the shop rows natively too (a later piece, built against Stage 3's recorded
outputs; Stage 3's plan is not changed by this work).

## 3. Crossings and cost today (Mac, measured by the score API thread)

`score_api/build.md`, "Speed gate A5" and "Where a step's time goes"; `bench_driver.py` via `speed_mac.sh`,
checkpoint-driven, 10,000 steps, 3 repeats, seeds 780001+:

| Driver | 42404f6 | Rust official | Rust score API | Env-only, API |
|---|---|---|---|---|
| run07_s1 steps/s with policy | 1,272 | 351 | 747 | 866 |
| run10_s1 steps/s with policy | 219 | 47 | 297 | 317 |

On the API route, 61-64% of a step is `Game._view` (Rust → JSON text → `json.loads` → recursive `_from_json`); the
engine's own `step` is 1-4%; `predict` about 0.2 ms per step. Crossings per step: about 21 (run07), 137 (run10).
Engine primitives in Rust (Linux laptop, `rust_speed_measurement.md` section 2): clone 0.9 us, a 5-card play with 5
jokers 5.2 us. A native step does no JSON and no crossing except one per vector step.

**Estimate, not a measurement:** a run07 decision builds about 30-40 trial boards (clone + play) ≈ 0.1-0.3 ms in Rust;
run10 adds up to (keeps x 6) draws x their combos, a few thousand plays ≈ 5-15 ms worst case, much less on average
(the menu is gated off on most steps). The plan measures these.

## 4. What jackdaw's Rust offers (`scratch/jackdaw_rust.md`)

- **Reusable as is:** jackdaw-core (`Game`, `gs` fully `pub`: hand, deck, jokers, blind, money, counters, phase, hand
  levels, `last_score`; `clone`; `step_in_place`; `Game::new_run(&RunSpec)` from the same seed string as Python;
  `snapshot`/`from_snapshot` lossless including the RNG), the patch 597d581 (`RollBound`, `set_roll_bound`,
  `debug_set_blind_disabled`, `debug_clear_forced_selection`, `debug_set_hand`), jackdaw-env's `ActionMask`,
  `FactoredAction::to_engine`, `Encoder::encode` (the 235 + entity rows), `StateSummary`, `Transition`.
- **Not reusable:** `GymEnv` (fields private, fixed encoder, jackdaw's xoshiro table, free-move cap 10),
  `VectorEnv` (hard-wired to `GymEnv`), the thread pool (private module), the encoder's internal helpers. jackdaw's
  table is not the project's table (no edits a-e, budget 200, xoshiro): the native env needs its own.
- **Interop:** our own PyO3 module cannot read the `Game` inside `jackdaw._core.Game` (separate type objects,
  unstable layout, a different allocator). Options: (a) our module owns its own `Game` (full speed; the Python side
  never touches `jackdaw._core` in the hot loop); (b) snapshot transfer (lossless, about 1-2.5 ms per transfer:
  occasional syncs only); (c) an upstream C ABI; (d) a forked `jackdaw._core` (a further jackdaw edit; the owner
  ruled out edits to `python/jackdaw/**`).
- **Packaging:** the crates are not on crates.io (`publish = false`); a separate crate depends on jackdaw-core,
  jackdaw-data and jackdaw-env by path or git. **597d581 is on no remote** (local branches only), so the pin is a
  local git URL or path until it is pushed (owner decision 4: no GitHub push except the PR branch). Our workspace
  must repeat jackdaw's release profile (fat LTO, one codegen unit, `panic = "unwind"`) and its mimalloc allocator,
  PyO3 0.30.1, abi3-py312, Rust 1.98.1.
- **Missing primitive (F2):** the honest view drops face-down cards from the hand without moving them to the deck (the
  dict route deletes them from the snapshot). `debug_set_hand` moves them to the deck, which changes the deck size.
  `gs.areas` mutation is `pub(crate)`. Inside Rust the dict route's own edit is available without Python: snapshot,
  edit the JSON value, `from_snapshot`, at Rust cost, on the rare face-down boards only. Whether `roll_bound` low on
  that board equals the dict route's stream-searched low board is checked by the oracle, not assumed.

## 5. The proof that exists and what it lacks (`scratch/oracle.md`)

- The score API oracle (`score_api/build/`: `oracle_record.sh`, `scorer_tap.py`, `tap_run.py`, `oracle_compare.py`)
  records every Scorer call and every reset/step of `evaluate.make_env` envs: per step the action, the sha256 of the
  whole post-step observation, the reward, term, trunc. Parts: suite (252,799 records), T (120 tapes), C (6 configs x
  300 games, seeds 761001-761300, including checkpoint-driven run07_s1 22,719 steps and run10_s1 21,745 steps).
- It does not record the mask or `info`, hashes the observation as a whole (no first differing key), checks only the
  sparse reward, and hooks `evaluate.make_env` (a native factory would not be tapped). A native route makes no Scorer
  calls, so the comparison must be restricted to reset/step records.
- The Stage 1-3 gates compare 42404f6 with Rust under named difference classes; they give inputs and tests
  (`tests/test_rs_obs_compat.py`, Stage 3 manifests), not a Rust-to-Rust step trace.
- Needed: a per-step recorder taking any env object: per key sha256 (and the raw arrays on a sample), the
  `action_masks()` bytes, the action table, reward repr, term, trunc, canonical info; run on the Python route (both
  wheels) and the native route with the same driver and seeds; a first-difference report naming the key.

## 6. Training throughput beyond the env

- Training today: SB3 MaskablePPO, `SubprocVecEnv` with 8 envs (run07, run10), `--torch-threads 1`
  (`run10_lanes.sh:15`); shop02/shop03 4 envs x 4 torch threads (`shop02_lanes.sh:23`). Recorded throughput on Linux
  42404f6: run07 about 1,130-1,156 steps/s at 8 envs (`data/runs.csv:29-31`); run10 about 75 steps/s two lanes side by
  side, about 360 alone (`run10_preregistration.md:32`); shop02 100-113 steps/s with the trunk frozen (handoff).
- Beyond the env step, a training step pays: policy inference per vector step (batched over the envs, about 0.2 ms
  single-env on the Mac), the dict observation pickled through pipes per worker under SubprocVecEnv, and the PPO
  update (epochs over the rollout). None of these has been measured on the Mac for the Rust route. A Rust vector env
  removes the subprocesses and the pickling; it does not change the PPO update. Measured shares are a plan step.

## 7. Seeds and machines

Game seeds 785001-789999 for new games; the oracle may replay recorded inputs (C's 761001-761300, T tapes) as a reuse.
Forbidden: 100000-100299, 200000-200029, 780001-784999, 790001-799999. Mac only (Rust 1.98.1 in `~/.cargo/bin`), at most
4 processes, own folder `~/jru/native_obs/`; read-only use of `~/jru/wt_sapi/` (venvs, oracle data, checkpoints
`~/jru/stage2_1113/ckpt`).
