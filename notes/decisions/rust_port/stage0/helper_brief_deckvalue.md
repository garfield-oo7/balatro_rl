# Helper brief: Stage 0 (iv) `deck_value` (shop C3) route against Python (prototype)

You are an Opus 5.5 helper on the jackdaw Rust 0.2.3 port (balatro_rl). Worktree:
`/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`. Write ONLY under
`notes/decisions/rust_port/stage0/deckvalue/`. Read-only elsewhere; no commits, pushes, installs. One process at a time,
at most 1 core, `OMP_NUM_THREADS=1`. Never use game seeds 100000-100299 or 200000-200029 (walk seeds 700101-700143). If
the harness refuses to write `deckvalue/report.md`, put the full report text in your final reply.

## Read first

- `notes/decisions/rust_port/stage0.md`, section "(iv) `deck_value` (C3): route and a predicted owner question" (the
  analysis you test), and "(iii)/(iv) shop C stage-1 boards on the pad route" (the route you extend).
- Python: `~/.t3/worktrees/balatro_rl/pre-rust-port/scripts/deck_value.py` (`apply_tarot`, `DeckValuation._score`,
  `value`, `tarot`), `scripted_shop.py:147-236` (`Valuation`, `_view`), `pure_score.py:134-155` (`scoring_view`);
  42404f6 `scoring.py:470-480` (the frozen tallies passed to jokers).
- Stage 0 code to reuse: `stage0/convert.py`, `stage0/board.py` (`shop_board`, `pad_card`, `seeded_rng`),
  `stage0/iii/shopboard_py.py` and `shopboard_rs.py` (the pattern: Python dumps per-sample per-combo totals, Rust rebuilds
  each sample as a board and compares). Walk tapes: `stage0/walks/tapes/w<seed>.jsonl.gz` (or `/tmp/jru/wb/`).
- Rust tallies are derived from the cards on the board (plan cites `game.rs:340-345`); Steel Joker, Stone Joker, Driver's
  License, Blue Joker, Erosion read them.

## Task

1. Python side: on the first shop state of 3 walk seeds, build `Valuation(raw, seed, n_hands=16, stage=1)` and a
   `DeckValuation`, and for each of The Chariot, The Tower, Strength, The Hanged Man, Death, The Empress, The Star, Cryptid
   (if valued) on chosen targets, dump per permutation the hand (pool indices -> sort ids, after the change, with removed
   cards skipped as `_score` does), the changed pool cards (converted dicts), and every structural combo's total, both
   before and after (`_score`'s exact loop). Held-joker sets: none; Steel Joker; Stone Joker; Driver's License (with
   enough enhanced cards to reach 16); Blue Joker; Erosion (with cards destroyed); Steel + Stone + Blue + Erosion together.
   Assert your dumped per-permutation bests equal `_score`'s output.
2. Rust side: the pad route with **enhanced pads** so that deck + hand reproduce Python's frozen pre-Tarot counts
   (Steel, Stone, enhanced count, deck length = Python's `deck_cards_remaining`, `starting_deck_size` offset for Erosion's
   `playing_cards_count`). Compare every combo's total.
3. Deliberately build the predicted failure: Steel Joker held, The Chariot on a hand card, no other Steel card in the pool
   (and the same with Stone Joker + The Tower). Show the plain route's mismatch, then test the **joker-parameter route**:
   on the Rust board, set the held joker's own `extra` to `extra x python_count / rust_count` (Steel Joker:
   `x_mult = 1 + extra x steel_count`; Stone Joker: `chips = extra x stone_count`; check how 0.2.3 computes them in
   `crates/jackdaw-core/src/joker/`). Report whether the totals are bit-equal for Python counts 0, 1, 2 and 3, and if not,
   by how much.
4. Count how often the failing condition arises in the real C3 visits of those seeds (states where a Tarot that adds Steel
   or Stone is valued while Steel Joker or Stone Joker is held), even if zero.

## Output

`deckvalue/report.md`: commands, cases, per Tarot x joker set: combos compared, equal; the failure construction and the
joker-parameter route's result per count; the count in real visits; what is exact and what is not. Plain short
sentences; label it a prototype. Final reply: a 10-line summary.
