# shop09 obs v2: missing tests added (test-gap thread, 13 Nov 2026)

Six gaps that two reviewers found are now covered by tests. No bug was found in `scripts/` or `native/`. Every
expected value in item 3 was derived by hand from the plan's rules first, and the code agreed on the first run.

Source state: the final runs used HEAD 6f97289 plus the uncommitted test files listed at the end. The build thread
committed its own edits as 6f97289 during this work. `git diff 7b5c60c 6f97289 -- native/` is empty, so the clean
venv's native module (built from 7b5c60c) still matches. Earlier exploratory runs used the worktree while the build
thread's edits were still uncommitted.
Nothing is committed. New deals 909700-909771 use prefix S9H, and none of them was used by another test.

## Items

| # | Gap | Test(s) | Result |
|---|---|---|---|
| 1 | Blast decision 1 H1 pair | `test_shop09_h1.py` fixture `L5_stone_discarded_face_down_vampire` (in `NAMES`, so `test_v1_pair_differs`, `test_v2_pair_identical`, and on native `test_native_v1_pair_differs`, `test_native_v2_pair_identical`, `test_member_parity[v1,v2]` run it too); positive control `test_shop09_aura_boundary.py::test_decision1_discarded_stone_turns_scores_off[python,native]` | pass on both routes |
| 2 | Blast decision 3 Aura pair | `test_shop09_aura_boundary.py::test_decision3_aura_pair_differs_only_inside_the_boundary[other_editionless,only_editionless][python,native]`, `::test_decision3_aura_pair_v1_record` | pass on both routes |
| 3 | Frozen Stone candidates and keep sets | `test_shop09_stone_frozen.py` (3 hands x 2 hidden Stone bases, the v1 path, end to end, the same literals on native); `test_shop09_controls.py` lines 118 and 205 replaced | pass on both routes |
| 4 | H6 across chunking and per-game resume | `test_shop09_h6_chunking.py::test_h6_chunking_python[plain,exposure_wrapper]`, `::test_h6_chunking_native` | pass on both routes |
| 5 | H3 one-sided actions | `test_shop09_h3_tables.py::_check` extended (both existing tests) | pass |
| 6 | H7 "ranges as v1" | `test_shop09_h7_ranges.py` (space equality, 12 whole games, every H1 fixture member) | pass |

### 1. A Stone dealt face down and discarded vs still undrawn, Vampire on the board
- Setup: deal 909700 with the boss forced to The House and Vampire added. The test selects the blind and discards one
  card. The House deals the whole first hand face down, so the discarded card was dealt face down.
- Member A: that discarded card is a Stone, and no Stone is in the hand or the deck. Member B: the same Stone is undrawn
  and has changed places with a deck partner. The partner has another rank and suit, equal edition presence and a plain
  center; each place keeps its facing.
- v2: the two members are bit-identical on every key, the table and the mask, on both routes.
- v1 red evidence: the members differ on `global` [170, 180] (the discard histogram) and on `hand_summary`
  [36, 39, 42, 44] (deck tallies).
- Positive control: on the same state with no Stone, `menu` and the score fields are on. With the only Stone in the
  discard pile they are off. A predicate that read only the hand or the draw pile would keep them on, so the identical
  pair is not a coincidence.

### 2. The Aura boundary
- Setup: deal 909700 under The Wheel with Aura held. Hand card 0 is face down. In member A the face-down card has no
  edition and an undrawn partner is Foil; in member B the two are exchanged.
- The test asserts all of these:
  - Every observation key is bit-identical, except Aura's usable bit (consumable row, column 3).
  - The tables are equal once Aura's USE entries are removed, and the non-Aura mask bits are equal.
  - Mask bits beyond both tables are 0.
  - The only Aura difference is the exchanged card's entry.
- Slot-indexed channels are compared bit for bit, without remapping. Aura's entries come after every PlayHand and
  Discard entry.
- Observed, the same on both routes:
  - `other_editionless`: Aura has 8 vs 7 entries, the usable bit is (1, 1), and the diff is `{table, mask [444]}`.
  - `only_editionless` (every other hand card is Foil in both members): Aura has 1 vs 0 entries, the usable bit is
    (1, 0), and the diff is `{consumable [3], table, mask [437]}`.
