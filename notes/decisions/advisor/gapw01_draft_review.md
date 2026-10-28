# Advisor review of the gapw01 draft pre-registration (28 Oct 2026)

Fresh advisor; no part in slot01, the gapw01 proposal or the draft. Read: AGENTS.md, campaign_protocol.md step 2,
`advisor/next_after_slot01.md`, `gapw01_facts.md`, `gapw01_preregistration_DRAFT.md`, `slot01_preregistration.md`,
the slot01 log's last 15 rows and the gapw01 log; the uncommitted diff of `train_bc.py`, `agreement_readout.py`,
`reevaluate.py`, `scripted_shop.py`; `slot_head.py`; `tests/test_gap_weight.py` (run here: 7 passed); the slot01
agreement JSONs, `data/gapw01/gap_noise.csv`, `per_seed.csv`, `failure_analysis/summary_slot01.txt`, the hand-play
readouts and the three `runs/slot01_sK/bc_log.json`. Diagnostics at 2 threads under `/tmp/gapw01_review/`
(`gate_noise.py`, `b2_boot.py`, `paired.py`); nothing edited, trained or launched.

## Verdict: freeze after the listed changes

The recipe is one change from slot01, the term is specified and implemented as written, the tests cover what they
claim, and the primary rule is the right comparison (against slot01, paired per panel seed). What is not ready is
the part of the design that decides whether the panel runs at all: the mechanism gate and the lambda choice rest on a
44-game held-out set whose share-of-gap-lost has a bootstrap sd of 0.04 to 0.05, so the gate's 0.07 drop is about
1.6 sd and the pick-the-lowest-of-three rule alone moves the figure by about -0.04. An independent, ten times larger
set exists and costs a minute to use. One readout prediction contradicts the data (readout 4), the gate's metric
counts decisions the term cannot train, and the draft turns a three-point pilot into an automatic end of the cloning
route. Fix those and freeze.

## Required changes

