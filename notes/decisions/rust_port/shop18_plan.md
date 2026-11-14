# shop18 plan: a hand-play teacher with targets the network can see (teacher v2), on the shop13c finals (obs v2)

Round 19 (`notes/decisions/owner_questions.md`, decided by recommendation). Facts: `rust_port/shop18/facts/facts.md`
(sections 1-5). Never a reward term: the reward, network and evaluation are unchanged; an auxiliary imitation step after
each PPO update is the only treatment.

## 1. Facts (checked 15 Nov 2026)
- Fresh deals 930000-930149, shop13c_s1-s3: LH2AO - AO +0.402 +/- 0.167; LHK - AO +0.233 +/- 0.167; LH2AO - LHK
  (LH's discard targets) +0.169 +/- 0.110 (`facts/out/arms.txt`).
- shop12's teacher moved agreement where its loss asked and nowhere else; it over-chose discards; held-out agreement
  plateaued by update ~80 (`facts/out/labels_split.txt`; `shop12/results/training/teacher_shop12t_s*.jsonl`).
- LH's discard slot has a nonzero `menu_discard_ratio` in 92% of labels (about 3.5 nonzero of about 200 legal discard
  slots), top-1 by ratio 50%; students copy it 14-24% (`facts/out/ratio_check.json`). 16-19% of discard labels tie
  another discard at LH's best value.
- Costs (Mac, W=9): shadow-LH games about 72 s each (450 in 3,579 s); AO games about 4 s; a wave of three +1M lanes about
  21 min (shop12/13).

