# shop09 build step 1: runtime facts (no code change)

Plan `notes/decisions/shop09_plan.md` section 7 step 1. Run 13 Nov 2026 on the Mac from a scratch clone of
`jackdaw-rust-upgrade` at d8f286d (`~/jru/shop09_work/dev`), official-wheel venv `~/jru/venvs/py-rust023` (jackdaw 0.2.3,
`_core.abi3.so` sha256 a952ccf3...). Script `step1_facts.py` (this folder), output `step1_facts.txt` (verbatim). Env: the
shop04c evaluation stack (`evaluate.make_env(honest_menu, discard_menu, actions=640, shop_actions)`), seed prefix S9F,
deals 909001-909096 (non-panel). States are reached with the engine's own actions plus the debug setters (`force_boss`,
which puts the Boss on deck at once, `debug_add`, `debug_set`) and snapshot edits (`to_dict` / `from_snapshot`) for the
counterfactual pairs. This is the evaluation route; the native route runs the same engine core (vendored cb107f4 =
0.2.3 + score API) and is checked against these states by H2 parity in the build, not here.

## A. Gate F lifecycle (each of The Wheel, The House, The Mark, The Fish)

| State | Phase | Blind key | Hand | Deck | Discard | F (key rule) |
|---|---|---|---|---|---|---|
| First in-blind observation | selecting_hand | the boss | 8 | 44 | 0 | on |
| Blind won: first observation | round_eval | "" | 0 | 52 | 0 | off |
| After cash-out | shop | "" | 0 | 52 | 0 | off |
| Loss under the boss: terminal observation | game_over | the boss (kept) | 7 | 44 | 1 | on |

- The first observation after a won gated blind has every card back in the draw pile (52), an empty discard pile and an
  empty blind key: gate F by the live key turns off there, with nothing left to hide. Matches Sol plan r2 finding 5.
- At a loss the blind key stays, so F stays on through the terminal observation (H1 transition fixture).
- Face-down counts at the first deal: The House 8 of 8; The Wheel 0 (1 in 7 per card); The Mark 0-3 (faces only); The Fish
  0 (it flips cards drawn after a play). F is on for the whole blind regardless, by design.
- **L4 reproduced:** under The House, discarding one face-down card (Queen of Hearts) set one new bit of the discard
  histogram `global[159:211]` (hist bits 0 -> 1).
- **Facing in other areas:** every deck and discard-pile CardView reports `face_down = False`, including the face-down
  card just discarded. The facing flag is meaningful only for hand (and joker) cards; gate F, not facing, has to cover
  discards, and the fail-closed check reads hand cards only.

## B. Disables

| Boss | Luchador sold in the blind | Chicot held when the boss is selected |
|---|---|---|
| each of the four | key kept, `disabled = true`, 0 face-down cards in hand after the sale (The House: 8 -> 0, The Mark: 1 -> 0) | key kept, `disabled = true`, 0 face-down cards at the deal |

The key stays after a disable, so gate F stays on (conservative, as the plan freezes it; the cards are face up). No
back-facing hand card appeared with F off in any state probed (the fail-closed raise would not have fired).

## C. One example per leak (official wheel, evaluation route)

| Leak | Counterfactual | Result |
|---|---|---|
| L1 | deal 909031, second decision of the Small blind (discard menu on 2 slots): reverse only the draw pile's order | `menu_discard` and `menu_discard_ratio` change (largest ratio change 0.542); the recomputation equals the live observation before the change |
| L2 | Amber Acorn forced, jokers Blueprint, Joker, Cavendish (all face down after the flip): permute the hidden order | best play's low/high preview 400, 720, 1200 or 560 depending on the hidden order |
| L3 | The House, all 8 hand cards face down: exchange one face-down hand card's base with an undrawn card of another rank | rank/suit tallies `hand_summary[28:45]` change; hand rows unchanged. Outs and proximity `global[227:232]` did not change here because the base encoder reads only face-up hand cards and none was face up; the H1 fixture needs a partly face-down hand (The Wheel or The Mark) to exercise them |
| L4 | section A | one new histogram bit from a face-down discard |
| L5 | a Stone in hand: its hidden base exchanged with a deck card of another rank | hand row columns 0, 2, 8 change (rank, nominal chips, face flag; the suit column 1 matched here because the two cards share a suit (both rows read 0.667)); with one Stone in the 44-card deck the rank tallies count 44 cards, so the Stone's base rank is counted |
| L6 | `times_played` 0 -> 3 on one hand card | hand row column 11 only changes (0.0 -> 2.0) |
| S9 | three seeded resets | after `reset(seed=909095)` the table generator equals a fresh `default_rng(909095)`; the same deal gives the same state, another deal another. The coupling to the deal is confirmed at runtime; whether it changes an observation needs an oversized table (H6 fixture) |

## D. Engine reads of a card's base (static grep of the vendored jackdaw-core, for the Stone audit in step 4)

The guarded accessors: `Card::get_id` returns None for a Stone unless Vampire drained it (`card.rs:918-923`); `is_suit` and
`flush_suits` return false/0 for a Stone (`card.rs:944-975`); `get_chip_bonus` reads only bonus + perma_bonus for a Stone
(`card.rs:987-995`); `is_face` is `get_id` in 11..13 OR Pareidolia (`card.rs:979-985`, the Midas path the plan names).
Direct `base` reads outside the accessors, to be classified in the step-4 audit: `blind.rs:237,240` (debuff by value or
nominal: rule fields of a challenge/boss rule), `consumables/hand.rs:157,227,234` and `consumables.rs:331,338,385`
(consumable effects, not in any preview the network sees), `round.rs:270` (Idol/Mail/Ancient-style targets: the pick skips
Stones, `round.rs:240-246`), `joker/batch_c.rs:392` (Raised Fist skips Stones), `run.rs:937,951`, `pools.rs:394`,
`flow.rs:427`. Callers of the accessors: hand_eval.rs 6, scoring.rs 5, joker batches a/b/c/d 2/8/22/6, blind.rs 3, flow.rs 4,
state.rs 2, cards.rs 1, round.rs 1.

## What this does and does not show

It confirms on the loaded official wheel each channel the audit found statically (L1-L6 and S9's seed coupling) and the
gate-F lifecycle the plan freezes. It does not measure how often the channels fire in panel games or whether the
shop04c policies use them. The native route is not exercised here.

## Addendum (same day, built-in advisor review): facing in the snapshot, and non-vacuous disable cases

`facing_probe.py` (this folder; it imports `step1_facts.py`), run the same way:
- **Raw `facing` in the snapshot**, The House after one face-down discard (deal 909002): hand 7 back + 1 front, deck 43
  front, discard 1 front. The discarded face-down card is stored `front` in the discard pile, and no deck card is
  `back`. So the engine's facing field, not only the CardView, marks hidden identities in the hand alone in these states;
  the native fail-closed rule reads hand cards, like the Python one.
- **Correction to section B:** for The Wheel (deal 909011) and The Fish (909014) the Luchador rows held no face-down card
  before the sale, so "each of the four" overstated what was shown. Non-vacuous cases: The Wheel, deal 909221, 2
  face-down cards -> 0 after the sale, key kept, disabled; The Fish, deal 909201, after one play 1 face-down card -> 0
  after the sale, key kept, disabled. Chicot rows are disables at selection (nothing is dealt face down). Each of the
  four bosses is now shown flipping its face-down cards up on a Luchador disable with the key kept (The House 8 -> 0 and
  The Mark 1 -> 0 in section B). These cases become H1 transition fixtures.
