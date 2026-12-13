# Backup batch v3_0_30M_20261213 (13 Dec 2026, about 15:40 SGT)

Owner's approval (13 Dec): back up v3 models to the Linux box's `~/balatro_backup` only (no project work there).
Procedure: `move_to_mac/plan.md` "Back up future v3 models", run from the Mac home.

49 files, 1.29 GB, paths relative to the Mac home (`files.list`), sha256 in `files.sha256`:
- per v3.0 copy (s1, s2, s3): `final.zip`, `manifest.json`, `artifacts.jsonl`, `deals.jsonl`, `joker_layer.jsonl`
  (s3 also `dead_ends.jsonl`), checkpoints 5,013,504 / 10,027,008 / 15,040,512 / 20,004,864 / 25,018,368 /
  29,933,568 (the last with its `.resume.pkl`), and the TensorBoard event files;
- the V3_DEV evaluation of the 30M finals: `eval/v3_0_30M_dev/{results,summary,v3_eval}.json`.

Destination: `devbox:~/balatro_backup/from_mac/v3/v3_0_30M_20261213/`. `sha256sum -c` on Linux: all 49 OK.
The Mac originals stay in `jobs/v3/run`; the other 1M checkpoints are Mac-only.
