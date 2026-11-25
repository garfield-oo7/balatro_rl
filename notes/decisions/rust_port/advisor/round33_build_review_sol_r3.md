VERDICT: FIX

Round 33 Step 1 final full-tier review by GPT-6.2-Sol at `07ea191d0`, against frozen v3. I read the full build design and both earlier reviews. I reran the regression probes, replayed checks against the supplied Linux development artifacts, and tested the watchdog with small subprocesses. No game was played on 939000–939999. The Mac I0 price remains unmeasured.

## Round 2 findings

| Finding | Status | Evidence |
|---|---|---|
| 1. Certified records and verdict binding | NOT MET | The checkpoint-swap and missing-ledger probes now refuse. Identity and gates hash the bytes they actually parse. I1, I2 and gate 3 agree on the archive digest over the relevant copies. A restart can still certify a failed completion, and agreement between readers alone does not establish C2-O provenance. See 1 and 5. |
| 2. I0 report, roster, coverage and reviewed build | NOT MET | The original wrong-roster report now fails. The frozen list and each arm's claimed prefix are checked. Dirty trees, head changes during I0, and changed report bytes after manifest creation are rejected. A self-contradictory report with the right claimed prefix and pass flags still sets the cap. See 3. |
| 3. Optimized Python | MET | `test_optimized_launch_admitted_probe` rejects both evidence admission entry points under `-O`. `pool_init` checks before a worker can play. I0 refuses optimized Python before the batch. |
| 4. Bind I0(iii)'s cut to the live rule action | MET | `test_iii_false_cut_probe_fails` rejects the early firing metadata. The code marks the indices appended by the R or RR firing itself. The first mark agrees with the firing's step, action and hash. The event cut is checked independently and every earlier trace entry is compared. |
| 5. I0(iv) for all R swaps and priced/traced agreement | MET | I reran (iii) and the real rebuild comparison on all 12 RAO1C and all 8 RR78AO1C games in dev4. The rebuild matched 1 RAO1C and 13 RR78AO1C trades. The tests reject a missing capture and a priced-only swap. The real rebuild rejects an empty post-sale mask on the captured sale. A game with no trade on either side still goes through `passes_agree`. |
| 6. Confine b2-only errors | MET | `test_an_exception_confined_to_rr78_fails_b2_only` injects exceptions in base trace, extension and priced play. Each gives a report with a failed b2 and the other arms admitted. Errors in shared work still block the batch. |
| 7. Price the extended roster at W and fit the full run | NOT MET | Extended games are priced, the old three-chunk W=15 case is rejected, and final-write allowance is included on the launch side. A 24-game roster still claims W=25, and the Linux conversion now fits against a rounded-up cap. See 4. |
| 8. Linux (a) pinned fallback | MET | `test_pinned_a_fallback_probe` exercises the pinned rate, a measured Mac rate replacing it, and b1/b2 refusing without a Mac price. At Linux W=2 and 7 worker-s/game, the reference gives 9,900 s and the 500,000,000-byte cap. |
| 9. Known nonpositive current board and U | MET | `test_degenerate_rule_reads_the_current_mean` and the shadow row test cover zero current mean with failed preflights and positive mean with failed preflights. Only the latter can add U. Neither can add N. The original preflight versus degenerate distinction cannot change a stop at P=263. |
| 10. Watchdog startup and crash recovery | NOT MET | `test_watchdog_startup_gap_probe` now detects startup overruns. Missing or unreadable ticks fall back to resume wall time in the tested case, and a crash before the child ID is logged is refused. A delayed watchdog sample still loses active time on a subsequent crash. See 2. |

## Round 1 findings still open at round 2

| Finding | Status | Evidence |
|---|---|---|
| 3. Degenerate score and U | MET | Round 2 finding 9 above. |
| 4. Identity and gate evidence | NOT MET | Frozen rosters and the original incomplete and swapped-checkpoint refusals hold. A failed output can still obtain a successful certification. See 1. |
| 6. Runtime binding and frozen caps | NOT MET | Host ID, local engine and dependencies, Git head, clean tree, model pins, W equality to the report and rejection of caller-supplied caps hold. The launch report can still supply unsupported prices and the Linux envelope can exceed the frozen conversion. See 3 and 4. |
| 8. Watchdog status and active time | NOT MET | The final-write cap marker and exit code agree in the original probe. The normal long gap counts. Certification after a failed segment and crash recovery remain open. See 1 and 2. |

## Findings

