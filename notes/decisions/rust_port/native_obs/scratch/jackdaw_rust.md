# jackdaw's Rust crates: facts for a native-observation crate

Fact-gathering note for decision 21 (`notes/decisions/rust_port/score_api/decisions.md:91-95`). Read-only. Nothing was
built. Paths are relative to the jackdaw worktree `~/personal_projects/jackdaw-wt/score-api-023` (branch
`score-api/v0.2.3` = v0.2.3 `cb8bb1b` + score API patch `597d581` + pyproject label `cb107f4`), unless they start with
`scripts/` or `notes/`, which are in this project worktree.

## 1. crates/jackdaw-env

**Modules.** `crates/jackdaw-env/src/lib.rs:16-24`: `pub mod action, env, gym, mask, observation, reward, vector`;
`mod pool` is **private** (`lib.rs:21-22`, the crate's one `unsafe` use). `ACTION_VERSION = 2` (`lib.rs:14`).

### Observation encoder v1 (`observation.rs`)
- It is a bit-for-bit port of the old Python encoder, quirks included (`observation.rs:1-22`): dead flag features
  (`global[29]`, `global[26]` always 0), the best-hand analysis over the whole face-up hand, Python's `min`/`max`, float
  floor division, and the platform libm's `log2`/`log1p`, all in f64 and rounded to f32 once.
- Widths (`observation.rs:33-42`): playing card 15, joker 15, consumable 7, shop item 9, global 235. Entity order:
  `hand_cards, jokers, consumables, shop_cards, pack_cards` (`:47-61`). Shop rows are shop jokers, then vouchers, then
  boosters (`:341`, `:1111-1112`).
- Global layout (`:66-83`): [0:6] phase one-hot, [6:10] blind on deck, [10:30] scalars (ante/8, round/30, log dollars,
  hands_left/10, discards_left/10, hand_size/15, slots, log blind chips, log chips, chips ratio, reroll cost, free
  rerolls, interest cap, discount, skips, deck and discard sizes; `:676-702`), [30:90] hand levels (5 per hand type),
  [90:122] vouchers owned, [122:130] blind effect, [130:133] round position, [133:135] round progress, [135:159] tags
  awarded, [159:211] discard pile suit x rank, [211:223] hand types present, [223:226] base score of the best hand,
  [226] score-to-blind ratio, [227:229] flush/straight proximity, [229] interest bracket, [230:232] draw outs (deck
  share), [232] debuffed share, [233] spendable money, [234] urgency (`:670-857`).
- Playing-card row (`:864-891`): rank id/14, suit/3, chips/11, enhancement/8, edition/4, seal/4, debuff, [7]
  face-down flag (a face-down card gets only [7] and [12]), [8] face card, [9] "not debuffed", log bonus, log times
  played, [12] position/20, [13] in best hand. Joker row: `:930-965`. Consumable row: `:1095-1110`. Shop row:
  `:1112-`.
- API: `Observation { data: Vec<f32>, rows: [usize; 5] }` with `data()`, `rows()`, `global()`, `entity(k)`
  (`:269-318`). `Encoder::encode(&GameState) -> &Observation` (unpadded, `:335-375`).
  `Encoder::encode_padded(&GameState, max_rows, &mut [f32])` writes global, padded entities, then 5 counts
  (`:382-414`). The encoder reuses its buffers and does not allocate after a few calls (`:320-327`).
- Not reusable piecemeal: `encode_global`, `encode_playing_cards` and the others are private `fn`s, `mod analysis` is
  private, and `Analyzer`, `HandAnalysis`, `Flags` and `analyze_draws` are `pub(crate)`
  (`observation/analysis.rs:20, 87, 95, 110, 286`). A custom encoder must copy them (MIT licence) or write its own.
- Python access: `_core.Game.observation()` returns `(bytearray, rows)` built from `encode` (one copy into a new
  bytearray, `crates/jackdaw-py/src/lib.rs:104-122, 256-262`). `jackdaw.core.Game.observation_buffer()` wraps it
  (`jackdaw/core/game.py:226-231`).

### Gym layout, masks, action table
- `MAX_COUNTS = [8, 5, 2, 10, 5]`, `GYM_OBS_LEN = 614` (235 + 120 + 75 + 14 + 90 + 75 + 5) (`env.rs:22-34`, test
  `:318-320`).
- `ActionMask` (`mask.rs:50-64`): `type_mask: [bool; 23]`, `card_mask: Vec<bool>`, per-type entity masks
  (`entity_mask(t)`), `min_card_select`, `max_card_select`, `forced_card` (Cerulean Bell). `compute(&Game, Legality)`
  (`:151`); `Legality::Filtered(&dyn ActionFilter)` is a public narrowing hook (`:22-45`). `forbid_free_moves()`
  (`:109`).
- Factored action space (`action.rs:17-58`): 23 types (21 RerollBoss and 22 BuyAndUse appended),
  `FactoredAction { action_type, entity_target, card_target: Option<Selection> }` (`:209-213`), `to_engine` and
  `from_engine` (`:284, :350`).
- Flat table (`gym.rs:1-4`): every legal factored action in type order, with card selections by size then
  lexicographic, subsampled to `CARD_COMBO_BUDGET = 200` per type and entity and to `MAX_ACTIONS = 500` overall
  (`:14-16`). The sampler is xoshiro256** seeded through SplitMix64 (`Xoshiro256::seed_from_u64`, `from_state`,
  `state`, `below`; Lemire rejection; `:18-75`). Floyd subsampling: `subsample_indices` (`:137`). `jackdaw/env/sampler.py`
  is the same generator in Python. `ActionTable::enumerate(&mask, &game, &mut rng)` and the generic `enumerate_with`
  (`:386-420`). The Gym mask is "the first `table.len()` slots are 1" (`env.rs:295-300`).

### GymEnv (`env.rs`)
- One env owns `game`, `encoder`, `mask`, `table`, `rng` (sampler) and the episode counters; the fields are private
  (`env.rs:104-128`). `EnvConfig { max_steps: 10_000, end_on_win: true, reward: Sparse, max_free_moves: Some(10) }`
  (`:42-61`).
- `new(&RunSpec, config, rng_seed)` calls `Game::new_run` (`:132-154`). `reset(&RunSpec, Option<u64>)` reseeds the
  sampler only when given a seed (`:178-194`). `step(index)` runs `to_engine` and then `Game::step_in_place` (no
  rollback copy). An illegal action leaves the game unchanged; an Unported action truncates the episode
  (`:213-224`). `step_or_cut` turns a refusal into a truncated end (`:234-243`). `finish` computes
  terminated/truncated, the reward, max_ante and blinds_beaten, and then re-enumerates the table (`:245-287`).
- Accessors: `game() -> &Game` (read-only, there is no `game_mut`), `state()`, `table()`, `rng_state()`, `ended()`
  (`:156-175`). `write_obs` is hard-wired to `Encoder::encode_padded(.., MAX_COUNTS, ..)` (`:291-293`).

### VectorEnv and pool (`vector.rs`, `pool.rs`)
- `VectorEnv { envs: Vec<GymEnv>, pool: Pool }` (`vector.rs:44-47`). It is hard-coded to `GymEnv`, `GYM_OBS_LEN`
  and `MAX_ACTIONS` (`:114-115, :183-185`). There is no trait or generic hook for the observation.
- Autoreset: `step(actions, resets: &[Option<ResetSpec>], obs, masks, out)`. An env with a reset spec starts its next
  run, and its output is zeros ("next-step" autoreset; `:156-202`). The Python wrapper also offers SAME_STEP by
  calling `reset_some` after the step (`jackdaw/env/vector_env.py:14-22`).
- Threading: `for_each_home` (private, `vector.rs:215-253`) gives each thread a contiguous share of envs, so an env
  stays on the same core step after step, and threads that finish early help with the other shares. Results do not
  depend on the thread count (test `:335-351`).
- `pool.rs`: a persistent pool. The caller is worker 0. Workers spin for 100 us (`DEFAULT_SPIN`, max 10 ms), then
  `yield_now`, then sleep. A job starts with one atomic store. `Pool::run` erases a borrow's lifetime, which is the
  one `unsafe` (`pool.rs:1-18, 80-132, 247`). The pool is `pub struct` but inside a private module, so another crate
  cannot use it. Its threads are named `jackdaw-vector-{k}` (`:110`).
- Zero-copy to Python: `_core.VectorEnv.reset/reset_some/step` take caller-owned `PyBuffer<f32>`, `PyBuffer<u8>` and
  `PyBuffer<i64>` objects (numpy arrays). The binding checks that they are writable, C-contiguous and pairwise
  disjoint, turns them into `&mut [T]` with `from_raw_parts_mut`, and steps with the GIL released
  (`py.detach`). Rust writes straight into the numpy memory (`crates/jackdaw-py/src/gym.rs:441-492, 544-673`). Each
  step writes a 30-byte-per-env result record (reward f64, ante i64, rounds i64, 6 flag bytes; `:503-542`). The
  Python wrapper owns `self._obs (n,614) f32` and `self._masks (n,500) bool` (`jackdaw/env/vector_env.py:197-200`).
  `GymEnv.reset/step` return a fresh bytearray (`obs_bytes`, `gym.rs:135-155`); `reset_into/step_into` write into
  caller buffers (`:333-369`).

### Rewards (`reward.rs`)
`StateSummary` (phase, ante, round, dollars, hands/discards left, sizes, blind_on_deck, blind_chips, chips, won, done;
`:10-28, :38-58`). `Transition` with `blind_beaten` (SelectingHand -> RoundEval), `boss_beaten`, `chips_scored` and
`run_won` (`:62-101`). `run_won` excludes a loss to the win-ante boss (G260, `:30-36`). `Reward::{Sparse,
BlindProgress, Shaped(ShapedWeights), None}` (`:133-150`). Defaults are at `:116-130`.

## 2. jackdaw-core public API

**The needed state is `pub`.** `Game { pub gs: GameState, pub rt: Runtime, pub trace: ScoreTrace }`
(`crates/jackdaw-core/src/game.rs:168-174`). jackdaw-py, which is a separate crate, constructs it field by field
(`crates/jackdaw-py/src/lib.rs:195-199`). jackdaw-env reads `gs.*` directly throughout `observation.rs`.

| Need | Public path (evidence) |
|---|---|
| Hand, deck, discard, jokers, consumables, shop, pack | `gs.areas.hand()/deck()/discard()/play()/jokers()/consumables()/shop_jokers()/shop_vouchers()/shop_booster()/pack_cards()` -> `Cards<'_>` (`area.rs:534-560`); `Cards::iter/get/len/to_vec` (`:356-415`); `Areas::get(AreaId)`, `card(sort_id)`, `locate` (`:578-807`). The `Areas` fields are private (an arena), but every read goes through the public accessors. |
| Card fields | `Card { sort_id, center, base: Option<Base>, ability, edition: Option<Edition>, seal: Option<Seal>, debuff, facing, base_cost, extra_cost, cost, sell_cost, ... }`, all `pub` (`card.rs:640-668`). `Card` is `Copy`. `Base { suit, value: Rank, times_played, ... }` and `Base::id()` (`card.rs:191-205`). Enhancement = `card.center` (`centers::M_*`). Face-down = `facing == Facing::Back`. |
| Draw pile rank/suit | `gs.areas.deck()` then `c.base` (`observation.rs:812-829` does exactly this). |
| Blind | `gs.blind: Option<BlindState { key, chips, mult, dollars, boss, disabled, ... }>` (`state.rs:233-252`); `gs.blind_on_deck`; `gs.round_resets.blind_state(slot)`, `blind_choices` (`state.rs:164-187`). |
| Money, hands, discards | `gs.dollars`; `gs.current_round.{hands_left, discards_left, hands_played, discards_used, reroll_cost, free_rerolls, ...}` (`state.rs:202-222`). |
| Ante, round, phase | `gs.round_resets.ante`, `gs.round`, `gs.phase: Phase` (`state.rs:462-523`; `Phase` `:33-40`); `rt.state: LuaState` (`game.rs:102-106`). |
| Hand levels | `gs.hands: [HandState; 12]` and `gs.hand(HandType)` (`state.rs:256-263, 527`). |
| Highlights | `rt.highlighted: Vec<u32>` (sort ids, `game.rs:108-109`). |
| Last play's score | `gs.sim.last_score: Option<LastScore { hand_type, chips, mult, total, dollars, debuffed }>` (`state.rs:429-436, 455`). With recording on, `trace` holds a per-event `PlayTrace` (`trace.rs:1-7, 212-217`). |
| Hand evaluation | `hand_eval::{evaluate_poker_hand, get_poker_hand_info, EvalCard, EvalFlags, HandType}` (`hand_eval.rs:16-466`). |
| Legal actions, consumable gate | `Game::legal_actions()` (`legal.rs:42`) and `Game::consumable_use(id, check)` (`legal.rs:290`). They are `pub` inherent methods in the private `mod legal`, so another crate can call them. |
| New run, step, clone | `Game::new_run(&RunSpec)` (`run.rs:279`; `RunSpec { back, stake, seed: String, challenge }` `run.rs:35-42`). `step` (copy, then commit; `action.rs:215-229`) and `step_in_place` (`:202-213`). `Clone` and `clone_from` copy field by field and reuse allocations (`game.rs:365`, `state.rs:14-29`); docs give 0.3 us per clone (`docs/api.md:215`). |
| Snapshot | `Game::snapshot() -> serde_json::Value` (must be at rest, `game.rs:256-263`); `Game::from_snapshot(&Value)` (`:252-254`); `canon::digest` gives the state hash. |

**What-if scoring.** No standalone pure scoring function is public. `scoring.rs` exposes only effect structs
(`scoring.rs:19-49`). The what-if route is the same one Python's `preview_play` uses: clone, then
`step_in_place(&Action::PlayHand(idx))`, then read `gs.sim.last_score` (`jackdaw/core/game.py` `preview_play`).

**Score API patch `597d581`** (9 files, +493/-10): `rng::RollBound { Low, High }` and `LOW_ROLL = 1 - 2^-52`.
`Rng::chance` and `Rng::chance_range` return the extreme roll, without touching the stream, when a bound is set. Every
chance roll (Lucky and Glass cards, chance jokers, The Wheel) and Misprint's roll is switched from `random` to
`chance`. The patch also adds `Game::roll_bound()/set_roll_bound()` and three analysis setters,
`debug_set_blind_disabled`, `debug_clear_forced_selection` and `debug_set_hand(sort_ids)` (`debug.rs` +274). The
bound is runtime only: clones carry it, while the snapshot and `PartialEq` leave it out. With no bound set, the rules
are unchanged. Python: the `Game.roll_bound` property and `preview_play(cards, rolls="low"|"high")`. A parked branch,
`score-api/deck-call` (b09b3c9), adds `Game.rank_suits(area)`.

**RNG.** `gs.rng: Rng`: the seed string, the hashed seed, and one f64 state per named stream (`rng.rs:494-512`). It
is `Clone` (`:514-535`). It can be built on its own with `Rng::new(seed)` or `Rng::from_parts(seed, hashed, streams)`,
and read with `streams()`, `stream(key)`, `seed_str()`, `hashed_seed()` (`:549-597`). It is deterministic per run: a
clone of a game replays identically. The sampler RNG (xoshiro) is separate and lives in jackdaw-env, not in the game.

**`pub(crate)` items that could block us** (136 in core, mostly the internals of flow, shop, tags, packs and blind):
`update_cards` (`cards.rs:253`), `poll_hand_size` (`flow.rs:136`), `apply` (private, `action.rs:343`), `game_over`
(`game.rs:282`), `run_event` (`event.rs:192`), `consumable_highlight` (`action.rs:257`). They matter only if we
mutate state by hand. `debug_set_hand` is the public route that runs `update_cards`. Reading needs none of them.
`clone_fields!` is `pub(crate)`, which does not matter.

## 3. Packaging

- Workspace: `crates/jackdaw-data`, `jackdaw-core`, `jackdaw-bot`, `jackdaw-env`, `jackdaw-py`, `xtask`.
  `jackdaw-py` is outside `default-members`, so a plain cargo build never links libpython (`Cargo.toml:1-19`).
  `resolver = "3"`, edition 2024, version 0.2.3 for every crate.
- **Not on crates.io:** `publish = false`, "The crates ship inside the jackdaw Python wheel" (`Cargo.toml:27-28`).
  The only routes are path or git dependencies.
- Dependencies: data has none. core: data, `serde_json 1.0.154` with `float_roundtrip`, `sha2 0.10`. env: core and
  data. py: bot, core, env, `pyo3 0.30.1` with `features = ["abi3-py312"]`, and `mimalloc 0.1.52` behind the default
  feature `mimalloc` (`crates/*/Cargo.toml`; `Cargo.lock`). jackdaw-py is `crate-type = ["cdylib"]`, lib name `_core`.
- Toolchain: `rust-toolchain.toml` pins `channel = "1.98.1"`. The code uses edition-2024 features (let chains,
  `as_chunks_mut`), and no `rust-version` is declared. Our crate should pin the same toolchain.
- maturin (`pyproject.toml`): `manifest-path = "crates/jackdaw-py/Cargo.toml"`, `module-name = "jackdaw._core"`,
  build backend `maturin>=1.9.4,<2`, `requires-python >= 3.12`, abi3 for 3.12 and later. Mixed project: the
  `jackdaw/` Python package wraps `_core`.
- Embedded data: `jackdaw-data/src/generated.rs` (14k lines) is checked in, generated by `cargo xtask codegen` from
  `jackdaw/engine/data/*.json`. It has no build.rs, so a git dependency needs no data files. The only build.rs is
  jackdaw-py's, which bakes build info. The only `include_str!` of an outside file is jackdaw-bot's
  `third_party/balatrobot/.../openrpc.json` (`crates/jackdaw-bot/src/dispatcher.rs:25`). jackdaw-env does not depend
  on jackdaw-bot, so we only need `jackdaw-core`, `jackdaw-data` and `jackdaw-env`.
- Dependency from another repo: `jackdaw-env = { git = "<fork url>", rev = "<sha>" }`. Cargo finds the package
  inside the workspace and resolves `version.workspace` and `serde_json.workspace = true`, so the `float_roundtrip`
  feature carries over. **`597d581` exists on no remote**: `git branch -a --contains 597d581` lists only local
  branches (`score-api/v0.2.3`, `score-api/deck-call`), and `origin` is `garfield-oo7/jackdaw-balatro`. A pinned git
  dependency therefore needs that branch pushed to the fork first. Until then, use path dependencies to
  `~/personal_projects/jackdaw-wt/score-api-023/crates/*`, which do not work on the other machine without the same
  checkout.
- **Settings that a dependent crate does not inherit.** The root `[profile.release]` (`lto = "fat"`,
  `codegen-units = 1`, `panic = "unwind"`, `debug = "line-tables-only"`) and `[profile.dev.package."*"] opt-level = 3`
  (`Cargo.toml:40-56`) apply only when jackdaw is the root workspace. Our workspace must repeat them, or we lose
  speed parity. `panic = "unwind"` is what turns a Rust panic into a Python exception. mimalloc is a jackdaw-py
  feature (`crates/jackdaw-py/src/lib.rs:11-16`), so our cdylib needs its own `#[global_allocator]`.
- Our own cdylib must not be called `_core` under the `jackdaw` package unless it replaces jackdaw's.

## 4. Interop: reading the Game inside `jackdaw._core.Game`

`_core.Game` is `#[pyclass(name = "Game", module = "jackdaw._core")] #[derive(Clone)] struct Game { inner, encoder,
mask }`. The struct and its fields are private (`crates/jackdaw-py/src/lib.rs:44-52`). There is no capsule, raw
pointer or buffer export (a grep for `Capsule` or `as_ptr` in `crates/jackdaw-py/src` finds nothing). The Python
`jackdaw.core.Game` holds it as `self._g` (`jackdaw/core/game.py:80-81`).

Why a second extension module cannot read it directly:
- A PyO3 `pyclass` type object belongs to the binary that defines it. Our module's `downcast::<Game>` checks
  against our own type object, so a `jackdaw._core.Game` fails the check even if our module compiles identical
  source.
- The object's memory layout (PyO3's class-object header plus `repr(Rust)` contents) is not a stable ABI across
  separately compiled binaries (another compiler, other flags or another PyO3 version can change it). Reading it
  through a raw pointer is undefined behaviour.
