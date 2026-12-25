# Retention: `v3_jm_silu_ent_move` (25 Dec 2026)

- **Status:** Held in place (`~/personal_projects/balatro_rl/jobs/v3_jm_silu_ent_move`, ~18 GB). Zero files removed.
- **Evaluations finalized:** All three V3_DEV panels (`200M` `.VALID`, `100M`, `150M`) are finalized (`.gz`) and verified (`ao_check` PASS). Neither `V3_CONF_1` nor `V3_CONF_2` was run; conditional Batch 1 (`s4–s6`) was not launched.
- **Launchd:** `balatro.v3jmsiluentmove.chain` unloaded and plist archived at `jobs/v3_jm_silu_ent_move/balatro.v3jmsiluentmove.chain.plist.unloaded` (0 lingering processes).
- **Committed artifacts (in git):** `notes/decisions/v3/jm_silu_ent_move/{prereg.md,readout.md,readout.json,gate_ent_move.json,launch_log.tsv,retention.md,launchers/*}`, `notes/decisions/advisor/v3_jm_silu_ent_move_readout_astra_review.md`, `data/jackdaw_1.3.0/v3_dev_eval.csv` (`v3-entmv-jm-silu-200m` rows), and `data/jackdaw_1.3.0/v3_entmv_jm200_entmv015_s1-3_{100M,150M,200M}_V3_DEV_summary.json` + `_200M_V3_DEV_v3_eval.json`.
- **Deletion policy:** Nothing under `jobs/v3_jm_silu_ent_move` (or any prior `jobs/*` folder) will be deleted until the owner approves an explicit path list.
