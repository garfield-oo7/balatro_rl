# Scoring on the native route: adapter and joker-order check (unit 6 design, 17 Dec 2026)

Goal: `scripts/v3_eval.py` scores models on the Rust crate they trained on. It keeps every output it writes today
(game rows, the `blinds`, `hands`, `game_end` and `mech` streams, checkpoint lines, `results.json`, `summary.json`)
and adds the joker-order check and the Ceremonial Dagger count. The Python route
(official wheel, `CompatGymEnv`, `RunWrapper`) is cut off from `v3_eval`. No file is deleted. Line numbers are at
head b6c41aaa.

## 1. Data shape

### What the native env gives per step

| Call | Where | Returns |
|---|---|---|
| `reset(seed)`, `step(a)` | `py.rs:339`, `:346` | obs dict, reward, flags, info. A seeded reset plays game seed `str(seed)` with table RNG `default_rng(seed)` (`native_env.py:106-107`) |
| `action_masks()` | `py.rs:378` | mask bytes |
| `table_tuples()` | `py.rs:383` | `[(type, entity, cards)]` |
| `snapshot()` | `py.rs:392` | the jackdaw export as JSON text. Its `sim.last_score` is written by `last_score_json` (`snapshot.rs:1154`), the same function `view("last_score")` uses (`snapshot.rs:917`). Non-finite numbers are `{"$f": ...}`; the wheel's `_from_json` decodes them (`jackdaw/core/game.py:67-75`) |
| `state_hash()`, `phase`, `wrapper_state_json()`, `np_rng_state` | `py.rs:396`, `:401`, `:388`, `:462` | game hash, phase name, carried wrapper state, table RNG |
| info keys | probe below | only `action_mask` on an ordinary step; on the last step `run/won`, `run/blinds_beaten`, `run/ante`, `run/agent_steps`, `run/action_counts`, `run/forced_exits`, `score/*`, `shop/ref_overflow`, `table/subsampled`. `run/dead_end` is absent on an ordinary loss, as the readers that test its presence expect |

Not exposed: `view(section)`, a Game clone, `last_play`. Probe (measured): `py-j130`, obs v3 flags, deal 796001, a
seeded random legal policy, 8 steps to a loss.

### Every read on the arm V3 path today, and its native source

| Reader | Read | file:line | Native source |
|---|---|---|---|
| `play_seed` | step cap `run_wrapper_of(env).env._inner._max_steps`, saved and restored | `rust_scripted_shop.py:1939-1945` | none needed: the cap is `max_steps` in Rust (`py.rs:294-333`) and arm V3 never raises it (AOV and DC do at `:2372-2379`, AO inside its own firing) |
| `play_seed` | `rw._phase()` | `:2009` | `phase` |
| `play_seed` | `rw.action_table` | `:2021` | `table_tuples()` as `(action_type, entity_target, card_target)` named tuples |
| `play_seed` | `snapshot_of(rw.cache)` | `:2022`, `:2121`, `:2448` | `snapshot()` decoded; the memo keys on `cache.state` (`rust_shop_state.py:321-330`), so the face makes a new `state` object at every reset and step |
| `play_seed` | `ctrl.observe(..., game=)`, `ctrl.note_step(fa, game)` | `:2024`, `:2360` | not read under V3: both touch the game only when `seen.holds_seen` (`:1361`, `:1390`), and `seen.offer` is called only by the scripted shop (`:1542`) |
| `play_seed` | `rw.swaps` | `:2005` | `None`: obs v3 refuses shop swaps (`evaluate.py:38-39`) |
| `play_seed` | `env.reset`, `env.step`, `env.action_masks()` | `:1979`, `:2413`, `:2031` | the same calls |
| `play_seed` | trace hash (tests) | `:2443` | `state_hash()` |
| `play_seed` | info keys | `:2469-2476` | native info; same keys (`council_verification.json:107`, probe above) |
| `BlindRecorder` | `run_wrapper_of`, table type, `view("last_score")`, `_phase()`, snapshot | `blind_recorder.py:91-92`, `:107-108`, `:118`, `:150`, `:96` | face; `table_tuples()`; decoded `sim.last_score` of `snapshot()`; `phase`; `snapshot()` |
| `BlindRecorder` | `run/dead_end`, `run/won` | `:111`, `:152-153` | native info |
| `MechanicsWrapper` | `rw.scripted`, table, snapshot | `v3_eval.py:113`, `:145`, `:135`, `:153`, `:163` | `False`; `table_tuples()`; `snapshot()` |
| `MechanicsWrapper` | `jackdaw.env.ActionType` names | `v3_eval.py:141` | unchanged: the wheel stays installed as a library (`plan.md:35`), and the crate builds on the same jackdaw-env 1.3.0 action types |
| `HandEventWrapper` | `rw.cache.game.jokers`, `.consumables`, `.ante`, `.dollars`, `.blind.boss`, card `.key` and `.edition` | `rust_shop_panel.py:117-124` | the snapshot dict (`areas.jokers`, `areas.consumables`, `round_resets.ante`, `game.dollars`, `blind.boss`, `center`, `blind_recorder._edition`) |
| `CrashCaptureWrapper` | `rw.env._inner`, hash, phase, ante, table, `to_dict()` | `crash_capture.py:211-237` (fail-soft) | native calls; `_inner` read with `getattr` |
| `run_job` | `evaluate.make_env(**flags)` | `rust_shop_panel.py:434`, `:535` | `native_env.NativeEnv(seed_prefix="EVAL", **flags)`: the class each env of the training `NativeVecEnv` is (`native_vec_env.py:3-4`), with the same keyword names as `make_env` |
| `run_job` | identity: wheel, Python Bell guard | `rust_shop_panel.py:289-297` | native block (section 4) |

