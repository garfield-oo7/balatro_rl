# Advisor review: C3 v1 pre-registration (shop01 stage 1), 1 Nov 2026

Fresh Claude Fable advisor (Fable 5.1), read-only; did not propose or build this work. Asked to freeze or send back
`notes/decisions/c3_preregistration_DRAFT.md` (commit 551c9d5), confirm or reject amendment 1, and read the stage-0
result. Read: AGENTS.md, `campaign_protocol.md` step 2, `shop01_plan.md`, `shop01_campaign.tsv` (all 22 rows),
the draft, `data/shop01/precheck_summary.json`, `runs/shop01_c3_pilot/rows.json`, `scripts/deck_value.py`,
`scripts/scripted_shop.py` (arms table, `Valuation`, `ShopController.record_action`, `_valuation`, `_decide` rule 4b,
`_deck_valuation`, `_decide_tarot`, `_decide_pack`, `play_seed`, `record`), `scripts/deck_precheck.py`,
`tests/test_c3_teacher.py`, `tests/test_deck_precheck.py`, the three `ft01_sK@1M+shopC` rows, `shop01_facts.md`
sections 11-13, `advisor/shop_direction_after_c_horizon.md`, jackdaw 42404f6 `env/gymnasium_wrapper.py` (card
targets) and `engine/packs.py`. Diagnostics run (one core, about 6 CPU-minutes): `pytest tests/test_c3_teacher.py`
(5 passed, 162 s); a bias check of the conditional estimator; the pilot's paired differences; `git diff 6d09e6a HEAD`
on the shop scripts. No panel, no edits except this file.

## Verdict in one line
The code does what the draft says, the estimator is unbiased, amendment 1 is justified, and the verdict rule is sound
but under-specified in four places. Freeze after the changes listed at the end; none of them changes the recipe.

## (1) One clean change from C; the code matches the draft

**C's path is unchanged, in code and since the baseline row.** `git diff 6d09e6a HEAD` (6d09e6a is the commit that
recorded `ft01_s1@1M+shopC`) touches only `scripts/scripted_shop.py`, 55 insertions and 2 deletions, every one of them
C3 (the `ARMS` entry, `ARM_THRESHOLDS`, `self.deck`, `_pick_index` behind `if self.deck`, rule 4b behind `if
self.deck`, the `tarot_pick` reset in `record_action`, `_deck_valuation`, `_decide_tarot`, and the Tarot branch at the
top of `_decide_pack` behind `self.deck and any Tarot in pack`). `pure_score.py`, `hand_features.py`, `hand_pool.py`,
`evaluate.py`, `honest_view.py`, `balatro_wrappers.py`: no diff. jackdaw is pinned at 42404f6. So the recorded row is
the right pair, and the 300-of-300 identity replay the plan asked for is insurance rather than a question; it should
still be run (5 minutes: 300 games at about 6 s on 6 workers) and logged before the C3 panel, because the draft only
cites the 2-seed test against live C (`test_c3_with_additions_off_is_c`), not the recorded row.

