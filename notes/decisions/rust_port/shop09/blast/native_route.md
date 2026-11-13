# shop09 obs v2: blast radius on the native training route

Scope: `native/crates/balatro_native/src/*`, its tests and data, `scripts/native_env.py`, `scripts/native_vec_env.py`
and the trainer's native construction. Plan: `notes/decisions/shop09_plan.md` sections 2-5; facts:
`rust_port/shop09/facts/step1_facts.md`. Method: static reading and grep only at 79fe2c2 on Linux. Nothing was built
or run. Line numbers are at 79fe2c2. "Derived" means I worked it out from the code and did not test it. "Unverified"
means I did not read it to the end.

Vendored paths are shortened: `jd-env/` = `native/third_party/jackdaw/crates/jackdaw-env/src/`, `jd-core/` =
`.../jackdaw-core/src/`. The vendored engine is not edited. Every base-encoder leak gets a post-encoder scatter in our
crate.

## 0. Summary of where v2 goes

| Item | Insertion point | Kind |
|---|---|---|
| `obs_version` flag | `EnvConfig` (`native.rs:19-37`) plus constructors (section 4) | config |
| S9 reseed | `NativeEnv::reset`, between `self.base.reset(seed)?` (`native.rs:146`) and `self.enumerate(false)?` (`:147`) | reset |
| Gates F and J, fail-closed raise, Stone suppression | top of `NativeEnv::augment` (`native.rs:233-236`), computed once from the live `game` | per observation |
| Base-obs scatter (L3, L4, L5, L6, column 13) | `NativeEnv::augment`, right after `hide_in_base_obs` (`native.rs:237-240`), on the whole `BaseObs` clone | per observation |
| hand_summary (tallies, gaps, score fields) | `honest::hand_summary` (`honest.rs:124-201`), a v2 variant | per observation |
| menus (J: scores off, `menu_hidden` kept) | `menus::compute_honest_menus` (`menus.rs:22-66`), a v2 variant | per observation |
| Discard menu (L1 key sort, seed, gates, Stone keys) | `discard::compute_discard_menu_with` (`discard.rs:270-363`), a v2 variant | per observation |
| Candidate combos and keep sets (L5) | new v2 functions next to `combos::structural_combos` (`combos.rs:58-139`) and `discard::keep_sets` (`discard.rs:165-229`) | helpers |
| Shop/pack CARD rows (L5, L6) | post-scatter in `NativeEnv::augment_shop` (`native.rs:273-284`) after `shop::shop_actions`, or a v2 flag inside `shop::encode_playing_card` (`shop.rs:340-406`) | per observation |

Every path (reset, step, dead end, terminal, `inject_snapshot`) ends in `augment()` and then `augment_shop()`. These
two functions are the only places that need the per-observation work. The table and mask need only S9.

## 1. How a native observation is assembled, and where the scatter fits

Order on `reset` (`native.rs:143-163`):
1. `ws.obs_compat.new_episode()` (`:145`).
2. `base.reset(seed)` (`:146`, `env.rs:200-222`): reseed on a seeded reset, `engine::new_run`, vanilla mask,
   `StateSummary`.
3. `enumerate(false)` (`:147`, `:131-140`): `table::enumerate(game, mask, phase, &mut np_rng, actions)`, the only
   consumer of the table RNG.
4. `base.encode(&mut obs)` (`:149`, `env.rs:259-263`, then `encode_base` `env.rs:72-85`): `Encoder::encode(&game.gs)`
   (`jd-env/observation.rs:335-375`), padded and truncated to `MAX_COUNTS`.
5. `ObsCompat::apply(&mut obs.global, game, None, None)` (`:150`, `obscompat.rs:249-307`).
6. `ws.run.reset`, `last_base = obs` (`:153-154`), score-check reset, memo reset (`:156-157`).
7. `augment()` (`:158`), then `augment_shop` (`:161`).

Order on `step(a)` (`native.rs:166-205`): `pending_check` reads `ws.scored` and runs before the step (`:168`). Then
`memo.before_step` (`:169-171`). Then either a dead end (`:173-176`: no engine step, `last_base` unchanged) or
`base.step` → `enumerate` → `encode` → `apply` → `last_base = obs` (`:181-188`) → `run.after_step` (`:189`). After
that, `record_check` or the score counters (`:193-197`), then `augment()` (`:198`) and `augment_shop` (`:200`).

