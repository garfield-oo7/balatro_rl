# Build plan: card choice and card order on the A2 recipe (draft 4, 16 Dec 2026)

Status: draft 4, written about 19:30 SGT. Nothing is built or launched. It applies the owner's decisions of 16 Dec,
about 19:15 SGT (`notes/decisions/v3/decisions.md`, rows dated 16 Dec). It also applies every council blocker that
`council_verification.json` confirmed, except the `--round-end-sell` flag, which the owner dropped. Where this plan
and a 16 Dec row disagree, the row wins. Items marked "(proposed)" are this plan's own rules and wait on review.

Changes since draft 3:
- Plain names replace arm letters: No-AO baseline, Tarot targets, Play order, Hand moves and Joker moves.
- The No-AO baseline is A2's recipe with AO off and nothing else. Round-end selling is out of scope.
- Move caps (owner, about 19:25 SGT): cards plus two per decision for every hand size (10 for an 8-card hand), and
  jokers plus five for Joker moves (10 with 5 jokers). Sort buttons are part of Hand moves and count as moves.
- Going back to an earlier order: blocking a move straight back stands until the owner picks a rule; simulations of
  four rules are in `move_rule_sim/` (see "Guards").
- Every version and the No-AO baseline train to 30M steps, as A2 did (owner, about 19:25 SGT).
- Joker moves runs with no AO, like every other version.
- Scored menus stay as advice the network weighs.
- The body is rewritten as one spec. The draft-2 fixes now sit in the sections they change. Open points are listed in
  "Open: owner" at the end.

## Goal

The network makes every in-game choice itself, including the ones A2 could not make:
- which hand cards a Tarot or Spectral card targets,
- the order in which played cards score,
- the order of the cards kept in hand,
- the order of the jokers.

No script chooses or changes a move (owner, 16 Dec, and AGENTS.md "Joker order"). Each capability is its own
version, one change from a common baseline, so a result says which change helped. The owner accepts a possible drop
in win rate.

Owner decisions that set the scope (`decisions.md`, 16 Dec, and `owner_scope.md`):
- Tarot targets covers pack picks, held Tarots in hand play, Spectral targeting and logging.
- The agent may rearrange its hand wherever a hand is dealt (hand play, Arcana packs and Spectral packs). It may
  rearrange its jokers in every decision state.
- Ordered picks (Play order) and free moves (Hand moves, Joker moves) are both built now, as separate versions. Two
  run side by side per night, on the first free nights after the L and S tests, each night with the owner's approval.
- AO (the scripted joker reorder at shop exit) is retired for every new version, baseline and evaluation route.
- The scored menus stay. They show the network the score each play would make, and the network weighs that advice
  with learned weights. A version without them is a later test.

Inputs, all beside this plan: `code_survey.json` (six readers and a critic), `scripted_play_audit.md`,
`joker_survey.md`, `move_share.md` (measured), `opportunity.md`, `council_verification.json`. The council reviews
are `notes/decisions/advisor/card_order_plan_astra.md` and `card_order_plan_neon.md` (both 5/10 for draft 2).

## Engine facts the design rests on

jackdaw 0.2.3. Paths that start with `jackdaw-core/` are under
`jobs/v3a2/run/native/third_party/jackdaw/crates/`. Bare `.rs` names without a prefix are our code, under
`native/crates/balatro_native/src`. Probes ran on the py-rust023 wheel. The first three rows were re-read by the
plan's author. The others come from the surveys and `council_verification.json`.

