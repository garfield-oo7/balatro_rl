# Council seat B: review of the two evaluations of arm S (v3.1 + direct shop context) at 5M

17 Dec 2026. Blind review of Report 1 (`../analyst_1/REPORT.md`) and Report 2 (`../analyst_2/REPORT.md`). Read only;
this file is the only thing written in the repository.

## Summary (10 lines)

1. Gate bar 1 **FAIL**: training ante 3.459 / 3.540 / 3.541 in (4.5M, 5.0M], 0 of 3 copies reach 3.65. The best copy is 0.11 short, about 5 standard errors.
2. Gate bar 2 **FAIL**: Ante 5 Boss beaten in 145 of 600 curve games, 24.2% (Wilson 20.9-27.7%), against a 30% bar. Copies 18.0 / 26.5 / 28.0%, 0 wins.
3. Paired over the same 200 deals: S minus v3.1 −0.2 points (−4.5 to +4.0), S minus A2 −11.2 (−16.0 to −6.3), S minus L −9.8 (−14.2 to −5.5). On outcomes, S is plain v3.1.
4. Both reports reach these gate numbers, and I reproduced them with my own log parser and game extractor.
5. Their main disagreement is the mechanism. Report 2 says the large latent "drowned out" the new inputs; that is **wrong**. Resetting the direct block to its average changes 27-31% of greedy shop choices (the latent block: 36-45%).
6. Report 2's saturation story also fails on its own table. A2 (68%) and v3.1 (70%) have the same shop-head saturation yet sit on opposite sides of the gate. Latent size and approx_kl are what separate pass from fail.
7. S's clearest behaviour shift is fewer packs: 0.32 boosters per Ante 4-6 shop visit, below every v3.1 and L copy (pooled v3.1 0.51, L 0.54, A2 0.56; A2's copies span 0.29-0.75). S's cash hoarding, rerolls and missing sells sit inside the range of the L or v3.1 copies.
8. No trust problem. I re-checked the flags in all 3 manifests, the sha256 of the 3 models against `v3_eval.json`, the 200 shared deals and the 0 dead ends. Arm L passed through the same pipeline.
9. Ranking: Report 1's recommendation first (drop S, run L alone, keep S as a later option), then Report 2's (the same choice, argued from the weaker mechanism).
10. Tonight: **run arm L alone to 15M**. S's data give no reason for L+S. That would be a new, ungated recipe, and it cannot resume from L's 5M models. A fresh 0-15M run (~9 h, estimate) fills or overruns the night.

## How I checked

Scripts ran with `jobs/v31t/run/.venvs/py-v31run/bin/python -I` under `nice -n 10`, 4 threads at most. They live in this
session's temporary scratch folder, so each method is written out here so that anyone can repeat it:

- **Bar 1:** my own regex parser over the SB3 tables in `jobs/v31t/run/logs/v3_1S_s{1,2,3}.1217_032729.n1.log`
  (and the A2, v3.1 and L logs named in the analyst brief). A later launch replaces the rows it repeats. I took the mean of
  `mean_ante_reached`, `approx_kl` and `clip_fraction` over the 61 rows with total_timesteps in (4.5M, 5.0M]. The
  standard error comes from every second row.
- **Bar 2 and the games:** every line of `eval/<run>/ckpt/*_V3AO1_part*of12.jsonl` for S, L
  (`jobs/v31t/run/eval/v3_1{S,L}_5M_dev200`), A2 (`jobs/v3a2/run/eval/curves/v3_0_short_5013504_dev200`) and v3.1
  (`jobs/v31/run/eval/curves/v3_1_5013504_dev200`). Ante-k Boss beaten = some `blinds` record with `boss` true,
  `ante` k and `outcome` "beaten", or `row.won`. Shop measures come from `row.visits[]` (`dollars_in`, `rerolls`,
  `packs_opened`, `joker_buys`), `events[]` (`action`, `phase`), `hand_events[]` and `mech[0]`. The deal bootstrap uses
  4,000 resamples of the 200 deals, on the per-deal mean over 3 copies.
