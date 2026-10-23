# Advisor note: run10 seed 6 finished training (read 24 Oct 2026, training side only)

Evidence: `data/training_curves.csv` (run10_s1/s3/s4/s6 complete to 5.0M, s2 to 1M, s5 to 438k; run09m_s1-5),
`logs/run10_s6.log` and `logs/run10_s6.resume.log`, `scripts/train_ppo_baseline.py` (`--resume`, line 303-334),
jackdaw `env/balatro_env.py` line 83-101, `notes/decisions/run09_campaign.tsv` amendments 3-5. No panel numbers for
seed 6 exist yet; nothing here predicts them beyond the band earlier seeds set. Binned means are mine (500k and
100k bins over the CSV's per-iteration points), computed in this session, not committed.

## 1. Seed 6 is healthy and comparable

**Curves sit on top of seeds 1, 3, 4.** Last 500k bin (4.5-5.0M), order s1 / s3 / s4 / s6: training blinds
6.63 / 6.79 / 6.64 / 6.61; entropy -0.96 / -0.91 / -1.02 / -1.02; explained variance 0.66 / 0.69 / 0.66 / 0.66;
approx_kl 0.0101 / 0.0098 / 0.0100 / 0.0097; clip 0.076 / 0.076 / 0.078 / 0.078; truncations 0 everywhere;
dead ends cumulative 1 / 2 / 0 / 0 (the campaign row's "dead ends 0" is true of seed 6, not of seeds 1 and 3; one
or two in 5M is nothing). Seed 6 was the slowest starter (1.72 blinds in 0-500k against 1.78-1.87; 3.83 in
0.5-1.0M against 3.97-4.08) and caught up by 1-2M (5.23 against 5.05-5.40). Over the last 250k it is lowest of the
four, 6.60 against 6.70-6.82, with a within-seed sd of 0.25 on the 100-episode means; training rank did not predict
the panel rank for seeds 1, 3, 4 (training 6.63 / 6.79 / 6.64 gave plain 7.70 / 7.76 / 7.59), so read it as noise.

**Seed 2's warning signs are absent.** Same bin: OpenBooster 1.6% (others 1.6-2.6%; seed 2 at 1M was 5.2%),
PickPackCard 1.6% (1.6-2.6%), Reroll 1.5% (1.0-3.8%), BuyCard 9.4% (8.6-9.3%), SellJoker 1.3% (0.9-1.5%); there is
no `sells` metric in the CSV, SellJoker share is what exists. Every run10 seed drifts late toward fewer rerolls and
more pack opens (Reroll 3.0-4.0% at 1-2M to 1.0-3.8% at the end), and so do run09m's five seeds (Reroll 2.9-4.3% at
2.5-3.0M to 0.8-4.1% at the end, OpenBooster 0.8-2.6%), so the drift belongs to the recipe family, not to the
discard menu. run07's own share curves were never exported, so that comparison stops at run09m.

**The resume (3.50M) left one visible seam, and it is small.** Mean of the last 10 points before against the
first 9 after: blinds 6.33 / 6.40, explained variance 0.661 / 0.661, approx_kl 0.0094 / 0.0092, clip 0.077 / 0.075,
every action share within 0.002, discard weights 0.854 / 0.863 (Adam state and weights load from the zip; the
constant lr has no schedule to reset). The seam: entropy steps from about -1.00 (3.40-3.52M) to about -0.91
(3.52-3.62M) and Reroll from 3.2% to 4.0% in the same 100k, then both wander back. Seeds 1 and 3 sit at -0.90 to
-0.96 in that window without a resume, so it is inside the family's range; whether the step is the re-seeded stream
or ordinary drift the data cannot say. **What the resume changed:** jackdaw's `_episode_count` restarts at 0 in a
fresh env, so after the resume each worker was dealt `TRAIN6x<w>_0, _1, ...` again, the deals it saw in roughly its
first 0.5-1M steps (my estimate: about 63 episodes per 4,096-step iteration at 3.5M gives about 2,900 episodes
per worker in the last 1.5M; early episodes were shorter, so the same count covered fewer steps then), now played
by a mature policy. Deck and shop
seeds repeat; the games do not, because the policy differs. Not a leak toward the panel (prefix EVAL), and amendment
5 covers it; the write-up should say "replayed its early deals", not "fresh deals", for seeds 5 and 6.

## 2. The discard weights

Seed 6's 5M weights are 1.19 / 1.22 (`menu_w_discard_p` / `_ratio`); seeds 1 / 3 / 4: 1.13 / 1.33, 0.99 / 1.12,
1.00 / 1.02. Seed 6 is highest on p by 0.06 and second on ratio (seed 1 leads by 0.11). All four are still rising at
5M (+0.07 to +0.26 per 1M over the last 1M), with the play weights at 6.1-6.3, five times larger. The spread across
seeds is about 20% of the value and the three evaluated seeds order as s1 > s3 > s4 on weight and s3 > s1 > s4 on the
paired difference (+0.38 / +0.17 / -0.07, `eval_summary.csv`): no monotone relation on three points, and seed 1's
decision pass (note run10_s1) already showed that following the feature further moves card choice, not blinds.
A weight's size is also not usage: p is 0-1 and ratio 0-3, so a 20% larger weight shifts a discard logit by at most
about 0.5, against play biases near 6. **Expectation from this alone:** nothing. Expect plain near 7.6-7.8, +C in the
11.1-11.8 band, and a paired difference against run07_s3+C (11.38) inside +/-0.4 with a CI of about 0.43. Readout 5
reads "used" for all four completed seeds; "ignored" (weights near zero) is excluded.

