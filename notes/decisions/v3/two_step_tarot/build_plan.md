# Build plan: card choice and card order on the A2 recipe (draft 3, 16 Dec 2026)

Status: draft 3, after the Astra + Neon council (`advisor/card_order_plan_{astra,neon}.md`, both 5/10) and a check of
every blocker against the code (`council_verification.json`: all hold, three only in part). Nothing is built or launched.
Items marked **(proposed)** wait on the owner. Plain names (owner, 16 Dec): No-AO baseline (B), Tarot targets (T),
Play order (O), Hand moves (M), Joker moves (J).

## Changes from draft 2 (council, verified)

| Blocker | Fix in this draft |
|---|---|
| Undo guard stored `(sort_id, to)`, which cannot tell which move undoes the last; the other card's reverse drag also restores the order | Guard stores the order before the last move (internal) and masks every `To` that recreates it |
| With 2 items, a second move can leave a `From` with no legal `To`; an all-false mask makes the policy sample uniformly over 2,304 indices and the dead end ends the game as a loss | `From(p)` offered only if a `To` survives, `Move` only if a `From` survives; an all-false mask raises on both routes |
| Sorts reset the move cap and allow a stall until truncation (reward 0) | Sorts count toward the move cap; the active sort mode is masked |
| A raw `sort_id` in the observation would reveal a face-down card's deck identity | The observation carries slot positions and the move count only |
| Death's swap-back after the last pick of a pack is illegal (the pack closes and the hand returns to the deck before the step returns); Arcana normal and jumbo packs are choose-1 | Restore only if the phase is still hand play or the pack with the same hand; re-find both cards by sort_id; test the closing pick |
| Cerulean Bell: the forced card counts toward a consumable's target limit; Aura must then be the forced card; Death can make two forced cards, and the engine checks only the first in hand order | T counts picks with the forced card, offers Aura under the Bell only on an editionless forced card, sends explicit targets that include it, and keeps it selectable as Death's source; O checks legality in the final order and masks `Next`/`PlayNow` that would break it |
| `V3Policy` sets every unrefed action to -1e8 in shop and pack phases, which would erase move entries; opening that gate in hand play would erase every play and discard | The -1e8 fill stays shop-and-pack only and only for shop-head types; new heads write their scores afterwards; T's hand-play rows are written without the fill |
| New per-action keys would be flattened into both trunks; the slot head adds play logits to sub-step indices | New keys join `ROW_KEYS`; one small flattened `pending` key; the slot head is off on sub-steps |
| `shop_cards` is zero outside shop and packs; A2 has 8 hand rows and 8 joker rows while hands reach 9-14 cards and jokers can exceed 8 | Under the flags, 32 hand rows in every phase and a 16-row joker key; pointers past them get a zero row and are counted |
| Recorders treat every step as an executed engine action; the score check would compare a new prediction with the previous hand's score | Each step reports whether it commits an engine action; recorders, counters and the score check run on the committing step only |
| Round-end selling without a flag changes the golden record | Behind its own flag (`--round-end-sell`), off by default |
| This branch's code digest is already `aa91023f`, not A2's `72f24886`, so `v3_eval` refuses A2's models here | The flag-off proof is the golden record on the new code plus A2's curve check on the A2 job copy; no A2 evaluation on the new copy |


## Goal

The network makes every in-game choice itself, including the ones A2 could not make: which hand cards a Tarot or
Spectral targets, the order played cards score in, the order of cards kept in hand, and the joker order. No script
chooses or changes a move (owner, 16 Dec; AGENTS.md "Joker order"). Each capability is its own arm, one change from a
common baseline, so a result says which change helped. The owner accepts a possible drop in win rate.

Owner decisions (`notes/decisions/v3/decisions.md`, rows of 16 Dec; `owner_scope.md`):
- arm T covers pack picks, held Tarots in hand play, Spectral targeting and logging;
- the agent may rearrange its hand wherever a hand is dealt (hand play, Arcana and Spectral packs), and its jokers;
- ordered picks and free moves are both built now, as separate arms, two side by side per night, on the first free
  nights after the L and S tests;