- **Shop-head probe:** S s2 and v3.1 s2 each played deals 1100100-1100109 greedily, giving 544 shop-phase states
  (`global[3]` > 0.5). These deals differ from both analysts' probe deals. On those states, for S s1-s3 (`final.zip`) and v3.1
  s1-s3 (`ckpt/ppo_5013504_steps.zip`), I measured three things. (a) The shop head's first-layer saturation: the share
  of `|tanh(inp(x) + ctx(shop_context))|` > 0.95 over 4,649 shop rows. (b) For S only, the share of states whose greedy
  shop action changes when the direct part of `shop_context` (everything after the 256 latent numbers) is replaced by its
  average over the 544 states. (c) The same with the latent part replaced instead. Replacing a part with its average
  removes its state-to-state information and keeps its average push.

## 1. Check

CONFIRMED = I reproduced it from raw data or code. SAME-SOURCE = the two reports agree, but I did not re-run it.
UNCHECKED = neither.

### The gate

| Claim (both reports) | Verdict | My value |
|---|---|---|
| Bar 1, S ante 3.46 / 3.54 / 3.54, 0 of 3 at 3.65 or more | CONFIRMED | 3.459 / 3.540 / 3.541; SE 0.021 / 0.023 / 0.020; the window before reads 3.465 / 3.601 / 3.520 |
| A2 3.75 / 3.89 / 3.87, v3.1 3.46 / 3.47 / 3.42, L 3.82 / 3.95 / 3.81 | CONFIRMED | same to 3 decimals |
| Bar 2, 145/600 = 24.2%, copies 18.0 / 26.5 / 28.0% | CONFIRMED | same; also matches `summary.json` `pooled.ante_boss_beaten["5"]` 0.2417 |
| Report 1: Wilson 20.9-27.7% | CONFIRMED | 20.9-27.7% |
| Report 2: "95% CI 20.3-28.3%" | CONFIRMED as a deal-clustered interval (mine 20.2-28.2%); the table header says "Wilson / clustered" but shows the clustered interval | |
| S−v3.1 −0.2 points, S−A2 −11.2, S−L −9.8, with intervals | CONFIRMED | −0.17 (−4.5, +4.0), −11.17 (−16.0, −6.3), −9.83 (−14.2, −5.5) |
| Report 2: per-twin S−A2 −10.5 / −12.5 / −10.5, S−L −16.5 / −17.5 / +4.5 | CONFIRMED (arithmetic on the copy rates) | p-values UNCHECKED |
| approx_kl S 0.027-0.029, clip 0.14-0.15; v3.1 0.026-0.031; A2 0.013-0.014 | CONFIRMED | S 0.0271 / 0.0290 / 0.0291, clip 0.147 / 0.140 / 0.142 |
| 0 wins for S; A2 2, v3.1 1, L 1 | CONFIRMED | |
| Ante 4 Boss: S lost 126 of about 502 (25.1%), A2 15.4%, v3.1 21.9%, L 15.4% | CONFIRMED | S 126/501, A2 77/501, v3.1 107/489, L 80/518 (Report 1 had 502 and 519, a counting edge case that does not matter) |

### Trust checks

| Claim | Verdict |
|---|---|
| All 12 copies played deals 1100000-1100199, one game each | CONFIRMED (200 distinct seeds per copy, min and max as stated) |
| 0 dead ends, 0 truncations, 0 masked actions in S's games | CONFIRMED (`summary.json` pooled) |
| S ran 03:27-06:34 SGT 17 Dec on AC power, without a pause (Report 2) | CONFIRMED from `logs/supervisor.log` lines 16-29. The pause in the analyst brief was arm L's |
| Flags in the manifests, sha256 of `final.zip` against `v3_eval.json` | CONFIRMED. In all 3 manifests (`runs/jackdaw_0.2.3/v3_1S_s{1,2,3}/manifest.json`), `args.v31_shop_direct` and `effective.v3.shop_direct` are true and `effective.v3.latent_norm` is false. `shasum -a 256` of each `final.zip` (a6e86ca4..., 11d90e80..., b20f6911...) equals `model_sha256` in `v3_eval.json` |

### Mechanism claims

