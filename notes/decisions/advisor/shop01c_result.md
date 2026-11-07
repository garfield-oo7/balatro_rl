# shop01c result: independent review (fresh Fable advisor, 7 Nov 2026)

**Short answer.** The primary verdict **HELPS** recomputes from the raw rows for both arms and survives a sign test, a
Wilcoxon test and a bootstrap: mass +0.132 (CI +0.069 to +0.196), ln 3 +0.270 (CI +0.178 to +0.362). The vs-C line
should be reported as "inside the campaign's -1.0 margin, still 0.5-0.6 blinds below C with the CI excluding 0", not as
"reaches C": the lower CI edge moved from -1.05 to -0.91, and no win was added (1 of 1,800 games, the seed shop01b_s2
already won). Extra sells are worth about +0.75 blinds each on both arms, with no diminishing return between the two
arms, so sells C would not make are cheap on average; but the remaining gap to C is not a sell-rate gap (ln 3 already
sells at C's rate, over-sells at Ante 3, and still loses 50 more games at Ante 4 per seed), so a stronger push cannot
close it. The learning-curve reading FLAT stands on the registered statistic; held-out NLL says data still helps
calibration. The smoke's budget number is the steady-state 75 steps/s, of which the PPO update on one thread takes
about 57 %; 1M steps x 3 seeds is about 11 h run one after the other at the smoke's settings, and a 5-minute second
smoke with more torch threads for the update would probably halve that. Rank for round 2: shop02 from shop01b's zips
(trunk frozen, no anchor in the first run, drift readouts) first; class-weighted BC second, as shop02's start model if
shop02's design round takes more than a day; a ln 5 arm third and optional, labelled as panel-informed tuning.

Reviewed read-only at commit 8a65045. Scratch under `/tmp/shop01c_result/` (`verify.py`, `fail.py`; none kept in the
repo). Two threads, no panel seed played, no training. The advisor tool was overloaded when called, so this review is
my own verification only.

## 1. Primary verdict: verified

Recomputed from `data/jackdaw_42404f6/per_seed.csv` (greedy rows, `/tmp/shop01c_result/verify.py`):

| arm | seed | mean d +/- 1.96 se | bootstrap 95 % (20,000 draws) | better / worse / same | sign test p | Wilcoxon p (non-zero) |
|---|---|---|---|---|---|---|
| mass | s1 | +0.083 +/- 0.108 | -0.023 to +0.193 | 21 / 8 / 271 | 0.024 | 0.11 |
| mass | s2 | +0.117 +/- 0.104 | +0.017 to +0.223 | 21 / 9 / 270 | 0.043 | 0.034 |
| mass | s3 | +0.197 +/- 0.137 | +0.060 to +0.333 | 31 / 9 / 260 | 0.0007 | 0.0006 |
| mass | copies-mean | +0.132 +/- 0.063 | +0.071 to +0.197 | pooled 73 / 26 | 2.5e-6 | |
| ln 3 | s1 | +0.227 +/- 0.142 | +0.087 to +0.373 | 41 / 12 / 247 | 1e-4 | 0.0006 |
| ln 3 | s2 | +0.273 +/- 0.145 | +0.133 to +0.420 | 44 / 17 / 239 | 0.0007 | 0.0005 |
| ln 3 | s3 | +0.310 +/- 0.177 | +0.133 to +0.487 | 55 / 15 / 230 | <1e-4 | <1e-4 |
| ln 3 | copies-mean | +0.270 +/- 0.092 | +0.180 to +0.363 | pooled 140 / 44 | 7e-13 | |

Every number in `data/shop01c/primary.txt` and `primary_shop01c3.txt` matches. The analysis is sound:

- **Pairing** is right: same weights, same hand play, so each panel seed's difference is the rule's effect alone. G2c
  passed 6 of 6 (253 / 256 / 252 and 210 / 209 / 207 games identical, 0 bad), which proves the zeros are real zeros.
- **The normal CI** rests on 29-70 non-zero differences per seed (non-zero mean +0.9 to +1.5, sd 2.6-3.1, range -11 to
  +8). The bootstrap CIs agree with the normal CIs to within 0.005 at every edge, so the 85-90 % zeros do not distort
  the interval.
- **The copies-mean** averages the three copies per panel seed first, then treats the 300 panel seeds as units. That is
  the right choice: the three copies share panel seeds and hand play, so they are not independent experiments.
- **The weakest cell** is mass s1: the sign test passes (21 vs 8, p 0.024) but Wilcoxon does not (p 0.11), because
  the two -6 games carry the losses. HELPS does not depend on s1 alone: the copies-mean CI and the pooled sign test
  carry it, and s2 and s3 pass every test.
- **The pre-freeze peek** (seeds 100000-100019, net +2 blinds on shop01c3_s1) is immaterial: removing those 20 seeds
  moves shop01c3_s1's mean from +0.227 to +0.236. The determinism readout (8 of 8, 20 of 20) shows the panel reproduced
  the tooling-check rows exactly.

Predictions: mass +0.0 to +0.15 contains the point estimate (+0.132), not the CI's upper edge; ln 3 -0.1 to +0.25 is
exceeded (+0.270, CI +0.178 to +0.362); both inside +/- 0.3 as predicted. The secondary arm was named "no verdict
claim beyond its interval", so its line should read "interval entirely above 0, exceeded the prediction", which is
what the campaign log says.

## 2. vs C: how to report it

Recomputed (own shop minus `ft01_sK@1M+shopC`, paired):

| agent | s1 | s2 | s3 | copies-mean (CI) |
|---|---|---|---|---|
| shop01b | -0.79 | -0.80 | -0.68 | -0.76 (-1.05 to -0.47) |
| shop01c (mass) | -0.71 | -0.68 | -0.49 | -0.63 (-0.91 to -0.34) |
| shop01c3 (ln 3) | -0.56 | -0.53 | -0.37 | -0.49 (-0.77 to -0.21) |

`data/shop01c/vs_C.txt` matches. Honest wording: **"both arms are inside the campaign's -1.0 non-inferiority margin;
both are still 0.5-0.6 blinds below C, with the CI excluding 0."** Reasons:

- The flip from NO MEASURED READING (shop01b, lower edge -1.05) to REACHES C (lower edge -0.91) is the primary's +0.13
  moving a CI edge past a line set for a different question. The margin was set in shop01's pre-registration for "does
  the clone play within one blind of its teacher". It was never a claim of parity, and the ln 3 CI (-0.77 to -0.21)
  sits entirely inside shop01b's CI.
- At -0.5 or -0.75 neither arm reaches C (lower edges -0.91 and -0.77). Say which margin the word depends on.
- **Wins:** 1 of 1,800 own-shop games (100281, s2, won by shop01b_s2 already; `new []` on every seed). C wins 4 / 2 / 4.
  The rule added no win.
- **Status:** this is readout 5, a secondary; the prediction (NO MEASURED READING, copies-mean -0.75 to -0.55) was missed
  because the point estimates (-0.63, -0.49) came in above the predicted range. The miss is in the good direction and
  is the same fact as the primary.
- What it does mean: the gap to C shrank by about a third (0.76 to 0.49) with no training. What it does not mean: that
  the learned shop is as good as C, or that the margin is a win-rate statement. Readout 3 shows why: games reaching
  Ante 5 are 174 / 184 / 184 for ln 3 against C's 230 / 224 / 237 (section 3).

## 3. Failure analysis: where the rule gains and loses

From `runs/shop01c_panel/results.json` and `runs/shop01b_sK_panel/results.json` (`/tmp/shop01c_result/fail.py`).

**Sells per game reaching the ante** (shop-phase SellJoker events / games whose final ante is at least that ante):

| seed | agent | A2 | A3 | A4 | A5+ | games reaching A5 |
|---|---|---|---|---|---|---|
| s1 | shop01b | 0.107 | 0.291 | 0.070 | 0.000 | 149 |
| s1 | mass | 0.135 | 0.391 | 0.156 | 0.006 | 162 |
| s1 | ln 3 | 0.178 | 0.514 | 0.198 | 0.029 | 174 |
| s1 | + C | 0.160 | 0.500 | 0.186 | 0.065 | 230 |
| s2 | shop01b | 0.194 | 0.431 | 0.093 | 0.013 | 158 |
| s2 | mass | 0.222 | 0.526 | 0.144 | 0.012 | 169 |
| s2 | ln 3 | 0.254 | 0.664 | 0.200 | 0.049 | 184 |
| s2 | + C | 0.160 | 0.514 | 0.239 | 0.054 | 224 |
| s3 | shop01b | 0.146 | 0.258 | 0.067 | 0.000 | 160 |
| s3 | mass | 0.174 | 0.433 | 0.101 | 0.006 | 176 |
| s3 | ln 3 | 0.213 | 0.546 | 0.145 | 0.027 | 184 |
| s3 | + C | 0.171 | 0.522 | 0.251 | 0.051 | 237 |

What the data says:

- **ln 3 already sells at C's total rate** (0.74 / 0.96 / 0.79 per game vs C's 0.74 / 0.79 / 0.82) but with the wrong
  shape: more than C at Antes 2-3 (s2 Ante 3: 0.66 vs 0.51), less at Antes 4-5+. A stronger uniform push (ln 5) moves
  all antes up together, so it over-sells further at Ante 3 to gain at Ante 4.