- AO is retired for every new arm, baseline and evaluation route.

Inputs (all beside this plan): `code_survey.json` (six readers and a critic), `scripted_play_audit.md`,
`joker_survey.md`, `move_share.md` (measured), `opportunity.md`.

## Engine facts the design rests on

jackdaw 0.2.3 (`jobs/v3a2/run/native/third_party/jackdaw/crates/jackdaw-core/src`), probes on the py-rust023 wheel. The
first three rows were re-read by the plan's author.

| Fact | Evidence |
|---|---|
| PlayHand takes hand indices; the engine sorts them by hand position, so played cards score left to right by position and the selection order is ignored. | `flow.rs:54-58, 422`; probe with Hanging Chad |
| Death copies the **rightmost** highlighted card (by position) onto the others. | `consumables/hand.rs:24-33` |
| Every draw re-sorts the whole hand by the sort mode (rank by default), so a manual order lasts only until the next play or discard. | `flow.rs:176, 225-247`; probe |
| Held cards score left to right; +Mult before xMult changes the result (Shoot the Moon Queen left of Baron King: 348 against 244). | `scoring.rs:435-514`; probe |
| Jokers score left to right; Blueprint copies the joker to its right, Brainstorm the leftmost; the order persists across phases and rounds (only Amber Acorn shuffles). | `scoring.rs:517-570`; `joker/mod.rs:299-310`; probe 117 vs 65 chips |
| No "move to slot" action; a move of d places is d neighbour swaps. Hand swaps are legal in hand play and packs with a dealt hand; joker swaps in every decision state. | `legal.rs:59-224`; `area.rs:768-772` (internal only) |
| Cerulean Bell's card is put first in the highlight and counts toward the target limit; it can be Death's source or target. | `action.rs:257-279` |

So every reorder is done by neighbour swaps through `Game::step`, inside the one agent step that asked for it: the
only reorder both routes (native training, Python evaluation on the official wheel) can do identically.

## Arms

All arms: A2's recipe (V3Policy, obs v3, 2,304 actions, gamma 0.99, GAE lambda 0.95, reward v3, visit cap 30,
max_steps 1000), training seeds 1-3, from scratch, **no AO**, and **selling allowed at round end** (proposed;
`--round-end-sell`, off by default; today dropped by compat edit e).

| Arm | Change from B | Flag (off by default) |
|---|---|---|
| **B** baseline (proposed) | A2 without AO and with round-end selling | none |
| **T** Tarot | targeting consumables chosen in steps; held Tarots described in hand play; logging | `--tarot-steps` |
| **O** order | order of played cards chosen in steps | `--ordered-play` |
| **M** hand moves | move a hand card in steps, in hand play and packs; sort buttons (proposed) | `--hand-moves` |
| **J** joker moves | move a joker in steps, in every decision state | `--joker-moves` |

B is needed because A2 trained and was scored with AO. Without AO, joker order in B, T, O and M is purchase order;
only J reorders jokers.

### One shape for every arm: a pending choice, entered from one table entry

```
Pending = None
        | Target { item: PackCard(i) | Held(j), picked: [hand_pos], min, max }    # T
        | Order  { combo: [hand_pos], picked: [hand_pos] }                          # O
        | Move   { area: Hand | Jokers, from: Option<pos> }                         # M, J
MoveGuard { order_before_last: Option<(area, [sort_id])>, moves_this_decision: u8 } # M, J (internal only)
reorder(area, permutation) = neighbour swaps through Game::step, in one agent step  # T (Death), O, M, J
```

- **Why moves are stepped too** (measured, `move_share.md`): flat move entries would crowd out the real choices. With
  5 jokers, 20 joker-move entries face 1 legal entry at round end, 9 in the shop and 7 at blind select; 56 hand moves
  face a median 14 in a Spectral pack. A near-uniform policy would spend 1.7 moves per shop decision before acting. One
  "Move" entry per area keeps the top-level share at one entry, the same fix T makes for Tarot combos. It also reaches
  hand cards past the 8th (9-14 cards occurred in 531 of 9,443 probe hand decisions).
