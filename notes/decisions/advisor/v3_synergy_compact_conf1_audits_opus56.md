# Parallel Independent Read-Only Audits of `V3_CONF_1` Confirmation (`v3_synergy_compact_200m_conf1`) — Claude Opus 5.6 (A & B)

- **Reviewers:** Two separate fresh Claude Opus 5.6 (`claudeAgent`, `effort: "high"`) read-only reviewers running in parallel
- **Audited Commit:** `cedbd69f72a02342abdf8623c537cd0a1ceb0537` (branch `v3-synergy-compact`)
- **Date:** 28 Dec 2026
- **Reconciliation Status:** Every §10 number, paired/Welch CI, SHA-256 hash, `ao_check`, deal parity check, and in-memory `panel_valid` check reproduced identically in both audits; all text/staleness/wording findings and the `launch_log.tsv` row were reconciled in `prereg.md`, `readout.md`, and `launch_log.tsv`.

---

## Independent Audit A (Claude Opus 5.6)

# Independent Audit A: `v3_synergy_compact_200m_conf1` at `cedbd69f`

**Every §10 and Takeaway `V3_CONF_1` number reproduces from raw `results.json.gz`, and model integrity is sound.** The verdict is `RECONCILE NEEDED` only because some text in the prereg and readout is wrong or stale. No rerun or numeric change is needed.

## 1. Panel recompute
All values match §10.

| Metric | s1 | s2 | s3 | Pooled |
|---|---|---|---|---|
| Wins | 470 | 419 | 447 | 1,336 / 3,000 (44.53%) |
| Wilson 95% CI | 43.92–50.10 | 38.88–44.98 | 41.64–47.80 | 42.76–46.32 |
| Mean blinds | 15.074 | 14.183 | 14.707 | 14.655 |
| Joker moves/g | 2.738 | 2.572 | 3.274 | 2.861 |
| Tarot uses/g | 0.403 | 0.594 | 0.348 | 0.448 |
| Hand moves/g | 0 | 0 | 0 | 0 |
| Best-order share | 78.0% | 77.0% | 73.9% | 76.3% |
| Rescued blinds lost | 34 | 36 | 22 | 92 |
| `lost_blind_extra` | 0.3491 | 0.9621 | **2.6474** | 1.3195* |
| Median shop $, Ante 5 / 8 | 54 / 76 | 46 / 69 | 48 / 70 | 50 / 72 |
| Death uses / reorders | 14 / 6 | 19 / 10 | 5 / 2 | 38 / 18 |
| Joker-move cap hits | 0 | 0 | 1 (deal `1200872`) | 1 |

*Mean of the three copy means; weighted by lost blind it is 1.3269.

- **Copy SD:** 2.55 pp.
- **Deals won:** 676 by any copy, 225 by all three.
- **Boss survival, Antes 1–8:** 98.53, 96.50, 95.20, 92.70, 86.87, 79.20, 64.67, 44.53%.
- **Zero on every copy:** forced exits, truncations, dead ends, masked actions, AO firings, move-family overflows, self-check mismatches and hand-move cap hits.
- **`ent100_200m` s1 `lost_blind_extra`:** 4.980, as stated.

## 2. Comparisons
All values match §10.

| Baseline | Win % (SD) | Δ | Paired 95% CI, p | Welch 95% CI | df | Welch p |
|---|---|---|---|---|---|---|
| `ent100_200m` | 38.10 (1.11) | +6.43 pp | +4.35 to +8.52, 2.09e-9 | +1.02 to +11.85 | 2.73 | 0.0332 |
| `arm_t_200m` | 37.97 (0.91) | +6.57 pp | +4.49 to +8.64, 8.19e-10 | +0.97 to +12.17 | 2.50 | 0.0351 |
| `fork50m_200m` | 38.17 (1.82) | +6.37 pp | +4.37 to +8.37, 6.01e-10 | +1.12 to +11.61 | 3.62 | 0.0289 |

