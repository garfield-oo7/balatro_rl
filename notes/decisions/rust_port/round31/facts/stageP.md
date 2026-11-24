# Round 31 Stage P: pilot result and go rule (round31_plan.md v3 sections 4 and 5)

**Verdict by the frozen rule: adopt nothing.** The pilot is complete and every validity stop is clear, but both go
gates fail: (a) a fresh test powered on blinds would cost 25.3 active Mac hours (limit 16), and (b) LD gained 0 wins
(at least 9 net wins needed). Route (section 5): "(a) fails ... adopt nothing; Round 31 closes with its facts and
pilot readouts". Because a go gate failed, the offer collection goes to a separate shop-records facts pass.

## The run

On the Mac at head `c236e8c12`, W = 12, D = 16, no exclusions, with F8 receipt `c9ed0b4f...` (Stage F closed by the
fresh Sol review). Launched 05:48 SGT, 24 Nov; closed `complete` at 10:15 SGT. Active time 16,007 s (4.45 h) against
the 8.0 h cap and the 5.56 h estimate. No power pauses (AC throughout). 1,305 records: 60 screen checks then the 14
trigger cells in the frozen order, each cell opened only after the previous one passed. Ledger: 1,305 `pass`.

Standalone check on the Mac, `round31_check.py pilot ../out/pilot --smoke ../out/smoke --shadow ../out/shadow --json
../out/pilot_check.json`: `{"games": 1305, "recorded": 1305, "status": "PASS"}`, `stops` empty, `coverage_failures`
empty, timing complete. Copy: `facts/pilot_check.json`. So stops 1-9 are all clear: no paired loss, every comparator
and cut check passed, every LD action had a bound below the need and was legal, the 36 smoke pairs repeated exactly,
and no leak or isolation assert fired.

## Readouts

| | copy 1 | copy 2 | copy 3 | total |
|---|---|---|---|---|
| trigger games | 399 | 427 | 419 | 1,245 |
| games with an LD action | 396 | 418 | 417 | 1,231 |
| LD discards taken | 1,117 | 1,122 | 1,138 | 3,377 |
| saves (trigger blind cleared) | 5 | 1 | 3 | 9 |
| blinds gained | 10 | 3 | 13 | 26 |
| wins gained | 0 | 0 | 0 | 0 |
| paired losses | 0 | 0 | 0 | 0 |

- **Where the saves came from.** Ante 5 Boss 3 saves (15 blinds), Ante 7 Boss 2 (6), Ante 6 Big 2 (2), Ante 6 Boss 1
  (2), Ante 7 Big 1 (1). The 9 saves are on 9 distinct deals. Sol's per-deal recount gives deal sums of 1, 1, 1, 2, 3,
  3, 3, 3 and 9 blinds; 9 of the 26 come from one game (copy 3, deal 980481).
- **Ante 8 Boss.** No save: 0 of the 152 archived candidates, and 0 of the 152 games where LD acted, over 107
  distinct deals. The exact binomial 95% interval, 0 to 2.4%, is descriptive only, because copies share deals. The
  checker's deal-cluster interval reads [0, 0], an artifact of zero events; it gives no useful upper bound. Treating
  the 107 deals as the units, 3.4% (1 - 0.025^(1/107)) is the upper endpoint of a two-sided 95% exact binomial interval
  for the chance of any save across the tested copies of a trigger deal, assuming independent deals (spent deals).
- **LD's action.** About 2.7 discards per acted game (3,377 / 1,231); it keeps digging while hands stay at one and
  the conditions hold. At the Ante 8 Boss: 537 discards over 152 games (3.5 per game). Ranker levels: C1 on nearly
  all rows, C2 on 1, the first-largest fallback on 8, none 0. The pilot shows how often this rule's digs cleared;
  it does not isolate why the replacement cards so rarely made a clearing hand.
- **Bound routes**: high board 358, static preview 879. These count the 1,237 supported archive comparisons through
  the cut (or the whole replay when LD never acted). The live bound and legality checks covered every executed LD
  discard, including those after the cut.
