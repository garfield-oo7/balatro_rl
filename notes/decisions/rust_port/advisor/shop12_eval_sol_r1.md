AGREE

Independent GPT-6.1-Sol result review of shop12 at `69f49c62ad1b7e6768371577bf04179489c49593`,
14 Nov 2026 (SGT). Agreement is with the recorded primary number and NO MEASURED READING verdict;
there is no blocking numerical or interpretability objection. The wording and audit-trail refinements below
are non-blocking. Only this review file was written; no Python, pytest, cargo, build, training, panel or commit
was run. The pre-existing untracked `notes/decisions/rust_port/shop10/build/regression_run.sh` was left alone.

1. **Primary number and verdict: correct, independently recomputed from the committed per-deal rows.**
   I used awk on `data/jackdaw_0.2.3/per_seed.csv:34202-37801`, checking greedy mode, the exact panel,
   uniqueness and coverage: all twelve cells contain each deal 100000-100299 exactly once. For AO, the three
   teacher-minus-control vectors have sums 6, 52, 29 and sums of squares 6780, 6566, 7687. The per-copy results are:

   | Copy | Mean difference | 95% half-width | Teacher/control wins |
   |---|---:|---:|---:|
   | 1 | +0.020000000000 | 0.538853680352 | 2 / 4 |
   | 2 | +0.173333333333 | 0.529922061313 | 4 / 0 |
   | 3 | +0.096666666667 | 0.573665966560 | 8 / 6 |

   For each deal s I first formed `D_s = (d_1s + d_2s + d_3s)/3`. Across the **300 deals**, sum(D_s) = 29 and
   sum(D_s squared) = 2252.111111111110. Thus **P = +0.096666666667**, half-width **0.310373256052**,
   CI **[-0.213706589386, +0.407039922719]**, using sample variance (denominator 299) and 1.96/sqrt(300).
   These reproduce `notes/decisions/rust_port/shop12/results/readout.txt:15-19,35-36` and its JSON. The interval
   crosses zero, so after the passed manipulation gate the rule gives **NO MEASURED READING**, not HELPS,
   HURTS or TEACHER NOT LEARNED (`notes/decisions/rust_port/shop12_plan.md:67-74`;
   `scripts/shop12_check.py:453-501`). It is uncertainty over deals conditional on these three trained copies,
   not a confidence interval for a population of newly trained copies and not evidence of equivalence.

2. **Manipulation gate: met in every copy; the gate is agreement on held-out label decisions, not a panel statistic.**
   Independent subtraction of the final-model lines in
   `notes/decisions/rust_port/shop12/results/training/agree.jsonl:1-8` gives:

   | Copy | Held-out decisions | Teacher target agreement | Control | Difference |
   |---|---:|---:|---:|---:|
   | 1 | 594 | 0.6465 | 0.4714 | +0.1751 |
   | 2 | 563 | 0.6021 | 0.4352 | +0.1669 |
   | 3 | 526 | 0.6274 | 0.4563 | +0.1711 |

   Each is well above +0.05. The denominators and four-decimal rounding uniquely imply hit counts
   384/280, 339/245 and 330/240 (teacher/control); their unrounded differences are +0.175084175084,
   +0.166962699822 and +0.171102661597. Rounding cannot change this gate. The denominator includes only
   forced/searched decisions on deals ending in 9, with exact-slot hits for plays and kind hits for discards
   (`scripts/lh_teacher.py:235-270,305-330,422-428`). This matches Round 13's rule
   (`notes/decisions/owner_questions.md:571-578`). **Audit limit:** panel per-deal blinds rows cannot recompute
   imitation agreement; the committed agreement file contains aggregates, not each held-out prediction.
   I independently recomputed its subtraction and implied counts, and checked the aggregation code; I did not
   rerun the models or independently regenerate those predictions from the uncommitted label arrays.

