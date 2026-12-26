# Post-Run Raw-Artifact Audit — `v3_hand_moves`

- **Auditor:** GPT-6.3-Astra (`codex`, `gpt-6.3-astra`, `reasoningEffort: "high"`, read-only)
- **Date:** 26 Dec 2026 (`08:55 SGT` / `06:25 IST`)
- **Audited draft:** `notes/decisions/v3/hand_moves/readout.md` at `2e516335`
- **Audited raw artifacts:** `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_hand_moves` (`9,000` evaluation games across `100M`/`150M`/`200M` `V3_DEV`, `39` gzipped files SHA-256 verified, `7,983` training log blocks, manifests, artifact ledgers, `launch_log.tsv`, `heartbeats.tsv`, `gate_hand_moves.json`, and archived `ent100_200m` / `arm_t_200m` raw `results.json.gz`)

## Summary Verdict

- **Headline numbers & gate verdict:** **`PASS_HEALTHY`** (`36.57%` pooled `200M` `V3_DEV`, `−3.33 pp` paired vs `ent100_200m`, `−3.20 pp` paired vs `arm_t_200m`, `0` dead ends / masked actions / truncations across all `9,000` eval games, `V3_CONF_1`/`V3_CONF_2` untouched) **reconciled 100%** against raw artifacts.
- **Discrepancies flagged on draft `2e516335` (`12` items + omitted milestone/secondary metrics):** All 12 items and every omitted metric were reconciled directly into the updated `notes/decisions/v3/hand_moves/readout.md`:
  1. Last-5 training `sells/g` mean fixed from `4.00` -> `3.99` (`3.99467`).
  2. Replaced approximate `p_hand_move` snapshot table with exact nearest-real-step blocks (`~81k`, `31M`, `72M`, `116M`, `150M`, `~200M`) including the `s2` `150M` spike (`0.0407`) and `s1` `177M` spike (`0.0287`), noting `diag/p_hand_move` samples 512 rollout rows and excludes `PackOpening`.
  3. Replaced unsupported hand/shop entropy estimates with measured `0–30M` means (`3.66–3.78` hand, `0.77–0.78` shop, max shop `1.35`) and exact `MoveCard` legality conditions.
  4. Softened root-cause framing from proven causal attribution / impossibility of rediscovery to a plausible hypothesis consistent with the observed `150M`/`177M` transient spikes.
  5. Added the full `100M`/`150M`/`200M` hand-move & lost-blind evolution table, explicitly documenting `150M` `s2` (`4` plays after move, `4` played-order / `1` held-order changes, `0` improved plays, transient `27.752` lost-blind extra steps) and the `67` PackOpening + `1` Blind-1 discard breakdown at `200M`.
  6. Fixed peak RSS bound from `≤ 1.10 GiB` -> `1,269,344 KiB = 1.211 GiB` (Heartbeat 14).
  7. Fixed per-seed completion times to `153.3 / 157.0 / 149.4 min` (`s1 / s2 / s3`, `157 min` overall wall).
  8. Fixed disk footprint to `18.96 GiB` whole job (`16.89 GiB` guard-monitored dirs).
  9. Clarified AC power observations at launch (`80%`, not charging), evals, and completion (`67%`, charging).
  10. Clarified automated `--keep-ckpt 2` pruning (6 early checkpoints) and `finalize_panel.py` gzip replacement (39 files) vs zero manual close-out deletions.
  11. Corrected `ent_coef` at `50M` (`0.0175`) vs `100M`/`150M` (`0.005`) and removed unsupported `0.1%` post-fork probability claim in Option H1.
  12. Framed `(128, 64)` ceiling attribution as an open hypothesis and added preregistered secondary metrics (`74.43%` best joker order, `3,966/1,000` strict shop sales, `83.13% / 70.97% / 56.40% / 36.57%` Ante 5–8 boss clear rates, paired deltas vs `fork50m`/`entmv015`/`noao200m`, and `1` training dead end in `s3` at `168,218,422` steps).
