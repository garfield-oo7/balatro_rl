# A2 council step 1 (plan, hypothesis, launch scripts): GPT-6.3 Astra, reasoning high, 14 Dec 2026

Saved by the coordinator from the delegate's final message; local paths shortened, links reduced to file:line.
Reviewed commit 4d5ac20e. Coordinator's checks and the fixes: `notes/decisions/v3/ablation_a2/council.md`.

1. **Supervisor — Blocked.** The installer fails in a normal production environment. The trainer's scheduled stop and resume logic is sound, but the supervisor has gaps around guard stops, interrupted saves and the compute window.
2. **Hypothesis — Revise before launch.** The exploratory promotion threshold is reasonable. The causal conclusions exceed what three training seeds establish.
3. **Plan — Feasible after fixes.** Two nights have adequate capacity at Ablation A's measured speed. The minimum required speed is overstated, and the smoke needs an approved place in the schedule.

## Blockers

### 1. The production installer exits before bootstrapping launchd

`install_night.sh:7-8`, `env.sh:36`

`install_night.sh` enables `set -euo pipefail` before sourcing `env.sh`. The latter expands `$DRY` without a default. Production leaves it unset. Bash exits with `DRY: unbound variable` before creating the plist.

I reproduced the failure with the isolated expression under `/bin/bash -u`. The fake runs always export `DRY`, and `bash -n` cannot catch this.

**Fix.** Use `${DRY:-}` or initialize `DRY` in `env.sh`. Add a production-mode check that sources the settings under Bash's unset-variable check with `DRY` absent. This requires no launchd job.

### 2. The approved night and the evaluation deadline are not enforced throughout the job

`supervisor_v3a2.sh:22-26, 50-52, 76-101`, `env.sh:16-20`

The supervisor checks the approved date once, before waiting for 23:00. Subsequent decisions use only the time of day. If the Mac sleeps through the approved window and wakes at 23:05 the following night, the old supervisor can launch without that night's approval. It also has no sleep prevention while waiting for 23:00.

The 07:50 backstop runs only inside the training loop. A slow or hung evaluation started at 07:29 can continue past 08:00. The evaluator uses a process pool, so stopping only its parent would also be insufficient.

**Fix.** Compute absolute opening, last-start and backstop timestamps for the approved date. Recheck them after waking and immediately before each launch. Keep the Mac awake while waiting for the opening. Run each evaluation in a dedicated process group with an independent deadline that terminates the group before 08:00. Make the same deadline cover the curves and evaluator check.

### 3. A guard stop can be undone by the supervisor

`supervisor_v3a2.sh:31-34, 50-68`, `guard_v3a2.sh:10-16`

The supervisor reads `STOPPED` once at the beginning of an iteration. The guard can then write `STOPPED`, kill the copies and exit while the supervisor is inspecting a checkpoint. The supervisor can launch a replacement after the guard has enumerated the processes. It can also start a new guard, which overwrites `STOPPED` with `running`.

Even if the supervisor notices the stop on its next iteration, it exits without terminating a replacement that escaped the guard. `AbandonProcessGroup=true` makes that especially consequential.

**Fix.** Make the stop marker persistent and separate it from ordinary guard status. Serialize the guard's stop decision and the supervisor's launch decision, or give the supervisor sole ownership of stopping and restarting jobs. A supervisor observing the marker must ensure its owned processes have stopped before exiting. Add a fake scenario that interrupts an actual resume, rather than only starting with a pre-existing marker.

### 4. The dry run can terminate real training

`dryrun.sh:9-22`, `supervisor_v3a2.sh:17-19, 52`, `guard_v3a2.sh:11-13`

The fake trainer uses the production run names. `J` isolates files, but process discovery is machine-wide. The fake 07:50 backstop can terminate real A2 processes if the check is repeated while training runs. The broad `_s` pattern also matches `_smoke`. The sampler's process check can match another experiment's sampler.

**Fix.** Give every fake invocation an independent run-name prefix and restrict termination to process groups owned by that invocation. Use exact production copy names and track the guard and sampler belonging to this supervisor. Refuse a dry run while production copies are active as an additional precaution.

### 5. A partial final can be accepted as completed training

`supervisor_v3a2.sh:38-46, 55-64, 79-102`, `train_ppo_baseline.py:348-358, 1166-1169, 1199-1204`

The trainer writes `final.zip` before recording its hash. The supervisor treats file existence as completion before checking whether the trainer is still alive. An interrupted final therefore permanently satisfies the completion test. The main evaluation can fail, yet the supervisor proceeds through the curves and eventually logs `supervisor done`.

