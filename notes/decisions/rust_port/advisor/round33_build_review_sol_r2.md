VERDICT: FIX

Round 33 Step 1 full-tier review by GPT-6.2-Sol at `a462f994c`, against frozen v3. I checked the changes since `9ba2c6bb8`, reused the supplied Linux development records, and ran tests and small probes on Linux. No game was played on 939000–939999.

## Round 1 findings

| Finding | Status | Evidence |
|---|---|---|
| 1. Exact gate 3 and conflict boundaries | MET | `test_gate3_decides_on_the_exact_paired_effect` covers both original panels. The exact values are `6/25` and `317/1000`. The gate and conflict branch on fractions. |
| 2. Confirmed-negative exclusions | MET | `test_q2_any_unscored_qualifying_exit_blocks_the_negative` covers a qualifying refusal followed by a fully scored exit. The game contributes no N, as Q2 requires. |
| 3. Degenerate exits in U | NOT MET | `DEGENERATE_RULE` now excludes the original zero-current case when a candidate reaches `degenerate`. An otherwise identical exit where every preflight fails still enters U. See finding 9. |
| 4. Identity and gate evidence | NOT MET | `test_cli_identity_subset_is_not_a_verdict` and the full-roster checks reject incomplete I1/I2/I4. The old no-artifacts probe now returns unresolved. `CKPT_SWAP_WITH_SAME_HASH` and `GATE_CERTIFIER_MISMATCH` show that the gate can still use rows outside its certified hashes or accept uncertain cap accounting. See finding 1. |
| 5. Acting prefix boundary | MET | `test_prefix_cut_blind_boundary_on_a_real_game` refuses `blinds_done=0` at the first shop and detects the changed blind and hand with a valid cut. The other prefix tests reject a wrong action label or visit. The separate I0 trace-step binding has a gap. See finding 4. |
| 6. Launch binding and frozen caps | NOT MET | `test_env_not_bound_probe` rejects changed engine or dependencies and `test_frozen_inputs_probe_free_caps_are_refused` rejects arbitrary caps. Report admission still accepts a non-frozen batch and accepts an interpreter that disables assertions. The Linux fallback and time envelope also diverge from v3. See findings 2, 3, 7 and 8. |
| 7. Stop after a worker assertion | MET | `test_pool_assertion_probe_stops_every_later_chunk` covers one and two workers. No later queued chunk played, and the driver recorded invalid output and stopped in-flight work. |
| 8. Watchdog status and active time | NOT MET | `test_cap_exit_disagrees_probe` and `test_active_gap_probe` pass. A disk cap agrees with `OUT.exit`, and the ordinary long gap counts. `WATCHDOG_STARTUP_GAP` still obtained exit 0 while the child ran past its cap. Crash recovery also assumes a bound it cannot establish. See finding 10. |
| 9. Visit timing in identity | MET | `test_visit_timing_on_a_real_game` detects a nonzero value where the archive has zero. |
| 10. Malformed manifest kind | MET | `test_refuses_a_malformed_field_by_name_and_type` rejects `kind=[]` with the field name and required type. |

## Findings

1. **Blocking. Gate certification does not bind the checkpoints it reads or enforce the watchdog ledger.** `scripts/round33_step1.py:788`, `:829`, `:857`, `:900`, `:1027`, `:1038`. The identity commands read JSONL checkpoints and put the hash of the separate merged results in their verdicts. Gates check that hash and reread the JSONL. The gate code also implements a second, weaker certifier. It checks the exit file and kind but omits the manifest digest and readable final watchdog ledger required by `scripts/round33_run.py:666`.

   **Probes.** `GATE_CERTIFIER_MISMATCH` gave `evidence(a,b1) == ([], [])` with no ledger. The driver's certifier refused the same b1 folder. `CKPT_SWAP_WITH_SAME_HASH` passed gate 3 with a complete synthetic b1 roster at `6/25`. Changing one checkpoint blind count moved the decision to stop at `3599/15000`, while the results, manifest, done file and verdict hashes stayed fixed.

   **Property.** Formal gates use a single completion and cap certification check. Every identity verdict and gate computation must read the same certified records, including both sides of I3. Bind the checkpoint contents if they remain the input, or read the certified results. The control records used in the comparisons and the gate arithmetic must also be the same archive evidence.

