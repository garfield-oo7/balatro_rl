# Round 34 choice-of-lever council, round 2: Opus seat

Seat: Opus (claude-opus-5-5, high), written 27 Nov 2026. Brief: `notes/decisions/rust_port/round34/lever_brief_r2.md`
(round 1 rules in `round34/lever_brief.md`). I read all four round 1 notes (`advisor/round34_lever_{sol,opus,glm,gemini}_r1.md`).
I did not open `advisor/round34_lever_sol_r2.md`.

Limits kept: read-only, no games, no training, no Mac. The diagnostics were single-process `nice` reads of committed
CSVs, a few seconds each. The scratch scripts are in `/tmp/round34_lever_opus/`: `s19.py`, `s19b.py`, `tr.py`,
`chain.py`, `dd.py`, `slot.py`, `fonly.py`, `gate.py` and `gate2.py`. Their outputs are quoted below because `/tmp` does not last.
The built-in advisor tool (Fable) reviewed the approach once before writing and the draft once after. Its corrections are folded in.

Marks: **[recomputed]** means from this seat's scripts. **[as read]** means read from a file. Every other number is
copied from the file cited next to it.

## 0. What changed my position since round 1

In round 1 I dropped candidate 3, partly because "plain +1M continuations have been flat: shop10 -0.07, shop13
+0.08, shop19 +0.04". **That line was wrong.** None of those three numbers compares a plain continuation with its
own parent:
- shop10 changed the observation version;
- shop13 compared late-start training with a plain continuation;
- shop19's +0.04 is F minus R, a comparison of training-deal streams (README rows shop10, shop13 and shop19).

