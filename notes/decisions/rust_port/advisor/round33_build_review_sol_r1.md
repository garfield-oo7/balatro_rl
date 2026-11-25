VERDICT: FIX

Round 33 Step 1 review by GPT-6.2-Sol at `9ba2c6bb8`, against frozen v3. Probes used the prescribed Linux interpreter. No game was played on the 939000–939999 evidence block.

## Findings

1. **Blocking. Gate 3 can stop at the exact passing boundary.** `scripts/round33_step1.py:652`, `scripts/round33_step1.py:713`.

   **Probe `EXACT_INTEGER_BOUNDARY`.** I constructed complete paired panels with integer blind differences. In `PINS` order, per-copy sums `[156, 288, 295, 180, 332, 244, 199, 175, 314, 163, 241, 140, 335, 292, 246]` total 3,600 over 15,000 games. The exact pooled result is +0.24. The gate returned `stop` at `0.23999999999999996`. A separate panel totaling 4,755 returned `0.31699999999999995` and suppressed the conflict line when gate 2 stopped.

   **Required property.** The gate 3 and conflict decisions agree with the exact rational paired effect, including equality at +0.24 and +0.317. Floating-point SE and interval reporting can remain separate.

2. **Blocking. The primary confirmed-negative count includes games with an unscored qualifying exit.** `scripts/round33_step1.py:527`, `scripts/round33_step1.py:539`.

   **Probe `ELIGIBLE / UNSCORED`.** One qualifying `no_offer` exit with no scores followed by one fully scored qualifying `no_pass` returned primary status `negative`. The implementation's strict Q2 option returned `none`. With 14 otherwise confirmed probe negatives in the lineage, that one game changes the floor from stop to pass.

   **Required property.** Apply the frozen Q2 sentence “A copy-deal with any unscored qualifying exit never counts” to the primary count. An R refusal with no eligible pair, or no score attempted, can establish that no pass was hidden and still disqualify that game's negative. The positive-side U predicate and the negative exclusions therefore differ.

3. **Blocking. A deterministic degenerate R result can turn a definite positive-floor stop into unresolved.** `scripts/round33_step1.py:475`, `scripts/replacement_rule.py:521`.

   **Probe `DEGENERATE_RULE`.** I called the real evaluator with one eligible pair, a finite all-zero current score vector, and a successful preflight with positive finite replacement scores. R returned `no_pass`, `current_fail=0`, `degenerate=1`. Classification returned `unresolved`. The evaluator sets this status only when a finite current mean is nonpositive, so no replacement can pass R's frozen relative-margin test at that exit. At P=263 and no other U, counting this deal gives unresolved instead of a definite gate 2 stop.

   **Required property.** Count U only where missing information can change R's answer to a pass at a qualifying exit. A finite nonpositive current score makes that exit unable to hide a pass. A degenerate pair still prevents that exit from supplying a fully scored negative. Genuine current-score, eligible preflight, and candidate-score failures that can hide a pass belong in U.

4. **Blocking. Identity and gate commands can certify incomplete or unadmitted inputs.** `scripts/round33_step1.py:758`, `scripts/round33_step1.py:792`.

   **Probe `IDENTITY_SUBSET`.** I supplied one unchanged real C2-O row for slot-1 s1, deal 939207. The I1-style `compare --arm plain` command printed “1 of 1 games equal” and returned 0 with 899 expected games absent. The same loop has no frozen roster check for I2 or I4. It also works as an I0 subset comparator, so the expected roster depends on the identity check being claimed.

   **Probe `NO_ADMISSION_ARTIFACTS`.** I supplied correctly sized in-memory shadow and b1 rosters and control blinds, with no completion or identity verdicts. The bare `b1_admitted=True` flag produced three passing gates and exit 0. Thus a capped output that happened to finish writing its checkpoints, or an (a) output that fails I1 outside the qualifying-exit cross-check, can still produce passing gate output.

   **Required property.** Evidence I1, I2, and I4 require their exact frozen copy-deal rosters. Gates called as the Step 1 verdict require successful completion, validity, cap enforcement and the required identity verdicts for the same pinned output records. Incomplete or failed evidence must route to unresolved. Subset comparisons and provisional arithmetic can still run as diagnostics.

5. **Blocking. The prefix comparator trusts the cut's blind count and visit after checking only the event offset.** `scripts/round33_step1.py:320`, `scripts/round33_step1.py:342`.

   **Probe `BLIND_CUT`.** With the archived first-shop prefix of 939207, I inserted a scripted sale event at its next event offset and set the associated firing's `blinds_done` to zero. Changes to the completed blind and one of its hands went undetected. The same comparison using the actual first-shop cut, `blinds_done=1`, detected both. The affected shop's first scripted event is the intended cutoff. The offset alone does not validate the other cut fields. A visit logged too early can similarly omit earlier visits from the comparison.

   **Required property.** Bind the first scripted event to the firing's correct action kind, visit, and completed-blind boundary. A bad boundary must fail identity, and every completed blind and its hands before that shop must be compared.

