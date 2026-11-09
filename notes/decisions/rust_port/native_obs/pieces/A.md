# Piece A: crate skeleton, base layer, shared interfaces

10 Nov 2026, Opus 5.5 sub-agent, branch `worktree-agent-a6af3449b55e4fffc` (from `rust-native-obs` af6da06). Plan:
`../plan.md` section 4. Spec: `../scratch/wrappers.md` sections 1, 2.1, 3.2, 5.1-5.3, 7.

## Result in one paragraph

The `balatro_native` crate builds on the Mac against jackdaw cb107f4 and reproduces the base layer exactly on
every recorded point: **G0** 20/20 seeds (plus 3 unseeded-style seeds) equal `_core.Game.new(...).state_hash()`;
**A-fixture** 3,688 records, 0 differences in `hand_card`, `joker`, `consumable`, `shop_item`, `pack_card`,
`entity_counts` and in every non-excluded `global` column; **A-replay** 100 games (3,588 steps) replayed from their
reset seeds, 0 failures (state hash, term/trunc, `not_ported`, episode and step counters, episode stats, Cerulean
Bell card, unseeded seed strings `NOBS_<n>`); **nprng** 15 seeds x 18 `choice` calls, raw draws, state round trip,
crc32, all equal to numpy 2.5.4. One finding needs a decision: **mimalloc in both modules crashes a process that
uses both engines** (section 6); the default build therefore uses the system allocator.

## 1. What was built

| Path | What |
|---|---|
| `native/Cargo.toml`, `rust-toolchain.toml`, `Cargo.lock` | workspace (member `crates/balatro_native`, `exclude = ["third_party"]`), Rust 1.98.1, jackdaw's release profile (fat LTO, codegen-units 1, panic unwind, line-tables debug), `[profile.dev.package."*"] opt-level = 3`. Lock seeded from jackdaw's lock (serde_json 1.0.154, sha2, pyo3 0.30.1, mimalloc 0.1.52) |
| `native/fetch_jackdaw.sh SOURCE` | clones a checkout or `.bundle` into `native/third_party/jackdaw` (git-ignored), checks out cb107f4d17a10c8e098233678f9c6dae4c020a44, refuses any other sha or a dirty copy |
| `native/pyproject.toml`, `native/python/balatro_native/__init__.py` | maturin mixed project: extension `balatro_native._native` (abi3-py312, feature `python`), helpers `shapes`, `as_arrays`, `as_info` |
| `native/crates/balatro_native/src/` | modules below |
| `native/tools/gen_nprng_vectors.py`, `gen_g0.py` | reference data generators (numpy 2.5.4 / the patched wheel); outputs in `tests/data/` |
| `scripts/native_env.py` | `make_native_env(...)`, `NativeEnv(gymnasium.Env)` with the Python stack's exact spaces; `STUB_PIECES` lists the unfinished pieces |
| `tests/test_native_base.py`, `tests/test_native_spaces.py` | Python-side tests (11) |

Modules (one file per owner; shared types only in files piece A owns):