The committed panel rows do hold the comparison that matters. `data/jackdaw_0.2.3/per_seed.csv` has
all 18 shop19 copies and the three shop13c finals on the same 300 panel deals, greedy, in arm A (network alone) and
arm AO. shop19 is "shop19's plain recipe", the one Stage C's P copies used (README shop26 Stage C row: "**P**
(shop19's plain recipe)"). It also has the whole chain shop10v → shop12c → shop13c, where each link is a plain +1M,
and the chain's two ends in an LH stack (LH2AO).

Table 1 [recomputed, `s19b.py`, `tr.py`, `chain.py`]. Each row is a child minus its parent on the panel (100000-100299,
300 deals, three lineages). The **deal SE** is the SE across deals of the per-deal mean difference (child copies
averaged within lineage, then lineages averaged). It holds the copies fixed and includes the parent's own luck on
these deals.

| Child minus parent (panel) | Arm | Blinds | Deal SE | Wins, child vs parent (rate) |
|---|---|---|---|---|
| shop19, all 18 copies − shop13c | AO | **+0.280** | 0.132 | 134 of 5,400 (2.48%) vs 8 of 900 (0.89%); +1.59 pp, SE 0.45 |
| shop19, all 18 copies − shop13c | A | +0.231 | 0.130 | 123 of 5,400 (2.28%) vs 7 of 900; +1.50 pp, SE 0.46 |
| shop12c − shop10v (+1M) | AO | +0.138 | 0.163 | 10 vs 9 of 900 |
| shop13c − shop12c (+1M) | AO | +0.267 | 0.172 | 8 vs 10 |
| shop13c − shop10v (+2M) | AO | +0.404 | 0.158 | 8 vs 9 |
| shop13c − shop10v (+2M) | **LH2AO** | **+0.364** | 0.164 | 13 vs 12 |

**Per copy.** In arm AO, 15 of the 18 shop19 copies are above their parent on blinds, one ties and two are below (−0.43 to +0.81). All 18 have
positive net wins (+1 to +9 per 300 deals) [recomputed, `s19.py`].

**Sol's screen, in shop19 terms.** Each shop19 slot gives one copy per lineage (fa, fb, fc, ra, rb, rc), the same
shape as Sol's screen. In AO, these six "slot" triplets measured:
- **blinds:** +0.19 to +0.41;
- **net wins:** 9 to 20 per 900 games;
- **per-deal SD of the 3-copy mean:** 2.84-2.98 blinds and 0.081-0.117 wins [recomputed, `s19b.py`].

**Transfer into an LH stack** [recomputed, `dd.py`]. Take the per-deal difference of differences: (shop13c −
shop10v in LH2AO) minus (shop13c − shop10v in AO). It is **−0.040, SE 0.068**. So the +2M continuation's gain carried
into the LH stack in full, within about ±0.13. LH2AO runs LH from Ante 5 (`ARMS["LH2AO"]` has no `lh_var`, while
`LH2AOa4` sets ante 4; `scripts/rust_scripted_shop.py` lines 79 and 106 [as read]). The baseline runs LH from Ante
4, so its network plays fewer hands.

**Where Sol's slot-1 copies sit** [recomputed, `slot.py`]. On C2-O's 2,000 spent deals (AO1C), slot 1 averages
14.794 blinds against 14.639 for all 15 P copies. Within its lineage, slot 1 ranks 2nd, 2nd and 1st of five (14.727,
14.931, 14.725). Sol takes slot 1 from Round 33's shadow cohort. I did not check how that cohort was picked, and
C2-O's per-copy means existed before Sol's note. I report the ranking as a fact and keep the slot as it is; it may
put the forecast slightly high if slot 1's lead is partly deal luck (2,000 deals per copy, so mostly not).

**Shading the win numbers.**
- The +1.59 pp rests on the parents' 8 of 900 panel wins in AO. That is about 2 SE below shop13c's 47 of 3,000
  (1.57%) on 970000-970999 (README shop19 row, vouchers block).
- Off the panel, the shop19 children won 361 of 18,000 (2.0%) on 950000-950999, a different block, so it is not
  paired.
- Wins were flat in the other links (+0.1, −0.2 and −0.1 pp) and in LH2AO (13 vs 12).
- So the **blinds** gain of a plain +1M is consistent: about +0.14 to +0.28 per link, each link at most about 2 SE.
  The **win** gain is not established.
- These are descriptive comparisons on one 300-deal block, not a forecast of another +1M. Stage C's C1 did not
  repeat at C2-O, which is the standing warning.

**What this does to the council's facts.** Item 3 ("No record compares P with the parents in any stack on the same
deals") is literally true for the P copies. But the same recipe *has* been compared with the same parents on the same
deals, twice over in arm A and arm AO, and the result was positive. GLM's −0.06 (a cross-block comparison) and my
round 1 "flat" are both superseded by Table 1.

## 1. Sol's strongest point: "the claim is about deploying three fixed copies, so the deal is the unit"

**I accept it.**
- My round 1 power figure (15 vs 3 copies, detectable 0.39-0.45) answers a recipe question: "does a +1M continuation
  help on average over training seeds?". The headline never asks that. The baseline is three fixed networks.
- Replacing them with three other fixed networks is a deployment claim. For that claim the right unit is the deal,
  paired across arms, with the copies held fixed. That is how Rounds 27 and 29 judged RR78 and LHF.
- Sol pins slot 1 mechanically before any play, so the claim has no winner's curse.
- The price: a pass says nothing about whether another training seed of the same recipe would help. For a decision
  about what the headline stack runs, that is the right trade.

**It also changes my round 1 conclusion** that "no learned-shop candidate has a forecast a training design can
detect within the budget". That holds for recipe claims, where copies are the unit. It does not hold for deploying
fixed trained copies. There, about 1,500 paired deals detect about 0.21 blinds at 80% power (section 3.3), and Table 1
gives the same recipe a measured +0.28 in the own-hands stack. So the learned shop has a detectable route into the
headline: train copies, then judge the fixed copies by deal in the headline stack. Candidate A is the first test of
that route, and it trains nothing because the copies already exist.

## 2. S1-S5

**S1 (settled facts): AGREE, with two labelled additions (non-blocking).**
- **Addition to item 3:** "The same recipe has been compared with the same parents on the same deals. shop19's 18
  plain +1M continuations of the shop13c finals (P's recipe) minus shop13c on the panel: AO +0.280 blinds (deal SE
  0.132), A +0.231 (0.130). In AO, 15 of 18 copies are above their parent on blinds (one tie, two below) and all 18 have positive net wins.
  Wins were 2.48% vs 0.89%, but the parents' panel win rate sits about 2 SE below their 970000 block, and wins were
  flat in the other chain links. The +2M continuation shop13c − shop10v carried into LH2AO in full (difference of
  differences −0.040, SE 0.068). Descriptive; one 300-deal block."
- **Addition to item 7:** the "2.5-5 times" ratio is an evaluation ratio. A training lane plays about 9,500 games in
  about 22.8 minutes on about 5 cores (campaign log row 1312: "22.7-22.9 min per lane (726-733 steps/s, three side by
  side)" [as read]). That is roughly 0.7 core-seconds per game, an **estimate**, because games per lane and cores per
  lane are assumed rather than read from a log. Added scoring of 7-18 s per game then makes a training lane about
  10-25 times a plain lane. Concretely: 9,500 × 7-18 s over 4 native threads is about 4.6-12 h of wall time per lane,
  and a 15-copy verdict needs 5 waves of 3 lanes, about 23-60 Mac hours of training alone. This matters only if the
  lever is B. If so, the scorer's cost per board is a condition of B, to be priced from a test before any lane runs.

**S2 (the keep channel closes without a build): AGREE.** My round 1 note offered this. Item 2's recompute matches the
number at the centre of my own estimate:
- games where every R buy was later sold +0.944;
- games where at least one was kept +1.134;
- about +0.02 blinds per game after weighting by the share of fully undone games.

My RR78K forecast (+0.02 to +0.04) sat under its own +0.05 kill. Spending a build, a review and a (b2) completion run
on a likely stop is not worth it when the same models close the question. No RR78K build and no (b2) completion run
in Round 34. (b2) stays unresolved under Round 33's frozen plan.

**S3 (the lever): AGREE. I choose (A), Sol's P-in-baseline deployment test, with the kill in section 3.2.** Neither
my kill wording nor my preferred verdict metric blocks. Both go to the freeze. I do not block (B).
I block (C) as stated, for the reasons in item 9. Section 3 gives the reasons and the numbers.

**S4 (does Round 34 train?): AGREE that each seat answers. My answer is no.** Round 34 trains nothing. The reasons
and the condition under which the next round trains are in section 4.

**S5 (review weight): AGREE.**
- Full review, at most 3 rounds, applies to: the new LHF route admission, the six model pins and the deal lists
  (pilot, fresh, panel), the control-export interpretation (Round 29's `world_*` columns), the join and duplicate
  checks, and the gate arithmetic.
- One round applies to launch logging and formatting.
- One real-job smoke on the new route.
- (A) touches neither `native/` nor the observation code, so there is no clean-clone regression.
- One blind Gemini code review of the admitting code alongside Sol's, and one GLM recompute of the verdict numbers at
  the result: accepted.

## 3. My S3 choice: (A)

### 3.1 Forecast (T1: a planning forecast built from named measurements, not a measurement of P in LHF)

| Ingredient | Value | Source |
|---|---|---|
| Same recipe minus the same parents, own-hands stack | +0.280 blinds (SE 0.132) | Table 1, panel AO [recomputed] |
| Carry-over of a continuation's gain into an LH stack (Ante 5+) | difference of differences −0.040 (SE 0.068) | Table 1, shop13c − shop10v [recomputed] |
| Slot 1 against the P mean (C2-O, AO1C) | +0.155 blinds; ranks 2 / 2 / 1 of five | `slot.py` [recomputed] |
| Overlap with RR78 and LHF | **unmeasured**: no child network has a row in any RR stack | `per_seed.csv` agent list [as read] |

**Central planning range in LHF2RR78AOa4: about +0.10 to +0.25 blinds per game, and wins between 0 and +1 point.**
- The lower end allows for RR78 already making some of the shop improvements a better network would make.
- It also allows for LH taking hands from Ante 4 rather than Ante 5.
- Wins are the weaker part. They moved in one of the four comparisons in Table 1.

### 3.2 First step and kill (stated now)

**First step: Sol's, as Sol specified.**
1. Admit one new named LHF route with pinned code, obs v2, greedy and the six model hashes (`shop26c2p1_s{1,2,3}+ov2`
   and `shop13c_s{1,2,3}+ov2`), with explicit copy-deal lists for the smoke, pilot, fresh and panel stages.
2. Run a 24-game smoke: 12 parent games replayed against Round 29's archived `world_*` outcomes, and 12 candidate
   games.
3. Run the pilot: the three P slot-1 copies on the 300 deals of 980000-980999 picked by SHA-256 order, paired with
   Round 29's stored LHF2RR78AOa4 controls.

**Kill (my wording): stop unless both of these hold.**
- The equal-lineage paired mean blinds difference over the 300 deals is **at least +0.10**.
- Net wins over the 900 copy-deals are **at least 0**.

**Further stops, as Sol stated them:**
- the fresh stage would price above 30 active Mac hours;
- the pilot's paired deal SD implies a fresh-stage 80%-power detectable effect above 0.25 blinds on 1,500 deals
  (a per-deal blinds SD above 3.46), or Sol's win bound (detectable lift above 1.00 win point, a per-deal win SD
  above 0.1383);
- any parent replay in the smoke differs from its Round 29 record;
- any game is missing or invalid.

**Why I prefer a blinds-led gate to Sol's "at least 5 net wins".** The simulation draws 300 deals with a bivariate
normal: blinds SD 2.9 per deal (measured above, 2.84-2.98), win SD 0.12 (Sol's floor) or 0.15, and the blinds/wins
correlation 0.26 (mean of the six shop19 triplets, 0.16-0.37) [recomputed, `gate.py`, `gate2.py`]. Each cell is the
probability that the pilot passes.

| True effect (blinds, wins) | Sol: ≥ 5 net wins (win SD 0.12 / 0.15) | Sol + blinds ≥ 0 | Mine: blinds ≥ +0.10 and net wins ≥ 0 (0.12 / 0.15) |
|---|---|---|---|
| 0, 0 | 0.23 / 0.28 | 0.15 / 0.18 | **0.18 / 0.18** |
| +0.15, +0.4 pp | 0.44 / 0.45 | 0.39 / 0.40 | 0.50 / 0.47 |
| +0.25, +0.8 pp | 0.67 / 0.64 | 0.64 / 0.61 | 0.74 / 0.70 |
| **+0.25, 0 pp** (the shop13c − shop10v pattern) | **0.24 / 0.28** | 0.23 / 0.27 | **0.46 / 0.46** |
| +0.30, +1.0 pp | 0.76 / 0.72 | 0.74 / 0.70 | 0.83 / 0.80 |

- My gate passes a null less often than Sol's (18% vs 23-28%).
- It passes every real effect more often.
- It passes about twice as often in the one pattern the records actually show twice, a blinds gain without a win
  gain. A pure wins gate would most likely stop that case.

**Sol's gate is acceptable to me.** If Sol keeps "≥ 5 net wins", I ask only that it add "and paired blinds ≥ 0",
which cuts the null pass from 23% to 15% for 1-5 points of power. (My 23% against Sol's 21% comes from the
cutoff: I count a pass at 4.5 net wins or more on the normal approximation; it is not a disagreement.) I do not block either version. The freeze picks one
gate, and the table above is its evidence.

### 3.3 Mac hours, from measured runs

Two measured anchors:
- Round 29's panel as run: 900 LHF2RR78AOa4 games on the Mac at W = 12, 17:12Z to 19:4xZ on 22 Nov, so about
  2.5 h (campaign log row 2026-11-22T19:49:44Z [as read]). The plan's 2 h 25 min in `round29/panel/README.md` was
  an inferred figure (Round 27's measured 2 h 17 min times 1.062).
- Sol's Round 32 rate: 1,655 recorded games in 5.09 active Mac hours, which is 924 games in about 2.84 h.

Costs:
- **To the first kill** (smoke and pilot, about 924 games): **about 2.5-3 active Mac hours**. A better network may
  play slightly longer games, which changes this by about 1-2%.
- **Fresh verdict** (1,500 deals 927000-928499, both arms, 9,000 games): **about 24-28 active Mac hours**, inside the
  30-hour cap. The control arm also leaves a fresh baseline record that later rounds can reuse.
- **Panel** (100000-100299): the candidate arm is about 2.5-2.9 h. Stored `shop13c_s*+ov2+shopLHF2RR78AOa4` panel rows
  exist [as read, `per_seed.csv`]; replaying both arms is about 5-5.7 h.
- **Expected spend at zero true effect:** about 3 + 0.18 × 26, so about 8 Mac hours. Near the central forecast it is
  about 3 + 0.6 × 26, so about 19.

### 3.4 What comes after a pass

**Fresh verdict on 1,500 deals.** At a blinds SD of 2.9 per deal and a win SD of 0.12 [recomputed, `gate.py`]:
- Detectable at 80% power: **0.21 blinds** or **0.87 win points**.
- Power on blinds: 0.52 at +0.15, 0.92 at +0.25, 0.98 at +0.30.
- Power on wins: 0.36 at +0.5 pp, 0.73 at +0.8 pp, 0.90 at +1.0 pp.

**My preference for the verdict rule** (non-blocking, for the freeze): HELPS when the paired 95% blinds interval is
above zero **and** the win difference's point estimate is at least zero, with the win interval reported. This is the
blinds-primary rule Rounds 27 and 29 used. The precedent in Table 1 (blinds up, wins flat) is the case a wins-primary
rule would most likely leave unresolved. Sol's wins-primary rule is also coherent, because the headline is the win
rate. The freeze decides.

**A HELPS verdict:**
- swaps the baseline network, which is the learned shop's first entry into the headline;
- leads to the panel row;
- opens the training route in section 4.

**A negative or unresolved verdict** keeps the current baseline.

## 4. S4: Round 34 does not train. What would make the next round train

**No.** Round 34 trains nothing. This is still the learned shop's turn: (A) asks whether the product of the last
shop training (Stage C's +1M) improves the headline stack. No round has asked that yet.

**What makes the next round train.** A pass in (A)'s fresh verdict, meaning P slot-1 beats shop13c in LHF2RR78AOa4 on
fresh deals. Then the cheapest learned-shop lever has both a measured basis and a detectable design:
- **The lever:** continue the deployed P copies another +1M (about 23 minutes and about 2 core-hours per lane on the
  Mac, campaign log row 1312).
- **The design:** judge the new fixed copies against the deployed ones by deal in the headline stack, as in (A).

The chain in Table 1 (+0.14, +0.27 and +0.28 per +1M on the panel) is descriptive and is not a forecast for another
+1M. Each link is at most about 2 SE, and C1 not repeating at C2-O is the warning. A pass in (A) would turn it into a
measured carry-over into the headline stack.

**If (A) fails**, plain continuation earns no training round. A learned-shop round then needs one of two things:
- a mechanism with a measured ceiling that RR78 at test time does not already supply (round 1 sections 3.4-3.5);
- a recipe-level budget of about 30-65 copies per arm.

Either way, the owner should be told plainly why.

**For the owner, in one line:** a learned shop does not need 30 trained copies to prove itself, because the trained
copies can be tested as fixed players on many deals. Round 34 runs that test on copies that already exist, and its
answer decides whether the next round trains more of them.

## 5. On the other options

**(B) shop_score.** I do not block (B), for Round 34 or later. It is my second choice. I do not think it should
be Round 34's lever, for these reasons:
- Its forecast is a capture model (item 8).
- Its main named mechanism, keeping R's buys, is worth about +0.02 (item 2).
- In the headline stack, RR78 already supplies most of the +0.65 that its forecast scales from.
- Its training cost per lane is 10-25 times a plain lane at R's measured scorer rate (S1 addition).
- A 3-vs-3 mechanism screen cannot gate on blinds (item 5). The run10 precedent shows a used feature with no gain.

If (A) fails and the owner still wants a learned-shop try, (B) is my second choice, priced first from a scorer cost
measured in a test.

**(C) GLM's deck rule.** I block it as stated:
- it has no defined rule;
- a Tarot buy needs a targeting policy, and none is defined;
- the exposure source is Mac-side and unchecked (item 9).

It can return with a defined rule and a checked screen.

**(D)** None.

## 6. Things I checked in the round 1 notes and found wrong

1. **My own round 1, section 7, item 4.**
   - "Plain +1M continuations have been flat: shop10 −0.07, shop13 +0.08, shop19 +0.04" is wrong. None of those is a
     child minus its parent (section 0, README rows shop10, shop13 and shop19).
   - "15 copies against 3, detectable 0.39-0.45" answers a recipe question, not Sol's deployment design.
   - "About 10-35 Mac hours" overstates the cost to the first kill, which is about 2.5-3 h (section 3.3).
2. **Gemini r1, Alternatives item 3.** The "shop19f beat shop13c by +0.246 blinds (SE 0.060, 8/9 positive)" mean
   is right: the F copies in AO give +0.063, +0.043, +0.58, +0.573, +0.10, +0.283, +0.153, 0.0 and +0.42 [recomputed,
   `s19.py`]. The SE is not. 0.060 is a copy-level SE that ignores the parents' shared luck on the same 300 deals.
   The deal-cluster SE is 0.141 for the nine F copies (+0.246) and 0.132 for all 18 [recomputed, `fonly.py`,
   `s19b.py`].
3. **GLM r1, Feasibility table.** "(b2) RR buys later sold: 35.1% of 6,422 trades" is unreconciled with two other
   recomputes of the same record: Sol's 28.5% (1,830 of 6,422, `round34_lever_sol_r1.md`) and my key-matched 26.3%
   (`round34_lever_opus_r1.md` section 3.3). GLM's figure probably counts something different. It does not change
   the keep-channel conclusion.
4. **GLM r1, Route, candidate 3.** The −0.06 forecast is superseded. Beyond item 3's point about different deals and
   reorder, Table 1 shows a same-deal comparison of the same recipe with the same parents at +0.23 to +0.28.

S1: AGREE
S2: AGREE
S3: AGREE
S4: AGREE
S5: AGREE
VERDICT: AGREE
ORDER: A, B; A tests at about 3 Mac hours whether the learned shop's last training already improves the headline stack, with a measured same-recipe basis (+0.28 blinds on the panel, full carry-over into an LH stack), while B's forecast is a capture model and its training cost per lane is not yet affordable.
