# Post-run raw-artifact audit: `v3_synergy_prior` (3 × 200M)

**Verdict: `NEEDS_RECONCILIATION`.** The headline numbers are right: every win rate, sha256 pin, paired Δ, paired 95% CI and Welch 95% CI in the readout reproduces from the raw files within 0.01 pp. What needs correcting is the text around them: verdict labels, one substituted H3 metric, undisclosed anomalies, a few wrong figures, and several overclaims in the root-cause story.

- **Auditor:** Claude Opus 5.6, read-only, 27 Dec 2026. Readout audited at commit `7f9890c7`.
- **Method:** recomputed from `results.json.gz`, TensorBoard event files, manifests, ledgers and model zips. `summary.json` was used only as a cross-check.
- **Extra diagnostics:** I replayed the saved models on `V3_DEV` and on fresh deals (section 4). These are auditor probes, not campaign results.

---

## 1. Must fix in the readout

| # | Readout says | Raw data says | Fix |
| --- | --- | --- | --- |
| 1 | H3 `lost_game_move_steps = 1.28 / 2.18 / 3.00`, "slightly > 2.0" | This is 3 × joker moves per lost game, not the pre-registered `lost_blind_extra`. By the repo's own definition (`gate_hand_moves.py`: end step − entry step − hands − discards, on lost blinds) the values are **0.437 / 0.814 / 0.919** | Report the pre-registered metric; it passes `< 2.0` on 3/3. The "longer surviving lost games" explanation is untested |
| 2 | H1b and H1c "PARTIAL" | The pre-registration requires 3/3 copies for both. H1b has 2/3 (`s1` = 0.263). H1c fails `hand_lse_real < 20` on 3/3 | Label both **FAIL**; keep the detail |
| 3 | H3 "PASS" | The 200M panel criteria pass. The 100M panel had 1 forced exit (deal `1100887`, `s1`). In training, 33–41 logged points per copy exceed the "stays `< 10%`" sub-step limit, and there was 1 dead end | Split it: panel criteria pass at 200M; training criteria not met at every logged point. The pre-registration does not say which reading applies |
| 4 | 100M panel is `.VALID` | The pre-registration required 0 forced exits before writing `.VALID` | Disclose it as a gate exception |
| 5 | 0 dead ends, 0 forced exits (evaluation only) | Training had **1 dead end** (`s3`, step 164,869,382, pack opening, Ante 7) and forced exits in some logged windows on all copies (11 / 18 / 9 points) | Add to "Anomalies disclosed" |
| 6 | `hand_lse_real` "47–50 at 100M" | **45.6 / 43.2 / 46.0** at the 100M checkpoints; the ±1M means are 45.1 / 39.9 / 43.9, with single points up to 46–49 | Correct the range (minor) |
| 7 | Prior gradient "≈ −0.036 whenever `p_jm` tried to exceed 0.50" | `−0.04 × (p − 0.01)` is **−0.0196 at p = 0.50**; it reaches −0.036 only at p ≈ 0.91. It pulls down at every p > 0.01 | Correct the arithmetic |
| 8 | "Normal PPO, where greedy beats sampled by +6–10 pp" | The baselines do not show this. `ent100_200m` is +2.6 pp on `V3_DEV` and −0.6 pp on fresh deals | Remove |
| 9 | 142 fewer lost-after-rescue blinds account for "nearly the entire ~5.8 pp gap" | Weighted by the chance of winning after beating that blind, the excess is worth about **2.5 pp** against `ent100` and **2.1 pp** against `arm_t` | "Roughly 40% of the gap" |
| 10 | `--slot-center` unlocked "24%–40%" held-Tarot probability (`s1`, `s2`) | 0.240 and 0.248 are single last points; no copy's final value is near 40%. The last-10M **median is about 1e-30** (means 0.04 and 0.10). Greedy held uses are 0.002 and 0.021 per game | Remove the claim |

**Smaller corrections**

- "3.0–3.4 sampled joker moves/g … through 200M": those are final 200-episode windows. At the 100M and 150M checkpoints the range is 2.2–4.3; the last-10M means are 3.64 / 3.92 / 3.75.
- Sub-step share "6.1%–7.0%" is the last point. The last-10M means are 7.5–8.1%. About 1.5% of logged points exceed 10% (peak 14.0%), though no 5M-step mean exceeds 8.8%.
- `p_hand_move` dipped below 5e-4 on all copies early on (last at 16.5M / 51.6M / 29.4M), so "non-starved through 200M" is true only after that.
- Pooled skips per game is 5.345, printed as 5.34 (rounds to 5.35).
- "Copy win rate tracks greedy JM/g monotonically" rests on 3 points and fails at 100M: `s2` has more moves than `s3` (0.745 vs 0.652) but a lower win rate (24.9% vs 26.5%).

---

## 2. Provenance and purity

