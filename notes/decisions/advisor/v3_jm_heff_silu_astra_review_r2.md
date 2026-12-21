# Round 2 blocker review of H_eff and SiLU

I checked whether `67723ad6..6f101238` could waste the night or invalidate the result. Round 1 findings 1, 2, 3 and 5 are resolved for intact runs. Finding 4 remains open. Launcher paths below are relative to `notes/decisions/v3/silu_confirm/launchers/`.

## 1. A stale checkpoint can still change the primary verdict

`readout.py:63-79` checks the four markers, then reads every matching checkpoint file. A later row silently replaces an earlier row for the same copy and deal. The marker certifies the merged `results.json` that `scripts/panel_valid.py:97-98,133-140` checked. It does not certify that collection of checkpoint rows.

On a restart, `eval_batch.sh:22-26` recalculates the chunk count from available workers. A change from 12 to 9 workers leaves four-part checkpoint files beside the new three-part files. The pin omits chunk count, and only the current tasks feed the merged results (`scripts/v3_eval.py:476-487,510-518`, `scripts/v3_play.py:599-603`). For V3_DEV, `scripts/finalize_panel.py:144-149,157-161` checks deal coverage in the merged results and compresses all checkpoint files. A stale `part0of4` sorts after `part0of3`.

I ran `readout.main()` with in-memory files and four markers. Wins per 1,000 deals were tanh [217, 204, 227, 212, 231, 212] and SiLU [230, 230, 234, 219, 244, 221]. The verdict was `SILU_CONFIRMED` with p = 0.048705. I added one stale `v3_silucf_noao_silu_s7_V3_part0of4.jsonl` row for deal 1100000 with `won=0, masked_taken=1`. It replaced a win, all counts passed, and the verdict changed to `NOT_SEPARATED` with p = 0.051250. Removing the markers correctly refused the readout.

Keep the marker gate and compute the verdict from the validated `results.json.gz` rows. Clear the old marker before starting an evaluation attempt so an early failure at `eval_batch.sh:26` cannot bypass the cleanup at line 32.

## Non-blocking checks

- `readout.py:83-89` infers boss wins from blinds beaten. Skips break that inference. On archived SiLU s1 it reports 0% for Ante 8 despite 239 wins in 1,000 games. Use `ante_boss_beaten` from `scripts/v3_eval.py:600`. This secondary metric does not decide the verdict.
- `scripts/train_ppo_baseline.py:706-707` accepted an archived matching pair and refused a foreign zip and a missing bundle row. A simulated torn last ledger line raised `JSONDecodeError` even for an earlier intact pair. Recovery then requires ledger repair.
- Bash expansion matched each batch's training seeds and disk scope. The canary fixture returned 2 for missing finals or a guard stop and 0 for three finals with passing gates.
- 21 focused CPU, Metal and AMX tests passed. I ran no training, evaluation, benchmark or launchd job.

VERDICT: FAIL — 1 blockers
