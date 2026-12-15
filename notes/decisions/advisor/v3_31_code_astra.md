# v3.1 step 2 code review, GPT-6.3 Astra (council step 2, 15 Dec 2026)

Saved by the v3.1 thread from the delegate's final message; links shortened to repository-relative paths.
Coordinator's notes: `notes/decisions/v3/v31/council.md`.

**Launch verdict: hold for one prelaunch-check fix.** I found no blocker in the network, observation encoding or training recipe.

Reviewed `3b928da6..5bb8bc29`, including the three plan amendments.

## Verdicts

1. **Correctness — PASS.** Both routes agreed on every observation key, action table, mask and hand reference for hands of 1–34 cards under two table seeds. The sentinel preserves card counts. I found no behavioral change at `hand_cap=8`.
2. **Policy — PASS.** Hand and shop rows use their respective references. Other actions retain index scoring. The menu bias, empty-set handling and separate actor and critic gradients are correct. All three live smoke checkpoints loaded successfully.
3. **Trainer, evaluator and provenance — PASS with a verification gap.** The cap reaches the manifest, resume checks, evaluator flags and identity. The recipe matches A2 apart from the intended changes. The recorded integration results predate the final cap increase.
4. **Launch scripts — CONDITIONAL PASS.** The supervisor implements three simultaneous starts, verified checkpoint recovery, sticky guard stops, evaluation and six curve points. The prelaunch check currently fails, and the supervisor assumes three lanes regardless of the smoke winner.

## Blocker

### B1. The prelaunch check always reports A2 leftovers

`notes/decisions/v3/v31/prelaunch_check.sh:17`, `guard_v31.sh:2`, `supervisor_v31.sh:2`

**Failure.** I ran the exact leftover-name search. It returned success on two comments mentioning `guard_v3a2.sh` and `supervisor_v3a2.sh`. The script therefore sets `fail=1` and exits with `PRELAUNCH FAIL` even when the recipe and dry run pass.

**Fix.** Remove those two historical filenames from the comments or restrict the check to executable lines. Keep the check for actual stale paths. Run the complete prelaunch check in the prepared job copy before installation.

## Other findings, ranked

### 1. The two-lane smoke winner cannot be launched as tested

`env.sh:15-16`, `supervisor_v31.sh:68-79`, `install_run.sh:27-28`

The supervisor starts every unfinished copy immediately. Changing thread counts cannot limit concurrency to two. The launchd plist also does not propagate thread overrides supplied only to the installer's shell.

If three lanes win with the committed defaults, this requires no change. If two lanes win, this becomes a launch blocker. Persist the winning thread settings in the installed configuration and limit concurrent trainers to two, launching the remaining training seed when a slot opens.

### 2. The recorded launch evidence belongs to the earlier hand cap

`launch_log.tsv:5-6`, `tests/test_v3_trainer.py:561`, `tests/test_v31_launch_e1.py:30`

B3 records the integration, golden and regression results at `f4f73a8e+`. The cap became 32 in `f233da37`, with a different native module digest.

My direct checks cover the new cap, including real checkpoint loading. They do not establish exact resumed training or a complete official-wheel evaluation at 32. Record the final-build N4 and E1 results and the refreshed golden comparison before declaring the gates complete. No need to repeat the entire regression suite for this finding.

### 3. The prelaunch pytest selection misses its intended v3.1 recipe test

`prelaunch_check.sh:16`, `tests/test_v3_trainer.py:276`

`-k recipe_command_lines` selects the older recipe test. It misses `test_v31_recipe_is_a2_with_the_policy_and_hand_cap`.

The shell comparison still checks the launch arguments against `V31`. I independently confirmed that comparison and ran the missing test successfully. Include both test names in the prelaunch selection so future changes cannot silently weaken the twin comparison.

### 4. E1 permits a run with no actual joker reorder

`tests/test_v31_launch_e1.py:47`, `supervisor_v31.sh:107-121`

E1 deliberately filters the `ao_check` failure for zero changed reorder events. That is understandable for four games with a nearly untrained policy. It establishes that AO1 fires, while the full reorder invariant remains unverified.

Keep the small smoke. Require the unfiltered `ao_check` on the completed 3,000-game evaluation before interpreting the result. The supervisor currently proceeds to curves whenever the evaluator exits successfully.

### 5. The speed-gate report can print PASS above the memory limit

`gate_a6.sh:13-24`, `hb.sh:11`

The report flags RSS above 4 GB in text without changing the PASS verdict. It also omits `hand_ref_overflow_total`, although the trainer emits it.

Make the reported S1 verdict include its stated memory criterion. Display the hand-overflow total separately from shop overflow. The plan accepts a counted sentinel beyond 32, so I would retain that distinction instead of automatically stopping on a hand overflow.

## Checks and limits

Following the **Prove It Works** principle, I checked the actual artifacts and both implementations.

- **41 targeted tests passed** on the current build, covering hand-cap boundaries, hidden-card determinization, real large-hand logits, mixed action routing, finite gradients, actor/critic isolation, recipe equality and overflow logging.
- An independent read-only sweep checked **24,496 play/discard references** across hand sizes 1–34 and two table seeds. Both routes agreed byte for byte on all observation keys, with equal masks and tables.
- All three smoke copies' 49,152-step model and resume files matched their artifact-ledger hashes. Each loaded as `V31Policy`, with `(32, 15)` hand cards, `(436, 6)` references, matching bundle timesteps and finite parameters.
- The evaluator accepted all three manifests with `hand_cap=32`. Their first training deals matched their respective A2 twins.
- The launch recipe matched the amended fixture exactly after removing `--stop-at` and adding checkpoint retention. Every shell script passed `bash -n`.
- I inspected the supervisor, guard and dry-run scenarios. The supervisor has no morning stop. It retains an explicit seven-day outer bound, followed by a backstop 20 minutes later.

I did not edit files, build native code, start training or evaluation, run launchd, execute the file-writing dry run, or interfere with the running smoke. I did not independently establish the winning lane configuration, final-build exact resume or end-to-end evaluation.

## Launch score

**8/10 once the speed smoke passes.**

I would raise this to **9.5/10** after fixing B1, recording the final-cap N4, E1 and golden results, and confirming that the installed supervisor uses the smoke-winning concurrency. I found no reason to redesign the policy, alter the reward or change the A2 comparison.