- **The sell is a swap.** BuyCard rises by about as much as SellJoker (s1: +0.18 buys for +0.17 sells on mass, +0.36 for
  +0.35 on ln 3), and jokers at the end are unchanged (4.26-4.36). The gain comes from replacing a joker, not from the
  sale price.
- **Gains by the ante where the rule first sold** (changed games only, `d` = arm minus shop01b): mass s1 A2 n8 -1,
  A3 n24 +0, A4 n15 +26; s2 A2 n9 +13, A3 n26 +7, A4 n9 +15; s3 A2 n9 +11, A3 n34 +44, A4 n4 +5. ln 3: A2 +6 / +27 / +20,
  A3 +36 / +17 / +63, A4 +26 / +27 / +11. Ante-4 first sells gain +1.0 to +1.7 per game in every cell; Ante-3 sells
  are mixed on s1-s2 and strong on s3. Cells of 4-56 games: direction, not a price.
- **Losses by where shop01b's game ended:** games shop01b took to Ante 6-7 lose on average (mass s1 A6 n7 -2; s3 A7 n2
  -12; ln 3 s3 A6-7 n18 -14), games that died at Ante 3-4 gain most (mass s3 A3 n7 +23, A4 n17 +29). With n this small
  it is a direction only, but it fits the mechanism: the rule sells into a strong build as readily as into a weak one.