1. **Blocking. A no-op restart can certify a failed output.**
   `scripts/round33_run.py:801`, `:897`; `scripts/round33_watchdog.py:259`, `:344`. The driver returns success as soon as it sees `done.json`, before admission or the watchdog envelope checks. A new watchdog moves the previous exit file aside. Certification uses the new exit status and accepts the old completion. A driver can write its receipt and then fail or be interrupted before completing the watched process.

   **Probe `NOOP_RECERT`.** A synthetic child wrote the same receipt shape as the certifier tests and exited 17. The real certifier refused it. I then started the actual `round33_run.py run` under a new watchdog on the same OUT. The driver printed “is done; nothing to do.” Exit became 0 and the real certifier accepted the original receipt. No completion or checkpoint bytes changed.

   **Property.** Certification requires a successful, within-cap watchdog completion of the segment that produced the certified files. A no-op restart cannot replace the exit status of that segment. An interrupted finalization needs either an independently bound successful completion or a real admitted resume that verifies and republishes the output under the watchdog.

2. **Blocking. A late ledger timestamp can hide active time from crash recovery.**
   `scripts/round33_watchdog.py:176`, `:225`, `:312`. Active time is sampled before the disk walk. The ledger's wall timestamp comes from the later write, after the walk. A delay between those actions advances the timestamp without advancing the active total. A subsequent crash computes its tail from the late timestamp. Regular driver heartbeats cannot repair that mismatch. A heartbeat also provides a lower bound on how long its process lived. The configured heartbeat and orphan-poll intervals do not give an upper bound if a thread stalls.

   **Probe `LATE_CRASH_TICK`.** I delayed the real watchdog's disk walk by 15.5 s after its first active sample, then interrupted it immediately after that tick reached the ledger. The subprocess wrote regular readable heartbeats and completed 15.023 s of work. On a 14 s cap the resumed watchdog returned 0, wrote no cap marker, and `audit` accepted 12.070 s. The first tick counted 0.052 s and the recovered tail counted 12.000 s.

   **Property.** Each persisted active total and the timestamp used to recover from it describe the same sample. Recovery establishes a conservative elapsed bound through the last possible child work, with the relevant host clock. Missing bounds, stale segment receipts, and clock discontinuities prevent certification.

3. **Blocking. The report's pricing and coverage claims are not tied to the measured games.**
   `scripts/round33_run.py:300`, `:327`, `:364`; `scripts/round33_i0.py:695`. The verifier checks that the claimed roster hash is an allowed prefix and uses the top-level price, count and Boolean fields. It leaves the nested measured game count, measured price and coverage count, and `results_sha256` unchecked. The manifest authenticates the bytes it received, so a newly pinned contradictory report can set the envelope.

   **Probe `REPORT_PRICE_NOT_TIED`.** I relabeled the supplied dev report in memory with the current source pins, the production tool label, the frozen list hash, and a valid 24-game prefix hash. I set the arm pass and coverage flags, claimed 24 priced games at 0.01 worker-s/game and 1 byte/game, and left the nested 12-game price at 9.202 worker-s/game, the failed 1-of-2 coverage record, and the original results hash in place. The real `i0_price` accepted the claimed price and game count. The unmodified dev report is refused.

   **Property.** The report consumed by admission binds the required checks, actual priced and traced copy-deals for each prerequisite arm, coverage counts, and the worker time, bytes and final-write measurements to the same completed I0 records. A contradictory report or a report pointing at a different played roster must fail even when its claimed prefix and pass flags look valid.

4. **Blocking. Interface v2 F and G can exceed the frozen Linux envelope.**
   `scripts/round33_run.py:393`, `:396`; `scripts/round33_watchdog.py:291`, `:313`; frozen v3 §7. The cap formula rounds up, while §7 specifies the converted cap in Linux wall hours. The watchdog excludes explicit pause intervals on Linux too. The Linux eligibility calculation also omits the Mac final-write charge used by the Mac launch calculation. It can therefore admit Linux for the same measured Mac setup that it would refuse on the Mac.

   **Probes.** `LINUX_EXACT_CAP` used b1 at Mac W=12 and 7.2 worker-s/game and Linux W=7 and 6.0 worker-s/game. Admission gave 12,858 s against a frozen conversion of 90,000/7 s (12,857.143 s). The Mac report included a 0.01 s write for 24 games. The Mac fit formula projected 9,006.25 s against 9,000 s. `LINUX_WALL_PAUSE` used the real watchdog on Linux with a 1.5 s cap and the supported pause command. It returned 0 after 2.060 s of wall time, with 0.155 s counted and no cap marker. Separately, `check_chunks` accepted 24 priced games at W=25, although at most 24 workers can receive work.

   **Property.** Enforce the converted cap at precision that cannot extend the frozen budget. Apply the Linux wall clock rule and the Mac active clock rule on their respective hosts. Price at the actual launch worker count, and make the full-arm fit rules consistent with §7's final-write and Mac eligibility conditions.