- **State.** `Pending` and `MoveGuard` live in `WrapperState` as `Option` fields with serde `skip_serializing_if =
  None`: the golden record stays byte-identical with flags off, and the exact-resume compare covers them with flags on.
  Reorder swaps follow deterministically from the agent's indices, so resume replays them by replaying those indices.
- **Types.** New entries reuse action types (11, 14, 15-20) with new encodings, never types above 22, because
  `ActionType(t).name` runs on every step on the Python route.
- **Caps.** Sub-steps are agent steps (PPO transitions) but are not engine actions: they do not count toward
  `max_steps` 1000 or the 30-action visit cap, and the visit cap never fires mid-choice. Reorder swaps raise
  `max_steps` by their count, as AO's scripted swaps did (`native.rs:338`). So a game cannot be truncated by moves.
- **Legal finish.** A begin entry is offered only if a legal finish exists (Aura needs an editionless card; Death needs
  2 cards; the Bell's card counts toward the limit and may be Death's source; a pack hand with too few cards). There is
  no cancel step. Tests cover each case.

### Arm T: Tarot and Spectral targets in steps

- **Begin.** Each targeting consumable (15 Tarots; Talisman, Deja Vu, Trance, Medium, Cryptid, Aura) appears once, as a
  pack pick or a held use, instead of one entry per target combo.
- **Steps.** `Target(c)` for each legal hand card not yet picked, plus `Done` once `picked >= min`; auto-commit at
  `max`.
- **Death.** First pick = the card to change, second = the card to copy. If the copied card sits left of the changed
  card, the env moves it just right of it, applies Death, then moves it back, so held order is unchanged.
- **Network.** Target rows reuse the shop head: `shop_refs` row = [the item, targets picked so far, candidate], with a
  STEP column under the flag. In hand play the shop-head gates open under the flag, so the network sees which cards a
  held Tarot targets (removes the build-plan section 6 "scored by index" limit). No new per-card encoder.
- **Logging** (evaluation recorder only, new versioned streams): shop offers, the key of each Buy and Use, the targets
  of each use, and consumable uses and sales at blind select and round end.

### Arm O: ordered play

- After the agent picks a PlayHand combo of 2+ cards: `Next(c)` for each remaining selected card, plus `PlayNow` (keep
  the current order); the last card finishes it.
- On commit, the selected cards are permuted among their own slots (held cards stay put), then PlayHand is sent with
  the same indices. Hanging Chad keys on the first *scoring* card, so the readout counts ordered plays where the first
  pick scores.
- The 218 unordered combos, the slot head and the honest menus stay as they are; the score check compares the ordered
  play with its own expected score (menus model position order; to verify).
- **Network.** A small pointer head over `order_refs` (candidate card row, step one-hot, pooled picked rows, latent),
  written into the order indices instead of `action_net`; the slot head is gated off on sub-steps.

### Arms M and J: moves in steps, with guards

- **Entries.** One `Move hand card` entry in hand play and in Arcana and Spectral packs (M); one `Move joker` entry in
  every decision state with 2+ jokers (J). Then `From(p)` for each card or joker, then `To(s)` for each other slot.
  The move is d neighbour swaps. M also gets the two sort buttons (proposed), which set the sort mode of later draws.
- **Guards.** Every `To` that recreates the order before the last move is masked; `From(p)` is offered only if a `To`
  survives, `Move` only if a `From` survives. At most **items minus one** moves per decision (owner, 16 Dec: 7 for an
  8-card hand, k-1 for k jokers; draft 2 said 4), sorts included, after which `Move` and the sorts are masked until a
  non-move action; the counter resets on any non-move action. Moves used, and the last move as slot positions, go in
  the `pending` observation key so the masks stay Markov. shop08r's undos were all A-B-A loops inside capped visits
  (`joker_survey.md`); a two-move cycle (A to B, C to D, B to A) is still possible and is counted.
- **Network.** `move_refs` rows scored by a small head: card (32 hand rows, filled in every phase under the flag) or
  joker (16-row joker key under the flag) row, slot one-hot and occupant, latent.