**No peeking.** `DeckValuation.arcana_estimate` iterates `tarot_keys()` (all of jackdaw's `TAROTS`), deals the target
hand with `rng.choice(self.n, ...)` over the pool (`base.cards` = copies of deck + hand + discard; composition, never
order) and never calls `generate_pack_cards` or reads `raw["deck"]` by position. Inside an opened pack,
`_decide_tarot` reads `raw["pack_cards"]` and `raw["hand"]`, both visible to a player who opened the pack. The only
live object copied into a valuation is the rng handed to `apply_tarot`'s `ConsumableContext`; every Tarot whose
effect uses it (Wheel: edition; Judgement, Emperor, High Priestess: create) is filtered to `None` by the result check,
so no retained value depends on it. Non-blocking: an independent rng there would close the pattern.

**Target indices map correctly.** jackdaw builds `PickPackCard` card targets from `np.nonzero(mask.card_mask)`
(`gymnasium_wrapper.py:361-378`), that is, positions in `gs["hand"]`. `Valuation.cards` is `deck + hand + discard` in
that order, so pool index `n_deck + i` is `raw["hand"][i]`; `_decide_tarot` builds candidates over `n_deck + i`, maps
back with `i - n_deck`, and looks the sorted tuple up in `_pick_index` keyed by `(entity_target, sorted card_target)`.
A combination the action table subsampled away gives `idx is None` and is skipped, never mis-assigned.

**Caches after a Tarot changes the deck.** `_valuation`'s cache key is `(visit, pool size)`, so an in-place
enhancement would otherwise reuse a stale pool. `record_action` resets `_val` and `_deck_key` on rule `tarot_pick`;
`play_seed` passes the rule. `_deck_valuation` is keyed on `id(val)`, pool length, hand length and joker ids, and the
old `Valuation` stays referenced by `_deck_val.base`, so an `id()` collision cannot happen. `_decide_tarot` builds a
fresh `Valuation` per decision, so a Mega pack's second pick sees the first pick's change. One gap: the reset is
skipped when `self.visits` is empty (a tag-awarded pack before the first shop); harmless, because `observe` clears
`_val` on the next shop entry anyway.

**Recipe wording.** C3 also picks a Tarot in Arcana packs it did not buy (tag-awarded packs opened by the hand
player's SkipBlind), where C skips. That is inside "Tarot picks inside Arcana packs" but the draft reads as if 4b were
the only entry; say so.

## (2) The conditional valuation is unbiased; the 4-se test is weak but the estimator is sound
value = P(hit) x E[gain | hit], where a hit is an affected card among the first `size` of a uniform permutation.
Hands without an affected card score identically before and after (same cards, same `independent` rng seed), and
for The Hanged Man the survivor rule (`[i for i in perm if i not in removed][:size]`) leaves a hand without the
destroyed card untouched while giving a uniform hand from the thinner pool otherwise. So the plain estimate's
expectation is P(hit) x E[gain | hit] exactly, and rejection sampling gives the conditional law exactly (the
`MAX_TRIES` fallback is unreachable at p_hit >= 8/52). `p_hit` is the hypergeometric complement, tested.

Measured here on the first shop of pilot seed 200000 (no jokers, 52-card pool), 24 independent 32-hand conditional
estimates against a 3,000-hand plain paired estimate (value / boss target):

| Tarot, targets | conditional mean (se) | plain (se) | p_hit |
|---|---|---|---|
| Hierophant [0,1] | 0.01799 (0.00085) | 0.01695 (0.00089) | 0.287 |
| Chariot [0,1] | 0.01764 (0.00067) | 0.01606 (0.00089) | 0.287 |
| World [0,1,2] | 0.00414 (0.00154) | 0.00423 (0.00141) | 0.401 |
| Hanged Man [0,1] | -0.00060 (0.00180) | -0.00017 (0.00159) | 0.287 |

Every difference is within 1.5 combined standard errors: no bias. One 32-hand conditional call has sd about 0.004
on a Hierophant value of 0.018, which is the precision of a 130-hand plain estimate (the 1/p_hit factor).

The repo test (`test_conditional_estimate_matches_plain_paired_estimate`) asserts |cond - plain| < 4 se_plain on one
state and two Tarots. It ignores the conditional estimate's own noise (about 2.2x se_plain here), so it is both loose
on bias and could fail by chance about one time in ten per Tarot. It is a smoke test, not a proof; the table above is
the evidence. Non-blocking: tighten it later by averaging several conditional seeds, as above.

## (3) Amendment 1 is justified by the stage-0 data
(a) Targetless shop Tarots (Hermit, Temperance, Fool): `targetless_p90` is 0.0 and `apply_tarot` returns `None` for
money and create effects, so the shop-Tarot rule could never fire under a score-only test. Dropping it changes no
behaviour. (b) Standard packs: pack-level p90 0.0185 (n 203) against Arcana 0.0189 (n 184), while the per-card null
(adding a plain card) has 6% of values above the bar and 44% negative, and `top_cards` ranks four `c_base:None` plain
cards at 0.037-0.056 per dollar beside Hierophant. A plain card cannot be worth a Hierophant; the pack-level p90 is the
max over 3-5 noisy picks. Opening Standard packs in v1 would spend Ante 1-4 money (about $8.5 at the shop door in the
pilot) on sampling noise. Deferring them, with "a lower-noise addition test" named as the next candidate (the
conditional estimator applies: affected = the inserted card), is right. The amendment also changed the estimator between
stage 0 and stage 1; the draft already says the gate number and C3's decisions are different quantities.

## Reading of the stage-0 result
The gate passed on a statistic that is optimistic twice over: pack contents were peeked (max over the real picks), and
the max over picks lifts the p90 of a null option to the same level as Arcana. The real support for Arcana is the
exactly paired per-Tarot values, which are never negative: Magician above the bar on 47% of offers, Hierophant 28%,
Empress 24%, Tower 17%, Chariot 0%. So "deck changes are worth their price under C's test" holds for enhancing Tarots
on a few offers, with jokers 4-10x better per dollar on the same boards; C3's rule order (jokers, swaps, Buffoon, then
Arcana, then reroll) is consistent with that. The pilot confirms the rule fires about once a game (29 packs in 30
games; picks led by Magician 5, World 4, Hierophant 3). Expect a small effect at best; the draft's prediction says so.

## (4) The verdict rule: sound, under-powered for +0.5, and four wordings to fix
- **Power, from the pilot.** Paired d over the 30 pilot seeds: mean -0.17, sd 3.30 (ddof 1), so the 300-seed
  half-width will be about 0.37 (C2s - C gave 0.27-0.30). A true +0.5 passes "mean >= +0.5" half the time; 80% power
  needs about +0.75. "CI lower end > 0" is nearly redundant beside the point bar (a mean of +0.5 has its lower end at
  about +0.13). 20 of the 30 pilot games ended on identical blinds: the effect, if any, comes from the third of games
  where the pack changes the run. The frozen document should say this.
- **A missing label.** Mean between 0 and +0.5 with the CI above zero is filed as "NO MEASURED DIFFERENCE". It is a
  measured positive below the bar; call it "BELOW THE BAR (teacher stays C)" so the write-up cannot blur it.
- **Confirmation has a selection bias.** Seed 1 enters the copies-mean after being selected on the same statistic,
  which pushes the copies-mean up. Compute the confirmation CI from seeds 2 and 3 only (per-panel-seed mean of the two
  differences, 1.96 sd / sqrt(300)), report seed 1 beside it; or keep all three and write the bias down. Also state the
  asymmetry on purpose: seed 1 needs +0.5, the recipe-level decision only > 0 (the plan says so; the draft should
  too). The s2 and s3 baseline rows exist (11.24, wins 100079, 100279; 11.29, wins 100079, 100230, 100276, 100279).
- **Wins readout.** "5 new seeds, none of C's four lost" with 0.5^5 = 0.03 is the right one-sided sign test. The
  baseline row's wins are 100079, 100230, 100276, 100279 (checked in `runs.csv`); the half-width 0.57 matches sd 5.04.
- **Predictions are honest.** -0.5 to +0.5 with "no measured difference likeliest", 0-2 new seeds, packs 0.7-1.3 per
  game, joker buys 0.1-0.6 below C: all consistent with the pilot (-0.17, 0 wins, 0.97, -0.30).
- Say "sample sd (ddof 1)" where the CI is defined.

## (5) Loopholes and ways the panel could mislead
- The paired baseline is on the same code path and version (section 1). Hand play diverges after the first pack
  opened; that is the thing being measured, not a loophole, but the write-up should report blinds-at-first-pack so a
  late-game effect is not read as a shop effect.
- `--record` writes any arm but A as `<agent>+shop<arm>`, so the row lands as `ft01_s1@1M+shopC3` in
  `data/jackdaw_42404f6/`; `--arms` accepts any string; `ft01@1M` is a model set. Commands run.
- No panel seed has touched a threshold: `buy_bar` is C's, nothing new is tuned.
- The pilot blinds (11.37 vs 11.53) were seen before freezing. They favour C, not C3, and were used for no choice; the
  draft says so. Fine.

## (6) Protocol step 2 completeness
Present: question, hypothesis, recipe from a named baseline, primary with pairing, secondary readouts with
predictions, stop rules, monitoring, cost measured on this box (30 s per game, 25 min), negative-result meaning.
Missing or thin:
- The 300-of-300 identity replay as a logged prerequisite (above).
- **Readout 5 has no data source.** `events.csv` records actions, not offers; nothing logs `shop_cards` offered. Either
  add offer logging for the C3 row or restate the readout as "gated jokers bought" (events) and drop "offered".
- Readout 7's tooling (deck at game end) is "to write"; the primary script `logs/shop01_c3_primary.py` is "to write".
  Both must be committed before the panel starts, and the frozen doc should name them as prerequisites.
- A stop rule on the arm itself: C3's guard test ran on 3 pilot seeds; if any panel game throws in `_decide_tarot`
  (an unanticipated handler), the worker dies and the panel resumes without that game. State that a game missing from
  the row stops the verdict (seeds are never dropped quietly, protocol step 2).

## Decision

FREEZE AFTER THESE CHANGES:
1. Under "Evidence before the panel", add: "Prerequisite, logged before the panel: arm C replayed on the 300 panel
   seeds with ft01_s1@1M reproduces the recorded `ft01_s1@1M+shopC` row game for game (blinds, steps, jokers_at_end,
   300 of 300). `git diff 6d09e6a HEAD` shows no change to C's path; this replay is the check."
2. In "The recipe", after the Arcana-pack bullet, add: "Tarot picks fire inside every Arcana pack C3 finds itself in,
   including tag-awarded packs the hand player opened, where C skips."
3. In "Primary verdict", replace "Otherwise NO MEASURED DIFFERENCE (the teacher stays C)" with: "BELOW THE BAR: CI
   lower end > 0 and mean d < +0.5 (a measured gain too small to change the teacher; C stays). Otherwise NO MEASURED
   DIFFERENCE (C stays). CI: 1.96 x sample sd (ddof 1) / sqrt(300)."
4. In "Confirmation", keep the owner-approved rule (copies-mean over all three seeds, CI above zero) and add after it:
   "Seed 1 enters this mean after being selected on the same statistic, which biases the copies-mean upward; the
   per-panel-seed mean of the seed-2 and seed-3 differences, with its own CI, is reported beside it as a companion
   number. The recipe-level bar is > 0, not +0.5, on purpose: seed 1 carries the effect-size bar, seeds 2-3 check it
   is not one copy's luck." Recommendation for the owner, not a freeze condition (protocol step 6.4 makes a change to
   the verdict rule the owner's call): make the seeds-2-3 CI the decision statistic instead.
5. After the prediction, add a power sentence: "Pilot paired sd 3.30 (30 seeds) implies a panel half-width of about
   0.37: a true +0.5 meets the bar about half the time, +0.75 about 80% of the time. 20 of 30 pilot games ended on
   identical blinds; any effect comes from the games where a pack changes the run. A pass is therefore evidence of a
   real gain; a miss is not evidence of none."
6. Mechanism readout 5: either "offered in at least 2% of games (needs offer logging for the C3 row: tooling, test
   first)" or reduce to "bought at least once (events.csv); offers are not recorded".
7. Add a mechanism readout: "Blinds beaten at the first Arcana pack opened, per game (events.csv ante plus visits),
   so a late effect is not read as an early one."
8. In "Stop rules and monitoring", add: "A game missing from the C3 row (worker crash, exception in `_decide_tarot`)
   stops the verdict until it is diagnosed and re-run; seeds are never dropped."
9. In "Cost" or "Commands", state that `logs/shop01_c3_primary.py` and the end-of-game deck readout are committed
   before the panel starts, with the commit named in the freeze log row.
