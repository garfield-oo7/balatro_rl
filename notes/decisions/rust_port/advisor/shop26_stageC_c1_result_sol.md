# Shop26 Stage C1 result review

AGREE

Frozen v3 supports the reported mechanism routes and the sole confirmatory endpoint, C2-O at two-sided alpha 0.05. I independently recomputed the C1 counts and contrasts from the three official raw shards and checked the decision and receipt against the first C2-O lane's start.

## BLOCKING objections

None.

## Route and admission

1. **Counted cohort.** The three official shard hashes match the cohort receipt. Each cell has each of the 2,000 frozen deals exactly once. The raw rows reconcile with `runs.csv` and the beaten events in `blinds.csv.gz`. The raw rows show zero masked actions and dead ends, and wins coincide with 24 blinds. The launch manifest hashes, cells, ordered deals, and code pins match the panel bindings. The shard identities carry the pinned official Mac wheel and dependency versions. The close records valid cells and AO evidence. The campaign records nine complete fresh lanes. [C1 cohort receipt](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/notes/decisions/rust_port/shop26/stageC/c1/receipts/c1_cohort.json) · [Campaign log](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/notes/decisions/jackdaw_rust_upgrade_campaign.tsv:1208)
2. **O.** The no-collapse line passes. O's acquisition rate is lower than P's in lineage 1 and ties P's in lineage 2. Strict comparison is binding. Route step 3 gives **NO BUYING CHANGE**, before the keeping route. Its 21 acquisitions are below the standalone keeping floor. The complete O and P cohort and the passing no-collapse line make C2-O eligible. [Frozen pre-registration, sections 5.1 and 5.4](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/notes/decisions/rust_port/shop26/stageC_prereg.md:246) · [C2-O eligibility receipt](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/notes/decisions/rust_port/shop26/stageC/c1/receipts/c2o_eligibility.json)
3. **OT.** No collapse passes and both strict comparisons pass in all three lineages. The bank and probe counts clear coverage. The `took` line fails in all three lineages, so step 4 gives **did not take** and blocks conditional C2. Step 5 requires the applicable earlier steps to pass. Its keeping measurement fails the sale cap and passes the live-entry floor, but the BOUGHT, NOT KEPT route and its K1 amendment are bypassed. The wording settles this branch directly. [Frozen pre-registration, sections 4.1 and 5.1](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/notes/decisions/rust_port/shop26/stageC_prereg.md:253)
4. **Family and timing.** Both arms are ineligible for conditional C2, so the two-screen branch and Holm correction are bypassed. C2-O alone uses two-sided alpha 0.05, a copy-level equal-lineage contrast, and 24 residual degrees of freedom. The Mac eligibility receipt was created at **09:32:10 SGT** and matches the committed hash. Commit `bfabbbfa9` recorded the family at **09:32:38 SGT**. The Mac queue log records the first lane at **09:34:57 SGT**. This satisfies the pre-lane family-recording rule. [Frozen joint rule](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/notes/decisions/rust_port/shop26/stageC_prereg.md:291) · [Committed family](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/notes/decisions/rust_port/shop26/stageC/c1/c1_result.md:62)
5. **Environment deviation.** The log documents an admission refusal for the local wheel, exclusion of its outcomes from the C1 readout, and a fresh pass on the approved wheel using the same launch manifests. I verified those manifest and environment bindings on the official shards. This restored the frozen evaluation without changing its recipe, sample, or rule, so a logged deviation is appropriate. I used the official shards in the recomputation. The campaign log records the post-close equality check across the two sets of games. I independently confirmed that all six original and official probe JSONs on the Mac are byte-identical. [Plan validity](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/notes/decisions/rust_port/shop26_plan.md:310) · [Correction and official rerun](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/notes/decisions/jackdaw_rust_upgrade_campaign.tsv:1215)

## Recomputed numbers

Each cell played 2,000 games. I counted `c_acq` Blueprint rows with `how` equal to `buy` or `pick`. I counted live entries on the actual order and checked the recorder's `live` flags against target compatibility. Every Blueprint entry was unique by game and entry step within its copy. [Readout code](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/notes/decisions/rust_port/shop26/stageC/readout/c1_readout.py:119) · [Recorder](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/scripts/shop26_stage_c.py:267)