## 2. Approach

| | A. Adapter face | B. Native loop and recorders that read the crate |
|---|---|---|
| What is new | `RunFace`, about 100 lines: phase, table, a cache whose game has only `to_dict`, `view("last_score")`, `state_hash` | a second play loop and a second row builder |
| Rows and streams | built by today's `play_seed`, `BlindRecorder`, `MechanicsWrapper`, `run_job` | built twice: the game row has about 20 fields (`rust_scripted_shop.py:2469-2477`) and the shop visit stats come from `ShopController` |
| Drift | one place a value can differ: the face | two row builders that can drift apart |
| Agent | the same `model.predict` call and mask (`:2087`) | a new call site |

**Choice: A.** The face sits where `RunWrapper` sat, over `native_env.NativeEnv`, and gives the readers only what arm
V3 reads. It has no catch-all attribute, so any other read fails loudly. It refuses every arm but V3.

Changes outside the new modules:
- A lookup `run_of(env)` in the new module replaces `balatro_wrappers.run_wrapper_of` at its seven call sites on this
  path (`blind_recorder.py:91`, `v3_eval.py:111`, `rust_shop_panel.py:108`, `rust_scripted_shop.py:1938`, `:1972`,
  `crash_capture.py:216`, `:227`). `run_wrapper_of` itself stays as it is, so no hashed Python file changes.
- `HandEventWrapper` reads the snapshot dict instead of Python card objects.
- `play_seed` and `CrashCaptureWrapper` read `_inner` with `getattr`.

**Rust addition (needed).** One evaluation-only `&self` method on `PyNativeEnv`:
`replay_play_orders(a, orders, record_first) -> (results, first_hash, first_play)`. Entry `a` must be a PlayHand.
It keeps one reorder base, a clone of the live `Game`. For each order it moves the base there with in-place
`SwapJokersLeft` steps (as `move_rule_sim/sim.py:81-89`), clones it, builds the play with `engine_action` and
`engine_action_roundtrip` (the live path, `env.rs:246-247`), steps it in place (`bounds.rs:193-204`), and returns
`(total, phase after)`. Full-search orders arrive in Steinhaus-Johnson-Trotter order, one adjacent swap apart.
`orders[0]` is the agent's order; for it the method also returns the post-play state hash and, with `record_first`,
the scoring trace (`trace.rs:557`, `:570`). A test-only function `_jo_board(snapshot, jokers)` in `py_w2.rs` builds
boards with `Game::debug_add` (`debug.rs:118`). No `view` method is needed: the snapshot's `sim.last_score` is the
same value. Unit 6.1 never regenerates `E_inject.json` (carried finding, `plan.md:26`).

**Hashed files touched:** `native/crates/balatro_native/src/py.rs` and `native/crates/balatro_native/src/py_w2.rs`.
No new `.rs` file, so `lib.rs` keeps its module list (`lib.rs:43-47`). The digest reads every `.rs` file there
(`public_view.py:619-640`). None of the 12 hashed Python files changes. The digest is re-pinned once, in unit 6.5.

## 3. Joker-order check

A wrapper, `JokerOrderRecorder`, sits under `BlindRecorder`. Before each PlayHand the agent commits, it calls
`replay_play_orders`, then lets the live step run. It never changes a game.

**Orders.** With n jokers held: n below 2, only the agent's order (for the self-check); n up to `FULL_MAX` = 6, all
n! orders; above that, the shortcut. A hand that would need more than 40,320 orders is written as `skipped` and
counted, never dropped.

**Row per hand** (stream `joker_order`): seed, step, ante, slot, n_jokers, the agent's keys in order, method (`one`,
`full`, `block`, `skipped`), orders scored, agent_total, best_total, points_lost, agent_best, agent_beat, best_beat,
rescue (best_beat and not agent_beat), one best order, selfcheck, premise_fail. "Beat" is the `BlindRecorder` predicate on the
clone's phase after the play: it left `selecting_hand` for anything but `game_over` (`blind_recorder.py:155`).
Non-finite totals are written as `{"$f": ...}`.

**Self-check, every hand.** The agent's-order clone must end on the live game's post-step state hash, with the total
of that hand's `hands` row. `v3_eval` refuses to summarise a copy with any mismatch.

**Shortcut.** A joker is free when all of these hold, else it is sensitive:
1. no Blueprint or Brainstorm is held (with one, every joker can become the copied one, so the search is full);
2. its key is on an allowlist of jokers whose only scoring effect is chips, or that have none; an unlisted key is
   sensitive (Bull and Bootstraps read money, so they and every money joker stay off the list);
3. its key is not in `CHANCE_JOKERS` (`rust_score.py:264`);
4. its edition is not Holographic or Polychrome;
5. in the agent's-order trace, no event names it (as card or target) with mult, x mult, money, a level, a swap, or
   a retrigger.

