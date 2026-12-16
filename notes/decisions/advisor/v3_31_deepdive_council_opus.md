# v3.1 deep dive: council review (Opus 5.5, fresh reviewer, 16 Dec 2026)

Brief: `notes/decisions/v3/v31/deep_dive/council_brief.md`. Read-only review of `OPUS_REPORT.md` and `neon/REPORT.md`,
checked against `deep_dive/*/data`, `jobs/`, `scripts/` and `ADVICE.md`. No training, no panels. Labels: (measured)
I recomputed it or read it from code. (inferred) It follows from measured numbers. (guess) Reasoning only.

## Verdict

- **Keep A2 as the base.** Both reports agree, and so does the pre-registered rule.
- **Neither report shows why v3.1 lost wins.** Both measure the same mechanisms well. Neither ran the test that links
  a mechanism to wins.
- **The Opus report is the more careful of the two, but its next step is not runnable as written.** Option B needs a
  code change, because `--resume` refuses a changed learning-rate schedule (`scripts/train_ppo_baseline.py:1015-1016`).
  Its pass bar is also about 3 times what A2 itself managed over the same steps.
- **The Neon report overstates in several places.** It calls saturation the primary cause while its own table shows
  the gap opened before saturation did. Its v3.1b bundles about eight changes, so a result could not say which one
  mattered.
- **My recommendation.** At most one bounded test of the entity network: two single-change arms trained from scratch
  to 5M, with a stop rule read from data the run already logs (section 4). Otherwise the A2 plan continues.

## 1. Where the reports agree and disagree

**They agree (and I checked).** v3.1's code is correct. The critic is fine. The slow start closed by about 0.8M. Hands
above 8 cards are neutral. Ante 1 play is the same. The latent grows 3-5 times and saturates the heads. v3.1's
`approx_kl` is about 3 times A2's from 5M on. Most of the extra KL lands in shop and pack. The shop head reads the game
only through the latent. The trunk LayerNorm shrinks `global` and `v3` about 3.4 times relative to A2. s1 stops selling
and s2 stops skipping. Skipping is not A2's main edge: the no-skip Ablation A won about 11.6%
(`ablation_a/paired.json`, 0.0 skips per game).

**Latent growth and saturation: cause or symptom?** Split Neon's rank 1 into four links.

1. *The latent grows.* Both reports measure it. Supported.
2. *Growth makes the heads over-sensitive, so each update moves the policy about 3 times as far.* Supported. The Opus
   "effective step 3x" is this link. Adam makes both runs' parameter steps nearly equal (0.53 against 0.51 at 10M), so
   "KL per squared parameter step" is the KL ratio itself, measured per unit of parameter movement. It is not a second,
   independent finding. Its rise tracks the latent: 1.0x at 1M, 1.4x at 2M, 1.9x at 5M, 3x from 10M
   (`training/README.md` Q5). Neon's freeze probes point the same way.
3. *Saturation starves the row signal.* Not supported. At the finals, the gradient into the row weights is the same size
   as A2's, with the same agreement (`code/data/grad_s{1,2,3}.json`). Fewer units carry it, though: 7-9 against 17-24.
   So "no consequence" (Opus line 116) is too strong. Nobody measured whether those fewer units rank items correctly.
4. *The larger updates cost wins.* Untested by both. The timing argues against it as the first cause. v3.1's training
   ante stalls from about 2.5M, when the ratio was only 1.4-1.9x. At 5M, v3.1's shop saturation was 67% against A2's
   73% (Neon line 157). Over 5-10M, v3.1 gained ante per 1M as fast as A2 (0.02 / 0.05 / 0.10 against 0.04 / 0.05 /
   0.05, my tabulation of `training/data/log_1m.csv`). KL does not order the copies (0.030 / 0.029 / 0.033 over
   6-25M, measured).

On this question the evidence supports the Opus side. Latent growth causes the large updates, and saturation is a
side effect. Neither is shown to cause the lost wins.

**Hand play.** Neon says hand play is equal or better and "ruled out". Its evidence is Ante 1 with no jokers, where both
recipes clear 97-99%. Opus finds a real late deficit. Before The Needle's single hand, v3.1 discards 0.25 times against
1.34. It dies with 3.7 discards unused in 99% of 220 Needle deaths (`behaviour/README.md` section 4). The Opus side
holds. But the same-type score gap of 8-14% may come from board strength the strata miss. The strata count jokers,
rarity and editions, not xMult jokers, and Neon counts half as many xMult and Polychrome jokers on v3.1's late boards.

