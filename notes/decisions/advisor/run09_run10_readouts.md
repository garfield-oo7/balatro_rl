# Advisor note: run09 and run10 secondary readouts (read 24 Oct 2026)

Evidence: `logs/shop_panel_run10_2M.log`, `data/jackdaw_ca0c061/eval_summary.csv` and `per_seed.csv` (greedy and sampled rows,
paired differences recomputed here), `notes/decisions/hand_play_ca0c061_run07_s{1,2,3}.txt` and `run10_s{1,3,4,5,6}.txt`,
`data/jackdaw_ca0c061/board_matched_run09m/summary_run07_fatal.txt` and `board_matched/summary_run07_fatal.txt`. No new compute.
One correction to the campaign log first: the diagnostic calls `env.reset(seed=100000+k)`, and jackdaw's explicit seed overrides
the DIAG prefix, so its 50 games are panel seeds 100000-100049 with the model's own shop (run07_s1's and run10_s1's per-game blinds
match `per_seed.csv` exactly). Same games for both recipes, so the comparison holds; the row's "not panel seeds" is wrong in effect.

## 1. Readout 6, 2M + C: steps mattered to 5M, with a shrinking slope

2M + C: 10.87 / 11.17 / 11.24 / 10.91 / 10.93 (mean 11.02); final 11.38 / 11.76 / 11.14 / 11.71 / 11.56 (mean 11.51); same games,
so the per-seed gains are +0.51 / +0.59 / -0.10 / +0.80 / +0.63, about +0.5 (plain gained about +0.8 over the same span). The 2M
models were not yet in the band; run09m's 2M + C were 11.12-11.36 and run08's 10.97-11.07, all converging from below. So the
band is not reached by 2M, and the question for 5M-to-10M is the slope: training blinds rose about +0.1 per 1M between 4M and
5M (bins in `run10_s5.md`, `run10_s6.md`) against +0.5 under C for the 2.5x from 2M to 5M. An honest expectation for a 2x
continuation is +0.1 to +0.3 under C, which a paired 300-seed CI of about 0.45 cannot establish. Verdict on the option: not
nothing, but low yield for about 14 hours per seed; run it after teacher01 if at all, two seeds, paired against the same seed's
own 5M model, rule "both CIs above zero".

## 2. Readout 1, the mechanism: the pre-registered discard metrics did not move

Per model, run07 s1 / s2 / s3 then run10 s1 / s3 / s4 / s5 / s6 (50 games, about 1,100 plays and 570-660 discards each):
- best combo on offer: 68 / 66 / 69%; 64 / 66 / 67 / 67 / 69%.
- discards per blind: 1.33 / 1.23 / 1.46; 1.41 / 1.38 / 1.34 / 1.33 / 1.34.
- discarded while holding a clearing hand: 2 / 3 / 2%; 3 / 3 / 1 / 2 / 4% ("near zero" holds).
- played a non-clearing hand with discards and hands to spare, share of plays: 41.4 / 43.0 / 37.7% (mean 40.7); 41.6 / 44.5 /
  39.7 / 48.9 / 43.8% (mean 43.7). The pre-registered direction was *fewer* such plays; the observed difference is +3 points the
  other way, inside the across-seed spread (run07 sd 2.7, run10 sd 3.5 points), so not a measured change either.
- The discard-size reading: 2-to-4-card discards are 24 / 64 / 60% of run07's discards and 47 / 77 / 77 / 58 / 74% of run10's.
  The retraction was right: run07's own seeds span 40 points, so three against five cannot separate the recipes (means 49 against
  67, sd 22 and 13). It is a hint consistent with seed 1's decision pass (discards land on keep-sets), not a measurement.

What readout 1 licenses for "through better discards": the feature changed *which* cards are discarded (seed 1 and 4 decision
passes) and none of the four pre-registered quality metrics moved, the timing metric least of all. The entry can now close
the second half of the hypothesis: not supported by the mechanism readout, with the caveat that 50 games per model resolve
about 5 points on a 40% share across seeds. The lookahead's values on these four metrics do not exist and would anchor them.

