# A2 council step 3 (pre-launch check): GPT-6.3 Astra, reasoning high, 14 Dec 2026

Saved by the coordinator from the delegate's final message (wording kept; links reduced to file:line). Reviewed
421a47e1 and the job copy at 122e562e. Coordinator's checks: `notes/decisions/v3/ablation_a2/council.md`.

1. **Step-1 fixes — Pass with one remaining gap.** The installer, checkpoint recovery, final verification, absolute deadlines and morning reinstall logic are sound. Evaluation bypasses two launch safeguards.
2. **Job copy and build — Pass.** The detached checkout, editable native module, source digest and official Jackdaw wheel match A2.
3. **Two-night readiness — Conditional pass.** Fix the evaluation launch check below. The Mac was on battery during review.
4. **Smoke — Sufficient with small additions.** One approved smoke is enough. Check its saved artifacts and game records as well as its manifest.

## Blocker

**Evaluation can start on battery or after a guard stop.** `supervisor_v3a2.sh:92-105`. `bounded()` checks only the clock before launching. The AC check at line 73 applies exclusively to training. The sticky stop check at line 62 disappears once the supervisor leaves the training loop. Meanwhile, the guard exits when training copies disappear. If power is disconnected during the last training segment, the supervisor can start the full evaluation and all six curves on battery, without the low-battery guard. A late guard stop can also go unnoticed.
**Fix.** Immediately before every evaluation launch, require `startable`, `on_ac` and absence of `guard.STOPPED`. Log the refusal and leave evaluation pending. Apply the same combined check inside `launch()` after checkpoint verification, so a delayed resume cannot cross its cutoff.

## Other findings

1. **Make the smoke acceptance criteria explicit.** `night_plan.md:74-78`. Check the effective v3 settings, AO1, 32,768 completed steps, and ledger hashes for the checkpoint zip, resume bundle and final. Require ten complete mechanics records, zero masked actions and no unexpected truncations. Empty skip or voucher collections are legitimate if the young policy takes neither action. Replace the recipe's original run-name argument instead of appending a second one, which would leave the production name visible to `pgrep`.
2. **Curve failures can look successful.** `supervisor_v3a2.sh:106-118`. A missing model or failed curve still leads to `supervisor done`. Log `CURVES INCOMPLETE` and the affected step. Verify each selected curve zip against its ledger before use.
3. **Include the smoke in tonight's approval.** `night_plan.md:80-98`. Schedule it at or after 23:00 SGT, followed by production upon passing. The supervisor also automatically evaluates whenever all three finals exist. Either include that contingency in the approved job list or explicitly disable evaluation on night 1.

## Verification

All eleven shell scripts passed macOS Bash 3.2 syntax checks; production settings loaded under `set -euo pipefail` with `DRY` absent. Verified both nights' absolute timestamps and Python's 07:40 SGT deadline. Tested the process-match expression against harmless sibling processes: it accepted the intended copy suffixes and rejected smoke and longer suffixes. Inspected the generated plist structure without installing it, the process-group and backstop logic, all eight saved scenarios and 21 passing checks, the trainer's save and recovery paths, and the evaluator diff. Verified clean detached `122e562e` (only the launch log differs from `421a47e1`). Confirmed A2 loads its own editable module `2b80ad25…`, observation digest `72f24886…`, Jackdaw source `cb107f4…` and official wheel; the v3 module remains `d8ebfb0f…`. Could not verify live launchd installation, actual overnight process termination, the pending smoke or a real A2 stop and resume.

**8.5/10 for launching tonight after a passing smoke and owner approval.** Enforcing the final launch checks, confirming AC power and recording the stronger smoke evidence would raise this to 9.5/10.