| Fact | Evidence |
|---|---|
| PlayHand takes hand indices. The engine sorts them by hand position, so played cards score left to right by position and the selection order is ignored. | `jackdaw-core/src/flow.rs:54-58, 422`; probe with Hanging Chad |
| Death copies the **rightmost** highlighted card (by position) onto the others. | `jackdaw-core/src/consumables/hand.rs:24-33` |
| Every draw re-sorts the whole hand by the sort mode (rank by default), so a manual order lasts only until the next play or discard. | `jackdaw-core/src/flow.rs:176, 225-247`; probe |
| Held cards score left to right. +Mult before xMult changes the result (Shoot the Moon Queen left of Baron King: 348 against 244). | `jackdaw-core/src/scoring.rs:435-514`; probe |
| Jokers score left to right. Blueprint copies the joker to its right, Brainstorm the leftmost. The order persists across phases and rounds. Only Amber Acorn shuffles it. | `jackdaw-core/src/scoring.rs:517-570`, `joker/mod.rs:299-310`; probe 117 against 65 chips |
| There is no "move to slot" action. A move of d places is d neighbour swaps. Hand swaps are legal in hand play and in packs with a dealt hand. Joker swaps are legal in every decision state. | `jackdaw-core/src/legal.rs:59-224`, `area.rs:768-772` (internal only) |
| Our action table lists joker swaps only in hand play and the shop, and masks every idle type (15-20). | `table.rs:162, 174-187`, `is_idle` at `table.rs:70`; Python twin `compat_env.py:175-177`, `balatro_wrappers.py:346-351` |
| The sort buttons are legal only in hand play. A repeated sort is legal and changes nothing. | `jackdaw-core/src/action.rs:368-372` |
| Cerulean Bell's forced card is put first in the highlight and counts toward a consumable's target limit. It can be Death's source or target. Aura needs exactly one highlighted card with no edition. | `jackdaw-core/src/action.rs:257-279`, `consumables.rs:241-250, 278-287` |
| Death copies the forced flag, so two forced cards can exist. The engine checks only the first forced card in hand order. | `jackdaw-core/src/consumables.rs:390-393`, `action.rs:331-340` |
| The last pick of a pack closes it and returns the hand to the deck before `Game::step` returns. Arcana normal and jumbo packs and Spectral normal packs are choose-1. Only mega packs are choose-2. | `jackdaw-core/src/packs.rs:258-272, 297-330`, `action.rs:215-228` |
| Entering the round-end state fixes the cash-out, interest included, before the agent can act. `CashOut` pays that stored amount. | `jackdaw-core/src/flow.rs:630-636`, `round.rs:322-355`, `shop.rs:30-31` |

So every reorder is a series of neighbour swaps sent through `Game::step`, inside the one agent step that asked for
it. This is the only reorder that the training route (native Rust) and the evaluation route (Python on the official
jackdaw wheel) can both do identically.

## Common recipe

Every version uses A2's recipe: V3Policy, obs v3, 2,304 actions, gamma 0.99, GAE lambda 0.95, reward v3, visit cap
30, max_steps 1000. Each trains from scratch on training seeds 1-3, with AO off. The reward is unchanged.

- **Gamma** is the discount. A reward that arrives one agent step later counts 0.99 times as much.
- **GAE lambda** sets how far back a reward's credit spreads when the trainer scores each action.
- **Visit cap.** A shop or pack visit allows at most 30 actions. Then the env forces the exit
  (`obscompat.rs:99-101`).
- **max_steps.** The env truncates the game after 1,000 engine steps.