- **Control clears after a candidate**: the 5 pre-registered Mr. Bones rows ((2, 980159), (2, 980187), (1, 980783),
  (2, 980783), (1, 980980), the last a hidden-path audit row). LD declined at each and every replay cleared as
  archived.
- **Deal-level blinds difference** (copies averaged per deal, screened-out zeros included, 1,000 deals): mean
  Δ = 0.00867, sample sd s = 0.1171.
- **Timing.** Cost ratio against the archive 1.10, elapsed factor 1.077, 136.6 s per game, LD 0.092 s per trigger.

## The go rule (section 5)

Inputs: Δ = 0.008667, s = 0.117117; r_c = 6,663.6 / 6,484.6 = 1.0276 (screen-check active over archived seconds), so
c = 103.01 x 1.0276 = 105.85 s; t = 171,644 / 1,245 = 137.87 s (mean active worker-seconds of the 1,245 trigger
games); n = 1,245; f = 1.42. N = ceil((2.8 s / Δ)^2), H(N) = 1.10 x (N / 1,000) x (3,000 c + n t) x f / 43,200.

| case | N deals | H(N), active Mac hours | passes (H ≤ 16 and N ≤ 3,000) |
|---|---|---|---|
| base | 1,432 | 25.33 | no |
| Δ x 0.75 | 2,546 | 45.03 | no |
| s x 1.25 | 2,238 | 39.59 | no |
| t x 1.25 | 1,432 | 27.55 | no |

- **(a) fails** at the base values and at every sensitivity.
- **(b) fails**: 0 net wins in the 3,000 pairs (needs at least 9, wins in at least 2 copies).
- Validity stops clear and the pilot complete: yes.

Computed from `pilot_check.json` by `facts/go_rule.py` (output `facts/go_rule.out`); no build tool computes the go rule.
Both council seats recomputed it independently from the raw records and got the same values.

## What it means

LD does what it was built to do: it saved 9 losing last hands. The pilot recorded zero paired losses. Through the first
LD action, the checker compared supported bounds with the corresponding executed control hands. At every first LD
action, the matching control play ended the run without clearing that blind (close-out wording, Sol trail review). But the effect is small: about 0.009 blinds per deal. None of the saves turned into a win, and it never saved
an Ante 8 Boss. A fresh test that could detect a gain this small would need about 1,400 deals and 25 Mac hours, more
than the plan allows. The lever-decision exposure (1,245 trigger games, 152 at the Ante 8 Boss) was right. What the
pilot adds is the save rate: when every searched option already has a value of zero on the last hand, digging cleared the blind
in 9 of 1,245 games. The pilot does not show why the new cards so rarely made a clearing hand.

## Verdict council (protocol step 6)

Fresh Sol (`advisor/round31_verdict_sol_r1.md`) and Opus (`advisor/round31_verdict_opus_r1.md`) both **AGREE**: adopt
nothing; Round 31 closes with its facts and pilot readouts; the offer collection goes to a separate shop-records facts
pass. Both recomputed Δ, s, t and H(N) from the raw records and matched. Should-fix items are applied above. Other
findings, as the Opus seat reported them (not pre-registered, descriptive):
- Over all 3,377 LD actions, U's route split is static preview 2,528 and high board 849.
- LD tried the Ante 8 Boss 154 times (152 trigger games plus 2 reached after an earlier save) and never cleared it.
  One extra blind beyond the 9 saves was cleared by LD after a save (Ante 8 Big, copy 2, deal 980218); it is inside
  the 26 blinds gained.
- At the Ante 8 Boss the median U / need is 0.23, against 0.61 in the games LD saved; saves rise from 2 of 361 below
  0.2 to 3 of 41 at 0.8-1.0. At the first LD discard, the median U/need was 0.32 across the 1,231 games in which LD acted
  and 0.23 across the 152 Ante 8 Boss trigger games. Round 29's 236 Ante 8 Boss losses scored a median 52% of the
  target across the whole blind. These observations motivate checking earlier shop opportunities (close-out wording,
  Sol trail review).
- Gate (a) still fails without the largest single gain (copy 3, deal 980481: H = 20.5 h) and with the measured
  elapsed factor in place of the frozen 1.42 (H = 19.2 h).