2. **Blocking. Admission accepts an I0 report with the wrong roster and failed coverage.** `scripts/round33_run.py:222`, `:240`, `:260`. Admission reads `i0_list_sha256` but never compares it with the frozen pin. It never checks games, coverage or the priced output reference. The manifest pins whichever report it accepts. Also, both the producer and consumer get the code digests from the working tree and the git identifier from HEAD, so matching fields alone do not demonstrate that the pinned files came from the reviewed commit.

   **Probe `NONFROZEN_REPORT`.** I reused the supplied dev report, changed its tool label, host, W, and RAO1C verdict and price, and left its dev roster hash, eight priced games and one-trade coverage record intact. With the host check set to Mac, the real envelope admitted b1 at 9,000 seconds. No evidence games were launched.

   **Property.** The launch verifier must bind the reviewed build, the frozen base roster and ordered extension for the requested arm, the required checks and coverage, and the measured price and byte contributions to that evidence. A report for another roster, an unreviewed tree, or an arm with insufficient coverage cannot produce an admitted envelope.

3. **Blocking. Evidence can run with Python assertions disabled after I0 passes.** `scripts/round33_i0.py:510`, `scripts/round33_run.py:152`, `:277`, `:315`, `scripts/round33_shadow.py:117`, `:182`. The I0 runner refuses optimized Python, but evidence admission compares package identities and omits optimization. The live isolation equality and pre-sale mask equality use Python assertions. Optimized Python also disables assertions in R's live execution.

   **Probe `OPTIMIZED_LAUNCH_ADMITTED`.** Ran the real `build_manifest` and `check_manifest` in a `python -O` subprocess with a matching I0 report and the host and model file lookups supplied. The manifest admitted (a) with `__debug__ == False`. No game ran.

   **Property.** Every evidence worker must execute the frozen isolation, mask and execution checks. Refuse a runtime that strips them or make the checks independent of Python optimization.

4. **Blocking. I0(iii) can cut the trace before the first scripted event.** `scripts/round33_i0.py:345`, `scripts/round33_step1.py:350`. The event-offset check proves the rule label, action kind, visit and blind boundary in the event stream. I0 then trusts a separate logged step, action index and hash to pick the trace entry. Nothing binds that entry to the event at the checked offset.

   **Probe `FALSE_I0_CUT`.** RR78AO1C on dev deal 974000 first rerolled at trace step 84. I kept the event offset, visit and completed blind count. I pointed the firing's step, action and hash at trace entry 0 and changed the pre-rule trace at step 83. I0(iii) returned pass with cut 0.

   **Property.** Determine the first labeled rule step from the actual action execution trace, or independently bind the checked shop event to its live trace index. A disagreement between firing, event and trace must fail, and the comparison must cover every preceding action.

5. **Blocking. I0(iv) omits RR78 trades and can skip a trade in the priced pass.** `scripts/round33_i0.py:253`, `:391`, `:414`, `:554`, `scripts/replacement_rule.py:1526`. RR78 executes R's actual sale and buy through the same `execute` function, including after rerolls. The runner installs the capture only for RAO1C and calls (iv) only for that arm. Even in RAO1C the priced game is compared only when the trace pass reports a trade. A priced swap absent from the trace slips past both capture and matching.

   **Probes.** `RR_IV_MISSING` found 13 RR78AO1C swaps and zero captures in the supplied dev batch. `PRICED_TRADE_IGNORED` used the real RAO1C record for 974001 on the priced side and a trace with no swap, and (iv) passed with zero trades. For the actual captured 974001 sale, `LIVE_R_REBUILD` returned true with the live buy mask and false with an empty mask.

   **Property.** Verify the sale rebuild for every executed R trade in both acting arms, at k=0 or after rerolls. If pricing and tracing use separate plays, require both to agree on the trade roster and relevant records, including games with no trade in either pass.

