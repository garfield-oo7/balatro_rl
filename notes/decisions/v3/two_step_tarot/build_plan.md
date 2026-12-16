# Build plan: card choice and card order on the A2 recipe (draft, 16 Dec 2026)

Status: draft for the advisor and the Astra + Neon council. Nothing is built or launched.

## Goal

The network makes every in-game choice itself, including the ones A2 could not make: which hand cards a Tarot or
Spectral targets, the order played cards score in, the order of cards kept in hand, and the joker order during a blind.
No script chooses or changes a move (owner, 16 Dec; AGENTS.md "Joker order"). Each capability is its own arm, one
change from a common baseline, so a result says which change helped. The owner accepts a possible drop in win rate.

Owner decisions this plan rests on (`notes/decisions/v3/decisions.md`, rows of 16 Dec; `owner_scope.md`):
- the Tarot arm covers pack picks, held Tarots in hand play, Spectral targeting and logging;
- the agent may rearrange its hand everywhere a hand is dealt (hand play, Arcana and Spectral packs), and its jokers;
- ordered picks and free moves are both built now; four treatment arms, two side by side per night, run on the first
  free nights after the L and S tests;
- AO is retired for every new arm, baseline and evaluation route.

## Engine facts the design rests on

From the code survey (`code_survey.json` beside this plan: six readers and a critic; jackdaw 0.2.3, `jobs/v3a2/run/native/third_party/
jackdaw/crates/jackdaw-core/src`, probes on the py-rust023 wheel):

| Fact | Evidence |
|---|---|
| PlayHand takes hand indices; the engine sorts them by hand position, so played cards score left to right by position and the selection order is ignored. | `flow.rs:52-60, 414-441`; probe with Hanging Chad |
| Held cards score left to right; +Mult before ×Mult changes the result (Shoot the Moon Queen left of Baron King: 348 against 244). | `scoring.rs:435-514`; probe |
| Death copies the **rightmost** highlighted card (by position) onto the others; target order is ignored. Seal Spectrals, Aura and Cryptid take one target. | `consumables/hand.rs:23-36, 58-63, 197-221` |
| Every draw re-sorts the whole hand by the sort mode, so a manual order lasts only until the next play or discard. | `flow.rs:152-180, 225-247, 357-391`; probe |
| There is no "move card to slot" action; a move of d places is d neighbour swaps. Swaps are legal in hand play and in any pack with a dealt hand; joker swaps are legal in every state. | `legal.rs:125-135, 200-215`; `area.rs:768-772` (internal only) |
| Hanging Chad retriggers the leftmost **scoring** card; Photograph keys on the first scoring face card. | `joker/batch_c.rs:171-176, 422-426` |
| A Cerulean Bell card is put first in the highlight and counts toward the target limit; it can be Death's source or target depending on position. | `action.rs:257-279`; `consumables/hand.rs:27-33` |

Consequence: every reorder must be done by neighbour swaps through `Game::step`, inside the one agent step that asked
for it. That is the only reorder both routes (native training, Python evaluation on the official wheel) can do
identically, without patching jackdaw.

## Arms

All arms: A2's recipe (V3Policy, obs v3, 2,304 actions, gamma 0.99, GAE lambda 0.95, reward v3, visit cap 30,
max_steps 1000), training seeds 1-3, from scratch, **no AO** in training or evaluation.

| Arm | Change from B | New flag (off by default) |
|---|---|---|
| **B** baseline | A2 without AO (no `--joker-layer ao1`; evaluation arm without the reorder) | none |
| **T** Tarot | targeting consumables chosen in steps; held Tarots described in hand play; logging | `--tarot-steps` |
| **O** order | order of played cards chosen in steps | `--ordered-play` |
| **M** hand moves | move any hand card to any slot, in hand play and in packs, with guards | `--hand-moves` |
| **J** joker moves | move any joker to any slot, in every phase, with guards | `--joker-moves` |

B is needed because A2 trained and was scored with AO; a treatment compared with A2 would change two things.

### Data shape: one pending-choice state machine, one move primitive

```
Pending = None
        | Target { item: PackCard(i) | Held(j), picked: [hand_pos], min, max }   # arm T
        | Order  { combo: [hand_pos], picked: [hand_pos] }                         # arm O
MoveGuard { last: Option<(kind, from_sort_id, to_slot)>, used_this_decision: u8 }  # arms M, J
reorder(area, permutation) -> neighbour swaps through Game::step, one agent step     # T (Death), O, M, J
```

- `Pending` and `MoveGuard` live in `WrapperState` as `Option` fields with serde `skip_serializing_if = None`, so the
  golden record is byte-identical with the flags off and the exact-resume compare covers them with the flags on.
- New table entries reuse existing action types (11, 14, 17-20) with new target encodings, never types above 22,
  because `ActionType(t).name` runs on every step on the Python route.
- Sub-steps are agent steps (PPO transitions). Engine swaps inside one agent step raise `max_steps` by the number of
  swaps, as AO's scripted swaps did (`native.rs:338`), so the 1000 cap keeps counting agent-visible engine moves.

### Arm T: Tarot and Spectral targets in steps

- **Begin.** Each targeting consumable (15 Tarots, Talisman, Deja Vu, Trance, Medium, Cryptid, Aura) appears once, as
  a pack pick or an in-hand use, instead of one entry per target combo.
