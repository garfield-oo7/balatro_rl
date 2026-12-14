# Night 2: preparation for the morning readout (written 14 Dec, about 02:35 SGT, while Ablation A trains)

The owner went to sleep with "push through and do whatever you can do right now, without needing a decision". This
note lists what was prepared, so the morning steps run quickly.

## Tools ready

- **CSV rows:** `export_rows.py EVAL_OUT RECIPE TRAIN_STEPS CODE [--append data/v3/v3_dev_eval.csv]` turns a finished
  `scripts/v3_eval.py` output into `data/v3/v3_dev_eval.csv` rows (one per copy, then pooled). Check: run on
  `jobs/v3/run/eval/v3_0_30M_dev`, it reproduces the four committed v3.0 rows byte for byte, CRLF line ends and
  `evaluated_utc` (summary.json's mtime) included, both printed and appended to a copy of the header.
  For Ablation A: `python3 -I export_rows.py ~/personal_projects/balatro_rl/jobs/v3a/run/eval/v3_0_myopic_30M_dev
  v3.0-myopic 30000000 e89087c3 --append data/v3/v3_dev_eval.csv`, then copy its `summary.json` and `v3_eval.json` to
  `data/v3/v3_0_myopic_30M_V3_DEV_{summary,v3_eval}.json`, as for v3.0.
- **Curve table:** `jobs/v3a/curve_table.py OUT.md` runs and gives the v3.0 rows below. The 5M point is missing
  because its evaluation was killed at 15:58 SGT on 13 Dec; `curves_v3a.sh` finishes it after Ablation A's evaluation
  (the output folder resumes).

## v3.0's curve so far (first 200 V3_DEV deals per copy, 600 games per point)

| Checkpoint | Wins | Win rate | Mean blinds |
|---|---:|---:|---:|
| 10.0M | 0/600 | 0.0% | 8.70 |
| 15.0M | 8/600 | 1.3% | 9.60 |
| 20.0M | 19/600 | 3.2% | 12.17 |
| 25.0M | 39/600 | 6.5% | 13.04 |
| 30M final | 50/600 | 8.3% | 14.75 |
| 30M final, 1,000 deals | 249/3000 | 8.3% | 14.72 |

The win rate was still rising at the end of training: +3.3 points from 20M to 25M and +1.8 from 25M to 30M, while the
learning rate and the entropy bonus were annealing to their final values. This is a reading of 600 games per point (a
95% interval of about ±2 points at 6-8%), not a test. It suggests asking whether a longer schedule (say 50M, with the
schedules stretched to match) beats 30M. That question belongs to the next-pass plan, and the council brief already
asks about the curves.

## Open for the owner in the morning (no decision taken overnight)

- **Where the pages are published.** `README.md` names the tailnet pages served by the Linux box
  (`lostcase...:8080`, `balatro-site.service`) as the published copies. The Linux box is retired (13 Dec), so the
  after-run step "republish the results page and notebook, give the owner the URLs" has no home. Options: serve
  `site/` from the Mac the same way (`python -m http.server` bound to localhost plus `tailscale serve`); or republish
  the claude.ai artifacts (last updated 20 Oct); or both. Recommendation: serve from the Mac, the same recipe as on
  Linux, so the URLs keep their shape apart from the host name.
- The next-pass choices that follow from the Ablation A verdict and the curves (in the readout).
