# Why v3.1 lost to A2: combined report of the three deep-dive tracks

Date: 16 Dec 2026. For the review council and the owner. This report combines the three Opus tracks in this folder
and starts no new investigation. **T** is `training/`, **B** is `behaviour/`, **C** is `code/`. Labels: (measured)
means a script computed it from logs, checkpoints or game records. (inferred) means it follows from measured numbers
but nothing tested it. (guess) means reasoning only.

**Terms.** **KL** (Kullback-Leibler divergence) is how far one training update moved the policy's choice
probabilities. `approx_kl` is the trainer's logged estimate. **Clip fraction** is the share of decisions where one
update moved the chosen action's probability by more than 20%. PPO stops pushing on those, so a high value means
updates press against PPO's brake. The **trunk** is the shared middle of the network. Its output is the **latent**, a
list of 256 numbers in v3.1 and 128 in A2. A **head** turns the latent into scores for one kind of action. v3.1 has a
hand head, a shop head and `action_net`. A tanh unit is **saturated** when it sits near -1 or +1 and stops responding
to small input changes. **LayerNorm** rescales a list of numbers to mean 0 and spread 1. **Held-out** decisions are
ones the update did not train on. The **entropy bonus** is a training term that rewards spread-out choices, to keep
the agent exploring.

## 1. The result

V3_DEV, 1,000 deals per copy, greedy play. Twins share a training seed (B `tables/q1_readout.csv`, `numbers.json`).

| Copy | A2 wins (Wilson 95%) | v3.1 wins (Wilson 95%) | Difference | Deals won only by v3.1 / only by A2 |
|---|---|---|---:|---|
| s1 | 133 (11.3-15.6%) | 13 (0.8-2.2%) | -12.0 pts | 8 / 128 |
| s2 | 149 (12.8-17.2%) | 36 (2.6-4.9%) | -11.3 pts | 23 / 136 |
| s3 | 126 (10.7-14.8%) | 31 (2.2-4.4%) | -9.5 pts | 21 / 116 |
| Pooled | 408, 13.6% (12.4-14.9%) | 80, 2.7% (2.2-3.3%) | -10.9 pts | 52 / 380 |

The pooled difference has a deal-clustered 95% interval of -12.5 to -9.5 points for these six models. Across seeds,
the paired t interval over the three twin differences is -14.1 to -7.7 points. Every copy lost, and all three are
below the collapse line of 63 wins. The pre-registered rule (`hypothesis.md`, row 3) gives the reading "The entity
network is worse at 30M" and the next step "keep A2's network; diagnose". (measured) The launch log row B15 lists the
A2 twins as 126 / 149 / 133. The files say s1 133, s3 126.

## 2. What happened

1. **Slow start, lead, split.** The zero-initialised hand head cost v3.1 50k-100k steps up to about 700k
   (`kl_analysis/README.md`). v3.1 then led on ante reached from 1.25M to 2.25M, 3.33 against 3.05 at 2M. The curves
   cross at 2.5M, and v3.1 stays at ante 3.3-3.5 from 2M to 6M while A2 climbs to 3.9. Under the strict test in
   `T/data/separation.csv`, KL and clip fraction separate at 2M, ante reached at 4M, training win rate at 12M. (measured)
2. **The same parameter step moves v3.1's policy 3 times as far.** At 10M, `approx_kl` is 0.034 against 0.012, clip
   fraction 0.15 against 0.08, and the actor's parameter step 0.53 against 0.51. KL per squared parameter step is
   equal at 1M and 3 times A2's from 10M to 25M (T Q1, Q5). (measured)
3. **The sensitivity sits in the latent and the heads.** v3.1's latent norm on hand decisions grows from 30 at 1M to
   96 at 20M. A2's stays at 17-19, and the wider layer explains only a factor of 1.4. A 1% random nudge to the latent
   moves v3.1's policy 6.4 times as much as A2's in hand play at 10M, 8.4 times in the shop, 10-19 times later.
   84-92% of v3.1's head units are saturated from 10M on (T Q4, Q5). (measured) Saturation makes a unit less
   responsive, so T points at the latent's size and the growing weights that feed it into the heads. (inferred)