Order on `inject_snapshot` (`native.rs:216-230`): `replace_state` on a clone, then `base.set_game` (`env.rs:283-287`),
`enumerate(false)` (draws the RNG, no reseed), `encode`, `apply(None, None)`, `last_base = obs`, then `augment()` and
`augment_shop`.

`augment()` (`native.rs:233-269`), in order:
- `hide_in_base_obs(&mut glob, game)` on a copy of `last_base.global` (`:237-240`; `obscompat.rs:412-428`).
- `bounds::score_bounds(game, phase)` (`:241`).
- `ws.scored = ...` from the bounds (`:242-245`). This is the one cross-step write, H7's "normal post-step update".
- `honest::hand_summary` (`:246-247`).
- `menus::compute_honest_menus` (`:248-249`).
- `discard::compute_discard_menu` when `cfg.discard_menu` (`:250-266`); sets `self.dseed`.
- `self.bounds = bounds` (`:267`).

**Where the scatter fits.** Put it inside `augment()`, on the cloned `base` (all entity arrays, not just `global`),
after `hide_in_base_obs` (`:240`) and before `score_bounds` (`:241`). Reasons:
- `augment()` is reached by reset, step, dead end and inject alike, so one insertion covers all of them, including the
  terminal observation (computed before any autoreset, `vector.rs:101-103`).
- `last_base` stays the v1 ObsCompat output. Nothing else reads `last_base` (grep: `native.rs:103,124,154,188,226,237`
  only), so the scatter is recomputed from the same input at every call and is idempotent.
- ObsCompat writes only columns 6-9, 13, 14, 18-21, 122-133, 226 and 234 (`obscompat.rs:345-380`, `:332`). It reads
  `BLIND_COLS` (18, 122-129) and `[211:223]` (`:262`, `:397-404`). None of these overlap the gated columns 159-210 and
  227-228, 230-231 (229 and 232 are kept or fixed separately). So doing the scatter after ObsCompat changes no ObsCompat state, and ObsCompat's carried `last_hand.cols`
  never sees v2 values.
- `hide_in_base_obs` takes only `&mut [f32; D_GLOBAL]` (`obscompat.rs:412`). The v2 scatter needs `&mut BaseObs`
  (hand_card, pack_card, global) plus `&Game`.

**Gate values** (compute once per `augment()` call):
- F: `game.gs.blind.as_ref().map(|b| b.key.map_or("", BlindId::key))` (the same expression as `bounds.rs:61-63`) is in
  {`bl_wheel`, `bl_house`, `bl_mark`, `bl_fish`}. All four keys exist (`jd-data/src/generated.rs:10804,10830,10869,11064`).
  Read the live key, never ObsCompat's `rec.blind_cols` or `last_hand` (`obscompat.rs:178,261-265`). Those keep the
  boss's blind columns into RoundEval (`:288-296`) while the live key is already "" (facts A).
- J: `game.gs.areas.jokers().iter().any(|c| c.facing == Facing::Back)`.
- Fail closed: any `game.gs.areas.hand()` card with `facing == Back` while F is off returns
  `Err(ObsError::Unsupported(..diagnostics..))`. That surfaces as `UnsupportedError` in Python (`py.rs:33-42`). In the
  vector, all envs are stepped and the lowest index raises (`vector.rs:10-11`, `py_vec.rs` `first_err`), and
  `crash_capture` records it (`native_vec_env.py:160`). Read hand cards only (facts addendum: deck and discard cards
  are stored `front`). Ignore joker facing (Acorn).
- Stone suppression: a Stone (`c.center` is `m_stone`, `Card::is_stone`, `jd-core/card.rs:803-805`) in
  `areas.hand()` or `areas.deck()`, and a board joker key in {`j_vampire`, `j_midas_mask`}. Joker keys are read as
  `bounds.rs:144` reads them. The key strings exist: `jd-data/src/generated.rs:2475` (`j_vampire`), `:2726`
  (`j_midas_mask`), `:8923` (`m_stone`).

