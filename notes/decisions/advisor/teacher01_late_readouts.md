# Advisor note: entry 33, section "Late readouts (27 to 28 Oct)" (read 28 Oct 2026)

Reviewed: `site/lab_notebook.html` entry 33 at commit 4113652; the summaries and all `*+shopC.csv` rows under
`data/jackdaw_ca0c061/failure_analysis/`; `notes/decisions/hand_play_ca0c061_*.txt`;
`notes/decisions/teacher01_campaign.tsv` rows from 27 Oct 18:10Z; `scripts/failure_analysis.py` 179-305;
`notes/decisions/advisor/teacher01_bc_panel.md`; the slot01 pre-registration and `advisor/slot01_s1_clone.md`.
Every table cell was recomputed from the CSV rows on one core (`nice .balatro/bin/python -I`). Nothing edited,
trained or launched.

## 1. The numbers

The lookahead, frozen-clone and amended-clone cells all reconcile with their summary files and rows. The run07
column has two faults:

- **Best combo 41% is run07_s1 alone** (460/1135, `summary.txt` line 6). Pooled it is 38% (1317/3427, line 30;
  seeds 36 to 41%). The other run07 cells are pooled (65%, 59%, 173/893 = 19%). At 38% the clones' 37% is no
  difference. The campaign row of 27 Oct 18:56Z carries the same slip.
- **The "–" cell has a value.** run07's rows carry `discards_left` and `cf_lookahead`: the lookahead clears 72%
  of run07's holding-discard blinds (124/173; seeds 71, 68, 81%). As printed, "80% / 78%" reads as clone-specific.

Two things the table does not say. The lookahead's "in reach" is a stricter label: a scripted player gets only
greedy plus a lookahead re-try (`failure_analysis.py:295`); a network also counts 2 of 8 sampled self-tries (line
303). On the common definition: lookahead 26%, run07 61%, frozen 75%, amended 77% (each summary's "greedy or
lookahead alone" line). And the lookahead's 24% self-clear is the same player on the same deck order with a fresh
search RNG (`failure_analysis.py:289-293`, `baselines.py:116-119`), so 24 of its 26 in-reach points are its own
search variance; greedy alone clears 5%.

Smaller points. "Holding discards" is a share of deaths, not games (131/298). run07's seeds spread 10 to 27%
(31/298, 63/298, 79/297) and the clones 21 to 25%; the campaign row says so, the entry dropped it, so 19 vs 24 is
inside the spread. "Only 5% of those blinds could be cleared": in reach among them is 7% (9/131); 5% is the
lookahead re-try. Readouts 8 and 9, sales outside the shop (0 of 900, 2 of 300) and the readout-2 ranges all
reconcile (`hand_play_ca0c061_*.txt`, `eval_summary.csv` lines 155-158, the `sales_outside_shop` column). Readout 2's
agreement figures exist only in the campaign row of 27 Oct 20:21Z; the logs hold decision counts (seed 1: 2,991
decisions, 920 student moves). The heading's dates are UTC; on the box's clock all of this finished on 28 Oct.

## 2. The interpretations

**"The clones lose on boards that could win."** Supported: the lookahead clears 74% of their fatal blinds, in reach
76 to 79%, and of their Ante 1-3 deaths (334 of 900 frozen games, 108 of 300 amended) it clears 90% and 87% from the
same state. Missing caveat: run07 dies the same way (65% in reach, 59% cleared); the clone-specific excess is 15
points of clear rate plus dying earlier (by Ante 3: 37% of games against run07's 24% and the lookahead's 13%).

**"Dying with discards in hand means different things."** The teacher-versus-network contrast is right (5% against
72 to 80%), but as written it reads as a clone finding; run07's 72% makes it what every network's holding-discard
death looks like. The one clone-specific fact is the amended clone's rate, 65% (195/298) against 19 to 25% for every
other network. "The frozen clones made the opposite error" rests on the TEACH-state replay count (41.7% vs 26.9%)
and 2.90 vs 2.37 discards per blind (readout 8), not on this table, where 24% sits beside run07's 19%.

**"No sign of compounding errors."** Supported for the one signature tested; the heading overstates it. The 0.57
is 1 − 0.43, seed 1's held-out exact agreement, defined as a reading of the DAgger recording
(`teacher01_bc_panel.md` 166-169). Exact agreement moves with the tie mix, which differs between the clone's panel
states and the TEACH held-out games; the non-tie figure is paired for seed 1 only (0.348 vs 0.302 at n = 437, about
±4.5 points). The readout shows the per-decision error *rate* does not rise on the clone's own states. It does not
show the errors cost no more there; the death rows say they cost a great deal. Plain version: DAgger would not
lower the error rate much; the fit limit binds.

## 3. For slot01: how much of the gap is hand play?

Shop C makes every shop decision for teacher and clone alike, so the whole 2.8-to-3.5-blind gap is hand play plus
what hand play does to the board through dollars and early deaths, and the late readouts put nearly all of it
inside the fatal blind (clones' boards at death: ceiling ratio median 1.01 to 1.04, in reach 76 to 79%; the
teacher's 0.61, 26%, 67% weak boards). The teacher's weak-board deaths say it is near the ceiling of hand play
under shop C, so a perfect copy lands near 13 with at most about a blind above it. The 1.5 blinds to run07 that
slot01 is judged on are lost in Antes 1 to 3 on boards with P(clear random) about 0.6 (the A1-3 lines), where the
decisions are play-or-discard timing and which cards to throw; the head's remaining miss in `slot01_s1_clone.md`
is joker-specific plays with 4.4 jokers held, a late-ante matter, and the amended clone's 65% holding-discard
deaths is the number to watch at the gate.

## Claims to check

run07 best combo 460/1135 (seed 1), 1317/3427 pooled; run07 holding 173/893, lookahead clears 124/173 (71 / 68 /
81%); frozen 214/892, 171/214; amended 195/298, 153/195; lookahead 131/298, 7/131, in reach 9/131; greedy-or-
lookahead alone 26 / 61 / 75 / 77%; deaths by Ante 3: 38/300, 212/900, 334/900, 108/300, cleared 42 / 79 / 90 / 87%;
ceiling medians 0.61 / 0.87 / 1.04 / 1.01; readout-2 figures from the TSV only; non-tie n 437 / 395 / 445.