The resume path also checks only the newest zip, although a previous valid checkpoint is retained. An interrupted newest save strands that copy for the night. The trainer already records hashes for both the zip and its resume bundle.

**Fix.** Wait for the trainer to exit, then verify the final against its ledger entry. For interrupted saves, select the newest complete, ledger-verified zip and bundle pair, recording any rollback. Preserve the Traceback stop rule. If a copy dies before its first checkpoint, explicitly report the blocked copy and preserve its folder for recovery. Propagate evaluation failures into an unmistakable incomplete status.

## Other findings, ranked

1. **The reading rule needs a direct comparison with A and a collapse condition.** `hypothesis.md:28-40` checks only the v3.0 twins. For example, A2 wins of 90, 128 and 160 would give 12.6% pooled and beat all three v3.0 copies, yet lose to A on two of three training seeds. The top row would attribute a cost to legacy reward anyway. Likewise, 159, 0 and 159 wins would pass the 10.6% promotion rule despite a collapsed copy. Restore the no-collapse condition in `ADVICE.md:188`, define it before launch, and report paired differences against both recipes. Use exact win counts for the thresholds, 378, 318 and 279 out of 3,000. Treat the bands as exploratory choices for v3.1. A result near v3.0 means the shorter horizon did not reproduce A's gain under v3 reward. It leaves reward-by-horizon interactions open. Report uncertainty across deals and across training seeds separately.

2. **Gamma changes reward normalization too.** `train_ppo_baseline.py:1023-1025` passes `args.gamma` to `VecNormalize`. Changing gamma changes the scale used to normalize training rewards, along with how the agent values future rewards. Keep the proposed flags and describe the treatment as the shorter gamma/lambda recipe with its corresponding normalization. Also record that A restarted three times early, v3.0 twice later and A2 is scheduled to restart once. Matching training seeds aligns deal streams, but different episode lengths change how many deals each copy consumes.

3. **The budget has more margin than stated.** `night_plan.md:34-43` gives 1,030 available training minutes before the second night's last-start cutoff. The actual rollout-aligned target is 30,007,296 steps, requiring **485.6 steps/s** before overhead. Ablation A's logs show 14m14s for its full evaluation and 15m23s for its six fresh curve points. Allow roughly 33 minutes including the evaluator check, giving about **502 steps/s** before startup and recovery overhead. Keep 556 as a conservative planning target if desired. The 450 steps/s gate is a separate health check and cannot guarantee completion in two nights.

4. **The smoke has no authorized time in the current sequence.** `night_plan.md:63-77` places training and evaluation before the launch approval and promises a 23:00 production start. Under the standing compute rule, schedule the smoke at 23:00 with explicit approval, then complete step 3 and launch later that night, or obtain an explicit exception. Include the machine readout and battery line before each launch. The isolated native build and clean detached job copy are reasonable. I agree with skipping another golden-record run while the native and observation sources remain unchanged.

5. **The checks can report success without proving their claims.** `prelaunch_check.sh:13-15` exits successfully even when it prints `PRELAUNCH FAIL`. Its dry-run check counts one completion and looks for two error strings. Assert the expected launches and exclusions per scenario and return a failing status on any mismatch. `supervisor_v3a2.sh:97-100` runs the evaluator check without comparing results. Compare the old and new common game outcomes by copy and deal before accepting the result. Drop the redundant A2 final 200-deal evaluation if those records can be extracted from the full evaluation.

## Verification and score

I reviewed commit `4d5ac20e`, the requested plan, scripts, five saved fake scenarios, prior launch scripts and logs, trainer callbacks, resume checks, retention, evaluator and comparison data. All A2 shell files passed `bash -n`. I checked the SGT date conversion and cutoff expressions, the actual prior artifact ledger, the three v3.0 final hashes against the CSV, and the existing job sizes. Ablation A occupies approximately 6.8 GiB. The 10 GiB training guard appears adequate. The native diff since `bd5fff26` is empty.

The normal 07:40 stop saves at an update boundary without writing a final. The 07:30 cutoff prevents its immediate restart. The resume flags preserve the original schedule, and the checkpoint retention policy preserves the requested curve milestones. These paths look correct.

I did not execute any launch, dry run, training, evaluation or launchd operation. I could not verify the pending evaluator and recipe branch, production bootstrap, the new native binary, the smoke or actual overnight recovery. The worktree remained clean.

**Readiness once steps 2 and 3 pass: 4/10.** Fix the installer, enforce the approved night through evaluation, isolate fake processes, make guard stops persistent and validate completed artifacts. With those fixes, an explicit smoke schedule and a narrower interpretation of the exploratory bands, I would raise this to **9/10**. No additional training arm or full regression suite is warranted.