- jackdaw's cdylib allocates with mimalloc. Any write through a foreign pointer that reallocates a `Vec` would free
  memory with the wrong allocator. Read-only access avoids the allocator problem but not the layout problem.

Options:
- **(a) Our module owns the game.** It depends on jackdaw-core and jackdaw-env (path or git) and builds and steps its
  own `jackdaw_core::game::Game`, never touching `jackdaw._core`. Full speed and zero copy, as jackdaw's VectorEnv
  does. Cost: our module duplicates the engine (two copies of the engine code in the process, which is harmless), and
  any Python code that needs a `jackdaw.core.Game` of the same state needs a transfer (option b) or a parallel game.
- **(b) State transfer through the snapshot.** `Game.snapshot()` gives JSON text and `from_snapshot` reads it back.
  `GameState` round-trips **including the RNG** (`rng.seed`, `hashed_seed` and every stream are exported at
  `snapshot.rs:952-954` and imported at `:1294-1306, :1448`; the docs say `from_dict` "restores it exactly",
  `docs/api.md:163-166`). The runtime is not carried: `from_state` rebuilds `highlighted` from the forced cards only
  (`game.rs:191-193`), the `AreaMemo` restarts, and `roll_bound` and `trace` are left out by design
  (`replace_state` exists to keep these, `crates/jackdaw-py/src/lib.rs:146-201`). The event queue must be empty, so
  the snapshot works only at rest. Cost, measured earlier in this project at the Python level including JSON:
  `to_dict` 1.26 ms, `from_dict` 2.0-2.5 ms (`notes/decisions/rust_port/stage2.md:183`,
  `stage2/explainer/index.html:152`). That is about 1000x a step. The raw `_core.Game.snapshot()` string was not
  measured here, because neither Linux venv imports a built `_core`. Usable for occasional syncs, not per step.
