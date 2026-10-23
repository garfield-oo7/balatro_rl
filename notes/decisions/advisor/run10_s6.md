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