1. **Gate and lambda selection on batch 2, not on the 44 held-out games.** `runs/teacher01_data2` (435 TEACH games,
   seeds 435 to 869; `runs/teacher01_data` is seeds 0 to 434, overlap 0) was never used to train slot01 or gapw01.
   On it slot01_s1 / s2 / s3 lose 0.311 / 0.308 / 0.312 of the gap on the kind over 5,774 non-ties (bootstrap sd by
   game 0.014 for s1), against 0.330 / 0.306 / 0.328 on their own 44 held-out games (646 / 585 / 566 non-ties,
   bootstrap sd 0.043 / 0.038 / 0.047; s1's 95% interval 0.25 to 0.42). Choosing the lowest of three noisy figures
   biases the chosen one by about -0.036 at sd 0.043 (simulated) and -0.012 at sd 0.014. The held-out set is also the
   set keep-best already selects on, so the draft dips into it three times (keep-best, lambda choice, gate).
   Change: the lambda choice and the mechanism gate are evaluated on batch 2 for the three pilot clones and for
   slot01_s1; the gate reads "share of gap lost on batch 2 at or below 0.26 (slot01_s1 0.311)", the hypothesis
   "0.31 to 0.22 or less on batch 2". The held-out figures stay as readout 1 (paired with slot01's logs), labelled
   optimistic. Tooling: `agreement_readout.py` derives the evaluation games from `bc_log.json`'s held-out seeds; it
   needs a flag to evaluate a run on a named folder instead (one forward pass over 17,307 hand decisions, about a
   minute). This does not touch the recipe or the primary rule. Record in the pre-registration that batch 2 is spent
   as a gate set for this experiment and must not be added to the training data while gapw01 is open.

2. **The gate metric counts decisions the term never trains.** `kind_weights` gives weight 0 where the slot head is
   off (hand-size setting above 8), but `share_of_gap` counts every searched decision. On the held-out sets the
   head-off non-ties are 99 / 50 / 64 of 646 / 585 / 566, and the gap lost on them is 0.068 / 0.056 / 0.139 of the
   total gap (out of 0.330 / 0.306 / 0.328 lost). On seed 3 the term cannot reach 0.139 of the 0.328 directly; the
   per-seed prediction "0.22 or less" can only hold there if the trunk generalises the kind to head-off states.
   Change: report share lost split by head on / head off (readout 1 and the gate output); state the prediction on
   head-on decisions (or keep the overall figure and say which seeds it is plausible for); add a sentence that the
   term reaches head-off states only through the shared trunk, and that the panel's head-off share is 5.8 to 8.7%
   of hand decisions (slot01 log, 12:19Z).

3. **Pilot: a boundary rule and a defined outcome when no clone qualifies.** The per-decision weight of the term
   relative to the label cross-entropy is lambda x gap: at the mean eligible gap 0.144 (training split of seed 1:
   4,733 eligible of 26,255 decisions, 18.0%) that is 0.3 / 0.7 / 2.2 for lambda 2 / 5 / 15, and 0.6 / 1.5 / 4.5 at
   gap 0.3; the term's share of the batch-weighted loss, if its nll matched the cross-entropy's, is 5% / 13% / 39%.
   The facts note says the discard mass must go from a mean of 0.24 to above 0.5 and concentrate on one slot before
   the greedy choice flips; lambda 2 is unlikely to do that and 15 may be the lower end of what does. Change: (a) if
   the lowest share is at lambda 15 and its discard share is 0.40 or less, one more clone at lambda 45 before the
   choice (stated now, so it is not an amendment); (b) say what happens if every clone over-discards (discard share
   above 0.40): the lambda range was too high, one clone at lambda 1, then choose; (c) write the per-decision reading
   (lambda x gap) into the recipe so lambda is interpretable; (d) note that the grad-norm clip at 0.5 rescales the
   whole gradient, so a large term also shrinks the cross-entropy's effective step. That is a mechanism to watch in
   the exact-agreement curve, not a bug.

4. **No automatic end of the cloning route.** The draft makes "no lambda passes the gate" end the route, and the
   Exit section makes two more outcomes do the same. A three-point pilot on one seed, judged on a noisy set, cannot
   carry that decision, and the protocol (step 6.4) makes plan changes the owner's call, here the advisor's under the
   standing instruction. Change: the gate's failure outcome is "stop, no panel, advisor round"; the Exit section is
   "what this advisor would recommend", not a pre-registered consequence.

5. **Readout 4's prediction contradicts the data.** slot01_s1 already makes 2.38 discards per blind on panel seeds
   100000 to 100049 (s2 2.41) against the lookahead's 2.37 (`hand_play_ca0c061_slot01_s1.txt`, `_lookahead.txt`);
   "discards per blind rise toward the lookahead's" cannot come true. Replace with the two figures the failure
   analysis and readout 4 do measure: discards left unused per death 1.54 (run07 0.57; `summary_slot01.txt`), and the
   share of discards that throw five cards 66% (s1; lookahead 40%). Also give "in-reach 70% toward run07's 65%" a
   number or drop it, and label "exact agreement within +/- 0.03" as a watch (a no-harm check), not a prediction.

6. **Keep-best stays, with its interaction logged.** Changing the selection criterion would be a second change;
   keep it on exact agreement. But the per-epoch `heldout_gap_lost` is already logged, so pre-register the readout:
   per clone, the kept epoch's share lost beside the minimum over epochs and the epoch it occurs at. If they differ
   by more than 0.03, that is the next experiment (a kind-aware keep-best), not an amendment to this one. Add a watch:
   kept epoch 3 or earlier (slot01 kept 16 / 16 / 7; exact agreement on all three seeds peaks by epoch 16 and falls
   to 0.42 to 0.45 by epoch 70). Say in the text that `kind_term` in the log is the unweighted term (before lambda).

7. **Provenance of gapw01_s1.** The chosen pilot clone is copied to `runs/gapw01_s1`, whose `bc_log.json` will say
   `--out runs/gapw01_l{L}_s1`. The amendment row that freezes lambda must carry the source folder and the sha256 of
   `final.zip`, and the three pilot folders are kept.

## Checks that passed (so the thread does not redo them)

- One change: the baseline command, data, held-out split (seeded by `--seed`), trunk and head init, batch order,
  keep-best and critic loss are untouched; with `--gap-weight 0` the loss is unchanged and the test reproduces the
  policy sha256 of commit 7d60f19 on the 3-game fixture (the per-epoch `heldout_gap_lost` logging is inside that
  test, so it does not perturb training). The three pilot clones share seed 1's init and batch order, so they differ
  only in lambda.
- Term as specified: `kind_weights` = |v_discard - v_play| on `non_tie & on`, else 0 (test covers ties, unsearched,
  head off, other phase). `kind_nll` = logsumexp(all) - logsumexp(label's block) on SB3's masked logits (masked slots
  at -1e8, so they add nothing; the label itself is legal, so the block is never empty). The block table is the
  head's own `slot_layout`, including the no-discard-left layout (tested). Batch normalisation is `sum / len(b)`,
  as the draft says. `layout_tables` is lru-cached, so the per-batch cost is small.
- Numbers: the draft's 196 wrong-kind non-ties, 149 teacher-discard / student-play, 25.5 of 29.7 gap units,
  5,280 eligible of 5,889, 18%, 0.330 / 0.306 / 0.328, 0.47 (n 40) in the 0.4+ bin, 53% (156/297), 71%, 70%, 63
  games ending by Ante 2 (blinds below 6), zero-blind 7 / 7 / 6 and 18, paired -0.68 / -1.36 / -0.56 and
  +0.79 / +0.32 / +0.58, copies-mean -0.87 +/- 0.38, +0.56 +/- 0.32, -2.51 +/- 0.48 vs the lookahead, and the noise
  table (569/569 reproduced; sign agreement 0.69/0.64, 0.89/0.85, 0.98/1.00, 1.00/1.00; corr 0.90/0.89; fresh gap
  about 0.9 of recorded in the top two bins) all recompute from the data.
- The primary against slot01 is right: it is the named baseline and the only pairing that isolates the term; run07
  stays a reported bar. Power as stated: with a copies-mean half-width of 0.35, a true +0.5 gives P(CI above zero)
  0.80 and P(all three seed means above zero) 0.93; a true +0.3 gives 0.39 and 0.68, so a "no measured difference"
  at a true +0.3 is the expected outcome, and the write-up should say so in advance. The panel gate at +0.2 / -0.3
  with a per-seed half-width near 0.5: a true 0 passes "go" 22% of the time and stops 12%; a true +0.5 passes 88%.
  Acceptable for a gate whose job is to stop a clear failure; the verdict rule carries the weight.
- The facts the draft was asked to absorb are in it: mass vs argmax (risks), the noise result (risks), the 609
  head-off exclusions (recipe). The gap in item 2 is what the draft did not draw from them.

## Optional suggestions

- Shift the pilot to lambda 5 / 15 / 45 instead of adding a fourth clone on a boundary; same cost, covers the range
  the mass finding points at. If 2 / 5 / 15 stays, item 3(a) handles it.
- Add a mass readout: mean P(teacher's kind) on eligible decisions by gap bin, on batch 2, for slot01_s1 and the
  chosen clone (slot01_s1: 0.24 where the teacher discards and the student plays). It measures what the loss moves
  directly, and makes a gate failure diagnosable (mass moved but the argmax did not, or mass did not move).
- A one-line assertion in `kind_nll` that the label's kind is 1 or 2 (a swap or sort label on an eligible decision
  would silently make `in_block` the non-slot actions).
- Readout 1 on batch 2 for slot01_sK and gapw01_sK gives a paired, low-noise comparison of exact and non-tie
  agreement too (slot01 on batch 2: exact 0.521 / 0.517 / 0.504, non-tie 0.363 / 0.355 / 0.353, discard share
  0.251 / 0.257 / 0.260); the 0.4+ bin there has n 337 (kind error 0.40 / 0.37 / 0.41) against n 40 on held-out.
- Pre-state that "no measured difference" with every seed mean above zero is a result that argues for more seeds,
  not a null, so the post-verdict discussion is not improvised.

## Claims to check

Data sets: seeds 0-434 and 435-869, overlap 0; batch 2 hand decisions 17,307, non-ties 5,774. Batch 2 share lost
0.311 / 0.308 / 0.312, bootstrap sd 0.014 (s1); exact 0.521 / 0.517 / 0.504; non-tie 0.363 / 0.355 / 0.353;
discard share 0.251 / 0.257 / 0.260; 0.4+ bin n 337, 0.40 / 0.37 / 0.41. Held-out: non-ties 646 / 585 / 566;
bootstrap sd 0.043 / 0.038 / 0.047; s1 95% 0.246-0.415; head-off non-ties 99 / 50 / 64; head-off gap lost
0.068 / 0.056 / 0.139 of total; s1 by bin 0-0.1 n 371 err 0.35, 0.1-0.2 n 126 err 0.24, 0.2-0.4 n 109 err 0.17,
0.4+ n 40 err 0.47 share 0.171; 196 of 646, 149, 25.5 of 29.7, total gap 90.0. Min-of-three bias -0.036 (sd 0.043),
-0.012 (sd 0.014). Training split seed 1: 26,255 decisions, 4,733 eligible (18.0%), 510 head-off non-ties of 5,243,
mean gap 0.144, median 0.094, gap sum per 256-batch 6.65; relative weights 0.3 / 0.7 / 2.2 and 0.6 / 1.5 / 4.5;
loss shares 5% / 13% / 39%. slot01 kept epochs 16 / 16 / 7, final exact 0.447 / 0.442 / 0.420, clone seconds
3,331 / 2,950 / 2,305. Hand play: discards per blind 2.38 / 2.41 / 2.37 (lookahead), run07_s1 1.33; five-card
discards s1 291/440 = 66%, lookahead 201/500 = 40%; unused discards 1.54 vs 0.57. Panel: -0.68 +/- 0.52,
-1.36 +/- 0.53, -0.56 +/- 0.50; +0.79 +/- 0.50, +0.32 +/- 0.54, +0.58 +/- 0.46; -0.87 +/- 0.38; +0.56 +/- 0.32;
-2.51 +/- 0.48, lookahead 13.09; slot01both minus s1 -0.77 +/- 0.50, zero-blind 18; blinds below 6: 63 / 69 / 58;
zero-blind 7 / 7 / 6; head off on the panel 8.7 / 7.8 / 5.8%. Power: 0.80 / 0.93 at +0.5, 0.39 / 0.68 at +0.3;
gate 0.22 / 0.12 at 0, 0.88 at +0.5. Noise: 569/569; 0.69/0.64, 0.89/0.85, 0.98/1.00, 1.00/1.00; 0.90/0.89.
Tests: 7 passed in tests/test_gap_weight.py.

## Revision check (28 Oct 2026, same advisor)

Read the revised draft, the `agreement_readout.py --eval-data` diff and `data/gapw01/batch2_slot01_sK.json`; ran
`tests/test_gap_weight.py` (9 passed) and `--eval-data runs/teacher01_data` against slot01_s1 (refused: "holds 391
games the run trained on", the 391 = 435 minus the 44 held out). The seven required changes are applied and the
batch-2 figures (0.311 / 0.308 / 0.312; head-on 0.271 / 0.274 / 0.249; head-off 0.040 / 0.033 / 0.063; discard share
0.251) match what the file says. Three wording defects remain, none touching the recipe or the rules:

1. The Exit section still carries the old held-out threshold: "share of gap lost 0.22 or less" and "at all three
   LAMBDA values". The gate set is now batch 2 (prediction 0.24 or less), and the pilot can have four clones. Write
   "0.24 or less on batch 2" and "at every pilot LAMBDA".
2. The boundary rule does not terminate: "if LAMBDA 45 is chosen, one more clone at 135 before the choice" says
   nothing about 135 being chosen. State that 135 is the last pilot point; if it is the lowest, it is chosen and the
   open upper end is reported in the amendment row.
3. The cost section does not include the possible boundary clone (up to about 1 h more of pilot time) or the batch-2
   readouts (about a minute each).

Freeze once these three lines are fixed; no re-review needed.