## 2. Native card rows: where rank, suit, nominal, face, times_played and column 13 come from

**hand_card and pack_card rows.** These come from the vendored `encode_playing_cards` (`jd-env/observation.rs:863-891`):
- column 0 `base.id()/14` (`:876`), column 1 suit (`:877`), column 2 rank chips (`:878`), column 8 face by id 11-13
  (`:883`). All read the Stone's hidden base (L5).
- column 11 `log(base.times_played)` (`:887`, L6).
- column 13 `scoring[i]` from `Analyzer::analyze` (`:889`). Hand: `:356`. Pack: a separate analysis `:369-372`.
- Face-down cards get only columns 7 and 12 (`:867-873`).

Column 13 and Stones (derived from `jd-env/observation/analysis.rs:120-245`, `jd-core/card.rs:247-257,928-932`):
- Stones have id 0 and flush bits 0. They never join a rank, straight or flush group.
- High Card picks the first maximum of `get_nominal(false)` = `base.nominal + suit_nominal*(-1000 for Stone) + ... +
  1e-6*(1 - sort_id/1603301)`.
- A Stone's value is at most about 1.4. A non-Stone's is at least about 2.0. So in a face-up area that mixes Stones and
  non-Stones, v1 column 13 does not depend on any Stone base.
- In a face-up area of Stones only, the marked card is chosen by hidden base nominal, suit and **sort_id**. This is
  the only reachable column-13 leak.
- v2 rule ("first visible Stone carries the High Card marker") needs a recompute only when every face-up card in the
  area is a Stone. In every other area v2 = v1 by construction (H3).
- The analysis runs over the **whole** area, more than 8 hand cards included, before truncation (`env.rs:76-84`).

**The analyzer is not callable from our crate.** `observation.rs:24` declares `mod analysis;` (private), and
`Analyzer` and `analyze_draws` are `pub(crate)`. Our crate cannot call them. Every v2 recompute (column 13, proximity,
outs) is a re-implementation and must match the vendored f64 → f32 arithmetic where v2 = v1. Recommendation: recompute
only when a Stone is present in the relevant area, and leave the encoder's value untouched otherwise. Then H3 holds by
construction outside Stone states, and the re-implementation is tested only on Stone fixtures.

**Shop CARD rows** (`shop_actions` columns 43-57). These come from `shop::encode_playing_card` (`shop.rs:340-406`),
which reads the JSON snapshot (`shop::shop_actions` → `game.snapshot()`, `shop.rs:781-787`). Columns:
- column 0 id (`:392`), column 1 suit (`:393`), column 2 rank chips (`:394`), column 8 face (`:400`): L5.
- column 11 `times_played` from `base.times_played` (`:352`, `:404`): L6.
- column 3 enhancement, where Stone is 6/8 = 0.75 (`:379`, `:395`).
- Columns 13 and 14 are never written (only 0-12 are set). Shop rows have no scoring column, so they need no
  column-13 work.

Rows reached: BUY on `shop_jokers` (playing cards sold in the shop) and PICK on `pack_cards` (`shop.rs:68-78`,
`:759-761`). A post-scatter in `augment_shop` can find the Stone rows by `row[CARD0+3] == 0.75` (CARD0 = 43,
`shop.rs:57`). This leaves `describe` and `S_fixtures.rs` untouched. Passing a flag into `describe(snap, phase, table,
cap, swaps)` instead changes the signature used by `S_fixtures.rs`, so it is a compile error, not a silent change.

**Trap: column 11 is not `times_played` in every entity.** Joker rows' column 11 is `x_mult`
(`jd-env/observation.rs:957`, `shop.rs:456`). Zero column 11 only in playing-card rows: hand_card, pack_card and
shop CARD columns 43-57.

## 3. The native table RNG

- **State.** `BaseEnv.np_rng: NpRng` (`env.rs:122-123`). Its only consumer is `table::enumerate` (`native.rs:136-137`,
  `table.rs:123-209`). Draws come from `subsample` (`table.rs:75-80`) in card actions (`:110-116`, `:181`, `:192`)
  and in the whole-table cap (`:209`). The discard menu uses its own `NpRng::default_rng(crc)` (`discard.rs:328-329`).