| File | Owner | Status |
|---|---|---|
| `types.rs` | A | shared types: `TableEntry`, `ObsError`, `InfoValue`/`Info`, `CardKey`, `View`, `Score`, `BoundEntry`, `Bounds`, constants |
| `nprng.rs` | A | complete: `SeedSequence`, `NpRng` (PCG64, buffered u32, Lemire 32/64, `choice` Floyd + shuffle and the tail shuffle for n > 10,000), `NpRngState` get/set, `crc32` |
| `pyint.rs` | A | complete (amendment 5): `py_int_from_f64`, `py_int_from_f64_i128`, `py_truediv_int`, `py_truediv_i128` |
| `engine.rs` | A | complete: `new_run`, `state_hash`, `snapshot_text`, `from_snapshot_text`, `engine_action` (+ JSON round trip), `step_live` (transactional), `replace_state` (amendment 4, copy of jackdaw-py's, MIT) |
| `env.rs` | A | complete: `BaseEnv` (BalatroEnvironment + CompatGymEnv base), `BaseObs`, `encode_base` (`_build_obs`), `num_info`, `prefix_mask` |
| `state.rs` | A | `WrapperState`, `BaseCounters`, `state_json` (amendment 3e) |
| `native.rs` | A | `NativeEnv`: the stack in Python's call order, calling the stubs |
| `fixtures.rs` | A | recorder file reader (`FxReader`, `FxRecord` accessors, `fixture_files`) |
| `py.rs` | A | PyO3 classes `NativeBase`, `NativeEnv`, exceptions |
| `table.rs` | E | stub: `enumerate` returns `Err(Unsupported)`, `wrapper_mask` returns the prefix mask |
| `obscompat.rs` | O | stub: pass-through, reward 0, no info keys |
| `honest.rs` | B | stub: zeros |
| `combos.rs`, `bounds.rs`, `menus.rs` | C | stubs: `todo!()` for the Scorer and combos, `score_bounds` → `Ok(None)`, menus zeros |
| `discard.rs` | D | `DiscardsLeftMemo` done (small); `compute_discard_menu` stub: zeros |

## 2. Interfaces for B, C, D, E, O (frozen; ask the coordinator to change a shared type)

Shared types (`types.rs`):

```rust
pub struct TableEntry { pub action_type: u8, pub entity: Option<u32>, pub cards: Option<Vec<u32>> }
impl TableEntry { fn to_factored(&self) -> Result<FactoredAction, ObsError>; fn type_name(&self) -> &'static str }
pub enum ObsError { Illegal(String), NotPorted(String), Value(String), Num(PyNumError), Unsupported(String), State(String) }
pub enum InfoValue { None, Bool(bool), Int(i128), Float(f64), Str(String), BoolArray(Vec<bool>), List(Vec<InfoValue>),
                     Tuple(Vec<InfoValue>), Map(Vec<(String, InfoValue)>) }
pub type Info = Vec<(String, InfoValue)>;            // insertion order; info_set(&mut Info, key, v)
pub struct CardKey { pub sort_id: u32, pub rank_id: u8, pub suit: u8 /* SUITS index */, pub nominal: u8, pub face_down: bool }
pub enum View { Honest, Discard }
pub struct Score { pub total: f64, pub chips: f64, pub mult: f64, pub hand_type: String }
pub struct BoundEntry { pub combo: Vec<u32> /* live hand indices */, pub low: i128, pub high: i128, pub low_type: String }
pub struct Bounds { pub need: i128, pub entries: Vec<BoundEntry> }
pub const MAX_COUNTS: [usize; 5] = [8, 5, 2, 10, 5]; ENTITY_KEYS; ENTITY_WIDTHS; D_GLOBAL = 235; N_HONEST = 61; SUITS
```

Piece signatures (each stub documents the Python it replaces, file:line):

```rust
// E  table.rs   (compat_env._enumerate_actions :263-325; RunWrapper.action_masks balatro_wrappers.py:214-230)
pub fn enumerate(game: &Game, mask: &ActionMask, phase: Phase, rng: &mut NpRng, max_actions: usize)
    -> Result<Vec<TableEntry>, ObsError>;
pub fn wrapper_mask(table: &[TableEntry], forced_card: Option<usize>, max_actions: usize) -> Vec<bool>;
// C  combos.rs  (rust_view.adapt :103-117; hand_combos.structural_combos :24-63)
pub fn card_key(card: &Card) -> CardKey;
pub fn structural_combos(hand: &[CardKey]) -> Vec<Vec<usize>>;
// C  bounds.rs  (honest_view.score_bounds :99-123; rust_score.Scorer :501-882)
impl Scorer { fn new(game: &Game, view: View, hand: Option<&[u32] /* sort ids, debug_set_hand */>) -> Result<Scorer, ObsError>;
              fn hand(&self) -> &[CardKey]; fn deterministic(&self) -> bool;
              fn low(&mut self, combo: &[usize]) -> Result<Score, ObsError>;
              fn bounds(&mut self, combo: &[usize]) -> Result<(Score, Score), ObsError>; }
pub fn score_bounds(game: &Game, phase: Phase) -> Result<Option<Bounds>, ObsError>;
// C  menus.rs   (honest_view.compute_honest_menus :148-164)
pub fn compute_honest_menus(table: &[TableEntry], bounds: Option<&Bounds>, game: &Game,
    low: &mut [f32], high: &mut [f32], hidden: &mut [f32]) -> Result<(), ObsError>;
// B  honest.rs  (honest_view.compute_honest_features :126-145, deck_features, draw_gaps)
pub fn hand_summary(game: &Game, phase: Phase, bounds: Option<&Bounds>, out: &mut [f32; 61]) -> Result<(), ObsError>;
// D  discard.rs (discard_menu.compute_discard_menu :89-, _state_seed :58, best_low :69, keep_sets; rust_view.DiscardsLeftMemo)
pub struct DiscardsLeftMemo { pub value: Option<i64> }   // reset, get(default), before_step(game, entry)
pub fn compute_discard_menu(game: &Game, phase: Phase, bounds: Option<&Bounds>, table: &[TableEntry], draws: usize,
    memo: &DiscardsLeftMemo, p: &mut [f32], ratio: &mut [f32]) -> Result<Option<u32> /* crc32 seed if drawn */, ObsError>;
// O  obscompat.rs (obs_compat.ObsCompat :167-277; honest_view.hide_in_base_obs :82-96; RunWrapper :232-305;
//                  HandSummaryWrapper._pending_check/_record_check hand_features.py:266-328)
pub struct ObsCompat { rec: Record, active, post_round, last_hand, prev, rr, rr_read }   // serde
impl ObsCompat { fn new_episode(&mut self);
                 fn apply(&mut self, glob: &mut [f32; 235], game: &Game, prev_state: Option<&StateSummary>,
                          action_type: Option<u8>) -> Result<(), ObsError>; }
pub fn hide_in_base_obs(glob: &mut [f32; 235], game: &Game);
pub struct RunWrapperState { blinds, max_ante, prev_phase, won, agent_steps, action_counts: Vec<(String, i64)> }
impl RunWrapperState { fn reset(&mut self, game: &Game); fn before_step(&mut self, entry: &TableEntry);
    fn after_step(&mut self, game: &Game, terminated: bool, truncated: bool, info: &mut Info) -> (f64, bool, bool);
    fn dead_end(&mut self, game: &Game, action: usize, table_len: usize, base: &BaseEnv) -> (f64, Info); }
pub struct ScoreCheck { checks, matches, mismatch_random, mismatch_view, mismatch_unexplained }
pub type Scored = Vec<(Vec<u32>, (i128, i128))>;
pub struct PendingCheck { pub predicted: (i128, i128), pub reasons: Vec<String> }
pub fn pending_check(scored: &Scored, table: &[TableEntry], action: usize, game: &Game) -> Option<PendingCheck>;
pub fn record_check(p: &PendingCheck, game: &Game, sc: &mut ScoreCheck, info: &mut Info) -> Result<(), ObsError>;
pub fn score_counters_info(sc: &ScoreCheck, info: &mut Info);
```

Base layer (piece A, used by all):

```rust
BaseEnv::new(seed_prefix, max_steps) / with_rng(seed_prefix, max_steps, NpRng)
  .reset(seed: Option<u128>) -> Result<(), ObsError>         // seeded: game "str(seed)", np_rng = default_rng(seed)
  .step(&TableEntry) -> Result<BaseStep { terminated, truncated, not_ported: Option<String> }, ObsError>
  .encode(&mut BaseObs) ; .game() -> &Game ; .mask() -> &ActionMask (vanilla, current state; forced_card)
  .table_inputs() -> (&Game, &ActionMask, &mut NpRng)        // what E's enumerate takes
  .step_info(&BaseStep, base_mask) -> Info                    // action_mask, not_ported, balatro/* at the end
  pub fields: seed_prefix, max_steps, episode_count, step_count, game_seed, np_rng, prev_state,
              ep_max_ante, ep_blinds, episode_won, episode_ante, last_action_type, not_ported_count
NativeEnv { cfg: EnvConfig, base: BaseEnv, ws: WrapperState, table, bounds, dseed }
  .reset(Option<u128>) -> (Obs, Info) ; .step(usize) -> StepOut ; .action_masks() ; .table_tuples()
```

RNG contract (amendment 3b): the table RNG is the one `NpRng` in `BaseEnv::np_rng`, passed `&mut` to
`table::enumerate`; the discard menu makes its own `NpRng::default_rng(u128::from(crc32(repr)))` per decision.

Python surface: `balatro_native.NativeBase(seed_prefix, max_steps, rng_seed=None)` with `reset(seed=None)`,
`step_entry(t, e=None, cards=None) -> (term, trunc, not_ported)`, `obs()`, `set_from_snapshot(json)`, `snapshot()`,
`state_hash()`, `phase`, `game_seed`, `episode_count`, `step_count`, `forced_card`, `np_rng_state` (get/set, `(state,
inc, has_uint32, uinteger)`). `balatro_native.NativeEnv(...)` adds `reset`, `step`, `action_masks`, `table_tuples`,
`wrapper_state_json`. `scripts/native_env.py` wraps `NativeEnv` as a `gymnasium.Env`.

## 3. Sol amendments (coordinator message, 10 Nov)

| # | Status |
|---|---|
| 1 transactional live step | done: `engine::step_live` calls `Game::step` (clone, apply, commit), as `_core.Game.step`. NotPorted → game unchanged, counters advance, truncated, `info["not_ported"]` = the engine message (`str(exc)`); Illegal → `ObsError::Illegal` / `IllegalActionError` before any counter moves. `vetoed` is unreachable (no LiveAdapter), so no key. The action also takes Python's tape-form JSON round trip. Test: `test_illegal_action_raises_and_changes_nothing` (PlayHand at blind select, both routes raise, hash and step count unchanged). A NotPorted step was not constructed: no recorded step hit one (unproven path, see 7) |
| 2 fresh arrays | done: every `reset`/`step`/`obs`/`action_masks` result is a new `bytearray` wrapped by `np.frombuffer`. Test `test_returned_arrays_are_fresh` |
| 3 frozen interfaces | done: section 2. (a) counters exposed; (b) RNG contract above; (c) Scorer/combos signatures in `bounds.rs`/`combos.rs`; (d) pre/post hooks in `obscompat.rs` and the call order in `native.rs`; (e) `WrapperState` + `state_json` |
| 4 replace_state | done: `engine::replace_state(&mut Game, &Value)`, a copy of jackdaw-py's method using the public `gs`/`rt`/`trace` |
| 5 Python int division | done: `pyint.rs`; 450 vectors from Python (`gen_g0.py`: big-int quotients, `int()` of floats) equal; subnormal quotients return `Err` (unreachable here) |
| 6 own venv, .so sha256 | done: `~/jru/native_obs/agents/A/venv`; tested `_native.abi3.so` sha256 `0ff5917047b200c41e8aa114f0b7406741e61300515d4f218566450917aa2836` (default features, system allocator) |

## 4. Build and test on the Mac

```bash
# from Linux: copy the worktree (note the wt/ subfolder, so --delete never touches venv/, target/, dist/)
rsync -a --delete --exclude=.git --exclude=__pycache__ --exclude=target --exclude=third_party ./ mac:jru/native_obs/agents/A/wt/
ssh mac
cd ~/jru/native_obs/agents/A/wt/native && ./fetch_jackdaw.sh ~/jru/native_obs/jackdaw-src
cd ~/jru/native_obs
export CARGO_TARGET_DIR=~/jru/native_obs/agents/A/target
./q.sh A bash -c "cd agents/A/wt/native && cargo test --release"                      # Rust tests (fixtures need NOBS_FX_DIR or ~/jru/native_obs/data/fx1)
NOBS_FX_DIR=~/jru/native_obs/data/fx1 ./q.sh A bash -c "cd agents/A/wt/native && cargo test --release --test base_fixtures -- --nocapture --test-threads 1"
./q.sh A bash -c "cd agents/A/wt/native && ../../venv/bin/maturin build --release -i ../../venv/bin/python --out ../../dist"
UV_CACHE_DIR=agents/A/uvcache /opt/homebrew/bin/uv pip install --python agents/A/venv/bin/python --no-deps --force-reinstall agents/A/dist/*.whl
./q.sh A bash -c "cd agents/A/wt && ../venv/bin/python -m pytest -q tests/test_native_base.py tests/test_native_spaces.py"
```

The venv: `uv venv --python 3.13`, then `req_nojd.txt`, `maturin==1.16.0`, and the jackdaw wheel `--no-deps`. Other
pieces copy this layout with their letter. `q.sh` exports `PYO3_PYTHON` to the shared venv; for an abi3 build that
only picks the interpreter maturin inspects, so it is harmless.

## 5. Test results (Mac, release, 10 Nov)

| Test | Records / cases | Differences |
|---|---|---|
| G0 (`tests/base_g0.rs`, `test_g0_reset_matches_core_new`) | 20 seeds 785001-785020 + `NOBS_1..3` | 0 |
| A-fixture (`tests/base_fixtures.rs`) | 3,688 records: run07_ckpt 1,588, run07_rand_chain 284, run10_ckpt 1,532, run10_rand_chain 284 | 0 outside the excluded columns; snap_err 0 |
| A-replay | 100 games, 3,688 records, 3,588 steps (chains: 10 x 3 per rand file) | 0 |
| nprng (`tests/nprng_vectors.rs` + unit) | 15 seeds (0 to 2^127+3, incl. crc-size 2714800363, 2^32-1, 2^32): generate_state, init state, 5 raw draws, 18 mixed `choice` calls each (incl. (381,218), (700,640), (10000,640), tail shuffle (20000,500), (12000,12000)), 7 `integers`, state round trip with a pending high half, crc32 | 0 |
| pyint | 400 true divisions + 50 `int(float)` from Python | 0 |
| fixture reader (`fixture_reader_accessors`) | 3,688 records: `raw_mask` vs the recorded mask hash, `base_mask` vs the table length, `np_rng` = `default_rng(seed)` at 60 seeded resets and carried at 40 chain resets; coverage: bounds on 1,889 records (8,648 entries), dseed on 577, memo set on 3,361 | 0 |
| `fetch_jackdaw.sh` | from `~/jru/native_obs/jackdaw-src` and from `jd_cb107f4.bundle` (into a scratch copy, then removed); rerun on an existing clean copy is a no-op | sha cb107f4 both |
| pytest | 11 tests (`test_native_base.py` 9, `test_native_spaces.py` 2: Dict and Discrete `==` the Python stack for run07 and run10, key order, bounds and dtypes) | all pass |

Excluded `global` columns (ObsCompat and the [232] fix, wrappers.md 2.2): 6-9, 13, 14, 18-21, 122-133, 226, 232, 234.
Records where they differ (informational; piece O's job): 7: 575, 8: 925, 9: 514, 13: 1,396, 14: 961, 18: 1,569,
19: 1,266, 20: 1,569, 122: 423, 124: 1,569, 125: 11, 126: 21, 127: 51, 128: 35, 130: 338, 226: 11. Columns 6, 21,
129, 131-133, 232 and 234 never differed in these files (232 would need a face-down card in hand).

## 6. Finding: mimalloc in both modules crashes a mixed process (decision for the coordinator)

With `#[global_allocator] mimalloc` in `balatro_native` (as briefed) and jackdaw's `_core` (built with mimalloc) in
the same Python process, interleaved use of both engines corrupts memory: 20 alternating `reset` /
`_core.Game.new` calls ended in `panicked at crates/jackdaw-core/src/select.rs:172:40: a boss` (jackdaw's own copy)
and `Segmentation fault: 11`; pytest saw the same panic from our copy. Our module alone with mimalloc worked.

**Mechanism** (named by a debug build, `libmimalloc-sys/debug`: `mimalloc: assertion failed: at
"c_src/mimalloc/v3/include/mimalloc/internal.h":804, mi_page_queue`, then `Abort trap: 6`): libmimalloc-sys 0.1.49
builds mimalloc **v3**, which on macOS arm64 keeps the thread's default heap in **fixed TLS slots 108/109**
(`v3/include/mimalloc/prim.h:373-378`, `MI_TLS_MODEL_FIXED_SLOT`) even without `override`. Two mimalloc copies in one
process share those slots, so each allocator picks up the other's heap. Linux uses a `thread_local` there (prim.h
`MI_TLS_MODEL_THREAD_LOCAL`), so the clash should be macOS-only (not tested on Linux: no runs there).

Three builds of the same mixed-process script (`agents/A/crash.py`): mimalloc v3 crashes; no mimalloc: 0 mismatches;
**mimalloc v2** (`mimalloc/v2`: a `__thread` heap, no fixed slot): 0 mismatches and the 11 pytest tests pass.

What I did: mimalloc is an opt-in cargo feature; the default build uses the system allocator (the tested .so above).
Features: `mimalloc` (v3, as jackdaw) and `mimalloc_v2`. With maturin, a CLI `--features` list replaces pyproject's,
so write `--features python,mimalloc_v2`.

**Decision needed (coordinator):** which allocator the native module ships with. (a) System allocator (current
default; safe everywhere; slower allocation, which matters most for piece F's threads). (b) mimalloc v2 (passed the
mixed-process test; a different mimalloc major than jackdaw's, allocator only, no effect on results). (c) mimalloc v3
only in processes that never import `jackdaw._core` (the oracle, `evaluate.py`-style scripts and these tests import
both). Recommendation: (a) now; (b) once piece F measures that the allocator matters.

## 7. Not proven here

- **NotPorted path**: no recorded step raised NotPortedError; the code follows `balatro_env.py:215-248` but is
  untested on a real case.
- **Dead end** (`a >= len(table)`): no recorded case; the orchestration follows RunWrapper, untested.
- **600-step cap**: tested on a short cap (`test_step_max_steps_truncates`), not on a recorded 600-step game.
- **Face-down hands**: none in the fixtures (column 232 never differed).
- **Amendment 2 test scope**: the aliasing test covers `NativeBase.obs()`; `NativeEnv.reset/step` and
  `action_masks` use the same fresh-bytearray path (`f32_bytes`, `bool_bytes`) but cannot run until piece E lands.
- `NativeEnv` (the full stack) is wired in Python's call order but cannot run until piece E's table lands
  (`reset` raises `UnsupportedError`); its reward, info and observation beyond the base keys are stubs.
- `table_tuples()` gives `[t, e, cards]`; the recorder hashes `json.dumps` of that list, so `cards` must be lists
  (they are) and `e` None or int.

## 8. Notes for the coordinator

- The worktree was created at main (a65a965); I reset it to af6da06 (`rust-native-obs`) before starting.
- Cargo downloaded the new crates (num-bigint, flate2, base64, serde derive) into `~/.cargo/registry` on the Mac,
  outside `agents/A/`; that cache is shared by every cargo user and cannot be redirected without re-downloading.
  uv used `agents/A/uvcache`.
- `serde_json` must not get `arbitrary_precision` anywhere in the graph: it would change how jackdaw parses
  snapshots. The fixture reader therefore reads `fx.np_rng`'s 128-bit ints from the record text.
