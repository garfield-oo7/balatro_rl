# Piece B: the honest hand summary (`hand_summary`, 61 floats)

10 Nov 2026, Opus 5.5 sub-agent, branch `worktree-agent-abf06253b7387d450` (reset to `rust-native-obs` 16c23f3).
Spec: `../scratch/wrappers.md` 2.3 and 10; authority: the Python source.

## Result in one paragraph

`honest::hand_summary(game, phase, bounds, out)` reproduces the recorded `hand_summary` **bit for bit on all 3,688
fx1 records (0 differences)**, with the bounds taken from `fx.bounds` and the phase from `fx.state`. The records
cover bounds null (1,799), empty (3), and non-empty (1,886, of which 101 have low != high); a face-down hand card
(59 records: 56 in hand play, matching the recorder's `flags.facedown` count of 56 (37 run07_ckpt + 19
run10_ckpt); 53 of them with scored combos; 3 at game over); all hand cards face down (5); a
negative `f[0]` (3); and 393 records where the float32 suit tally differs from one rounding of `count/13`, so the
NEP 50 accumulation is tested, not assumed. A second test derives 2,008 face-down variants from the records (every
hand-play record with all its cards turned face down; every non-hand-play record with 1 to 8 cards turned face
down) and checks them against the value Python must give: 0 differences.

## 1. What was built

| Path | What |
|---|---|
| `native/crates/balatro_native/src/honest.rs` | `hand_summary` (frozen signature, pieces/A.md section 2), `draw_gaps` (public, over `&Card`s), `HAND_TYPES`, `N_FEATURES` |
| `native/crates/balatro_native/tests/b_fixtures.rs` | G1-B fixture test and the face-down variant test. Named `b_` (lowercase) so the test crate name stays snake case |

No shared file changed. `native.rs` already zeroes the array and calls `hand_summary(game, phase, bounds, &mut out)`.

## 2. Python replaced

