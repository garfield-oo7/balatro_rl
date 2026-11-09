# Sol code review, round 2

Reviewer: fresh GPT-6.1-Sol. Reviewed the requested paths in `git diff 5e569b7 HEAD`, the round-1 report, build notes and locally saved recovery-smoke logs. No code edits, commits, training, panels, Mac access or main-checkout access. This report is the only project file created. Small checks ran on Linux core 5 with `OMP_NUM_THREADS=1`, `PYTHONDONTWRITEBYTECODE=1` and `~/.cache/jdvenvs/py-rust023/bin/python`. No game seeds were executed.

The requested historical object `42404f6` is unavailable (`git show 42404f6:scripts/scripted_shop.py` returns `fatal: invalid object name '42404f6'`). Comparison therefore used this worktree's available `scripts/scripted_shop.py` functions and `reevaluate.py` recording path; exact equivalence to that historical object is not certified. Builder A's implementation was read only to establish the panel driver's call contract, not reviewed as a change.

## Findings

1. **A missing mandatory milestone still permits `lane_done`.**
   - **Location:** `scripts/shop03_mac_lanes.sh:186`, `scripts/shop03_mac_lanes.sh:202`.
   - **Severity:** blocking for launch.
   - **Failure scenario:** a completed or recovered folder contains `final.zip`, but the 250k milestone sidecar is absent (for example, an older save layout, an interrupted/manual recovery or an incomplete artifact transfer). The final-only path has no trainer, so the checkpoint loop immediately breaks. It never checks 500k or 750k either. If the final trunk check passes, the lane writes `lane_done`; the final stop readout is explicitly nonbinding. Subsequent invocations skip the seed permanently, although no mandatory health or S1–S3 gates passed. The new completion marker therefore does not yet guarantee checked completion. This is visible directly in the final-only branch; no training reproduction is needed.
   - **Fix:** fail closed when a required milestone cannot be checked. Before writing `lane_done`, require every mandatory gate's persisted pass/waiver record for the configured production milestones, as well as final gates. If smoke runs intentionally omit later milestones, calculate their required set explicitly from the smoke target rather than using the same unconditional `break` for production.

2. **Recovery can still make a pending health gate silently omit the latest completed update.**
   - **Location:** `scripts/shop02_checks.py:159`–163; recovery boundary introduced by `scripts/train_ppo_baseline.py:130`–136.
   - **Severity:** should fix (round-1 finding 6 remains partially unresolved).
   - **Failure scenario:** with five environments, recover the 500k milestone before its health gate passed. The checkpoint is at START+500000; the last completed update was at START+499200, whose metrics normally appear at START+501760. `scalars()` discards the old event file's records at or after the recovery's initial zero-counter record, START+500000. The resumed logger has no pending train metrics to dump at its first rollout end, START+502560; its first new train metrics appear at START+505120. That later record satisfies the readiness test (`max(step) > gate_step`), but is excluded by the `gate_step + rollout` filter. The gate then passes using the older twelve records, omitting the START+499200 update. A bad latest update can thus escape the last applicable health gate.
   - **Evidence:** inspected installed `MaskablePPO.learn()` (`dump_logs()` precedes `train()`). An in-memory series with pre-recovery train records through START+499200 and the first resumed record at gate+5120 returns `ok=True`, KL 0.005, rather than reporting missing required metrics. The new test covers uninterrupted delayed logging, not loss of pending metrics during recovery.
   - **Fix:** persist health metrics with their update-completion steps, including enough history with each recoverable checkpoint, or preserve and explicitly attribute the original delayed records that describe updates already contained in the checkpoint. Require coverage of the intended last update; merely finding any later record is insufficient. Add a recovery-boundary regression.

