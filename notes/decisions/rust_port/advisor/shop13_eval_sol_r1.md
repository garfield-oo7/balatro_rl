AGREE

Fresh GPT-6.1-Sol result review, one round, at commit
`6b445a86b05db82ee9547cbaf204975d6128f6c2`, 14 Nov 2026 (SGT).
No blocking findings under the requested standard: the reported numbers and the registered
NO MEASURED READING verdict are correct. Only this requested review file was written; no
code edits, commits, Python, pytest, cargo, builds, training or panels were run. The pre-existing
untracked `notes/decisions/rust_port/shop10/build/regression_run.sh` was left untouched.

1. **[note] P, arm A and the win counts independently reproduce.**
   Reproduction A below reads `data/jackdaw_0.2.3/per_seed.csv`, checking exactly one row for
   each matched copy/deal. P has copy differences -0.373333333333, +0.260000000000 and
   +0.366666666667; their difference sums/squared-difference sums are (-112, 9120),
   (78, 6382), (110, 8152). Averaging the three differences within each deal first gives
   `sum(D_s)=25.333333333333`, `sum(D_s^2)=2598.888888888891`, then
   **P = +0.084444444444 +/- 0.333483913210**, CI **[-0.249039468766, +0.417928357655]**.
   Thus +0.084 +/- 0.333 and NO MEASURED READING follow the frozen rule, after the gate;
   neither HELPS nor HURTS applies (`shop13_plan.md:60-65`; `scripts/shop13_check.py:486-504,546-560`).
   This is uncertainty over 300 deals conditional on these three trained copies, not a
   confidence interval over 900 independent deals or over all possible training copies.
   Arm A reproduces **+0.067777777778 +/- 0.310640118918**, CI
   [-0.242862341141, +0.378417896696], with copy differences -0.223333333333,
   +0.196666666667, +0.230000000000. AO wins are (5,8,8) versus (2,1,5), **21 versus 8
   of 900**; A wins are (4,5,8) versus (1,2,4), **17 versus 7 of 900**. These match
   `shop13/results/out/readout.txt:8-24` and `readout.json:2-146`; wins remain descriptive.

2. **[note] Validity passed on the exported evidence, not merely on a status label.**
   All twelve cells have 300 runs and 300 game-end rows, with panel deals 100000-100299
   exactly once in each stream. Awk checks of the twelve `data/jackdaw_0.2.3/shop_baseline/shop13*/`
   `runs.csv` and `game_end.csv` files found zero masked actions, dead ends, truncations,
   unexpected terminal outcomes or disagreement between the run's won flag and game-end
   outcome. All 3600 run blind counts match `per_seed.csv`; all 3600 values in
   `shop13/results/out/validity.json` also match it. Flattening the expected and exported
   identity JSON with awk gives 486 fields on each side, zero differences or extras after
   excluding the export's added `model` path and `thresholds` fields: v2 on training and
   evaluation, AO only on AO, no LH, and the pinned distinct model hashes.
   Independent checks of all 1800 AO run rows and their `ao_firings.csv` reproduce the
   engine/agent/swap accounting, firing counts and Ante 3-8 scope without failure.
   The checks in `scripts/shop13_check.py:290-324` call coverage, accounting and exact
   identity comparison (`scripts/shop11_check.py:254-283`; `scripts/shop10_check.py:238-253`).
   `validity.txt:1-13` agrees; the pipeline records validity, record and readout exits 0
   and ALLDONE (`shop13/results/pipeline_status.txt:16-21,37`). Recording/readout bind to
   the validated result bytes (`scripts/shop13_check.py:368-411,629-675`), and the recorded
   result hash b3a281f4e3553a96 agrees across validity, results.sha256, record.txt and readout.
   Audit limit: raw Mac panel `results.json`, model zips and full bank files are not here;
   I checked their recorded provenance against committed exports, not their bytes by rerunning
   models or freshly hashing those unavailable files.

