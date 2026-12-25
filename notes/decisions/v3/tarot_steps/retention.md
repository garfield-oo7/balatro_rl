# Retention: `v3_arm_t_tarot_steps` (26 Dec 2026)

- **Archive copy (SHA-256 verified, 0 files removed yet):** `126` files (`433 MB`) copied to `~/personal_projects/balatro_rl/archive/v3_arm_t_tarot/` with manifest `archive/v3_arm_t_tarot/manifest.sha256.tsv`:
  - All 3 `final.zip` models (`s1`: `a01f1da4...`, `s2`: `d00b7136...`, `s3`: `0fd6f6a8...`) + `manifest.json` + `artifacts.jsonl` + `dead_ends.jsonl`
  - All 6 named milestone checkpoints (`100M` and `150M` `.zip` + `.resume.pkl` for `s1–s3`)
  - All 4 finalized evaluation panels (`100M`, `150M`, `200M` `V3_DEV` + `200M` `V3_CONF_1`: `.json.gz` + `summary.json` + `v3_eval.json` + `.VALID`)
  - All training/guard/eval logs, `supervisor.log`, `gate_tarot.json`, `launch_log.tsv`, `STATE`, `status/*`, `chain.log`, `batches.tsv`, and `balatro.v3armttarot.chain.plist.unloaded`
- **Launchd:** `balatro.v3armttarot.chain` unloaded and archived (`0` lingering processes).
- **Committed artifacts (in git):** `notes/decisions/v3/tarot_steps/{design.md,prereg.md,readout.md,readout.json,gate_tarot.json,launch_log.tsv,retention.md,launchers/*}`, `notes/decisions/advisor/v3_arm_t_tarot_steps_{astra_review,readout_astra_review}.md`, `data/jackdaw_1.3.0/v3_dev_eval.csv` (`v3-arm-t-tarot-200m` rows), and `data/jackdaw_1.3.0/v3_arm_t_s1-3_{100M,150M,200M}_V3_DEV_summary.json` + `_200M_V3_DEV_v3_eval.json` + `_200M_V3_CONF_1_{summary,v3_eval}.json`.
- **Candidate deletion path list (awaiting owner approval; ~19 GB freed; `185 GiB` currently free):**
  - `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_arm_t_tarot` (`19 GB` — intermediate 1M-step checkpoints; all kept models, milestones, finalized evals, and logs are verified in `archive/v3_arm_t_tarot/`).
