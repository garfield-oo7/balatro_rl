# Retention: `v3_jm_silu_cap256` (25 Dec 2026)

- **Archive copy (SHA-256 verified, 0 files removed yet):** `107` files (`580.9 MB`) copied to `~/personal_projects/balatro_rl/archive/v3_jm_silu_cap256/` with manifest `archive/v3_jm_silu_cap256/manifest.sha256.tsv`:
  - All 3 `final.zip` models (`s1`: `642a6218...`, `s2`: `bac3f89e...`, `s3`: `026d1eb2...`) + `manifest.json` + `artifacts.jsonl`
  - All 6 named milestone checkpoints (`100M` and `150M` `.zip` + `.resume.pkl` for `s1–s3`)
  - All 3 finalized `V3_DEV` panels (`100M`, `150M`, `200M` `.json.gz` + `summary.json` + `v3_eval.json` + `.VALID`)
  - All training/resume/guard/eval logs, `gate_cap256.json`, `launch_log.tsv`, `STATE`, `status/*`, `chain.log`, and `balatro.v3jmsilucap256.chain.plist.unloaded`
- **Launchd:** `balatro.v3jmsilucap256.chain` unloaded and archived (`0` lingering processes).
- **Committed artifacts (in git):** `notes/decisions/v3/jm_silu_cap256/{prereg.md,readout.md,readout.json,gate_cap256.json,launch_log.tsv,retention.md,launchers/*}`, `notes/decisions/advisor/v3_jm_silu_cap256_readout_astra_review.md`, `data/jackdaw_1.3.0/v3_dev_eval.csv` (`v3-cap256-jm-silu-200m` rows), and `data/jackdaw_1.3.0/v3_cap256_jm200_cap256_s1-3_{100M,150M,200M}_V3_DEV_summary.json` + `_200M_V3_DEV_v3_eval.json`.
- **Candidate deletion path list (awaiting owner approval; ~33 GB freed):**
  - `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_jm_silu_cap256` (`33 GB` — mainly intermediate 1M-step checkpoints; all kept models, milestones, finalized evals, and logs are verified in `archive/v3_jm_silu_cap256/`).