| Check | Result |
| --- | --- |
| `git_commit` = `e2751e75…`, `scripts_dirty` = false, `native_dirty` = false | PASS, 3/3; job copy HEAD matches and is clean |
| Manifests identical apart from seed and run name | PASS |
| `_native.abi3.so` = `e1001479…` in 3 manifests, 3 panels and the file on disk | PASS |
| `metal_na` true, `metal_fast_silu` false, `amx_fast_silu` false (training) | PASS, 3/3 |
| Exact SiLU at evaluation time | Not pinned in `v3_eval.json`. Indirect support: my exact-SiLU replay of the 200M `s3` panel matched all 1,000 panel outcomes |
| Model sha256: file = `artifacts.jsonl` = panel pin, at 100M, 150M and 200M | PASS, 9/9 |
| `finalized.json` sha256 values (compressed and decompressed) | PASS on all 6 panels |
| Deals exactly 1100000–1100999, each once per copy | PASS on all 6 panels |
| AO firings, truncations, dead ends, masked actions, move-reference overflows, self-check mismatches | 0 on all three campaign panels (`hand_ref_overflow` is null, i.e. not recorded) |
| `V3_CONF_1` and `V3_CONF_2` untouched | PASS: 126 `v3_eval.json` files scanned; this run appears only in `V3_DEV` panels and one `V3_SMOKE` smoke |
| Both `launch_log.tsv` copies | Identical |
| Wall clock | 159.2 / 159.0 / 158.8 min; consistent with 2h 39m |

**Two record-keeping gaps**

- The three `.VALID` markers are empty, and no `ao_check`, `panel_valid` or `finalize` output was kept. I re-derived the checks listed above, but the original gate results cannot be confirmed. The baselines' 200M markers carry result lines.
- **200 checkpoints per copy** are on disk despite `--keep-ckpt 2`. `runs/` is 17 GB against the pre-registered ~1.5 GB. Any removal is the owner's decision.

---

## 3. Numeric reconciliation

### Panels (recomputed)

| Panel | Win % (per copy) | Pooled | SD | Blinds | JM/g | Tarot/g | HM/g | Best order | Lost after rescue | Forced exits |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 100M | 21.2 / 24.9 / 26.5 | 24.20 | 2.72 | 13.83 | 0.601 | 0.333 | 0.000 | 66.8% | 216 | 1 (`1100887`) |
| 150M | 33.0 / 28.4 / 31.1 | 30.83 | 2.31 | 14.28 | 0.956 | 0.489 | 0.002 | 68.1% | 208 | 0 |
| 200M | 32.0 / 32.8 / 37.4 | 34.07 | 2.91 | 14.48 | 0.680 | 0.329 | 0.000 | 65.7% | 237 | 0 |

All match the readout, as do the 200M per-copy table (apart from the lost-game column, item 1), the Death counts, the survival curve and the final TensorBoard table.

### Comparisons (1,000 paired deals)

| Baseline | Δ | Paired 95% CI | Paired p | Welch 95% CI | df | Welch p | Match |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `v3_synergy_stack` | +2.03 | [+0.14, +3.93] | 0.0358 | [−7.21, +11.27] | 3.42 | 0.554 | Yes |
| `arm_t_200m` | −5.70 | [−7.65, −3.75] | 1.08e-8 | [−12.31, +0.91] | 2.32 | 0.068 | Yes |
| `ent100_200m` | −5.83 | [−7.76, −3.90] | 3.18e-9 | [−12.13, +0.46] | 3.95 | 0.062 | Yes |

The paired p-values use the normal approximation. The t version gives 0.0360 for the first row, which changes nothing.

### Hypothesis verdicts

| Gate | Readout | Audit |
| --- | --- | --- |
| H1a | FAIL | FAIL (0.387 / 0.728 / 0.924) |
| H1b | PARTIAL | **FAIL** (2/3 copies) |
| H1c | PARTIAL | **FAIL** (move probabilities pass at 200M; `hand_lse_real` fails 3/3) |
| H2a | PASS | PASS as pre-registered, with the caveat below |
| H2b | FAIL | FAIL |
| H3 | PASS | Panel criteria **PASS at 200M**; 100M had 1 forced exit; training criteria not met at every logged point |

**H2a caveat:** the paired test treats the six trained copies as fixed. Across copies the gain is not established (Welch p = 0.55), and the best stack copy (36.8%, zero joker moves) beats two of the three prior copies. Best-order share (65.7% in both) and lost-after-rescue blinds (237 vs 243) barely moved, so nothing here shows the +2.03 pp came from better joker ordering.

---

## 4. Is the root-cause claim supported?

**Partly.** The suppression of confident moves is real and costs wins. The data do not show that the prior alone caused it, or that it explains the whole gap.

**Probe method.** I loaded each `final.zip`, played it with exact SiLU and recorded the joker-move entry probability at each top-level decision where that move was legal. The probe reproduced the recorded panels exactly for the two copies I checked (`prior s3`, `ent100 s1`: 0 mismatches in 1,000 deals each). Fresh deals are 2,048 per copy with the prefix `AUDITOPUS`. No `V3_CONF` deal was played.