3. **Non-blocking interpretation refinements: the readout is careful; two campaign sentences are stronger than the evidence.**
   Independent awk calculations from `data/jackdaw_0.2.3/per_seed.csv:1` reproduce every descriptive aggregate:
   arm A +0.163333333333 +/- 0.301643210965; versus shop10v+AO +0.234444444444 +/- 0.328928363244;
   versus shop10v+LH2AO -0.185555555556 +/- 0.337915687106. These are correctly labelled descriptive in
   `notes/decisions/rust_port/shop12/results/readout.txt:20-36`; none establishes improvement, inferiority or
   successful recovery of the teacher's test-time gain. LH2AO is a reference, not a bound, as the corrected plan
   says (`notes/decisions/rust_port/shop12_plan.md:75-81,127-130`).

   Counting beaten blind rows with ante <= 4 in the twelve
   `data/jackdaw_0.2.3/shop_baseline/shop12[tc]_s*/blinds.csv:1` files gives arm A +0.044444444444 +/-
   0.168896680765 and AO +0.045555555556 +/- 0.169890149784, matching the readout at lines 37-39.
   Replace **"no early loss"** in `notes/decisions/jackdaw_rust_upgrade_campaign.tsv:601` with
   **"no measured early-play loss; the AO interval remains compatible with -0.124 to +0.215 blinds."**
   This was not a non-inferiority test. Wins are correctly separate: AO 14 versus 10 of 900 copy-games,
   A 11 versus 11, verified against the twelve `runs.csv:1` exports and their >=24 blinds indicator;
   this does not demonstrate a win-rate improvement. The same 300 deals recur across the three copies.

   The reroll shift is real descriptively, including after normalizing for opportunity. From the AO
   `events.csv:1` and `visits.csv:1` exports, teacher/control rerolls per visit are 1386/4333 = 0.319871 versus
   1034/4325 = 0.239075 (copy 1), and 1476/4280 = 0.344860 versus 1028/4232 = 0.242911 (copy 2).
   Copy 3 goes the other way: 1503/4447 = 0.337981 versus 1546/4420 = 0.349774. Rerolls as a share of all
   shop/pack actions are 12.49% versus 9.63%, 14.43% versus 10.79%, and 13.50% versus 13.92% respectively;
   counts match `notes/decisions/rust_port/shop12/results/readout.txt:44-76`. Say **"the teacher continuation
   also changed observed shop behaviour, consistent with changes through the shared actor latent and subsequent
   PPO training"**, rather than claiming the direct mechanism was measured. Hand-phase imitation bypasses the
   shop-specific logit head (`scripts/shop_head.py:144-157`), while that head later consumes the shared actor
   latent (`scripts/shop_head.py:128-138`); there is no direct shop-label gradient in those batches.
   Also retain the discard-kind limit: even the passed gate does not show copied discard targets or full LH
   search. Searched-play exact agreement is actually lower for teacher copy 2 than its control (0.4727 versus
   0.5727), despite its aggregate gate gain (`results/training/agree.jsonl:4-5`, under the shop12 directory).

4. **The earlier plan review's implementation findings were addressed; checkpoint recovery no longer embeds the old closure.**
   I checked the five findings in `notes/decisions/rust_port/advisor/shop12_plan_sol_r1.md:14-83` against the
   disposition in `notes/decisions/rust_port/shop12_plan.md:113-130` and current source:
   (a) `scripts/lh_teacher.py:334-335,390-419` keeps teacher state outside the instance and installs `train` on
   a temporary subclass; its method invokes the base class's PPO train on `self`, then one teacher step.
   It no longer saves an instance `train` closure bound to an old model. The smoke checker inspects every zip's
   data and loads the final as ordinary MaskablePPO (`notes/decisions/rust_port/shop12/build/smoke_check.py:33-43`),
   then checks update coverage, manifest settings and clean control (`:44-71`); its recorded result is PASS
   (`notes/decisions/rust_port/shop12/build/smoke/smoke2_check.json:1-16,47-69`).
   (b) `scripts/lh_teacher.py:134-147,177-182,249-257` selects numeric game filenames, excludes both markers
   and refuses filenames outside the declared range or on the panel.
   (c) `scripts/lh_teacher.py:338-357` reshapes with the observation-space shape, valid before or after PPO
   flattens the buffer.
   (d) `scripts/lh_teacher.py:122-131,160-164,274-282` binds recording restarts to model/config/range and training
   to the label digest; `scripts/train_ppo_baseline.py:443-456,600-610` checks teacher presence/settings before
   writing the manifest. The deliberately mismatched recovery was refused, manifest unchanged
   (`notes/decisions/rust_port/shop12/build/smoke/smoke2_status.txt:3-6`).
   (e) Calibration and interpretation corrections are recorded before production training: median KL
   0.0000390322529711 < 0.005, coefficient 1.0 unchanged
   (`notes/decisions/rust_port/shop12/build/smoke/smoke2_check.json:13-14,47`;
   `notes/decisions/jackdaw_rust_upgrade_campaign.tsv:594-596`). The smoke records 40 games, not the earlier
   inconsistent 12 (`notes/decisions/rust_port/shop12/build/smoke/smoke_labels_summary.json:2`).