3. **[note] Exposure is the specified policy-step dose and passes AM1 in every copy.**
   The denominator is all added policy steps, not lifetime checkpoint steps, replayed
   prefix actions or completed episodes alone. `LateStartLayer.step_wait` increments it
   once per policy action and counts that action as late according to the slot's current
   game; replay happens separately through `step_one_arrays`, and `close` logs final totals
   (`scripts/late_starts.py:70-83,203-250`). Reproduction B on each gzipped production log gives:

   - Copy 1: 245235 / 1000960 = **0.244999800192**; 7371 unique starts, indices 0-7370.
   - Copy 2: 245234 / 1000960 = **0.244998801151**; 7047 unique starts, indices 0-7046.
   - Copy 3: 245627 / 1000960 = **0.245391424233**; 7404 unique starts, indices 0-7403.

   Each has 201 monotone totals rows, one final row and no counter reset/recovery segment.
   Independently summing completed late episode lengths and adding unfinished late suffixes
   gives exactly the same three late-step totals. Completed/all unfinished policy steps are
   1000589/371, 1000799/161 and 1000714/246; the unfinished experience is not omitted.
   Ended late/all episodes are 7371/14646, 7046/14284 and 7402/14600; their mean late/fresh
   lengths reproduce 33.270/103.829, 34.801/104.392 and 33.174/104.913. This is about half
   the games but about a quarter of the policy steps, exactly the amended dose description;
   it does not measure a change in Ante 5+ step share against control. All copies exceed
   **0.15**, though none exceeds the superseded 0.25 (`shop13_plan.md:90-100`;
   `scripts/shop13_check.py:424-493`; `readout.txt:4-7`).

4. **[note] AM1 was recorded before production training; fix the approximate prose time.**
   Campaign row **608** records the smoke-only amendment at **15:28:04 SGT**. Row **610**
   records production starting **15:33:39 SGT**, also the first row of `pipeline_status.txt`:
   the amendment precedes production by 5 min 35 s. The panel only starts at **16:18:01 SGT**.
   Git ancestry supplies stronger evidence than the approximate prose: amendment commit
   `154a2795` and checker commit `03bdf732` precede production commit `4ba22ae6`; that production
   commit already contains campaign row 608 and plan section 8. The reviewed implementation
   files have no diff from `4ba22ae6` to reviewed HEAD. The recorded rationale uses smoke
   lengths 32.0 versus 103.0, late-frac stays 0.5, and the rerun smoke ends ALLDONE at
   **15:32:49 SGT** with 22872/102400 policy steps, 713 starts and 712/1483 ended late/all games
   (`shop13/build/smoke/smoke_status.txt`; campaign rows 608-609).
   The plan section 8 heading and Round 14 Q7 say approximately **15:45 SGT**, which conflicts
   with this trail and should be corrected in the write-up. That imprecise label is not
   evidence of a post-result amendment: the actual amendment is already in the launch commit.
   The documented source is smoke episode lengths, not production PPO/panel outcomes;
   production bank collection is separate training-state preparation and had already finished.

5. **[note] No panel leak, bank reuse, reward shortcut or evaluation loophole was found.**
   `scripts/late_starts.py:40-43,107-165` uses numeric deals 13000000 + K*100000 + j,
   j=0..9999 here: ranges 13100000-13109999, 13200000-13209999 and 13300000-13309999,
   disjoint from panel 100000-100299. The recorder selects one uniformly drawn Ante 4+
   boundary per reaching game, without filtering on eventual wins. Reproduction B verifies
   every consumed deal equals that formula, with no repeated bank index/deal and zero panel
   overlap; actual consumed maxima are 13108047, 13207977 and 13308222.
   Used entries 7371/7047/7404 fit inside banks 9154/8825/8989. Bank metadata hashes and start
   model hashes agree with each treatment manifest (`shop13/results/banks_status.txt:2-4`;
   `shop13/results/training/shop13l_sK_manifest.json`). Across the six manifests, 177 common
   scalar args/engine/init/effective fields match within copy after excluding run name and
   treatment settings: matching shop12c starts, seed, flags, v2, module a6471310, effective
   learning rate 1e-4, entropy 0.01 and no recovery. Both arms request +1M; the treatment logs
   show 1000960 actual added steps, the normal whole-rollout overshoot. The treatment's shifted
   fresh TRAIN deal stream and replay-inclusive training diagnostics are disclosed, not panel data.
   Restores must match the bank hash; the committed ten-deal replay gate has zero mismatches
   in hashes, observations, masks, rewards and terminal flags (`shop13/build/replaytest.json`;
   `scripts/late_starts.py:279-317`). Prefix rewards are discarded and reward/cap history is replayed.
   Panels use the ordinary evaluation environment and `env.reset(seed=seed)` from Ante 1,
   not LateStartLayer (`scripts/rust_shop_panel.py:257-284`; `scripts/rust_scripted_shop.py:1048-1051`);
   every first blind in the exports is Ante 1. All 3600 exported blind-stream beaten totals
   match the run counts, and every one of the 53 wins across the twelve cells has an explicitly
   beaten Ante 8 Boss row. There are no Sort/Swap shop events, the maximum recorded game
   length is 247 steps, and all validity/step checks above are clean. This supports a clean
   loophole review within the committed-artifact scope; the descriptive win increase does not
   override P or establish a reliable win-rate improvement.

