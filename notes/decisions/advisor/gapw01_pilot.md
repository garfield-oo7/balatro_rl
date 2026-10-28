# Advisor round: the gapw01 lambda pilot (29 Oct 2026)

Same advisor as the draft review; no part in the pilot. Read: the frozen pre-registration (commit 7874cc7), the
gapw01 log rows from 15:27Z to 16:56Z, `data/gapw01/batch2_gapw01_l{5,15,45,135}_s1.json`,
`agreement_gapw01_l*_s1.json`, `batch2_slot01_s1.json`, `runs/gapw01_l*_s1/bc_log.json`. Diagnostics at 1 core while
the panel ran: a bit-exact reproduction of epoch 1 of the L=5 and L=45 clones (same frozen command with `--epochs 1`,
about 1 min each, deterministic on 1 thread: held-out share lost 0.244 / exact 0.415 and 0.194 / 0.398, the logged
values) and their batch-2 readouts (`/tmp/gapw01_review/l{5,45}_ep1`, `b2_l{5,45}_ep1.json`). No panel tool run,
nothing under `data/` or `runs/` touched.

## 1. The pilot numbers and the choice: correct per the frozen rule

| L | batch-2 share lost (head-on / off) | discard share | exact | non-tie | 0.4+ bin error | kept epoch |
|---|---|---|---|---|---|---|
| slot01_s1 | 0.311 (0.271 / 0.040) | 0.251 | 0.521 | 0.363 | 0.40 | 16 |
| 5 | 0.285 (0.235 / 0.050) | 0.275 | 0.519 | 0.367 | 0.36 | 16 |
| 15 | 0.263 (0.231 / 0.032) | 0.286 | 0.514 | 0.359 | 0.28 | 16 |
| **45** | **0.236 (0.186 / 0.050)** | 0.313 | 0.499 | 0.366 | 0.27 | 13 |
| 135 | 0.244 (0.188 / 0.056) | 0.320 | 0.475 | 0.353 | 0.30 | 50 |

Teacher discard share on batch 2: 0.247. Every figure in the log rows matches the JSONs. The rule (lowest batch-2
share lost among clones with discard share at or below 0.40) picks L=45; the boundary clone at 135 was run and is
the last point, as frozen. The gate passes: 0.236 is 0.075 below slot01_s1, about 5 bootstrap sd (0.014); the
lowest-of-four bias is about -0.012, so an unbiased reading is near 0.25, still under 0.26. Two things to say in the
write-up: the 45-versus-135 difference (0.008) is below one sd, so the choice between them is the rule, not evidence;
and the dose-response is monotone from 5 to 45 and flat after, so the term does what it says and 45 is near the
ceiling of what this loss buys at the kept epoch. L=135 also tripped two watches (kept epoch 50; exact 0.475, 0.046
below slot01_s1), consistent with the clip-rescaling mechanism noted in the recipe: a large term starves the
cross-entropy and the exact-agreement peak drifts late and low.

## 2. The epoch-1 minimum is a metric artefact: an under-fit model that over-discards

The per-epoch held-out share lost is noisy. From epoch 10 on it has an epoch-to-epoch sd of 0.027 to 0.036 at every
L (means 0.327 / 0.287 / 0.257 / 0.239 for L 5 / 15 / 45 / 135), so the minimum of 70 such values sits about 2.4 sd
below the mean by chance alone: predicted 0.250 / 0.201 / 0.189 / 0.174, observed 0.244 / 0.201 / 0.194 / 0.142.
Three of the four minima are exactly what noise predicts. The L=135 minimum at epoch 16 (0.142) is lower than that,
and at that epoch exact agreement dropped to 0.404 from 0.449 the epoch before: an over-discarding epoch.

The reproduced epoch-1 checkpoints settle what the minimum is, on batch 2 (5,774 non-ties, sd 0.014):