- **Construction.** `py.rs:167-171` `make_base`: `rng_seed` Some → `default_rng(s)`, None → OS entropy
  (`env.rs:144-146`).
- **Reset.** `env.rs:200-207`. A seeded reset sets `np_rng = default_rng(seed)` and the game seed to `str(seed)`. An
  unseeded reset keeps the RNG running and plays `"{prefix}_{episode_count}"`.
- **Vector.** `native_vec_env.py:146-151`: `reset()` passes `self._seeds` (SB3 `VecEnv.seed(s)` sets `[s + i]`;
  SB3 2.9.0 `base_vec_env.py:303-309`, read in `~/.cache/jdvenvs/py-rust023-local`, not the Mac venv), then
  `_reset_seeds()`, so later resets are unseeded. The autoreset is `env.reset(None)` (`vector.rs:102`).
- **Trainer.** It builds `NativeVecEnv(...)` with **no `rng_seeds`** (`train_ppo_baseline.py:502-505`), so each env's
  RNG starts from OS entropy. `MaskablePPO(seed=args.seed)` (`:576`) calls `set_random_seed`, which calls
  `env.seed(seed)` (SB3 `base_class.py:559-572`). So each env's first reset is seeded: RNG `default_rng(seed+i)`, game
  seed `str(seed+i)`. Every later game uses the running RNG. Unverified on the Mac venv: same SB3 2.9.0 expected.
- **S9 insertion.** At `native.rs:146-147`, under v2: `self.base.np_rng = NpRng::default_rng(S9_CONST)` after
  `base.reset(seed)` and before `enumerate`. This covers seeded, unseeded and vector autoresets, and leaves
  `BaseEnv`/`NativeBase` (`py.rs:185-193`) as v1. The game seed logic (`env.rs:204-207`) is unchanged.
  `S9_CONST` must equal the Python route's constant (H6). The constructor `rng_seed` and OS entropy no longer matter
  under v2.
- **inject_snapshot** draws the table from the running RNG (`native.rs:222`). For H2, both routes need the same RNG
  state before the injection: `set_np_rng_state` (`py.rs:390-392`, `py_vec.rs` per index) and the Python `_np_rng`.
  `inject_steps.py` compares both (`ws_py`/`ws_nat`, `:301-318`).

## 4. Config flow and where `obs_version` goes

| Layer | Today | Change |
|---|---|---|
| `EnvConfig` | `native.rs:19-37`, constructors `run07/run10/shop03` `:40-61` (`..` spread) | add `obs_version` (enum, default V1 in `run07`) |
| `NativeEnv::new/with_base` | `native.rs:113-129` | none (reads `cfg`) |
| PyO3 `NativeEnv` | signature `py.rs:274`, literal `py.rs:291-301` | add kwarg `obs_version="v1"` **last** (positional callers: `native_env.py:74-75`); reject unknown strings |
| PyO3 `NativeVecEnv` | signature `py_vec.rs:84`, literal `py_vec.rs:113` (no `..`, so a new field is a compile error until it is added) | add kwarg last |
| `native_env.NativeEnv` | `native_env.py:63-65`, call `:74-75` | add `obs_version`, store it on `self` |
| `native_env.make_native_env` | `native_env.py:108-112` (also drops `discard_draws`, `rng_seed`) | forward `obs_version` |
| `native_vec_env.NativeVecEnv` | `:115-118`, Rust call `:122-124`, **`NativeEnvSlot` kwargs `:125-127`** | forward to both. `NativeEnvSlot.__init__` builds a throwaway `bn.NativeEnv` (`:106-108`, then `native_env.py:74`) whose spaces and attributes `get_attr` returns |
| `make_native_vec_env` | `:236-243` (no `shop_swaps`, no `discard_draws`; unused by the trainer) | forward, or mark stale |
| Trainer | `NativeVecEnv(...)` at `train_ppo_baseline.py:502-505`; parser `:304-330`; `check_args` `:335-350` | add `--obs-version` and pass it. `vars(args)` puts it in the manifest automatically (`:450`). Unverified: the `--resume` path's seeding (`:535-559` not read for seeding) |
| Other native builders | `crash_hunt.py:84`; `notes/.../record_steps.py:183-184`; `inject_steps.py:260,1290`; `g2_shop.py:42`; `bench_native.py:33` | default v1. `inject_steps.py` needs the flag on both routes for H2 |