4. **One design fact links T and C.** v3.1's shop head sees the game only through the latent. A2's shop head also
   reads raw `global` (money, ante, hands and discards left, boss effects, tags), the joker and consumable rows and
   the offer pool (C section 1). So the trunk's part of one update moves v3.1's shop choices 9 times as much as A2's
   at 10M, and shop and pack make 62-71% of the KL gap from 5M on (T Q2). (measured) And money and ante reach v3.1's
   shop only through a trunk that responds to `global` 2.8 times more weakly than A2's by the end. A2's LayerNorm
   divides by 0.297 because its 11,520 menu inputs are mostly zero, so every real feature enters A2's trunk 3.4
   times larger (C section 3). (measured, s1 only)
5. **Hand play lacks menu context.** Zeroing the menus in A2's trunk alone changes 29-37% of A2's greedy hand choices.
   v3.1's trunk has no menus, and nothing summarises the discard menus. On identical states v3.1 discards in 26-34%
   of hand decisions against 21-27% (C section 4). Its hand choices flip back between checkpoints 24% of the time
   against 15%, and each update keeps only 62-78% of its KL on held-out decisions against 85-96% (T Q3, Q5). (measured)
6. **In play, the same Bosses kill v3.1 earlier.** The loss rate per Boss is 28.5% against 12.0% at Ante 5 and 41.2%
   against 20.8% at Ante 6. At the Ante 5 Boss, board mix explains 4.9-6.4 of the 16.5-point gap. The rest holds at
   equal joker, rarity and edition counts, where hands of the same type score 8-14% less. Before The Needle's single
   hand, v3.1 discards 0.25 times and A2 1.34 times. v3.1 dies with 3.7 discards unused in 99% of its Needle deaths
   (B sections 2, 4). (measured)
7. **Shop habits set early.** At Antes 4-6 v3.1 makes 22-37% fewer joker buys, sells and rerolls per game. s1 almost
   never sells a joker. s2 never skipped a blind, so it gets no edition tags. Both habits are in place by 10M, and
   sells per visit rose only from 0.16 to 0.21 over the last 25M steps. Top Boss ante was still rising at 30M (4.26,
   4.44, 4.64), between A2's 10M and 15M points (B sections 3, 5, 7). (measured)

## 3. Where the tracks disagree or leave gaps

- **Saturation as a symptom, sensitivity as the first cause.** These do not contradict each other. C tested gradient
  starvation and found none. The gradient into the shop head's row weights is 5.7-11.9 against A2's 7.5-13.3, with
  the same agreement. C credits larger output weights for making up for the flat tanh. Those weights are also a
  plausible route by which a latent change gets amplified (inferred). Whether the sensitivity costs wins is open.
  Check N2 separates latent scale from saturation. Only training tests wins.