5. **Blocking. A fresh I2 and gate computation can agree on the wrong C2-O control.**
   `scripts/round33_step1.py:147`, `:393`, `:934`, `:1024`. The archive reader accepts shards under a caller-selected root with pinned model hashes and unique deals. The new archive digest detects changes between I2 and gates. Neither use verifies the expected archive bytes against the Stage C transfer or finalization inventory. A stale or altered shard that was already in place before I2 can change a control blind count after a scripted cut. I2 intentionally ignores that suffix. I1 only reads slot-1 copies.

   **Probe `CONTROL_DRIFT`.** On saved RAO1C deal 974001, I replaced the AO1C control's final `row.blinds` by its value plus one. The real I2 comparator returned no differences before or after the change. Separately, I built a synthetic threshold effect over the complete frozen roster using committed C2-O CSV blinds. Changing one non-slot-1 control by one blind moved the real gate calculation from pass at 6/25 to stop at 3599/15000. A fresh I2 digest and a fresh gate digest of the same altered archive would agree.

   **Property.** Formal reads authenticate the C2-O shard contents or the individual records they use against the recorded Stage C evidence. The binding must survive decompression and verification on either host. Keep the existing same-bytes checks between comparison and gate computation.

## Interface v2 against frozen v3

- **A and B** agree with the required successful output, exact identity rosters and paired controls. I3 correctly binds both output sets. I3 uses no separate C2-O input. Findings 1 and 5 describe missing provenance checks in the implementation.
- **C** agrees with Q1 and Q2. R's relative margin requires a positive current mean. A known nonpositive mean cannot hide a pass, and a degenerate or unscored qualifying exit prevents a confirmed negative.
- **D, E and H** agree with the frozen per-arm I0 rules. Pricing the whole played roster, asserting both policy masks, and matching all priced and traced trades are appropriate. The implementation accepts a report whose own measurement fields contradict its admission claims. See 3.
- **F** restores the frozen (a)-only fallback and accounts for the launch host's projected final write. Its upward rounding and divergent Mac versus Linux fit outcome conflict with §7. See 4.
- **G** correctly charges startup and uses explicit pause records. Its crash-tail formula can underestimate actual time, and applying the same active clock to Linux conflicts with the Linux wall cap. On Mac, a direct group STOP outside the watchdog commands is charged. This also differs from §7's unqualified pause wording. See 2 and 4.

## Other checks that held

- The allocation reproduced `2470e6fe…`, the I0 list matched `60364ca0…`, and all 15 archived model ZIPs matched both code pin tables. The Linux machine ID matched the frozen pin. The driver requires ordered 900, 15,000 and 7,500-game evidence rosters. The fixture and dev routes have separate deal rules.
- Whole-game identity compares the archived streams, the pinned identity fields and archived row fields. The prefix includes the just-completed blind and its hands. The real-prefix tests reject a changed visit or completed-blind boundary. The live dev prefix replay passed on both acting arms. I3 compares the first actual b1 trade with the first guarded shadow pass, before the qualifying filter, and checks the full shared roster.
- The shadow scores through the same decision function as b1. It steps the chosen sale only on the rebuild, resolves the purchase by sort ID and checks both masks. Dev4's SHAO1C recorded 54 shadow calls and one swap, with its reset and step traces equal to AO1C. The shadow and Stage C checks still stop on isolation, mask and execution assertions. Every arm retains AO1.
- Step reconciliation retains the recorder checks and AO's own swaps, and counts two steps per R trade and one step per RR reroll. The source and tests agree with the Stage C engine and game-end counters.
- Given admitted inputs, gate arithmetic uses each lineage and split's confirmed P and U, and compares probe N directly with 15. Q2 excludes any qualifying unscored exit. Paired differences and their mean use exact fractions at +0.24 and +0.317. The SE uses the within-lineage residual spread and 12 degrees of freedom. Gate 4 is outside the Step 1 decision.

- The focused Linux suite passed all 318 tests across Round 33 Step 1, I0, the driver, watchdog, shadow, AO and shop21, under a two-core affinity limit.