Premise: the score is chips times mult, a free joker only adds chips, and addition commutes, so the score depends
only on the relative order of the s sensitive jokers. s! orders would suffice. The search instead permutes the
sensitive jokers plus the free jokers as one block, (s+1)! orders, a superset. The extra orders test the premise on
every shortcut hand: orders with the same sensitive relative order must score the same, and a hand where they do not
is counted as `premise_fail`. The rule lives in unhashed Python, so a later fix does not move the digest.

**Proof up to 6 jokers.** On every corpus hand with 2 to 6 jokers, a test runs both searches and requires equal
best_total, agent_best, agent_beat and best_beat. It also checks the premise directly: full-search orders with the
same sensitive relative order score the same. The corpus is the driver's games (section 5) plus `_jo_board` boards for
copiers, Holographic and Polychrome jokers, chance jokers, Midas Mask with Vampire, Baseball Card with an uncommon
chips joker, Bull with a money joker, retriggers and held-card jokers. Above 6 jokers only the argument and the
runtime `premise_fail` count stand.

**Cost (estimate, not a timing).** At the build plan's 10 microseconds per play, plus one swap and one clone per
order, a hand costs about 7 ms at 6 jokers and 0.4 s at 8. Unit 6.1 times it on 2 cores. If a full search at 8 jokers
adds under about 15% to a panel, `FULL_MAX` becomes 8.