- **The three worst games** each lost 6-11 blinds from one changed decision: s3 seed 100201 (shop01b 19 blinds, Ante 7;
  both arms 8 blinds, Ante 3: the rule sold `j_joker` at Ante 3 and the head's own argmax then sold `j_abstract` too,
  so one rule fire cascaded into two sells and a 4-joker board), shop01c3_s3 100005 (16 to 9, sold `j_devious` at
  Ante 3) and 100031 (12 to 5, sold `j_devious` at Ante 2). Seed 100201 alone is -11 of s3's +59 on the mass arm. The
  verdict does not hinge on it (sign test p 0.0007 for s3).
- **Ante-4 deaths** (readout 3): shop01b 98 / 97 / 108, mass 91 / 89 / 102, ln 3 87 / 82 / 98, C 69 / 74 / 72. The rule
  closes about a third of the Ante-4 gap to C. The remaining 50-game gap at Ante 4 to 5 is far larger than the
  remaining sell gap: at Ante 4, ln 3 sells 0.04-0.10 fewer per game reaching it than C, worth about 0.03-0.08 blinds
  at +0.75 per sell. **The 0.5 blinds still missing against C are the quality of buys, rerolls and which joker is
  sold, not the number of sells.** That is data, and it is the main input for ranking section 6.

