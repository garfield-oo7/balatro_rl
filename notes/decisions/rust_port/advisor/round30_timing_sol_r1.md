AGREE A

## Reasons

Amend the timing rule before the run-once check. The launcher stopped the treatment process group for 5,764 s. Each worker measures a game with elapsed wall time, so the pause enters the checkpoint sample once for each game whose timer spans the stop. Subtracting it retains all 533 treatment games and prices the active Mac time that section 7.6 budgets. The frozen checker would charge about 0.00589 h more per offered deal. Excluding the 12 games drops games selected by being in flight when the launcher stopped, a selection that favors longer games. Replaying those games would replace directly recoverable measurements with timings from a different launch. [Stage A launcher](/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/notes/decisions/rust_port/round30/stageA.sh) · [Checkpoint timer](/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/scripts/rust_shop_panel.py:454) · [Frozen sizing](/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/notes/decisions/rust_port/round30_plan.md:280)

## Required A2 rule

1. Apply this correction once, to the existing Stage A treatment out bound to run head `d75ca286b`, after the frozen checkpoint and evidence checks pass. Pin the SHA-256 of the copied `stageA_timing.txt` and `stageA_status.txt` in A2. Require exactly one treatment PAUSED/RESUMED pair, strictly inside the treatment launch interval, and no pause for skip or rerun. Require the status pair from 16:21:35 SGT to 17:57:39 SGT on 23 Nov 2026 (08:21:35Z to 09:57:39Z) to give the treatment timing row's 5,764 s. Derive gross Stage A wall time as last job end minus first job start, or 12,374 s. Use 6,610 s after subtracting the pause once. Require the wall summary and any supplied CLI values to agree at the launcher's logged precision, with `--wall-seconds 6610` and `--active-hours 1.8361`.
2. Identify affected rows using the original treatment checkpoint `seconds > 5764`. Require exactly the 12 keys below, each in a distinct treatment checkpoint part file. A part is identified by the full filename, including the training copy. Require all 533 checked treatment timings to be present and positive and finite, and zero rows over 5,764 s in the skip and control rerun samples. For each affected row, use `seconds - 5764` at full precision. Require each corrected time to be positive, finite and within the observed range of the 521 unaffected treatment times for this out. Use the original times for every other row. The 60 s poll interval bounds detection of the AC change, not the duration between the logged stop and resume. Keep any active time before STOP and after CONT. Apply no ±60 s tolerance to row selection or subtraction.
3. Use all 533 corrected-or-unaffected treatment times for `t`. Compute the measured wall factor as `6610 * 12 / sum(seconds over the three corrected-or-unaffected timing samples)` and apply the frozen 1.42 floor. Keep the original checkpoint files intact and log their hashes. Put the timing source hashes, pause bounds, raw and active wall, raw and corrected treatment means, measured wall factors, and the 12 keys with raw and corrected times in the sizing record. Use the adjusted measurements for the production sizing calculation and the frozen S3 active time rule. Keep the frozen sizing formula and schedule-region thresholds. Refuse to produce a sizing record if any timing, source, key, count, or range check fails, and return the discrepancy to the council.

| Training copy | Game seed | Part (of 12) |
| --- | ---: | ---: |
| s1 | 980170 | 1 |
| s1 | 980266 | 2 |
| s1 | 980485 | 4 |
| s1 | 980708 | 7 |
| s1 | 980776 | 8 |
| s1 | 980844 | 9 |
| s2 | 980012 | 0 |
| s2 | 980067 | 1 |
| s2 | 980162 | 2 |
| s2 | 980243 | 3 |
| s2 | 980350 | 4 |
| s2 | 980433 | 5 |

The required timing source SHA-256 values are below.

| Source | SHA-256 |
| --- | --- |
| `stageA_timing.txt` | `ce3f6ff897310af37219b4a26a751b451050f359bf4926973e847f319e6d15f9` |
| `stageA_status.txt` | `bdbd75c255c58a6c6dc8519f05c23c0373dae48a25d5e0d760ad472df4651050` |

## Reproduction and limits

- The copied checkpoints matched their SHA-256 lists. All part names and game-seed orders matched the frozen lists and launcher chunking. I found 12 distinct active part files with raw times of 5,809.602 to 6,002.353 s. The checkpoint prefix and suffix times in every affected part fit within the active time available before STOP and after CONT. The 12 corrected times span 45.602 to 238.353 s, within the unaffected treatment range of 0.902 to 332.463 s. [Checkpoint chunking](/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/scripts/rust_shop_panel.py:491)
- Treatment totals were 134,424.000 s raw and 65,256.000 s corrected. The corresponding means were 252.203 s and 122.432 s. The 521 unaffected treatment times averaged 121.866 s. The 30 skip and 36 rerun games averaged 118.988 s and 98.775 s, respectively. The raw and corrected measured wall factors were 1.049018 and 1.095860, so both give `f = 1.42`. The active wall was 1.8361 h, below S3's 4 h Stage A limit.
- The frozen formula gives extra time of 4.12, 5.01 and 8.54 h at 700, 850 and 1,450 offered deals, respectively, using the raw treatment mean. The brief's last figure, about 8.4 h, is approximate. These are price differences for fixed schedules, independent of Stage A outcomes. [Hours formula](/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/scripts/round30_schedule.py:110)
- The launcher SHA-256 and both Git heads matched the brief. The campaign launch row reports `caffeinate -i` and the run head. The timing evidence strongly supports subtracting the full pause. The permitted sources cannot independently certify the Mac's sleep history or the exact subsecond signal times. I verified the checkpoint hashes and timing fields. Manifest binding and gameplay validity await the frozen evidence checks. [Campaign launch row](/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/notes/decisions/jackdaw_rust_upgrade_campaign.tsv:1090)