3. **Resumed panel games are not bound to the model or engine that produced them.**
   - **Location:** `scripts/rust_shop_panel.py:100`–107, `scripts/rust_shop_panel.py:127`–129.
   - **Severity:** should fix.
   - **Failure scenario:** run part of a job with `--out`, replace/rebuild the ZIP under the same registered agent path, then restart with the same output directory. Matching thresholds alone authorize reuse of the old games, while remaining games use the newly loaded model. All rows are attributed to the current model path and can be recorded as one recipe. A changed wheel or evaluation flags have the same problem. Arm A does not establish the identity of cached C games. This cache behavior is inherited from the old driver, but the newly added resumable Rust driver retains the reproducibility hole.
   - **Fix:** fingerprint model ZIP contents, engine provenance, evaluation flags and controller/driver implementation in checkpoint metadata. Reject incompatible or unidentified caches before reuse; carry that identity into `results.json` and recorded metadata. Test a model/engine/flags mismatch without playing games.

4. **An empty new event stream leaves the previous stream's CSV in place.**
   - **Location:** `scripts/rust_shop_panel.py:217`–220.
   - **Severity:** should fix.
   - **Failure scenario:** record an agent with hand-phase SellJoker/UseConsumable events, then record a replacement evaluation of the same agent with zero such events. Because the empty `hand_events` list skips writing, the previous `hand_events.csv` survives beside newly replaced `runs.csv` and summary rows. A Spectral-guard reader sees events from the wrong evaluation and cannot infer that the new evaluation had none. `events.csv` and `visits.csv` have the same stale-file behavior. The hand-event guard makes this inherited conditional-write pattern newly consequential.
   - **Fix:** replace every event artifact on every recording, including empty streams (write a known header with no rows, or remove the prior file under a documented empty-stream convention). Add a two-recording regression where the second result has no events.

## Round-1 disposition

1. **FIXED:** warm starts and their manifest-based recoveries use the anchored milestone callback, stable registry names and a sidecar written after the ZIP; worker counts no longer shift the 500k gate outside its applicable window.
2. **NOT FIXED in full:** `RECOVER=1` now resumes under the watcher, persists passed gates and distinguishes final ZIPs from checked completion, but finding 1 above still allows missing required gates to produce `lane_done`.
3. **FIXED:** HTTPS and local installs read PEP 610 archive hashes (current and legacy forms), retain filenames and require agreement with an available source file before declaring an official wheel.
4. **FIXED:** an existing manifest survives resume; only after successful loading is a recovery entry appended, including checkpoint hash, loaded counter and invocation provenance. Initialization lineage and milestone anchor remain intact.
5. **FIXED for the reported cases:** explicit zero counters at each training start make first-rollout increments and restarted counters visible; the first check's default lower bound is clamped to START. The supplied regressions cover both examples from round 1.
6. **NOT FIXED in full:** the delayed-event window and exit-4 retry fix uninterrupted training, but recovery discards the required pending metrics and can still pass with an older window (finding 2 above).
7. **FIXED:** startup now skips matching waived fired gates, and the per-check path records a pass for the waiver without deleting amendment evidence.
8. **FIXED:** the stale wheel commit-reader test now expects the installed version and matching data-directory label; the coordinator's optional score-API version suffix is accommodated in the changed test.

## Verification and limits

- Focused pytest selection across the four requested test modules: **12 passed, 25 deselected**, in 4.10 seconds, with the required CPU/environment restriction and pytest's cache provider disabled. Selection covered provenance, milestones, dry-run recovery/waivers, counters, health, version labels, registry resolution and chunk merge. No model/game tests, training or panel execution.
- The normal `record()` win-rate expression correctly rounds the mean to four decimal places; summary, histogram and per-seed schemas match the old recording format. The new driver additionally retains arm A's own-shop and hand-phase artifacts. No finding against the main C-row aggregation or seed-keyed arm A comparison.
- The local recovery-smoke logs support the reported process-group cleanup and preserved initialization/recovery manifest. At inspection time, `recovery_smoke2.log` ended after the second recovery launch; it did not yet demonstrate completion to 1,101,472. That is outstanding acceptance evidence, not a claimed failed run. No Mac process was accessed.
- Process-group termination, interruptible sleeps and the sibling gates directory address the reported smoke defects by inspection. A successful short smoke does not exercise missing production milestones or the pending 500k health gate after recovery.

Verdict: OBJECT
