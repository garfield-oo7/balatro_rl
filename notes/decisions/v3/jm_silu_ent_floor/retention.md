# Retention: `v3_jm_silu_ent_floor` (23 Dec 2026)

- **Status:** Held in place (`~/personal_projects/balatro_rl/jobs/v3_jm_silu_ent_floor`, ~17 GB). Zero files removed.
- **Evaluations finalized:** All three V3_DEV panels (`200M` `.VALID`, `100M`, `150M`) are finalized (`.gz`) and verified (`ao_check` PASS).
- **Committed artifacts (in git):** `notes/decisions/v3/jm_silu_ent_floor/{prereg.md,readout.md,readout.json,explainer_data.json,astra_viz.js,gate_200m.json,launch_log.tsv,retention.md}`, `data/jackdaw_1.3.0/v3_dev_eval.csv` (`v3-entfl-jm-silu-200m` rows) and summary JSONs, `site/v3_jm_silu_ent_floor_explainer.html`, and the three advisor reviews under `notes/decisions/advisor/`.
- **Deletion policy:** Nothing under `jobs/v3_jm_silu_ent_floor` will be deleted until the owner approves an explicit path list. Note `dead_ends.jsonl` on `s3` (2 training `pack_opening` dead ends) should be preserved before any future cleanup.
