# v3 day 1: exact-resume check (resume at 11:13 SGT, 13 Dec 2026)

The three copies stopped at 10:40:34 SGT on `--stop-at 10:40` (an update boundary, so no steps were discarded). The
owner approved finishing the 30M schedule by day (13 Dec, about 11:00 SGT). `jobs/v3/resume_to_30m.sh` resumed each copy
at 11:13:32 SGT from its newest checkpoint (zip sha256 checked against `artifacts.jsonl`, `.resume.pkl` present) with
the same RECIPE, no `--stop-at`, `--timesteps 30000000`. Logs: `logs/v3_0_sK.resume2.log`.

| Check | Result |
|---|---|
| Step counter continues | s1 "resuming ... at 25190400 steps; 4809600 to go", first dump 25,198,592; s2 25,346,048 -> 25,354,240; s3 25,288,704 -> 25,296,896 (+1 rollout of 8,192 each) |
| LR and entropy match the schedule | linear 3e-4 -> 3e-5 and 0.03 -> 0.005 over 30M: at 25,190,400 the fraction left is 0.16032, giving lr 7.3286e-5 and ent 0.009008; logged 7.32864e-05 and 0.009008. s2 7.18856e-05 / 0.0088783, s3 7.24017e-05 / 0.0089261, both on the schedule |
| In-flight games replayed | `deals.jsonl` has 16 `resume` rows per copy (8 from the 06:13 resume, 8 from this one); the trainer checks each replayed game's state hash, observations and masks against the bundle and refuses to start on a mismatch; all three started |
| No repeated deals | 0 deal names repeated after this resume's rows, and 0 deals after them that were already played before (stop at a boundary: nothing to replay twice) |
| Machine | `pmset` at launch: on battery, 90%, discharging; AC attached by 11:20 SGT |