**Deal parity passes.**
- There are 0 Ante 1 skip-tag mismatches, over 635–667 shared deals per baseline.
- Ante 1 bosses match on 999 of 1,000 deals.
- The exception is deal `1200896`. Compact s1 and s3 skipped for a Boss Tag, which rerolls the boss. Compact s2, on the same build, matches all nine baseline copies, so this is an agent action and not a build difference.

These three are the only archived `V3_CONF_1` baselines I found, so "every archived baseline" holds.

## 3. Integrity

| Check | Result |
|---|---|
| Compact models: pin = disk = ledger | Pass, 3/3 |
| Baseline models: pin = archived file | Pass, 9/9 |
| Native module `e1001479…` and manifests | Pass |
| Finalized panel hashes | Pass |
| `ao_check`, compact and all three baselines | Pass |
| `.VALID` regenerated without writing | Identical |
| `V3_CONF_2` | No panel, pin or evaluation-log evidence of use |

## 4. Discrepancies to fix

1. **The amendment overstates what `.VALID` certifies.** `prereg.md` lists `panel_valid` among the certified gates. The gate skips it for `V3_CONF_1`, and it was not run for `150M` either, so only `200m_dev.VALID` records it. The readout does not disclose this. I ran `panel_valid` in memory with its block set to `V3_CONF_1`, and it found **no problems**.
2. **`readout.md:174` (§8) is false.** It says `V3_CONF_1` and `V3_CONF_2` are both "Strictly untouched". Only `V3_CONF_2` is.
3. **`readout.md:35` (§1) is stale.** It says "integrity-only, pending owner decision", but the amendment is now recorded as owner-approved.
4. **`readout.md:189` (§9 item 1) and `readout.md:14` are stale.** Both still treat the `V3_CONF_1` confirmation as future work.

## 5. Recommended wording (non-blocking)

- **§10 overstates certainty across training seeds.** "Establishes the advantage across training seeds" rests on the same three trained copies as `V3_DEV`. `V3_CONF_1` adds new deals, not new seeds. The three Welch p-values are also uncorrected; a Holm correction puts each at about 0.087. "Nominally significant at n = 3 copies" would be accurate.
- **H3 phrasing:** "FAIL on `3/3` `lost_blind_extra`" can read as three failing copies. Only s3 fails the all-copies bar.
- **Launch log:** `launch_log.tsv` has no power and disk row for the `V3_CONF_1` evaluation, which `AGENTS.md` asks for.

**Verdict: `RECONCILE NEEDED`** (text only: items 1–4 above)

---

## Independent Audit B (Claude Opus 5.6)

# Audit B: `v3_synergy_compact_200m_conf1` at `cedbd69f`

**Every §10 number reproduces from the raw games, and the panel is sound.** The text needs five corrections: three stale statements, one overstated claim and one undisclosed gap in the gate. No rerun is needed.

**Independence:** I computed my numbers before seeing any sibling output. While checking the owner's approval in the parent thread, I then saw the first part of Audit A's report. The findings below rest on my own checks.

## 1. Numbers recomputed from `results.json.gz`

| Metric | s1 | s2 | s3 | Pooled |
|---|---|---|---|---|
| Wins | 470 | 419 | 447 | 1,336 / 3,000 = 44.53% |
| Wilson 95% CI | 43.92–50.10 | 38.88–44.98 | 41.64–47.80 | 42.76–46.32 |
| Mean blinds | 15.074 | 14.183 | 14.707 | 14.655 |
| Joker moves / tarot uses / hand moves per game | 2.738 / 0.403 / 0 | 2.572 / 0.594 / 0 | 3.274 / 0.348 / 0 | 2.861 / 0.448 / 0 |
| Best-order share | 78.0% | 77.0% | 73.9% | 76.3% |
| Rescued blinds lost | 34 | 36 | 22 | 92 |
| `lost_blind_extra` | 0.3491 | 0.9621 | **2.6474** | 1.3195 (mean of copies) |
| Median shop $, Ante 5 / 8 | 54 / 76 | 46 / 69 | 48 / 70 | 50 / 72 |
| Death uses / reorders | 14 / 6 | 19 / 10 | 5 / 2 | 38 / 18 |
| Joker-move cap hits | 0 | 0 | 1 (deal `1200872`, won) | 1 |

