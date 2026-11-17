# shop18 facts: why shop12's LH teacher did not carry LH v2's test-time gain

Status: complete (facts job ALLDONE 14 Nov 2026 22:58 UTC, 15 Nov 06:58 SGT).

The question: shop12 taught the shop10v copies LH v2's hand play by imitation (shop12t) and gained +0.097 +/- 0.310
blinds over the plain continuation (shop12c), while LH v2 acting at test time gains about +0.38 on shop13c (shop17).
This note collects the numbers that bear on why. It proposes nothing; the coordinator decides the next design.

Tools: `scripts/shop18_facts.py` (labels-split, shadow-split, arms), arms LHK and AOS in
`scripts/rust_scripted_shop.py`, `lh_teacher.py record --arm AOS`. Job: `facts/facts.sh` on the Mac; outputs in
`facts/out/`. Smoke: `build/smoke.sh`, outputs in `build/out/`.

## 1. What shop12t learned from the labels (labels-split)

Source: `out/labels_split.txt` (pooled over copies) and `out/labels_split.json` (per copy). Inputs: shop12's label
folders (shop10v_sK + LH2AO games on deals 31K000-31K599; held out = deal % 10 == 9). Every model's greedy choice at
every used label (forced, searched). "Target" is what the loss trained: the exact slot for a play label, any discard
for a discard label.

Gates (all PASS): the 9 model sha256 equal their pins; shop10v_sK's greedy choice equals the recorded network choice
at 100% of labels (so the predictions are the recording's own pass); each folder's labels digest and train/held-out
counts equal shop12t_sK's manifest; the held-out target agreement reproduces shop12's `agree.jsonl` exactly for all
nine models.

Held-out labels, pooled (n = 1,683; forced 797 plays, searched 574 discards and 312 plays):

| Label | shop12t | shop12c | shop10v |
|---|---|---|---|
| all, target | 0.626 | 0.455 | 0.441 |
| forced play, exact slot | 0.620 | 0.447 | 0.450 |
| searched discard, chose a discard | 0.672 | 0.408 | 0.375 |
| searched play, exact slot | 0.554 | 0.561 | 0.538 |
| play on a menu-scored slot (857), exact | 0.775 | 0.618 | 0.615 |
| play on an unscored slot (252), exact | 0.012 | 0.004 | 0.000 |

Per copy (held-out, shop12t / shop12c): forced play 0.607/0.393, 0.608/0.471, 0.642/0.474; searched discard
0.664/0.485, 0.667/0.313, 0.694/0.415; searched play 0.704/0.630, 0.473/0.573, 0.479/0.468.

What this shows:
- The teacher moved two things: the exact play on forced labels (+0.17) and the decision to discard when LH discards
  (+0.26). It did not move the play on searched labels (about 0), the one place where LH's search picks a play over a
  discard.
- 23% of LH's play labels sit on slots the network's menu does not score (held-out 252 of 1,109; training 2,116 of
  9,606). The student copies them about 1% of the time, trained or not (training labels 0.033). This repeats entries
  34-35.
- shop12t discards more overall. At held-out labels it picks a discard 488 times against shop12c's 282; on LH play
  labels 102 against 48. On searched play labels its play/discard agreement falls from 0.881 (shop12c) to 0.737
  (0.802 to 0.692 on its own states, section 3). So "searched play did not move" hides a trade: more discards where
  LH discards, and also where LH plays.
- "Scored" depends on the definition. The table uses the brief's: play `menu` > 0, discard `menu_discard` > 0. By
  that test 91% of LH's discard slots are unscored (held-out 523 of 574; training 4,521 of 5,158), the figure shop12's
  plan used. `menu_discard_ratio` (mean best score / need over draws) is nonzero at 92% of them (held-out 527 of 574;
  training 4,767 of 5,158). So the network does see a discard-menu reading at most of LH's discard slots; whether it
  separates LH's target from other discards is not measured. Plays are the same under both definitions (adding
  `menu_high` > 0 changes no count).
- Little overfitting: training agreement is 0.661 against 0.626 held out.
- Forced labels where shop12t's play differs from LH's (283 held out): judged by the student's own menu (honest lower
  bound / chips needed), LH's slot clears and the student's does not in 10 of them; shop12c 73 of 430. Both sides are
  judged by the menu, which understates LH's clears (next point), so 10 and 73 are lower bounds. So the teacher
  removed most visible "misses the blind when LH would clear" plays. Most of the remaining disagreements are on LH
  slots the menu cannot score: 183 of the 797 forced labels are unscored and the student copies about 1% of those, so
  roughly 180 of the 283 differences are there. The menu reads such a slot as 0, which is why "student's slot scores
  higher" is the largest bucket (159; lower 76, equal 10, both clipped at 3 38).
- The menu's "clears" agrees with LH's own score (best >= need) on 74% of forced labels (588 of 797). The disagreement
  is mostly LH's slot being unscored, so the menu understates LH's clears (433 by menu against 642 by score).

