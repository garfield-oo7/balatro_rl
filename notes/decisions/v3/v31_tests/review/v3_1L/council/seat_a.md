# Council seat A: arm L (`v3_1L`, latent LayerNorm) at 5M, review of Reports 1 and 2 (17 Dec 2026)

## Summary (10 lines)

1. **Bar 1 (training ante ≥ 3.65 in 2 of 3 copies): PASS, 3 of 3.** Copies 3.824 / 3.948 / 3.812. The smallest margin, +0.16, is about 4 block standard errors and about 1.5 times the drift between neighbouring windows.
2. **Bar 2 (Ante 5 Boss ≥ 30% pooled): PASS, narrowly.** 204/600 = 34.0% (copies 34.5 / 44.0 / 23.5%). Resampling deals gives 29.7–38.5%. Resampling copies as well gives 23.5–45%, about a 1-in-5 chance that three new seeds land under 30%.
3. Both reports' gate numbers, the paired comparisons (L − A2 −1.3 points, p = 0.62; L − v3.1 +9.7 points, p = 3.8e-5) and the approx_kl/clip numbers check out. Neither I nor they found a bug.
4. **The two reports measure the latent's size differently:** Report 1 uses the L2 norm, Report 2 the per-element RMS (root mean square), and the deep dive used both. L2 = RMS × √width. Per element, L's head input (1.1) is about two-thirds of A2's (1.66). Report 1's "matches A2" holds only in L2.
5. The LayerNorm bounds the head input by construction. The trunk output before it still grows (Report 2 is right; Report 1's "stopped growing" is wrong). approx_kl closed 42% of the gap to A2 and stopped rising, while the ante gap closed fully.
6. Where the reports disagree, the data favours Report 2 on Bar 1's certainty, on pre-LN growth and on Bosses. L is worse than A2 on The Eye and The Mouth but better on The Wheel and The Manacle. With about 22 Bosses compared, none of these survives a multiple-test correction, and Report 1's "STRONG" Serpent gain has p = 0.16.
7. **Confirmed shared finding:** L s1 and s3 almost never sell jokers in the shop (5 of 2,071 and 2 of 1,916 visits), while s2 sells 0.43 per visit. v3.1 s1 had the same habit at 5M, and it was still there at 10M and 15M. This is the main risk for the 15M bar.
8. **Missed by both:** S's gate lands around 07:30 SGT, so nothing else can launch before the next 23:00 window and S's result comes free either way. L trains at about 387 steps/s against A2's 710–740. Report 1's "L+S to 15M, about 9.5 h, one night" is wrong: it needs at least 10.7 h, which takes two nights.
9. **Recommendation:** continue L to 15M (about 7.1 h, which fits one night) from 23:00 on 17 Dec, after the owner approves, with a 10M curve point and tripwires on Ante 5 Boss share, approx_kl and shop sells per copy. If S also passes, the owner chooses, as pre-registered. Any L+S run gets its own 5M check first.
10. **Ranking:** Report 2's recommendation first, because it follows the pre-registration, costs the run correctly and sets concrete tripwires. Report 1's comes second: its diagnosis that S targets L's remaining flaw is sound, but its L+S costing is wrong and it proposes combining even if S misses its bars.

---

Terms: a **copy** is one trained network (seed s1, s2, s3). The **latent** is the 256 numbers the actor's trunk outputs
(128 in A2); the heads read it to score actions. **approx_kl** is how far one PPO update moved the policy; **clip
fraction** is the share of samples where PPO's brake was active. A **bootstrap** redraws the data at random many times to
see how much a result moves. A **block standard error** splits the window into consecutive blocks and measures the
spread of the block means, so overlapping log rows are not counted as independent.

Sources: jobs paths are under `/Users/garfield007/personal_projects/balatro_rl/jobs/`. My commands are listed in the
appendix; they ran with `nice -n 10`, one or two threads, read-only.

## 1. Check

### 1a. Gate numbers

| Claim | Report | Verdict | Evidence |
|---|---|---|---|
| Bar 1: L 3.824 / 3.948 / 3.812; A2 3.752 / 3.886 / 3.871; v3.1 3.461 / 3.470 / 3.421; 61 updates each; last T 5,005,312 | both | CONFIRMED | `parse_logs.series`, `balatro/mean_ante_reached`, window (4.5M, 5.0M] |
| Window before (4.0–4.5M): L 3.672 / 4.025 / 3.656; halves 3.775/3.872, 3.987/3.911, 3.783/3.841 | both | CONFIRMED | same |
| "SEM 0.014–0.017, >9 SEMs above the bar", "completely insensitive to window noise" | R1 | WRONG | The log rows are 200-episode rolling means, so neighbouring rows overlap. A block SE over 6 blocks gives 0.025 / 0.024 / 0.039, so s3's margin is about 4 SE, not 9. s1 and s3 sat at 3.67 and 3.66 one window earlier, only 0.02 and 0.01 above the bar. The pass is clear, but it does depend on the window. |
| Non-overlapping SE 0.021–0.024; margin about 1–1.5 times the window-to-window move | R2 | CONFIRMED (in substance) | my block SEs 0.024–0.039 |
| Bar 2: 204/600 = 34.0%; copies 69 / 88 / 47 of 200; A2 212 (57/78/77); v3.1 146 (52/57/37) | both | CONFIRMED | `results.json`, `blinds` rows with ante 5, slot Boss, outcome beaten; matches `summary.json` `ante_boss_beaten["5"]` |
| Deal bootstrap 29.5–38.5% (R1), 29.8–38.2% (R2) | both | CONFIRMED | mine 29.7–38.5%; P(< 30%) = 0.03 |
| Copy SD 10.3 points; 34.0% is 0.68 copy-SEs above the bar | R2 (R1 gives the SD) | CONFIRMED | 34.5 / 44.0 / 23.5 |
| Paired L − A2 −1.3 points (−6.0 to +3.2/+3.3), 93 vs 101 discordant, p = 0.615 | both | CONFIRMED | mine: −1.33, [−5.8, +3.2], 93 vs 101, p = 0.615 |
| Paired L − v3.1 +9.7 points (+5.0 to +14.3), 126 vs 68, p = 3.77e-5 | both | CONFIRMED | mine: +9.67, [+5.2, +14.5], 126 vs 68, p = 3.77e-5 |
| Wins: L 1 (s2), A2 2 (s2), v3.1 1 (s2) | both | CONFIRMED | `rows[].won` |
| Manifests: `latent_norm: true`, `shop_direct: false`, 30M schedule, lr 0.000255 at 5M | both | UNCHECKED by me (both reports agree, independently) | — |
| Code: the LayerNorm is applied once in `_logits_from_latent`, before `action_net`, the hand head and the shop context; the critic is untouched | both | CONFIRMED | `git show e7d009e4:scripts/v31_policy.py` lines 229–230, 285–298 |

### 1b. Mechanism claims

**Which measure each number uses.** The task asks this first, because the three sources measure the latent's size in
different ways:

| Source | Measure | States | Example numbers |
|---|---|---|---|
| Report 1 | **L2 norm** of the whole latent (`‖z‖`) | 16 V3_DEV deals, hand ≤ 8 cards so A2 sees the same states | L post-LN hand 17.85 / 17.55 / 17.72; v3.1 44.2–49.8 hand, 39.95–41.7 shop; A2 17.8–19.3 hand |
| Report 2 | **RMS per element** (L2 / √width), plus one line in L2 | 6 deals played by L s1 | L post-LN 1.03–1.13; v3.1 hand 2.86; A2 hand 1.66 |
| Deep dive, `training/README.md` line 274 | **L2 norm**, hand states | its fixed set | v3.1 30 (1M), 49 (5M), 74 (10M), 96 (20M); A2 17–19 |
| Deep dive, `neon/REPORT.md` lines 152–160 | **`lat_rms`** (RMS per element), shop states, s1 | its own set | v3.1 1.56 (1M), 2.41 (5M), 5.35 (30M); A2 1.41 (5M), 0.99 (30M) |
| `hypothesis.md` line 13 | "0.7 to 6.3", A2 "1.5–1.9" | not stated | I could not trace these figures to any file under `notes/`. They match neither table above. |

Conversion: L2 = RMS × √width. √256 = 16 for L and v3.1, √128 ≈ 11.3 for A2. Report 1's L 17.85 / 16 = 1.12 and A2
18.72 / 11.3 = 1.65 agree with Report 2's 1.11 and 1.66. v3.1 shop at 5M: Report 1 39.95 / 16 = 2.50, Report 2 2.54,
deep dive (Neon) 2.41. **The reports agree on the data.** They differ only in how they compare it with A2. In L2, L
"matches A2". Per element, L's head input is about two-thirds of A2's, because LayerNorm pins each element near unit
scale while A2's are about 1.65. Neither choice is wrong, but Report 1's "matching A2" needs the qualifier.

| Claim | Report | Verdict | Evidence |
|---|---|---|---|
| The latent the heads read is bounded (post-LN about 1.1 RMS / about 17.8 L2 in every phase and copy) | both | CONFIRMED (cross-checked; true by construction) | LayerNorm output RMS ≈ √(mean w² + mean b²); from the `final.zip` state dicts: LN weight RMS 1.094 / 1.069 / 1.083, max 1.248 / 1.242 / 1.252, bias L2 0.561 / 0.457 / 0.458 (matches R1's 1.094 and R2's 1.07–1.09 and 0.46–0.56) |
| "Even pre-LN `‖z_raw‖` stopped growing" | R1 | WRONG | R1's own s1 rows: 15.04 (1M), 14.16 (3M), 17.37 (5M), +23% from 3M to 5M. R2: hand RMS 0.90 (3M) → 0.96 (4M) → 1.12 (5M); pack 1.51 → 2.27. It grows more slowly than v3.1's, and the growth sped up in the last 1M. |
| Pre-LN still grows, more slowly than v3.1's | R2 | CONFIRMED (from both reports' tables) | as above |
| Shop-head saturation: L 36 / 54.5 / 36% (mean 42%), v3.1 71–78%, A2 73–74% | both | CONFIRMED by agreement (R1 per copy, R2 0.42 / 0.75 / 0.74). Not re-run. | — |
| Saturation is not what marks v3.1 out at 5M, because A2 is just as saturated | R2 | CONFIRMED by those numbers | A2 learns at full pace at 74% shop saturation, so lower saturation is not shown to be the fix |
| Sensitivity: L more sensitive than v3.1 and A2 per unit latent shift (R1); L less sensitive than v3.1 for a 1% nudge (R2) | both | NOT A REAL DISAGREEMENT | They measure different things. R1 uses an absolute shift of size 1.0. R2 multiplies each element by (1 + 0.01·N(0,1)), a shift of about 1% of the norm. KL grows with the square of the shift, so R2 ≈ R1 × (0.01·‖z‖)². Shop states: v3.1 0.00165 × 0.40² = 2.6e-4 (R2 2.3e-4); A2 0.00172 × 0.175² = 5.3e-5 (R2 5.5e-5); L pre-LN 0.00202 × 0.22² = 9.9e-5 (R2 8.8e-5). Both are right. L's heads respond more to a fixed-size move, but its latent is smaller, so a proportional move does less. |
| approx_kl in the gate window: L 0.0221 / 0.0215 / 0.0235, v3.1 0.0294 / 0.0262 / 0.0306, A2 0.0127 / 0.0136 / 0.0137; clip L 0.115 / 0.114 / 0.110 | both | CONFIRMED | logs |
| 42% of the KL gap and 64% of the clip gap closed | both | CONFIRMED (arithmetic) | (0.0288 − 0.0223) / (0.0288 − 0.0133) = 0.42 |
| Updates with KL > 0.03 in (2M, 5M]: L 8/1,098 (4/0/4), v3.1 196 (70/14/112), A2 0 | R1 | CONFIRMED | logs |
| L's KL flat since about 2.5M; v3.1's rose | both | CONFIRMED (bin table in both; my window means agree) | — |
| Phase drift (shop KL 0.1153 over 5 updates), cash counterfactual (+0.144 / +0.792 / +0.128), SellJoker logit margins (−6.68 / +1.21 / −7.92), skip-tag share of first-layer energy 0.4% | R1 | UNCHECKED | model probes; not re-run within the 2-core limit |
| Skip-tag entropy L 3.15 / 3.14 / 3.11, A2 3.03 / 3.00 / 2.81; edition-tag share L 23–29%, A2 31–42% | R1 | CONFIRMED | `mech[].skips[].tag`. Caveat: the tag on offer is set by the deal, so this measures how little the skip choice depends on the tag, not what tags exist. |

