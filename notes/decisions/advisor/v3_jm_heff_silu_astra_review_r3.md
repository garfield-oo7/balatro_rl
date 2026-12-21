# Round 3 blocker review of H_eff and SiLU

I checked whether `67723ad6..178fefa7` could waste the overnight run or invalidate its verdict. The round 2 blocker is closed.

- `silu_confirm/launchers/eval_batch.sh:25-36` clears the marker before evaluation and restores it only after all checks pass. `readout.py:63-86` reads the same merged results as `scripts/panel_valid.py:97-98`. My in-memory replay refused any checkpoint access and reproduced p = 0.048705. Changing one merged win to a loss gave p = 0.051250.
- The replay rejected a missing marker, duplicate copy, duplicate deal, missing deal and missing game end. All eight boss rates matched `v3_eval.readout` on archived SiLU s1, including 239 of 1,000 at Ante 8.
- CPU entropy and gradients matched an independent softmax calculation. I inspected both Metal paths, SiLU dispatch, resume checks and batch settings. Bash and plist syntax passed. I ran no training, evaluation, benchmarks or launchd jobs.
- Recovery caveat. An intact pair passed with a torn ledger tail and a foreign zip failed. `scripts/train_ppo_baseline.py:257` appends to the fragment, so `scripts/panel_valid.py:53` still raises `JSONDecodeError` until the ledger is repaired. Validation fails closed.

VERDICT: PASS — 0 blockers