### Supported: confident moves are almost absent

Decisions per game by joker-move probability (greedy play, fresh deals, 3 copies pooled):

| Recipe | 0.25–0.50 | 0.50–0.75 | 0.75–0.90 | ≥ 0.90 |
| --- | --- | --- | --- | --- |
| `v3_synergy_prior` | 2.27 | 0.40 | 0.09 | **0.01** |
| `ent100_200m` | 0.38 | 0.37 | 0.35 | **4.73** |
| `arm_t_200m` | 0.62 | 0.56 | 0.51 | **4.66** |

### Supported: greedy decoding loses wins, and the loss is in the joker-move choice

| `V3_DEV` play mode | Prior win % | Δ vs greedy (± SE) |
| --- | --- | --- |
| Greedy | 34.07 | n/a |
| Every action sampled | 36.33 | +2.27 ± 0.84 |
| Greedy, with only the joker-move entry sampled | 36.40 | **+2.33 ± 0.73** |

On fresh deals the same effect is smaller: sampled play beats greedy by 1.20 ± 0.59 pp, and it is uneven across copies (+3.1 / −0.3 / +0.8). On `V3_DEV`, sampling the move entry gains 2.9 / 4.3 / −0.2 pp. A fair summary is about 1–2 pp, not the same in every copy.

This is better evidence than the readout's. Its 35.0% is one 200-episode window per copy (SE about 3.4 pp each, 1.9 pp pooled), too noisy to separate from 34.07%. The `s3` "40.5% vs 37.4%" is mostly window noise: that copy's last-10M mean is 38.1%. The three-copy last-10M mean is 36.7%.

### Not supported as written

1. **"Exact mathematical mechanism."** The prior's pull fits the pattern: ignoring the entropy term, holding p = 0.90 needs a normalized advantage of about 0.40, against 0.08 at p = 0.50. But no run isolates it. `ent100` and `arm_t` also differ in move anchoring, slot centering, sub-step gamma (0.997 vs 1.0) and hand moves. Call it the leading hypothesis.
2. **"Suppressed greedy p > 0.50" as the threshold.** Greedy takes the move when it beats the best single other action. 26% of this run's greedy moves happen below 0.50.
3. **3.0–3.4 sampled JM/g as evidence of confident moves being blocked.** 76% of sampled moves are taken at p < 0.25 and only 9% at p ≥ 0.50. These low-probability moves still help on balance, because sampling them wins more games than greedy play does.
4. **The brake explaining every phase.** In blind selection the final joker-move probability (0.007–0.009) is below the 0.010 target, so there the prior pushes up on average.
5. **The prior as a hard cap.** `move_prior_kl` rose from about 0.006 at 20M to 0.017–0.020 at the end, and the mean first-move probability reached 0.034–0.036 against the 0.010 target. The policy was still moving away from the prior, so it acted as a drag. `s1` also went from 0.41 to 1.54 to 0.39 greedy moves/g (100M, 150M, 200M) under the same constant prior.
6. **The full 5.8 pp.** On `V3_DEV` the gap to `ent100` splits as follows:

| Part of the `V3_DEV` gap to `ent100` | pp |
| --- | --- |
| Gap when both recipes sample every action | −0.97 ± 0.98 |
| This run loses by playing greedily | −2.27 ± 0.84 |
| `ent100` gains by playing greedily | −2.60 ± 0.80 |
| Total | −5.83 |

The last part did not repeat on fresh deals, where `ent100` was 0.60 ± 0.58 pp worse when greedy. So a large share of the gap is the baseline's greedy bonus on `V3_DEV`, not a loss in this run.

### Flag for the owner: the gap may be smaller off `V3_DEV`

| Greedy gap | `V3_DEV` (1,000 deals) | Fresh deals (2,048) |
| --- | --- | --- |
| Prior − `ent100` | −5.83 ± 0.99 | −1.63 ± 0.69 |
| Prior − `arm_t` | −5.70 ± 1.00 | −2.57 ± 0.71 |

The two estimates differ by about 3.5 and 2.6 standard errors. One possible cause is that the records were picked for scoring well on `V3_DEV`; the archived `V3_CONF_1` scores of both records are also lower (`ent100` 38.10% vs 39.90%, `arm_t` 37.97% vs 39.77%). I have not established the cause. The pre-registered `V3_DEV` result stands, and H2b still fails.

---

## 5. Suggested replacement for the root-cause paragraph

> Greedy play almost never makes a confident joker move: 0.01 decisions per game at p ≥ 0.90, against about 4.7 in `ent100_200m` and `arm_t_200m`. Sampling only the joker-move choice recovers 2.3 ± 0.7 pp on `V3_DEV` (sampling every action recovers 1.2 ± 0.6 pp on fresh deals), so this costs wins but explains less than half of the 5.8 pp gap. The constant two-sided prior is the leading suspect because its pull grows with p. No ablation isolates it from the other recipe changes.

A one-sided or annealed prior is a reasonable next test. Changing only that setting from this recipe would test the claim directly.
