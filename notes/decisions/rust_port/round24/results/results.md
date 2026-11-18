# Round 24 facts pass 2: results (19 Nov 2026, about 04:10 SGT)

Plan `../facts2_plan.md` (v3 + sections 11-12; council ended DISAGREE after 3 rounds, so **not council-approved**; section 7
and the pooled amendment were committed before any reading was seen). Owner: option A, result council = Sol + Opus.
All numbers: `pooled_summary.txt` (governing, 3 copies) and `copy1_summary.txt` (copy 1 alone), produced by
`scripts/round24_analyze.py summary` from the raw outputs listed by sha256 in `c1.sha256`, `c2.sha256`, `c3.sha256`.

## What ran
- Replays of shop21 Stage B, arm LH2RAOa4, deals 952000-952449 (all spent), copies 1 (Linux, 5.1 h, 8 workers), 2 and
  3 (Mac, about 1.2 h each, 12 workers). Every rule-R shop exit captured (snapshot before R, post-R snapshot at swaps).
- **Identity:** all three replays are IDENTICAL to the Mac's committed shop21 records on all 450 deals and every compared
  stream (rows, blinds, hands, events, R / AO / LH logs, game ends, R retention). Linux and Mac also score identically
  (952003 sidecar, 8 exits). So shop21's reference reproduces exactly on the Linux engine build.
- Scoring: 8,764 exits (copy 1: 2,953; copy 2: 2,902; copy 3: 2,909), 0 fatal, 0 errors. Per exit 32.6 s mean on one
  core (q90 67 s, max 476 s; Linux cores about 2.6x slower than the Mac's).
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

Counts (pooled, wide $25): 23 confirmed, 251 no, 12 unresolved, 0 unknown, 81 with no feasible move.
Rule: reading 1 needed share >= 0.15 with lower bound >= 0.08; reading 2 needs AUC >= 0.70 and the upper bound < 0.15:
0.130 < 0.15. Copy 1 alone sits exactly on the edge (upper 0.150), which is why the pooled sample was needed.

## What it means (and does not)
- **The estimate works.** Letting the engine play the next blind from the shop state, under a fixed public policy,
  predicts whether the board clears it very well (resource bosses AUC 0.975; Small 0.96, Big 0.96, other bosses 0.91).
  The board's chance against Water, Needle and Wall is visible at the shop.
- **A one-joker trade at R's exits rarely changes it.** Even with every joker class, buy-only into a free slot and no
  money floor, a trade raised the clear chance by a confirmed 0.10 or more before only about 6% of resource-boss fights
  (at most 13-14%). Widening the pair set roughly doubles R's share (3.3% -> 6.3%); scoring by clear rate instead of
  R's one-hand score adds a little (4.4% -> 6.3%) and picks a different trade at 551 of 2,875 exits with 2+ distinct R
  candidates (19%). Before Small, Big and other bosses the share is 0.5%, 1.3% and 2.8%.
- **Not shown:** the estimate on boards the game never played (counterfactual boards) is not validated; the policy is
  weaker than LH; consumables, packs, rerolls and vouchers were not candidates; a single trade per exit only.
- **Next lever** (section 7, reading 2): elsewhere than single trades at R's exits: more options per shop (rerolls,
  packs, several moves), the economy that funds them, or the hand player.