5. **The loss/NaN correction is appropriate and preceded the six production trainings.**
   `scripts/lh_teacher.py:290-302` replaces the unused discard branch's all-negative-infinity logsumexp with
   a finite fill. This avoids NaN gradients from a branch discarded by `where` when a play row has no discard
   slots; it leaves the selected play NLL unchanged and, with a legal discard, negligible finite-fill mass.
   This is a real case: the production replay report counts 753/601/650 used labels without any discard slot
   (`notes/decisions/rust_port/shop12/results/labels/replay_check.jsonl:1-3`). The regression directly checks a
   finite loss and gradient for such a play row (`tests/test_shop12.py:176-184`; read, not run here).
   The final-code preflight records ten teacher updates, no NaN, successful A/AO evaluation on non-panel deals
   (`notes/decisions/rust_port/shop12/build/preflight/preflight.txt:1-8`). Git diff from `05fa96b` to `3f327d60`
   confirms the recorder/hook did not change: only this NLL branch changed in `lh_teacher.py`.
   All production manifests name clean `3f327d60` and the pinned a6471310 native module
   (for example `notes/decisions/rust_port/shop12/results/training/manifest_shop12t_s1.json:52-67`).
   Production logs have 391 records each, exactly one imitation step each, no duplicate/missing 2560-step grid
   entries and no NaN/Infinity. Their first/last counters are 4006912/5005312, 4006512/5004912,
   4006912/5005312 (`notes/decisions/rust_port/shop12/results/training/teacher_shop12t_s1.jsonl:1,391`,
   and the corresponding s2/s3 files at lines 1 and 391). This is 1,000,960 added steps: the declared +1M
   rounded up to a whole rollout, equally for both arms, not a differing training budget.

6. **Labels, network inputs and the plain control: no new leakage or treatment-confound defect found.**
   Recording identities pin the three shop10v model hashes and disjoint ranges 311000-311599,
   312000-312599 and 313000-313599, arm LH2AO, obs v2 and the LH configuration
   (`notes/decisions/rust_port/shop12/results/labels/recording_s1.json:1`, s2/s3 likewise).
   The recorder refuses panel overlap (`scripts/lh_teacher.py:150-157`); loaders separate held-out deals
   before selecting labels (`:240-265`). The sink copies the observation/mask/action types at the same decision
   as network prediction and before the selected action executes
   (`scripts/rust_scripted_shop.py:1113-1129`; `scripts/lh_teacher.py:39-54,110-118`). Recorded greedy network
   choices replayed on 9809/9809, 9754/9754 and 9801/9801 decisions, not only a sample
   (`notes/decisions/rust_port/shop12/results/labels/replay_check.jsonl:1-3`;
   checker `notes/decisions/rust_port/shop12/build/replay_check.py:29-47`). Replay supports input/action alignment;
   it alone is not a new proof of native/Python observation equality, which relies on the existing v2 route checks
   and unchanged native/observation implementation in this pass.

   Forced/searched filtering matches the plan (`scripts/lh_teacher.py:57-72,254`);
   LH v2 still steps aside under its public-view gates, scrubs/sorts its view and uses independent preview RNG,
   not the deal or live deck order (`scripts/lookahead_hand_rule.py:238-278,352-390`;
   isolation assertion at `scripts/rust_scripted_shop.py:1118-1125`). I found no panel-label path.
   Teacher batches use the actual masked policy distribution and PPO optimizer/gradient clip after PPO
   (`scripts/lh_teacher.py:344-386,410-412`), rather than a raw action head or modified reward.
   Control commands omit the flags (`scripts/shop12_mac_lanes.sh:89-100,270-273`);
   the diff of `train_ppo_baseline.py` from before shop12 adds conditional teacher code only.
   Each control/teacher manifest pair has the same starting hash, training seed, environment flags and effective
   learning rate/entropy; the control has no teacher settings or attachment (s1 example:
   `notes/decisions/rust_port/shop12/results/training/manifest_shop12c_s1.json:2-79,109` versus
   `manifest_shop12t_s1.json:2-84,115-134` in that directory; s2/s3 checked too).
   The restarted TRAIN-prefixed deal streams and AO's absence during PPO are disclosed design limitations,
   shared by both continuations (`notes/decisions/rust_port/shop12_plan.md:57-60`), not concealed panel leakage.

