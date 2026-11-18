# Round 24 facts pass 2: results (19 Nov 2026, about 04:10 SGT)

Plan `../facts2_plan.md` (v3 + sections 11-12; council ended DISAGREE after 3 rounds, so **not council-approved**; section 7
and the pooled amendment were committed before any reading was seen). Owner: option A, result council = Sol + Opus.
Sources: the facts (`../facts/facts.md`), the campaign log, raw-derived diagnostics in the council reviews
(`../../advisor/round24_result_{sol,opus}_r*.md`), and `pooled_summary.txt` (governing, 3 copies) and `copy1_summary.txt` (copy 1 alone), produced by
`scripts/round24_analyze.py summary` from the raw outputs listed by sha256 in `c1.sha256`, `c2.sha256`, `c3.sha256`.

## What ran
- Replays of shop21 Stage B, arm LH2RAOa4, deals 952000-952449 (all spent), copies 1 (Linux, 5.1 h, 8 workers), 2 and
  3 (Mac, 1.2 h and 1.3 h, 12 workers). Every rule-R shop exit captured (snapshot before R, post-R snapshot at swaps).
- **Identity:** all three replays are IDENTICAL to the Mac's committed shop21 records on all 450 deals and every compared
  stream (rows, blinds, hands, events, R / AO / LH logs, game ends, R retention). Linux and Mac also score identically
  (952003 sidecar, 8 exits). So shop21's reference reproduces exactly on the Linux engine build.
- Scoring: 8,764 exits (copy 1: 2,953; copy 2: 2,902; copy 3: 2,909), 0 fatal, 0 errors. Mean seconds per scored exit on one
  core: 56.4 (copy 1, Linux), 21.9 and 19.1 (copies 2-3, Mac); pooled 32.6, q90 67, max 476.
- 20 of 8,764 joined blinds are "unknown" (first-sample entry jokers differ: a random joker effect at Small/Big blind
  select, e.g. Madness); none in the resource cohort.

## Section 7 reading (governing: 3 copies pooled, 367 Water / Needle / Wall bosses in Antes 4-6)
**Reading 2: LITTLE TO ACT ON.**

| | Copies pooled (governs) | Copy 1 alone |
|---|---|---|
| Resource bosses | 367 | 119 |
| M1: AUC of the engine clear rate of the observed board vs the boss outcome | **0.975** (Water 0.970, Needle 0.967, Wall 0.990) | 0.960 |
| Opportunity share: confirmed gain >= 0.10 over what R did, wide set, $25 reserve | **0.063 [0.035, 0.130]** | 0.059 [0.017, 0.150] -> reading 3 (inconclusive) |
| Same, R's own pair set | 0.033 [0.012, 0.081] | 0.042 |
| Same, wide set, $0 reserve | 0.068 [0.039, 0.140] | 0.059 |
| Same, wide set picked by R's one-hand score instead of clear rate | 0.044 [0.022, 0.090] | 0.042 |
| Bank B (independent seeds), wide set | 0.054 [0.031, 0.128] | |

Counts (pooled, wide $25): 23 confirmed, 251 no, 12 unresolved, 0 unknown, 81 with no feasible move at the $25 reserve
(53 with no feasible move at all).
Rule: reading 1 needed AUC >= 0.70, share >= 0.15 and lower bound >= 0.08; reading 2 needs AUC >= 0.70 and the upper bound < 0.15:
0.130 < 0.15. Copy 1 alone sits exactly on the edge (upper 0.150), which is why the pooled sample was needed.

## What it means (and does not)
- **The estimate ranks the boards the game reached.** Letting the engine play the next blind from the shop state, under
  a fixed public policy, discriminates retrospectively between the observed boards that cleared and those that did not:
  resource bosses AUC 0.975 (0.974 on the 346 exits without an R swap), Small 0.96, Big 0.96. The other-boss AUC (0.91)
  includes House, Fish, Wheel and Mark, where the simulated player's previews see the identities of the simulated
  face-down cards (never the real game's): an information advantage the real player lacks; the three resource bosses have
  no such effect. M1 does not validate the estimate on counterfactual (traded) boards. Much of the 0.975 comes from boards
  with near-extreme estimated clear rates (233 of 367 with p <= 0.05 or >= 0.95; not certain: one Ante 5 Water board on
  deal 952402, copy 1, lost at 250/256); on the 134 boards with estimates between 5% and 95% the AUC is 0.83. The section 7
  floor applies to the pooled worst-case AUC. (Sol result r1 finding 3; Opus result r1 finding 1.)
- **The selected one-joker trades rarely changed it.** The trade each set selected (by 32 selection draws) showed a
  confirmed clear-chance gain of 0.10 or more before 6.3% of resource-boss fights with the wide set at $25 and 6.8% with
  no cash floor; the bootstrap upper endpoints were 13.0% and 14.0%. These hold the selected move fixed: they are not a cap
  on what any one-joker trade could do, and the pass does not bound smaller gains, gains on later blinds, or gains under a
  different hand policy. Among the 286 fights with at least one feasible move, the share is 8.0% (upper 16.5%; descriptive,
  the frozen denominator includes the 81 fights with none); the share is 17/134 = 12.7% of the fights with estimates
  between 5% and 95% (25/134 = 18.7% counting unresolved as gains at the original counts; bootstrap upper endpoint 25.9%)
  and 13/160 = 8.1% of the lost resource bosses (21/160 = 13.1% counting unresolved; bootstrap upper 19.0%; Sol r2).
  Neither subgroup is bounded below 15%; the full 367-fight figure governs. The section 7 figure (6.3% [3.5%, 13.0%], from the section 7 table of
  `pooled_summary.txt`) governs; the M3 table's resource row uses 300 bootstrap draws and differs slightly. (Sol result r1
  findings 2 and 8; Opus result r1 findings 2 and 4.)
- **Scoring vs widening.** With the wide $25 set fixed, picking by clear rate instead of R's one-hand score raises the share
  from 4.4% to 6.3%; widening R's pair set raises it from 3.3% (R set) to 6.3%. On the R set, the two criteria pick a
  different trade at 551 of the 2,875 exits that have 2+ distinct selection-bank clear rates among feasible R-set moves
  (19%; the raw one-hand pick breaks ties by list order at 40 of those 2,875; 4,478 exits have 2+ feasible R-set moves). Before Small, Big and other bosses the share (wide set, $25) is 0.5%, 1.3% and 2.8%.
  (Sol result r1 finding 1.)
- **Not shown:** counterfactual validity of the estimate; the hand policy is simpler than LH, with no lookahead (the two
  were not compared on identical rounds); consumables, packs, rerolls, vouchers and multiple moves per exit were not
  candidates; held Negative jokers were never offered for sale (at a full board the sale removes the
  slot the purchase needs; 2 Needle fights on deal 952305, at exits with a free slot, had 3 such affordable
  pairs; counting both as gains in every draw gives an upper endpoint of 0.135, still reading 2). The interval is
  conditional on the three trained copies and their spent deals. **A boss was scored only from the shop right before
  it**: trades at the ante's two earlier shops were not tested against the boss (facts F3: an eligible pair existed at some
  exit before 78% of resource losses, at the exit right before the boss in 53%). Not reported: the 0.05 and 0.20
  thresholds, the F5 refit, R's pass / no-pass contrast, the won-blind split and the remaining coverage strata (plan
  section 6, descriptive). (Opus result r1 findings 3-4.)
- **Next pass** (section 7, reading 2): improving the tested selector at R's exits is deprioritized. Hypotheses for the next
  pass, unranked: more options per shop (rerolls, packs, several moves), the economy that funds them, the hand player.