### 1c. Behaviour and comparison with A2 and v3.1

| Claim | Report | Verdict | Evidence |
|---|---|---|---|
| L s1 5/2,071 and s3 2/1,916 shop sells; s2 1,010/2,360 (0.428) | R2 | CONFIRMED | `events` with action SellJoker and phase "shop" |
| s3 "3/1,916"; v3.1 s1 "4/2,612"; A4–6: s2 578/1,086, A2 0.176 / 0.441 / 0.259 | R1 | CONFIRMED under R1's definition | R1 also counts SellJoker during `pack_opening`. Shop-phase only: s3 2, v3.1 s1 1, s2 at A4–6 576/1,086, A2 at A4–6 0.160 / 0.429 / 0.251. This is a definition difference, not an error; the conclusions are the same. |
| Mid-blind sells L 52 / 19 / 71, v3.1 137 / 62 / 195, A2 26 / 14 / 81 | both | CONFIRMED | `hand_events` |
| Skips per game L 3.58 / 2.54 / 3.25; v3.1 0 / 0 / 3.15; A2 3.77 / 3.28 / 2.83 | both | CONFIRMED | `mech[].skips` |
| Joker buys per game, games ending with 5 jokers (156 / 133 / 140) | R2 | UNCHECKED directly (R2's `sells.txt` shows the same counts) | — |
| Needle: L 0.51 vs A2 0.50 discards at Ante 4+ (R1); L 0.38, A2 0.51, v3.1 0.50 over all antes (R2); losses L 27/94, A2 28/95 | both | CONFIRMED (different scopes) | `blinds` rows with `blind_key` `bl_needle`, `discards_used`. I add: v3.1 at Ante 4+ is 0.72 (n = 39), so at 5M v3.1 does not under-discard either. The deep dive's Needle gap is a later-training effect. |
| The Eye lost 24/71 vs A2 8/63 (p 0.005); The Mouth 39/124 vs 26/129 (p 0.045) | both | CONFIRMED | Fisher exact |
| "Eye and Mouth already lag A2" as a remaining flaw | R1 | OVERSTATED | L is better than A2 on The Wheel (7/105 vs 22/112, p 0.005) and The Manacle (12/161 vs 25/166, p 0.036). About 22 Bosses were compared, so none survives a correction. R2's "exploratory" reading is right. |
| Serpent 43.3% vs v3.1 24.0%, "STRONG" | R1 | OVERSTATED | 13/30 vs 6/25 cleared, Fisher p = 0.16 |
| L at 5M matches v3.1 at 10M (A5 34.0% vs 34.3%, A6 12.8% vs 12.7%) | R1 | CONFIRMED | `v3_1_10027008_dev200/summary.json` |
| A2 at 10M: A5 53.7% | R2 | CONFIRMED | `v3_0_short_10027008_dev200/summary.json` |
| Resume to 15M is allowed (`timesteps`, `resume` may vary) and the 5,005,312 checkpoint has its `.resume.pkl` | R1 | CONFIRMED | `scripts/train_ppo_baseline.py:608`; `runs/jackdaw_0.2.3/v3_1L_s1/ckpt/` |
| Cost: L 5M→15M about 6.4 h (R1), about 7.2 h (R2) | both | R2 CONFIRMED; R1 too optimistic | Checkpoint times give 1,032,192 → 5,005,312 steps in 171 min (≈ 387 steps/s per copy), so 10M more is ≈ 7.1 h. R1 used the median `steps_per_second`, which leaves out checkpoint and rollout overhead. |
| L+S from scratch to 15M "about 9.5 h, about 1 night" | R1 | WRONG | At L's 387 steps/s it is ≥ 10.7 h. Arm S logs 342–348 steps/s (`v3_1S_s*.log`), which gives about 12 h. The night window is 9 h, so this takes two nights. The deep dive's council said the same of v3.1 (`advisor/v3_31_deepdive_council_opus.md` line 119). |
| S's gate due at "~06:50–07:00 SGT" | R1 | WRONG | At 03:45 SGT, S was at 360–369k steps after its 03:27 launch, at about 345 steps/s. 5M lands around 07:30 SGT. |

## 2. Compare

They agree on:
- Both bars pass, and the gate file's numbers reproduce exactly.
- L sits level with A2 and clearly above v3.1 on both gate measures at 5M.
- There is no bug and no new confound. The `hand_cap` 32 vs 8 difference with A2 is known.
- The head input is bounded, and approx_kl and clip closed 42% and 64% of the gap to A2.
- Never skipping is gone, and never selling in the shop has spread to 2 of 3 copies.
- s2 is the best copy and the one that sells.
- Wins and The Needle cannot be judged at 5M.
- S targets L's remaining shop weakness.

They disagree on:
- **How sure Bar 1 is.** Report 2 is right: the rows overlap, and the previous window was at the bar for s1 and s3.
- **Pre-LN growth.** Report 2 is right; Report 1's own table contradicts "stopped growing".
- **Latent "matches A2".** It is a matter of measure (L2 vs per-element RMS), not of data. Report 2's per-element view is the fairer one across widths.
- **Saturation as a fixed flaw.** Report 2 is right: A2 saturates as much as v3.1 at 5M. Lower saturation in L is a fact, but there is no evidence it is what helped.
- **Boss weaknesses.** Report 2 is right: the effects go both ways and none survives a correction.
- **Shop sell counts.** Definitions differ (pack-opening sells). Both are correct as defined.
- **Cost and timing of the next step.** Report 2's 7.2 h is right. Report 1's S timing and L+S cost are wrong.
- **What to do next.** See section 4.

## 3. Missed by both

1. **S's gate costs nothing to wait for.** S runs until about 07:30 SGT, and no launch can start after that before
   08:00. The earliest L continuation is 23:00 on 17 Dec, when S's result will be known. The choice between "continue
   L" and "wait for S" is therefore not real tonight. The only question is the default once S's gate is read.
2. **Speed per hour, not per step.** L trains at about 387 steps/s against A2's 708–741 (A2 s1 median 708 in my read;
   R1 gives 740). The gate compares steps, but the owner pays in night-hours. L reaching 15M costs about 10.8 h of
   training in total. A2 does 15M in about 6 h, and in the 3.6 h L used for 5M, A2 does about 9.5M steps, where its
   Ante 5 Boss share is near 54%. A per-step match with A2 is not yet a per-night match. The 15M bar (≥ 30 of 600)
   should be read with this in mind.