| model | batch-2 share lost | discard share | exact | kind right | teacher-discards error by bin | teacher-plays error by bin |
|---|---|---|---|---|---|---|
| L=45 kept (epoch 13) | 0.236 | 0.313 | 0.499 | 0.812 | 0.31 / 0.19 / 0.16 / 0.28 | 0.35 / 0.29 / 0.30 / 0.20 |
| L=45 epoch 1 | 0.212 | **0.457** | 0.408 | 0.723 | 0.15 / 0.10 / 0.11 / 0.21 | **0.62 / 0.52 / 0.54 / 0.32** |
| L=5 kept (epoch 16) | 0.285 | 0.275 | 0.519 | 0.750 | 0.38 / 0.27 / 0.25 / 0.44 | 0.29 / 0.22 / 0.22 / 0.17 |
| L=5 epoch 1 | 0.290 | 0.360 | 0.438 | 0.750 | 0.30 / 0.23 / 0.23 / 0.33 | 0.47 / 0.42 / 0.41 / 0.17 |

(Bins 0-0.1 / 0.1-0.2 / 0.2-0.4 / 0.4+.) For L=5 the epoch-1 "minimum" vanishes on batch 2 (0.290, no better than
the kept epoch): pure held-out noise. For L=45 it is partly real (0.212 against 0.236) but the model behind it
discards on 46% of hand decisions against the teacher's 25%, gets the kind wrong on 52 to 62% of the decisions where
the teacher plays, and agrees exactly on 41% of decisions against 50%. It scores well on the share-lost metric because
the metric cannot see over-discarding: the teacher's discards carry most of the gap (discard is better on 73% of
non-ties and holds the big gaps), while the decisions where the teacher plays have small gaps, so a model that
discards too much loses little gap and a lot of game. The frozen clones' failure was over-discarding; this metric
would have rated them well.

