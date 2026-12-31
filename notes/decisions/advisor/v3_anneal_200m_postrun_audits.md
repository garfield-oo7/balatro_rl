# `v3_anneal_200m` Post-Run Raw-Artifact Audits (29 Dec 2026)

Independent read-only raw-artifact audits of `v3_anneal_200m` (`3 × 200M`, commit `c633befc`).

## Summary

| Reviewer | Provider / Model | Raw Verification | Verdict | Reconciliation |
|---|---|---|---|---|
| **Claude Opus 5.6** | `claudeAgent` / `claude-opus-5-6` (`high`) | All 6 SHA-256 pins (pin/disk/ledger/game rows), native `e1001479…`, rerun `ao_check = PASS`, exact `481 / 429 / 434` champion reproduction, recipe means/SDs, paired `t(999)`, Welch CI, all panel/TB/probe/dead-end numbers, confirmatory isolation, A1–A4 verdicts | **APPROVE** (zero blockers; 4 wording/rounding nits D1–D4) | All D1–D4 items reconciled in `readout.md` |
| **GPT-6.3 Astra** | `codex` / `gpt-6.3-astra` (`high`) | All 6 SHA-256 pins, native `e1001479…`, exact `481 / 429 / 434` champion reproduction across all 3,000 rows, paired `t(999)`, Welch CI, all panel/TB/probe/dead-end numbers, AO check, confirmatory isolation, durations, power log | **BLOCK** (readout wording/precision only; experiment sound, no rerun needed) | All 6 items independently verified against raw JSONL/`du` and reconciled in `readout.md` |

## Reconciled Fixes

1. **Mean blinds difference:** Fixed `+0.37` (from subtracting rounded means) to **`+0.36`** (`15.0067 - 14.6423 = +0.3643`).
2. **Causal framing on `s8`, `50%` ceiling, and recipe neutrality:** Narrowed `s8`'s `lost_blind_extra = 4.495` to a flagged observational outlier alongside its lower win rate (noting `s8` had fewer rescued losses `26` than `s9`'s `32` and `s3`'s `37`, higher best-order `75.2%` than `s3`'s `74.0%`, and lower `150–200M` `move/substep_share` `10.35%` than `s9`'s `10.82%`); replaced "confirming neutrality" with "no statistically detectable difference" (Welch 95% CI `[-9.22, +6.09]` pp).
3. **Ante 8 Boss entry cash:** Verified directly from raw JSONL (`n = 3,730` boss entries): `$85.0` pooled median (`$75.0–$95.5`), `$95.0` on wins (`$86.0–$101.5`), and `$57.0` on the `1,089` Ante 8 Boss losses (`$43.0–$63.0`); framed under-spending strictly as a hypothesis.
4. **Overflow, power, and settled `du -sk` precision:** Qualified zero-overflow claim (`joker_moves` and `hand_moves` overflow counters = `0`; `hand_ref_overflow` = `null` across all `6,000` rows); qualified `pmset` AC claim to the `26` recorded summaries during `02:11–04:48 IST` plus `05:09`/`05:13` launch-log readings (`0` recorded battery/sleep/wake events); updated `du -sk` to settled `605.2 MiB` runs + `51.0 MiB` eval.