| Version | Change from the No-AO baseline | Flag (off by default) |
|---|---|---|
| No-AO baseline | none (A2's recipe with AO off) | none |
| Tarot targets | targeting consumables chosen in steps, held Tarots described in hand play, logging | `--tarot-steps` (T) |
| Play order | order of played cards chosen in steps | `--ordered-play` (O) |
| Hand moves | move a hand card in steps, in hand play and packs, plus sort buttons | `--hand-moves` (M) |
| Joker moves | move a joker in steps, in every decision state | `--joker-moves` (J) |

Without AO, joker order is purchase order in every version except Joker moves.

## One shape for every version: a pending choice

Each new choice starts from one table entry (the begin entry) and then runs over several agent steps. Between them
the env holds a pending choice:

```
Pending = None
        | Target { item: PackCard(i) | Held(j), picked: [hand_pos], min, max }    # Tarot targets
        | Order  { combo: [hand_pos], picked: [hand_pos] }                          # Play order
        | Move   { area: Hand | Jokers, from: Option<pos> }                         # Hand moves, Joker moves
MoveGuard { order_before_last: Option<(area, [sort_id])>, moves_this_decision: u8 } # internal only
reorder(area, permutation) = neighbour swaps through Game::step, in one agent step
```

**Why moves are stepped too** (measured, `move_share.md`). Flat move entries, one per (card, slot) pair, would crowd
out the real choices. With 5 jokers, 20 joker-move entries face 1 legal entry at round end, 9 in the shop and 7 at
blind select. 56 hand moves face a median 14 legal entries in a Spectral pack. One "Move" entry per area keeps the
top-level share at one entry. It also reaches hand cards past the 8th. Hands of 9-14 cards occurred in 531 of 9,443
probe hand decisions.

**Decisions, sub-steps and committing steps.** The rest of the plan uses these words.
- A *game action* is anything that is not a move: play, discard, buy, sell, reroll, pick, use, skip, cash out, next
  round. A *decision* runs from one game action to the next.
- A *sub-step* is an agent step (one PPO transition, one sample from the policy) that sends no game action. The
  sub-steps are a begin entry, `Target`, `Next`, `Move`, `From`, `To`, and the sort buttons.
- A *committing step* sends the agent's game action to the engine. It is the last `Target` or `Done`, the last `Next`
  or `PlayNow`, or any ordinary entry.
- Two kinds of sub-step still change the engine state. A `To` step runs neighbour swaps, and a sort button is an
  engine action. This plan treats both as sub-steps for gamma and `max_steps` (proposed). Whether they count toward
  the visit cap goes to the council (see "Step accounting").

**What a step reports.** On a sub-step the env sets `info["substep"]`. A committing step reports the game action the
engine ran: its type, its item and its targets. The recorders read that report, not the table entry the agent
picked. The last `Target` or `Next` step reuses an action type whose entity target is a hand position, so the table
entry would mislead them (both council reviews).

**Step accounting:**
- Sub-steps do not count toward `max_steps` 1000 (open: owner). Reorder swaps and sorts raise `max_steps` by their
  count, as AO's scripted swaps did (`native.rs:338`).
- Visit cap rule (proposed, for the council). Inside a shop or pack visit, sub-steps that send nothing to the engine
  (begin entries, `Target`, `Move`, `From`) do not count toward the visit cap of 30. The cap never fires in the middle
  of a pending choice. A step that commits an engine action counts. Read as worded, a joker `To` in the shop changes
  the engine state and so would count, which makes the visit cap a second bound on shop moves. The council should
  say whether `To` counts.
- With both rules, a game cannot be truncated by moves alone.

**State.** `Pending` and `MoveGuard` live in `WrapperState` as `Option` fields with serde `skip_serializing_if =
None`. With every flag off, the golden record stays byte-identical. The golden record is a recorded replay of fixed
deals whose hash must not change (`golden_v123.py`). With a flag on, the exact-resume compare covers both fields.
Reorder swaps follow from the agent's indices, so resume replays them by replaying those indices.

**Observation.** Under any new flag, and only then, the observation gains one small flattened `pending` key on both
routes. It holds the sub-step kind as a one-hot (a vector with a 1 in the slot for the kind and 0 elsewhere), the step
index, the count picked, the moves used this decision, and the last move as slot positions. For Hand moves and Joker
moves it also holds the memory numbers (owner, 17 Dec about 02:50 SGT): the best play score of the scored menu before
the last move, and the best such score seen in this decision. They inform only; no move is masked by score. With the flags off the
observation is unchanged. The key keeps the masks Markov, meaning the network can see everything the mask depends on.
It never holds a raw `sort_id`. In Red Deck a `sort_id` maps to the card's place in the sorted deck template, so it
would reveal a face-down card (`jackdaw-core/src/run.rs:637-657`).

**Action types.** New entries reuse action types 11, 14 and 15-20 with new encodings, never types above 22, because
`ActionType(t).name` runs on every step on the Python route.

**Legal finish.** A begin entry is offered only if a legal finish exists. Examples: Aura needs an editionless card,
Death needs 2 cards, the Bell's card counts toward the limit, and a pack hand can have too few cards. There is no
cancel step. A mask with no legal entry raises an error on both routes. Without that check, sb3-contrib samples
uniformly over all 2,304 indices in training (a dead end and a loss) and takes index 0 in greedy evaluation.

**Network wiring.** The network computes one shared summary of the observation (the latent). Small heads, each a
small network, turn it into a raw score (a logit) for each table entry. Rules for every version:
- `V3Policy` sets every action without a `shop_refs` row to -1e8 in shop and pack phases (`v3_policy.py:211-216`).
  That fill stays shop-and-pack only, and only for the shop-head types. Each new head writes its scores after the
  fill. Opening the fill in hand play would erase every play and discard.
- New per-action keys (`order_refs`, `move_refs`, any target key) join `ROW_KEYS` (`v3_policy.py:47`). Otherwise
  both trunks would flatten them as plain inputs, 2,304 times the row width.
- The slot head adds play and discard logits to indices 0-435 in hand play (`slot_head.py:63-77, 118-133`). It is
  switched off on sub-steps, using the `pending` key.
- `shop_cards` is all zeros outside the shop and packs (`shop.rs:851-853`, `rust_shop_view.py:396-397`). A2 has 8
  hand rows and 8 joker rows (`v3_shapes.py:13`). Under any new flag, the env fills 32 hand rows in every phase and
  adds a 16-row joker key. A pointer past those rows gets a zero row and is counted. With every flag off, the zero
  path stays.

## Tarot targets (`--tarot-steps`)

**Begin.** Each targeting consumable appears once, as a pack pick or a held use, instead of once per target combo.
Targeting consumables are the 15 Tarots with a target limit (Magician, Empress, Hierophant, Lovers, Chariot, Justice,
Strength, Hanged Man, Death, Devil, Tower, Star, Moon, Sun, World) and the Spectrals Talisman, Deja Vu, Trance,
Medium, Cryptid and Aura. Today a pack pick is one flat entry per (card, target combo), 8 to 92 entries per Tarot on
an 8-card hand (`opportunity.md`).

**Steps.** `Target(c)` for each legal hand card not yet picked, plus `Done` once enough cards are picked. The choice
commits by itself when the maximum is reached.

**Death.** The first pick is the card to change and the second is the card to copy. The engine copies the rightmost
card. So if the copied card sits left of the changed card, the env moves it just right of the changed card, applies
Death, then moves it back. Held order is then unchanged.
- The env restores the order only if, after Death, the phase is still hand play or the same pack with the same hand.
  That covers a held use and the first pick of a mega pack. After the last pick of a pack, the hand has gone back to
  the deck and a swap would be illegal.
- The env finds both cards again by `sort_id` after moving the source, rather than reusing indices.

**Cerulean Bell.** The Bell forces one card into every highlight during its blind. It affects held uses in hand play,
not pack picks (`jackdaw-core/src/blind.rs:390-410`). The forced flag clears at round end (`round.rs:221`).
- Picks are counted with the forced card included. The set of picked cards plus the forced card must lie between the
  minimum and the maximum.
- Aura is offered under the Bell only when the forced card has no edition. Its one target is then the forced card.
- The env always sends explicit targets that include the forced card.
- The forced card stays selectable as Death's source or target. Death's two picks must then include it. If the first
  pick is another card, the second pick offers only the forced card.

**Network.** Target rows reuse the shop head. The `shop_refs` row holds [the item, targets picked so far, candidate],
with a STEP column under the flag. In hand play the env fills `shop_base`, `shop_cards` and `shop_refs` for held
Use and Target entries. The rows are written into the logits without the -1e8 fill, so PlayHand and Discard keep
their scores. The network then sees which cards a held Tarot targets, which removes the old "scored by index" limit.
No new per-card encoder.

**Logging** (evaluation recorder only, new versioned streams): shop offers, the card key of each Buy and Use, the
targets of each use, and consumable uses and sales at blind select and round end. These close the gaps listed in
`opportunity.md`.

## Play order (`--ordered-play`)

**Steps.** After the agent picks a PlayHand combo of 2 or more cards, it gets `Next(c)` for each selected card not
yet ordered, plus `PlayNow`, which keeps the current order for the rest. Ordering the last card finishes the choice.

**Commit.** The env permutes the selected cards among their own slots. Held cards stay put. The env then sends
PlayHand with the original indices, straight to the engine. The commit therefore does not depend on whether the
combo survives a fresh subsample of the 218 play combos (`table.rs:32, 117`).

**Cerulean Bell.** The env checks legality in the final order. It masks each `Next` and `PlayNow` whose completed
order would leave the first forced card in hand order unselected. Example: hand [forced copy, forced source, X],
play slots 0 and 2. Putting X first moves the source to slot 1 as the first forced card, outside the play, and the
engine refuses the play.

**Kept as they are:** the 218 unordered combos, the slot head on top-level steps, and the scored menus.

**Score check.** `Pending::Order` keeps the original combo. The check runs on the committing step. It keys on that
combo and computes the prediction after the swaps, before PlayHand, on both routes. The menus model position order.
Where they cannot model the chosen order, the ordered play goes in its own counter, not in the mismatch count.
`tests/test_pure_score.py:281` and `tests/test_rs_c2_inplay.py:36` require zero unexplained mismatches.

**Readout.** Hanging Chad keys on the first *scoring* card, so the readout counts ordered plays whose first pick
scores.

**Network.** A small pointer head over `order_refs`. Its input is the candidate card's row, a one-hot of the step,
the pooled rows of the cards already picked, and the latent. It writes into the order indices instead of
`action_net`.

## Hand moves (`--hand-moves`)

**Entries.**
- One `Move hand card` entry in hand play and in Arcana and Spectral packs.
- After `Move`: `From(p)` for each card, then `To(s)` for each other slot. The move is d neighbour swaps.
- In hand play, the two sort buttons (sort by rank, sort by suit). They set the sort mode for later draws and count as
  moves. The button for the active sort mode is masked. Sorts are legal only in hand play, so packs have no sort
  buttons.

**Guards:**
- Going back to an earlier order (open: owner, about 19:25 SGT). The owner wants the agent to be able to undo a worse
  try without being able to return to orders it already left. Four rules are being simulated (`move_rule_sim/`):
  (a) block a move straight back; (b) block every order already tried, the starting order always allowed; (c) no
  repeated order at all; (d) undo allowed back along the current path, an undone order blocked for the rest of the
  decision. Owner, 21:20 SGT: rule (d) is locked for Joker moves (`move_rule_sim/README.md`); for Hand moves too
  (owner, 17 Dec about 00:30 SGT). Rule (a) below is replaced by (d) for both; the guard text is rewritten when Hand moves is built.
- Moving straight back is blocked (owner, 16 Dec, about 19:15 SGT). The guard stores the order before the last move and masks every
  `To` that would recreate it. This also catches the other card's reverse drag: after moving A right past B, moving B
  right past A restores the order too. A sort that would recreate that order is masked as well (proposed). The stored
  order clears at every game action, with the move counter (proposed). Allowing try-and-revert is a possible later
  version.
- `From(p)` is offered only if some `To` survives for it, and `Move` only if some `From` survives. With 2 cards, one
  move leaves no legal second move, so `Move` is masked.
- Move cap: at most cards plus two moves per decision, sorts included, for every hand size (owner, 16 Dec). That is
  10 for an 8-card hand and 16 for 14 cards. At the cap, `Move` and the sorts are masked until
  the next game action. The counter resets at every game action.
- The guard cannot stop every loop. Two moves on different pairs, repeated, restore the order without a straight
  move back. The readout counts these cycles.

**Network.** A small move head scores `move_refs` rows. Each row holds the card row (from the 32 hand rows), a
one-hot of the slot and its occupant, and the latent. It writes after the -1e8 fill, including the `Move` entry
itself. The new entries pass the idle masks explicitly (`table.rs:300-310`, `balatro_wrappers.py:346-351`).

**Known limit.** The hand re-sorts at every draw, so a held order must be set again before each play.

## Joker moves (`--joker-moves`)

Joker moves uses the Hand moves machine, guards and move head. Only the differences are listed here.
- One `Move joker` entry in hand play, the shop and blind select, whenever 2 or more jokers are held (owner, 17 Dec
  about 02:57 SGT). Not at round end and not inside an opened pack: no joker effect there depends on order, and the
  next shop or blind select comes before it matters. Blind select is included because Ceremonial Dagger fires when a
  blind is selected, and blind select can come without a shop (the first blind, after a skip, a tag's joker or
  Buffoon pack). Today the table lists joker swaps only in hand play and the shop.
- No sort buttons.
- Move cap: 10 or twice the jokers held, whichever is higher (owner, 17 Dec about 02:57 SGT; replaces jokers plus
  five). 10 with 5 jokers, 16 with 8. Under rule (d) the mask ends a decision earlier with 2 or 3 jokers.
- Rule (d) stays as locked, with no score-reading fix for its undo trap (owner, 17 Dec about 02:50 SGT, after the
  Opus and Neon discussion, `notes/decisions/advisor/move_rule_discussion_neon.md`). Neon preferred no mask.
- The move head's row holds the joker row from the 16-row joker key.
- No AO anywhere. Joker order changes only through the agent's own moves.
- In shop08r, the earlier joker-swap test, every undo was an A-B-A loop inside a visit that hit its cap
  (`joker_survey.md`). The straight-back mask targets that pattern.

## No-AO baseline

A2 trained and was scored with AO. Every new version runs without AO, so A2 is no longer a one-change comparison.
The No-AO baseline is A2's recipe with AO off and nothing else (owner, 16 Dec). It is built now and trained on the
first free night after the L and S tests, with the owner's approval. It has no sub-steps.

Training: drop `--joker-layer ao1` from the A2 launch (`notes/decisions/v3/ablation_a2/env.sh:38`). No v3 check
requires the flag (`train_ppo_baseline.py:746-750`). The flag-off code path does not change, so the golden record
holds.

Evaluation tooling, from `joker_survey.md` section 3:
- `rust_scripted_shop.py`: add an arm `V3 = dict(scripted=False, money=False)` (`:167`) and put it in `V3_ARMS`
  (`:174`).
- `v3_eval.py`: `ARM = "V3AO1"` is hard-coded (`:57`), and `ENV_ARGS` (`:187-188`) ignores `joker_layer`, so a no-AO
  copy would be evaluated with AO1 without warning. Pick the arm from the manifest, and refuse a mismatch.
- `ao_check.py` and `finalize_panel.py`: a no-AO arm fails with "zero AO firing rows" (`ao_check.py:78-79`), and
  finalize refuses it (`finalize_panel.py:148`). Built (16 Dec): a `V3` output is checked for the opposite, no AO
  firing and no scripted swap, so a no-AO arm is held to its own rule rather than exempted.
- Built (16 Dec, `0ba35a90`): every v3 run writes the `artifacts.jsonl` ledger, joker layer or not. Before, only a run
  with `--joker-layer` wrote it, and A2's supervisor needs it to verify checkpoints, resume and start the evaluation.
- Known gap: a No-AO manifest has no first-deal record (`train_ppo_baseline.py:1188` needs the joker layer). The
  hypothesis either accepts that or adds a small callback.
- Tests that pin `V3AO1` are updated: `test_ao_rule.py:72,77,87`, `test_v3_ao1.py:287-288`,
  `test_shop26c_eval.py:193`, `test_v3_eval.py:35,86,384-391` and `test_v3_integration.py:74`. AGENTS.md "Joker
  order" says the build that retires AO updates these tools and tests.

Out of scope: selling at round end. Compat edit (e) stays (`table.rs:194-196`, `compat_env.py:320-321`), and no
`--round-end-sell` flag is built. The owner judged it unimportant at White Stake, because the cash-out is fixed on
entering the round-end state (see "Engine facts"). A joker sold before the shop could reappear in the next shop,
which matters only for Perishable jokers at Orange Stake and above (owner, 16 Dec).

## Evaluation and tooling

**Route** (decided, owner 16 Dec, about 21:00 SGT, `decisions.md` row "Evaluation route"). Training runs on the
native route. New versions are scored on the native (Rust) route only, through an adapter that feeds the same
recorders. Before that, the adapter is checked once, game for game, against the Python route on the No-AO baseline.
The Python scoring route is retired for new work; old results keep it.
- Engine upgrade to jackdaw 1.3.0, with both routes upgraded before that check:
  `notes/decisions/upstream/jackdaw_130/plan.md`.
- So each version is built once, natively. No per-version lockstep parity test with the Python route is needed.
- The native env has the data the adapter needs. Its snapshot JSON equals the Python Game state at every step of an
  18-step lockstep game. The recorders use about 21 Python-route objects through the RunWrapper, so the adapter gives
  `NativeEnv` a RunWrapper-shaped face. The run identity would record the native build, not the official wheel, so
  `identity()` adds the `balatro_native` build hash.
**Superseded (owner, 17 Dec about 03:05 SGT):** Rust lane only. The Python lane scores nothing new, and the
game-for-game check against it is dropped. The adapter must be ready before the No-AO baseline is evaluated.

**Flags.** `v3_eval` forwards each new flag from the manifest. It refuses a manifest flag it does not know. Today it
drops such a flag without warning.

**Recorders.** Every recorder on the Python route reads the table entry's type before the step and assumes the
engine ran it. Under the new flags, each recorder runs on committing steps only and reads the committed action the
step reports (see "What a step reports"). That covers RunWrapper's visit and action counts, MechanicsWrapper,
HandEventWrapper, the `play_seed` events, `record_action` and the `hand_decisions` counters. BlindRecorder records on
the committing PlayHand. A test checks one hands row per play and one UseConsumable per targeted use across a
multi-step choice.

**Panel.** V3_DEV, 1,000 deals per copy, recorded, as for A2.

**Length of training** (owner, 16 Dec, about 19:25 SGT: "let's do 30M since that is what we did"). Every version and
the No-AO baseline train to 30M steps on A2's schedule (`--schedule-steps 30000000 --timesteps 30000000`), with
A2's seeds and deal streams, and keep the 15M checkpoint for an early look. A2 was still rising at 30M (first 200
V3_DEV deals: 6.2% at 15M, 15.7% at 30M; `ablation_a2/readout.md`), so a 15M read would show small differences. The
readout reports games played.