Manifest and provenance today:
- `run_manifest` (`train_ppo_baseline.py:436-466`) records `args`, `git_commit`, `scripts_dirty` and `engine` =
  `native_provenance` (`:420-433`: `module_sha256` of `_native.so`, `repo_commit`, `native_tree`
  (`git rev-parse HEAD:native`), `native_dirty`, `jackdaw_source_commit`).
- Layer configs are recorded with module sha256s (`:523-534`).
- The extension exposes version constants: `JACKDAW_SHA`, `BELL_GUARD_VERSION`, `SWAP_RULE_VERSION` (`py.rs:433-441`;
  `table.rs:213,276`). `balatro_native/__init__.py:7-17` re-exports some of them.

Recommendation: add an `OBS_V2_VERSION` (or digest) constant beside them, re-export it, and record `obs_version` plus
that constant in `native_provenance`. Today nothing records an obs version, so every existing manifest means v1 by
absence (plan 5: "missing never normalises to v2").

Do not put v2 state into `WrapperState` (`state.rs:42-54`, serde). `wrapper_state_json` is compared field by field by
`inject_steps.py` (`ws_nat`, `:312-318`) and by the recorder format. A new serialized field changes v1's JSON. The
gates are stateless, so nothing needs to be stored.

## 5. Tests and data that pin v1, and the parity fixtures

**Rust tests with in-repo data** (they run anywhere):
- `c_combos.rs` + `data/c_combos.json` (`structural_combos`, 5,200 hands, Python generator `data/gen_c_combos.py`).
- `D_discard.rs::keep_sets_python_vectors` (`:347-379`) + `data/d_keep_sets.json` (written by
  `tests/test_native_D_keep_sets.py`).
- `E_inject.rs` + `data/E_inject.json` (table and mask, `test_native_E_inject.py`).
- `c_injected.rs` + `data/c_injected.json` (score_bounds variants; also needs `NOBS_FX_DIR`).
- `nprng_vectors.rs`, `W2_pyint.rs`, `base_g0.rs`.
- Unit tests in `discard.rs:365-411` (seed vector crc 2714800363), `combos.rs:141-166` and `obscompat.rs:679-780`.
- No pinned data file contains `m_stone` (grep count 0 in `c_injected.json` and `E_inject.json`). These files pin
  only non-Stone v1 behaviour.

**Rust tests that need recorder fixtures** (`$NOBS_FX_DIR`, Mac `~/jru/native_obs/data/fx1`; `$NOBS_FX_DIR_S` for S):
`base_fixtures.rs`, `b_fixtures.rs`, `c_fixtures.rs`, `c_injected.rs`, `D_discard.rs` (G1-D), `E_fixtures.rs`,
`O_fixtures.rs`, `S_fixtures.rs`. **Each has a SKIP path and passes without the files.** The header says so in
`base_fixtures`, `b_fixtures` and `E_fixtures`. Grep finds a `SKIP` string in `c_fixtures`, `c_injected`, `D_discard`,
`O_fixtures` and `S_fixtures`. I did not read those skip paths. All of them call the piece functions directly
(`hand_summary`, `score_bounds`, `compute_discard_menu`, `enumerate`, `ObsCompat::apply`, `describe`), never
`NativeEnv` with an `EnvConfig`. So they pin the v1 functions, not the v1 wiring in `augment()`/`reset()`.

**`F_vector.rs`** builds `NativeEnv` from `EnvConfig::run07/run10` with `..cfg.clone()` (`:14-18`, `:80`, `:98`). It
compares the vector against single envs of the same build, so a v1 regression in `NativeEnv` passes it.

**Python parity tests** (Mac; they skip without `balatro_native`):
- `test_shop08_parity.py:52-120`: lockstep natural play from `reset(seed=deal)` on deals 797500-797502. It compares
  tables, masks, `shop_actions`, state hashes and rewards, but **not** the other obs keys. Lockstep works because both
  routes reseed `default_rng(deal)` on a seeded reset.
