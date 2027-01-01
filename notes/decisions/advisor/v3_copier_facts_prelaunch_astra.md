# Copier facts: pre-launch review at 07930d26

GPT-6.3-Astra, high, read-only, 1 Jan 2027. Blockers only. **Verdict: block; three blockers in recovery and the verdict calculation, none in
the model or trainer code.** All three fixed the same day (next commit).

1. **Crash recovery had no checkpoint to resume from.** The 50M interval saves nothing between the 200M fork and the 250M finish, so a crash at
   249M loses the whole run, and a copy stopped by rule leaves nothing to score. *Fixed:* `--ckpt-updates 122`, one recovery file per 1M steps,
   newest two kept.
2. **A stopped copy could not enter the six-copy verdict.** The launcher skipped it, then asked the panel check for all three seeds, and the
   readout looked only in the normal panels. *Fixed:* `score()` in `launch.sh` checks the surviving copies by their real seeds and scores the
   stopped copy's ledger-checked newest checkpoint in its own panel; `readout.py` takes each copy from exactly one panel.
3. **The guardrail passed a loss of exactly two points.** Floating-point subtraction gave -1.999999999999999. *Fixed:* the means are rounded to
   nine decimals first; 120 games lost of 6,000 now reads as -2.0 and fails.

Checked by the reviewer, no blocker: the GPU parameter layout, Adam activity, minibatch indices, gather kernel, forward and backward buffers, the
mixed-precision path, the copy rule, the actor and evaluator routes, the optimizer conversion, random-state restoration and the launch commands. The
nine CPU tests passed for it too. Not verified under its limits: running on the GPU, mixed-precision numbers, training, live crash recovery.

Found while testing the fixes: the scorer records absolute model paths, so the stopped-copy check compared against a path that never matches. Fixed.
