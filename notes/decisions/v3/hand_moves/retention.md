# Retention: `v3_hand_moves` (26 Dec 2026)

- **Archive copy (SHA-256 verified, 0 manual deletions yet):** `322` files (`876.2 MiB`) copied to `/Users/garfield007/personal_projects/balatro_rl/archive/v3_hand_moves/` with manifest `archive/v3_hand_moves/manifest.sha256.tsv`:
  - All 3 `final.zip` models (`s1`: `6466e8c2...`, `s2`: `e42fbb24...`, `s3`: `60754445...`) + `manifest.json` + `artifacts.jsonl` + `dead_ends.jsonl`
  - All 6 named milestone checkpoints (`100M` and `150M` `.zip` + `.resume.pkl` for `s1–s3`)
  - All 3 finalized `V3_DEV` evaluation panels (`100M`, `150M`, `200M`: `results.json.gz`, `summary.json`, `v3_eval.json`, `.VALID`, `ckpt/*.jsonl.gz`)
  - All training/guard/eval logs, `supervisor.log`, `gate_hand_moves.json`, `launch_log.tsv`, `STATE`, `status/*`, `chain.log`, `batches.tsv`, and `balatro.v3handmoves.chain.plist.unloaded`
- **Launchd:** `balatro.v3handmoves.chain` unloaded (`0` lingering processes).
- **Committed artifacts (in git):** `notes/decisions/v3/hand_moves/{design.md,prereg.md,readout.md,readout.json,gate_hand_moves.json,launch_log.tsv,retention.md,launchers/*}`, `notes/decisions/advisor/v3_hand_moves_{astra_review,readout_astra_review}.md`, `data/jackdaw_1.3.0/v3_dev_eval.csv` (`v3-hand-moves-200m` rows), and `data/jackdaw_1.3.0/v3_hand_moves_s1-3_{100M,150M,200M}_V3_DEV_summary.json` + `_200M_V3_DEV_v3_eval.json`.
- **Holdouts:** Both `V3_CONF_1` and `V3_CONF_2` remain strictly untouched.
- **Candidate deletion path list (awaiting explicit owner approval; ~19.0 GiB freed; `128 GiB` currently free on `/System/Volumes/Data`):**
  - `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_hand_moves` (`18.96 GiB` — APFS job clone + intermediate checkpoints; all kept models, 100M/150M milestones, finalized evals, and logs are SHA-256 verified in `archive/v3_hand_moves/`)
  - `/Users/garfield007/Library/LaunchAgents/balatro.v3handmoves.chain.plist` (`1 KB` — unloaded plist; copy archived as `balatro.v3handmoves.chain.plist.unloaded`)