6. **[note] The descriptive numbers reproduce; retain the stated qualifications.**
   Reproduction A gives shop13l+AO versus recorded shop12c+AO **+0.351111111111 +/-
   0.330491056168**, CI [+0.020620054943, +0.681602167279], matching `readout.txt:18-22`.
   This comparison combines the late-start treatment with **+1M more training** than shop12c;
   it cannot isolate the benefit of late starts, despite its positive interval. Campaign row
   612 explicitly states this confound; retain that phrase beside the comparison in prose
   (the generated readout labels it descriptive but does not spell out the budget confound).
   Reproduction C counts beaten blind-stream rows and gives Antes 1-4 AO **-0.076666666667
   +/- 0.177341648967**, CI [-0.254008315634, +0.100674982300], not proof of early-play harm
   or proof of no harm. For Ante 5+ AO, late-start versus control sums/denominators are
   964/222 versus 1026/239, 1148/236 versus 1085/237, and 1173/234 versus 1029/225;
   the mean of the three conditional-mean differences is **+0.258430066824**.
   These are different reaching-game sets, explicitly **unpaired, descriptive, no CI**;
   do not call this a paired or causal late-game gain. The definitions and text correctly
   distinguish these summaries (`scripts/shop13_check.py:513-542,605-617`;
   `readout.txt:25-30`; `readout.json:721-845,923-995`).

7. **[note] Next-pass view (four sentences).**
   Run the already-fixed shop14 OH rule on the **shop13c_s1-s3 finals**, comparing OH+AO with
   AO on those same models, as Round 14 Q9 specifies the rule's shape.
   NO MEASURED READING supplies no primary evidence to promote shop13l, and its descriptive
   win tail is not a replacement promotion rule (`shop13_plan.md:69-70` promotes it on HELPS).
   Shop13c preserves the newest plain continuation lineage used in Round 14 Q2, so there is
   no demonstrated reason to roll back to shop12c either.
   Freeze that base and the firing-exposure gate in shop14's own plan before its evaluation,
   so the test measures the owner's shop habits on a common base.

Awk reproduction A (repository root; q=1 primary AO, q=2 descriptive A, q=3 recorded shop12c AO):

```sh
awk -F, '
{ gsub(/\r/, "") }
$1 ~ /^shop(13[lc]|12c)_s[123]\+ov2(\+shopAO)?$/ {
  b[$1,$3]=$4+0; seen[$1,$3]++; rows[$1]++
  if ($2!="greedy" || $3<100000 || $3>100299) badrow++
  if ($4>=24) wins[$1]++
}
END {
  for (q=1;q<=3;q++) {
    suff=(q==2 ? "+ov2" : "+ov2+shopAO")
    yr=(q==3 ? "shop12c" : "shop13c")
    sum=ss=bad=wx=wy=0
    for(k=1;k<=3;k++) sums[k]=squares[k]=0
    for (s=100000;s<100300;s++) {
      x=0
      for (k=1;k<=3;k++) {
        t="shop13l_s" k suff; c=yr "_s" k suff
        if (seen[t,s]!=1 || seen[c,s]!=1) bad++
        d=b[t,s]-b[c,s]; x+=d/3
        sums[k]+=d; squares[k]+=d*d
      }
      sum+=x; ss+=x*x
    }
    m=sum/300; h=1.96*sqrt((ss-sum*sum/300)/299/300)
    print "contrast",q,"control",yr,"suffix",suff
    for (k=1;k<=3;k++) {
      t="shop13l_s" k suff; c=yr "_s" k suff
      hk=1.96*sqrt((squares[k]-sums[k]*sums[k]/300)/299/300)
      printf "copy %d sum=%d sumsq=%d d=%.12f h=%.12f wins=%d/%d\n",k,sums[k],squares[k],sums[k]/300,hk,wins[t],wins[c]
      wx+=wins[t]; wy+=wins[c]
    }
    printf "bad=%d sum=%.12f sumsq=%.12f D=%.12f h=%.12f CI=[%.12f,%.12f] wins=%d/%d\n",bad,sum,ss,m,h,m-h,m+h,wx,wy
  }
  for(n in rows) if(n~/^shop13/) {cells++; total+=rows[n]; if(rows[n]!=300) badcell++}
  printf "shop13 cells=%d rows=%d bad_cells=%d bad_mode_or_deal=%d\n",cells,total,badcell,badrow
}' data/jackdaw_0.2.3/per_seed.csv
```

All three contrasts print bad=0; coverage prints cells=12, rows=3600, bad_cells=0,
bad_mode_or_deal=0. The numerical outputs are in findings 1 and 6 above.

Awk reproduction B (raw exposure, independent unfinished-game accounting, bank range/no-reuse):