## 3. Sampled rows: nothing, and one thing ruled out

Every model loses about one blind when sampled (own sampled minus greedy: run07 -1.00 / -1.17 / -1.04, run09m -0.43 to -1.41,
run10 -0.87 to -1.31). Paired sampled against run07_sJ sampled: run09m +0.16 / +0.46 / +0.28 / +0.06 / -0.14, run10 -0.04 / -0.28 /
-0.46 / +0.10 / -0.13, CIs 0.42-0.47; one of ten intervals excludes zero (run10_s4, -0.46 +/- 0.44), as chance would give. Ruled
out: greedy evaluation hiding a sampled gain for either recipe. Not ruled in: the mild run09m-above, run10-below pattern (about
0.3 apart pooled, with the partner correlation from the verdict note). Entropy at 5M is the same for both families (-0.9 to
-1.05), so there is no training-side reason to expect run10 to sample worse.

## 4. run09 arm B board-matched: entry 31 should conclude "same hand play on the same boards"

On run07 + C's 893 fatal blinds, run07 -> run09m: greedy 31.1 -> 30.7% (-0.4 +/- 1.9), sampled 23.9 -> 23.8% (-0.0 +/- 0.8), rule
44.4 -> 45.8%; every ante band inside its CI; per-player greedy 28.1-31.9% against run07's 28.1-33.9%. run08's pass had the same
greedy (+0.2 +/- 2.4) but lost 2.4 +/- 1.1 points sampled (-5.1 on run07_s1's boards); run09m does not. Conclusion for entry 31:
arm B's "no measured difference" on the panel holds at the board level too, greedy and sampled, and run09m is a cleaner copy of
run07's hand play than run08 was. The 893 boards and the panel agree; there is no hidden board-level gain to look for.

## 5. teacher01

Two additions to the verdict note's suggestions, nothing withdrawn. (a) Pre-register readout 1's four metrics for the students
*and for the lookahead on the same 50 games*: the "plays with a discard to spare" share is the timing lever the teacher route
targets, and without the teacher's own number the student's cannot be read. (b) Record sampled rows for the students beside
greedy: a cloned policy is a distribution, and section 3 shows sampled and greedy can disagree by a blind. The 2M + C readout
does not change the fine-tune plan (a clone starts from a different place than PPO at 2M); keep the fine-tune as a follow-up.

## Addendum (run10 board-matched, 24 Oct 2026)

Evidence: `data/jackdaw_ca0c061/board_matched_run10/summary_run07_fatal.txt` (893 fatal blinds, self check 0, cross-recipe replay
check 3,870 of 3,870), against `board_matched_run09m/` and `board_matched/` (run08). No new compute.

**Hypothesis.** The fatal blinds are where run07 + C died, mostly boards where no play clears and the discard decides, so this is
the readout where "better discards" would show first. It does not: greedy 31.1 -> 31.2% (+0.1 +/- 1.9), rule 44.4 -> 44.4%,
every ante band inside its CI (A4 +2.2 +/- 3.5, A6+ -3.4 +/- 3.7), per player 29.3-32.9% against run07's 28.1-33.9%. Three
readouts now say the same thing from three sides: the panel (no measured difference), the discard metrics (unchanged), and the
boards run07 lost (cleared at the same rate). The feature's card-choice change does not convert into clearing those boards.

**The sampled -1.0 +/- 0.9.** Across blinds it touches zero; across players it is weaker than it looks. The run10 side averages
five players (sampled 21.8-23.3%, sd 0.6) and the run07 side three (22.9 / 23.0 / 25.8%, sd 1.7, pulled by run07_s2, the strongest
copy); seeds 4-6 also play all 893 blinds, including run07_s2's hardest set (20.5% sampled), while run07's own copies skip their
own blinds. A player-level comparison (1.2 points, five against three) does not separate the recipes. It is the same hair-below
pattern as the sampled plain rows (run10 -0.16 mean against run07_sJ) and sits between run08 (-2.4 +/- 1.1, players 20.7-22.7%)
and run09m (0.0 +/- 0.8, players 22.7-25.3%). Report it as a direction seen twice, not a result; a reason would need a decision-level
look at where sampled mass goes with 218 biased discard slots, which nothing recorded can give.

**Entry 32 should conclude:** run10 + C neither beats run07 + C per panel seed nor clears more of the boards run07 died on, greedy
or sampled; the discard feature was learned and used, moved which cards are discarded, and did not move any pre-registered quality
metric or outcome. Both halves of the hypothesis are answered, the first by the verdict rule and the second by readouts 1 and 2.
The replay gate (3,870 of 3,870, 0 forced steps) belongs in the entry: it is what makes a 640-slot player's result on a 500-slot
game's boards trustworthy. Failure bands (readout 3) and the overflow count (readout 7) remain to be added when the run finishes.

## Addendum (failure analysis, the last readout; 24 Oct 2026)

Evidence: `data/jackdaw_ca0c061/failure_analysis/summary_run10.txt`, `summary.txt` (run07), `summary_run09m.txt`, and one pass over
the per-game rows `run{07,09m,10}_s*+shopC.csv` (deaths only; small script, not committed).

**1. Nothing beyond noise, and the unused discards are the one number worth a sentence.** Bands, run10 / run07 / run09m: in reach
63 / 65 / 62%, weak board 33 / 31 / 34%, lookahead clears 58 / 59 / 57%, best combo in the fatal blind 35 / 38 / 36% (per seed
30-42 against 36-41), clearing combo offered and missed 10 / 8 / 9%, Serpent 69 / 76 / 73%. Discards left unused in the fatal blind:
0.71 / 0.57 / 0.56, which is a share of deaths that end holding discards, 24% / 19% / 19% (run10 seeds 21 / 25 / 29 / 33 / 13%,
run07 27 / 21 / 10%, run09m 15-22%), with 2.9-3.1 unused when they do; every death is a hands-exhausted death. Across seeds the
5-point difference is inside the spread (run10 sd 7.6 points, run07 8.6), so not measured; but it is the same direction as readout
1's "played with a discard to spare" (+3 points), and the opposite of the pre-registered one. Read it as: the feature did not make
the networks spend their discards, if anything the reverse. The rows also size the lever: deaths holding discards score 0.76 of
the target against 0.56 for the rest, are in reach 73-75% against 59-63%, and the lookahead clears 65-81% of them against 48-58%.
About a quarter of that set is The Needle (one hand, so the discards were moot) for every recipe (21-31%). Readout 7: 2 table cuts in 1 of 1,500
panel games; the pre-registration's "never" is 0.07% of games, which is the no-op it promised.

**2. Entry 32, final paragraph.** run10 gave the Discard slots the lookahead's depth-one estimate as a per-slot value and logit bias.
The feature was learned and used (five weight pairs 0.96-1.19 / 1.02-1.33), moved which cards are discarded toward lookahead keep-sets
(seeds 1 and 4, decision passes), and moved nothing that was pre-registered to move: against run07 + C per panel seed, five CIs
all straddle zero (no measured difference; +0.07 +/- 0.23 as a mean of copies against a mean of copies); on run07's 893 fatal boards
the same clear rate, greedy and sampled; the four discard-quality metrics unchanged, the timing metric 3 points the wrong way;
failure bands and unused discards the same or a little worse; one seed of six stopped (a shop habit, not the feature). The two
no-ops were no-ops (2 cuts in 1,500 games; across-seed spread 0.26 against run07's 0.27). The hypothesis "beats run07 + C through
better discards" is answered no on both halves. What stands: the gap to the lookahead + C (13.09, +1.58 over the run10 copies)
is in *when* to discard and play, which no per-slot feature has reached; a quarter of the networks' deaths end holding discards
that the lookahead would have spent, and it clears about 70% of those boards.

**3. For the teacher01 hand-off.** Carry the lever as a pre-registered student readout: share of deaths holding discards and the
lookahead's clear rate on them, for the student, run07 and the lookahead + C itself (its failure analysis does not exist and
would anchor the number). It is the quantity a teacher that supplies whole decisions should move first, and the one run10 did not.
