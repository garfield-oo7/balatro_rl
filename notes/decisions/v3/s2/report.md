# v3 S2: the `v3` key and the public-information fixes (12-13 Dec 2026)

Builder: S2 subagent (Opus 5.5). Contract: `build_plan.md` 2.1, 2.3, check N1. Code: `public.rs` (v3 section),
`native.rs` (`augment_v2`'s v3 branch), `public_view.py` (v3 section), `hand_features.py` (`_augment_v2`).
Tests: `tests/test_v3_public.py`, `public::tests::v3_key_orders_follow_jackdaw`.

## One deviation from build plan 2.3 (the parent decides)

The plan un-zeroes the tallies, outs and the discard menu under a gated boss whenever no hand card is face down, and
defines the unseen pool as the draw pile plus the face-down hand cards. That leaks once a face-down card is
**discarded**: the real game keeps such a card in its "remaining" view (Lua `ability.wheel_flipped`,
`notes/decisions/rust_port/round29/facts/engine_facts.md` A1-A3), jackdaw has no such flag, and the draw pile alone then
gives the discarded card away by subtraction. Measured: with the plan's rule, the N1 states `house_discarded` and
`wheel_discarded` change `hand_summary` and `v3` when a discard-pile card is exchanged with a draw-pile card (a mutation
run of `test_n1_determinization`); with the rule below they do not.

Rule built (`public::hidden_mode` / `public_view.hidden_mode`):

| Mode | When | Tallies `hs[28:46]`, outs, `v3[104:120]` | HIST, proximity | Discard menu |
|---|---|---|---|---|
| OPEN | no hand card face down, no possible face-down discard | over the draw pile (v2's ungated path) | v2's ungated path | on (live `discards_left`) |
| POOL | a hand card face down, no discard yet this round under the live gated boss | over draw pile + face-down hand cards (`hs[45]` = pool size / 52) | zero | off |
| CONCEALED | live (not disabled) gated boss, `discards_used > 0`, discard pile not empty | v2's gate-F zeroing (`hs[45]` draw pile / 52, `v3[104:120]` 0) | zero | off |

A disabled boss (Chicot, Luchador) is OPEN: Lua's `Blind:disable` clears every `wheel_flipped`, so the draw pile is the
real remaining view and the discarded card is public. The shop09 H1 fixture `L4_house_discard_after_luchador` therefore
differs on v3 (`global` HIST, tallies, discard draws), on purpose; every other H1 fixture stays identical on v3.

Exact tracking of face-down discards (a per-round memo of discard-pile positions on both routes) would let CONCEALED
use the true pool. Not built: it adds wrapper state to both routes and to resume.

## Choices inside the contract

- Conditional jokers (Mail-In, Castle, Ancient, Idol, To Do List): shown while a copy is held, face down included (the
  player knows what it holds; Amber Acorn only hides the order). To Do List is a multi-hot over held copies. Obelisk and
  The Fool are not gated on holding them (played counts and the last Tarot/Planet are public run facts).
- Obelisk: multi-hot of the hand types with the highest `hands[].played` (ties all set, zero before any play); lead =
  (largest - second largest count, multiplicity counted) / 10, so a tie gives 0.
- Suit one-hots use jackdaw's encoder order (Hearts, Diamonds, Clubs, Spades); ranks 2..A; hand types `HAND_TYPES`.
- Skip tags show while that blind's state is `Select` or `Upcoming`. After a boss, cash-out rolls the next ante's tags
  before `reset_blinds`, so the shop shows the coming ante's tags (never stale ones).
- Active boss: only in `selecting_hand` and `round_eval` (the live blind persists into the shop). At round eval after a
  win jackdaw has already reset the live blind to the empty blind (key `""`), so the slice is zero there in practice;
  the ante's boss slice `v3[0:28]` still names it until cash-out (`test_round_end_under_a_gated_boss`).
- Round end under a gated boss: at round eval every card is back in the draw pile (OPEN leaks nothing); at the loss
  terminal the face-down card is still in hand (POOL). Both are N1 states.
- Python route reads the step's one snapshot (`rust_shop_state.snapshot_of(cache)`, shared with the shop rows). Cost on
  this box: about +2-5 ms per step (v2 10-13 ms, v3 15 ms; 146 steps, noisy). Evaluation route only.

## v2 features that read the deck, hand or discard pile (checked for face-down leaks)

| Feature | Reads | Under v3 |
|---|---|---|
| `hand_summary[28:46]` tallies | draw pile | mode table above |
| `global[230:232]` outs (encoder + v2 Stone recompute) | draw pile, face-up hand | mode table above |
| `global[159:211]` HIST | discard pile | zero in POOL and CONCEALED |
| `global[227:229]` proximity | face-up hand | zero in POOL and CONCEALED (plan) |
| `global[27]`, `[28]` pile sizes | counts | unchanged (counts are public) |
| `global[211:227]`, `[232]`, `hand_card`, scores, menus | face-up hand only (honest view) | unchanged |
| discard menu (`public_pool` draws) | draw pile | OPEN only |
| `owns_stone` (STONE_SUPPRESS) | every playing card | unchanged (whole set, swap-invariant) |
| TALLY_SUPPRESS (Steel/Stone Joker, Driver's License) | full-deck tallies in the scorer | unchanged (scores off with a face-down card) |
| joker rows | face-down joker: position only (encoder) | unchanged |

## What stays zero, and why

- `v3[28:56]` outside hand play and round eval; tags once a blind is played or skipped; pool slices when CONCEALED.
- Negative editions are not counted (`v3[112:115]` is foil, holo, polychrome as the plan lists).
- Every public fact the plan names was found on both routes (native `GameState`, Python `Game.to_dict()`).

## Checks run (Linux, 2 cores)

- N1: `tests/test_v3_public.py`, 25 states x 3 determinizations on both routes, plus parity, orders, H1 on v3 and
  lockstep from 7 injected states. Mutation runs (not committed): pool = draw pile only is caught in every POOL state;
  the plan's literal rule (no CONCEALED mode) is caught in `house_discarded` and `wheel_discarded` on every seed.
- golden_v12 (v1/v2 byte identity): this head's output is byte-identical (1,594 records) to the c9893ee78 output that the
  S3 builder produced in its own scratchpad (`golden_c98.jsonl`, sha256 36003d0b...), which is itself identical to its
  f25c27512 output. I did not build a base module myself.
- cargo test (`-p balatro_native`): 61 before, 62 after (the new order pin), 1 ignored.

## For the integrator

- `test_v3_parity.test_v3_is_v2_plus_shapes_native` is narrowed here (discard menu skipped; `global` and `hand_summary`
  skipped under a gated boss; the `v3` key must be non-zero). S1 rewrites the same test for the new shop keys and
  2,304 actions, so expect a merge conflict there; keep both changes.
- `tests/test_v3_public.py` builds its routes from `test_v3_parity.PyV3` / `NatV3` (so `V3_FLAGS` and `ACTIONS_V3`), and
  compares every key, so S1's new shop keys are covered by N1 once merged.
- `OBS_V3_VERSION` is left at 1 (v3 is unreleased); bump it at integration if the manifest should tell builds apart.
- `test_round30::test_worker_checks_admission_before_reset_and_before_cached_rows` fails in a fresh worktree because
  `runs/.../shop13c_s1/manifest.json` is absent (not the digest).
