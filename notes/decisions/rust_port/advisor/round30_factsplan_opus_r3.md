# Round 30 Stage F facts plan: Opus seat, plan council round 3 (Opus 5.5)

Written 23 Nov 2026. Reviews `round30/facts_plan.md` DRAFT v3 (sha256 41c7d0b8...ba6e82, checked) against
`advisor/round30_factsplan_opus_r2.md` (K1 and should-fix 1-4) and `advisor/round30_factsplan_sol_r2.md` (S1, S4 and
the clarifications). Read-only: no games, no code edits, no commits. I did not compute F1, F2, F4 or Track S outputs.

## Blocking items from round 2

| Item | v3 text | Check | Status |
|---|---|---|---|
| Opus K1 | Track S rule 4: E >= +0.3 and (2.8 x 0.041 / (E/100))^2 <= 1,000; 0.073 reported as sensitivity | The 1,000-deal floor is 100 x 2.8 x 0.041 / sqrt(1000) = **0.3630** points, so the binding threshold is fixed before E is known. Units agree: 0.041 is a proportion-scale SD, since 1.96 x 0.041 / sqrt(1000) = 0.25 points, the half-width `round30_lever_sol_r1.md:37` quotes. | Closed |
| Sol S1 | F1.3: 3,000 control and 1,282 LHF keys exact, complete streams, sequence reconciled to outcome, zero skips and redemptions, missing or unverifiable fails | 1,282 matches `round29/stageB/secondaries.json:53` (`treatment_played`). The text is Sol's, with one change: the Voucher Tag sentence now says zero skips rule it out, which is my should-fix 1 and holds against the code (below). | Closed |
| Sol S4 | Track S rules 1-4: one blind and one world, each game once at its first qualifying decision, losses and clears separate, unknowns stated, f_save and f_risk justified separately, facts-note fallback, fixed 0.041 power check | Each clause of Sol's replacement text is present. Rule 3's estimate keeps the clears term (f_risk) and the downstream conversion w apart from f. | Closed |

## Should-fix edits, checked against the code (jackdaw score-api-023)

- **Voucher Tag.** Every `add_tag` path in `jackdaw-core`: `skip_blind` (`select.rs:80-89`, the add at :89); the
  `Event::AddTag` handler (`event.rs:330-333`), queued only by the Double Tag copy (`tags.rs:41-55`, which never
  copies another Double Tag), the Anaglyph Deck (`tags.rs:329-333`, `back_trigger_eval`) and Diet Cola
  (`joker/batch_e.rs:115-118`). On the Red Deck with zero skips, no tag other than a Diet Cola Double Tag can enter.
  That Double Tag only copies a later non-Double tag, which needs a skip. The claim holds.
- **RerollBoss legality.** `action.rs:474-479`: it needs only `BlindSelect` and `can_reroll_boss`, with no check of
  the blind on deck. Item 6's Boss-on-deck-only restriction is therefore needed and correctly worded.
- **F2.1 cash.** `can_reroll_boss` compares `dollars - bankrupt_at - 10 >= 0` (`select.rs:134`; the function begins
  at :132, the plan cites :131). With Retcon, rerolls are unlimited (`select.rs:135-137`), so "no Retcon" is the
  right probe condition.
- **F2 items 3-4.** `reroll_boss` (`select.rs:112-118`) sets `boss_rerolled` and debits $10 once unless the reroll
  comes from a tag. `get_new_boss` (`:161-201`) picks among the least used from `'boss'` and adds one use to the
  pick. The cited ranges match.
- **F4 purchase sentence and section 0.** Both now say the arm buys at visit entry, before the network and RR act.
  The parenthetical lets a later visit in the same ante qualify, which covers Sol's clarification. The $35 at entry
  matches "keeps $25 after paying" in section 0.
- **Loss rate.** Defined, with dead ends and truncations counted as losses.

## Non-blocking (fix at freeze if convenient)

- The intro paragraph still reads "v2 applies ... the change list is in section 7". Add "v3: section 8".
- `select.rs:131` in F2.1 is off by one to three lines (:132 starts the function, :134 holds the comparison).
- jackdaw's doc comment on `reroll_boss` (`select.rs:110`) cites `button_callbacks.lua:2718-2765`. The plan's
  2784 (`reroll_boss_button`) and 2800 (`reroll_boss`) are right against the extracted Lua
  (`/tmp/round30_plan_opus/bc.lua`, re-checked this round). A line in F2.5 would stop a reader tripping on this.
- Held tags have one writer, `tags.rs:58`, apart from snapshot load (`snapshot.rs:1185`). `round_resets.blind_tags`
  (`shop.rs:38`, `run.rs:328`) holds the tags offered for skipping, not held tags.

No blocking item remains. The plan can be frozen.

VERDICT: AGREE
