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

## 9. Amendment AM1: the gate (15 Nov 2026, 07:24:55 SGT, commit 438294a1 (corrected from "about 07:40", Sol result r1); after the probe, before any label recording or training lane)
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

## 10. Result and Sol result r1 (AGREE, no must-fix) (15 Nov 2026)
- Costs: labels 1,800 shadow games 07:26-10:55 SGT (W=8; 66-73 min per copy); training three waves 10:56-11:58 SGT (about
  21 min each, 786-821 steps/s per lane); fresh block 18,000 games 11:59-13:59 SGT (W=12); panel 5,400 games to 14:40 SGT.
- Validity PASS (fresh 9 cells x 2,000; panel 18 cells x 300; no masked actions, dead ends or truncations). Gate (AM1) MET:
  exact discard t - c +0.179 / +0.143 / +0.097 (the original two-component gate would also have passed: play-or-discard
  on LH plays t - c 0 / -0.024 / -0.012).
- **P = shop18t+AO - shop18c+AO on 920000-921999: +0.064 +/- 0.135 (CI -0.071 to +0.199); per copy -0.314 / +0.385 /
  +0.120: NO MEASURED READING.** Route (section 8 item 1): upper end 0.199 >= 0.15, so another teacher round only with a
  new reason; shop18t is not promoted.
- Descriptive: shop18d - shop18c (two plain continuations, continuation seed differs) +0.252 +/- 0.129 (CI +0.123 to
  +0.381); shop18t - shop18d -0.188 +/- 0.133; panel AO t - c +0.087 +/- 0.341; wins fresh t / c / d 95 / 115 / 116 of
  6,000; Obelisk held in 38 / 41 / 43 fresh AO games, lead >= 10 on 1-4% of Obelisk hands.
- Scope (Sol should-fix 1): the interval is deal uncertainty for these three fixed trained pairs, not the variability of
  training another three copies; the plain-vs-plain +0.252 shows that variability is at least as large as the effects
  sought. NO MEASURED READING is not proof of no teacher effect; t - d is not a recipe-level HURTS. shop12's and shop13's
  verdicts carry the same scope. A recipe claim needs the training copy as a unit (Sol: about 44 independent pairs for
  80% power at +0.15 if the per-copy sd were 0.35; illustrative only).
- Should-fixes: 2 AM1 chronology corrected (07:24:55 SGT, before labels at 07:26:12 SGT); 3 the production AOS = AO
  equality was not run (deviation kept visible; isolation asserts and the facts smoke support it); 4 the ratio-ranking
  comparison is a tie-tolerant benchmark, not a mechanism claim.
- Next-pass view (Sol, built-in advisor to follow): Round 20 weighs the late-game money (testable first as a fixed-
  checkpoint evaluation rule, free of training variance) against a training-replication study; another teacher round
  needs a new mechanism.
- **Correction to the shop18d reading (coordinator, built-in advisor, 15 Nov 2026 after Sol result r1):** training deals are
  named `TRAIN{seed}x<i>_<counter>` (`scripts/train_ppo_baseline.py:584,592`; manifests `seed_in_prefix: true`) and every
  continuation starts the counter at 0 (shop12 plan section 3). shop18c and shop18t (seed K) therefore replayed the deals
  their lineage already trained on in every earlier continuation; shop18d (seed K+10) trained on fresh deals. shop18d -
  shop18c (+0.252 +/- 0.129) is seed **plus** a fresh training-deal stream, not training luck alone; this pass cannot
  separate the two. Sol's interpretation assumed seed-only. P is unaffected (t and c share the stream). The scope lesson
  stands (the deal interval does not cover training variability). Round 20's first question: noise or stream (plain
  continuations from the shop13c finals on more fresh-stream seeds, 21 min per wave plus AO-speed evaluation). No base
  is promoted on 920000-921999 (now spent), shop18d included.
