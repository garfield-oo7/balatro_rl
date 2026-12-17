# Scoring on the native route: adapter and joker-order check (unit 6 design, 17 Dec 2026)

Goal: `scripts/v3_eval.py` scores trained models on our Rust crate only, the same code the models trained on. It keeps
every output it writes today (game rows, the `blinds`, `hands`, `game_end` and `mech` streams, the checkpoint lines,
`results.json`, `summary.json`), and adds the joker-order check and the Ceremonial Dagger count. The Python route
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

**Rust addition (needed).** One evaluation-only method on `PyNativeEnv`, `&self`:
`replay_play_orders(a, orders, record_first) -> (results, first_hash, first_play)`. Table entry `a` must be a
PlayHand. For each order it clones the live `Game`, puts the jokers in that order with `SwapJokersLeft` steps (as
`move_rule_sim/sim.py:81-89`), builds the play with `engine_action` and `engine_action_roundtrip` (the live path,
`env.rs:246-247`), steps it in place (the `bounds.rs:193-204` pattern), and returns `(total, phase after)`.
`orders[0]` is the agent's order. For it the method also returns the post-play state hash and, with
`record_first`, the scoring trace (`set_record_scoring`, `last_play`, `trace.rs:557`, `:570`). A test-only module
function `_jo_board(snapshot, jokers)` builds boards with `Game::debug_add` (`debug.rs:118`). No `view` method is
added: `sim.last_score` in the snapshot is the same value.

**Hashed files touched:** `native/crates/balatro_native/src/py.rs` (two exports) and a new
`native/crates/balatro_native/src/py_jo.rs`. The digest reads every `.rs` file in that folder
(`public_view.py:619-640`). None of the 12 hashed Python files changes. The digest is re-pinned once, after unit 6.5.

## 3. Joker-order check

A wrapper, `JokerOrderRecorder`, sits under `BlindRecorder`. Before each PlayHand the agent commits, it calls
`replay_play_orders`, then lets the live step run. It never changes a game.

**Orders.** With n jokers held: n below 2, only the agent's order (for the self-check); n up to `FULL_MAX` = 6, all
n! orders; above that, the shortcut. A hand that would need more than 40,320 orders is written as `skipped` and
counted, never dropped.

**Row per hand** (stream `joker_order`): seed, step, ante, slot, n_jokers, the agent's keys in order, method (`one`,
`full`, `block`, `skipped`), orders scored, agent_total, best_total, points_lost, agent_best, agent_beat, best_beat,
rescue (best_beat and not agent_beat), one best order, selfcheck. "Beat" is the `BlindRecorder` predicate on the
clone's phase after the play: it left `selecting_hand` for anything but `game_over` (`blind_recorder.py:155`).
Non-finite totals are written as `{"$f": ...}`.

**Self-check, every hand.** The agent's-order clone must end on the state hash the live game has after its step, and
its total must equal that hand's `hands` row. A mismatch is counted in the row, and `v3_eval` refuses to summarise a
copy with any.

**Shortcut.** A joker is free when all of these hold, else it is sensitive:
1. no Blueprint or Brainstorm is held (with one, every joker can become the copied one, so the search is full);
2. its key is on an allowlist of jokers whose only scoring effect is chips or money; an unlisted key is sensitive;
3. its key is not in `CHANCE_JOKERS` (`rust_score.py:264`);
4. its edition is not Holographic or Polychrome;
5. in the agent's-order trace, no event names it (as card or target) with mult, x mult, a level, a swap, or a
   retrigger.

The free jokers stay in the agent's relative order as one block, and the search permutes the sensitive jokers plus
the block: (s+1)! orders. Why it holds: the score is chips times mult, a free joker only adds chips, and addition
commutes. Moving the whole block still lets each sensitive joker act before or after it (for example Vampire before
or after Midas Mask). The rule lives in unhashed Python, so a later fix does not move the digest.

**Proof up to 6 jokers.** A test runs the full search and the shortcut on every hand with 2 to 6 jokers in its corpus
and requires equal best_total, agent_best, agent_beat and best_beat. It also checks the premise itself: every full-search
order scores the same as its block representative. The corpus is the hands of smoke games on non-panel deals, plus
`_jo_board` boards for each interaction: copiers, Holographic and Polychrome jokers, chance jokers, Midas Mask with
Vampire, Baseball Card with an uncommon chips joker, retriggers, and held-card jokers. Above 6 jokers the shortcut rests
on this argument and the same classifier, not on a search.

**Cost (estimate, not a timing).** The build plan's 10 microseconds per scored play gives 7 ms per hand at 6 jokers
and 0.4 s at 8. Unit 6.1 measures the real cost on 2 cores. If a full search at 8 jokers adds less than about 15% to a
panel, `FULL_MAX` goes to 8 and the shortcut is used only for 9 or more jokers.