| Claim | Verdict | Evidence |
|---|---|---|
| Report 1: the shop head uses its new inputs (a third of greedy choices change when another state's direct inputs are swapped in) | CONFIRMED in substance | My test differs: replacing the direct block with its average changes greedy shop choices in 26.7 / 30.7 / 26.7% of states; the latent block gives 35.7 / 44.5 / 41.5% |
| Report 2: the latent "drowned out" the direct context ("11.6x larger than global") | **WRONG** | The 11.6x compares the latent with `global` alone. Against the whole direct block, the state-to-state spread ratio is about 3x (Report 1: 2.76-3.12 against 0.86-0.93; SAME-SOURCE). Report 2's own block spreads (0.25, 0.50, 0.56, 0.24) combine to about 0.8 if independent, which gives about 3.5x (my arithmetic on its table). The direct block also carries about two thirds as much decision influence as the latent (row above). The inputs are weaker than the latent, not drowned |
| Report 2: shop-head saturation S 80.4% against v3.1 69.8% | CONFIRMED | Mine, on other deals: S 0.802 / 0.799 / 0.856, v3.1 0.673 / 0.730 / 0.725. A2 68.3% and L 39.6% are UNCHECKED (my probe does not apply L's LayerNorm, so I did not run it on L) |
| Report 2: worse saturation is *why* S failed | **Not supported** | Report 2's own `internals_5m.csv` gives A2 68.7 / 66.6 / 69.7% and v3.1 66.6 / 72.5 / 70.3%. Those are the same, yet A2 passes the gate and v3.1 fails by 11 points. Saturation level does not separate the recipes at 5M. Latent size and approx_kl do (A2 latent RMS 1.3-1.5 and KL 0.013; v3.1 and S 2.3-2.8 and 0.027-0.029; L latent 1.1 after its LayerNorm (Report 2's `internals_5m.csv`, not re-run) and KL 0.022) |
| Latent RMS S 2.5-2.8, v3.1 2.3-2.4, A2 1.3-1.5 | SAME-SOURCE (both reports, separate scripts and states, agree) | |
| Money signal through the direct path is weak (Report 1: 5-10% of greedy choices move for $8→$65; Report 2: Reroll−NextRound logit +0.32 against A2 +1.35) | SAME-SOURCE, with a caveat | Both probes write `global[233]`, which Report 1 found matches the assumed formula in only 47% of states (`analyst_1/probe_shop2.txt`), so every cash-response number is approximate |
| Report 2: "a level plain v3.1 did not reach until ~10M" | UNCHECKED | |
| Report 2: `LayerNorm(1446)` in the extractor "crushes" skip-tag bits, so S cannot learn tag choice | UNCHECKED, and speculative. L has the same extractor and is just as unselective on tags (Report 2's tagH 3.14), yet it passed, so tag choice does not explain the gate at 5M | |

### Behaviour claims (Ante 4-6 shop visits unless stated; all from my extraction)

| Claim | Verdict | My value (s1 / s2 / s3; pooled) |
|---|---|---|
| Entry cash median S $40 / $27 / $22, share at $60 or more 25 / 16 / 11% | CONFIRMED | pooled $30, 17.1%. A2 $15, 7.6%; v3.1 $19, 11.3%; L $30, 16.1% |
| S shop sells: s1 16 in 1,906 visits; A4-6 0.017 / 0.227 / 0.286 | CONFIRMED | Shop-phase `SellJoker` events at Ante 4-6: 14/807, 204/898, 269/940 |
| Report 2: mid-blind sells S 154, v3.1 394 | CONFIRMED (`hand_events`, phase `selecting_hand`) | `mech` SellJoker minus shop and pack sells leaves 238 (S) and 569 (v3.1), more than `hand_events` holds. The gap is unexplained; it does not touch the gate |
| Boosters per game S 3.91, v3.1 5.79, A2 5.09, L 5.60 | CONFIRMED, but the per-game rate misleads | v3.1 s1 and s2 make about 13 shop visits per game. Per visit: S 0.381, v3.1 0.490, A2 0.501, L 0.529 (−22% against v3.1). At Ante 4-6 per visit: S 0.25 / 0.32 / 0.39 (0.322) against v3.1 0.61 / 0.41 / 0.49 (0.506), L 0.67 / 0.45 / 0.49 (0.538) and A2 0.75 / 0.29 / 0.67 (0.560), a 36% drop against v3.1. Every S copy sits below every v3.1 and L copy. A2 s2 (0.29), A2's best copy on the Ante 5 Boss, sits inside S's range |
| Report 2: rerolls at $60+ S 0.46 per visit against A2 1.02; "S fails to scale rerolls" | CONFIRMED as numbers; the reading goes too far | Per copy S 0.38 / 0.40 / 0.69, A2 0.44 / 1.14 / 2.02, v3.1 0.45 / 0.40 / 1.17, L 0.57 / 1.07 / 0.44. Two A2 copies are above every S copy, but A2 s1, v3.1 s1 and s2, and L s1 and s3 sit within S's range |
| Skips: S 2.54 / 2.54 / 2.21 per game; games with no skip 46 / 49 / 43 | CONFIRMED | v3.1 s1 and s2 skip 0.00 per game; L 3.12 pooled |
| Report 1: S s2 and s3 almost stopped skipping in training at 1.5-2M and recovered by 3-4M | CONFIRMED | `SkipBlind` share per 0.5M window, S s2: 0.0003 / 0.0001 / 0.0004 over 0.5-2.0M, then 0.0216 at 2.5-3.0M. v3.1 s1 and s2 never recovered. All recipes dip at 0.5-1.0M |
| Report 1: sampled training SellJoker share S s1 0.0115, v3.1 s1 0.0101, A2 s1 0.0096 | Roughly CONFIRMED; the window is unclear | Over (4.5M, 5.0M] I get 0.0110 / 0.0096 / 0.0118. The share counts sells in every phase, and S s1 makes 96 of its 112 greedy sells outside the shop phase (9 in packs, 87 elsewhere), so it does not show that s1 can sell in the shop |
| The Needle: Report 1 S lost 38/98 overall; Report 2 S lost 28/40 at Ante 4-7 (A2 48%, L 54%, v3.1 59%) | CONFIRMED (both) | A2 19/40, v3.1 23/39, L 22/41. The two reports' discard figures (0.66 and 1.24) are both right; they cover different antes (mine: 0.66 for all encounters, 1.24 at Ante 4-6). With about 40 games each, S against A2 is about 2 standard errors, and S against v3.1 is within chance |
| The Mouth at Ante 4-7: S 28/48 (58%) | CONFIRMED | A2 19/56, v3.1 25/56, L 28/54 |

## 2. Compare

Where they agree (checked above unless marked):
- Both bars fail, by margins well outside window noise and copy spread.
- On the Ante 5 Boss, S is indistinguishable from v3.1, and 10-11 points behind A2 and L.
- KL and clip fraction are unchanged from v3.1 (checked). The post-2M plateau and the large latent are SAME-SOURCE:
  the two reports' curves and probes agree, and I did not re-bin them.
- Of v3.1's 5M habits, "never skips" is gone, but it is gone in L too. "s1 almost never sells in the shop" remains.
- S opens fewer packs and holds more cash. Boss losses at Ante 4-6 (The Needle, The Mouth) are high.
- No bug, no broken evaluation.
- Recommendation: do not continue S to 15M. Return to the shop context only after L's 15M result, if L's shop habits still lag A2's.

Where they disagree:
- **Did the new inputs get used?** Report 1 says yes; Report 2 says the latent drowned them out. The data support
  Report 1 (my averaging test above). Report 2's 11.6x compares one block of the direct context with the latent, not the
  whole direct context. Report 2 is right on a narrower point, which Report 1 also makes: money moves the choice only
  weakly through the new path.
- **Why S failed.** Report 2 blames worse saturation. Report 1 says the shop's information gap is not what holds v3.1
  back at 5M, and the excess update size comes through the latent. Report 1's reading fits the data better. Saturation
  is the same in A2 and v3.1, which differ on the gate. Latent size and KL track the gate in all four recipes. L changes
  only the latent and passed.
- **Did the shop move towards A2?** Report 1 says not beyond copy noise. Report 2 lists partial gains (joker buys, xMult
  jokers, fewer mid-blind sells) and new losses (packs, planets, cash). Both lists are measured correctly, but Report 1's
  control is the right one: L, with no shop change, spans 0.001-0.530 shop sells per visit and carries the same cash. Only
  the pack drop lies outside every v3.1 and L copy. It moves away from A2 only on the pooled value, since A2 s2 opens
  as few packs as S. S also uses fewer planets (`BuyAndUse/Planet` per game, `summary.json` pooled: S 1.38, A2 1.86,
  v3.1 1.99, L 1.83). With 3 copies, and A2 s2 doing well with few packs, this is a pattern, not a cause of S's weak
  Ante 4 Boss record.
- **Copy pairing.** Report 1 notes that S's copies share deal streams with their v3.1 twins but not every starting
  weight. I add that S's shop head has a different input shape, so the twins diverge from the first update. Read
  seed-by-seed contrasts ("S s1 against v3.1 s1") as unpaired copies.

## 3. Missed by both

1. **Saturation does not separate the recipes at 5M** (A2 about v3.1), as set out above. This removes the main support
   for Report 2's causal story. Report 1 did not measure saturation.
2. **L+S cannot reuse L's 5M models.** `shop_direct` changes the shop head's `ctx` input width (`scripts/v31_policy.py`
   lines 226-228) and adds `shop_offer`, so L's checkpoints do not load into an L+S policy. L+S would be a fresh 0-15M
   run without a 5M gate. Neither report says so.

## 4. Verdict

**Gate at 5M: FAIL on both bars.**
- Bar 1: 3.459 / 3.540 / 3.541, 0 of 3 copies at 3.65 or more (bar: 2 of 3). Every S copy lies below every A2 and L copy.
- Bar 2: 24.2% (145/600; Wilson 20.9-27.7%) against 30%. No copy reaches 30%.

**What the arm shows about v3.1's flaw.** Giving the shop head A2's direct inputs worked mechanically: the head uses them
for about two thirds as much of its choice as the latent. But it changed nothing that the gate measures. Learning pace,
update size, the plateau after 2M and the Ante 5 Boss rate all stay at v3.1's values. On its own, the direct shop
context is not enough to fix v3.1 at 5M. Whether it helps once the latent is bounded (L+S) is untested. With L's pass
on the same pipeline, the evidence points to the unchecked latent and the large updates it brings (two single-change
arms, one 5M point, three copies each: directional, as `hypothesis.md` says). S also brings a shift with no sign of
benefit: fewer packs and planets.

**Recommendation for tonight: arm L alone to 15M.**
- It is the pre-registered path (`hypothesis.md`: an arm that passes is a candidate for 15M; only L passed). It keeps a
  clean single-change reading against the 30-of-600 win bar.
- S gives no outcome reason to add its change. Its clearest behaviour shift (fewer packs) shows no benefit. L carries the
  same cash habits (median $30, 16% at $60 or more, two near-non-selling copies) and still passed, so those habits do
  not argue for S either.
- Cost, estimated from `logs/supervisor.log`: arm S took 3 h 07 m for 5M steps plus the curve evaluation with 3 copies
  running together. L from 5M to 15M is about 6.2 h plus evaluation, which fits 23:00-08:00. A fresh L+S run to 15M
  would take about 9.3 h plus evaluation, which fills or overruns the 9 h window. Running both together would slow
  both.
- Later option: if L's 15M games still show shop-specific gaps (idle cash at Ante 4-6, copies that never sell), test L+S
  as its own 5M gate first, and watch its pack and planet rates.

**Ranking of the two reports' recommendations.**
1. **Report 1** (drop S, with "revisit after L's 15M point" as the later option). The right call, on the right reasons:
   the gate, the outcome tie with v3.1, the unchanged KL and latent, and the L control for shop habits. Its measurements
   check out. Its one weak spot is a training sell-share figure that mixes all phases.
2. **Report 2** (drop S; L+S only after L proves itself at 15M). The same decision and a sound trust audit, with useful
   extra measures (saturation, sells by phase, the Needle at Ante 4-7). But its central mechanism ("drowned out",
   saturation as the cause) is contradicted by an ablation and by its own A2 and v3.1 saturation numbers. Some pooled
   contrasts (rerolls at $60+) overstate differences that copy spread covers.