7. **Identity, validity and recovery evidence support this result, within the committed-artifact audit limit.**
   All 3600 blinds entries in `notes/decisions/rust_port/shop12/results/validity.json:1` equal the matching
   `per_seed.csv` values by awk comparison. The twelve `runs.csv:1` exports have 300 unique panel deals each,
   zero masked actions/dead ends and consistent wins; the twelve `game_end.csv:1` exports contain 3600 rows
   with no truncation. Expected identities use v2 for training/evaluation, no LH block, AO only on AO, and the
   six distinct pinned finals (`notes/decisions/rust_port/shop12/results/E12.json:3-608`;
   `notes/decisions/rust_port/shop12/results/verify_pins.txt:1-11`). Validity checks identity equality, accounting
   and coverage (`scripts/shop12_check.py:296-329`), and record/readout bind to the validated result bytes
   (`:374-417,559-610`). The result hash 9d4a7dd4 agrees across
   `notes/decisions/rust_port/shop12/results/results.sha256:1`, `record.txt:1`, `readout.txt:3` and validity;
   the historical comparator hashes also match the stated prior pins (`verify_pins.txt:8-10`).
   Production needed no recovery: manifests have one teacher attachment each and no recovery entries;
   pipeline shows both waves successful and panel/validity/record/readout completed
   (`notes/decisions/rust_port/shop12/results/pipeline_status.txt:4-22,38`). Source diff from production commit
   `3f327d60` to reviewed HEAD is empty for the five reviewed implementation files.
   The raw Mac `results.json`, label NPZs and model zips are not in this checkout, so I verified recorded hash
   consistency and exported-row arithmetic, not their bytes by a fresh hash or model execution. Agreement output
   identifies models by path rather than hashing each model/label set itself; the successful sequential pipeline
   and manifests supply that provenance here (`results/pipeline.sh:45-60`, under the shop12 directory).
   I found no contradictory identity or recovery record that makes the measured contrast uninterpretable.

8. **Non-blocking audit-trail cleanup: the original smoke status is stale and its script does not propagate checker failure.**
   `notes/decisions/rust_port/shop12/build/smoke/smoke2_status.txt:7-8` says `smoke_check exit=1` and then
   ALLDONE, whereas the later `smoke2_check.json:68-69` says no failures/PASS. Git history explains the correction:
   `dd0b11d0` and `1df41197` repaired the checker's import path; `160b18df` accounted for the off-grid recovery
   checkpoint and rollout overshoot. The campaign explicitly records a corrected smoke PASS
   (`notes/decisions/jackdaw_rust_upgrade_campaign.tsv:594`); the latest JSON and the fixed code address the
   earlier review. Preserve that history and identify the later checker invocation/commit in the close-out rather
   than citing the original ALLDONE as proof of success. For future use, make `smoke2.sh` stop on the checker exit
   (`notes/decisions/rust_port/shop12/build/smoke2.sh:43-44` currently only logs it). This does not call for rerunning
   this pass: production did not recover, and final-code preflight plus complete finite production logs cover
   the subsequent loss fix.

9. **Next pass recommendation (five sentences).**
   Prefer a small controlled PPO pass with late-game training starts, following the branch already specified for
   NO MEASURED READING in `notes/decisions/rust_port/shop12_plan.md:79-81`, while retaining the plain-continuation
   comparator and full-run panel evaluation from Ante 1. The teacher clearly changed its trained targets, but
   +0.097 +/- 0.310 does not justify automatically promoting shop12t or paying for a larger otherwise identical
   label collection (the recorded collection took about 3 h 27 min, 10:07-13:34 SGT;
   `notes/decisions/rust_port/shop12/results/labels/record_status.txt:1-14`). Pre-register training-only, diverse
   late-game starting states with correct full-state restoration and separate evaluation deals, so the change
   buys more relevant practice without selecting panel successes or judging performance only from rescued starts.
   If the next questions round instead chooses teaching, favor labels on the student's own visited states and a
   concrete input/target improvement for discard choices over merely increasing the same fixed pool. Keep that
   future choice a new approved plan: this result neither proves teaching useless nor licenses tuning on this panel.

Reproduction of the primary calculation (awk only; run from the repository root):

```sh
awk -F, '
{ gsub(/\r/, "") }
$1 ~ /^shop12[tc]_s[123]\+ov2\+shopAO$/ {
  b[$1,$3]=$4+0; seen[$1,$3]++
}
END {
  for (s=100000;s<100300;s++) {
    x=0
    for (k=1;k<=3;k++) {
      t="shop12t_s" k "+ov2+shopAO"
      c="shop12c_s" k "+ov2+shopAO"
      if (seen[t,s]!=1 || seen[c,s]!=1) bad++
      d=b[t,s]-b[c,s]; x+=d/3
      sums[k]+=d; squares[k]+=d*d
    }
    sum+=x; ss+=x*x
  }
  m=sum/300; h=1.96*sqrt((ss-sum*sum/300)/299/300)
  for (k=1;k<=3;k++) print "copy",k,"sum",sums[k],"sumsq",squares[k]
  printf "bad=%d sum=%.12f sumsq=%.12f P=%.12f h=%.12f CI=[%.12f,%.12f]\n",bad,sum,ss,m,h,m-h,m+h
}' data/jackdaw_0.2.3/per_seed.csv
```
