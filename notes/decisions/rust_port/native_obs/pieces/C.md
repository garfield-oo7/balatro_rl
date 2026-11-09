# Piece C: what-if boards, structural combos, `score_bounds`, honest menus

10 Nov 2026, Opus 5.5 sub-agent, branch `worktree-agent-a6f4b49e5c2186774` (from `rust-native-obs` 16c23f3). Brief:
`BRIEF_common.md` and the coordinator's piece-C message. Spec: `../scratch/wrappers.md` 2.4, 2.5, 8.

## Result in one paragraph

`combos.rs`, `bounds.rs` and `menus.rs` reproduce the Python exactly on every recorded and injected case:
**G1-C** 3,688 fixture records, `score_bounds` equal to `fx.bounds` (need, combo order, low, high, low_type) on
the game imported from `fx.snap` **and** on the live game of a replay from the reset seed, 0 differences either way;
`menu`, `menu_high`, `menu_hidden` bit-equal to the recorded raw arrays on all 3,688 records. **Combos** 5,200
generated hands vs Python's `structural_combos`, 0 differences. **Injected branches** 3,995 cases (235 recorded states
x 17 edits: The Tooth, The Hook, Cerulean Bell, Lucky, Glass, Misprint, `probabilities_normal` 4 and 5, a face-down
card on each, and the discard view with a hand of sort ids) vs the Python stack, 0 differences. The face-down boards
use `roll_bound` low/high boards instead of the dict route's own low board (`_LowPlan`: odds edits, and at
`probabilities_normal >= 4` the stream search) and high board (`_apply_high`): **no difference found**, including
1,440 dict-route stream searches (section 3). The dict route raised **no `BoundsRouteError`** on any of the 1,889
fixture states with bounds. Median `score_bounds` time per hand-play record: **17.6 us** (Mac, release).

## 1. What was built