What it does not show: whether these differences matter for blinds. Agreement has never predicted blinds (entries
33-35). The arms test below asks that directly.

## 2. How much of LH's gain is in what the loss could teach (arms)

Source: `out/arms.txt`, `out/arms.json` (results sha256 in `out/arms_results.sha256`). shop13c_s1-s3+ov2, deals
930000-930149 (150 fresh, non-panel deals per copy), greedy. Arm LHK is LH2AO with LH limited to what shop12's loss
could teach: LH's exact slot when LH plays; when LH discards, the network's own discard (its choice if it discarded,
else its most probable legal discard). Intervals are 1.96 x sd / sqrt(150) of the per-deal copies-mean: deal
uncertainty, conditional on these three copies. Checks PASS: every deal once per cell, no masked action, dead end or
truncation; Antes 1-4 identical to AO in every stream; LH scope; LHK case counts sum.

| Contrast | D (blinds) | 95% interval | s1 / s2 / s3 |
|---|---|---|---|
| LH2AO - AO | +0.402 | +0.235 to +0.569 | +0.300 / +0.407 / +0.500 |
| LHK - AO | +0.233 | +0.066 to +0.400 | +0.073 / +0.153 / +0.473 |
| LH2AO - LHK | +0.169 | +0.059 to +0.279 | +0.227 / +0.253 / +0.027 |

All of the difference comes from Ante 5 on (Antes 1-4 equal by construction and by check). Wins per copy (LH2AO / AO /
LHK): 2/2/2, 1/1/0, 6/4/5.

LHK's decisions (pooled, 6,655 where LH did not step aside): LH played 5,289 (taken exactly); LH discarded 1,366, of
which the network had also discarded 638 and had played 728 (replaced by its most probable discard). The network's
discard differed from LH's discard target in 977 of the 1,366 (72%). The forced-card filter never removed a slot.

What this shows:
- LH2AO's gain reproduces on fresh deals (+0.40, against +0.38 on the panel in shop17).
- +0.23 survives when LH's discard targets are swapped for the network's own discards; +0.17 (interval clear of 0)
  is in LH's discard targets, which cards to throw. As a point ratio LHK keeps 58% of the gain, but per copy it keeps
  24%, 38% and 95%, so the split is not stable. The three intervals are unadjusted and linked (LH2AO - LHK is the
  difference of the other two). shop12's loss did not train discard targets by design: it taught only "discard now",
  on the ground that LH's discard slots are unscored, which holds for `menu_discard` but not for
  `menu_discard_ratio` (section 1).
- LHK's gain (+0.23) is below shop12's panel half-width (0.31). Copies and deals differ (shop13c here, shop12t/c on
  the panel), so this is a scale comparison only: even a student that matched LHK would be hard to read on the panel
  with two trained arms.
- LHK is not "what shop12t could have reached". LHK still plays LH's exact slot, including the 23% of play labels on
  unscored slots that the student copies about 1% of the time. So the part of LH's gain a student can learn from the
  network's current inputs is below +0.23, by an amount these runs do not measure.
- Copy 1's LHK gain is small (+0.07) and copy 3's is large (+0.47); the split between plays and discard targets
  varies by copy.

