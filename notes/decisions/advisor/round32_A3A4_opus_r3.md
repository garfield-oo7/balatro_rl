# Round 32 A3 v3 and A4 v3: Opus seat, council round 3 (25 Nov 2026)

Seat: Opus 5.5 (high), read-only. Brief: `notes/decisions/rust_port/round32/A3A4_council_brief_r3.md` (questions,
limits and format from `A3A4_council_brief.md` and `A3A4_council_brief_r2.md`). Drafts judged:
`round32/amendment_A3.md` v3 and `round32/amendment_A4.md` v3 (commit abdf584ea). Earlier verdicts:
`advisor/round32_A3A4_{sol,opus}_r{1,2}.md`.

No game was played. No Phase 2 score, rule effect or per-rule exposure was computed or printed. No Phase 1 record,
fixture, hidden part or result file was opened. I did not look up whether any Check 2 state is a Chaos the Clown,
Fortune Teller, Satellite, The Fool or Ox state.

**Check of "verbatim".** I compared each v3 quote block with the round 2 seat files and with v2, whitespace-normalised,
whole block for whole block. A3 items 1 and 5 equal Opus r2's replacement blocks. A3 items 3 and 4 and A4 item 10
equal Sol r2's replacement blocks. A3 items 2, 6 and the disclosure, and A4 items 1-9, equal their v2 blocks. Nothing
else changed in the quote blocks; the other edits are the Status, Source and v3 history lines.

## A3

### Item 1 (Opus r2 text): AGREE

My own round 2 text. Sol agreed with v2 item 1 and raised nothing that this text conflicts with. It agrees with item 3
as changed: item 3 freezes "the map, checker inputs and comparison rules" before the gate, and item 1 bars revising
those after the checker or either replay check has run on any Phase 1 state. Item 1 is the stricter of the two and
both hold.

### Item 3 (Sol r2 text): AGREE

- "The first gate verdict is binding, including an incomplete verdict" closes the gap Sol found: v2's "retain the
  first complete verdict" could be read as letting an incomplete run be replaced by a later complete one. Plan 6.2
  sends incompleteness down the failure branch, so binding the first verdict is the faithful and more conservative
  reading.
- Check 1's initial-hash comparison restates plan 6.2 ("the same initial hash and the same sequence of actions and
  post-step hashes", `round32_plan.md` Replay gate). The fixture records it: `pre_hash` is written beside the
  snapshot at the firing (`scripts/round32_capture.py:645`). It matters for a firing that stops without a step.
- "Use the original deal and visit only for the adapter's R estimator in Check 2" narrows v2's "in the checker"; Check 1
  keeps the original deal and visit by its own sentence. That matches the plan.
- Item 2 ("unscorable under item 3") and item 5 ("an incomplete check under item 3") both still route into this item's
  failure branch.

### Item 4 (Sol r2 text): AGREE

I checked the text against the source tree the facts note cites (`~/personal_projects/jackdaw-upstream-pr`, HEAD
`fff1cec`, which the facts note gives as `v0.2.3-2-gfff1cec`; `jackdaw-core/src/round.rs:225-320`, round-end calls at
214-217):
- Each target is picked by `non_stone_pick` under its own key (`idol`, `mail`, `cas`) from all non-Stone playing cards
  ordered by sort id. No pick removes a card from the next pick's pool. "Independently with replacement" is the
  engine's behaviour and settles my round 2 note on the word "separate".
- The fallbacks are Ace of Spades (`reset_idol_card`), Ace (`reset_mail_rank`) and Spades (`reset_castle_card`), as
  the text says.
- The engine resets in the order Idol, Mail-In Rebate, Ancient Joker, Castle, the text's processing order. With one
  `:targets` generator, that order fixes which draw each target gets.
- Ancient Joker stays the uniform declared approximation agreed in round 2. `reset_ancient_card` excludes the current
  suit, which is hidden.

Seeding, "both arms receive the same target" and "freeze the exact algorithm in the map under item 6" are unchanged
from v2.

### Item 5 (Opus r2 text): AGREE

My own round 2 text. It scopes "only" to the facts the firing-key join yields and points to A4 item 9 for the full
descriptor, so A3 item 5 and A4 item 9 no longer conflict. Its last sentence matches item 1's completeness check on
the descriptor's visit facts.

### Unchanged items against the changed ones

No unchanged item is now inconsistent with a changed one. I checked these pairs:
- Item 2 and item 3: an evaluation that needs The Fool, Fortune Teller or Satellite is unscorable, and an unscorable
  evaluation fails the gate. Consistent.
- Item 6 and items 1 and 3: item 6 freezes the map and implementing revision before either replay check, and item 1
  bars any later revision. Consistent. Item 6 names `most_played_poker_hand` as exact only in the shop right after a
  Boss, the condition item 1's check list now uses.
- Item 6 and item 4: item 6 freezes the `:targets` RNG implementation and encoding, and item 4 defers its algorithm to
  item 6. Consistent.
- The disclosure is unaffected.

## A4

### Item 10 (Sol r2 text): AGREE

- Plan 6.5 bounds each missing draw's change by [-1, +1] and gives a zero-allocation stratum its full Phase 1 weight
  on that interval. Plan 7's harm readout is "minus the harm over matched non-winner clears (times their cell's
  conversion)". Item 10 applies the same scale.
- Harm is the positive part of minus the paired change, which falls as the change rises. Mapping the change's upper
  endpoint to the harm's lower endpoint ("in reverse order") is correct.
