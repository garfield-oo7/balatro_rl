# A2 readout council (steps 4-5): GPT-6.3 Astra, reasoning high, 15 Dec 2026 about 08:00 SGT

Brief: `notes/decisions/v3/ablation_a2/readout.md` at 65e76a1b, blockers only. Answer as returned (local paths shortened).

---

**A2's result is trustworthy. The verdict follows the preregistered rule.** I independently confirmed 408 wins, all three twin improvements, no collapse, matching model hashes and deals, and successful checkpoint recovery. The learning curves and paired confidence intervals reproduce.

Five readout corrections remain.

1. **A's gain is 2.32 paired standard errors, not 1.4.** readout.md:25-26. The raw twin differences are 2.8, 1.1 and 5.9 percentage points. Their mean is 3.267 and standard error 1.405, consistent with the draft's own t-statistic on line 21. The ratio of 1.62 is correct, but "at least all of it" overstates what three copies establish.

2. **The skip-tag ranking differs across copies.** readout.md:66. Raw tag counts put Meteor fourth for s2 (326), ahead of Buffoon (323). Investment ranks fourth for s3 (400). Only the first three ranks agree across copies.

3. **A's distinct-blind mean rounds to 17.84.** readout.md:60. Raw distinct counts are 17,543, 18,049 and 17,942. Their pooled mean is 17.844667. Rounding twice produced 17.85.

4. **The memory claim confuses peak and sustained usage.** readout.md:99. During 01:21-01:36 SGT, the 185 RSS samples per copy give medians of 1,552, 1,695 and 1,626 MiB. Peaks were 3,587, 3,499 and 3,713 MiB. The copies peaked near 3.5 GB each.

5. **The speed description is inaccurate.** readout.md:103. Of 435 recorded heartbeat speeds, 216 fall strictly between 450 and 750 steps/s. Four fell below 300. The median was 736 steps/s. The stated two speed bands omit nearly half the observations.

**Correctness score: 8/10.** None of these corrections changes the experimental verdict.

---

Coordinator's check: all five confirmed (memory: 175 samples per copy in the window, medians 1,510 / 1,695 / 1,675 MiB, peaks as stated; speed: 435 readings, median 736, 216 in 450-750, 5 under 300). All applied.