- **(c) An upstream change exposing a capsule or raw pointer.** This is still unsound across binaries (layout and
  allocator). A sound version would have jackdaw export a C-ABI function in its own cdylib that fills a
  caller-supplied float buffer (jackdaw computes the features), or a `#[repr(C)]` plain-data view of the fields we
  read. Either way our feature code lives in jackdaw or behind a frozen C ABI.
- **(d) Build jackdaw-py into our module.** jackdaw-py is `cdylib` only and its `Game` is private, so we cannot link
  it as a library. (d) therefore means forking the jackdaw-py source into our crate. For `jackdaw.core.Game` (the
  Python wrapper) to keep working, that module must be `jackdaw._core` itself: we build and install our own jackdaw
  wheel from a fork with our feature functions added, and then they downcast `_core.Game` directly. The local
  `score-api/v0.2.3` branch (labelled `0.2.3+scoreapi.597d581`, `cb107f4`) already follows this pattern.

## 5. Extending the env with a custom observation

**The fact that constrains this most: the project does not train on jackdaw's table.** The project's env is
`CompatGymEnv` on jackdaw's *Python-table path* (`scripts/compat_env.py:1-16`): upstream's `DirectAdapter` is wrapped
so that upstream takes `BalatroEnvironment` plus the Python `_enumerate_actions`. Five edits apply: no types 21/22,
idle types under 42404f6 legality, Aura expanded, no sells at round eval, and **numpy `default_rng(seed).choice`
subsampling** instead of xoshiro (`compat_env.py:10-17, 216-221`). Its observation goes through `ObsCompat`
(`compat_env.py:25-26`) and the project's wrappers. A native vector env built on `jackdaw_env::env::GymEnv` reproduces
jackdaw's xoshiro table with free-move cap 10, which is not the project's table. To be bit-identical to the current
route, the native env needs the project's own table (including numpy's PCG64 `choice`, or an agreed change of
sampler).