- A unit with no scored pair has a paired change in [-1, 1], so harm in [0, 1]. Using the same [0, 1] for each
  non-winner unit of a zero-allocation clear frame, at full Phase 1 design weight, bounds the mass the point estimate
  cannot see. This is the plan's rule that missing mass is bounded and never dropped.
- The bootstrap now draws from the distinct deals in the allocated units and winner ledgers. v2's "allocated frames"
  could have taken in deals with no Phase 2 observation. Grouping by deal (game seed), with one multiplicity per deal
  across copies, strata, banks and ledgers, follows plan 3.1 ("Intervals resample deals with their copies (and any
  repeated target observations) together (2,000 bootstrap draws, seed 32)").
- It is a readout and enters no gate. It changes no candidate, threshold, horizon, cap or roster entry.

Item 7's winner-reserve frame holds the rule's in-horizon Ante 8 Boss winner units only (plan 6.5 "Caps"), so it has
no non-winner portion, and item 10's zero-allocation bound adds nothing for it.

### Unchanged A4 items against the changed A3 items

No unchanged A4 item is inconsistent with A3 items 1, 3, 4 or 5. Two pairs carry a sequencing constraint, which the
coordinator should state in the stage 1 brief (non-blocking notes 5 and 6):
- **A4 item 6 against A3 item 1.** A4 item 6 says "Freeze canonicalization and permutation in the map", and A3 item 6
  says "Use the preview seed in A4 item 6". A3 item 1 freezes the map once, before the checker or either replay check
  runs on a Phase 1 state. So the stage 1 map freeze must already contain A4 item 6's preview seed, canonicalization
  and permutation, although P32 is built in stage 2. Both texts can be followed. The current stage 1 brief draft
  (`round32/p2_stage1_brief.md`) does not mention the preview yet.
- **A4 item 8 against A3 item 1.** If timing forces a cap reduction, A4 item 8 reruns the allocation, so the set of
  allocated anchors changes after the gate. A3 item 1's checker applies the frozen map "to every allocated anchor".
  My reading: running the frozen checker, unchanged, on the anchors of the final allocation is an application, not a
  revision, so the two texts agree. The order this implies is: freeze the map, checker inputs and comparison rules;
  run the replay gate (Checks 1 and 2, the checker on the 49 Check 2 states); time and set D and the quotas (A4 items
  7 and 8); run the checker on every allocated anchor of the final allocation; dispatch.
- A4 item 9 and A3 item 5 now agree (A3 item 5 names A4 item 9 as the full descriptor). A4 item 1 refers to "RR78
  refusal handling" and "every other unsupported condition", which A3 items 2 and 5 still supply.

## Blocking points outside the items

None.

## Non-blocking notes

1. **Header against item 1.** A3's "Pre-declared before the gate runs" paragraph says no reading is revised "after
   the gate has run". Item 1 is stricter: no revision after the checker or either replay check has run on any Phase 1
   state. They do not conflict, because item 1 governs. When A3 is frozen, the header could point to item 1.
2. **Words in A4 item 9 and A3 item 5.** A4 item 9's "first resolved decision" and A3 item 5's "next resolved
   decision" mean the same thing: the decision resolved next from the replay point, including a kind (b) point with
   k >= 1 (my round 2 note 5). The stage 1 build should use one name in code.
3. **A4 item 10, the weight on bounds for unscored units.** The text does not repeat the weight. It should be the
   same design weight divided by inclusion probability as in the point estimate. That follows from "Apply the same
   cell conversion and scaling", and this is a readout.
4. **My round 2 note 1 still holds.** Under A3 items 2 and 3, one unsupported Check 2 evaluation fails the whole
   replay gate. The coordinator's report should name this risk beside the gate's verdict.
5. **Stage 1 map freeze includes A4 item 6** (see "Unchanged A4 items against the changed A3 items").
6. **Checker on the final allocation** (same section): the frozen checker runs after timing on the final allocated
   anchors, without revision.
7. **A Check 2 run interrupted before it reports a verdict.** A3 item 3 binds "the first gate verdict". It does not
   say whether a run interrupted before it reports a result for Check 1 and all 49 evaluations has given a verdict.
   My reading, the more conservative one: once either check has started on a production fixture, an interrupted run
   is an incomplete verdict, and it binds. Plan 6.2 already treats an unavailable fixture as incomplete, and A3 item 1
   bars any revision after a replay check has run. The coordinator can state this in the stage 1 brief.

## Files read

Beyond the brief's list (both v3 drafts, the r3 brief, the r1 and r2 briefs, and the two round 2 seat files; the
round 1 seat files were not re-read this round):
- `git diff --word-diff` of both drafts, a8badcf7d to abdf584ea. Whole-block comparisons of the quote blocks against
  both round 2 seat files and v2 were run with a scratch script outside the repository.
- `round32_plan.md`, lines 84-101 (3.1), 370-400 (6.2 dispatcher, Replay gate, failure branch) and 433-537 (6.4,
  6.5, 6.6, 7).
- `round32/p2_stage1_brief.md` (grep for preview and freeze terms only).
- `round32/facts/phase2_build_facts.md` lines 10-11 (the jackdaw source tree and revision), and `git log -1` in that
  tree.
- `scripts/round32_capture.py`, lines 630-650 (`before_rr`, the fixture's `pre_hash`).
- jackdaw `crates/jackdaw-core/src/round.rs`, lines 205-320 (round-end resets, `non_stone_pick`, the four reset
  functions), and `game.rs:343-345` (`playing_cards`).
- No Phase 1 record, fixture, hidden part or result file was opened.

## Verdict

A3: AGREE
A4: AGREE
