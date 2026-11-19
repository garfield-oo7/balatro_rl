# Shop25 Stage B result council, Sol round 1

**HELPS.** RR replaces R in the reference shop rule. `LH2RRAOa4` becomes the next baseline under section 5 of the [frozen plan](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/shop25_plan.md:156).

## Evidence

- Stage A passed all gates and triggered no stop. The frozen formula gave 1,224 before rounding. A1 approved 1,250 deals, extended the production guard, and recorded the manifest before launch.
- I reran all six validity gates on each of the 26 counted chunks and checked the input and Mac transfer hashes. The [manifest](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round25/chunks.tsv) covers 964000–965249 once, with both arms and all copies on the same machine per deal. Mac B01–B22 supplied 1,050 deals and Linux B23–B26 supplied 200. The first B25 attempt had only a FAILED marker after a bad Python path. Only its complete Linux retry counted. The cross-machine replay matched all 20 identity games in results and checkpoints, including eight RR games with scoring after a reroll and nine post-reroll swaps.
- The local campaign records support the A2 guarded handover and A3 fenced claims, retry, and return of the unstarted B22 reserve. B11 and B12 stayed on the Mac through their pauses. Their elapsed timing includes the holds. The owner saw all three A4 looks at 01:50, 02:42, and 04:42 SGT on 20 Nov, with 950, 1,000, and 1,150 deals. The records show no interim-driven change to dispatch or the fixed analysis. The pre-look campaign log does not explicitly record B04 and B05 spot checks. Both passed the subsequent logged check and this audit. [Readout disclosures](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round25/stageB/readoutB_notes.md)

## Verdict and loophole review

- I reproduced **+0.366 ± 0.092 blinds** (95% CI +0.274 to +0.459). Copy effects were +0.517, +0.326, and +0.257. Any reroll occurred in 979, 953, and 846 games (2,778 pooled). Post-reroll swaps occurred in 594, 487, and 383 games (1,464 pooled), each above the required 125. Both arms had zero R failures. Valid evidence, a strictly positive lower bound, and sufficient exposure give HELPS in the frozen order. [Final readout](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round25/stageB/readoutB.txt)
- Beaten-blind rows reconcile in all 7,500 games. Every win ended at the Ante 8 Boss with 24 blinds. The Mr. Bones saves were four under RR and eight under R. The step and prefix checks passed, including all 972 pairs with zero RR rerolls.
- First shop-entry cash at Ante 4 matched across arms. Pooled Ante 5 shop entries averaged $42.73 under RR and $68.45 under R, with lower RR balances through Ante 8. All recorded entry balances matched the first shop event. The 26,733 RR rerolls debited $154,622 in Antes 4–6, with each debit matching the next event and leaving at least the required floor. None occurred with Bull or Bootstraps held. Agent-only reroll spend fell under RR. The 26 RR and 20 R swaps that increased cash reconcile to sale proceeds less purchase price. The lower cash is consistent with intended spending. Later shop means also depend on which games reach those shops.

## Write-up limits

The effect is the change in mean blinds from adding this test-time rule to the greedy reference hand player on three fixed shop13c copies. Average the three paired copy differences within each deal. The 1,250 deals are the units for the interval. Wins (118 under RR, 99 under R) are descriptive. Carry forward the interim and pause disclosures.

## Blocking items

None.

VERDICT: AGREE