**Clone and RNG.** The clone copies the whole game state, its RNG included. The method takes `&self`, so the live
game, table RNG and wrapper state cannot change. The on/off test checks this: the same deals with the check on and
off give identical rows and streams (except `joker_order`), per-step `(step, action, state_hash)` traces
(`play_seed`'s `trace`), final `wrapper_state_json()` and `np_rng_state`.

**Ceremonial Dagger readout.** `MechanicsWrapper` notes each Dagger's right neighbour before a SelectBlind step. A
neighbour gone after the step adds its key to `dagger_destroyed` (key to count) in the `mech` row. A Madness kill of
that same joker would count as the Dagger's.

## 4. Identity and refusals

**Cache identity** (`rust_shop_panel.identity`, compared at `:490`, refused at `:510-511`), on the native route:
- `engine`: `{"route": "native", "module_version", "module_sha256", "jackdaw_source_commit"}`, replacing the wheel
  fields (`:289-292`). No reader of `identity["engine"]` outside closed rounds was found.
- `bell_guard`: the crate's `BELL_GUARD_VERSION`, not the Python guard (`:297`).
- `obs.v2_digest`: already present (`:336-338`).
- `joker_order`: `{"on": bool, version, FULL_MAX, allowlist sha256}`; `mech`: a version for the Dagger field.
- `code`: sha256 of the two new modules.

`v3_eval.json` pins the route, the engine block and the check setting too, so a restart that differs is refused
before any worker starts.

**Refusals in `copy_spec`.** Every manifest entry (launch and recoveries) must have `engine.route == "native"`, a
`v2_digest` equal to this checkout's (today a missing one passes, `v3_eval.py:296-297`), and a
`jackdaw_source_commit` equal to `balatro_native.JACKDAW_SHA` (G7). A training module sha256 different from the
loaded one is recorded, not refused (decision 2 below).

**Cut-off.** `check_make_env` checks flags against `native_env.NativeEnv.__init__`, not `make_env`
(`v3_eval.py:249-256`). `run_job` builds the native stack when the source says `route: native`, refuses arm V3 on any
other route, and refuses the native route for any other arm. `copy_spec` refuses an `ao1` manifest: AO is a script the
native route does not run (decision 3). The Python files stay; old results keep their route.

## 5. Correctness without a second lane

| Test | Checks |
|---|---|
| Driver | T1 to T5 need games that reach later antes with jokers. A random legal policy lost in 8 steps in the probe, and no 1.3.0 model exists before unit 10. The driver is an archived obs v3 final (for example `jobs/v3a2/run/runs/jackdaw_0.2.3/v3_0_short_s1/final.zip`) loaded with `MaskablePPO.load`, outside `v3_eval`; the tests skip when it is absent. Its play is a driver, never a result |
| T0 no drift | `NativeEnv` and a one-env `NativeVecEnv` give equal observations and masks on the same seeded deal |
| T1 face against the game | on 20 non-panel deals: `beaten` rows in `blinds` equal the crate's `run/blinds_beaten`; `hands` rows equal `run/action_counts["PlayHand"]`; `game_end` outcome matches the end flags, `run/won` and the final phase; `mech` action counts equal `run/action_counts` |
| T2 committed actions | one `hands` row per executed PlayHand, one `joker_order` row per hand, one mech count per action |
| T3 on/off | section 3 |
| T4 shortcut | section 3 |
| T5 self-check | zero mismatches on every T1 hand |
| T6 refusals | missing digest, other jackdaw commit, non-native route, `ao1`, cache line with another route, module or check setting; a matching restart reuses its games |
| T7 cut-off | a tiny `v3_eval` run passes with `evaluate` and `compat_env` made unimportable and `RunWrapper.__init__` raising. Importing `v3_eval`, `rust_shop_panel`, `rust_scripted_shop` and `native_env` today loads neither module (measured) |
| T8 Dagger, edition | a `_jo_board` board: Dagger with a right neighbour counts 1, Dagger rightmost 0; a sold Foil joker's `hand_events` edition is `foil` |

Still required to pass: `tests/test_v3_eval.py`, where the `make_env` tests at `:225-266` are rewritten for the
native constructor and the V3AO1 tiny run becomes a refusal test; `test_ao_rule.py`; `test_v3_integration.py`;
`test_crash_capture.py`; `test_rs_shop_panel.py`; `closed_round_digest.py` after the re-pin. From
`notes/minimum_tests.md`: item 1 (unit tests of the changed files), item 5 (`ao_check` on a V3 output), then items
2, 4 and 6 at the smoke and the panel.

## 6. Build units

| Unit | Work | Files | Size | Check |
|---|---|---|---|---|
| 6.1 | Rust: `replay_play_orders`, `_jo_board`; one rebuild into `py-j130`; cost timing | `src/py.rs`, `src/py_w2.rs` | about 120 lines Rust | cargo tests pass; T5 on 200 hands; per-play cost measured on 2 cores |
| 6.2 | `native_eval.py`: `RunFace`, `make_env`, `run_of`, engine block; seven call sites; `HandEventWrapper`; two `getattr`s | `scripts/native_eval.py` (new), `blind_recorder.py`, `v3_eval.py`, `rust_shop_panel.py`, `rust_scripted_shop.py`, `crash_capture.py` | about 150 new lines and 30 edited | T0, T1, T2 |
| 6.3 | identity, pin, refusals, cut-off, `run_job` route | `rust_shop_panel.py`, `v3_eval.py`, `tests/test_v3_eval.py` | about 80 lines | T6, T7; tiny V3 run end to end; `ao_check` and `finalize_panel` pass |
| 6.4 | `joker_order_check.py`, the stream, the readout in `summary.json`, Dagger | `scripts/joker_order_check.py` (new), `v3_eval.py`, `rust_shop_panel.py` (`STREAMS`, `arm_streams`) | about 250 lines | T3, T4, T8 |
| 6.5 | digest re-pin; full pytest | `tests/closed_round_digest.py` | small | pytest green; minimum items 1 and 5 |

Order: the Rust change first, so the module is rebuilt once and every later test runs on the final module.

**Stays unproven:**
- The shortcut above 6 jokers (argued, not searched).
- Equality with the retired Python route. There is no second lane. One form is pinned: the Python route wrote
  `edition` `foil` for a Foil joker (`jobs/v3/run/eval/v3_0_30M_dev`, deal 1100032), and T8 asserts the same text
  for a `_jo_board` Foil joker.
- Native state equal to Python state was shown on 18 steps on 0.2.3 only (`council_verification.json:107`).
- The 10 microsecond cost until 6.1 measures it.
- Bit-identical module builds across job copies.

## Amendments before the build (17 Dec, after an advisor review)

- **T0 is stronger.** Step the scoring `NativeEnv` and the trainer's `NativeVecEnv` (one env) together with the
  No-AO baseline's real flags (obs v3, reward v3, shop visit cap 30, max_steps 1000, 2,304 actions), built from one
  flags builder, on the same seeded deals and the same actions from the driver. Compare observation, mask, reward,
  end flags and state hash at every step. The golden record's vector games are v1 only, so nothing else shows that
  scoring sees what training saw.
- **`last_score` from the snapshot.** `facts.md:121` lists it as unchecked on non-finite numbers. 6.2 adds a test
  that the face's `view("last_score")` decodes a non-finite total (a `_jo_board` board that overflows) the way
  `BlindRecorder` expects.
- **Skips count as failures** in the unit checks (`pytest -rs`): a test skipped for a missing driver model proves
  nothing.
- **Cut-off scope.** It sits in `v3_eval` only; `run_job` still serves closed-round tests on the Python route.
- **AO.** Refusing `ao1` manifests changes the AGENTS.md "Joker order" bullet (V3AO1 is now unscorable on this
  checkout) and the V3AO1 tests; update or skip them in the same commit, deleting nothing.
- **After the 6.1 rebuild,** rerun the golden record: it must still be `6a502b05` (the Rust addition is read-only).
- **Digest re-pin (6.5) waits** for the checkpoint 2 fixes from Neon and Astra 6.3, so it happens once.
- **The "tiny V3 run" of 6.3** stays inside pytest, on non-panel deals, with the test driver; no CLI panel in the day.

## Engineering calls made (17 Dec, Opus with the advisor)

- Decision 2: record the module sha256, do not refuse on it (precedent: `v31/launch_log.tsv:9`, a job-copy build
  differs from the worktree build only by build path).
- Decision 3: a consequence of retiring AO (owner, 16 Dec), not a question. `v3_eval` on this checkout scores
  no-reorder (V3) models only.
- Decision 4: the check is on by default, with `--no-joker-order` for timing.
- Decision 1, decided by the owner (17 Dec, about 12:40 SGT): (b) is the headline (blinds lost after a hand a best
  order would have won), (a) beside it.

## Owner decisions

1. **Headline of the joker-order check.** Count (a) every hand where a best order beats the blind and the agent's
   does not, or (b) only blinds the agent then lost with such a hand. The rows support both. Recommended: (b) as the
   headline, (a) beside it, because a rescue in a blind the agent wins anyway changes only the hands left.
2. **Module sha256 differs from the training manifest.** Refuse, or record. Recommended: record. The jackdaw commit
   and the code digest already pin what ran, and a rebuild in a job copy need not be bit-identical.
3. **`ao1` copies.** The native route refuses them, so `v3_eval` can no longer score an AO model. Recommended: accept.
   AO is a script, A2's models are already locked out by their digest, and old results keep their route.
4. **Check on by default** in every `v3_eval` run, with a `--no-joker-order` switch for timing. Recommended: yes.

Nothing in this design changes what the agent does or the reward, and it removes no file.

## Unit 6.1 as built (17 Dec)

**Interface, two details the design left open.**
- `replay_play_orders(a, orders, record_first=False)` returns one `(total, phase, error)` per order. When a clone's
  play fails (NotPorted or Illegal), `total` and `phase` are None and `error` holds the engine's message. The call
  does not raise, because the live step would only truncate there. It raises ValueError for a bad `a` (outside the
  table, not a PlayHand) or a bad order (`orders[0]` not the identity, not a permutation), and RuntimeError when a
  reorder swap fails. The base moves to each order from its current order, so orders one adjacent swap apart cost
  one swap, and any other list of orders is still correct. `first_play` is `PlayTrace::to_json(last_score)` text.
- `_jo_board(snapshot, ops)` takes a JSON list of jackdaw's parity setup ops (`Game::apply_setup_op`: `add` with
  key and edition, `set`, `action`, `force_boss`), not a joker list, so one function builds every 6.4 corpus board.