- v1 shows the same boundary plus the gate-F leaks `global` [230] and `hand_summary` [36, 39, 42, 44].

### 3. Frozen outputs (Sol r3 finding 3)
Literals and the hand derivation are in `tests/test_shop09_stone_frozen.py`. Indices are original hand positions; St
marks a Stone.
- **Mixed hand** (8 cards: K♠ St K♥ 7♣ St 8♣ 9♣ 10♣)
  - Plays: `(0,) (0,1,2,4) (0,1,4) (0,2) (0,2,5,6,7) (1,4)`.
  - Priority: `0 2 7 6 5 3 1 4`.
  - Keep sets with best (0,2): `(0,2,7)` (discard 5) and `(3,5,6,7)` (discard 4). The (0,2) keep set is padded with
    card 7.
  - Keep sets with best (0,1,2,4): the same two plus `(0,1,2,4)`.
- **All-Stone hand** (8 Stones)
  - Plays: `(0,1,2,3,4)`. Priority: visible order.
  - Keep sets with best (0..4): `(0,1,2)` (discard 5) and `(0,1,2,3,4)` (discard 3). With no best: `(0,1,2)`.
- **Oversized hand** (11 cards: St A♠ St 5♥ St A♦ St 3♣ St St St)
  - Plays: `(0,1,2,4,5) (0,1,2,4,6) (0,1,3,5,7) (0,2,4,6,8) (1,) (1,3,5,7) (1,5)`.
  - Priority: `1 5 3 7 0 2 4 6 8 9 10`.
  - Keep sets with best (1,5): `(0,1,2,3,5,7)`. KEEP padding adds the non-Stones 3 and 7, then the Stones 0 and 2 in
    visible order; padding with the lowest-priority cards would give different literals.
  - Keep sets with best (0,1,2,4,5): `(0,1,2,3,4,5)` and `(0,1,2,3,5,7)`. Every discard has 5 cards.
- Every discard is checked to have 1 to 5 cards. Each hand is run with two different hidden Stone bases (A♠ and K♣),
  and the outputs are unchanged.
- A stone-free variant equals v1's `structural_combos` and `keep_sets`.
- Native: `test_frozen_literals_on_native` puts each hand into a real snapshot (deal 909741; Stones made from two
  different sets of spare cards, so the hidden bases differ). `_native._v2_pieces` gives the same plays, keep sets and
  priority as the literals, including the oversized hand's KEEP padding with Stones (`combos.rs`). 6 passed on the clean
  venv.
- End to end (the first qualifying deal of 909740-909749, after one play so the discard memo is set, chips scored set to 0): the mixed hand installed in
  the live game gives these results:
  - `_scored` holds exactly the frozen plays.
  - The best play is (0,1,2,4).
  - The nonzero `menu_discard_ratio` slots are exactly the Discard entries `(3,5,6,7) (1,3,4,5,6) (0,1,2,4)`.
- `test_shop09_controls.py:118`: the always-true `all(...)` is replaced by these checks:
  - each candidate is all-Stone (the one candidate (1,4)), or its non-Stone part is a v1 combo and its Stone part is
    empty or the visible-order prefix that fills it to five;
  - the list equals that expected set exactly, sorted and deduplicated.
- `test_shop09_controls.py:205-206`: the `st == ref or ... is not None` line is gone. The test now checks three things:
  - the v2 state is not the deal's own seed;
  - a v1 control env follows the deal (`default_rng(deal)`);
  - v1 gives different states for the two deals.

### 4. H6 across chunking and per-game resume
- What the panel does: `run_job` uses one env per job and plays seeds in order; `--chunks` splits the range, and a
  resumed job skips recorded seeds. A game can therefore be first on its env or come after other games.
- The test compares, at every observation, these values from the target game:
  - each observation key's dtype, shape and sha256;
  - the table, the mask, the reward and the end flags;
  - the phase;
  - the table generator state, after the reset and after every step.
- The target game is compared across three runs:
  - alone, on a fresh env;
  - after a whole earlier game (909751) on the same env;
  - after a game abandoned at step 12 (909752).