**Shop churn.** Neon says the shop churns (net/sum KL 0.46-0.57 against 0.88-1.13). The Opus drift analysis finds the
shop's back-and-forth per step equal to A2's (cos about -0.3, revert 0.32 against 0.34), and extra reverting in hand
play. Both measures work at 1-4 nats, where KL does not add up step by step. A bigger mover gets a lower net/sum on
its own, so Neon's ratio mixes step size with direction. The Opus per-step measures are the better evidence.

**Two Ante 5 numbers.** Neon's 51.5% against 75.7% is the share of all games that beat the Ante 5 Boss. The Opus
28.5% against 12.0% is the loss rate per Boss played (`behaviour/tables/q2_*`). Both are right. The owner should not
read them as conflicting.

## 2. Wrong, unsupported or overstated claims

**Neon (`neon/REPORT.md`).**
- Line 17 and 95: "3.1-3.7x A2's from 2M". The 2-5M window is 2.0x (0.0266 against 0.0132, its own lines 81-82).
- Line 17 and 171-172: "half of A2's directional progress in every seed". Net shop KL is 5.20 against 4.83 on s3 and
  3.98 against 4.99 on s2. Only the ratio is about half.
- Line 69 and 173: "regressed 9 to 3 wins at 15-20M as KL spiked". 9 against 3 of 600 is noise (two-sided p about
  0.15). Ante 5 and Ante 6 Boss clears rose over the same window (`neon/curves_summary.csv`).
- Line 19 and 186-188: "cash-blind". The probe edits only the dollar fields in `global` and leaves each shop row's
  AFFORD flag at its real value (`probe_internals_a.py:292-305`, `scripts/shop_view.py:15`). It shows weak use of
  `global` cash, not blindness. In real shops v3.1's rerolls still rise 3.6 times with cash (line 117).
- Line 62-69: AO1 reorder counts used as evidence of Ante 5-6 "scaling". They count shop events, not strength.
- Line 169 and 293: LR/3 bringing one update's KL to A2's level "confirms Rank #1". KL falls with learning rate in
  both networks (`training/README.md` Q5). That is arithmetic, not evidence about wins.
- Line 231: hand play "ruled out". See section 1.
- Line 266: the 1M pre-flight check (KL 0.010-0.018) cannot catch the failure. At 1M v3.1 was at 0.0163 and A2 at
  0.0142. The runs separated at 2M. Its fallback of cutting the learning rate would also break the A2 twin comparison.
- Most probe numbers exist only as script output. Only two CSVs are saved, so I could check them only where the Opus
  data agrees. The `pack_card` point is supported by code: jackdaw encodes pack Jokers, Tarots and Planets as
  face-down playing cards (`scripts/shop_view.py:4-6`). The 49% energy share is unverified.

**Opus (`OPUS_REPORT.md`).**
- Line 164: "Check that `--resume` accepts a new learning rate". It does not. B needs a code change and one review
  round, the same as B2.
- Line 164: the pass bar of 0.15 ante per 1M over 5-10M in 2 of 3 copies. A2's own copies gained 0.051 / 0.042 / 0.048
  over 5-10M (measured). The bar rests on A2's 3-6M rate at a matched ante, earned at about 3.5 times B's learning
  rate. B would probably fail even if rank 1 were partly right, and line 164 says a fail would not clear rank 1. So
  neither outcome decides anything.
- Line 56: "Hand play lacks menu context". v3.1's hand head does take each slot's five menu channels
  (`scripts/v31_policy.py` docstring). What is missing is a summary of the menus in the trunk. Zeroing menus in A2,
  which trained with them, takes the network outside the states it learned on.
- Line 62: "8-14% less" leaves out High Card (-0.10 on a median of 0.235, about 43%).
- Line 105 and 161: N1 is a descriptive comparison at matched strength. It cannot separate rank 1 from rank 2.
- Line 112-116: "Larger parameter steps" ruled out. Adam makes this close to automatic at equal learning rates, so
  ruling it out adds little.
- Correct catch at line 32: the launch log row B15 swaps A2's s1 and s3 (126 / 149 / 133). The files say 133 and 126.

## 3. My ranked explanation