Hooks in jackdaw-env:
- There is no observation trait or generic. `GymEnv` fields are private, `game()` returns `&Game` only
  (`env.rs:156`), and `write_obs` is fixed to `Encoder` (`:291-293`). `VectorEnv` hard-codes `GymEnv`,
  `GYM_OBS_LEN` and `MAX_ACTIONS` (`vector.rs:44-47, 114, 183`). `Pool` and `for_each_home` cannot be reached from
  outside the crate.
- What can be reused from outside: `GymEnv` as a per-env engine-plus-mask-plus-table-plus-reward unit (call
  `step_or_cut`, then compute our features from `env.game().gs`), `ActionMask`, `ActionTable::enumerate_with` (any
  mask and any `Xoshiro256`), `to_engine`, `Reward`, `StateSummary`, `Transition`, `Encoder` (for v1 columns).
- Not reusable: the thread pool (private module). We would copy `pool.rs` (about 490 lines, MIT, one `unsafe`) and
  `for_each_home`, or use rayon, which `pool.rs:4-7` says costs 10-25 us per handoff at small batches.
- Conclusion: our own vector env, following the `vector.rs` and `pool.rs` patterns, with our own env type. It can
  embed `jackdaw_env` pieces, but probably not `GymEnv` itself, given the table difference above. Alternatively, an
  upstream PR could make `VectorEnv` generic over an env or observation trait.