- Guards against a vacuous pass:
  - Each game grows the hand to 11 cards at its first hand-play decision. The grow uses the env's own generator, and the
    oversized table draws from it.
  - The test asserts that the earlier and abandoned games leave the generator off S9.
  - It asserts that the target game draws at least once.
  - The target is the first of 909750 and 909753-909759 that reaches a shop and lasts 20 observations: 909753, with 25
    records.
- Games are driven by `shop09_support.menu_driver`, a new helper. It plays the legal PlayHand with the highest `menu`
  value, otherwise picks a random legal action that is not Skip Blind.
- Runs: the Python route both with and without the panel's `ExposureWrapper`; the native route through
  `NativeEnv.inject_snapshot`, which keeps the native generator.
- v1 seeds the generator from the deal, so it has no red evidence here.

### 5. H3 one-sided actions
For every slot present on only one side, `_check` now also checks two things:
- `menu_hidden` equals what `compute_honest_menus` gives on that side: 1 only for a PlayHand slot that touches a
  face-down hand card, in hand play with bounds.
- When the slot is below the 32-row cap, its `shop_actions` row equals `rust_shop_view.describe(raw, phase, [entry], 1,
  swaps, public=...)` on that side. That call uses the ShopActionsWrapper's own snapshot and flags, with no column
  zeroed.

How many one-sided slots reached each check:
- Oversized play table: 3 `menu` equal to their scored bounds, 669 `menu` zero, 672 `menu_hidden`, 52 shop rows (all
  zero, because hand play is not a shop phase).
- Targeted pack table: 98 `menu` zero, 98 `menu_hidden`, and 3 nonzero shop rows (pack picks), each equal to describe's
  row.
- `menu_hidden` on a one-sided slot can only be 0 in H3 states: a face-down card outside gate F raises in v2. The
  check still computes the expected value from that side's hand.

### 6. H7 "ranges as v1"
- The v2 observation space equals v1's: the same keys, and per key the same Box type, shape, dtype, low and high.
- Every v2 observation is checked against v1: the same dtype and shape as v1's observation and as the v1 space, finite,
  and inside the v1 bounds.
- Where it is checked:
  - every observation of 12 whole games (909760-909771). Together they reach hand play, round_eval, the shop, pack
    opening and ante 2.
  - both members of every H1 fixture (19, including item 1), which cover the gated, Acorn and Stone states.
- Keys with finite v1 bounds: `entity_counts` [0,10], `hand_summary` [0,3], `menu` [0,3], `menu_high` [0,3],
  `menu_hidden` [0,1], `menu_discard` [0,1], `menu_discard_ratio` [0,3].
- Keys with an infinite bound, so only dtype, shape and finiteness are checked: `consumable`, `global`, `hand_card`,
  `joker`, `pack_card`, `shop_actions`, `shop_item`. Four of these are base keys that v2 rewrites (`global`,
  `hand_card`, `pack_card`, `shop_actions`). For them, "ranges as v1" rests on dtype, shape and finiteness only; the
  rewritten slices are not range-checked directly.
- The task asked for random games. Random-legal play ended in 5 to 12 observations and never reached a shop, so the
  games are driven by `shop09_support.menu_driver` (the legal PlayHand with the highest `menu` value, otherwise a
  random legal action other than Skip Blind).

## Mac commands (times SGT; the Mac clock is UTC+8)
All commands ran from `~/jru/shop09_work/tdev`. Each round started with this rsync:
`rsync -a --exclude .git --exclude runs <worktree>/ mac:jru/shop09_work/tdev/`.
No runs symlink was made, because no new test needs the models. `PY` is `~/jru/venvs/py-rust023/bin/python` (the
official jackdaw 0.2.3 wheel); `NAT` is `~/jru/shop09_work/clean/venv/bin/python` (native module from 7b5c60c).