6. **Blocking. A b2-only execution failure prevents (a) and b1 from launching.** `scripts/round33_i0.py:525`, `:530`, `:538`, `:629`. Explicit failed-check values go through the per-arm decision table. A worker exception in the priced pass, base trace or extension escapes before that table. The outer handler writes only a global failure even when the failure belongs solely to RR78AO1C.

   **Probe `RR_ONLY_THROW`.** Injected a RR78AO1C-only execution assertion through the priced-pass call. `main` exited 1 and wrote no admission report. Had the failure arrived as a failed comparison, the existing per-arm rules would have allowed (a) and b1 if their checks passed.

   **Property.** RR78-only execution and comparison failures leave an explicit b2 failure and allow independently completed and passing arms to admit. A diagnosed shared failure still stops all dependent launches.

7. **Blocking. An I0 launch can be priced below its measured work.** `scripts/round33_i0.py:137`, `:144`, `:527`, `:535`, `scripts/round33_run.py:641`, `:647`, `:657`, `:301`. The prices and byte estimates ignore coverage extension games, including the trades that establish coverage after a base miss. V3 calls for the batch price used as measured and does not specify a cheaper base-only denominator for an extended arm. The priced pass also accepts a chunk size that reduces actual concurrency below W. The timer covers the worker chunks, while admission leaves no time for the separately timed verification and final write. Linux then floors the converted cap without rechecking the whole-arm projection.

   **Probes.** `BASE_ONLY_PRICE` found 8 priced games and 12 checked RAO1C games in the supplied dev report, with the only trade in the extension. The in-game mean was 8.789 s on the priced base and 9.209 s across the 12 trace games. Those in-game figures identify the omitted work and are not estimates for the Mac. `CHUNK_CONCURRENCY` produced three chunks at advertised W=15 with `--chunk-games 25` on the 24-game roster. `UNTIMED_FINISH` found a separate positive `finish_seconds` on each dev arm. `FLOORED_LINUX_FIT` admitted b1 at 12,857 s even though the modeled requirement is 90,000 worker-s and the enforced cap at W=7 supplies 89,999.

   **Property.** Price the declared I0 arm roster at the recorded concurrency using end-to-end worker time and checkpoint plus results bytes. Include the relevant driver overhead and final write in the cap-fit check. The enforced cap must cover the modeled full run after any rounding. An explicit base-only pricing rule needs a frozen decision before it can replace the checked batch as the measurement population.

8. **Blocking. Linux (a) cannot use the frozen pinned-reference route.** `scripts/round33_run.py:289`, prereg §§7–9 and Q5. Section 7 explicitly projects about 2,829 games for (a) with the pinned Mac reference when no Mac I0 price exists. The driver requires a Mac I0 report even with a passing Linux I0 for (a), the Mac unavailable under the power rule, and the disk projection within 0.5 GB.

   **Probe `PINNED_A_FALLBACK`.** A passing Linux SHAO1C report at W=2 reached the missing-Mac-report refusal. Its 215,479.5 bytes per game project below 0.5 GB for 900 games, and the pinned reference clears 900.

   **Property.** Use the pinned Mac reference for authorized Linux (a) launches when a Mac price is missing. Still require the Linux I0 price and disk fit, and use the measured Mac price when it exists. The pinned fallback leaves b1 and b2 ineligible.