**For the next experiment.** A kind-aware keep-best that selects on the raw share of gap lost would pick epoch 1 of
L=45, or models like it. If a kind-aware criterion is tried, it needs (a) a set larger than 44 games (the per-epoch
sd of 0.03 on held-out makes the argmin over 70 epochs meaningless; batch 2 is spent as the gate set, so this would
mean a third recording or a held-out share above 10%), and (b) a term for the plays: either the exact-agreement
criterion kept and the gap term added to it (select on exact minus c x share lost), or a hard bound on the discard
share (at most the teacher's plus 0.05) as the pilot's 0.40 bound did for the lambda choice. Without (b) the criterion
is gamed by discarding. The pre-registered reading ("a difference above 0.03 points to a kind-aware keep-best as the
next experiment") should be written up with this caveat: the difference is real only for L=45 and only 0.024 on
batch 2, and it is bought with over-discarding.

A second observation for the write-up: `kind_term` (unweighted) falls from 0.013 at epoch 1 to 0.0014 at epoch 70 for
L=45, while the held-out share lost is flat from epoch 10 (0.257 +/- 0.03). The term is fitted on the 4,733 training
decisions and stops generalising after about 10 epochs: the over-fitting risk the pre-registration named, now seen.

## 3. Exact agreement 0.499 against 0.521: inside the watch, and the trade behind it is visible

The drop (-0.022) is within the +/-0.03 watch, so nothing stops. What the by-kind table shows is the shape of the
trade, worth stating before the panel reads: the L=45 clone moved kind errors from the teacher's discards to the
teacher's plays. Where the teacher discards, the error fell in every bin (0.38 / 0.27 / 0.25 / 0.44 to
0.31 / 0.19 / 0.16 / 0.28); where it plays, the error rose in every bin (0.29 / 0.22 / 0.22 / 0.17 to
0.35 / 0.29 / 0.30 / 0.20). The discard share is 0.313 against the teacher's 0.247 (slot01_s1 0.251): about 6 points
of over-discarding, mild next to the frozen clones but the same direction. Scored-play agreement fell 0.81 to 0.76
and zero-menu play agreement 0.019 to 0.007: the clone also plays slightly worse when it does play. Non-tie
agreement is unchanged (0.366 vs 0.363): the kind is right more often, the exact slot within it is right less often.

What could go wrong on the panel from this: a discard spent where a clearing play was on offer (slot01_s1 died with
a clearing combo offered but not played in 11% of deaths; that share could rise), and blinds reached with the
discards gone. The pre-registered failure readout (deaths holding discards, unused discards per death) measures the
intended effect; the write-up should also report the "clearing combo offered but not played" share and deaths with
zero discards left, so the cost side of the trade is visible. Nothing to act on before the panel; the panel is the
test.

## 4. What I expect the panel gate to show (stated before it reads)

The term recovered a quarter of the lost gap on batch 2 (0.311 to 0.236, head-on 0.271 to 0.186). The proposal's
+0.3 to +0.8 was for a cut from 0.33 to 0.22 (a third). Scaled to what was achieved, and discounting for the
over-discarding and the small play-quality loss in section 3, my central estimate for gapw01_s1 + C minus slot01_s1 + C
is **+0.25 blinds, with a plausible range of -0.2 to +0.7**; the per-seed CI is about +/-0.5, so the observed mean
will scatter widely around any true value. Probabilities under that estimate: gate "go" (at or above +0.2) about
55%, "between" about 40%, "stop" (at or below -0.3) about 5%. The most informative companion figures: deaths holding
discards 53% to 40-45%, unused discards per death 1.54 to about 1.1, zero-blind games 7 to 10 or fewer. If the mean
lands between -0.3 and +0.2, I would recommend cloning seeds 2 and 3 anyway: the mechanism is proven on batch 2, the
verdict rule is a copies-mean CI the single-seed gate cannot anticipate, and the cost is two hours of box time.

## Claims to check

Batch 2: slot01_s1 0.311 (0.271 / 0.040), discard 0.251, exact 0.521, non-tie 0.363, 0.4+ error 0.40; L=5 0.285
(0.235 / 0.050), 0.275, 0.519, 0.367, 0.36; L=15 0.263 (0.231 / 0.032), 0.286, 0.514, 0.359, 0.28; L=45 0.236
(0.186 / 0.050), 0.313, 0.499, 0.366, 0.27; L=135 0.244 (0.188 / 0.056), 0.320, 0.475, 0.353, 0.30; teacher discard
share 0.247; non-ties 5,774; bootstrap sd 0.014; lowest-of-four bias -0.012. Kept epochs 16 / 16 / 13 / 50. Held-out
per-epoch (epochs 10-70) mean 0.327 / 0.287 / 0.257 / 0.239, sd 0.032 / 0.036 / 0.029 / 0.027, minima 0.244 / 0.201 /
0.194 / 0.142 at epochs 1 / 17 / 1 / 16; L=135 exact at epoch 16 0.404, epoch 15 0.449. Epoch-1 reproductions:
L=45 held-out 0.194 / exact 0.398, batch 2 share 0.212, head-on 0.192, discard 0.457, exact 0.408, kind right 0.723,
bins D 0.15 / 0.10 / 0.11 / 0.21, P 0.62 / 0.52 / 0.54 / 0.32; L=5 held-out 0.244 / 0.415, batch 2 0.290, head-on
0.273, discard 0.360, exact 0.438, kind right 0.750, D 0.30 / 0.23 / 0.23 / 0.33, P 0.47 / 0.42 / 0.41 / 0.17. Kept
L=45 kind right 0.812, D 0.31 / 0.19 / 0.16 / 0.28, P 0.35 / 0.29 / 0.30 / 0.20, scored play 0.764, zero-menu play
0.007; slot01_s1 kind right 0.832, D 0.38 / 0.27 / 0.25 / 0.44, P 0.29 / 0.22 / 0.22 / 0.17, scored play 0.81,
zero-menu play 0.019. kind_term L=45 0.0134 at epoch 1, 0.0014 at epoch 70. Discard better on 73% of non-ties;
slot01_s1 clearing combo offered but not played 11% of deaths; unused discards 1.54; zero-blind 7.