- `test_shop08_a5.py:7-12,277`: lockstep, then a snapshot edited with `debug_add` and JSON, injected into both
  (`_inject_py` = `inject_steps.py` `py_refresh`, native `inject_snapshot`). The tables match because the RNGs are in
  lockstep.
- `test_shop05_bell_guard.py:169` and `test_spectral_layer.py:548-570`: inject.
- `test_native_E_live.py`: live lockstep with RNG state compared (`:57`).
- `test_native_F.py`: G4-native and G4-python.
- `test_native_spaces.py`: spaces equal.
- `notes/decisions/rust_port/native_obs/build/inject_steps.py` (G9): **the only harness that compares every obs key**
  (dtype, shape, bytes), table, mask, reward, info, wrapper state, ObsCompat, `_scored` and `state_hash` after natural
  steps and injections, on both routes (`:1-30`).

- `tests/test_native_O_ref.py`: pins the obscompat.rs constants. As a script it records run07 Python play with
  dead-end probes, D6 reroll edits and **synthetic face-down hand cards** (`replace_state` in hand play of even
  games, `:15`, `:179-195`: all of the hand, the first card or the last card set to `facing = "back"`). `O_fixtures.rs`
  replays those records.

**Can the existing fixtures serve v2 H2? Mostly no.**
- The fx1 natural records hold no face-down hand card (`b_fixtures.rs` header).
- Every face-down case is a synthetic flip under a blind that is not gated:
  - `gen_c_injected.py:83-100` `fd*` variants: plain, Tooth, Bell, Misprint and others, never a gate-F key;
  - `test_native_O_ref.py:179-195`;
  - the two derived `b_fixtures` cases;
  - `test_rs_honest_facedown.py` (pack openings and game overs with flipped positions 0 and 3).
- A back-facing hand card with gate F off is exactly what the v2 fail-closed rule raises on. Under v2 these fixtures
  become expected-raise cases, or they need a gated boss key. Unverified: the blind of each `test_native_O_ref` and
  `test_rs_honest_facedown` record.
- No pinned data holds a Stone, an Acorn-flipped joker or a gate-F boss.
- So the gate F, gate J, Stone, Vampire/Midas and L6 duplicate fixtures for H1/H2 must be built new. The step-1 route
  works: `step1_facts.py` uses `force_boss`, `debug_add` and `debug_set`, then a snapshot edit, then
  `inject_snapshot` on both routes.
- This also argues for raising inside `augment()` (`NativeEnv`): the piece-level v1 tests call `hand_summary`,
  `score_bounds` and others directly, so they never hit the raise and stay valid for v1.

For H2: run `inject_steps.py` with `obs_version="v2"` on both `make_env` and `make_native_env`, with injected cases
for each gate and leak trigger (step1 facts B and C states as snapshots). Set the same RNG state before each
injection. This is the natural H2 harness. It also needs the per-observation fail-closed error to be comparable
across routes (exception type and message).

## 6. Native `keep_sets` and `structural_combos`

- `combos::structural_combos(&[CardKey])` (`combos.rs:58-139`) is used by `score_bounds` (`bounds.rs:319`) on the
  board hand and by `best_low` (`discard.rs:236`) on each discard trial board. It is pinned to Python by
  `c_combos.json`.
- `discard::keep_sets(&[CardKey], best)` (`discard.rs:165-229`) is pinned to Python by `d_keep_sets.json`. The
  oversized padding is at `:217-223`. The "top" order is the stable `-nominal` sort (`:150-155`, `:208-209`).
- `CardKey` (`types.rs:135-146`) holds `sort_id`, `rank_id`, `suit`, `nominal` and `face_down`, and has no Stone
  flag. It is built by `combos::try_card_key` (`combos.rs:29-42`), which reads the Stone's hidden base.
- Struct literals of `CardKey` in `c_combos.rs:18-24`, `D_discard.rs:355-363`, `combos.rs:151` and `discard.rs:375`
  mean that adding a field breaks compilation, not behaviour. Recommendation: a separate public key type and v2
  functions (`structural_combos_v2`, `keep_sets_v2`), with the v1 functions and their vectors left untouched.
- Index mapping: `score_bounds` maps board indices back to visible hand indices (`bounds.rs:305-310`, `:335`). The v2
  candidates must still be in visible-index space. The board hand is the hand without face-down cards (`bounds.rs:139-143`).