## 6. Determinism of seeds

- The project's path: `BalatroEnvironment.reset` takes `seed = str(kwargs.get("seed",
  f"{seed_prefix}_{episode_count}"))` (`jackdaw/env/balatro_env.py:156`). `DirectAdapter.reset` calls
  `Game.new(back, stake, seed, challenge)` (`jackdaw/env/game_interface.py:164-175`). That calls
  `_core.Game.new` (`jackdaw/core/game.py:84-92`), which calls `gym::run_spec`, then `Game::new_run`
  (`crates/jackdaw-py/src/lib.rs:126-133`).
- jackdaw's Rust Gym path: `EpisodeStarts.next(seed)` gives `run_seed = str(seed)` or `f"{seed_prefix}_{n}"`
  (`jackdaw/env/rust_gym.py:165-171`), using the same counting rule. `GymEnv` and `VectorEnv` take
  `(back, stake, seed, challenge, rng_seed)`, then `reset_spec`, then the same `run_spec`
  (`crates/jackdaw-py/src/gym.rs:19-35, 157-163`), then `Game::new_run` (`env.rs:133, :182`). `run_spec` passes the
  seed string through unchanged.
- So the game for the same `(back, stake, seed string)` is built by the same function on every route. The game seed
  strings in this project are `"100000"`...`"100299"` for the panel (`scripts/evaluate.py:49`, `reset(seed=offset+k)`;
  the `"EVAL"` prefix is overridden by the explicit seed) and `"TRAIN<k>x<w>_<n>"` for training
  (`scripts/train_ppo_baseline.py:39, 338`).
- What differs is the **sampler seed**, not the game. jackdaw's Rust path seeds xoshiro from `int(seed) & (2^64-1)`
  (`rust_gym.py:174-176`), or from `secrets.randbits(64)` at construction (`gymnasium_wrapper.py:271-274`,
  `vector_env.py:189-195`). The project seeds numpy `default_rng(seed)` (`compat_env.py:216-218`). jackdaw's
  `VectorEnv` uses `seed + i` per sub-env and the prefix `f"{seed_prefix}_{i}"` (`vector_env.py:185, 225-226`), a
  different naming from the project's `TRAIN<k>x<w>`.
- Pitfall: `Game.new` maps an empty seed to a random one (`seed or random_seed()`, `core/game.py:92`). `RunSpec` in
  Rust takes the string as given.
- Not proved by running: no hash comparison was run, because no built `_core` is importable in
  `~/personal_projects/balatro_rl/.balatro` (it has pure-Python jackdaw) or in `jackdaw-balatro/.venv` (editable
  0.1.0, no `_core`). The equality is shown from the code paths only. A cheap check once a wheel exists:
  `_core.Game.new("b_red",1,"100000").state_hash()` against a Rust `Game::new_run` plus `canon::digest(snapshot)`.

## Flag (not resolved here)

`requirements.txt:9` pins jackdaw 42404f6, which is pure Python, and `balatro_rl/.balatro` has no `_core`. But
`scripts/compat_env.py:3` says "Pinned to the official 0.2.3 wheel". Which jackdaw build the training venv actually
runs (the 0.2.3 wheel or `0.2.3+scoreapi.597d581`) cannot be told from this worktree. The plan thread should settle it,
because it fixes which crate revision the native crate must match bit for bit.