- **"It does not order the copies" applies to both.** C sets saturation aside because all copies saturate alike yet
  win 13, 36 and 31. KL fails the same test: mean `approx_kl` over 5-25M is 0.030, 0.029 and 0.033 for s1, s2 and s3
  (this report's tabulation of `T/data/log_1m.csv`). Both are recipe-level properties, and the gap is similar in every
  copy. The spread between copies comes from habits.
- **The KL lands in the shop, but most of the late gap does not.** Two thirds of the late Boss gap holds at equal
  board counts, so it lies in hand play or in board strength the counts miss. The link is hand play, where v3.1 flips
  back more, moves 1.7-2.7 times as far per update from 5M on, and reads the Boss's rule only through the weak trunk
  path (inferred). B's proposed cross-play test would split card choice from board strength. Nobody has run it.
- **Skipping is not A2's main edge.** T left this open. s2 never skips and is the best v3.1 copy, and board mix
  explains a third of the late Boss gap (B; reading inferred).
- **Drop C's "fit with the curves" bullet.** It compares blinds beaten at 5M, when s1 and s2 had 0 skips. That is the
  metric error of section 6. On top Boss ante v3.1 was already behind at 5M, 3.77 against 3.96 (B section 7).
- **Single-copy evidence.** C's trunk-input numbers are s1 only. The same file shows A2's trunk already responding to
  `global` 3.1 times as strongly at 1M, while v3.1 still led (`C/data/terms_s1.json`). That fits a gap that matters
  only in later antes, but does not show it.
- **Two "4 times" figures.** T's latent norm, 74 against about 18 at 10M, includes the width factor of 1.4. C's
  per-number RMS is 2.8 times A2's at 10M and 4.1 times at 30M, on s1.
- **No track ran training.** Every cause below is inferred from mechanism and timing.

## 4. Ranked explanations

| # | Explanation | For | Against |
|---|---|---|---|
| 1 | **The learning rate is effectively too high for v3.1's network.** The unnormalised latent grows, the heads become 6-19 times as sensitive, and the same parameter step moves the policy 3 times as far, mostly as noise and batch-fitting. | Section 2 items 1-3 and 5: KL separates first, at 2M. KL per squared step 1x to 3x A2's. Lower held-out share, more hand flip-back. (T, measured, 3 copies) | v3.1 led at 1-2.25M with KL 1.5 times A2's. After 3M its ante gain stays at 0.05-0.10 per 1M while its KL ranges from 0.014 to 0.034. At 25-30M its KL was 0.014, A2's level at 5M, and it gained 0.07 per 1M, but the learning rate and entropy bonus were lower then. KL does not order the copies. Untested. |
| 2 | **The actor reads key information weakly or not at all, by design.** The trunk responds to `global`, `v3` and `hand_summary` 2.6-3 times more weakly. The shop head reads only the latent. No menus reach the trunk. | Section 2 items 4-6: fits where v3.1 loses, in late antes where money and the build decide, and at Bosses whose rule must be read. (C and B, measured; link inferred) | Trunk mix is s1 only. The gap was already 3.1x at 1M while v3.1 led. When a play clears the blind, v3.1 plays one 97-98% of the time against 90-93%. Untested. |
| 3 | **Shop and skip habits lock in early, one per copy.** | s1 sells 0.07 jokers per game per ante against 0.99-1.39. s2 never skips. Both by 10M. (B, measured) | Explains the spread between copies more than the gap. s2 and s3 buy and sell within A2's range and still lose 9.5-11.3 points. Likely a symptom of 1 or 2 (inferred). |
| 4 | **The hand head starts slowly.** Zero output layer, 33% of units saturated at step 0. | Lag of 50k-100k steps up to 700k (`kl_analysis`, C section 6, measured) | Closed by about 800k. v3.1 then led until 2.25M. |

Ranks 1 and 2 are close. They meet at one design choice: every v3.1 head reads one shared, unnormalised latent. Check
N1 is the cheapest way to separate them.

## 5. Ruled out

| Candidate | Why it is out (measured) | Source |
|---|---|---|
| A code bug | `hand_refs` 0 mismatches in 2.34M rows. No legal action masked. 84 of 84 parameters trained. No shared actor-critic gradient. | C 1, 2, 6 |
| A weak critic | Explained variance 0.77 against 0.73 at 10M; value loss 0.20 against 0.25 | T Q1 |
| Larger parameter steps | 0.53 against 0.51 at 10M | T Q5 |
| Weights blowing up, LayerNorm collapse | Norms level off after 20M; LayerNorm gains 0.85-1.11 | T Q4 |
| Saturated heads starved of gradient | Row gradient 5.7-11.9 against 7.5-13.3 | C 5 |
| Clipping or advantage scale | Both clipped in 92-100% of minibatches; similar advantage spread | `kl_analysis` 4 |
| Hands above 8 cards | Those games won 2.6% against 2.7% | B 4 |
| Hand-type choice | Same type from the same eight cards in 565 of 601 deals | B 4 |
| New ways to die, one bad copy | Same six killer Bosses; every copy lost 9.5-12.0 points | B 1, 2 |
| Voucher and planet use | Vouchers 0.02-0.03 per visit against 0.00-0.04; planets before the Ante 5 Boss 4.1 against 3.6 per game. B did not measure Tarot use. | B 3 |

## 6. Post-mortem on the mid-run KL call

**The call.** At 2.25M steps on 15 Dec, `kl_analysis/README.md` said "nothing is urgent". It made the rising KL a
watch item, "not a problem while blinds keep rising", with the trigger "if the 5M curve point disappoints, check
whether this shop movement has turned into churn".

**What held up.** That day v3.1 really did lead on ante reached. Leaving the live run alone kept the pre-registered
comparison clean.

**What went wrong.**

1. **The condition tripped on its own terms, and nobody re-read it.** v3.1's training blinds beaten went flat from
   about 4M: 8.06 at 4M, 8.00 at 5M, 8.12 at 10M (T `log_1m.csv`). So "while blinds keep rising" stopped holding by
   about 5M. (measured)
2. **The yardstick favoured v3.1 against A2.** A skipped blind is not "beaten", and A2 skips 2-5 times as often. On
   blinds beaten v3.1 stayed above A2 through 12M (8.12 against 7.05 at 10M), and the measure never separates under
   the strict test. Ante reached separated at 4M (T `separation.csv`). A comparison against A2 on blinds would not
   have shown the gap before about 15M. (measured)
3. **The trigger could not fire in time.** The supervisor runs the curve points only after the final evaluation
   (`supervisor_v31.sh` lines 108-124). They finished on 16 Dec at 04:16Z (launch log row B15). (measured)
4. **The right lead had no check.** The note measured that shop and pack took 0.60 of v3.1's KL against A2's 0.37 and
   named churn as the risk. Nothing re-checked it before 30M.
5. **A rule for one case was reused for another.** "Do not compare `approx_kl` across architectures" was right for
   the first 700k steps, where A2's large KL came from per-slot `action_net` rows. The later rise had another cause.
   (inferred)

A decision point at 4-5M, where both KL and ante reached had separated, could have saved about 25M steps on 3 copies,
close to 2 nights, or turned them into test B below (inferred). **Proposed rule:** compare runs that skip at
different rates on ante reached or wins, never blinds beaten, and schedule any evaluation a watch item depends on
during the run. The owner decides.

## 7. Options for next

Compute is one MacBook, about 1 night per 15M steps for 3 copies of v3.1. Training and evaluation need the owner's
approval for that night. Checks N1-N3 are daytime diagnostics on saved data or checkpoints, like this deep dive.

| Option | What it tests | Cost | Stop or read rule |
|---|---|---|---|
| N1. v3.1 at 30M against A2's 10M and 15M curve points (similar top Boss ante) on Needle discards, sells, skips and same-type hand scores | Rank 1 against rank 2. If A2 at matched strength already discards before The Needle and v3.1 does not, rank 2 gains. If A2 at 10M plays like v3.1, rank 1 gains. | Minutes | Descriptive. Needle encounters are few, so give counts with intervals. |
| N2. T's check 3: rescale a checkpoint's latent to A2's size, compensate in `hand_ctx` and `shop_ctx`, rerun `update_probe.py` | Whether the sensitivity follows latent scale or the saturated heads. Picks the fix for a v3.1b. | About 1 hour | Descriptive |
| N3. Count targeting Tarots offered, bought, picked and used in A2's V3_DEV records | Headroom for two-step targeting. A2 opened 0.18 Arcana packs per game (`build_plan.md`). | Seconds | Defer targeting if they are rare |
| B. Resume v3.1's 5M checkpoints with the learning rate x0.33 for 5M steps on 3 copies. The logged 5-10M segment is the control: `jobs/v31` keeps resume bundles about 1M apart, and they replay single updates exactly (T Q2). An optional second arm, B2, adds A2's direct shop context on zero-initialised weights so the policy starts unchanged. B2 needs a code change and one review round. | B: rank 1 alone. B2: the shop half of rank 2. | A third of a night per arm, plus 10M curve points. Approval needed. Check that `--resume` accepts a new learning rate. | Stop B at 6M if `approx_kl` is above 0.015 (the change did not apply). Pass if 5-10M training ante gain reaches 0.15 per 1M in 2 of 3 copies and 10M top Boss ante beats 3.93. The bar is near A2's 0.17 per 1M over 3-6M, at the ante v3.1 had at 5M; v3.1's own was 0.05-0.06. Wins at 10M are noise (2 against 8 of 600). Habits set before 5M carry over, so a null result does not fully clear rank 1. |
| C. v3.1b from scratch: LayerNorm on the latent, A2's shop context, a pooled play and discard menu summary in the trunk, flat keys scaled before the trunk LayerNorm | Whether a fixed entity network matches A2 | 2 nights plus evaluation; build and review first | Curve evaluations at 5M and 10M during the run. Stop at 5M if mean training ante trails A2's 3.82 by more than 0.3 and `approx_kl` is above twice A2's. Four changes at once cannot say which one helped. |
| D. Stay on A2 | The pre-registered default. A2 was still rising at 30M (84 to 94 curve wins of 600 from 25M to 30M). | +20M steps to 50M; A2 is the cheaper network | Stop extending if 50M is not 3 points above 13.6% with 2 of 3 copies higher |
| E. Two-step Tarot targeting | Planned against v3.1. That base wins 2.7% and failed its rule, so a result there says little about the best network. | 2 nights for 30M on 3 copies | Re-base on A2 and compare with A2 on the same seeds. On A2 the second step needs a per-card encoder, because A2 flattens hand cards (C section 1; inferred). Its build state is outside these tracks, and neither `git branch -a` nor `git worktree list` shows a branch or worktree for it. Run N3 first. |

**Recommendation.** Keep A2 as the base, as `hypothesis.md` row 3 says. Today, run N1, N2 and N3. They need no
approved compute and decide what deserves a night. Tonight, with the owner's approval, run B, with B2 if it is built
and reviewed in time. B is the cheapest direct test of the leading explanation. Build v3.1b only if B passes or N1
points clearly at the information gaps. Move two-step targeting onto A2, and start it only if N3 shows headroom. The
decision is the owner's.

## Numbers checked against the data files

Each was recomputed from the file named, not read from a README. All matched.

| Number | File |
|---|---|
| Wins and Wilson intervals, per copy and pooled | `B/tables/q1_readout.csv` |
| Pooled interval -12.47 to -9.47 pts; paired t interval -14.14 to -7.73 | `B/numbers.json` `q1_paired` |
| `approx_kl` 0.0336 against 0.0117, clip 0.151 against 0.084 at 10M; blinds and ante at 2-15M | `T/data/log_1m.csv` |
| Latent sensitivity at 10M: hand 6.4x, shop 8.4x (README 8.3x) | `T/data/drift/drift_*_s{1,2,3}.json` |
| KL per squared parameter step 0.101 at 10M, s1 | `T/data/module_kl/mk_v31_10027008_s1.json` |
| `global` response 6.06 against 2.18 at the final, 1.17 against 0.80 at step 0 | `C/data/terms_s1.json` |
| Shop units at the final, 6.7-8.7 against 16.8-25.7 | `C/data/grad_s{1,2,3}.json` |
| Boss loss rate 28.5% against 12.0% (Ante 5), 41.2% against 20.8% (Ante 6) | `B/tables/q2_loss_rate_per_blind_played.csv` |
| Ante 5 standardised gap 16.5 pts, 4.9-6.4 from board mix | `B/tables/q4_boss_clear_standardised.csv` |
| s2 with 0 skips at every curve point; s1 sells per visit 0.054 to 0.020 | `B/tables/q7_curves.csv` |