| Arm | Lineage | Buys + picks | Acquisitions per 1,000 | Live Blueprint entries per 1,000 | Blinds | Wins |
|---|---|---:|---:|---:|---:|---:|
| P | 1 | 6 + 3 | 4.5 | 16.0 | 29,372 | 28 |
| P | 2 | 2 + 1 | 1.5 | 18.0 | 29,436 | 29 |
| P | 3 | 4 + 0 | 2.0 | 11.5 | 28,615 | 46 |
| O | 1 | 7 + 1 | 4.0 | 19.0 | 30,116 | 33 |
| O | 2 | 2 + 1 | 1.5 | 18.5 | 29,739 | 42 |
| O | 3 | 10 + 0 | 5.0 | 38.0 | 30,171 | 64 |
| OT | 1 | 12 + 5 | 8.5 | 30.5 | 29,212 | 29 |
| OT | 2 | 11 + 2 | 6.5 | 20.5 | 29,568 | 46 |
| OT | 3 | 19 + 1 | 10.0 | 36.0 | 29,246 | 56 |

For keeping, I matched each acquisition to its first later removal by copy, deal, and sort ID. A voluntary sale qualifies through acquisition blinds completed plus one, including the acquisition shop. The sale denominator is all acquisitions. I joined sales to their same-copy snapshots by removal step. The recorder's observed share includes windows resolved by an early sale or forced removal. [Window classifier](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/scripts/shop26_stage_c.py:327)

| Arm | Acquired | Sold in window | Forced in window | Game ended in window | Kept through window | Live / held entries |
|---|---:|---:|---:|---:|---:|---:|
| P | 16 | 4 (25.0%) | 0 | 4 | 8 | 91 / 98 |
| O | 21 | 1 (4.8%) | 0 | 3 | 17 | 151 / 158 |
| OT | 50 | 14 (28.0%) | 0 | 6 | 30 | 174 / 188 |

Among the 14 OT sales, 13 had an empty actual target and 8 would have had a compatible target under immediate AO1. Frozen opportunity counts also reproduce. P bought the first eligible offer in 12 of 406 copy-deals, O in 19 of 473, and OT in 42 of 413. All three clear the 100-opportunity reporting floor. Eligible Blueprint visits were 421, 486, and 424. Blueprint pack picks were 4 of 46, 2 of 45, and 8 of 47 displayed Blueprint cards. The recorder calls K's eligibility check before acting, then tracks the offer by sort ID. These conversion shares describe the shops reached by each policy. [Opportunity recorder](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/scripts/shop26_stage_c.py:185)

For the probes, I matched every reported path to the frozen manifest and recomputed the product of the two action probabilities and the median for each full-board Blueprint group. All saved-state and alternate-sale checks report success. The +500k milestone falls between the completion of update 195 at +499,200 and update 196 at +501,760. The stayed comparison uses OT and matched P finals at update 391. The six final model hashes match their C1 launch manifests. [Probe bindings](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/scripts/shop26_probe.py:86) · [Frozen probe manifest](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/notes/decisions/rust_port/shop26/stageC/facts/out/bank_probe_manifest.json)

| Lineage | Full-board paths | OT at update 195 | OT final | P final | Final OT / P |
|---|---:|---:|---:|---:|---:|
| 1 | 21 | 0.00864533 | 9.45869e-5 | 5.16905e-6 | 18.3 |
| 2 | 24 | 0.01349519 | 1.21982e-5 | 3.78434e-9 | 3,223 |
| 3 | 28 | 0.03366999 | 1.57481e-4 | 2.61837e-10 | 601,447 |

The three update-195 medians fall short of 0.05. All final ratios clear 10, and all OT final medians fall short of 0.01. Both teacher lines therefore fail.

For blinds, I subtracted matched copies deal by deal and averaged the three lineage differences equally. For each of 10,000 bootstrap draws I resampled one shared vector of deal indices across all three lineages and held the trained copies fixed. This matches the frozen method and reproduces the reported intervals to display precision. [Blinds readout code](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/notes/decisions/rust_port/shop26/stageC/readout/c1_readout.py:268)