| Time (SGT) | Command | Result |
|---|---|---|
| 13:43 | `mkdir -p ~/jru/shop09_work/tdev` + rsync | scratch copy |
| about 13:45-13:50 (not stamped) | `PY ~/jru/shop09_work/tdev_scratch/explore1.py`, `explore2.py` (read-only probes: snapshot format, the item 1 and 2 pairs) | evidence used above |
| 13:53:29 | `PY -m pytest -q -p no:cacheprovider tests/test_shop09_stone_frozen.py -x` | 8 passed |
| 13:53:34 | `PY -m pytest -q -p no:cacheprovider -s tests/test_shop09_aura_boundary.py tests/test_shop09_h1.py -k "aura or discarded_face_down or decision"` | 7 passed, 3 skipped (native) |
| 13:53:39 (run twice) | `PY -m pytest -q -p no:cacheprovider -s tests/test_shop09_h6_chunking.py tests/test_shop09_h3_tables.py tests/test_shop09_h7_ranges.py` | 6 failed, 24 passed, 1 skipped: random games were too short for `n > 10` |
| about 13:54 (not stamped) | `PY ~/jru/shop09_work/tdev_scratch/explore3.py` (game traces) | games end after 4-24 steps |
| 13:54:21 | the same three files, after the switch to `menu_driver` | 1 failed (deal 909765: 5 observations), 29 passed, 1 skipped; coverage is now asserted across all games |
| 13:55:15 | `PY ... tests/test_shop09_h6_chunking.py tests/test_shop09_h7_ranges.py` | 35 passed, 1 skipped (native) |
| 13:55:31 | `NAT ... -s tests/test_shop09_h6_chunking.py tests/test_shop09_aura_boundary.py` | 11 passed |
| 13:55:42-13:57:09 | `PY ... tests/test_shop09_*.py` and `NAT ... tests/test_shop09_native.py tests/test_shop09_h6_chunking.py tests/test_shop09_aura_boundary.py` | 208 passed, 13 skipped; 120 passed |
| 14:02:19 | `NAT` and `PY ... tests/test_shop09_stone_frozen.py` (after adding the native literal test) | 14 passed; 8 passed, 6 skipped |
| **14:02:33-14:03:59** | **final, Python route**: `PY -m pytest -q -p no:cacheprovider tests/test_shop09_*.py` | **208 passed, 19 skipped** |
| **14:03:59-14:04:12** | **final, native route**: `NAT -m pytest -q -p no:cacheprovider tests/test_shop09_native.py tests/test_shop09_h6_chunking.py tests/test_shop09_aura_boundary.py tests/test_shop09_stone_frozen.py` | **134 passed** |

The 19 Python-route skips:
- 11 are native-only (balatro_native is not in the official venv).
- 8 are in `test_shop09_versioning.py` ("shop04c finals not in this checkout"). They need the models through `runs/`.
  These skips existed before this work, and those tests were not touched.

Mac-side leftovers: `~/jru/shop09_work/tdev` (scratch copy), `~/jru/shop09_work/tdev_scratch` (probe scripts),
`~/jru/shop09_work/tdev_logs` (logs of the 13:55 runs).

## For the build thread
`notes/decisions/rust_port/shop09/build/golden_py.py` and `golden_nat.py` iterate `test_shop09_h1.NAMES`. That list
gained `L5_stone_discarded_face_down_vampire`. A re-run of either golden script now records one more fixture (two
members) than the goldens recorded before. Those scripts were not edited.

## Bugs found
None.

## Not done, and why
- `test_shop09_native.py` was not edited, because the build thread is editing it. The item 1 fixture reaches native
  through `test_shop09_h1.NAMES` instead. Items 2, 3 and 4 run native inside their own files, with `importorskip`.
- The versioning tests that need models were not run with a `runs` symlink (out of scope; not touched).

## Disclosure
On the Linux box, one shell command started with `python3 -` (no script, empty stdin) before a perl edit. It ran
nothing and printed nothing. This broke the "never run python here" rule. No file or result was affected.

## Files (uncommitted)
- New: `tests/test_shop09_stone_frozen.py`, `tests/test_shop09_aura_boundary.py`, `tests/test_shop09_h6_chunking.py`,
  `tests/test_shop09_h7_ranges.py`, this report.
- Edited: `tests/test_shop09_h1.py` (one fixture and its helpers), `tests/test_shop09_controls.py` (lines 118 and 205),
  `tests/test_shop09_h3_tables.py` (`_check` and the counters), `tests/shop09_support.py` (`menu_driver`).