**A2 on this code.** A2's models cannot be evaluated on this branch. The code digest (a hash of the engine and
observation code a model was trained with) is `72f24886` for A2 and already `aa91023f` here, and
`v3_eval.py:256-262` refuses the mismatch. The flag-off proof is therefore the golden record on the new code. The cost of
switching AO off is read from the No-AO baseline at 30M against A2's recorded 30M result (408 of 3,000 V3_DEV wins);
no new A2 evaluation is needed (owner, 16 Dec).

**Readout**, pre-registered in a one-page hypothesis before launch, each version against the No-AO baseline:
- every version: wins, mean blinds, Ante 5 Boss rate, games played per 30M steps and steps/s, truncations and
  visit-cap exits;
- Tarot targets: targeting uses and Arcana openings;
- Play order: ordered plays whose first card scores, and Hanging Chad and Photograph plays;
- Hand moves and Joker moves: moves per decision, cap hits, two-move cycles, and changes to held order and joker
  order;
- Joker moves: Blueprint and Brainstorm placement, and which jokers Ceremonial Dagger destroyed (owner, 17 Dec).
- No-AO baseline and Joker moves: the joker-order check below.

**Joker-order check** (owner, 17 Dec, about 02:00 SGT: "yes please go with the recommended approach here"). An
evaluation-only recorder. It never changes a game. After each hand the agent plays, a clone of the game replays the
same cards under every joker order (scored the way `move_rule_sim/sim.py` does: `clone`, reorder, `PlayHand`,
`last_score`). Per hand it records:
- whether the agent's order was a best order for that hand;
- the points lost against the best order;
- whether a best order would have beaten the blind when the agent's order did not. The headline (owner, 17 Dec)
  counts the blinds the agent then lost after such a hand; every such hand is reported beside it. Points beyond the
  blind's target change nothing.