| Contrast | Lineage 1 | Lineage 2 | Lineage 3 | Equal-lineage mean | Paired 95% interval |
|---|---:|---:|---:|---:|---:|
| O − P | +0.3720 | +0.1515 | +0.7780 | +0.433833 | [+0.306996, +0.560837] |
| OT − P | −0.0800 | +0.0660 | +0.3155 | +0.100500 | [−0.022500, +0.224175] |
| OT − O | −0.4520 | −0.0855 | −0.4625 | −0.333333 | [−0.457171, −0.205833] |

P, O, and OT total 87,423, 90,026, and 88,026 blinds over 6,000 games each. Both candidate differences against P clear −0.33. Total wins reproduce at 103, 139, and 131.

## NON-BLOCKING notes

- **Correct the campaign timestamps.** Rows 1219 and 1220 state 09:45 and 09:46 SGT, later than the recorded launch. Add a superseding row with the commit, receipt creation time, and first lane time above. Row 1221 also truncates the P and O selected-slot seed ranges. The explicit table gives P seeds from 100 through 220 and O seeds from 250 through 370, with five specified seeds per lineage. The lane launch row agrees with the table. [Campaign rows](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/notes/decisions/jackdaw_rust_upgrade_campaign.tsv:1219) · [Frozen seed slots](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/notes/decisions/rust_port/shop26/stageC/seed_slots.tsv)
- **Keep the blinds interpretation tied to these copies.** Say “O averaged 0.434 more blinds on these deals across the three trained lineage pairs. The interval reflects deal variation for these copies. C2-O tests whether the gain repeats with freshly trained copies.” O bought 19 Blueprints and picked 2, versus P's 12 buys and 4 picks. O missed the all-three-lineage acquisition gate and had more live entries in every lineage. The data leave Blueprint's contribution open. Say “OT acquired more Blueprints than P and averaged 0.333 fewer blinds than O in these copies.” The sales describe compatibility at a particular board order. Target strength and why a sale happened remain open. [C1 write-up](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/notes/decisions/rust_port/shop26/stageC/c1/c1_result.md:78)
- **Restore the frozen bank context in the final C1 write-up.** Section 4.1 calls for this in every write-up. The probe states came from AO2 games, and each retained trade is legal and funded, matches AO1-ranked K's choice, and has the same copied joker. The Stage B value of +0.83 belongs to the full AO2 Blueprint-only group. The retained subset's value under AO1 is unknown. [Frozen bank context](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/notes/decisions/rust_port/shop26/stageC_prereg.md:176)
- **Include the available training exposure and state its limit.** Plan section 4 requests absolute Blueprint-holding game counts per training copy. The readout has buy, pick, and sale counts plus games holding either copier. State that the absolute Blueprint-only holding count is unavailable from that aggregate. The 100-game split belongs to the took-but-did-not-stay branch. This cohort routed through did-not-take. The next teacher diagnosis is implementation and agreement on the fitting labels. [Training exposure and routes](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/notes/decisions/rust_port/shop26_plan.md:221)
- **Scope the sale snapshot join to a copy.** The current descriptive lookup pools snapshots by deal and sort ID without the lineage. OT has two real collisions, at deal 973698 sort ID 65 and deal 973573 sort ID 61. All sales at those keys fall outside the sale window. I checked every within-window sale against its own copy and step and reproduced the published counts and targets. Join snapshots within each copy before pooling, using the removal step to identify the matched sale. [Sale snapshot join](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/notes/decisions/rust_port/shop26/stageC/readout/c1_readout.py:179)
- **Carry the admission checks into C2-O.** The log search shows 939000–939999 and 974000–974999 reserved in the freeze row, with no later competing use in the reviewed log. The launch records zero prior seed and prefix collisions across both machines. Confirm each lane's first resets and prefix against slots 1–5 in each P and O lineage and preserve its receipt binding. Before counted evaluation, bind every scheduled model and both ordered blocks in the C2-O manifests. Use greedy AO1 and the official Mac `.venvs/py-rust023` for evaluation and close. A Linux evaluation share requires the short Linux–Mac identity check first. [Freeze and launch rows](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/notes/decisions/jackdaw_rust_upgrade_campaign.tsv:1188) · [Evaluation admission](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/scripts/shop26_stage_c.py:803) · [Machine rules](/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run/notes/decisions/rust_port/shop26/stageC_prereg.md:363)

I used Explain the Number to check what was counted and what the interval measures, and Prove It Works to verify the raw records, manifest bindings, and launch chronology directly.