3. **Ante gap vs KL gap.** The ante gap to A2 closed fully while approx_kl closed only 42%. Either the level of
   approx_kl is not what limited v3.1, or the change in its trend (flat instead of rising) mattered more than the
   level. Report 2 leans this way. Neither report states it as the main reading of the mechanism, and it decides what
   to watch at 10M.
4. **The skip confound is smaller than it looks.** v3.1 s3 skipped 3.15 per game at 5M but was v3.1's worst copy
   (18.5%). Skipping alone does not explain L's gain over v3.1.
5. **Selling and wins: the habit lasts, but the link is unproven.** In v3.1, s1 stayed a non-seller at 10M (0.001 per
   visit) and 15M (0.000). Yet v3.1's 15M wins (3 / 5 / 1) do not follow its sells per visit (0.000 / 0.173 / 0.251),
   and at 5M v3.1's top seller (s3) was its worst copy. Within L and A2 the link is positive. The habit persisting is
   the real risk, and Report 2's caution ("a correlation, not a test") is the right tone.
6. **A two-level bootstrap answers the seed question directly.** Resampling both copies and deals puts L's pooled
   Ante 5 Boss share at 23.5–45% and gives P(< 30%) ≈ 0.22, compared with 0.03 for deals alone. With only three copies
   this understates the seed spread. It states Report 2's "a second set of seeds could land below the bar" as a number.
