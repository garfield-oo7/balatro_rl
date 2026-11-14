AGREE

Fresh independent GPT-6.1-Sol plan review, round 1, at 3dca6adb1c2f431ccaf030de209e0ad9fde4f567
(15 Nov 2026, SGT). Read-only except this file. No Python, pytest, package commands, cargo or builds;
only small read-only shell diagnostics. This is approval of the design, not acceptance of code still to be built.
Paths below are repository-relative. P = notes/decisions/rust_port/shop18_plan.md;
F = notes/decisions/rust_port/shop18/facts/out; Q = notes/decisions/owner_questions.md.

## Must-fix

None under the requested validity-only standard. The planned comparison is matched, its evaluation deals are
separate from its labels and probe, the v2 targets are computable from the recorded fields, and the forecast agrees
with the primary threshold. Agreement is a manipulation gate, not the game-progress outcome. The interval is
explicitly conditional on these three trained pairs; the plan does not claim training-population or win-rate inference.

## Should-fix

1. Make the next-pass routing precedence explicit in P:49-50 and its implementation. Q:774 already says that an upper
   end below +0.15 sets this form of teaching aside "whatever the verdict"; carry that override into the plan rather
   than implementing an unconditional first-match `HELPS -> extend teacher`. A valid narrower interval such as
   [+0.01, +0.13], with positive per-copy differences and the gate met, is HELPS by P:44-45 but also excludes the
   meaningful effect. Preserve the numeric verdict and apply Q:774's override for the next pass. Also state the
   next-pass route explicitly when the manipulation gate fails. This is a wording/implementation clarification
   because the decision record already supplies the override, not a request to change the threshold after data.
2. Spell out the probe gain and retain its small audit record: for each copy, final minus starting-model held-out
   exact-slot accuracy on the SAME v2-exact-eligible discard subset, with numerator/denominator, fixed 391 steps,
   and G = min(0.05, 0.5 * min_K gain_K). Use that same eligibility definition for P:42; reject an empty subset.
   The component definition in P:24-25 supports this reading, but P:30-31 abbreviates it. No probe checkpoint should
   initialize a production lane: all production lanes reload the original shop13c final (P:35).
3. Carry the plan's changes through the existing safety checks during the build. The current reserved ranges still
   end at 920999 (`scripts/lh_teacher.py:31`, `scripts/shop18_facts.py:47`), whereas P:58 reserves through 921999;
   `lh_teacher.game_files` checks the panel but not RESERVED (`scripts/lh_teacher.py:140-153`). Update the applicable
   recording/loading and pre-evaluation guards to the full range. Pin the new teacher target mode in the teacher
   manifest and recovery comparison: the current comparison covers digest/coef/steps/batch only
   (`scripts/train_ppo_baseline.py:456-475,669-675`). These are bounded implementation acceptance items for the
   already planned build, not evidence that the allocated production deals overlap.
4. Keep the claims about visibility and ties at their measured strength. Nonzero ratio is evidence that an input
   exists, not proof that the input determines LH's optimum; the proposed probe appropriately tests whether accuracy
   can improve. I could not independently verify the stated 16-19% same-value discard-tie fraction from the committed
   outputs: `ratio_check.json` reports ratio ranks, and `shop18_ratio_check.py:44` counts ratio ties, not LH search-value
   ties. The campaign records a Mac count (`notes/decisions/jackdaw_rust_upgrade_campaign.tsv:672`) without its counts
   or calculation. Preserve that small count output when available; no extra games are needed. My approval does not
   depend on that percentage.

## Evidence

- Separation and matching: P:28-39 allocates the old shop12 labels to the imitation-only probe, new label deals
  941000-941599 / 942000-942599 / 943000-943599 to copies 1/2/3, and 920000-921999 to the primary evaluation.
  Held-out labels are whole deals, selected by deal % 10 == 9 (P:32-33; `scripts/lh_teacher.py:248-267`), never
  imitation minibatches. P:34-37 matches teacher/control start final, continuation seed, budget, recipe and native
  module; the seed-changed plain lane is descriptive only. The three start SHA prefixes agree with
  `notes/decisions/rust_port/shop13/results/out/finals.sha256:4-6`. P:60-62 lists previously seen blocks and excludes
  them from tuning; Q:751 records that the primary block has not been played. I cannot independently prove absence
  of prior play on the Mac from this checkout, but found no contrary evidence in the supplied records.
