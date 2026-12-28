# Post-Screen Raw-Artifact Audits & Reconciliation: `v3_sell_floor_screen` (`3d1eb5a1`)

- **Date:** 28 Dec 2026
- **Audited commit:** `3d1eb5a1` on branch `v3-sell-floor-screen`
- **Auditors (parallel fresh read-only):**
  - Auditor A: Claude Opus 5.6 (`claudeAgent`, `effort: "high"`) — independently reran the `200`-deal probe on both `g995` models and recomputed all panel, paired-test, TB, and provenance checks from raw files.
  - Auditor B: GPT-6.3 Astra (`codex`, `reasoningEffort: "high"`) — independently recomputed all 5,000 `V3_DEV` games, paired tests, TB scalars, SHA-256 disk/pin/ledger/gzip hashes, `pmset` power log, and `ao_check`.

## Summary of Verdicts

Both auditors independently reproduced every `V3_DEV` win rate, Wilson 95% CI, paired `t(999)` comparison, probe count, SHA-256 pin, and `ao_check = PASS` (confirming no rerun is needed), and both returned **`RECONCILE NEEDED`** on `readout.md` and `launch_log.tsv`.

## Reconciled Items

| # | Raised By | Finding | Reconciliation Applied |
|---|---|---|---|
| 1 | Opus 5.6 + Astra | S1 and S2 marked as clean PASS despite missing the `design.md` §4 `train/sell_prior_kl` decay sub-criterion (`6–8×` rise to `0.0056–0.0064`). | Updated S1 and S2 verdicts to **PASS on primary outcomes; KL-decay sub-criterion NOT met** and added S2 mechanics caveats (`p >= 0.90` `-54%`, `best-order %` `77.0% -> 73.4%`, `MoveCard` `0.000/g`). |
| 2 | Opus 5.6 + Astra | Power and launch timestamps wrong (`12:55:40` / `13:39:00` vs actual `12:53:29` / `13:36:38`; 6s battery blip `12:53:28–12:53:34` overlapped training launch; probe took `~2m 23s` not `1m 29s`; missing probe row; `screen_s*` dirs hold `12:53:13` `FileExistsError` logs, not empty). | Corrected all timestamps in `launch_log.tsv` and `readout.md` §5, added failed launch + probe rows, disclosed 6s launch-overlap battery blip (AC Power continuous from `12:53:34` onward), and corrected disk sizes (`233.9 MiB` runs, `38.8 MiB` eval). |
| 3 | Opus 5.6 + Astra | "Shop Sell/g" included pack-opening sells (`4.588 / 4.971 / 4.597`) alongside top-level shop sells (`4.362 / 4.447 / 4.541`). | Split §2 table into three explicit columns: `Shop-Only Sell/g`, `Shop+Pack Sell/g`, and `All-Phase Sell/g`. |
| 4 | Opus 5.6 + Astra | Training integrity omitted nonzero `run/forced_exits` windows (`0 / 21 / 21 / 7 / 27`, peak `0.005–0.015`) and move-cap hits (`max 0.010–0.025`), and reported TB detection step rather than actual dead-end step (`15,032,747` / `48,820,694`). | Added forced-exit windows, peak rates, max cap-hit rates, and actual dead-end steps to §1 S4 and §4 table. |
| 5 | Opus 5.6 + Astra | Causal overclaims: `1–2M` means vs min points (`0.0046` / `0.0063`), single-seed rescue phrasing, `train/sell_prior_kl` cause (batch mean includes zero ineligible rows), and untested annealing claims. | Tempered all four claims in Takeaway, §4, and §6; framed `s4` result as "consistent with a rescue (not falsified)", KL rise as an un-decomposed hypothesis, and annealing as an untested proposal. |
| 6 | Opus 5.6 + Astra | `--jm-substep-gamma 0.995` caveats omitted (`s4_sellfloor` itself was `7×` above `s4` ctrl; `s5` `lost_blind_extra` rose `0.066 -> 0.150`; `s5` `best-order %` fell `77.0% -> 73.4%` with `46` vs `31` rescued losses; Lane 2 had `64` vs `6` undos and `-0.87` blinds / `+0.72` skips; late `45–50M` sub-step share climbed). | Added full balanced tradeoffs in Takeaway 2, §1 S3, §2 table (`JM Undos`, `JM Cap Hits`, `Rescued Losses`, `Skip/g`), and §6. |
| 7 | Astra | Control TB stats slightly exceeded strict `<= 50M` cutoff (`558,111` / `510,868` episodes, `2.27%` `s4` win, `0.1358` `s5` `p_sell_full`, `10.34%` `s5` `jm_sub`, `21,270` Lane 2 median steps/s). | Updated §4 table to strict `<= 50M` cutoff values and conventional median. |