**Checks.** `cargo test --release` (with `NOBS_FX_DIR`): 18 of 18 result lines ok (`g2/cargo_unit6_1.log`).
`py.rs` and `py_w2.rs` sit behind the `python` feature, so cargo does not compile the new code: it is a
no-regression check, and `cargo clippy --release --features python` compiled it with no new warning. After the
`maturin` rebuild (`g2/maturin_unit6_1.log`), `golden_v123.py` with `BALATRO_SCORE_ROUTE=dict RAYON_NUM_THREADS=2`
gives sha256 6a502b05c26f..., equal to `g2/golden_130.jsonl`. `tests/test_native_replay.py`:
- self-check on 206 driver hands (deals 1098400-1098406; 183 with 2 or more jokers, 103 with the recorder on): the
  agent's-order replay ends on the live post-step state hash, total and phase; the live hash, table RNG, wrapper
  state, phase and step count are unchanged by the call; a swap and its undo give the agent's result again;
- on a 4-joker `_jo_board` board, each of the 24 orders scores what the same jokers added in that order score;
- the refusals.

**Cost (measured, `g2/replay_cost.py`, `g2/replay_cost_output.txt`).** MacBook (arm64), one process held to 2
threads. The method is single-threaded. Every order of a 5-card play on `_jo_board` boards, best of 3:

| Jokers | Orders | Per hand | Per scored play | Per play without the swap | Swap share |
|---|---|---|---|---|---|
| 5 | 120 | 0.8 ms | 6.7 us | 6.1 us | 8% |
| 6 | 720 | 3.3 ms | 4.6 us | 4.0 us | 12% |
| 7 | 5,040 | 22.5 ms | 4.5 us | 3.9 us | 12% |
| 8 | 40,320 | 0.20 s | 5.0 us | 4.4 us | 12% |

A scored play (one clone and one play) costs about 4 to 5 microseconds, half the plan's 10.

**What full search adds to a game.** Measured on 20 driver games (deals 1098480-1098499, an A2 model that mostly
loses early): play took 0.10 s a game, and a full search of every hand with up to 8 jokers took 0.24 s more
(+240%). Hands by joker count: 5 jokers 318, 6 jokers 83, 7 jokers 58, 8 jokers 13. From the per-hand costs, the
5- and 6-joker hands alone add about 26%, the 7-joker ones about 65% and the 8-joker ones about 130%. The design
raises `FULL_MAX` to 8 only below about 15%, so it stays 6 and the shortcut carries 7 and 8 jokers. Even at 6 the
check adds about a quarter to these games' play time (model calls included, process start and model load not). A
stronger model holds more jokers for longer, so these shares are a floor. Unit 6.4 decides the rule.

## Unit 6.2 as built (17 Dec)

`scripts/native_eval.py`: `RunFace`, `FaceGame`, `FaceCache`, `make_env`, `run_of`, `engine_block`. The seven call
sites call `native_eval.run_of`, and `play_seed` and `CrashCaptureWrapper` read `_inner` with `getattr`.

**Two choices the design left open.**
- **`run_of` on the Python route.** When no face is in the stack, it calls `balatro_wrappers.run_wrapper_of(env)` at
  call time, so closed-round code and the tests that stub or patch `run_wrapper_of` behave as before
  (`test_round29.py:1667`, `test_round30.py:652`). On the native route it imports no Python-route module.
- **`HandEventWrapper` on two routes.** It reads the snapshot dict under the face (`snapshot_hand_event`: `center`,
  `blind_recorder._edition`, `round_resets.ante`, `game.dollars`, `blind.boss`). It keeps the old game-object reads
  on the Python route (`game_hand_event`), so old routes write the same rows.

**What the live env cannot show.** An overflowing board cannot be played in a live env: the observation refresh
raises OverflowError on the infinite score, as the Python route's `int()` does. So the non-finite `last_score`
test plays the board in the engine (`_jo_board` with an `action` op) and reads that snapshot through `FaceGame`.

**Checks** (`tests/test_native_eval.py`, 6 passed, no skip):
- T0: 423 steps on deals 1098520-1098522. Observation, mask, reward, end flags, end info and state hash are equal
  at every step between `native_eval.make_env` and the trainer's one-env `NativeVecEnv`
  (`train_ppo_baseline.native_vec_env`). Both are built from one parse of the No-AO launch list.