- Computable targets: `scripts/lh_teacher.py:44-59,80-92` saves the observations, mask, slot types, a_lh, and all LH
  option kinds/targets/values before acting. Thus P:20-22 needs no hidden state or new simulator query: read menu
  or menu_discard_ratio at a_lh, and count discard options at the maximal searched value. Do not use meta `best[1]`
  as the searched value: it is the immediate best-play score (`scripts/lookahead_hand_rule.py:381-387`). Search
  option values and kinds are retained separately; the selected option maximizes those values (:388-389).
  Existing USED excludes cross-kind ties, hopeless labels and step-asides (`scripts/lh_teacher.py:62-77`), while
  retaining same-kind ties, so the new discard eligibility check is meaningful and implementable. The loader will
  need to retain/derive that metadata; its current return has no options (`scripts/lh_teacher.py:257-284`).
- Teacher integration: the existing masked-distribution loss is exact-play/kind-discard
  (`scripts/lh_teacher.py:303-315`); P:18-25 defines an explicit v2 change while preserving v1. The current update
  uses an independent minibatch RNG, the policy optimizer and PPO gradient clipping after PPO
  (`scripts/lh_teacher.py:357-383,403-429`). Nothing in the proposed target rule requires changing rewards,
  observations or test-time AO. The default plain path remains available without teacher flags
  (`scripts/train_ppo_baseline.py:669-682`).
- Probe/gate: for any passing probe all gains are at least 0.05, hence G is in [0.025, 0.05]. This is a fixed formula
  applied to an old-label probe before new labels/production training, not a threshold chosen after the primary
  outcome (P:28-33,42-45). The held-out production gate compares t against c on the same recorded states, and the
  second component prevents a greater-than-five-percentage-point loss in kind accuracy on LH-play labels.
- Independent CSV recomputation of shop12: read all six
  `data/jackdaw_0.2.3/shop_baseline/shop12{t,c}_s{1,2,3}+ov2+shopAO/runs.csv:1-301` with awk, pair by copy/deal,
  average the three differences per deal, then calculate sample sd and 1.96 * sd / sqrt(300). Each cell has 300 rows
  and there are no missing pairs. Per-copy differences are +0.020000, +0.173333, +0.096667; the copies-mean is
  +0.096666666667, sd 2.742766575477, half-width 0.310373256052, CI [-0.213706589386, +0.407039922719]. These match
  `notes/decisions/rust_port/shop12/results/readout.txt:15-19`. Scaling gives 0.120207045180 at 2,000 deals, as P:46
  forecasts. A +0.10 point effect would not clear that forecast interval; +0.15 could. The per-copy-positive condition
  makes HELPS stricter, not easier. The computational definition also matches `scripts/shop15_check.py:296-310`.
- Facts checked against committed outputs: F/arms.txt:1-5 and F/arms.json:3-10,99-105,192-198 agree on +0.402222
  +/- 0.166903, +0.168889 +/- 0.109646 and +0.233333 +/- 0.166840; copies/deal range and empty failure list are
  F/arms.json:288-298. The analysis aligns by deal before taking the copies-mean
  (`scripts/shop18_facts.py:515-546`). This verifies the note against its data outputs and computation, not an
  independent recomputation from the Mac's raw per-deal facts file, whose path/hash is F/arms_results.sha256:1.
- Ratio evidence: F/ratio_check.json:2-9,34-41,66-73 reports 1,985/1,868/1,879 discard labels, nonzero target ratios
  0.917/0.917/0.937, about 199-203 legal slots, 3.50-3.56 nonzero slots and top-1 0.496-0.506. Its model entries
  (:17-30,49-62,81-94) support the quoted 14-24% exact-slot accuracy range. Those are all used discard labels,
  not yet the narrower v2-exact-eligible subset.
- Loss diagnosis: F/labels_split.txt:7,29,34,44,89,111,125-126 supports forced-play improvement, almost no exact
  copying on unscored plays, increased discard-kind accuracy, and worse kind accuracy on searched LH-play labels.
  Old teacher logs at update 81 versus 381 show target agreement 0.6178 -> 0.6347, 0.5933 -> 0.6039,
  0.5951 -> 0.6350 (`notes/decisions/rust_port/shop12/results/training/teacher_shop12t_s{1,2,3}.jsonl:81,381`):
  most improvement was early, though "plateau" is approximate. F/shadow_split.txt:81 and F/labels_split.txt:6
  support 0.607 own-state versus 0.626 held-out agreement; that alone does not establish equal downstream value.
  AOS/AO identity on the recorded smoke is supported by
  `notes/decisions/rust_port/shop18/build/out/arms_check.txt:1-9`.
- Interpretation follows the earlier review: matched plain continuations, unused evaluation deals, agreement as a
  manipulation check, conditional deal uncertainty, and descriptive wins are the safeguards requested in
  `notes/decisions/rust_port/advisor/shop17_eval_sol_r1.md:63-74` and retained in P:38-62.
