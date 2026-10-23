# Advisor note: run10 seed 5 finished training (read 24 Oct 2026, training side only)

Evidence: `data/training_curves.csv` (run10_s5 complete to 5.0M, 1,227 points, 0 duplicate steps, max gap 4,096;
run10_s1/s3/s4/s6, run09m_s1-5), `logs/run10_s5.resume.log` (resumed at 3,150,000; 1.85M steps in 299 min,
103 steps/s). Binned means computed here, not committed. Panel numbers for seed 5 do not exist yet.

## 1. Healthy and comparable

**On the family's curves.** Last 500k bin, s5 against s1 / s3 / s4 / s6: training blinds 6.63 (6.63 / 6.79 / 6.64 /
6.61), entropy -1.05 (-0.96 / -0.91 / -1.02 / -1.02), explained variance 0.65 (0.66-0.69), approx_kl 0.0101
(0.0097-0.0101), clip 0.078 (0.076-0.078), truncations and dead ends 0 (seeds 1 and 3 carry 1 and 2 dead ends).
Seed 5 was the fastest starter (1.94 at 0-500k, 4.28 at 0.5-1M, the top of 1.72-1.87 and 3.83-4.08) and finished in
the middle. Discard weights at 5M 0.96 / 1.11, the lowest of the five (0.99-1.19 / 1.02-1.33), with play weights
6.23 / 6.06 like the others; "used", not ignored.

**The 3.15M resume left no seam.** Last 10 points before against the first 15 after: blinds 6.35 / 6.37, entropy
-0.91 / -0.91, explained variance 0.635 / 0.645, approx_kl 0.0098 / 0.0095, clip 0.071 / 0.070, Reroll 4.6% / 4.6%,
OpenBooster 0.7% / 0.7%, BuyCard 9.5% / 9.5%, SellJoker 0.8% / 0.8%, `w_discard_p` 0.603 / 0.602. As for seed 6,
the resumed segment replayed the workers' early deals (`TRAIN5x<w>_0, ...`) with the mature policy.

**The Reroll fall is not seed 2's pattern.** Reroll goes 4.3% (3.2-3.4M) to 3.0, 2.5, 2.0, 1.3, then 0.8-1.0%
from 4.2M on, while blinds rise 6.52 to 6.66, BuyCard rises 9.5 to 10.0%, OpenBooster stays 1.0-1.5% and SellJoker
0.9-1.6%. Seed 2 at 1M had Reroll 0.2% with OpenBooster 5.2%, BuyCard 4.4% and flat blinds; the money here goes to
the shop row, not packs. The same low-reroll end state appears without a resume: run10_s4 0.98% (min 200k bin
0.82%), run09m_s5 0.84%, run09m_s1 1.7% (min 0.77%), so it belongs to the recipe family. The fall starts about
200k after the resume; with seed 4 and run09m doing the same uninterrupted, the data cannot tie it to the resume.
Whether rerolling less is good or bad for a self-shopping agent the training curve cannot say; the plain panel row
(own shop) is where it would show, and C makes it moot.

## 2. Panel expectation

Plain in the 7.6-7.8 band, +C in 11.1-11.8. Against run07_s2+C (11.74, the strongest copy) the paired difference is
likely in -0.5 to +0.1 with a CI near 0.4, so straddling zero or below it. Neither changes the verdict (already
"no measured difference" on seeds 1, 3, 4, 6; seed 6 addendum). A healthy finish fixes the robustness count at
1 stop in 6.

## 3. New for the write-up

Five own-shop habits (Reroll 0.9-3.8%, OpenBooster 1.2-2.6% at the end) with training blinds inside 6.61-6.79: shop
habits vary across seeds far more than blinds do, which is the same thing the plain-against-C gap (+3.5 to +4.0)
says from the other side. State the discard weights once as a range (0.96-1.19 / 1.02-1.33), all "used", with no
ordering against the paired differences. Seed 5 pairs with the strongest run07 copy; report its difference against
the run07+C mean (11.44) beside the rule, as for the others.