7. **Pre-registration drift in Report 1.** "Combine L+S even if S misses Bar 1 or Bar 2" is not in `hypothesis.md`,
   where only a passing arm goes forward. It would need the owner's explicit choice and a new pre-registration.
8. **Pre-LN growth sped up in the last 1M** (hand RMS 0.96 → 1.12, pack 1.51 → 2.27), and hand-head saturation is
   rising (0.48 → 0.60). The LayerNorm stops the heads from seeing the trunk grow, but not the heads' own weights
   (`ctx`) from growing. Saturation of L's heads at 10M is worth one probe.

## 4. Verdict

**Gate at 5M:**
- Bar 1: **PASS**. 3 of 3 copies at 3.824 / 3.948 / 3.812 against the 3.65 bar. The margin is clear but depends on the window: s1 and s3 were at 3.67 and 3.66 in the window before.
- Bar 2: **PASS**. 34.0% (204/600) against 30%. The deal bootstrap's lower end is 29.7%, and seed uncertainty dominates (copies 23.5–44.0%).
- Arm L passes, as pre-registered.

**What the arm shows about v3.1's flaw.**
- Bounding the actor latent is enough to remove v3.1's 2–5M stall on both gate measures.
- It also stops approx_kl from climbing and brings back skipping in every copy.
- So the unbounded latent was a real cause of v3.1's slower learning up to 5M.
- It is not the whole story:
  - approx_kl stays 1.7 times A2's.
  - The trunk before the LayerNorm still grows.
  - Two of three copies have the shop no-sell habit, which the LayerNorm does not touch and which S targets.