What it does not show: how much of the +0.23 comes from the unscored plays, or from play versus discard kind. A
further arm (LH's play only on scored slots) would split it; not run here.

## 3. Does LH label different states when the student plays (shadow-split)

Source: `out/shadow_split.txt`, `out/shadow_split.json`, `out/shadow_summary_<model>.json`. Arm AOS: the student plays
AO and LH labels every routed decision without acting (smoke: AOS equals AO on every row field and stream, 90 routed
decisions checked; `build/out/arms_check.txt`). 50 fresh deals 931000-931049 per model, 9 models. LH-visited
comparison: the LH2AO games of section 2 (same shop13c models) and shop12's labels (shop10v + LH2AO, 1,800 games).

Agreement with LH on the student's own states (used labels, pooled):

| | shop12t | shop12c | shop13c |
|---|---|---|---|
| all, target | 0.607 (n 1,530) | 0.498 (n 1,448) | 0.471 (n 1,355) |
| forced play | 0.604 | 0.501 | 0.449 |
| searched discard (chose a discard) | 0.663 | 0.483 | 0.516 |
| searched play | 0.502 | 0.527 | 0.449 (n 187) |
| play on an unscored slot | 0.030 (263) | 0.012 (164) | 0.013 (226) |
| LH would change the decision | 0.51-0.56 | 0.55-0.65 | 0.60-0.67 |

Visited states (decisions where LH did not step aside):
- Per game: shadow 14.0-17.3 labels; LH-visited 14.1-16.1 (shop13c LH2AO) and 15.0 (shop12 labels).
- Ante and boss shares are close: Ante 5 46-58% in shadow against 47-50% LH-visited; small/big blinds 68-74% against
  67-69%. The Needle and The Wall are rare on both sides (under 2%).
- One difference: decisions with no discard left are 6.3-11.5% of shop13c's own states against 5.3-5.9% of the
  LH-visited shop13c states (other deals: 931000-931049 against 930000-930149). Across all nine shadow models the
  range is 6-14%; shop12's labels 7%. A likely reading, not measured: the student runs out of discards sooner.
- Label kinds are similar: shop13c shadow forced 29%, searched 25%, tie 30%; shop12's labels 27%, 29%, 28%.

What this shows: shop12t's agreement on its own states (0.607) is close to its held-out agreement on LH's states
(0.626). The states LH would label under the student's play are not very different from those it labelled under its
own play. Distribution shift between teacher and student states is small by these measures. The student still
disagrees with LH at about half its decisions, and the gaps are the same as in section 1: unscored plays, searched
plays, discard choice.

What it does not show: whether LH's value at the student's states equals its value at its own states; only the
labels, not their consequences, are measured. 50 deals per model.

## 4. Summary for the next design

1. LH2AO beats AO by +0.40 +/- 0.17 on fresh deals. Restricting LH to its play slot and play/discard choice (the
   network's own discards) keeps +0.23 +/- 0.17 (per copy 24-95% of the gain); LH's discard targets are worth
   +0.17 +/- 0.11 on top.
2. shop12's loss taught the play/discard choice (+0.26 agreement on discard labels) and forced play slots (+0.17), but
   by design not discard targets, and in practice not the 23% of plays on unscored slots (about 1% copied) nor the
   searched plays (no gain; shop12t discards more, also where LH plays). The discard menu's ratio channel is nonzero
   at 92% of LH's discard slots, so "discard targets are invisible" holds only for `menu_discard`.
3. Teacher and student states are similar (section 3), so the shortfall is mainly what the labels could teach
   through the network's inputs, not where they were collected.
4. Not measured here: whether the discard ratio channel separates LH's targets; the part of LHK's +0.23 that comes from unscored plays, and why the learned agreement (+0.17
   overall) moved blinds only +0.10 +/- 0.31 in shop12.

Elapsed on the Mac (W = 9): labels-split 9 s; arms 7,116 s (900 LH games at 54-72 s each, 450 AO games at about
4 s); shadow recordings 3,579 s (450 games); smoke 11 min including 197 s of unit tests.

## 5. Addendum: does the discard ratio input single out LH's discard slot? (coordinator, built-in advisor's check, 15 Nov 2026)

`scripts/shop18_ratio_check.py` on every LH discard label (forced and searched; shop12 labels s1-s3 all deals, shop18
shadow folders), output `out/ratio_check.json` (Mac, about 6 s; no games). Per shop12 label folder s1 / s2 / s3:

| Reading | s1 | s2 | s3 |
|---|---|---|---|
| LH discard labels | 1,985 | 1,868 | 1,879 |
| legal discard slots per decision (mean) | 203 | 202 | 199 |
| of them with a nonzero ratio (`menu_discard_ratio`) | 3.56 | 3.50 | 3.53 |
| LH's slot has a nonzero ratio | 0.917 | 0.917 | 0.937 |
| LH's slot top-1 by ratio (ties allowed) / unique top-1 | 0.502 / 0.439 | 0.496 / 0.435 | 0.506 / 0.458 |
| LH's slot in the top 3 by ratio | 0.877 | 0.896 | 0.883 |
| exact discard slot: shop12c / shop12t / shop13c | 0.165 / 0.183 / 0.155 | 0.139 / 0.244 / 0.166 | 0.179 / 0.227 / 0.169 |
| chose a discard: shop12c / shop12t / shop13c | 0.458 / 0.615 / 0.484 | 0.384 / 0.688 / 0.428 | 0.478 / 0.724 / 0.461 |
| own discard is the top-ratio slot: shop12c / shop12t / shop13c | 0.495 / 0.406 / 0.508 | 0.601 / 0.521 / 0.603 | 0.593 / 0.479 / 0.619 |

Shadow folders (the students' own states, 50 deals each): LH's slot nonzero 0.86-0.97, top-1 0.43-0.58, top-3
0.85-0.91; the recorded student's exact slot 0.14-0.22.

What this shows: LH's discard target sits, in about 92% of cases, among the 3-4 legal discard slots the network sees
a ratio for (out of about 200 legal discard slots), and is the highest-ratio one about half the time (chance among the
nonzero slots about 0.29). The students pick LH's exact discard slot 14-24% of the time (about a third of the times
they discard). So the exact discard target is visible to the network through an existing input, and shop12's
kind-only discard loss never asked for it: the premise "discard targets are not learnable from the network's inputs"
(shop12 plan section 3; this thread's earlier "12% of LH's discards scored") held for the `menu_discard` channel
only. What it does not show: that a network trained on exact discard targets will copy them, or that copying them
moves blinds; ranking by the ratio alone (top-1 0.50) is not LH's rule.