**Clone and RNG.** The clone copies the whole game state, its RNG included. The method takes `&self`, so the live
game, the table RNG and the wrapper state cannot change.

**On/off test.** The same deals with the check on and off must give identical rows and streams (except
`joker_order`), an identical per-step `(step, action, state_hash)` trace (`play_seed`'s `trace`), and an identical final
`wrapper_state_json()` and `np_rng_state`.

**Ceremonial Dagger readout.** `MechanicsWrapper` records the right neighbour of each Dagger before a SelectBlind
step. If that neighbour is gone after the step, it adds the neighbour's key to `dagger_destroyed` (key to count) in the
`mech` row. Madness can also destroy a joker at blind select, so a joker removed there that sat right of a Dagger
counts as the Dagger's.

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

**Cut-off.** `check_make_env` checks the flags against `native_env.NativeEnv.__init__` instead of `make_env`
(`v3_eval.py:249-256`). `run_job` builds the native stack when the source says `route: native`. It refuses arm V3 on
any other route and the native route for any other arm. An `ao1` manifest is refused in `copy_spec` because AO is a
script and the native route does not run it (decision 3). The Python files stay and their old results keep their
route.

## 5. Correctness without a second lane

| Test | Checks |
|---|---|
| T0 no drift | `NativeEnv` and a one-env `NativeVecEnv` give equal observations and masks on the same seeded deal |
| T1 face against the game | on 20 non-panel deals: `beaten` rows in `blinds` equal the crate's `run/blinds_beaten`; `hands` rows equal `run/action_counts["PlayHand"]`; `game_end` outcome matches the end flags, `run/won` and the final phase; `mech` action counts equal `run/action_counts` |
| T2 committed actions | one `hands` row per executed PlayHand, one `joker_order` row per hand, one mech count per action |
| T3 on/off | section 3 |
| T4 shortcut | section 3 |
| T5 self-check | zero mismatches on every T1 hand |
| T6 refusals | missing digest, other jackdaw commit, non-native route, `ao1`, cache line with another route, module or check setting; a matching restart reuses its games |
| T7 cut-off | a tiny `v3_eval` run with `evaluate` and `compat_env` made unimportable passes |
| T8 Dagger | a `_jo_board` board: Dagger with a right neighbour counts 1, Dagger rightmost counts 0 |

Still required to pass: `tests/test_v3_eval.py`, where the `make_env` tests at `:225-266` are rewritten for the
native constructor and the V3AO1 tiny run becomes a refusal test; `test_ao_rule.py`; `test_v3_integration.py`;
`test_crash_capture.py`; `test_rs_shop_panel.py`; `closed_round_digest.py` after the re-pin. From
`notes/minimum_tests.md`: item 1 (unit tests of the changed files), item 5 (`ao_check` on a V3 output), then items
2, 4 and 6 at the smoke and the panel.

## 6. Build units

| Unit | Work | Files | Size | Check |
|---|---|---|---|---|
| 6.1 | Rust: `replay_play_orders`, `_jo_board`; one rebuild into `py-j130`; cost timing | `src/py_jo.rs` (new), `src/py.rs` | about 120 lines Rust | cargo tests pass; T5 on 200 hands; per-play cost measured on 2 cores |
| 6.2 | `native_eval.py`: `RunFace`, `make_env`, `run_of`, engine block; seven call sites; `HandEventWrapper`; two `getattr`s | `scripts/native_eval.py` (new), `blind_recorder.py`, `v3_eval.py`, `rust_shop_panel.py`, `rust_scripted_shop.py`, `crash_capture.py` | about 150 new lines and 30 edited | T0, T1, T2 |
| 6.3 | identity, pin, refusals, cut-off, `run_job` route | `rust_shop_panel.py`, `v3_eval.py`, `tests/test_v3_eval.py` | about 80 lines | T6, T7; tiny V3 run end to end; `ao_check` and `finalize_panel` pass |
| 6.4 | `joker_order_check.py`, the stream, the readout in `summary.json`, Dagger | `scripts/joker_order_check.py` (new), `v3_eval.py`, `rust_shop_panel.py` (`STREAMS`, `arm_streams`) | about 250 lines | T3, T4, T8 |
| 6.5 | digest re-pin; full pytest | `tests/closed_round_digest.py` | small | pytest green; minimum items 1 and 5 |

Order: the Rust change first, so the module is rebuilt once and every later test runs on the final module.

**Stays unproven:**
- The shortcut above 6 jokers (argued, not searched).
- Equality with the retired Python route. There is no second lane; for example the `edition` text in `hand_events`
  for an editioned card is checked against no recorded game.
- Native state equal to Python state was shown on 18 steps on 0.2.3 only (`council_verification.json:107`).
- The 10 microsecond cost until 6.1 measures it.
- Bit-identical module builds across job copies.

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