## 7. Hidden traps the plan does not name (or names only in passing)

1. **Aura reads face-down hand cards' editions. This is a plan decision, not a build detail.**
   - Table: `table.rs:194-199` adds one Aura entry per editionless hand card, face-down cards included.
   - Consumable row column 3 (usable): `jd-env/observation.rs:1010-1014` uses `hand.iter().any(edition.is_none())`,
     face-down cards included.
   - Mask: `jd-env/mask.rs:265,323,420` call jackdaw-core `Game::consumable_usable` (`jd-core/legal.rs:269-286`). It
     tries hand selections through `usable_with` (`:250-255`), which calls `can_use_consumeable_with`. I did not read
     that function. The two mirrors of the rule do check the highlighted card's edition (`jd-env/observation.rs:1074-1076`,
     `shop.rs:591-592`), so the mask probably depends on it too. Unverified.
   - Under gate F with Aura held: swap a face-down-dealt card for an undrawn card with a different edition. The table's
     length and entries change, the consumable row may change, and the mask probably changes.
   - This **conflicts with H1** (table and mask bit-identical under the L3 swap) and with "mask semantics unchanged" in
     plan section 2.
   - Classify first: is a face-down card's edition visible in the real game?
     - If it is visible, this is public and H1's L3 swap must hold editions fixed.
     - If it is not, this is a leak outside L1-L6. Fixing it touches the table and the mask, which the plan keeps
       outside v2. The owner or the advisor decides before the freeze.
   - The `shop.rs:591-592` read (`default_use_targets` → `can_use`) is reachable only in shop phases (`shop.rs:782-786`).
     There the hand is face up (F is off after RoundEval, facts A), so it does not leak.
2. **`get_nominal` carries `sort_id` and `suit_nominal_original`** (`jd-core/card.rs:247-257,928-932`). It decides the
   High Card marker (column 13) among face-up Stones-only areas: hand and pack (a Standard pack of Stones). See
   section 2. Mixed areas are safe (derived).
3. **`analyze_draws` counts Stones by base suit and rank** (`analysis.rs:285-296`: "Stone cards included"). This
   feeds proximity `[227:229]` and the outs targets: `best_flush_suit` and `straight_gap_ranks` (`observation.rs:812-833`).
   The outs numerators read deck Stones' bases (`:820-830`). L5 recompute is needed whenever a face-up Stone is in
   hand or a Stone is in the deck. The denominator `deck.len()` keeps Stones.
4. **The discard seed reads Stone rank and suit** (`discard.rs:115-137`, `hand_key` → `try_card_key`). The ability
   name `c.name()` is public.
5. **The discard trial boards draw by pile position** (`discard.rs:313`, `:350-353`: `rng.choice(deck.len(), k)`
   indexes the real pile order) and score with `structural_combos` on hidden Stone ranks (`:236`). v2 must sort the
   pile by the public key before `choice`, and use v2 candidates on the trial board. The `sort_id`s of the chosen
   representatives stay private board handles (`bounds.rs:249-268` pool by sort_id).
6. **The score check depends on `bounds`.** `ws.scored` (`native.rs:242-245`) drives `pending_check`/`record_check` →
   `info["score/*"]` (`obscompat.rs:631-670`). If v2 sets bounds to None under J or Stone suppression, `score/*` info
   changes. If v2 keeps the v1 bounds internally and zeroes only the obs channels, `info["score/last"]` still carries
   previews computed with the hidden joker order. That is not observation, but the build must choose and document it
   (H7 names the `_scored` cache as "the v2 cache").
7. **`honest::hand_summary` writes the gaps `[26:28]` only when `bounds` is Some** (`honest.rs:131-170`).
   `compute_honest_menus` returns before `menu_hidden` when bounds is None (`menus.rs:30-42`). Gate J needs both
   restructured, in the native mirror of the plan's Python note.
8. **`hand_summary` deck tallies run in every phase, and `honest.rs` reads Stone bases** (`rank_suit`, `honest.rs:79-83`, used by `deck_features` `:93` and `draw_gaps` `:111`; gaps `[26:28]` at `:167-169`). The tallies (`honest.rs:130`, `deck_features` `:88-103`) are written in every phase, including
   game_over. At a loss under F the terminal observation needs them zeroed (facts A: the key is kept).