These are not exclusive. Each confidence is the chance that the item is a major contributor.

1. **Shop and blind-select decisions get the game state only through a shared, diluted trunk.** There is no direct
   shop context, and `global` and `v3` enter about 3.4 times smaller. This fits where the gap sits: Antes 1-3 match,
   and the loss opens at Ante 4+, where money and the build decide. It also fits the weaker shop habits and half the
   xMult and Polychrome jokers. Against it: the trunk-input numbers are s1 only, and v3.1 led at 1-2.25M with the
   same gap. **Medium, about 50%.** (measured mechanism, inferred link)
2. **Latent growth makes each update about 3 times larger and more fitted to its own batch.** **Low to medium, about
   30%.** The timing and the 5-10M progress argue against it as the first cause. (measured mechanism, untested link)
3. **Boss-specific hand play,** The Needle above all. This may be part of item 1, since the Boss's rule reaches the
   trunk through the diluted `global`. **Low to medium, about 25%.** (measured behaviour, inferred cause)
4. **Copy habits** (s1 does not sell, s2 does not skip). They explain the spread between copies, not the gap. High
   confidence for the spread. (measured)
5. **Ruled out:** code bugs, the critic, the slow start, hands above 8 cards. High confidence. (measured)

## 4. What next

For each option: which result would change the owner's next decision, and at what cost?

- **Neon v3.1b (about 8 changes, 15M gate).** A pass would not say which change helped. A fail would not say which
  change hurt. Only two fixes have independent support from both reports: a LayerNorm on the latent, and direct shop
  context. Width, the tanh swap, splitting `key_emb`, pooling and dropping `pack_card` each rest on one report. The 15M
  gate (at least 30 against at most 20 of 600) has a 10-game grey zone. At 390 steps/s, 15M takes 10.7 hours, longer
  than the 9-hour window, unless the speed guess holds. **Not now.**
- **Opus B (resume at learning rate x0.33).** Not runnable without a code change. As set, its pass bar decides
  nothing. It also tests the learning rate rather than a design fix, and it inherits the habits formed by 5M.
  **Not as written.**
- **Stay on A2.** Yes. This is the plan's path: Week 4 extends or improves the winner, and Week 5 runs Ablation C on
  it. Note that +20M runs at the floor learning rate of 3e-5. A new schedule hits the same `--resume` refusal.
- **Optional, one bounded entity-network test (my recommendation if the owner wants one).** Two arms trained from
  scratch with A2's recipe and seeds, each with one change:
  - **L:** a LayerNorm on the trunk output.
  - **S:** A2's direct shop context.

  Cost: a daytime build and one review round, then about two thirds of a night for 2 arms x 3 copies x 5M (guess, from
  the brief's rate), plus minutes for the 5M curve points.

  **Stop rule at 5M.** An arm passes only if both hold:
  - training ante is at least 3.65 in 2 of 3 copies (v3.1's copies were 3.41-3.46, A2's 3.70-3.91; measured);
  - on the 600 curve games, at least 30% beat the Ante 5 Boss (v3.1 24.3%, A2 35.3%).

  If neither arm passes, close the entity network for this phase. If one passes, extend it to 15M, about two thirds of
  a night more. Go on to 30M only if it wins at least 25 of 600 at 15M (v3.1 won 9, A2 37). Combine fixes only after
  each has passed alone.
- **Two-step Tarot targeting.** Not on v3.1. Put it after the base is settled, on A2. On A2 the second step needs a
  per-card encoder, which is itself an architecture change. Before building it, count Tarot offers and targeting
  chances in A2's records (seconds). A2 opened 0.18 Arcana packs per game. The environment half can be built in the
  daytime meanwhile.

## 5. What could mislead the owner

- Neon's headline, "did not fail at playing poker hands", rests on Ante 1. The Needle data says otherwise late on.
- "Primary cause" and "confirmed" for saturation (Neon). Saturation was below A2's when the gap opened.
- "Cash-blind" and the 9-to-3 "regression" (Neon). The first comes from a probe that leaves the AFFORD flags fixed.
  The second is noise.
- "Effective step 3x" (Opus) reads like a second finding. It restates the KL ratio.
- The Opus B pass bar looks principled but sits above A2's own rate over the same steps.
- Two Ante 5 figures with different denominators (section 1).
- Neither report ran training. Every cause in both is inferred.
