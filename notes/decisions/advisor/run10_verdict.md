# Advisor note: run10 verdict (read 24 Oct 2026)

Evidence: `data/jackdaw_ca0c061/per_seed.csv` (recomputed here with plain Python, no project code), `notes/decisions/run10_verdict.txt`,
`notes/decisions/run10_preregistration.md`, amendment 4 (`run09_campaign.tsv`), `teacher01_preregistration_DRAFT.md`, `handoff.md`,
and my seed notes (`run10_s1.md`, `run10_s2_stop.md`, `run10_s5.md`, `run10_s6.md`). No new compute beyond the CSV.

## 1. The rule was applied as frozen

My recomputation matches the verdict file line for line: seeds (1, 3, 4, 5, 6) as amendment 4 fixes them, partners J = ((K-1) mod 3)+1
(run07_s1, s3, s1, s2, s3), 300 panel seeds each, paired mean with 1.96 x sd / sqrt(300): +0.17 [-0.27, +0.61], +0.38 [-0.05, +0.81],
-0.07 [-0.48, +0.34], -0.03 [-0.42, +0.36], +0.19 [-0.22, +0.60]. No CI is above zero, none below: **no measured difference**, five
completed seeds, one stopped seed (seed 2) reported beside it and counted against robustness (1 stop in 6 against 0 in 8 run07-recipe
seeds). Gates passed on every seed (0 unexplained mismatches, arm A identical). Nothing was dropped, re-run or re-read.

## 2. The pooled reading, and what it licenses

- Five per-seed differences: mean +0.13, sample sd 0.18. Pooling the 1,500 paired games gives +0.13 +/- 0.19, but that treats
  games as independent and they are not: differences of seeds sharing a partner correlate at 0.54 (s3, s6) and 0.56 (s1, s4),
  and any two copies' raw blinds on the same panel seed correlate at 0.63-0.69 (run10 vs run10, run07 vs run07, run10 vs run07).
  The panel game decides most of the outcome, the copy little; 1,500 is not the effective n.
- The honest pooled number: per panel seed, mean of the five run10 copies minus mean of the three run07 copies, **+0.07 +/- 0.23**
  (11.51 against 11.44). Per seed against the run07+C mean: -0.06, +0.31, -0.31, +0.27, +0.12 (CIs 0.31-0.36).
- Licensed: "run10 with C lands where run07 with C lands; a true effect above about +0.3 per panel seed is unlikely." Not licensed:
  "run10 is +0.13 better" (the sign is not established) or "the recipes are equal" (an effect of +0.2 is not excluded).
  Lookahead + C stays +1.58 over the run10 copies' mean (13.09).
- Amendment 4's count: say 1 of 6 against 0 of 8 as counts; they do not separate the two rates. Seed 2's loop did not recur.

## 3. What the entry must say about "through better discards"

The hypothesis had two halves. The first, "beats run07 + C per panel seed", is answered: no. The second, "through better discards",
is **not yet tested** and the entry must say so, dated, rather than infer it either way from the panel:
- Established now: the feature was learned (five final weight pairs 0.96-1.19 / 1.02-1.33, play weights 6.0-6.3; readout 5 reads
  "used", not "ignored"); on seeds 1 and 4 a decision pass showed the discard *choice* moved toward lookahead keep-sets (75% and 50%
  against run07's 30%) while the play-or-discard *timing* did not (57-59% discard rate at firing states for all three), `run10_s1.md`.
- Pending, each with the question it answers: mechanism diagnostic (readout 1: did bad discards fall and plays-with-a-better-discard
  fall; the only readout that can say what the feature did to play), board-matched on run07+C's 893 fatal blinds (does run10 survive
  the boards run07 died on), failure bands (where runs end), 2M + C (is the band reached by 2M, that is, is it a steps problem),
  sampled rows (is greedy hiding a sampled difference), overflow count (readout 7, the 640-slot no-op's gate).
- The sentence to avoid: "better discards did not help". The supported sentence: "the feature changed which cards are discarded and
  the panel did not move; whether it changed discard quality is readout 1's question, open at the time of writing."
- The two no-ops rode along without visible cost: the five run10 copies spread 11.14-11.76 (sd 0.26) against run07's three
  11.21-11.74 (sd 0.27), so seed-in-prefix's deal variance did not widen the spread at this resolution.

## 4. teacher01 and the open decisions

run10 strengthens the draft's premise, not its design: a third hand-play feature change landed in the 11.1-11.8 band, and the
copy-to-copy correlation above says the policy class plus PPO is what the band measures. Two changes I would make before freezing:
- **Three student seeds, K = 1, 2, 3**: each then has its own run07 partner, which removes the shared-partner correlation that
  made two of run10's five CIs half-redundant. Five seeds would re-create it. This settles the first open decision.
- **Add the copies-mean readout** (per panel seed, mean of students minus mean of run07 copies, and against run10's five) as a
  pre-registered secondary; it is the number a reader will want and it should not be invented after the fact.
- Fine-tune as a follow-up and one shared ~30k dataset: unchanged from my earlier comments; nothing in run10 bears on them.
- **The 5M-to-10M option** (handoff): wait for readout 6. If run10@2M + C is already inside the band, steps are not what the band
  is made of and the option has little to offer; if 2M + C sits well below, the option is worth a pre-registration of its own.
