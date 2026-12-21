# Blocker review of H_eff and SiLU

I checked whether `67723ad6..976f9183` could waste the overnight window or produce an untrustworthy result. Hold the launch. Launcher paths below are relative to `notes/decisions/v3/silu_confirm/launchers/`.

## Blockers

1. **The disk guard can kill both second batches near completion.** `guard.sh:73-74` counts every `${RUN}_s?` against the 16,777,216 KiB batch limit. `batches.tsv:2-5` and `train_batch.sh:22` reuse the same run prefix for both batches of each activation. The second batch therefore counts all six copies. I ran `du -skc ~/personal_projects/balatro_rl/jobs/v3_act_jm_sweep/run/runs/jackdaw_*/v3_actjm_noao_silu_s?` and got 8,706,100 KiB. The screen's `logs/noao_silu/heartbeats.tsv` recorded 8,315,180 KiB at 96,092,160 steps. A repeat of that heartbeat with the first batch still present gives 17,021,280 KiB and triggers the stop. Count only the directories for the current batch's `SEEDS`.

2. **Half the confirmation reuses the training seeds that selected SiLU.** `batches.tsv:2-3` repeats training seeds 1, 2 and 3 for both arms. I checked all three archived `v3_actjm_noao_silu_s*/manifest.json` files. They used those seeds, `seed_in_prefix=true` and Metal NA. The pre-registration specifies the same No-AO path, module and exact SiLU at `../prereg.md:21-31`. The seed controls both model initialization and training deals at `scripts/train_ppo_baseline.py:801,1169,1328`. Even if numerical differences change trajectories, these are repeats of the selected training conditions. The Welch test at `readout.py:56-62` counts them in the six copies intended to confirm the screen independently. Use six fresh matched training seeds for the confirmation, update the guard and readout to accept them, and keep the canary's deliberate matched repeats.

3. **A stopped canary can report PASS.** `chain.sh:46-53` runs the check even when training returns 1 or 3. `canary_check.py:71-74,125-143` accepts partial checkpoints and decides solely on the three metrics. This contradicts `../prereg.md:79-84`. I called the checker's `main()` with in-memory log and probe fixtures for three unfinished copies at 4.5M real steps. Sub-step share 0.05, cap hits 0.04 and move probability 0.16 produced `canary PASS` and exit 0. Require successful training and all three finals for PASS. Keep partial diagnostics and continue the confirmation as planned.

4. **A rejected panel can still decide the confirmation.** `eval_batch.sh:26-32` returns failure if panel validation fails. `chain.sh:57-59,67-69` records that failure but runs the readout whenever four output directories exist. `readout.py:36-51` reads checkpoint rows and checks only copy IDs and deal counts. A panel with 1,000 deals per copy and a masked action fails `scripts/panel_valid.py:135-139` yet still contributes to a verdict. Require four successful validations and use the validated results for the decision. Refuse invalid panels even when the readout runs separately.

5. **Resume checks the destination manifest but accepts another run's checkpoint.** `scripts/train_ppo_baseline.py:1081-1089,1247-1248,1306` checks the manifest selected by `--run-name`, then loads the independent `--resume` path. Its hash is recorded without comparison to the run's artifact ledger. I passed the archived Fix A `v3_actjm_jm_tanh_s1/ckpt/ppo_15003502_steps.zip` path to the resume checks with an in-memory same-recipe destination manifest marked `weighted_real`. Both manifest checks passed. The actual sidecar matched the schedules and all eight deal prefixes. It carries neither the entropy mode nor the SiLU flags (`scripts/v3_train.py:237-260`). The same mix-up can switch exact and fast SiLU. Verify both files against the destination run's ledger before loading either.

## Non-blocking

- `canary_check.py:25` resolves the copied smoke script's `--probe-only` import path to `/Users/scripts`. Use the job's `run/scripts`. The staging list at `../prereg.md:117-125` also omits the plist it later loads.
- `readout.py:32` raises a math domain error for equal means and loses accuracy near zero. At 10 degrees of freedom, `student_t_sf(0.001, 10)` returned 0.1882 instead of about 0.9992. The 5% cutoff checked out.
- `readout.py:78-83` omits the secondary boss pass rates by ante promised at `../prereg.md:98-99`.
- `notes/decisions/v3/decisions.md:81` says 10 minutes for the canary. The staged plan and launcher use a 20-minute cap.

VERDICT: FAIL — 5 blockers
