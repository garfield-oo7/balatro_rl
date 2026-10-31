# Advisor round: ft01 close-out and the next experiment (31 Oct 2026)

Fresh advisor; no part in proposing, reviewing or running ft01. Read: AGENTS.md (the new aim: an agent that wins
Red Deck at White Stake, headline number the panel win rate), `notes/campaign_protocol.md`, the frozen
pre-registration (sha256 recomputed: ae1c6b69..., matches the freeze row), `ft01_facts.md`, the draft review, the
whole campaign log (33 rows), `gapw01_closeout.md`, the README results table, entry 35's structure, the training
logs `logs/ft01_s{1,2,3}.log`, `logs/ft01_primary.py`, and the data named below. Recomputed at 1 core from
`data/jackdaw_ca0c061/per_seed.csv`, `runs/step0_lookahead_shopC/per_seed.csv`, `data/ft01/batch2_*.json`,
`data/gapw01/batch2_*.json`, `failure_analysis/summary_ft01@1M.txt`, `hand_play_ca0c061_ft01_s*.txt` and
`data/training_curves.csv`. Nothing edited, nothing trained, no panel tool run. Under the owner's standing
instruction this round replaces the owner's review for the close-out and chooses the next experiment.

Plain-language note for the owner. ft01 took the three gapw01 "clones" (networks trained to copy the lookahead
teacher's hand play) and let PPO train them further for 1M steps, with the scripted shop C buying for them. The
question was whether learning from its own outcomes adds blinds to a copy, and whether the copy's knowledge survives.

## 1. Verdict check: IMPROVES under the frozen rule, and marginal

Every number in the verdict row recomputes from `per_seed.csv` (300 panel seeds, greedy, paired per panel seed,
95% CI = 1.96 sd / sqrt(300)):

| K | ft01_sK@1M + C | gapw01_sK + C | difference | better / worse | per-seed CI |
|---|---|---|---|---|---|
| 1 | 11.06 | 10.97 | **+0.09 +/- 0.54** | 106 / 101 | -0.45 to +0.63 |
| 2 | 11.24 | 10.75 | **+0.49 +/- 0.52** | 114 / 89 | -0.04 to +1.01 |
| 3 | 11.29 | 10.49 | **+0.80 +/- 0.53** | 124 / 91 | +0.27 to +1.33 |
| copies-mean | 11.20 | 10.74 | **+0.46 +/- 0.36** (CI +0.10 to +0.82) | | |

Frozen rule: IMPROVES needs every seed's mean above zero (yes: +0.09, +0.49, +0.80) and the copies-mean CI above
zero (yes, by 0.10). **IMPROVES is the correct reading of the frozen rule.** It is marginal in two ways the write-up
must say: seed 1's gain is +0.09 with a CI that straddles zero, and the copies-mean CI clears zero by 0.10, less
than a third of its half-width.

**The panel tool's "no measured difference" line.** `scripted_shop._verdict` (line 877) applies run08's rule:
IMPROVES only if every per-seed CI is above zero. Only seed 3's is. The two rules were both pre-registered, for
different experiments; ft01's frozen rule is gapw01's (every mean above zero plus the copies-mean CI), and that is
the one that counts here. The write-up should present it in one sentence: "IMPROVES under the pre-registered rule
(+0.46 +/- 0.36, every seed's mean above zero); under run08's stricter per-seed rule, which the panel tool prints,
it is no measured difference, because only seed 3's own interval clears zero." Both readings agree on the
substance: a small gain, 0.1 to 0.8 blinds, that leaves every copy on the known plateau. A tooling note for later,
not now: `_verdict` should take the rule from the recipe's registration rather than apply run08's to every recipe.

**Beside it (all recomputed, all as logged):** vs run07_sK + C -0.15 / -0.50 / -0.08, copies-mean -0.24 +/- 0.32
(CI -0.56 to +0.07); vs run08_sK + C -0.47 / -0.04 / -0.05, copies-mean -0.19 +/- 0.32; vs run10_sK@2M + C +0.19
+/- 0.50 (s1), +0.13 +/- 0.51 (s3); vs the lookahead + C (13.09) -2.02 / -1.85 / -1.79, copies-mean -1.89 +/- 0.46.
No seed's CI is above run07 + C, so the bar is not passed: the pre-registered exit case is "IMPROVES but no seed past
run07 + C".

**Extension rule:** needed NO MEASURED DIFFERENCE at 1M. Not triggered; 1M is final. Correct.

### Every prediction and readout, item by item

| Item (pre-registration section) | Stated | Measured | Outcome |
|---|---|---|---|
| Hypothesis: above the clone on every seed | every mean > 0 | +0.09 / +0.49 / +0.80 | met (seed 1 barely) |
| Prediction: per seed +0.4, range -0.3 to +1.2 | range | +0.09 / +0.49 / +0.80 | met, all inside |
| Prediction: copies-mean vs run07 + C about -0.3 (-0.9 to +0.4) | range | -0.24 +/- 0.32 | met |
| Gate (a): approx_kl <= 0.02, clip <= 0.15 over 12 rollouts, first 500k | lines | max 0.0098 / 0.078 | never near |
| Gate (b): @500k minus clone > -1.0; prediction -0.3 to +0.4 | line, range | +0.27 +/- 0.52 | met (s2 +0.47, s3 +0.96: above the range, reported) |
| Expected precision: per seed about +/- 0.50; copies +/- 0.29 to 0.34; "may come out tighter" | | 0.52 to 0.54; 0.36 | slightly wider; the tighter CI did not happen (ft01 vs its clone correlate 0.54, below gapw01's inter-copy 0.62 to 0.65) |
| Readout 1: exact agreement 0.50 -> 0.42 to 0.48 at 1M | range | 0.350 / 0.363 / 0.353 | **missed on all three**; at the proposal's 0.35 "erased" line |
| Readout 1: share of gap lost rises but stays under 0.35 | < 0.35 | 0.327 / 0.269 / 0.260 | met; s1 rising (0.236 -> 0.268 -> 0.327) and near the line |
| Readout 2: deaths holding a discard the lookahead clears, 70 -> 56 to 85 | range | 72 (of 133 holding) | met |
| Readout 2: deaths below 6 blinds, 48 -> fewer | < 48 | 52 | **missed** (s2 / s3 panel: 49 / 49 vs 55 / 63, fewer) |
| Readout 2: weak-board deaths 92 -> 110 to 130 | range | 86 (29%) | **missed**; it fell; in-reach 200 (68%) |
| Readout 3: explained variance > 0.4 throughout | line | min 0.589 / 0.554 / 0.562; end 0.80 / 0.77 / 0.76 | met |
| Readout 3: training mean ante starts 3.4 to 3.6 | range | first rollout 3.39 / 3.37 / 3.44 | met (see correction 3) |
| Readout 4: SellJoker and non-hand actions under 1% | < 1% | SellJoker 0.04 / 0.16 / 0.11% of actions; sells 0.02 to 0.085 per episode | met |
| Readout 5: five-card discard share, no direction predicted | reported | 66 / 71 / 65% -> 41 / 15 / 34% (lookahead 40%); s2 mostly four-card | measured; moved down on all three |
| Readout 6: plain rows within +/- 0.5 of the clone | band | 3.24 / 3.23 / 3.12 vs 2.90 / 2.86 / 2.77 (+0.34 / +0.37 / +0.35) | met |
| Monitoring at 300k: mean ante > 2.5, SellJoker < 2%, EV > 0.2 | | 3.9 to 4.1; < 0.2%; > 0.55 | clean |
| Monitoring: truncations, dead ends, steps/s under 12 | | 0, 0; windows 15 to 17, 14 overall with the gate panel beside | clean |
| Memory check at 10 min and before the gate | 1.5 / 2.5 GB lines | 6,340 MB; 6,401 MB | clean, 2 panel workers per the rule |
| Harness: three deal prefixes | | TRAIN1x / 2x / 3x logged | met |
| Arm A identical to the recorded plain rows | | 900 of 900 games, score checks 0 unexplained | met |

Nothing pre-registered went unmeasured. Three of the six readout predictions missed (exact agreement, deaths
below 6 blinds, weak-board rise); the primary and the two panel-level predictions were met. Not pre-registered but
worth one line: zero-blind games fell from 7 / 9 / 7 (clone) to 2 / 3 / 2, so PPO fixed the clone's early
collapses, while games below 6 blinds hardly moved.

## 2. What ft01 shows and does not show

**The gain is real but small, and it arrived early.** The @500k checkpoints sit +0.27 / +0.47 / +0.96 over the
clone (copies-mean +0.57 +/- 0.37), the @1M ones +0.46; the paired slope @1M minus @500k is -0.18 / +0.02 / -0.16,
copies-mean -0.11 +/- 0.26. In the training logs the mean ante reached rose from 3.4 to about 4.0 within the first
40 rollouts (about 170k steps) and then stayed between 3.8 and 4.1 for the remaining 830k on every seed. So the
whole gain is in the first 200k steps, and the next 800k changed the panel by nothing we can measure.

**Where it lands is the plateau every PPO agent in this project reaches with shop C.** ft01@1M + C 11.06 to 11.29;
run07 + C 11.21 to 11.74; run08 + C 11.28 to 11.54; run10 + C 11.14 to 11.76. ft01 is at the low end, inside every
CI, and -0.24 +/- 0.32 below run07's three copies. The near-oracle hand player with the same shop scores 13.09.

**"The prior helped" or "PPO from any start reaches the same plateau"?** The data say: both, in the sense that
matters. Evidence for "same plateau": the panel level (above); the training curve went flat at mean ante 4.0, which
is where run08 ended after 5M steps (3.8 to 3.9 in `training_curves.csv`); batch-2 exact agreement fell from 0.50
to 0.35 on all three seeds, which the proposal itself named as the "prior erased" line; scored-play agreement fell
from 0.76 to 0.78 down to 0.55 to 0.59 (`scored_menu_play` in the batch-2 JSONs, not logged); kind-right fell from
0.81 to 0.75. Evidence for "the prior helped": speed. The references trained from scratch in this env were at 10.29
(run10_s1@1M + C, one seed) and 10.87 to 11.24 (run08 / run10 @2M + C) where ft01 was already at 11.2 to 11.45 by
500k; run08_s1's training mean ante was 3.1 at 1M and did not reach 3.9 until about 4.5M. So the clone bought
roughly 1.5M to 4M steps of training, a sample-efficiency gain worth having for L2 (a start that already plays), but
no higher ceiling. What the prior did not do is survive as the teacher's choices: the network kept the teacher's
play-or-discard judgment in part (share lost 0.26 to 0.33, discard share 0.30 to 0.36 against the teacher's 0.25)
and replaced the exact plays. Without a destructive dip at 500k, "catastrophic forgetting" is the wrong word; the
honest phrase is "the teacher's specific choices were replaced by choices that score the same".

**What would settle it, cheaply.** Batch-2 agreement of run10_s1 and run07_s1 with the teacher (never measured;
about 10 CPU-minutes each with `agreement_readout.py --model`). If a from-scratch PPO agent also scores about 0.35
exact and 0.75 kind-right, ft01's 0.35 is the plateau's natural agreement and nothing of the prior is left to see;
if from-scratch sits at 0.25, a residue survives. Queue it; it changes the write-up's wording, not the decision.

**Win rate, the new headline.** ft01@1M + C wins 4 / 2 / 4 of 300 (1.1%; Wilson 95% CI for 4 of 300: 0.5% to
3.4%). The clones win 2 / 2 / 3, run07 + C 3 / 2 / 2, run08 + C 3 / 3 / 4, run10 + C 2 to 5; pooled over the eleven
PPO copies with shop C, 32 wins in 3,300 games (0.97%). The lookahead + C, the best hand player we have with this
shop, wins 2 of 300 and dies on a board the hand cannot carry in 201 of 298 deaths. Every hand-play route, PPO,
clone or search, lands at 1% wins with shop C, and 0.7% for the near-oracle. ft01 did not move the win rate and no
hand-play experiment can: the board that shop C builds is what stops runs at Antes 5 to 8 (ft01_s1's deaths by ante
18 / 34 / 44 / 69 / 73 / 41 / 13 / 4; in-reach falls from 100% at Ante 1 to 41% at Ante 6; mean xMult at death
0.18, 1.00 at the four Ante-8 deaths).

**Why not a 2M extension.** The rule did not trigger, the training curve has been flat for 800k steps, the 500k to
1M slope is -0.11 +/- 0.26, and both from-scratch references at 2M are below ft01@1M. 35 h of box time would most
likely buy a second reading of 11.2. Rejected.

## 3. Next experiment: shop01, the network learns shop C's job (L2)

**Why this and not something else.** Under the win-rate aim the question is what stops runs, and section 2 says it
is the board, not the hand. The scripted-shop route has already been pushed: C2, D2 and E2 (a money reserve from
Ante 3) scored 9.5 to 10.5, below C's 11.2 to 11.7; C2s equalled C. A script that values a joker by "score with
minus without on today's hands" cannot see that an xMult joker bought at Ante 2 wins Ante 7; a learned value
function can, in principle, which is what the roadmap's phase 3 and `design_ideas.md` ("economy via the value
function") say. But PPO learning the shop from scratch beside hand play gives a bad shop (run07 / run10 own shop
7.6 to 7.9, against 11.2 to 11.8 with C; run08 and ft01, trained with C in the loop, never learned one: 3.0 / 3.2),
and run10_s2 sold its jokers and was stopped. The project's own recipe for a hard sub-skill, proven on hand play,
is clone a teacher, then fine-tune: that is teacher01 to ft01. Shop C is a teacher that costs nothing to query and
labels any state the student reaches, so the DAgger step that was too expensive with the lookahead is cheap here.
Rejected alternatives: the 2M extension (above); a KL-to-clone fine-tune (the prior is not what limits the plateau);
more hand-play cloning (gapw01 close-out: no lever reaches run07 + C, and run07 + C does not win); more scripted
shop arms (tried, worse or equal, and a script cannot plan across antes).

**Question.** Can the network, starting from ft01's hand play, learn to make shop C's decisions itself, so that the
agent plays whole runs with no scripted crutch, at C's level?

**Hypothesis, with the win-rate effect.** Cloning shop C's shop and pack decisions into ft01_sK@1M (shop and pack
phases only; the hand-play logits regularised toward their start) lifts the agent's own-shop panel row from 3.24 /
3.23 / 3.12 to within 1.0 of ft01_sK@1M + C (11.06 / 11.24 / 11.29), and its own-shop win rate from 0 of 300 to
about 1% (2 to 4 of 300: C's level). That is the first agent in the project that wins any run without the script.
It does not raise the win rate above 1%: that is the step after, PPO on the learned shop with the critic carrying
money and joker value, which only becomes possible once the shop is in the network. Mechanism prediction: shop
decisions agree with C on at least 80% of boards on a held-out set; own-shop sells outside the shop stay under 1%.

**Baseline, named.** ft01_sK@1M, K = 1, 2, 3 (`runs/ft01_sK/ckpt/ppo_1000000_steps.zip`): own-shop rows
`ft01_sK@1M` 3.24 / 3.23 / 3.12, and the + C rows 11.06 / 11.24 / 11.29 as the ceiling the clone is measured
against.

**The one change.** Behaviour cloning on shop-phase decisions labelled by shop C, from the ft01 weights: the
student plays training-seed games with its own hand play and its own (initially poor) shop; at every shop and pack
decision C's choice is recorded as the label (DAgger: labels on the states the student reaches, with C's action
taken with probability beta that decays from 1 to 0 over the collection); BC on those labels into the shop-action
logits of the 640-action table, with the hand-play head held near its start (a KL or L2 term to the ft01 weights,
or frozen). Panel rows: `shop01_sK` own shop (the primary) and `shop01_sK + C` (the arm-A check becomes "hand play
unchanged": it must stay within the clone's +/- 0.5 band of ft01_sK@1M + C).

**Primary rule sketch.** Per panel seed, paired: shop01_sK (own shop) minus ft01_sK@1M + C. The bar is
non-inferiority, not superiority: REACHES C if every seed's mean is above -1.0 and the copies-mean CI is entirely
above -1.0; FAILS if the copies-mean CI is entirely below -1.0; otherwise no measured reading. Headline beside it:
own-shop win rate per seed with Wilson CIs, pooled over 900 games, against C's pooled 10 of 900 (ft01@1M + C).
Readouts: shop-decision agreement with C on held-out boards; jokers held and xMult at death by ante (from
`failure_analysis.py`); sells, rerolls, pack skips per episode; the ft01 + C row as the hand-play check.

**Cost on this box (8 cores; no compute now).** Label collection is panel-style play at about 300 games per 30 min
at 6 workers (gapw01's + C panels), with about 10 shop visits and 25 scripted shop steps per game (ft01 logs), so
3,000 games give about 75k labelled shop decisions in about 5 h; BC itself is minutes to an hour (train_bc's
29k-decision runs took 40 to 55 min). Then three own-shop panels and three + C panels at 30 min each. About 10 h of
box time for three seeds, plus one to two days of tooling: a shop-decision recorder with C as the labeller, a
shop-phase BC path in `train_bc.py` (the hand-play path exists), and registration in `reevaluate.py` /
`scripted_shop.py`. If the jackdaw upgrade's Rust speed-up lands, the collection and panels shrink with it; the
design does not depend on it. Everything above is queued until after the upgrade, per the owner's instruction.

**Gates and what would make me wrong.** Seed-1 gate after BC: shop01_s1 own shop below 7.0 (worse than run07's own
learned shop, 7.87) stops seeds 2 and 3 for an advisor round. If the clone reaches C's level but the hand-play row
drops by more than 0.5, the shared trunk cannot hold both skills at this size and the next design is a separate
shop head. If the clone cannot get within 1.0 of C with 75k labels, C's decisions depend on its 32 sampled hands in a
way the observation does not expose, and the fix is features (joker value estimates in the observation), not more
labels.

**Pre-registration items the thread must write before freezing:** the exact flags; which actions count as shop
phase (`BuyCard`, `Reroll`, `SellJoker`, `SellConsumable`, `OpenBooster`, `PickPackCard`, `SkipPack`,
`RedeemVoucher`, `UseConsumable`, `CashOut`, `SkipBlind`? decide and name them); the beta schedule; the held-out
set; the regularisation of the hand head; the registration names (`shop01_sK`, own `--out` folders); the
collection's seed prefix so training seeds never touch panel seeds.

## 4. What the write-up must say (entry 36, README row)

1. **Verdict, both readings, marginal.** IMPROVES over the clone by the frozen rule, +0.46 +/- 0.36 (CI +0.10 to
   +0.82), per seed +0.09 / +0.49 / +0.80; under run08's per-seed rule (the panel tool's line) no measured
   difference, since only seed 3's interval clears zero. Say which rule was frozen and that both agree on the size.
2. **The bar not passed.** -0.24 +/- 0.32 vs run07 + C, -0.19 +/- 0.32 vs run08 + C; no seed's CI above either;
   +0.19 / +0.13 (CIs include zero) vs run10@2M + C; -1.89 +/- 0.46 vs the lookahead + C. The pre-registered exit:
   L1 hand play is at this network's ceiling, move to L2.
3. **Gain by 500k, flat after.** @500k copies-mean +0.57 +/- 0.37; slope to 1M -0.11 +/- 0.26; training mean ante
   flat from about 200k. The extension rule did not trigger and a 2M run was not run; say why.
4. **The prediction table** of section 1 in full, met and missed, as entry 35 did. The three misses (exact agreement
   0.35, not 0.42 to 0.48; deaths below 6 blinds 52, not fewer; weak-board deaths fell to 86 instead of rising)
   each with one sentence on what it means: the teacher's exact choices were replaced; early deaths did not move on
   seed 1 (they did on seeds 2 and 3: 49 / 49 vs 55 / 63); the economy did not become the main killer at this level.
5. **The honesty note from the pre-registration.** "PPO with shop C in the loop in run10's env" was never trained
   from scratch; the prior's share of any gain over run10@2M is not identified. State the sample-efficiency reading
   (plateau reached by 500k against 2M to 5M from scratch) as a reading, with run08_s1's training ante curve as
   the evidence, and the not-yet-measured from-scratch agreement as an open check.
6. **Win rate under the new aim.** 4 / 2 / 4 of 300 (1.1%, CI 0.5% to 3.4% for 4 of 300), not distinguishable from
   the clone (2 / 2 / 3), run07 + C or run08 + C; 32 of 3,300 pooled PPO + C games; the lookahead + C 2 of 300 with
   201 of 298 deaths on weak boards. The sentence the owner needs: hand play cannot deliver wins with shop C; the
   shop is the limiter, so the next experiment is the shop.
7. **Readouts in brief.** Batch-2 exact 0.50 -> 0.35, kind-right 0.81 -> 0.75, share lost 0.24 to 0.27 -> 0.26 to
   0.33, scored-play agreement 0.76 to 0.78 -> 0.55 to 0.59 (add this one; it is in the JSONs and not in the log);
   five-card discards 66 / 71 / 65% -> 41 / 15 / 34% (s2 mostly four-card); deaths holding a clearable discard 70 ->
   72 of a larger 133 holding; unused discards per death 0.94 -> 1.23; zero-blind games 7 / 9 / 7 -> 2 / 3 / 2 (not
   pre-registered, reported as observed); plain rows +0.35 (PPO with C in the loop did not teach the agent to shop:
   own shop still 3.2); SellJoker under 0.2% of actions; KL, clip, explained variance healthy throughout.
8. **Corrections.**
   - The relayed gate message quoted "4.28 +/- 0.19 vs 4.18" as blinds; those are mean antes. The blinds were 11.25
     vs 10.97 (already in the log; repeat it in the entry).
   - The training-start antes: the completion row says 3.51 / 3.62 / 3.46, the first rollout lines in the logs
     say 3.39 / 3.37 / 3.44 (the completion row's values look like the second rollout). State which point is quoted.
   - The draft review's "the CI against the clone may come out tighter" did not happen (0.52 to 0.54; the fine-tuned
     copy correlates 0.54 with its clone, less than two clones with each other, 0.62 to 0.65). Not an error, but the
     entry should not repeat the expectation.
   - The panel tool's verdict line (item 1). A one-line tooling note that `_verdict` hard-codes run08's rule.
   - Process: the 39-hour idle gap (results sat unread from 29 Oct 16:01 to 31 Oct 16:20 SGT); no data lost; the
     heartbeat rule is now in the protocol. Entry 36 says so in one sentence, as entry 35 did for its corrections.
9. **README row** in the table's form: "**ft01**, PPO fine-tune of the gapw01 clones s1 to s3 with shop C in the
   loop, 1M steps, run10's env | with shop C **11.06 / 11.24 / 11.29** (@500k 11.25 / 11.22 / 11.45); own shop
   3.24 / 3.23 / 3.12 | 4.21 to 4.30 (with C) | 24 blinds, wins 4 / 2 / 4 | pre-registered: **IMPROVES** over the
   clone +0.09 / +0.49 / +0.80, copies-mean +0.46 +/- 0.36 (no measured difference under run08's per-seed rule);
   minus run07 + C -0.15 / -0.50 / -0.08, copies-mean -0.24 +/- 0.32; gain by 500k, flat to 1M; exact agreement
   with the teacher 0.50 -> 0.35; -1.89 +/- 0.46 to the lookahead + C; entry 36".
10. **Published URLs** for the results page and the notebook (README lines 29 to 31) in the reply to the owner, and
    the handoff's queued-compute list (section 5).

## 5. Compute I would want, queued until after the jackdaw upgrade

1. Batch-2 agreement of run10_s1 and run07_s1 with the teacher (`agreement_readout.py --eval-data --model`, about
   10 CPU-minutes each): calibrates ft01's 0.35 exact / 0.75 kind-right (section 2). Wording only.
2. shop01 (section 3): tooling first, then about 10 h of box time for three seeds. Needs a pre-registration and a
   fresh advisor's review before anything runs.
3. No 2M extension of ft01. No further ft01 panels.

## Claims to check

Panel (`per_seed.csv`, greedy, paired, 300 seeds): ft01_sK@1M + C 11.06 / 11.24 / 11.29 vs gapw01_sK + C 10.97 /
10.75 / 10.49: +0.09 +/- 0.54 (106 / 101), +0.49 +/- 0.52 (114 / 89), +0.80 +/- 0.53 (124 / 91); copies-mean
+0.46 +/- 0.36, CI +0.10 to +0.82; per-seed CIs -0.45 to +0.63, -0.04 to +1.01, +0.27 to +1.33; vs run07 -0.15 +/-
0.50, -0.50 +/- 0.47, -0.08 +/- 0.48, copies -0.24 +/- 0.32 (CI -0.56 to +0.07); vs run08 -0.47 / -0.04 / -0.05,
copies -0.19 +/- 0.32; vs run10@2M + C +0.19 +/- 0.50 (s1), +0.13 +/- 0.51 (s3); vs lookahead + C (13.09, from
`runs/step0_lookahead_shopC/per_seed.csv` arm C) -2.02 / -1.85 / -1.79, copies -1.89 +/- 0.46. @500k: 11.25 /
11.22 / 11.45; vs clone +0.27 +/- 0.52, +0.47 +/- 0.53, +0.96 +/- 0.50, copies +0.57 +/- 0.37; vs run07 +0.04 /
-0.52 / +0.07, copies -0.14 +/- 0.33; slope @1M minus @500k -0.18 +/- 0.43, +0.02 +/- 0.41, -0.16 +/- 0.45, copies
-0.11 +/- 0.26. Wins (blinds >= 24): ft01@1M 4 / 2 / 4, @500k 4 / 2 / 5, clone 2 / 2 / 3, run07 + C 3 / 2 / 2,
run08 + C 3 / 3 / 4, run10 + C 3 / 5 / 2 / 3 / 2 (s1, s3, s4, s5, s6), lookahead + C 2; pooled eleven PPO copies + C
32 of 3,300; Wilson 95% CI 4 of 300: 0.5% to 3.4%, 2 of 300: 0.2% to 2.4%. Zero-blind ft01@1M 2 / 3 / 2, clone 7 /
9 / 7; below 6 blinds 52 / 49 / 49 vs 48 / 55 / 63; blinds >= 21: 8 / 4 / 5 vs 5 / 4 / 6. Correlation ft01_sK@1M + C
with gapw01_sK + C 0.535 / 0.552 / 0.545. Plain rows 3.24 / 3.23 / 3.12 (@500k 3.25 / 3.25 / 3.12), clone 2.90 /
2.86 / 2.77. Hand play, own shop, 50 seeds (`hand_play_ca0c061_ft01_s*.txt`): five-card discards 205 / 497, 78 /
536, 185 / 549 = 41 / 15 / 34%; discards per blind 2.27 / 2.47 / 2.68; best combo on offer played 77 / 82 / 79%.
Batch 2 (`data/ft01/batch2_*.json`, `data/gapw01/batch2_gapw01_{l45_s1,s2,s3}.json`; 17,307 decisions, 5,774 non-
tie): exact clone 0.499 / 0.509 / 0.496, @500k 0.347 / 0.383 / 0.398, @1M 0.350 / 0.363 / 0.353; non-tie 0.366 /
0.367 / 0.364 -> 0.231 / 0.238 / 0.248; kind-right 0.812 / 0.817 / 0.822 -> 0.748 / 0.756 / 0.741; share of gap
lost 0.236 / 0.268 / 0.255 -> 0.268 / 0.246 / 0.252 (@500k) -> 0.327 / 0.269 / 0.260; head-on 0.186 / 0.207 /
0.197 -> 0.285 / 0.243 / 0.230; scored-play 0.764 / 0.780 / 0.754 -> 0.566 / 0.587 / 0.555; student discard share
0.313 / 0.296 / 0.302 -> 0.302 / 0.326 / 0.356, teacher 0.247. Failure analysis (`summary_ft01@1M.txt`,
ft01_s1@1M + C): 300 games, replay 300 / 300, 4 wins, 296 deaths; in reach 200 (68%), weak board 86 (29%), strong
10; holding discards 133 (45%), lookahead clears 54% of those = 72; lookahead clears the fatal blind 60% = 177;
best combo 46% of 1,132 hands; clearing combo offered and not played 14%; discards used 2.68, unused 1.23; by ante
18 / 34 / 44 / 69 / 73 / 41 / 13 / 4; in reach by ante 100 / 91 / 91 / 70 / 52 / 41 / 62 / 0%; xMult at death 0.18
mean, Ante 8 1.00; clone (gapw01 close-out) holding 104 (35%), clears 70, fatal 177 of 298, below 6: 48, weak 92,
by ante 16 / 32 / 44 / 76 / 74 / 44 / 9 / 3; lookahead + C weak-board deaths 201 of 298. Training logs: first-rollout
mean ante 3.39 / 3.37 / 3.44, flat 3.8 to 4.1 from rollout 40 on; final 4.04 / 3.90 / 4.06; explained variance min
0.589 / 0.554 / 0.562, max 0.83 to 0.84, end 0.796 / 0.77 / 0.76; max 12-rollout approx_kl 0.0085 / 0.0081 /
0.0098, clip 0.066 / 0.064 / 0.078; entropy loss s1 -1.16 to -1.34; SellJoker 0.000436 / 0.00163 / 0.00107 of
actions; sells per episode 0.02 to 0.085; agent steps per episode 58.5; shop visits 10.5, scripted steps 26; dead
ends and truncations 0; 14 steps/s overall, 1,192 to 1,193 min. `training_curves.csv`: run08_s1 mean ante 1.53 /
2.00 / 2.81 / 3.14 / 2.92 / 3.53 at 254k / 508k / 762k / 1.02M / 1.27M / 1.52M, 3.99 at 4.57M, run08 final 3.77 to
3.90. Other references: run10_s1@1M + C 10.29 (`run09_campaign.tsv` row 53); run08 / run10 @2M + C 10.87 to 11.24;
C2 / D2 / E2 arms 9.51 to 10.58, C2s 11.42 to 11.71 (`eval_summary.csv`); run07 / run10 own shop 7.63 to 7.87;
run08 own shop 2.79 to 2.99. Code: `scripted_shop._verdict` lines 877 to 883 (all per-seed CIs above zero);
run08 pre-registration line 47 (the same rule); sha256 of the frozen pre-registration ae1c6b69... recomputed.
Side note, not ft01's: AGENTS.md line 40 says "11 in 3,600 for run07 with shop C"; run07 + C alone is 7 wins in 900
in `per_seed.csv`, so 3,600 must count other arms; whoever edits AGENTS.md next should check the sentence.