**Blinds per extra sell and the "false sells are cheap" question.** Readout 4 recomputes: mass 0.49 / 0.81 / 0.97,
ln 3 0.64 / 0.78 / 0.82; pooled (copies-mean over mean extra sells; the campaign log's own computation, not
pre-registered) 0.77 (CI 0.40 to 1.14) and 0.75 (CI 0.49 to 1.00). The marginal tranche between the arms is worth
(0.270 - 0.132) / (0.361 - 0.172) = 0.73 blinds per sell, the same as the first tranche. Offline (`facts_rule_scope.log`)
that tranche is about half sells C would not make (s1: +0.11 true, +0.19 false per held-out game). If a false sell
cost what a true one gains, the second tranche would be worth about zero; it is not. Two readings fit, and the data
cannot separate them: (a) a sell C would not make is close to neutral on average (sell a weak joker, buy a fresh one);
(b) C's own sell rule is a heuristic with a reserve condition, so "C would not sell" is a poor marker of a bad sell.
Either way the pre-registered condition for class weighting ("blinds per extra sell above 0 with its CI on the mass
arm") is met on s2, s3 and the pooled figure, and not on s1 (CI -0.15 to +1.13). State that per-seed split when the
condition is cited.

**Is ln 5 worth testing?** It is cheap (no training; about 70 min of panels at today's contention) and would put a
third point on the curve. Against it: (1) it is now panel-informed tuning: the choice to push harder comes from the
panel result, which the pre-registration listed under "not in the recipe" (thresholds tuned on panel seeds); (2) the
curve's shape argues it would gain little: ln 3 over-sells at Ante 3 already and the losses sit in late-ante games,
where a stronger push sells more good jokers; (3) its ceiling is small: recall of C's sells is 0.60-0.69 at ln 3, the
remaining true sells are about 0.3 per game, so even at +0.75 each the headroom is about +0.2, before the extra false
sells in strong builds. Expected +0.0 to +0.15 over ln 3, with a real chance of tail losses. If run, pre-register it
as one arm with the selection disclosed; an ante-conditioned push would be more tuning still. What the data supports
instead: the operating point matters by roughly +0.75 blinds per sell, and a learned version (class weighting, or PPO)
can set it per state rather than uniformly. That is speculation about what learning will do; the measured fact is the
slope.

## 4. Learning curve: FLAT on the registered statistic, with one caveat

From `runs/shop01c_lc_s1/bc_log.json` and `runs/shop01b_s1/bc_log.json`, `epochs[*].heldout`:

- BuyCard last-20 mean: half 0.8574 (sd 0.0214) vs full 0.8632 (sd 0.0131); difference -0.0059, inside the 0.015
  threshold. **FLAT, as pre-registered.** SellJoker +0.014 (0.2997 vs 0.2853, sds 0.09 and 0.07: noise).
- Both runs were still creeping up at the end (half by 20-epoch blocks 0.832, 0.844, 0.852, 0.854, 0.853, 0.857; full
  0.852, 0.858, 0.863), so neither is converged, and at matched update counts the half run sits 0.006 lower. One draw
  at a threshold that is 0.7 of the half run's own epoch sd has low power; the pre-registration said so.
- The larger epoch sd on the half run (0.021 vs 0.013) is expected: each epoch's updates are drawn from half as many
  decisions, so the model swings more between epoch-end evaluations. It widens the uncertainty of the FLAT reading; it
  does not reverse it.
- **Caveat the registered statistic misses:** held-out NLL is worse on half data (last-20 mean 0.261 vs 0.218; best
  0.227 vs 0.203), the train-to-held-out NLL gap is three times larger (0.073 vs 0.023) and the full-slot sell AUC
  is lower (0.949 vs 0.959). Argmax accuracy is flat; calibration and ranking still improve with data. That matters
  if shop02 anchors to the clone's distribution rather than its argmax.

Reading for round 2: do not collect 3,000 more games for BuyCard accuracy. If a KL anchor to the clone is chosen for
shop02, note that the clone's distribution is the less data-saturated half of what it knows.

## 5. The smoke and shop02's budget

`logs/shop01c_smoke.log`, `time_elapsed` per iteration: 12, 40, 66, 94, 121, 149, 176, 203, 230, 258 s. SB3 logs fps
before the update, so iteration 1 (12 s for 2,048 steps, **171 steps/s**) is rollout only, and each later iteration
costs 26-28 s: about 12 s of rollout and 15-16 s of PPO update (10 epochs x 2 minibatches of 1,024 on one torch
thread). **Steady state 75 steps/s**, with the update taking about 57 % of the wall. The campaign log's "79 fps
cumulative" is the cumulative average, which still carries the update-free first iteration; use 75.

Budget at the smoke's settings (4 subproc envs, torch threads 1, the Spectral thread on one core): 1M steps is about
3.7 h per seed; three seeds one after the other, as the box requires, about 11 h; side by side, 3 x 4 envs plus 3
update processes oversubscribe 8 cores and would be slower per run. Comparison: ft01 did 29 steps/s alone with C in the
loop (1M steps about 9.6 h per seed), so shop02 is 2.6x faster; run10's logged 72-104 fps is the same ballpark, under
conditions the facts note could not recover.

The lever is the update, not the envs. During the update the env subprocesses idle, so `--torch-threads 4` costs no
rollout throughput and should cut the 16 s to roughly 5-8 s; 5 envs would raise the rollout to about 210 steps/s. A
second 5-minute smoke with `--n-envs 5 --torch-threads 4` (fits the 5-worker budget; 6 processes briefly, with the
subprocesses asleep during the update) would settle the figure before the step budget is chosen; my estimate is
120-150 steps/s, about 2 h per 1M-step seed, 6 h for three seeds. That is an estimate, not a measurement. Also note:
with 1M steps and sells at 0.8-0.9 % of actions (the smoke's `actions/SellJoker` 0.0081-0.0088), PPO sees about 8,000
sampled sells per seed. A first look, not a decisive budget; a pre-registered extension to 2M, as ft01 had, fits.

## 6. Ranked next experiments for round 2

Anchor facts: the rule's whole gain is +0.13 to +0.27 and stays 0.5 blinds below C; the gap to C is in decision
quality, not sell count (section 3); the sampled policy already sells at the ln 3 arm's rate during rollouts
(0.0088 of actions against 0.0091 for greedy ln 3, 0.0048 for greedy shop01b), so PPO's exploration does not need the
rule; the rule lives in `_predict` only and `forward` ignores it, so it cannot be carried into training and cannot be
written into the weights (the row logit passes the type one-hot through two tanh layers, `shop_logits`).

1. **shop02: PPO on the shop from `runs/shop01b_sK/final.zip`, 3 seeds, 1M steps with a registered extension to 2M.**
   The only route above C. Design recommendations for the owner's round:
   - **Start model: shop01b's zips, rule off.** The derived shop01c zips must not be used (the pre-registration's known
     limit). No sell bias carried in: the sampled policy explores sells at the right rate already, and a bias would be
     a second hand-tuned knob.
   - **Trunk frozen for the first run** (shop head and value head trainable). Hand play then stays ft01@1M's exactly, so
     every blind gained is the shop's, the arm-C identity gate (G2) still works, and nothing the hand-play network
     learned can be unlearned. Cost: forgoes gains from hand play adapting to the jokers it buys; that is a second
     experiment, not the first. The optimizer covers every parameter today (`shop_head.py:95`); freezing needs a
     `requires_grad` pass after the load, a small trainer change.
   - **No KL or BC anchor in the first run; drift readouts instead.** The smoke shows approx_kl 0.02 per update at lr
     3e-4, so drift from the clone is real. But an anchor to the clone's distribution holds the sell mass spread over
     several rows, which is the operating-point problem the rule just measured; it would also pin the 1.03 buy errors
     per game that are the point of shop02. Lower the lr to 1e-4, keep ent_coef 0.01, checkpoint every 250k steps,
     score each checkpoint on the held-out label set (`evaluate_shop`: BuyCard and SellJoker agreement, full-slot AUC)
     and on a 300-seed plain row (4 min), and register a stop rule on agreement collapse with falling blinds. If the
     first run shows PPO unlearning the clone without gaining, the second run adds the anchor with that evidence.
   - **Evaluation:** greedy own shop vs shop01b_sK (the rule's baseline) as the primary, paired per panel seed as here;
     vs ft01_sK@1M+C as the campaign readout; and one secondary row with the mass rule applied to shop02's greedy
     prediction, to show whether PPO concentrated the sell mass or still relies on a rule.
   - **Cost:** 6-11 h of training for three seeds depending on the second smoke, plus 4 panels of 4-6 min per checkpoint
     per seed and the arm A/C panels at the end (about 1.5 h at today's contention). Expected gain: unknowable; the
     bound from this run is that fixing the operating point alone is worth +0.3, so anything above +0.5 over shop01b
     means PPO learned something the rule cannot give.
2. **Class-weighted (or sell-bonus) BC retrain, 3 seeds, about 1.5 h training plus 1 h of panels.** The pre-registered
   condition is met on s2, s3 and pooled (section 3). Expected +0.2 to +0.35 over shop01b (about ln 3's gain, perhaps a
   little more because a learned operating point is per state and sharpened onto one row), still below C. Its real
   value is as shop02's start model: a clone whose `forward` already sells at the measured rate, so greedy evaluation
   of shop02 does not depend on PPO sharpening the mass. Do it first only if shop02's design round takes more than a
   day; otherwise run it after shop02's first seed is in, and compare. Fix the epoch rule to the gated metric as the
   shop01b review asked.
3. **ln 5 arm (optional, cheap, panel-informed).** About 70 min, no training. Expected +0.0 to +0.15 over ln 3 with tail
   losses; cannot reach C (section 3). Only worth it as a third point on the sells-vs-blinds curve for the write-up,
   pre-registered with the selection disclosed. Not a route to the win rate.
4. **More C games.** Not now (section 4): BuyCard argmax agreement is flat with half the data.
5. **Composite swap action.** Deferred; the mass rule measured its benefit (+0.13) without a wrapper change.

Before any of these: a 20-seed check of whether `OMP_NUM_THREADS=1` reproduces the recorded plain rows bit for bit
(section 7). If it does, cap threads in every lane and save about 50 min per unit.

## 7. Logged rows: what is misleading or wrong

Nothing wrong; four places to sharpen:

- **"REACHES C"** in the result row and `vs_C.txt` reads as parity. Write "inside the -1.0 margin, 0.5-0.6 blinds below
  C (CI excludes 0), no win added"; the "still 0.4-0.7 blinds below C per seed" clause in the row is right and should
  lead.
- **"Blinds per extra sell mass 0.49/0.81/0.97"** omits that s1's CI includes 0 (-0.15 to +1.13). The pre-registered
  condition for class weighting is met on s2, s3 and pooled, not on s1; say so when the condition is invoked.
- **"Smoke: 79 fps cumulative"**: the budget figure is the steady-state 75 steps/s (rollout alone 171; the one-thread
  update is 57 % of the wall). The row's "(lane log 75 steps/s wall)" has the right number; lead with it and name the
  update as the limiter.
- **Cost: plain 34 min, panel 36 min against predictions of 9 and 6-10.** The 4x overrun is the declined thread cap
  (review suggestion 1) under contention; the reason given in the row is right. The open question is whether a cap
  changes rows: a different thread count can change float summation order and, rarely, an argmax. The determinism
  readout (8 / 8, 20 / 20) compared two runs under the same default, so it does not settle this. A 20-seed plain-row
  check under `OMP_NUM_THREADS=1` against the recorded rows would, for 2 minutes.

Also correct, checked: 253 / 256 / 252 unchanged games match G2c and the `same` counts; "prediction +0.0 to +0.15 MET"
holds for the point estimate; the pooled blinds-per-sell figures recompute (0.767, 0.748); readout 3's Ante-4 deaths
match the rows; `ft01_sK@1M+shopC` rows equal `shop01b_sK+shopC` rows on all 900 games, so the vs-C comparison is the
shop alone; the shop01c3_s1 death at Ante 8 (1 game) is the closest any own-shop game came to a win besides 100281.

## Claims to check

| claim | how to verify |
|---|---|
| Primary means, CIs, better/worse/same per seed and copies-mean | `.balatro/bin/python logs/shop01c_primary.py` and `--arm shop01c3`; or `/tmp/shop01c_result/verify.py` (recreate from this file's section 1 if the box rebooted) |
| Bootstrap CIs within 0.005 of the normal CIs; sign test p 0.024 / 0.043 / 0.0007 (mass), pooled 73 vs 26 | `verify.py` section "PRIMARY recompute" (numpy only; a binomial two-sided test from `math.comb`) |
| Wilcoxon on the non-zero differences: mass s1 p 0.11, others below 0.05 | same script, normal-approximation Wilcoxon with tie-averaged ranks |
| Removing the 20 peeked seeds moves shop01c3_s1 from +0.227 to +0.236 | (0.227 x 300 - 2) / 280 with the tooling-check net +2 from `logs/shop01c/tooling_check/shop01c3_s1_20seeds.json` |
| vs C copies-means -0.758 / -0.626 / -0.488 and which margins hold | `verify.py` section "vs C recompute"; `logs/shop01_primary.py --run shop01c` |
| `ft01_sK@1M+shopC` rows equal `shop01b_sK+shopC` on all 900 games | `verify.py` identity lines (`nonzero 0` x3) |
| Sells per game reaching each ante, games reaching Ante 5 | `/tmp/shop01c_result/fail.py` on `runs/shop01c_panel/results.json` and `runs/shop01b_sK_panel/results.json` (shop-phase SellJoker events; a game reaches ante a if its row's `ante` >= a) |
| Gains by ante of first rule sell, losses by shop01b's death ante, worst games | `fail.py` (first differing event between the arm's and shop01b's event lists per seed) |
| Seed 100201 s3: one `sell_rule_changed`, two extra sells (`j_joker`, `j_abstract`) at Ante 3, 19 to 8 blinds | `fail.py` "BAD" lines; `rows[seed==100201].sell_rule_changed` and the SellJoker events |
| Marginal tranche 0.73 blinds per sell | (0.270 - 0.132) / ((0.353 + 0.350 + 0.380) / 3 - (0.170 + 0.143 + 0.203) / 3) from `data/shop01c/readouts.txt` section 4 |
| Offline tranche s1 +0.11 true / +0.19 false per game | `logs/shop01c/facts_rule_scope.log` shop01b_s1: ln 3 minus mass, 0.538 - 0.427 and 0.405 - 0.216 |
| BuyCard rises with sells; jokers at end unchanged | `readouts.txt` section 1-2 BuyCard/game; `fail.py` `n_jokers_end` |
| Learning curve: last-20 means, 20-epoch blocks, NLL 0.261 vs 0.218, gap 0.073 vs 0.023, AUC 0.949 vs 0.959 | `runs/shop01c_lc_s1/bc_log.json` and `runs/shop01b_s1/bc_log.json` -> `epochs[*].heldout` (`by_type.BuyCard.accuracy`, `nll`, `full_slot`), `epochs[*].loss` |
| Smoke: iteration 1 is rollout only (171 steps/s); later iterations 26-28 s; steady 75 steps/s | `grep -n "time_elapsed" logs/shop01c_smoke.log`; SB3 logs fps in `collect_rollouts` before `train()` |
| Smoke update settings: n_steps 512 x 4 envs, batch 1,024, 10 epochs, torch threads 1 | `shop01c_facts.md` section 4 (the resumed model's settings); `scripts/shop01c_lanes.sh` smoke step; `scripts/train_ppo_baseline.py:287-289` |
| Sampled sell share 0.0081-0.0088 of actions in rollouts; greedy ln 3 about 0.0091 (0.74 sells / 81 steps per game) | `logs/shop01c_smoke.log` `actions/SellJoker`; `readouts.txt` sells per game; plain-row steps 24,243 / 300 (`shop01c_facts.md` section 4) |
| The ln 3 push cannot be written into the weights | `scripts/shop_head.py` `shop_logits`: the row's type one-hot enters `shop_row`, then tanh, `shop_mid`, tanh, `shop_out` |
| `forward` ignores the rule; the optimizer covers every parameter | `scripts/shop_head.py` `_predict` (the only override) and line 95 (`self.optimizer_class(self.parameters(), ...)`) |
| The -1.0 margin and its verdict rule | `logs/shop01_primary.py` lines 2-6, `BAR = -1.0`; shop01b's reading in `shop01_campaign.tsv` row 2026-11-02T10:56:37Z |
| C wins 4 / 2 / 4; own wins 100281 on s2 only, `new []` everywhere | `data/shop01c/vs_C.txt` |