| File | What |
|---|---|
| `src/combos.rs` | `card_key` (`adapt`'s `base.id`, `base.suit` mapped **by name** into `SUITS`, `base.nominal`, `facing`), `try_card_key` (None for a card without a base), `structural_combos` (stable sorts by -nominal, `BTreeSet` for `sorted(set)`), 2 unit tests |
| `src/bounds.rs` | `Scorer` (views Honest and Discard; API route and the face-down dict route; `roll_bound` low/high boards built once per Scorer; `score`, `low`, `bounds`, `hand`, `deterministic`, plus `route`, `tooth`, `live_dollars` and `enum Route`), `score_bounds` |
| `src/menus.rs` | `compute_honest_menus` |
| `tests/c_combos.rs`, `tests/data/gen_c_combos.py`, `tests/data/c_combos.json` | combos vectors (Python generator, seed 785001) |
| `tests/c_fixtures.rs` | G1-C (snapshot route + live replay, menus, counts, timing) |
| `tests/c_injected.rs`, `tests/data/gen_c_injected.py`, `tests/data/c_injected.json` | injected branches vs Python |
| `tests/test_native_C_dict_route.py` | Python's dict route on every fixture state (skipped without `NOBS_FX_DIR`) |

Python replaced (the source is the authority):
- `scripts/hand_combos.py:24-63` `structural_combos` (the brief's ":329-368" is 42404f6's location; the 0.2.3 file
  has it at 24-63, byte-identical body) and `scripts/rust_view.py:103-117` `adapt` (the fields the combos read).
- `scripts/honest_view.py:99-123` `score_bounds`, `:148-164` `compute_honest_menus`.
- `scripts/rust_score.py` `Scorer` `:501-882` as the two views use it with `full=False` in copy mode: `__init__`
  `:510-521`, `_edited_dict` `:524-555` (face-down route), `_init_api` `:583-617`, `_api_board` `:619-626`,
  `_board` `:629-643`, `_trial` `:679-683`, `_play` `:685-697` (the `full=False`, no-plan return), `score`,
  `bounds` `:803-818` (incl. the honest Tooth `state_patch` validation), `low` `:820-826`,
  `is_static_deterministic` `:450-454`.

How each route is built (module doc of `bounds.rs`):
- **API route** (phase `selecting_hand`, no face-down live hand card): `clone`; with a hand of ids
  `debug_set_hand(ids)` (a refusal falls back to the dict route, as Python's `except Exception: return False`); The
  Hook → `debug_set_blind_disabled(true)`; re-read blind; Cerulean Bell → `debug_clear_forced_selection()`.
- **Face-down (dict) route**: `game.snapshot()` edited as `_edited_dict` (face-down hand cards deleted; with a hand of
  ids the snapshot swap: pool = live hand + deck, deck = deck + kept face-up cards minus the ids; Hook `disabled =
  true`; Bell `forced_selection = null` on the board hand), then `clone` + piece A's `engine::replace_state` (the
  phase is always unchanged here; the `from_snapshot` branch is kept for a different phase and is unreachable from
  `score_bounds`).
- **Boards**: deterministic → every play on the base board, `bounds` returns it twice. Otherwise low/high are
  clones of the base board with `set_roll_bound(Low | High)`, on **both** routes (the dict route's `_LowPlan`
  stream search, `_apply_high`, `_check_rolls` and `_kept_in_round` are not ported, per the brief).
- **Trial**: clone of the board; Discard view under a live The Tooth `debug_set(Money(live_dollars + len))`; the
  action from its tape form `["PlayHand", combo]` (`Action::from_json`, as `encode_action`); `step_in_place` on the
  discarded clone; `Illegal` → `ObsError::Illegal`, `Unported` → `ObsError::NotPorted` (Python catches neither);
  `gs.sim.last_score` (None after a play → `ObsError::State`).
- **Integers**: `need = max(1, int(blind.chips) - int(game.chips))` in big integers (`pyint::py_int_from_f64`),
  computed before the Scorer as Python does; `int(total)`, `int(dollars)` via `py_int_from_f64_i128`; menus
  `min(3.0, lo / need)` via `py_truediv_i128`, then `as f32`.

## 2. Tests and numbers (Mac, release, 10 Nov)

| Test | Cases | Differences |
|---|---|---|
| `c_combos` | 5,200 hands, 0-12 cards, weighted to nominal-10 ties, wheels, repeated ranks, flushes | 0 |
| `combos` unit | empty, single, the 10/J/Q/K tie | 0 |
| **G1-C** `c_fixtures` bounds, snapshot route | 3,688 records (run07_ckpt 1,588, run07_rand_chain 284, run10_ckpt 1,532, run10_rand_chain 284); 1,889 with bounds, 8,648 entries | 0 |
| G1-C bounds, live replay route | same records, game replayed with piece A's `BaseEnv` | 0 |
| G1-C menus (`menu`, `menu_high`, `menu_hidden` bytes vs `raw`) | 3,688 records, from `fx.table` and our live bounds | 0 |
| G1-C `det` flag vs `Scorer::deterministic` | 1,886 records with a face-up card | 0 |
| `c_injected` | 3,995 cases (below) | 0 |
| `test_native_C_dict_route.py` (Python only) | 1,889 fixture states, route forced to "dict" (1,886 dict-route Scorers built) | 0 differences from the recorded bounds; 0 `BoundsRouteError` |
| piece A's tests, rerun in this tree | unit, base_fixtures (3), base_g0 (2), nprng | pass |

**Counts on the fixtures** (records with bounds): deterministic boards 1,749, non-deterministic 137, no face-up card
(`(need, [])`) 3; face-down hand 56 (53 dict-route Scorers, 8 of them non-deterministic); The Hook 21; **Cerulean
Bell 0; The Tooth 0** (also The Wheel 26, The House 24, The Mark 24, The Fish 12: the face-down sources).

**Snapshot import vs live game** (A's warning): no difference on any record, bounds or menus, so the runtime a
snapshot import rebuilds (highlights, roll bound) does not reach these outputs on the fx1 states.

**Injected branches** (`gen_c_injected.py`; 235 recorded hand-play states, every 8th with bounds, hand >= 3, deck >= 2;
edits on the snapshot text, the same on both sides; Python on the score-API wheel's default route, i.e. the API route,
and the dict route for a face-down hand; per case `score_bounds` and `Scorer(view="discard", hand=3 hand ids + 2 deck
ids).low(combo)` over `structural_combos(scorer.hand)`):

| Variant | Cases | Entries with low != high (bounds) | Discard Scorers on the dict route |
|---|---|---|---|
| plain, tooth, hook, bell | 235 each | 64, 69, 69, 69 | 8 each (natural face-down) |
| lucky (Lucky with its config: mult 20, p_dollars 20), glass (x_mult 2, extra 4), misprint (joker 0, 0-23) | 235 each | 491, 64, 752 | 8 each |
| fd, fd_tooth, fd_bell, fd_lucky, fd_glass, fd_misprint (hand card 1 face down) | 235 each | 50, 53, 53, 346, 50, 561 | 235 each |
| oops5_lucky, oops4_lucky_glass (`game.probabilities_normal` 5 / 4, Lucky on card 0, Glass on card 2) | 235 each | 64, 491 | 8 each |
| fd_oops5_lucky, fd_oops4_lucky_glass | 235 each | 50, 346 | 235 each |

All 3,995: 0 differences, 0 Python exceptions, 0 import refusals.

Which dict-route boards these compare against (`_LowPlan`, `rust_score.py:405-441`): at `probabilities_normal = 1`
(every fx1 state and the first 13 variants) no Lucky/Glass odds is certain, so `N = 1e-300`, every threshold
`N / c` is below `1e-250`, `plan.edits` stays empty and the **stream search never runs**; the low board there is
`probabilities_normal = 1e-300`, per-joker odds `1e308`, Misprint `max = min`. The stream search
(`stream_state_with_rolls_at_least`) runs only once a played Lucky/Glass odds becomes certain, i.e.
`probabilities_normal >= 4` (Glass) or `>= 5` (Lucky mult), which needs Oops! All 6s. The `oops*` variants force
that: the generator counted **1,440 stream-search calls** (fd_oops4_lucky_glass 934, fd_oops5_lucky 467, and 39 on the
natural face-down states of the non-fd oops variants); `_check_rolls` checked every edited roll. In
`oops4_lucky_glass` the searched stream is `lucky_mult` (threshold 0.8), which moves the score: 346 face-down entries
with low != high, all equal to our `roll_bound` boards. At 5, the searched stream is `lucky_money` (dollars only).

**Speed** (`score_bounds` on the live replay game, 1,889 hand-play records, one thread, test binary, other pieces'
jobs possibly in the queue's other slots): median 17.6 us, p90 37.0 us, max 961 us.

## 3. Findings for the owner and the coordinator

1. **roll_bound vs the dict route's low/high boards: no difference found.** Natural: 8 face-down non-deterministic
   fx1 records, where the dict route's low board is the odds-only board (`N = 1e-300`, no stream search, section 2).
   Injected: 1,509 face-down entries with low != high, of which 346 on a board where the dict route ran its
   stream search on a score-moving stream (`lucky_mult`, `probabilities_normal = 4`). Evidence on these cases, not a
   proof; G3/G9 should keep the face-down + chance class, and a natural Oops! All 6s + face-down + Lucky/Glass state
   would be the strongest instance (fixture request to the coordinator).
2. **`BoundsRouteError` on the fixture states: none.** The dict route (forced) ran on all 1,889 states with bounds and
   gave the recorded bounds; that ran `_check_rolls` after every low play and `_kept_in_round` on every clearing low play of the 137
   non-deterministic states, the two raise sites reachable at `probabilities_normal = 1`. On the 3,995 injected cases
   the face-down ones took the dict route (incl. 1,440 stream searches) and raised nothing.
3. **Python ints are unbounded, `BoundEntry.low/high` are i128**: `int(total) >= 2^127` returns `Err(Num(Overflow))`
   here where Python continues. Unreachable at White Stake through Ante 8; the frozen type is left as is.

## 4. Branches not exercised

- An Illegal or NotPorted refusal inside a trial play (never happened; the mapping is by construction).
- A non-finite `total`, `blind.chips`, `game.chips` or `dollars` (Python raises; ours returns `Err(Num)`).
- A refused `debug_set_hand` (falls back to the dict route as Python; piece D's ids never trigger it); a duplicate or
  unknown sort id (Python's dict route raises `KeyError`; ours `Err(Value("KeyError: ..."))`).
- A hand card without a base (Python `AttributeError`; ours `Err(Unsupported)` in the Scorer; `card_key` panics, so
  use `try_card_key` where that matters).
- `Scorer::new` outside `selecting_hand` (dict route; `score_bounds` never calls it there) and the `from_snapshot`
  board branch.
- Cerulean Bell and The Tooth occur only as injected states (snapshot imports on both sides, no live runtime);
  natural instances need G9 seeds. The Tooth's money edit in the Discard view runs, but no injected state holds a
  joker that reads money (Bull, Bootstraps), so its effect on a score is not shown.

## 5. Shared-file changes requested

None needed. Optional, for a Python-level test of this piece: a `py.rs` function such as
`balatro_native._native.score_bounds_json(snapshot_text) -> str` (the bounds as the recorder writes them) would let
`tests/test_native_C*.py` compare the installed module with `honest_view.score_bounds` directly.

## 6. For piece D

`Scorer::new(game, View::Discard, Some(&ids))` with `ids` = kept hand sort ids then drawn deck sort ids;
`structural_combos(sc.hand())`; `sc.low(&combo)?` returns a `Score` whose `total` goes through
`pyint::py_int_from_f64_i128` for `int(total)`. The c_injected test already checks this path against Python's
`Scorer(view="discard", hand=ids).low` (API and dict routes, Tooth precharge, Hook, Bell, Lucky, Misprint).

## 7. Provenance

Sources: commit 88afc9e; tests and this note: the commit that adds the `oops*` variants (after 474ac50). Mac build: rustc 1.98.1, jackdaw
cb107f4 (`native/fetch_jackdaw.sh ~/jru/native_obs/jackdaw-src`), default features (system allocator),
`CARGO_TARGET_DIR=~/jru/native_obs/agents/C/target`. Test binaries (sha256):
`c_fixtures` 11f81400972296f635d678a96e104c6c647f3597febd7cac5af5b5416f217321,
`c_injected` 405f7a7d2f6f68f349ecd75c09805250ccdbeaef6d0760b2e7840f75c6e42298,
`c_combos` 0e6f53fff1cd0e3c7643316ea3caa6c5fff4de4bd4d533783012c6ac48c39bc4. Python references (combos vectors,
injected cases, dict-route check) ran in the shared `~/jru/native_obs/venv` (jackdaw `0.2.3+scoreapi.597d581`);
no `balatro_native` wheel was built for this piece (no Python binding of its own; section 5).

Run:
```bash
cd ~/jru/native_obs && export CARGO_TARGET_DIR=~/jru/native_obs/agents/C/target
NOBS_FX_DIR=~/jru/native_obs/data/fx1 ./q.sh C bash -c "cd agents/C/wt/native && cargo test --release --test c_fixtures --test c_injected --test c_combos -- --nocapture --test-threads 1"
NOBS_FX_DIR=~/jru/native_obs/data/fx1 ./q.sh C bash -c "cd agents/C/wt && ../../../venv/bin/python -m pytest -q -s -p no:cacheprovider tests/test_native_C_dict_route.py"
```