- T1: 20 driver games (deals 1098500-1098519; 323 blinds beaten, 756 hands, up to Ante 3 or later) through run_job's
  reader stack and `play_seed`. `beaten` blinds equal `run/blinds_beaten`, and `hands` rows equal
  `run/action_counts["PlayHand"]`. `game_end` matches `run/won` and the final phase. The mechanics counts and
  `agent_steps` equal the crate's.
- T2: one `hands` row per executed PlayHand, at its step. One mechanics count per executed action. `play_seed`'s
  trace has one entry per step and ends on the live hash.
- The non-finite `last_score` and face tests.

## Unit 6.3 as built (17 Dec)

- **`rust_shop_panel.identity(..., route="native")`.** `engine` is `native_eval.engine_block()` and `bell_guard` is
  the crate's `BELL_GUARD_VERSION`. `code` is `native_eval.code_pins()`: today the sha256 of `native_eval.py`, and
  6.4 adds its module to `CODE_MODULES`. `joker_order` and the `mech` version come with 6.4.
- **`run_job`.** It takes the route from `source["route"]`. It refuses arm V3 off the native route and the native
  route for any other arm, and it builds the native stack with `native_eval.make_env`. `evaluate` is imported only on
  the Python route.
- **`v3_eval`.** `check_make_env` reads `native_env.NativeEnv.__init__`. `copy_spec` refuses, in this order:
  - an `ao1` copy (after the recovery-consistency check, so a recovery that changes the layer is still named);
  - any manifest entry without `engine.route == "native"`, without a v2 digest or with another one, or with a
    jackdaw commit other than `balatro_native.JACKDAW_SHA`.
  It records the training module's sha256 as `training_module_sha256` and does not refuse on it (decision 2). The
  pin `v3_eval.json` adds `route` and `engine`, and the source passes `route` to the workers.
- **One refusal the design did not list: obs v3 only.** `copy_spec` refuses a copy trained on another obs version,
  and `run_job` refuses one on the native route. Obs v2 rows carry `ExposureWrapper`'s counters, which are
  Python-route code. Scoring v2 natively without them would write rows of another shape without saying so. Every
  V3 copy is obs v3, so this costs nothing today.
- **AO consequence.** These tests became refusal tests and delete nothing:
  - in `tests/test_v3_eval.py`: the V3AO1 tiny run, `test_the_arm_follows...` and
    `test_copies_with_different_arms...`;
  - in `tests/test_v3_integration.py`: the AO1 recipe's v3_eval test.
  Launch check E1 (`tests/test_v31_launch_e1.py`) now trains its tiny v3.1 copy without `--joker-layer ao1` and
  plays the test block 1098540-1098543 on the native route. It used to play the first 4 V3_DEV deals. `run_job`
  still plays V3AO1 on the Python route for closed rounds (the sell-rule and shop-head tests). The AGENTS.md
  "Joker order" section now says `v3_eval` on this checkout scores no-reorder models only. Consequence for
  operations: a supervisor that sends A2 or v3.1 (ao1) copies to `v3_eval` on this checkout is now refused.
- **The tiny V3 run** (`test_v3_eval.py`, fixture `tiny_run_v3`) uses two copies of the driver model under a
  synthetic manifest. The manifest is the driver's launch args without `joker_layer`, with this checkout's route,
  digest and jackdaw commit. The driver trained with AO1 on 0.2.3, so its own manifest is refused. It plays deals
  1098050-1098051 with 2 spawn workers and 2 chunks, then resumes and reuses every checkpoint line unchanged. A
  changed restart is refused. `ao_check` finds no failure, and `finalize_panel` passes on a copy of the output.
  Results compare through JSON text, because the shop visit fields `best_vpd`, `best_value` and `best_swap_delta`
  are NaN and NaN is not equal to itself.
- **T7** runs `v3_eval.play` in-process: the process pool is replaced by an in-process map, `evaluate` and
  `compat_env` are set to None in `sys.modules`, and `RunWrapper.__init__` raises. A fresh interpreter that imports
  `v3_eval`, `rust_shop_panel`, `rust_scripted_shop`, `native_env`, `native_eval`, `blind_recorder` and
  `crash_capture` loads none of `evaluate`, `compat_env` and `balatro_wrappers`.

## Unit 6.4 as built (17 Dec)