- **Also matching:** copy SD 2.55 pp, 676 deals won by any copy, 225 won by all three, the boss survival curve, and `ent100_200m` s1 at 4.980.
- **Zero on all copies:** forced exits, truncations, dead ends, masked actions, AO firings, move-family overflows and self-check mismatches.

| Baseline | Win % (SD) | Δ | Paired 95% CI, p | Welch 95% CI | df | Welch p |
|---|---|---|---|---|---|---|
| `ent100_200m` | 38.10 (1.11) | +6.43 | +4.35 to +8.52, 2.09e-9 | +1.02 to +11.85 | 2.73 | 0.0332 |
| `arm_t_200m` | 37.97 (0.91) | +6.57 | +4.49 to +8.64, 8.19e-10 | +0.97 to +12.17 | 2.50 | 0.0351 |
| `fork50m_200m` | 38.17 (1.82) | +6.37 | +4.37 to +8.37, 6.01e-10 | +1.12 to +11.61 | 3.62 | 0.0289 |

## 2. Integrity and provenance

- **`.VALID`:** rerunning the gate without writing gave output identical to the file, including `ao_check` PASS.
- **Hashes:** the three models match on pin, disk and ledger. The module, scoring code and all finalized `.gz` files also match.
- **Approval:** the owner agreed to both the amendment and the `V3_CONF_1` scoring at 18:56:39Z, 15 seconds before the panel was pinned. The amendment was saved at 00:27:11 local time, before results landed at 00:31:32.
- **Precision:** the recorded evaluation command does set `BALATRO_AMX_FAST_SILU=0`.
- **`V3_CONF_2`:** I found no evaluation pin, panel or evaluation log that uses it.
- **Gate script diff:** only the block selection and the `panel_valid` condition changed. No threshold changed.

## 3. Discrepancies to reconcile

1. **`readout.md:174` is false.** It still says `V3_CONF_1` and `V3_CONF_2` are "Strictly untouched". Only `V3_CONF_2` is.
2. **`readout.md:35` is stale.** It says `.VALID` is "pending owner decision", which contradicts line 20 and the amendment.
3. **`readout.md:14`, `189` and `190` are stale.** They treat the `V3_CONF_1` check as future work.
4. **`readout.md:220` overstates the training-seed evidence.** `V3_CONF_1` supplies new deals, not new training seeds (same 3 trained copies; Holm-adjusted Welch `p ~ 0.087`; combined `V3_DEV + V3_CONF_1` Welch `p = 0.044`, `0.061`, `0.031`).
5. **`panel_valid` was not run on this panel, and the readout doesn't say so.** `prereg.md:72` lists it among the gates `.VALID` certifies, but `check_panel_and_probe.py:80` skips it outside `V3_DEV`. I ran its checks in memory with the block set to `V3_CONF_1`, and it reported **no problems**.

## 4. Optional notes

- The panel ran on **battery power** (71%), and `launch_log.tsv` has no row for it.
- The baselines ran on different engine builds (`8226a973`, `8aee29e9`) from this panel (`e1001479`). The Ante 1 boss matched on 999 of 1,000 deals for each baseline, so pairing looks sound.
- `prereg.md` set no `V3_CONF_1` test or pass bar, and `fork50m_200m` is not among its listed baselines. §10 should call these comparisons descriptive.

**Verdict: `RECONCILE NEEDED`** (text only, items 1–5; all §10 numbers and the panel's integrity pass)