9. **Histogram `[159:211]`** sets bits for every discard-pile card with a base (`observation.rs:760-768`), face-down
   discards and Stones included. Under F, zero all of it. Outside F, recompute without Stones; a simple clear of the
   Stone's bit is wrong when a non-Stone of the same suit and rank is also in the pile.
10. **`ObsCompat` remembers blind columns** (`obscompat.rs:261-265`, `:288-296`). Never read gate F from `global[122:130]`.
11. **Throwaway env in `NativeEnvSlot`** (`native_vec_env.py:106-108`). Forward `obs_version` there too, or the slot's
    attributes say v1 under a v2 vector.
12. **`py_vec.rs:113` struct literal**: a compile error until it is updated (safe). `EnvConfig` derives `PartialEq`
    (`native.rs:19`): no other consumer found.
13. **Encoder state across steps**: `Encoder` (`env.rs:110`) keeps a `LogMemo`, a value cache keyed by the input's
    bits (`observation.rs:478-525`, tested by `a_reused_encoder_matches_a_fresh_one`, `:1304`), and the analyzer's
    `scoring` buffer, overwritten by the pack analysis (`:369-372`) and fully rewritten on each `encode`. Checked:
    neither can leave a gate stale. The other cross-step state is `last_base` (v1 input, section 1), `ws.scored`,
    `ws.memo` (`DiscardsLeftMemo`, public `discards_left`, `discard.rs:41-64`), `ObsCompat`, `RunWrapperState`,
    `over_cap`, `bounds` and `dseed`. None of them holds a gated value if the gates are computed fresh in `augment()`.
14. **Dead end** (`native.rs:173-176`): no engine step and no new `last_base`. `augment()` runs again on the same game
    and gives the same v2 output (idempotent if stateless).
15. **Shop layers read the snapshot, not the obs**: `spectral_layer.py:244,261` (pack kind), `shop_search_rule.py:158`
    (reroll price), `shop_swap_rule.py:383` (joker sort_ids for undo counting, which affects the mask filter only, in
    shop phases with face-up jokers). None of these is an obs channel. Listed for completeness.
16. **`bounds.rs` dict route** deletes face-down hand cards from the board (`bounds.rs:239-271`). Previews under F use
    face-up cards only and are public. Jokers that count the full deck see a board without the face-down cards. That
    is an inaccuracy, not a leak, and it is unchanged.

## 8. The one fact v1 safety depends on

**With `obs_version = v1`, `NativeEnv::reset`, `step`, `inject_snapshot`, `augment` and `augment_shop` run exactly the
v1 code path. The table RNG gets no extra reseed or draw, and every obs key, table, mask, reward, info and
`wrapper_state_json` is byte-identical to the pre-change build.**

No existing test proves this:
- The fixture tests call the piece functions directly and print SKIPPED without `$NOBS_FX_DIR`.
- `F_vector` compares the new build with itself.
- `test_shop08_parity` skips most obs keys.

How a later run proves it (Mac):
1. **Old against new at v1.** Build the pre-change `.so` (79fe2c2) and the v2 `.so` into two venvs. Run a recorder
   that drives `NativeVecEnv(n=8, rng_seeds fixed, shop_actions, discard_menu, actions=640)` (and `shop_swaps`) through
   seeded resets, unseeded autoresets and dead ends, with a fixed action script or a shop04c greedy policy. Hash every
   obs key, table, mask, `np_rng_state`, reward and info per step, and compare the hash streams (nonzero record counts
   printed). Include `inject_snapshot` cases from `inject_steps.py --cases all`.
2. **Native against Python at v1.** Rerun `inject_steps.py` (G9: natural + all cases) and `test_native_F.py`
   (G4-python), `test_native_E_live.py` and `test_shop08_parity.py`/`test_shop08_a5.py`. These compare against the
   unchanged Python stack.
3. **Fixture tests with the files present.** Run the in-repo vector tests and the `$NOBS_FX_DIR` tests, with nonzero
   record counts, to confirm the v1 piece functions are untouched.