## 2. Teacher v2 loss (`lh_teacher.py`, new `--teacher-target v2`; v1 = shop12's, the default, unchanged)
Per used label (forced or searched, as shop12):
- **Play label:** -log pi(LH's slot) if `obs_menu[LH's slot] > 0`; else -log pi(any legal PlayHand).
- **Discard label:** -log pi(LH's slot) if `obs_menu_discard_ratio[LH's slot] > 0` and no other discard option has LH's
  best value (from the label's `options`); else -log pi(any legal Discard).
Strength as shop12: coef 1.0, 1 step, batch 256, after every PPO update (Round 19 Q4). Agreement readouts per
component: exact play slot (scored plays), exact discard slot (exact-eligible discards), play-or-discard on LH-play and
on LH-discard labels.

## 3. Steps
1. **Probe (gate before labels, Round 19 Q2):** for K = 1-3, a copy of shop13c_sK trained with the v2 loss alone
   (same optimizer settings, lr 1e-4, 391 steps of 256) on shop12's labels (training split), read on shop12's held-out
   split; v1 and v2 side by side. Stop rule: exact-discard agreement up less than +0.05 in any copy -> no labels, Round
   20 (money). Output sets the gate threshold G = min(0.05, half the smallest per-copy probe gain) before any training.
2. **Labels:** arm AOS (shadow LH, network acts) on shop13c_sK, deals 94K000-94K599 (600 per copy); deal % 10 == 9
   held out (60 deals per copy).
3. **Training:** shop18c_sK (plain), shop18t_sK (`--teacher-labels <AOS folder K> --teacher-target v2`), shop18d_sK
   (plain, continuation seed K+10: the descriptive no-teacher reference). All `--init-from shop13c_sK/final.zip`,
   +1,000,000 steps, shop13c's recipe and flags, module pinned (shop10's `_native.abi3.so` a6471310), lanes as
   shop12/13 (gates, milestones, one recovery).
4. **Evaluation:** fresh 920000-921999, arm AO, agents shop18t/c/d x 3 (18,000 games); panel 100000-100299 arms A and
   AO, same agents (5,400 games, descriptive).

## 4. Rule (Round 19 Q7, Q8)
- **Gate:** every copy, on the held-out AOS labels: exact-discard agreement shop18t - shop18c >= G; play-or-discard
  agreement on LH-play labels shop18t - shop18c >= -0.05. Else TEACHER NOT LEARNED (no verdict).
- **P = shop18t+AO - shop18c+AO on 920000-921999**, deal-paired copies-mean, 95% (z 1.96, k = 1). HELPS: gate met, lower
  end > 0, all three per-copy differences > 0, loophole review clean. HURTS: upper end < 0. Else NO MEASURED READING.
- **Forecast before data:** half-width about 0.12 (shop12 0.310 at 300 deals x sqrt(300/2000)); a +0.10 effect most
  likely reads NO MEASURED READING. Meaningful effect +0.15. The interval is deal uncertainty for these trained pairs;
  between-run spread is shown by per-copy differences and shop18d - shop18c (descriptive).
- **Decides:** HELPS -> shop18t is the base, the next pass extends the teacher. Upper end < +0.15 -> teaching of this
  form is set aside, Round 20 = late-game money. Otherwise -> another teacher round only with a new reason.
- **Descriptive:** panel A/AO for all agents; Antes 1-4 and from-Ante-5 blinds; wins; component agreements; discard
  rate where LH plays; the **Obelisk tracking line**.

## 5. Validity and controls (minimum list plus)
Start models' sha256 = shop13 pins (164f0d2c / e0a25f7e / 68de30e4); the plain lanes' path byte-identical to shop13c's
(flag-absent); AOS games equal the plain AO games of the same deal and model; v1 loss unchanged (test); every cell 300
or 2,000 deals once each, no masked actions, dead ends or truncations; scripts refuse 100000-100299 for labels and
920000-921999 for anything before the evaluation step. No `native/` or observation change: no clean-clone regression.

## 6. Selection after data
Seen and never used to tune: panel 100000-100299, 900000-900499, 910000-910299, facts deals 930000-930149 and
931000-931049. The probe uses shop12's training-only labels. 920000-921999 is played once, at step 4.

## 7. Stop rules
Probe miss -> stop (Round 20). A lane gate fires -> stop that copy, report (one recovery at most). Validity failure ->
INVALID RUN. A loophole-looking result -> to the owner before any claim.

## 8. Sol plan r1 (AGREE, no must-fix) should-fixes (15 Nov 2026, before the probe, labels or training)
Review: `rust_port/advisor/shop18_plan_sol_r1.md`.
1. Routing precedence: the verdict (HELPS / HURTS / NO MEASURED READING / TEACHER NOT LEARNED) is computed and reported
   as in section 4; the next-pass route is then: upper end < +0.15 -> teaching of this form set aside, Round 20 = money,
   **whatever the verdict** (Round 19 Q8); else HELPS -> shop18t base, teacher extended; else another teacher round only
   with a new reason. TEACHER NOT LEARNED -> Round 20 = money.
2. Probe gain (section 3 step 1): per copy, final minus start-model held-out exact-slot accuracy on the same
   v2-exact-eligible discard subset (numerator / denominator printed; an empty subset refuses), 391 steps fixed;
   G = min(0.05, 0.5 x min_K gain_K). The production gate's exact-discard component uses the same eligibility. No probe
   model initialises a production lane.
3. Build items (sent to the build): reserved range 920000-921999 in `lh_teacher.py` and `shop18_facts.py`, and
   `game_files` refuses it as well as the panel; the target mode pinned in the teacher manifest and the resume check.
4. Claims at measured strength: a nonzero ratio shows the input exists, not that it determines LH's choice (the probe
   tests learnability). The discard-tie share (16-19%) is a Mac count over `options` search values; its counts are
   kept in `shop18/facts/out/discard_ties.txt`.

## 9. Amendment AM1: the gate (15 Nov 2026, about 07:40 SGT; after the probe, before any label recording or training lane)
Probe (`shop18/build/probe/probe.txt`, shop12's training-only labels, imitation alone): v2 exact-discard gain on
v2-eligible held-out discards +0.217 / +0.217 / +0.219 (stop rule PASS; **G = 0.05**); play-or-discard agreement on
LH-play labels fell 0.025 / 0.055 / 0.103 under v2 (v1: 0.011 / 0.074 / 0.071). shop12 in real training (PPO alongside)
moved the same reading 0.957 -> 0.908 pooled (shop12c vs shop12t, `facts/out/labels_split.txt`).
Change (built-in advisor): the manipulation gate asks only whether the teaching took: **every copy, exact-discard
agreement (v2-eligible held-out AOS labels) shop18t - shop18c >= 0.05**; else TEACHER NOT LEARNED. Play-or-discard on
LH-play labels leaves the gate and becomes a predeclared descriptive readout (forced / searched split), forecast
-0.03 to -0.10 (probe) and about -0.05 (shop12). The cost of extra discards is what the primary reads in blinds. The
loss is not changed. Added descriptive: for shop18t and shop18c, exact rate on eligible held-out discards when the
model discards, beside the rate of "take the top-ratio slot"; if they match, the write-up says the student learned
the ratio ranking, not LH's search. Named for Sol at the result review; no second plan review.