`scripts/joker_order_check.py`: the order planner (`search`), the free-joker rules (`free_flags`), the row
(`outcome_fields`, `COLUMNS`), `JokerOrderRecorder` and the readout (`readout`, `headline`). `rust_shop_panel`:
the `joker_order` stream (arm V3 only), `reader_stack` (run_job's readers, so the tests build the same stack),
and on the native route the identity's `joker_order` (`{"on", version, full_max, max_orders, allowlist_sha256}`) and
`mech` (`{"version": 2}`) blocks. `native_eval.CODE_MODULES` pins the new module. `v3_eval`: the Dagger field,
`--no-joker-order`, the check setting in the pin and the sources, and the readout.

**Choices the design left open.**
- **Join.** A row's `step` is the step count after the play, the same number as its `hands` row. The readout goes
  from the row to `hands`, then to `blind_no`, then to the `blinds` outcome. It does not use (ante, slot), which
  repeats after Hieroglyph. A row is written only when a `hands` row is (no row on a dead end).
- **The headline counts blinds, not hands.** A blind with two rescue hands that the agent then lost counts once.
  "Lost" is the `blinds` outcome `lost`; a truncated blind does not count.
- **Best and beat.** `best_beat` is true when any scored order beats the blind. `best_total` is the highest total,
  with nan ranked lowest. `points_lost` is 0 on a best order, otherwise best minus the agent's total. The mean and
  total use finite values only; non-finite ones are counted apart.
- **Shortcut above `FULL_MAX`.** The recorder replays the agent's order once with the trace on, to get rule 5, then
  plays the orders. With no free joker (a copier, or every joker sensitive) it searches every order, n!, and the
  method is `full`. A block search would be larger. `skipped` applies only past 40,320 orders.
- **Allowlist** (`FREE_KEYS`), taken from jackdaw's `joker/` sources:
  - Chips only in a play: the five `t_chips` jokers (Sly, Wily, Clever, Devious, Crafty), Banner, Scary Face,
    Odd Todd, Arrowhead, Blue Joker, Ice Cream, Square, Runner, Stone, Castle, Wee and Stuntman.
  - No effect on a play's score: the `PASSIVE` hand-evaluation and hand-size jokers (Juggler, Drunkard, Merry Andy,
    Troubadour, Four Fingers, Shortcut, Smeared, Pareidolia, Splash, Showman, Chaos the Clown, Astronomer).
  - Off the list: money jokers, Oops, and every joker that changes cards (Midas Mask, Vampire, Hiker).
- **Dagger.** The neighbour is tracked by `sort_id`. The count runs on both routes, but only the native identity
  carries the `mech` version.
- **`CHANCE_JOKERS`** is copied from `rust_score`, which imports the jackdaw wheel at load. A test parses
  `rust_score.py` and keeps the two sets equal.

**Checks** (`tests/test_joker_order_check.py`, 16 passed, no skip; MacBook, 2 threads; printed output in
`g2/joker_order_check_output.txt`):
- **T3**, deals 1098600-1098615: 16 games, 1,809 steps and 460 hands, identical with the check on and off. The
  comparison covers game rows, every stream but `joker_order`, the mechanics rows, hand events, `(step, action,
  state_hash)` traces, the final `wrapper_state_json()` and `np_rng_state`. A second pass with the check on gives the
  same `joker_order` rows.
- **T5:** all 460 hands land on the live post-step hash, total and phase. Each has one row at its `hands` step, and
  `agent_beat` agrees with the `blinds` stream. The recorder with `FULL_MAX` 1 on deals 1098616-1098621 takes the
  shortcut on live games: 154 hands (110 `block`, 24 `full`, 20 `one`), no mismatch and no `premise_fail`.
- **Winning hand:** at the win-ante Boss (`win_ante` set to 1 in the snapshot), a winning hand leaves the clone in
  `round_eval` (`agent_beat` 1; the `blinds` row is `beaten` through `run/won`). A losing last hand leaves it in
  `game_over` (`agent_beat` 0; the row is `lost`). The engine's raw `run.won` flag is set in both cases, because
  `end_round` sets it before its game-over check; `run/won` is false on the loss. The predicate does not need
  `run/won`.
- **T4, driver hands** (deals 1098616-1098629): the shortcut and the full search agree on all 337 hands with 2 to 6
  jokers, 266 of them with a free joker. Best total, agent_best, agent_beat and best_beat are equal, and so is the
  direct premise check.
- **T4, boards:** 13 `_jo_board` boards with 3 deals each. Each board-deal uses the 6 plays whose trace names the
  most board jokers, so 234 hands; all agree.
  - The boards cover Blueprint, Brainstorm, Holographic and Polychrome, chance jokers, Midas Mask with Vampire,
    Baseball Card with Arrowhead and Castle, Bull and Bootstraps with Rough Gem and Business Card, retriggers
    (Hanging Chad, Sock and Buskin, Hack with Smiley Face and Photograph), held-card jokers (Baron, Raised Fist,
    Shoot the Moon, Mime), and Hiker with chips jokers.
  - Each board pairs a + mult with an x mult in the same scoring pass, so the order changes some totals: 12 to 18 of
    the 18 hands on every board. On the first board set this held on only 4 of 12 boards, because those boards' x mult
    and + mult acted in different passes, which always run in the same sequence. The test now requires it on every
    board.
  - The jokers each board is for must act on a compared hand. 8 Ball and Wily never acted on the chosen plays. Midas
    Mask and Hiker have no trace event; Midas shows through Vampire, which has no enhanced card to eat on these deals
    unless Midas made one.
  - On the copier boards and the all-sensitive chance board the shortcut searches every order.
- **Beyond the design:** a 7-joker and an 8-joker board, 2 plays each, agree with every order.
- **T8:** a Dagger's right neighbour counts 1 and a rightmost Dagger counts 0. A sold Foil joker's hand event has
  edition `foil`.
- **T6 additions** (`tests/test_v3_eval.py`): a cached line with the check off, another `full_max` or another
  `mech` version is refused. A restart of the tiny run with `--no-joker-order` is refused by the pin. The tiny run
  carries the stream, the pin's check setting and a readout with no mismatch.
- **Readout:** the headline join, a self-check mismatch refusing the summary, and old outputs without the stream.
- **Regression:** 6.3's set plus the new file, with `NOBS_FX_DIR` set as in 6.3. 840 passed, 125 skipped (the
  same skips as 6.3), 0 failed (`g2/pytest_unit6_4.log`).