6. **Blocking. Launch admission leaves the runtime and caps outside the frozen and reviewed evidence binding.** `scripts/round33_run.py:67`, `scripts/round33_run.py:181`, `scripts/round33_run.py:195`, `scripts/round33_run.py:377`.

   **Probe `ENV_NOT_BOUND`.** I held an admitted manifest, host, model and source pins fixed and changed the engine and dependency identities returned by the runtime helpers. The same manifest re-admitted. The archive comparator excludes those fields on the explicit premise that the new manifest pins them. The worker records them and checks cached identity, which still allows a fresh output on a different runtime.

   **Probe `FROZEN_INPUTS`.** With the real Linux host ID and all model pins held fixed, fresh manifests with 999,999 seconds and 999,999,999,999 bytes for each evidence arm admitted. The same admission accepted b1 on Linux without a Mac price. The watchdog matches the supplied numbers, so those runs can exceed the frozen envelope without a cap rejection. The source hashes also match whatever checkout generated the manifest. They are not yet tied to the I0-tested code.

   **Required property.** Evidence launch binds the reviewed and I0-tested source and runtime identities, the host and worker count, and the applicable frozen or derived caps. On Linux that binding must show eligibility for the full arm. An independently checked launch record can provide the binding. The pending I0 runner can supply these inputs. The existing manifest interface does not carry them.

7. **Blocking. A worker assertion does not stop queued work.** `scripts/round33_run.py:297`.

   **Probe `POOL_ASSERTION`.** I ran the real executor path with one worker and four synthetic chunks. The first chunk raised a mask assertion. All three later chunks still entered before the driver received the exception. An assertion in a b1 chunk can therefore leave unrelated chunks playing even though section 7 stops the affected run.

   **Required property.** A fatal identity, isolation, mask or execution error promptly stops new and in-flight game work for the arm, and leaves an unresolved result. Ordered result collection and executor shutdown must not drain more evidence games after that error.

8. **Blocking. The watchdog can publish successful completion for a capped output and can lose active time.** `scripts/round33_watchdog.py:147`, `scripts/round33_watchdog.py:173`.

   **Probe `CAP_EXIT_DISAGREES`.** A simulated child exited 0 just after its final write put OUT over the disk cap. The watchdog called `cap('disk', 110)` and returned 3, but wrote `0\n` to OUT.exit. That is the exit file the launch monitor reads. `done.json` can already exist because the child writes it before the final watchdog check.

   **Probe `ACTIVE_GAP`.** A child that finished while the watchdog was delayed 31 seconds, with a 20-second cap and 10-second tick, returned success with zero active seconds. The gap heuristic cannot tell a real joint pause or machine sleep from a delayed watchdog while the child kept running. A resume can also start from the last persisted tick without accounting for the unfinished interval.

   **Required property.** The monitored completion status, admission status, and cap verdict agree, including after the last output write. Count elapsed work across resumed segments, and exclude a long interval only when the run was paused or the host slept. Any uncertain cap accounting must prevent certification.

9. **Non-blocking. Whole-game identity strips nonzero visit timing fields as well as the frozen zeros.** `scripts/round33_step1.py:271`.

   **Probe `NONZERO_VISIT_TIMING`.** Changing an archived zero `decision_seconds` to 1 in an otherwise unchanged real archived game produced no difference. Production AO1C has no scripted shop decision, so this is a defensive comparison issue.

   **Required property.** The zero-valued fields named by section 4 may be discarded. An unexpected nonzero value must be detected when it departs from the frozen comparison.

10. **Non-blocking. A malformed manifest kind bypasses the intended admission diagnostic.** `scripts/round33_run.py:152`.

    **Probe `MALFORMED_MANIFEST`.** A valid manifest with `kind=[]` failed with `TypeError: unhashable type: 'list'` before any games. I found no wrong admission in this case.

    **Required property.** Reject the malformed field at admission with the manifest field and expected type in the diagnostic.

## Checks that held

- `FROZEN_INPUTS` reproduced the allocation hash `2470e6fe…`, confirmed the Linux host ID, and matched each of the 15 archived `final.zip` files to both model-pin tables. The manifests selected 900, 15,000, and 7,500 games in the correct ordered lists. The archive tests reproduced all six qualifying-exit counts and the frozen I0 selection hash.
- Compared `replacement_rule.fire` before and after the split. The input construction, evaluation, live-step callback, and executor remain in the same order. The shadow uses `decide`, checks the live policy sale, steps only `Rebuilt`, and resolves the buy on the rebuilt shelf by sort ID. The copy's base refusal and policy refusal stop via the expected exceptions. The shadow restores the RNGs and checks live isolation. In `LIVE_974000`, slot-1 s1's AO1C and shadow reset and step traces matched through all 133 steps. The shadow logged nine exits. Both sides had no first guarded trade on this deal.
- The I3 comparison uses the first guarded shadow pass before either eligibility filter and requires all 900 pairs. RR's first reroll and k=0 trade both give the firing's original event offset. Whole-game comparison covers the archived streams and identity keys when the intended complete roster is supplied.
- Stage C's existing validity checks remain in place apart from the replaced step equation. The new equations count two steps per R swap and reconcile RR steps with rerolls plus two per swap. AO swaps remain their own term. All three arms retain AO1.
- With verified classifications, the per-cell positive counts and floor table are correct, including direct use of N for the negative floor. The paired copy and lineage means, within-lineage residual variance, SE, and t(12) interval agree with section 6 away from the comparison boundary.
- The focused suite passed 128 tests across Round 33 shadow, Step 1, driver/watchdog, AO, and shop21. I0(ii)–(iv), the per-arm coverage verdicts, and pricing remain for the pending I0 runner. The existing reset and step trace hooks and the pre-step R callback are available to that runner. The production receipt still needs to bind the selected I0 roster and its results to later launches.