| Python | Rust |
|---|---|
| `scripts/honest_view.py:126-145` `compute_honest_features` | `hand_summary` |
| `scripts/hand_features.py:90-98` `any_phase_hand` | `game.gs.areas.hand()` in every phase (`Game.hand` is the snapshot's `"hand"` area, `jackdaw/core/game.py:278`) |
| `scripts/hand_features.py:137-161` `features_from` | the `bounds.is_some()` block of `hand_summary` |
| `scripts/hand_features.py:118-134` `_rank_suit`, `deck_features` | `rank_suit`, `deck_features` |
| `scripts/hand_combos.py:66-76` `draw_gaps` | `draw_gaps`, read straight from the face-up hand cards (piece C's `card_key` not used) |
| `scripts/rust_view.py:39` `RANK_ID`; `hand_features.py:61-63` `HAND_TYPES`, `SUITS` | `Rank::id()` (2..14, the same map), `HAND_TYPES`, `types::SUITS` |

How each precision point is handled:

- **The draw pile.** `Game.deck` is `_cards("deck")` (`jackdaw/core/game.py:291`), the snapshot's `"deck"` area in
  list order (`snapshot.rs:740`), so `game.gs.areas.deck()`. Rank from `base.value`, suit from `base.suit` (a Stone
  card keeps both). A card with no base raises in Python (`RANK_ID[None]`); here `ObsError::Value` (unreachable:
  playing cards always have a base).
- **float32 tallies.** `f[28+r] += 0.25` and `f[41+s] += 1/13` add the float32-rounded addend in float32, card by
  card (NEP 50); `f[45] = len(deck)/52` in f64, rounded once.
- **Ratios.** `score/need`, `gap/5`, `len/52`, `hidden/8` through `pyint::py_truediv_i128` (Python int/int, any
  size), then `min(3.0, x)` as Python's `min` (x if x < 3.0, else 3.0), then one rounding to f32.
- **Ties.** Low pass: `best_score`/`best_type` and `best_per_type` change only on a strictly greater score, in the
  bounds' combo order; a type enters `best_per_type` only above -1 (`get(htype, -1)`). High pass:
  `max(high, get(htype, -1))`, keyed by the low hand type, as Python.
- **Types outside `HAND_TYPES`** still count for `best_score`/`best` but write no one-hot or per-type slot.
- **`phase` is unused**, as in Python: `compute_honest_features` reads only `bounds` (None outside hand play).
- **`f[60]`** counts `facing == Back` in the hand area in every phase.
- **All face down** in hand play: `bounds = (need, [])` gives a negative `f[0]`, `f[2] = 1`, `f[26] = f[27] = 1`,
  `f[46:60] = 0` (seen in 3 records, and in 1,889 derived variants).

## 3. Tests and numbers (Mac, release, jackdaw cb107f4)

`NOBS_FX_DIR=~/jru/native_obs/data/fx1 q.sh B cargo test --release --test b_fixtures -- --nocapture --test-threads 1`

| Test | Records | Differences |
|---|---|---|
| G1-B `b_fixture_hand_summary` | 3,688 (run07_ckpt 1,588, run07_rand_chain 284, run10_ckpt 1,532, run10_rand_chain 284); snap_err 0, no raw 0 | 0 |
| `b_face_down_variants` | 1,889 hand-play records with every hand card turned face down and bounds `(need, [])`; 119 non-hand-play records with a hand, cards turned face down | 0 |

G1-B coverage: by phase blind_select 428, selecting_hand 1,889, round_eval 303, shop 900, pack_opening 68,
game_over 100. Bounds null 1,799, empty 3, non-empty 1,886 (low != high in 101). Face-down card in hand 59
(selecting_hand 56, game_over 3); 53 of them with scored combos, so `draw_gaps` over the face-up subset is tested;
all face down 5; negative `f[0]` 3. Float32 suit tally != `f32(count/13)` in 393 records.

The variant test's expected value: with every card face down, Python's `score_bounds` returns `(need, [])`
(`honest_view.py:110-111`) with `need` unchanged, so the recorded vector changes only in `[0:28]`, `[46:60]` and
`[60]`; outside hand play bounds stay None and only `[60]` changes. These expectations come from reading the
Python, not from running it.

Full `cargo test --release` on the B worktree: all suites pass (lib 2, b_fixtures 2, base_fixtures 3, base_g0 2,
nprng_vectors 1). `cargo clippy --release --all-targets` finished; none of its warnings is in B's files (the
two it reports are in the lib, outside B).

Provenance: test binary `agents/B/target/release/deps/b_fixtures-f4c39ea6ceefc7c0`, sha256
`6ba246052cf545cf449f13a58c37afd8e048ad9fa9cf95574cea9d71640a6253`, rustc 1.98.1, jackdaw cb107f4d17, rebuilt from commit 24c2439 (same hash as 35ede9c). No `.so` was
built: B has no Python surface of its own, and `NativeEnv` cannot run until piece E's table lands, so no
`tests/test_native_B*.py` was written.

## 4. Branches the fixtures did not exercise

- A hand type outside `HAND_TYPES` (jackdaw names only these 12; the guard is kept as in Python).
- A score or need at or above 2^53 (the `BigInt` path of `py_truediv_i128`; Red Deck White Stake stays far below).
- A deck or hand card with no `base` (the error path).
- Partial face-down hands outside hand play other than at game over, in the recorded data (covered only by the
  derived variants).

## 5. For the coordinator

- **Correction to pieces/A.md section 7** ("Face-down hands: none in the fixtures"): fx1 has 59 records with a
  face-down hand card (56 in hand play) and 5 with every hand card face down. Column 232 never differed because no
  face-down state also held a debuffed card, not because face-down states are missing. Piece O and piece C can use
  these records.
- Requested shared-file changes: none.
- Fixture requests: none blocking. Useful for the end-to-end gate: a recorded state at game over or in the shop with
  face-down hand cards and a non-empty deck (to confirm the hand area outside hand play in a real run, not only in
  derived variants).
