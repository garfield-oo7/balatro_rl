# shop26 Stage C2-O result (25 Nov 2026, run thread)

Reviewed by a fresh Sol (gpt-6.2-sol, high): **AGREE, 0 blocking** (`rust_port/advisor/shop26_stageC_c2o_result_sol.md`;
it recomputed B_O -0.02967, SE 0.07335, t -0.40444, p 0.68947, 95% CI [-0.18106, +0.12173] from the per-deal rows).
Its three non-blocking wording notes are applied here.

## Sources
- Frozen prereg `shop26/stageC_prereg.md` (sha256 d2e8fd03...), section 5.4 "C2-O" and "Joint decision rule", section 2
  "Seeds (C2 and C2-O)". The scheduled family is **C2-O alone**, two-sided alpha 0.05. It was recorded before the
  first C2-O lane (commit bfabbbfa9, 01:32:38Z, first lane 01:34:57Z).
- C2-O eligibility receipt `c1/receipts/c2o_eligibility.json`, sha256 c7b59f12... Every manifest binds it.
- Training: 30 lanes (`c2o/c2o_queue.sh`, `scripts/shop26c_mac_lanes.sh`) on the Mac, 01:34:57Z-07:17:09Z.
  - P slots 1-5 use PPO seeds 100-120 / 150-170 / 200-220 by lineage; O slots 1-5 use 250-270 / 300-320 / 350-370.
  - Each lane is +1M steps from shop13c_sK.
  - The queue log has 30 `start` lines, one per lane, and 30 exit files, all 0. No lane was restarted.
  - The lane script has no resume path: an interrupted lane restarts from its parent (prereg 6). So no required copy
    was resumed (plan 6 full-cohort rule).
- Evaluation: official jackdaw 0.2.3 wheel (`.venvs/py-rust023`), greedy AO1C. Each copy played deals 939000-939999
  and 974000-974999 (2,000 deals), in four shards on the Mac.

  | Shard | Copies | Games | Manifest sha256 |
  |---|---|---|---|
  | c2o_m1 | 8 | 16,000 | d2500a75... |
  | c2o_m2 | 8 | 16,000 | 9e9c3d13... |
  | c2o_m3 | 7 | 14,000 | 7a8ff604... |
  | c2o_m4 | 7 | 14,000 | 80ec02b3... |

  - Each copy sits in one shard.
  - Every copy line reports masked_taken 0 and dead_end 0.
  - The shards were paused (SIGSTOP) during the owner's offline window, 20:40-22:06 SGT. m1 and m2 were resumed with
    SIGCONT. m4 was restarted into the same output with 7 workers; the panel skips games already saved and refuses a
    cut line, and every saved file ended on a whole line.
  - `ao_check` PASS on each shard. Firings / reorder events: m1 234,533 / 10,426; m2 232,629 / 9,791; m3 204,073 /
    9,242; m4 204,991 / 8,802.
- Raw results copied to Linux `~/balatro_backup/from_mac/shop26c/c2o/` (262 files, explicit list, sha256 checked).
- Rows recorded through the Stage C record route (`--record --record-from`, each shard with its manifest and the
  receipt; the route runs the binding check and `ao_check.refuse`) into `data/jackdaw_0.2.3/shop26c/C2O`. Recorder
  CSVs over 1 MB are gzipped `-n -9`, with a read-back check.
- Endpoint: `stageC/readout/c2o_endpoint.py` (c2fd63cf1, 33 tests) on the four `results.json`. Output:
  `c2o/endpoint/c2o_endpoint.{txt,json}`.

## Verdict (prereg 5.4)

| | Value |
|---|---|
| Cohort | 30 of 30 required copies, 2,000 deals each, all complete and valid: COMPLETE |
| B_O (equal-lineage O - P difference of copy means) | **-0.030 blinds** |
| SE, t, df | 0.073, -0.404, 24 |
| Two-sided p | 0.690 |
| 95% interval | [-0.181, +0.122] |
| **Verdict** | **UNRESOLVED** (no significant difference at alpha 0.05) |

Per lineage, O minus P: s1 -0.224, s2 +0.024, s3 +0.110. The pooled copy sd is 0.201, so the 80%-power detectable
difference at this sd is about 0.21 blinds (the prereg quoted about +0.13 at sd 0.144 and +0.24 at 0.237).

Sensitivities (descriptive):
- Unequal variances (Welch, df 17.9): -0.030, p 0.691, [-0.184, +0.124].
- Per block: 939000-939999 -0.013; 974000-974999 -0.046.
- Deal-only bootstrap with copies held fixed: [-0.085, +0.028].

## Descriptive

Cell means of copy means (5 copies each):

| Lineage | P mean (sd) | O mean (sd) |
|---|---|---|
| s1 | 14.687 (0.226) | 14.463 (0.274) |
| s2 | 14.705 (0.233) | 14.729 (0.033) |
| s3 | 14.526 (0.181) | 14.636 (0.166) |

Wins (descriptive, not a verdict): P 560 of 30,000 (1.87%), O 666 of 30,000 (2.22%).

## What this does and does not mean
- **Training with AO1 did not change blinds beaten by an amount this test could detect.** The observed interval,
  under the pre-registered analysis, runs from about -0.18 to +0.12 blinds per game: losses up to about 0.18 and gains
  up to about 0.12 are still consistent with the data. Separately, the test's sensitivity at the realised copy spread is
  about 0.21 blinds at 80% power (0.2142 by noncentral t; this describes repeated experiments at that spread, not this
  result's range).
- **C1's +0.434 did not replicate.** +0.434 lies outside the C2-O interval for these lineages and deals. Its cause
  remains unresolved. Descriptively, the three C1 O copies (15.058 / 14.870 / 15.086) sit above every C2-O O copy
  (14.04 to 14.85), while the C1 P copies (14.686 / 14.718 / 14.308) sit inside the C2-O P range (14.28 to 14.96).
  Training-copy variation is a plausible explanation, but the cohorts and deal blocks differ, so the design cannot
  split the gap between copy and deal variation.
- **Wins are slightly higher for O, but this is not a verdict.** The win rate was not a pre-registered C2-O endpoint;
  the 106-win gap is descriptive only.

## Stage C outcome (both stages)
- O (AO1 in training): C1 found NO BUYING CHANGE (the (games) line failed). C2-O blinds: **UNRESOLVED**.
- OT (O + copier teacher): C1 found a buying change (the (games) line passed in all three lineages), but the teacher
  **did not take** (the (took) line failed). OT gets no conditional C2.
- No arm reached the overall C1 mechanism PASS, and Stage C yielded **no confirmed blinds gain**. OT's C1
  buying result (more Blueprints bought, more blinds entered with a live Blueprint than P) stands as recorded.