- Whether L stays level past 5M is untested. v3.1 also tracked A2 up to 2.5M, and A2 pulled away from v3.1 hardest between 5M and 10M.

**Recommendation for the owner:**
- **Default:** continue L from `ppo_5005312_steps.zip` to 15M on the same 30M schedule. This is about 7.1 h, which fits one 23:00–08:00 window, from 17 Dec 23:00 with the owner's approval and the battery line.
- **Keep the 10M checkpoint** (`--keep-ckpt-at`) and run the 600 curve games during the run, about 2 minutes.
- **Fix the tripwires before the launch:**
  - Pooled Ante 5 Boss share ≥ 45% at 10M (halfway between v3.1's 34% and A2's 54%). Below it, stop, and the nights go to A2.
  - approx_kl over (9.5M, 10M] ≤ 0.025 in at least 2 copies. Above it, flag it for a look.
  - Report shop sells per visit for each copy, and the number of copies under 0.05. This is a diagnostic, not a stop rule, unless the owner wants one.
- **If S also passes at 5M,** the owner chooses, as pre-registered. L+S is then a new recipe: it needs its own pre-registration and a 5M check (about 4 h at S's speed). It cannot be a single-night 15M run.
- **Drop L** only if the owner judges the per-hour cost (about 1.9 times A2's per step) too high, whatever the per-step result.

**Ranking of the reports' recommendations:**
1. **Report 2** (continue L to 15M with 10M tripwires, fold in S's result):
   - It follows the pre-registration.
   - Its cost is right.
   - Its tripwires are concrete.
   - It flags that L+S needs its own 5M check.
2. **Report 1** (wait for S, then L+S; L to 15M only as the fallback):
   - Its diagnosis is sound: S targets exactly what L leaves broken.
   - But it rests on a wrong cost (L+S at 15M is two nights, not one) and a wrong S finish time.
   - It proposes combining even when S fails its bars.

## Appendix: commands I ran (read-only, `nice -n 10`, 1–2 threads)

Scripts were kept outside the repository, in a temporary folder. In outline:
- Bar 1, KL and clip:
  - `parse_logs.series` (from `notes/decisions/v3/v31/kl_analysis/parse_logs.py`), with an `L` entry added for `jobs/v31t/run/logs/v3_1L_s{k}.*.log`.
  - Means of `balatro/mean_ante_reached`, `train/approx_kl` and `train/clip_fraction` over (4.5M, 5.0M].
  - Block SE from 6 consecutive blocks of the 61 rows.
  - Counts of `train/approx_kl > 0.03` over (2M, 5M].
- Bar 2, sells, skips, tags and Bosses, from the `results.json` of `v31t/run/eval/v3_1L_5M_dev200`, `v3a2/run/eval/curves/v3_0_short_5013504_dev200` and `v31/run/eval/curves/v3_1_5013504_dev200`:
  - Ante 5 Boss: the `blinds` rows (ante 5, slot Boss, outcome beaten).
  - Shop sells: the `events` rows (SellJoker, split by phase), with visits from `rows[].shop_visits` and `rows[].visits[].ante`.
  - Mid-blind sells: `hand_events`.
  - Skips and tags: `mech[].skips`.
  - Boss losses: `blinds` rows with `boss` true and outcome not beaten.
  - Needle discards: `discards_used` on `bl_needle` rows.
  - Statistics: an exact Fisher test and an exact sign test (written out, because no scipy in the run venv); a deal bootstrap (4,000 draws); a copy-and-deal bootstrap (4,000 draws).
- 10M and 15M references: the same counts on `v3_1_10027008_dev200`, `v3_1_15040512_dev200`, `v3_0_short_10027008_dev200` and `v3_0_short_15040512_dev200`.
- LayerNorm gain and bias: the `latent_ln.weight` and `latent_ln.bias` entries in `policy.pth`, inside `runs/jackdaw_0.2.3/v3_1L_s{1,2,3}/final.zip`.
- Code: `git show e7d009e4:scripts/v31_policy.py` (lines 224–230 and 285–298); `scripts/train_ppo_baseline.py:608`.
- Timing:
  - The modification times of `ckpt/ppo_*_steps.zip` for L s1 (shown in IST, SGT − 2.5 h).
  - `TZ=Asia/Singapore date`.
  - The tails of `v3_1S_s{1,2,3}.1217_032729.n1.log` and of `logs/supervisor.log`.