- **Target steps.** Then entries `Target(c)` for each legal hand card not yet picked, plus `Done` once `picked >= min`;
  auto-commit at `max`. Masks handle the Bell's forced card, Aura's editionless filter and repeats. A legal finish
  always exists; there is no cancel step.
- **Death.** First pick = the card to change, second = the card to copy. If the copied card sits left of the changed
  one, the env moves it just right of the changed card, applies Death, then moves it back, so held order is unchanged
  (T stays one change).
- **Visit cap.** Target sub-steps do not count toward the 30-action visit cap, and the cap never fires mid-selection.
- **Network.** Target rows reuse the shop head: `shop_refs` row = [the item, targets picked so far, candidate], with a
  STEP column under the flag. For held Tarots in hand play, the shop-head gates open in hand play under the flag so the
  network sees which cards each use targets (removes the build-plan section 6 "scored by index" limit). No new
  per-card encoder.
- **Logging** (evaluation recorder only, new versioned streams): shop offers, the key of each Buy and Use, the targets of
  each use, and consumable uses and sales at blind select and round end.

### Arm O: ordered play

- After the agent picks a PlayHand combo of 2+ cards, order steps: `Next(c)` for each remaining selected card, plus
  `PlayNow` (keep the current order); the last card finishes it.
- On commit, the selected cards are permuted among their own slots (held cards stay put), then PlayHand is sent with
  the same indices.
- The 218 unordered combos, the slot head and the honest menus stay as they are. The score check compares the ordered
  play with a separate expected score (menus model position order; to verify).
- **Network.** A small pointer head over `order_refs` (candidate card row, step one-hot, pooled picked rows, latent),
  written into the order indices instead of `action_net`; the slot head is gated off on sub-steps.

### Arms M and J: free moves with guards

- **Entries.** `MoveHand(from, to)` for every pair (56 at 8 cards) in hand play and in Arcana and Spectral packs (M);
  `MoveJoker(from, to)` in every phase where the agent acts (J). Placed after PlayHand/Discard so indices 0-435 do not
  move. Sorts stay masked (moves cover them; owner to confirm).
- **Guards.** The move that exactly undoes the last move is masked; at most 4 moves per decision, after which only
  non-move actions stay legal; the counter resets on any non-move action. Moves used and the last move go in a small
  observation key, so the mask stays Markov.
- **Network.** `move_refs` (from, to) scored by a factored pair head: card (or joker) row at `from`, slot one-hot and
  occupant at `to`, latent.
- **Known limit (M).** The hand re-sorts at every draw, so held order must be set again before each play.

## Evaluation

- Training runs on the native route, evaluation on the Python route. Each arm is built on both, with a lockstep parity
  test with its flag on. `v3_eval` forwards each new flag from the manifest; a manifest flag it does not know is
  refused (today it is dropped silently).
- Evaluation arm without AO (`V3`, no reorder), recorded on V3_DEV n=1000 per copy, as A2.
- Twins: every arm trains with `--schedule-steps 30000000` and stops at 15,040,512 steps, A2's checkpoint grid point,
  so B and each treatment share seeds, schedule and deals. A2 at 15M is evaluated once on V3_DEV n=1000 with the new
  job copy, as a check that the flag-off path is unchanged (its first 200 deals must match the curve 37/600 game for
  game).
- Readout per arm against B, pre-registered in a one-page hypothesis before launch: wins, mean blinds, Ante 5 Boss
  rate, and the behaviour the arm unlocks (targeting uses and Arcana openings for T; ordered plays with Hanging Chad or
  Photograph for O; moves per decision, immediate undos, cap hits and held-order changes for M; joker moves per blind
  for J). Sub-steps change the number of games per 15M steps: report games and steps/s beside each other.

## Checks before launch

- Golden record `golden_v123.py` byte-identical with every flag off (base: the A2 job copy and py-v3a2; 2,361 records,
  sha256 2246e65b...).
- A policy-off identity test: A2's V3Policy and the new class built from one seed give equal state dicts and logits on
  real v3 observations.
- Flag-on lockstep parity for each arm; unit tests for each arm's sub-phase (Death both directions, Bell forced card,
  Aura filter, visit cap mid-selection, undo mask, move cap, stall test: the cap makes truncation by moves impossible).
- `test_ao_rule.py`, `ao_check.py`, `finalize_panel.py` updated for the no-AO rule.
- `notes/minimum_tests.md`, one smoke of the real job per arm, a 10-minute speed trial with two arms side by side.

## Build order and nights (estimates)

1. **B** (small: flag plumbing, no-AO evaluation arm, AO test updates). Can run on the first free night, alone or
   beside the first ready treatment.
2. **M and J** (shared move primitive, guards, pair head).
3. **T** (pending state, shop head in hand play, Death reorder, logging).
4. **O** (order sub-steps, pointer head).

Nights: B + M, then J + T, then O (or three arms a night if the speed trial allows). Each night needs the owner's
approval and runs 23:00-08:00 SGT on the MacBook under the launchd supervisor.

## Open for the council

1. Sub-steps under gamma 0.99: T adds about 0.2 per game, O up to 4 per hand, M and J up to 4 per decision. Count them
   as PPO steps (simple; dilutes the horizon) or skip discounting on them (one more change)?
2. One env implementation in Rust plus moving evaluation to the native route, or both routes plus parity (this plan)?
3. Is a 4-move cap with an exact-undo mask enough against two-move cycles (A to B, C to D, B to A)?
4. 15M steps at equal step count, or equal games, as the comparison point?