- **Known limit (M).** The hand re-sorts at every draw, so held order must be set again before each play.

## Evaluation and tooling

- **Route (proposed).** Training runs on the native route, evaluation on the Python route. Neon: evaluate on the native
  route through a small adapter and build each arm once; Astra: keep both routes and parity. Verified: the native env
  has the data (its snapshot JSON equals the Python Game state at every step of an 18-step lockstep), but the recorders
  use about 21 Python-route objects, and the identity would record the native build instead of the official wheel.
  Proposed: build the adapter once, check it game for game against the Python route on the No-AO baseline, then build
  T, O, M and J once, natively. `v3_eval` forwards each new flag from the manifest and refuses a manifest flag it does not
  know (today it drops it silently, and ignores `joker_layer`).
- No-AO evaluation: a new arm `V3` (`scripted=False, money=False`) in `rust_scripted_shop.py`, chosen from the manifest;
  `ao_check.py` and `finalize_panel.py` accept a no-AO arm; tests that pin `V3AO1` (`test_ao_rule.py`, `test_v3_ao1.py`,
  `test_v3_eval.py`, `test_v3_integration.py`, `test_shop26c_eval.py`) updated (`joker_survey.md` section 3).
- V3_DEV n=1000 per copy, recorded, as A2.
- **Twins.** Every arm trains with `--schedule-steps 30000000` and stops at 15,040,512 steps, A2's checkpoint grid
  point, so all arms share seeds, schedule and deals. The flag-off proof is the golden record on the new code; A2's
  models cannot be evaluated on this code (digest `aa91023f` against A2's `72f24886`, `v3_eval.py:256-262`).
- **Readout,** pre-registered in a one-page hypothesis before launch, each arm against B: wins, mean blinds, Ante 5 Boss
  rate, games played per 15M steps and steps/s, truncations and visit-cap exits, and the behaviour the arm unlocks
  (T: targeting uses, Arcana openings; O: ordered plays whose first card scores, Hanging Chad and Photograph plays; M
  and J: moves per decision, immediate undos, two-move cycles, cap hits, held and joker order changes; J: Blueprint and
  Brainstorm placement).

## Checks before launch

- Golden record `golden_v123.py` byte-identical with every flag off (base: the A2 job copy and py-v3a2; 2,361 records,
  sha256 2246e65b...). B changes the recipe (no AO, round-end selling), not the flag-off code path.
- Policy-off identity: A2's V3Policy and the new class built from one seed give equal state dicts and logits on fixed
  v3 observations.
- Flag-on lockstep parity per arm; unit tests per sub-phase (Death both ways, Bell card, Aura filter, legal finish,
  visit cap mid-choice, undo mask, move cap); the minimum tests; one smoke per arm; a 10-minute speed trial with two
  arms side by side.

## Build order and nights (proposed; each night needs the owner's approval)

1. **B**: AO off in recipe and evaluation, round-end selling, no-AO tooling. Small; runs alone on the first free night.
2. **M and J**: the pending-move machine, guards, move head.
3. **T**: target steps, shop head in hand play, Death reorder, logging.
4. **O**: order steps, pointer head.

Then T + O on one night, M + J on the next (or three arms a night if the speed trial allows).

## Questions for the council (in order of cost)

1. Build every arm twice (native for training, Python for evaluation) plus parity, or move evaluation to the native
   route and build once?
2. Sub-steps under gamma 0.99: Astra: ordinary PPO steps (12 sub-steps weight later rewards by 0.886 and their GAE
   share by 0.48). Neon: gamma 1 on sub-steps, so moving a card costs no discount. **Proposed:** gamma and lambda 1 on
   steps that commit no engine action (a trainer change, used by every arm with sub-steps; B has none).
3. Loops: both reviewers say the guards bound waste but cannot stop every cycle (two disjoint swaps repeated restore the order without an immediate undo). Count cycles and cap hits in the readout.
4. Compare arms at equal steps (15M, this plan) or at equal games?