## 3. For the verdict write-up

1. **Two of five differences share a partner.** By K: seed 3 and seed 6 both pair with run07_s3+C; seed 1 and 4
   with run07_s1+C (11.21, the lowest copy); seed 5 alone with run07_s2+C (11.74, the highest). The five CIs are
   not five independent tests: partner noise is shared within a pair, and seed 5 faces the strongest partner. Report
   the rule as written and, beside it, each run10 seed against the run07+C mean (11.44) as a non-gating readout.
2. **Amendment 4's robustness count:** 1 stop in 6 run10 seeds against 0 in 8 run07-recipe seeds. State it as a count
   and say it is not a measurable difference (1/6 against 0/8 cannot separate the two rates); it counts against the
   recipe by rule, not by evidence of a mechanism, and seed 2's loop did not recur in seeds 4 or 6.
3. **The pre-registered discard mechanism readout (1) is still the only thing that can say *why* the panel moved
   or did not;** the weights cannot. Keep it in the entry even when the verdict is "no measured difference".
4. Seed 5 is not read here: its CSV export stops at 438k (healthy there: blinds 3.03 in 300-440k against 2.58-2.80;
   OpenBooster 0.5%, Reroll 2.1%, BuyCard 7.1%). Re-export both seeds' curves before the entry and repeat the resume
   seam check for seed 5 (resumed earlier, at 3.15M, 1.85M steps replayed).
5. Training-side gates for seed 6: no stop rule touched (1M blinds 3.8-4.4 against 3.0; KL and clip never near
   0.02 / 0.15; entropy never toward 0; truncations and dead ends 0). Nothing here argues for dropping or
   re-running the seed.

Plan unchanged: read the seed 6 panel, finish seed 5, verdict, then teacher01.

## Addendum (seed 6 evaluated, 24 Oct 2026)

Evidence: `logs/shop_panel_run10_s{1,3,4,6}.log`, `data/jackdaw_ca0c061/eval_summary.csv` and `per_seed.csv`
(paired rows recomputed here, 300 seeds each). No new compute.

**1. Seed 6 is another copy of the same model.** Plain 7.63 +/- 0.37 (s1/s3/s4: 7.70 / 7.76 / 7.59), 2M checkpoint
6.75 (6.95 / 6.79 / 6.88), +C 11.56 +/- 0.48 (11.38 / 11.76 / 11.14), C minus A +3.93 +/- 0.55 (+3.68 / +4.00 /
+3.55). Ante histogram under C: 145 of 300 games reach Ante 5+ (s1 144, s3 145, s4 129), Ante 7+ 14 (14 / 17 / 11),
wins 2 (3 / 5 / 2; run07_s3+C 2). Under C every per-visit shop readout is C's own and identical across seeds
(3.65-3.67 purchases, 0.52-0.53 swaps, 0.07-0.08 exceptions per visit). The one place the seeds differ is their own
shop in arm A: seed 6 enters with $17.0 and buys 0.84 per visit, between seed 4 ($20.2, 0.38) and seed 3 ($8.1,
2.90); it is not the outlier. Against run07_s3+C: ahead 94, behind 87, tied 119 (the most ties of the four).

**2. The verdict is already "no measured difference"; seed 5 cannot change it.** The four CIs: s1 [-0.27, +0.61],
s3 [-0.05, +0.81], s4 [-0.48, +0.34], s6 [-0.22, +0.60]. IMPROVES needs all five above zero and seed 4's is not;
WORSE needs all five below and none is. Whatever seed 5 scores, the rule reads "no measured difference". Seed 5 can
still change two things: the robustness count under amendment 4 (a second stop or a collapse makes run10 "less
robust than run07"; a healthy finish leaves it at 1 stop in 6) and the pooled reading. For the record, a seed 5
CI above zero against run07_s2+C (11.74) needs about 12.2 with C, above the 11.1-11.8 every PPO model has reached.

**3. For the write-up.** (a) The paired differences are partner-driven: per-seed differences of the two seeds sharing
run07_s3+C correlate at 0.54 (s3, s6), the two sharing run07_s1+C at 0.56 (s1, s4), and seeds with different
partners at 0.06 (s1, s6). Against the three-copy run07+C mean the four seeds read -0.06, +0.31, -0.31, +0.12
(CIs 0.31-0.36), which is the honest picture: a spread of run07-sized copies around run07's level. Give that
reading beside the rule. (b) Four seeds at 11.14-11.76 with C and three run07 copies at 11.21-11.74 are one band;
say so rather than ranking seeds. (c) The gates (0 unexplained mismatches, arm A identical) passed for all four;
list them once. (d) The mechanism diagnostic (readout 1) remains the only readout that can say what the feature did
to play; the panel cannot, and the entry should not infer "better discards" from +0.19.