It runs on the No-AO baseline's evaluation, where joker order is purchase order and nothing can fix it, and on the
Joker moves version's. The difference measures how much of the cost of a bad order the network learned to win back.
- Cost: about 10 microseconds per scored play (estimate from the simulation's run time, not a timing), so about 1 ms
  per hand at 5 jokers and 0.4 s at 8 (40,320 orders). A2 ended 721 of 3,000 games with 6 to 8 jokers. For large
  sets, permute only the jokers whose position can change the score and treat the rest as one block; a test checks
  this shortcut against the full search on sets of up to 6 jokers.
- Invisible: a test plays the same deals with the check on and off and requires identical games (results, records,
  RNG state).
- Limits: it sees only the score at the moment of play. Order effects outside it (Blueprint copying an economy joker,
  end-of-round effects) and the moves needed to reach the best order are not counted.
- Lane: the Rust lane only (owner, 17 Dec about 03:05 SGT). It must be ready, with the adapter, before the
  baseline's evaluation.

## Checks before launch

- Golden record `golden_v123.py` byte-identical with every flag off. Base: the A2 job copy and py-v3a2, 2,361
  records, sha256 2246e65b.... The No-AO baseline changes the recipe, not the flag-off code path.
- Policy-off identity: A2's V3Policy and the new class, built from one seed, give equal state dicts and logits on
  fixed v3 observations.
- Flag-on route check. With both routes, a lockstep parity test per version. With the native adapter, one
  game-for-game check on the No-AO baseline before the versions are built.
- Unit tests per sub-step kind:
  - Tarot targets: Death both ways, Death on the closing pick of a pack, the Bell's card, the Aura filter, a legal
    finish for every begin entry.
  - Play order: the Bell with two forced cards.
  - Hand moves and Joker moves: the straight-back mask (including the other card's reverse drag), the 2-item case,
    the move cap, the sort-mode mask.
  - Every version: the visit cap in the middle of a pending choice, an all-false mask raising, one recorder row per
    committed action.
- The minimum tests (`notes/minimum_tests.md`), one smoke per version, and a 10-minute speed trial with two versions
  side by side.

## Build order

Each night needs the owner's approval.

1. No-AO baseline: AO off in the recipe and in evaluation, plus the no-AO tooling. Built now. Trained alone on the
   first free night after the L and S tests.
2. Hand moves and Joker moves: the pending-move machine, the guards, the move head.
3. Tarot targets: target steps, the shop head in hand play, Death's reorder, logging.
4. Play order: order steps, the pointer head.

Then two versions side by side per night (owner, 16 Dec). Draft 3 paired Tarot targets with Play order on the first
night and Hand moves with Joker moves on the next. Three a night only if the speed trial allows it.

## Open: owner

- Going back to an earlier order: rules (a) to (d) in "Guards". Simulations in `move_rule_sim/` first.
- Sub-steps: gamma and lambda 1 on steps that commit no engine action, and those steps not counted toward
  max_steps 1000. This plan reads `To` steps and sorts as such steps. With cap 10 a decision can take about 30
  sub-steps, which under gamma 0.99 would scale later rewards by about 0.74. Recommended: yes to both. It is a
  trainer change, used by every version except the No-AO baseline. Explained in the owner's page
  `~/scratch/visuals/balatro_rl/move-discounting.html` (outside git).
Decided on 16 Dec and removed from this list: the hand cap (cards plus two), the joker cap (jokers plus five), the
comparison point (30M steps), the A2 evaluation (not needed), and the evaluation route (native route only, after one
game-for-game check against the Python route on the No-AO baseline; owner, about 21:00 SGT). The engine upgrade that
comes first: `notes/decisions/upstream/jackdaw_130/plan.md`.