- **Closed rounds:** the 15 test files that read `arm_streams`, `STREAMS` or `merge_chunks` gave 793 passed, 99
  skipped and 14 failed (`g2/pytest_unit6_4_closed_rounds.log`). Each failure stops on the environment, read from
  its message, not rerun on the base:
  - a `shop13c` training manifest missing under `runs/` in this worktree (5 tests);
  - Round 27 and shop25 archive files missing (6);
  - the `py-j130` wheel is not the official one;
  - the obs v2 digest that 6.5 re-pins (`closed_round_digest`);
  - `blind_recorder.py` and `crash_capture.py` differ from the Round 30 freeze. Unit 6.2 changed them; 6.4 does not
    touch them.

**`FULL_MAX` stays 6** (measured per hand on the driver games and boards above):

| Jokers | Full search | Shortcut |
|---|---|---|
| 2 to 4 | 0.36 to 0.46 ms | 0.71 to 0.83 ms |
| 5 | 0.82 ms | 1.05 ms |
| 6 | 3.4 ms | 2.6 ms |
| 7 (board) | 22.7 ms | 0.8 ms |
| 8 (board) | 193 to 218 ms | 1.5 ms |

Up to 5 jokers the full search is cheaper than the shortcut, because the shortcut makes two calls. At 6 the shortcut
saves 0.8 ms on a hand, and these games had 15 such hands in 460. The full search is exact, so a `FULL_MAX` below 6
buys nothing measurable. A `FULL_MAX` above 6 would only add cost.

**Time added per game** (T3, best of two passes per mode, run on, off, on, off): play takes 0.282 s a game with the
check off and 0.317 s with it on, +0.034 s or +12%. The replays take 0.022 s of that. The rest (0.012 s) is inferred
to be the snapshot reads and the row building; it was not profiled.

6.1 estimated about +26%, but with a different base: 0.10 s a game of bare play on A2 games, against 0.28 s here with
the whole reader stack and `play_seed`. The added time is similar in seconds: 6.1's 5- and 6-joker hands came to
about 0.026 s a game; here the replays take 0.022 s.

The driver never held more than 6 jokers, so these games do not measure the shortcut at 7 or 8 jokers. Its cost
there depends on how many jokers are free, and the 40,320-order cap bounds it, not `FULL_MAX`. With no free joker,
an 8-joker hand costs about 0.2 s. On 6.1's A2 games, with 58 seven-joker and 13 eight-joker hands per 20 games, that
worst case would add about 0.2 s a game.

**Still unproven:** the shortcut above 6 jokers on real games. It is checked only on the two boards above and,
at run time, by the `premise_fail` count.

## Checkpoint 2 fixes (17 Dec)

From the two checkpoint 2 reviews (`notes/decisions/advisor/upgrade130_cp2_{astra,neon}.md`, no blockers). No hashed
file changed: the v2 digest stays `ba50e1b7` until 6.5 pins it.
- **Readout completeness** (`joker_order_check.check_complete`, called by `v3_eval.joker_order_group`). A copy's
  joker-order readout is published only when its identity pins the check on and its streams are whole:
  - unique (deal, step) keys in `hands` and `joker_order`, and the same key set in both;
  - a `blinds` row for each hand's blind;
  - one `game_end` and one mechanics row per deal;
  - per deal, as many `hands` rows as PlayHand actions. The mechanics row's `actions` give the PlayHand count; T1
    holds them equal to the engine's `run/action_counts`. A dead end is an out-of-table action, so it adds no PlayHand.

  A missing stream with the check pinned on is refused. An output whose identity has no `joker_order` block (written
  before 6.4), or one with the check off, reads without the readout.
- **Incomplete hands.** A hand that was `skipped`, or that had an order error or a `premise_fail`, is `incomplete`.
  It is counted apart and left out of the headline, the rescues, the best-order share and the points lost. The
  readout also counts the lost blinds that hold an incomplete hand and no counted rescue
  (`lost_blinds_with_incomplete`), so the headline reads as a lower bound.
- **Order cap.** `order_count` adds the agent's own order when its free jokers are not side by side. A hand is
  `skipped` when that count is above `MAX_ORDERS`. Before this fix, 7 sensitive jokers with 2 separated free ones
  played 40,321 orders. With s = 0, the row's `premise_fail` is None, which means not tested. The readout counts those
  rows as `premise_untested`. `VERSION` is now 2.
- **Pin.** `DIR/v3_eval.json` (`v3_eval.pin_doc`) also pins `code` (`native_eval.code_pins`) and `mech`. Per copy it
  records `training_module_sha256s`: launch first, then each recovery.
- **Smoke block.** `V3_SMOKE` 1400000-1400999. It is not a result. On 17 Dec the code, notes, `data/` and `runs/` named
  no deal in it. The tests' own deals are 1097000-1099031; 1099000-1099031 is test_v3_parity's.
- **Resume.** `check_resume_v3` refuses a native `--resume` when this checkout's `public_view.digest()` or the module's
  `JACKDAW_SHA` is not the first manifest's. The check runs before the env is built. The module sha256 is still only
  recorded (decision 2).
- **Closed rounds.** Round 30's D1 test lets `blind_recorder.py` and `crash_capture.py` equal the freeze or, exactly,
  58a17386, the reviewed 1.3.0 revision. shop26's `test_code_files_cover_a_played_game` skips on jackdaw >= 1.3.0.
  Round 31's host-pin test also skips there. Its admission half is a separate test and still runs.
