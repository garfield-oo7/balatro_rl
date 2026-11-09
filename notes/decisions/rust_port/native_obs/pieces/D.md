# Piece D: the run10 discard menu and the `discards_left` memo

10 Nov 2026, Opus 5.5 sub-agent, branch `worktree-agent-a5574d87233ab9715` (from `rust-native-obs` 16c23f3; piece C's
branch `worktree-agent-a6f4b49e5c2186774` at 05d328f merged in). Brief: `BRIEF_common.md` and the coordinator's
piece-D message. Spec: `../scratch/wrappers.md` 2.6, 5, 7. The Python source is the authority.

## Result

**G1-D: 1,816 run10 records, 0 differences.** The seed matched `fx.dseed` on 1,816/1,816 records: the same 577
records drew, and every other record had no seed. `menu_discard` and `menu_discard_ratio` were bit-equal to the recorded
raw float32 arrays on 1,816/1,816 records. That includes 1,847 non-zero slots. I got the same result twice: with piece
C's real `bounds::Scorer` (the default now) and with my test-only scratch scorer, which I wrote before C landed.
**Memo replay: 3,688 records (all four files), 0 differences.** **`keep_sets`: 2,000 Python vectors, 0 differences.**

## 1. What was built

| Path | What |
|---|---|
| `native/crates/balatro_native/src/discard.rs` | `DiscardsLeftMemo` (from A, unchanged semantics); `Gate`; `state_seed_key` / `state_seed`; `keep_sets`; `best_low` (production, on C's Scorer); `compute_discard_menu` (frozen signature) delegating to `compute_discard_menu_with(..., best_low)`, which also returns the gate; 3 unit tests |
| `native/crates/balatro_native/tests/D_discard.rs` | `g1_d_fixtures` (G1-D), `memo_replay`, `keep_sets_python_vectors`; the test-only scratch scorer (marked as scaffolding, run with `NOBS_D_SCRATCH_SCORER=1`) |
| `native/crates/balatro_native/tests/data/d_keep_sets.json` | 2,000 `keep_sets` cases from Python (hands of 1 to 11 cards, straight- and flush-rich hands, duplicate cards, random `best`) |
| `tests/test_native_D_keep_sets.py` | writes the vectors (`--write`) and checks that the file still equals today's Python `keep_sets` |

The Python each part replaces:

| Rust | Python |
|---|---|
| `compute_discard_menu(_with)` | `scripts/discard_menu.py:89-124` (all gates, in short-circuit order) |
| `state_seed_key`, `state_seed` | `_state_seed` `:58-61`: `repr` of `([(rank_id, str(suit), ability["name"]), ...], len(deck), need, hands_left, discards_left)`, then `zlib.crc32` |
| `best_low` | `:69-79`: `Scorer(live, hand=ids, view="discard")`, max of `int(low.total)` over `structural_combos(scorer.hand)`; an empty max returns ValueError |
| `Gate::Memo` check | `_memo_value` `:82-86` (`memo.get(0) <= 0`) |
| `keep_sets` | `scripts/hand_combos.py:79-119` |
| `DiscardsLeftMemo` | `scripts/rust_view.py:125-142`; the update order is `hand_features.py:317-322` (before the env step, only when `action < len(table)`, on a PlayHand entry). `native.rs` already calls it in that order |

The details that decide bit equality:
- **Gate order.** `phase` → `bounds is None` → empty entries → memo ≤ 0 → face-down hand card → `best_s >= need` →
  empty deck. The best entry is the first maximal `low` in bounds order.
- **Seed key.** Names come from `Card::name()`, which is the center name, the same table as `rust_view.center_name`.
  Suits are mapped by name into `SUITS` and never by jackdaw's enum order. `hands_left` is
  `max(0, int(hands_left) - 1)` and `discards_left` is the live value, both read through `pyint`. Python's
  string `repr` quoting is ported for printable ASCII; any other character returns `Unsupported`.
- **Draws.** One `NpRng::default_rng(crc)` serves each decision and is shared by the keep sets in their sorted order.
  A keep set with no slot, or with an empty `disc`, draws nothing. `choice(len(deck), min(len(disc), len(deck)))`
  is used in numpy's unsorted order. The board hand's sort ids are the kept cards, then the drawn deck cards.
- **Slots.** `{tuple(card_target): i}` covers the Discard entries of `table[:A]`. A later duplicate wins, and `disc`
  must match as an exact ascending sequence.
- **Accumulation.** `hits` is an int. `total` is a float64 sum of `min(3.0, s / need)`, where `s / need` is
  `py_truediv_i128`. `p = hits / draws` uses Python int true division, and `ratio = total / draws` is a float64
  division. Each is rounded to float32 once.
- **Return value.** The seed is returned whenever the deck gate passes, even when every keep set is then skipped.
  This happened on 43 records, and the recorder stores the seed there too.
- `hand_key` uses C's `combos::try_card_key`. A card without a base returns an error, where Python raises
  AttributeError.

## 2. Fixture test G1-D

Inputs per record: `fx.snap` → `Game::from_snapshot`, its `gs.phase`, `fx.bounds`, `fx.table`, and
`DiscardsLeftMemo { value: fx.memo }`. **`fx.memo` is the value this record's menu read.** The recorder writes
`env.memo.value` after `env.step` returns (`record_steps.py:210`). `HandSummaryWrapper.step` runs
`memo.before_step` → `env.step` → `_augment`, so the menu runs after the update. `memo_replay` shows the update
itself: record *t*'s `fx.memo` equals record *t−1*'s value after `before_step(game_{t−1}, table_{t−1}[a_t])`.
The test covered 1,089 PlayHand steps and found 0 differences. It also confirms that `gs.current_round.discards_left`
is the field Python's `game.discards_left` reads.

| | Count |
|---|---|
| run10 records compared (`run10_ckpt` 1,532, `run10_rand_chain` 284) | 1,816 |
| seed equal to `fx.dseed` (including None where no draw) | 1,816 |
| both arrays bit-equal | 1,816 |
| differences | **0** |

Records per gate: `Phase` 879, `NoBounds` 0, `NoEntries` 1, `Memo` 210, `FaceDown` 16, `Clears` 133, `EmptyDeck` 0,
**`Drawn` 577**. Inside the 577 drawn records:

| Branch | Count |
|---|---|
| drawn hands scored | 11,118 (= 6 × 1,853 keep sets scored) |
| keep sets skipped for having no slot | 231 |
| drawn records where every keep set was skipped (all zeros, seed set) | 43 |
| hands on a non-deterministic board (the low board: a chance joker, or a Lucky or Glass card among the held ones) | 1,134 |
| hands under The Hook (disabled on the board) | 72 |

Memo values across all 3,688 records: None 327, 0 533, positive 2,828.

**Speed.** I timed the whole `compute_discard_menu_with` call for each drawn decision on the Mac in a release build,
with C's Scorer. The median was **0.51 ms** and the maximum **1.62 ms**, over 577 decisions. The scratch scorer gave
0.60 ms and 1.91 ms. Each run's timing includes a few microseconds of coverage counting per hand. The figures come
from one test run on a shared machine with the queue's other jobs running, so treat them as indicative.

## 3. Branches the fixtures did not exercise

- The `NoBounds` and `EmptyDeck` gates: 0 records each. The **short draw**, where the deck holds fewer cards than
  the discard, also had 0 records.
- **The Tooth** (the precharge money edit) and **Cerulean Bell** (the forced selection cleared on the board): no
  drawn hand. Both are in C's Scorer. The fixtures prove neither for the discard view.
- The `FaceDown` gate fired on 16 records, so this gate is exercised. Every one of them has `flags.facedown = true`
  and 1 to 4 face-down cards in an 8- or 9-card hand. All are in `run10_ckpt`: k=5 t=76, 77, 80, 81; k=7 t=63, 64,
  65; k=9 t=57, 58, 59, 61; k=15 t=46, 47, 48, 49, 50 (the test prints them). **These appear to contradict piece A's
  section 7** ("Face-down hands: none in the fixtures"; column 232 never differed). Pieces A and O should reconcile
  this. These records are also natural face-down instances for G9.
- Duplicate Discard `card_target`s in the table (where the later one wins), `draws == 0` (returns an error), a hand
  card without a base, and a non-ASCII name in the key: none of these occurred.
- Errors raised inside a drawn-hand trial (Illegal or NotPorted) are propagated, but none occurred.

For G9, a short deck (late in a round with a small deck) and the Tooth and Bell bosses at a drawn decision are the
cases worth recording or injecting.

## 4. Shared-file changes requested

None. `native.rs` already calls `memo.reset()` at reset, `memo.before_step` before the step when `a < len(table)`,
and `compute_discard_menu` with `cfg.discard_draws` after the bounds. These match Python's order.

## 5. Provenance

- Mac, `~/jru/native_obs/agents/D/`, Rust 1.98.1, release profile, default features (system allocator), jackdaw
  cb107f4 fetched from `~/jru/native_obs/jackdaw-src`. Fixtures: `~/jru/native_obs/data/fx1`.
- Test binary `D_discard-84c9df77160ff460`, sha256
  `a74896d0e6da08da0948337c8a21212fe4822681a99fb6c46539e242ea134fbc`. Lib unit-test binary (whole-crate run)
  `balatro_native-732680e6b5849dc8`, sha256 `0c0fff9fde5f6e4481349c8601cb40c90f7e1af2a971678853701f613456fa6d`.
  Both were built from the committed sources.
- No `.so` was built: piece D has no Python binding of its own. The pytest ran in the shared venv
  `~/jru/native_obs/venv`, read only.
- `cargo test --release` (the whole crate, with C merged): every test passes.
- Commands:
  `NOBS_FX_DIR=~/jru/native_obs/data/fx1 ./q.sh D bash -c "cd agents/D/wt/native && cargo test --release --test D_discard -- --nocapture --test-threads 1"`
  (add `NOBS_D_SCRATCH_SCORER=1` for the scaffolding scorer);
  `./q.sh D bash -c "cd agents/D/wt && ../../../venv/bin/python -m pytest -q tests/test_native_D_keep_sets.py"`.
