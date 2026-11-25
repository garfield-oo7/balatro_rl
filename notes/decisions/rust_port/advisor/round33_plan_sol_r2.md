# Round 33 Step 1 plan council, Sol round 2

## Round 1 checks

V2 applies the requested I2 and I4 prefix, including the blind and hands just completed and the whole-game comparison when b2 never acts. I3 uses the first executed trade's visit and sort IDs from `rao_log`, matches it to the first shadow pass at the R guard before eligibility filters, and leaves both readouts unresolved on any mismatch. The first-trade classification uses the exit where the trade happened. [R and RR firing boundaries](/home/lostcase/.t3/worktrees/balatro_rl/round33-1f71c1ca1ad317c3/scripts/rust_scripted_shop.py:2133)

Q1 and Q2 use verified positives, positive-side U, and the confirmed-negative floor. Q6–Q11 preserve one host per run, the disk margin, whole-run failure, recorder checks with scripted-step reconciliation, the per-arm I0 coverage rule, and stable host IDs. The order checks I1 before b1 and I2/I3 before b2. The watchdog enforces the caps through the final write and across resumes. Keep the full b1 allocation after a valid exposure stop. Q5 is superseded by the decision below. [V2 plan](/home/lostcase/.t3/worktrees/balatro_rl/round33-1f71c1ca1ad317c3/notes/decisions/rust_port/round33/step1_prereg.md)

## Round 2 decisions

1. **Accept Mac first and the 72-hour cutoff.** Use the measured Mac I0 rate for each arm at its intended worker count when available. Otherwise use the frozen reference. If the power rule keeps the Mac unavailable, launch on Linux only if I0 on Linux projects completion of the entire arm within both caps, including the final write. Otherwise wait. An arm still unstarted 72 hours after freeze is unresolved. Apply the same wording in sections 7–9 and Q5/Q6, including the power-rule sentence in section 8.
2. **Update the b1 fallback to 11/7.2 games/s.** The conversion admits Mac cap × Mac games/s games regardless of Linux throughput. The revised b1 reference admits 13,750 of 15,000 games, down from about 14,559. The b2 reference admits about 7,333 of 7,500. Both therefore need a measured Mac reference that admits the full allocation for a Linux launch. The pinned (a) reference admits about 2,829 games against 900.
3. **Accept the run-stopping mask assertion.** The policy and base masks agree on joker sales and buys in AO1C. A base refusal of the rebuilt buy also stops the run, as a live `HalfSwap` would. A rejected chosen pair cannot contribute to U in a resolved run. [Policy mask](/home/lostcase/.t3/worktrees/balatro_rl/round33-1f71c1ca1ad317c3/scripts/rust_scripted_shop.py:2054) · [R execution](/home/lostcase/.t3/worktrees/balatro_rl/round33-1f71c1ca1ad317c3/scripts/replacement_rule.py:589)

## Facts checked

The three b1 timing deltas in C2 reproduce from the shop21 readout. One non-blocking correction for C2 and section 9: the historical RR78 figure of 2.75 seconds per game is time inside `fire_rr`. The probe sums `row.rr_seconds` and whole-game seconds separately. Use the historical figure for planning only and let end-to-end I0 decide launch. The coordinator's Mac UUID read supersedes the facts note's open verification item. [Shop21 timing](/home/lostcase/.t3/worktrees/balatro_rl/round33-1f71c1ca1ad317c3/notes/decisions/rust_port/shop21/results/stageA/stageA_readout_v2.txt:10) · [RR timing probe](/home/lostcase/.t3/worktrees/balatro_rl/round33-1f71c1ca1ad317c3/notes/decisions/rust_port/round32/facts/phase2/rr_timing_probe.py:14)

VERDICT: AGREE