```sh
for k in 1 2 3; do
zcat "notes/decisions/rust_port/shop13/results/training/shop13l_s${k}_late_starts.jsonl.gz" | awk -v k="$k" '
function val(key, x) {
  x=$0; sub(".*\"" key "\"[[:space:]]*:[[:space:]]*", "", x)
  sub(/[,}].*/, "", x); gsub(/["[:space:]]/, "", x); return x
}
/"event": "late_start"/ {
  i=val("env")+0; idx=val("bank_index")+0; j=val("j")+0; deal=val("deal")+0
  if(idx!=starts || used[idx]++ || deals[deal]++) badindex++
  if(deal!=13000000+k*100000+j || j<0 || j>=10000) baddeal++
  if(deal>=100000 && deal<=100299) overlap++
  if(!starts || deal<min) min=deal; if(deal>max) max=deal
  active[i]=1; starts++; antes[val("ante")+0]++
}
/"event": "episode_end"/ {
  i=val("env")+0; ep=val("episode")+0; n=val("policy_steps")+0; l=(val("late")=="true")
  if(ended[i,ep]++ || l!=active[i]) badend++
  sumsteps[i]+=n; completed+=n; latesteps+=n*l; lateends+=l; ends++; active[i]=0
}
/"event": "totals"/ {
  t=val("total_steps")+0; l=val("late_steps")+0
  if(t<lastt || l<lastl) resets++
  lastt=t; lastl=l; totals++; if(val("final")=="true") finals++
}
END {
  independent=latesteps
  for(i=0;i<5;i++) {u=lastt/5-sumsteps[i]; unfinished+=u; if(u<0) badend++; if(active[i]) independent+=u}
  printf "copy=%d total=%d late=%d share=%.12f independent_late=%d completed_steps=%d unfinished=%d totals=%d finals=%d resets=%d\n",k,lastt,lastl,lastl/lastt,independent,completed,unfinished,totals,finals,resets
  printf "starts=%d ends=%d late_ends=%d mean_late=%.12f mean_fresh=%.12f bad_index=%d bad_deal=%d panel_overlap=%d bad_end=%d deals=[%d,%d]\n",starts,ends,lateends,latesteps/lateends,(completed-latesteps)/(ends-lateends),badindex,baddeal,overlap,badend,min,max
  for(a=4;a<=8;a++) print "ante",a,"starts",antes[a]
}'
done
```

All three copies print bad_index=0, bad_deal=0, panel_overlap=0, bad_end=0 and resets=0.
The five-slot unfinished calculation applies because these logs are single uninterrupted
processes with n_envs=5, as their manifests specify; it is not a general rollback/recovery estimator.

Awk reproduction C (Antes 1-4 and the conditional Ante 5+ descriptives):

```sh
awk -F, '
{gsub(/\r/,"")}
FNR==1 {n=split(FILENAME,p,"/"); cell=p[n-1]; sub(/\+ownshop$/,"",cell); next}
{
 if($3<=4 && $14=="beaten") early[cell,$1]++
 if($3>=5) {reached[cell,$1]=1; late[cell]+=($14=="beaten")}
 if($2==1 && ($3!=1 || $8!=300)) badstart++
}
END {
 for(arm=1;arm<=2;arm++) {
  suff=(arm==1 ? "+ov2" : "+ov2+shopAO"); sum=ss=0
  for(s=100000;s<100300;s++) {
   x=0
   for(k=1;k<=3;k++) x+=(early["shop13l_s" k suff,s]-early["shop13c_s" k suff,s])/3
   sum+=x; ss+=x*x
  }
  m=sum/300; h=1.96*sqrt((ss-sum*sum/300)/299/300)
  printf "early arm=%s D=%.12f h=%.12f CI=[%.12f,%.12f]\n",suff,m,h,m-h,m+h
  D=0
  for(k=1;k<=3;k++) {
   l="shop13l_s" k suff; c="shop13c_s" k suff; nl=nc=0
   for(s=100000;s<100300;s++) {nl+=reached[l,s]; nc+=reached[c,s]}
   d=late[l]/nl-late[c]/nc; D+=d/3
   printf "late copy=%d l=%d/%d=%.12f c=%d/%d=%.12f d=%.12f\n",k,late[l],nl,late[l]/nl,late[c],nc,late[c]/nc,d
  }
  printf "late arm=%s D=%.12f\n",suff,D
 }
 printf "bad_Ante1_start=%d\n",badstart
}' data/jackdaw_0.2.3/shop_baseline/shop13[lc]_s[123]+ov2+{ownshop,shopAO}/blinds.csv
```

Output matches finding 6 (arm A: early -0.068888888889 +/- 0.176589495000;
conditional late +0.198455484953); bad_Ante1_start=0.