9. **Blocking. U still includes a known nonpositive current board if no candidate gets to a degenerate status.** `scripts/replacement_rule.py:485`, `:507`, `:520`, `scripts/round33_shadow.py:154`, `scripts/round33_step1.py:504`. The evaluator knows the current mean before preflights. It logs a degenerate pair only after a successful preflight and finite candidate scores. A finite nonpositive mean makes a pass impossible even if every candidate fails before that point. The shadow row discards the current mean and the classifier infers the condition from a pair's status.

   **Probe `DEGENERATE_RULE`.** Used the real evaluator and the saved 974001 sale state with finite zero current scores. With all five preflights and scores available, five pairs were degenerate and U was false. With five forced preflight failures, the same current board had zero degenerate pairs and U was true. At P=263 and no other U, that flips gate 2 from stop to unresolved.

   **Property.** Determine whether a qualifying exit could hide a positive from the known current-board eligibility for the relative-margin test, independent of which candidates returned a score. Retain real unresolved scoring in U and keep these degenerate or unscored exits out of N.

10. **Blocking. Watchdog startup and unbounded crash recovery can undercount active time.** `scripts/round33_watchdog.py:203`, `:219`. Active accounting starts after spawning the child and publishing and syncing the initial watchdog records. The child can execute during both writes. On resume a dead process group is treated as proof that at most one tick was lost, or two with a torn line. A delayed or stopped watchdog can die after its child has already run for much longer, and the driver losing its parent does not bound time before the watchdog died.

    **Probes.** `WATCHDOG_STARTUP_GAP` delayed writing `watchdog.json` by 0.5 s. The child reported 0.250 s of elapsed work against a 0.15 s cap, but the watchdog recorded 0.000 active seconds and exited 0. `CRASH_TAIL_LEDGER_ACCEPTED` resumed an unfinished ledger for a gone group, charged one tick and exited 0 with no evidence to bound the tail.

    **Property.** Account from child launch through completion and across segments. A resumed run needs a demonstrable upper bound on the unrecorded active interval. If the bound cannot be established, refuse certification.

## Frozen interpretations

| Build design choice | Review |
|---|---|
| Exclude degenerate exits from U | Agrees with Q1 when a finite nonpositive current mean makes the rule incapable of passing. Candidate status alone is insufficient. |
| Exclude any copy-deal with a non-fully-scored qualifying exit from N | Agrees with §3(a) and Q2, including pre-scoring refusals. |
| Require I3 for gates 1–2 | Agrees. I3 failure leaves (a) and b1 unresolved, and §6 puts I1–I3 before the formal gates. Provisional (a) arithmetic can still be reported as diagnostic. |
| Require a Mac I0 report for Linux (a) | Disagrees with the explicit pinned fallback. |
| Price only the 24 base games | The frozen text does not specify that exclusion when the arm is extended. It asks for the batch price as measured. See finding 7. |
| Allow (a) when b1 only misses coverage | Agrees with §4's per-arm coverage rule and Q10. The b1 miss still leaves b1 unresolved and stops the teacher. It does not establish a shared defect. |
| Top-level pass plus arm pass | Agrees as a schema convention when top-level pass means no shared blocker and admission checks the requested arm's bit. Keep that distinction for b2-only exceptions as well. |

## Checks that held

- I0's CLI recomputes the pinned 24-base and 60-total roster from the archive. Coverage extensions use the next ordered prefix, with AO1C controls for the same games. Whole-game AO1C comparison covers the priced and traced records. Shadow trace comparison includes the reset hash and every step in the trace pass. Dev mode uses a distinct tool label and its list parser rejects the frozen deal block.
- The RAO1C sale capture uses the pre-step callback before the sale and reads the returned observation, mask, table and counters at the buy callback. The live dev receipt reproduced all four on the isolated rebuild. The shadow and rule implementation files did not change since round 1. Their isolation and chosen-pair mask checks retain the prior findings, subject to finding 3.
- The prefix comparator otherwise covers the archived streams and the completed blind and hands through the affected shop. Step reconciliation retains AO and counts two scripted steps per R swap plus one per RR reroll. Gate thresholds, per-lineage counts and copy-level SE retain the frozen formulas.
- The focused Linux suite passed all 221 tests across Round 33 Step 1, driver and watchdog, I0, shadow, AO, and shop21. I capped the suite at two cores. The I0 rollout and hardware pricing on the Mac remain unverified in this review.
