# Claude Opus 5.6 Post-Run Raw-Artifact Audit — `v3_hand_moves_fork100m`

- **Date:** 27 Dec 2026
- **Reviewer:** Claude Opus 5.6 (`claudeAgent`, `claude-opus-5-6`, `effort: "high"`, strictly read-only, <= 2 cores; used per owner Astra-quota guidance)
- **Audited commit:** `16930177` (draft `notes/decisions/v3/hand_moves_fork100m/readout.md`)
- **Job directory:** `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_hand_moves_fork100m`
- **Verdict on `16930177`:** **`REVISE`** (artifacts sound; every win rate, delta, and gate result reproduced from raw; text required R1–R8 and M1–M9 fixes — all reconciled in the follow-up commit on `v3-hand-moves-fork100m` after independent verification of every number).

---

## Verbatim Audit Report

**Verdict: `REVISE`.** The artifacts are sound, and every win rate, delta and gate result reproduces from raw. The fixes are to the text: one unsupported causal claim, two wrong telemetry statements, one omitted preregistered comparison and several missing caveats. No rerun is needed.

I wrote no files. The gate was re-run with its output held in memory, and I ran no games.

### 1. Verification summary

| Item | Result | Evidence |
|---|---|---|
| 20 eval `.gz` files vs `finalized.json` | PASS | 20/20 on compressed and decompressed SHA-256 and byte counts |
| `.VALID`, `ao_check`, `panel_valid` | PASS | Both panels, all return codes 0 |
| `v3_eval.json` pins | PASS | `fast_amx=true`, module `0ddf0796…`, `V3_DEV`; all 6 model and manifest SHAs match |
| Holdouts | PASS | No `V3_CONF_1`/`V3_CONF_2` eval in this job; the only other eval is `V3_SMOKE` (3 deals from 1400000) |
| Parents | PASS | All 6 SHAs match `prereg.md`, the manifests and the archive; `100M_dev` scored these same three zips |
| Gate re-run | PASS | rc 2, output byte-identical to `gate_hm_fork100m.json` |
| Win rates, Wilson CIs, copy mean ± SD, blinds, dead/mask/trunc | PASS | All three milestones |
| Paired and twin deltas, SEs, CIs | PASS | Reproduce with SE clustered by deal |
| JM/HM, caps, undos, order changes, score-improved | PASS | Every cell |
| Rerolls, skips, best order, boss clears, loss counts, strict shop sales | PASS | Every cell |
| Eval `Sells/g` | DISCREPANCY | Undercounts slightly (M1) |
| Lost-blind extra steps | PASS | Includes the cap-hit split, won vs lost, and seed `1100428` |
| `p_hand_move` table, troughs, `s3` reactivation and peak, last-5 shares, H@150M | PASS | 4,149 blocks; every cell matches |
| `approx_kl` / `clip_fraction` ranges | **FAIL** | R2 |
| "`1e−5` floor" | **FAIL** | R3 |
| Preregistered comparisons complete | **FAIL** | R4: `fork50m_200m` missing |
| Wall times, steps/s, RSS, checkpoints, `dead_ends.jsonl` absent, no guard stop | PASS | |
| Disk | PASS, one label wrong | M2 |
| Post-run battery reading (`80%`) | NOT VERIFIABLE | Not in any artifact I was given |

**Edge cases in `lost_blind_extra_steps`:** I found none that matter.
- Lost blinds equal lost games on every copy, and no value is negative.
- `s3` has exactly 0 extra steps in every game without a completed `MoveCard` (413 games at 200M, 477 at 150M). It averages about 3.05 in-blind extra steps per move.
- So `s3`'s extra steps do come from `MoveCard`.

### 2. Required fixes

**R1. Finding A states an untested cause as fact (lines 78–90, 121, 124).**
- **Not isolated:** no arm resets Adam alone. Compared with its twins, the fork also adds the `MoveCard` head and anchor (about 1.8% initial sampling), expanded trunk inputs, fresh deals, and new native, `v3_policy` and `v3_train` builds.
- **`s1` failed again much later:** its lowest training win rate is **1.0% at 58.3M**, not the 2.5% shown at 4.29M (a value it also hit at 10.0M). Its mean KL rose from 0.031 (0–2M) to 0.063–0.067 (30–40M and 50–60M). With standard Adam settings, the moments refill in roughly 0.4M steps, so zeroed moments alone don't directly explain this.
- **Evidence in favour:** all three copies fell within about 1M steps while their twins stayed flat. `fork50m`, which kept its Adam state, reached 38.33%, though it forked at 50M with no new head.
- **Fix:**
  - Call it the leading hypothesis and list the confounds.
  - Add `s1`'s 58.3M minimum.
  - Replace "clean, distinct empirical findings" and "Never apply…" with a precaution.
  - Change "Permanent collapse" to "did not recover within 100M steps".

**R2. The KL and clip ranges are wrong (line 82).** Over 0–5M the readout gives KL `0.03–0.065` and clip `0.06–0.08`. The raw blocks show:

| Copy | KL range (mean) | Clip range (mean) |
|---|---|---|
| `s1` | 0.0207–0.0819 (0.034) | 0.053–0.080 (0.065) |
| `s2` | 0.0149–0.0572 (0.029) | 0.052–0.077 (0.063) |
| `s3` | 0.0155–0.0577 (0.026) | 0.048–0.075 (0.059) |

The twins over the same span average about 0.017–0.022 KL and 0.054–0.056 clip. The rise is real but modest, about 1.3–1.7× on KL. Add the twin baseline.

**R3. "Never underflowed (`1e−5` floor)" is wrong (line 108).**
- `s2` reached **3.62e−6** and had 447 blocks below 1e−5. `s3` reached 8.84e−6. The readout's own table shows 3.94e−6.
- `s1` logged exactly `1.01e−05` in 681 of its 758 blocks after 43M, so its head looks frozen.
- **Fix:** say it stayed above about 3.6e−6 and avoided FP32 underflow, but the head was effectively inactive on 2 of 3 copies.
- **Lines 92 and 115:** limit "activated" and "enabled `MoveCard` learning" to **1 of 3 copies**. `s3` also fell to about 1e−5 before reactivating at 42.8M.

**R4. A preregistered comparison is missing (after line 29).** `prereg.md` §4 names `fork50m_200m`. Add this row: `38.33%` (`1150/3000`), delta **−11.67 pp**, SE `1.01`, CI `[−13.65, −9.68]`.

**R5. The pooled CIs need a scope note (lines 17–30).**
- They cover deal sampling only and are conditional on these three copies.
- Across copies, the delta vs `ent100_200m` is −13.23 pp, SD 14.31, with a t-based 95% CI of about ±35.6 pp.
- "+1.23 vs parent" averages −12.60, +8.80 and +7.50, so it should not be read as "no change".

**R6. The G1 pass is inside noise (line 70).**
- `s3`'s 14.425 has SE **0.99** (668 blinds), so its 95% CI is about [12.5, 16.4] and spans the 15.0 ceiling.
- 89 of `s3`'s 1,480 training blocks exceeded 25% combined share, with a maximum of 34.5% at 84.9M. The gate reads only the last five.

**R7. "Doomed-blind stalling" and its mechanism are inferences (lines 92, 110–115, 125).**
- **Supported:** `s3` moves cards far more in lost games. This holds per hand played too (0.174 vs 0.043, about 4×).
- **Not shown:** that the blinds were already lost when the stalling happened. Of the 176 lost blinds with at least 15 extra steps, **112 ended at 50% or more of the target**.
- **Untested:** the `γ = 0.997` explanation is plausible, since v3 has a −1 loss reward and no step cost, but nothing tests it. The same goes for "receding as `LR` decayed" (line 114).
- **Missing context:** stalling came before active `MoveCard` use. `ent100_200m` `s1` was at 4.72, and Entry 91 `s2` was at 5.69 with only 36 hand moves.

**R8. `score_improved_plays` is misdescribed (line 111).** The code compares the best total on the scored menu with its value at the start of the decision. It does not score the hand actually played. Write "raised the best available menu score" instead of "improved hand score".

### Minor fixes

| # | Line | Fix |
|---|---|---|
| M1 | 46–49, 86 | Eval sells come from event streams that miss 46 sells. The full action counts are `3.07 / 4.17 / 4.12`, pooled `3.79` (not `3.04 / 4.17 / 4.11`, `3.77`). Line 86's "shop sales `3.04`" is `3.03` for shop only. |
| M2 | 138 | `8.55 GiB` is all of `runs/` and `logs/`. The set the guard monitors is `8.48 GiB`. |
| M3 | 82 | "Preserved" step-0 outputs should be "closely matched"; `design.md` reports L1 `0.0012` and a value difference of `0.035`. |
| M4 | 113 | For seed `1100428`, 65 moves and 4 cap hits are whole-game totals. The 192 extra steps are for that blind. |
| M5 | 71 | `sells/g 3.15–4.21` is a training last-5 figure and not a G2 criterion. |
| M6 | 69 | G0 as coded checks only the 200M `.VALID`. The 150M marker exists but isn't gated. |
| M7 | 23–30 | Note that the baselines were scored on other native builds (`8226a973`, `8aee29e9`, `e24633d4`), all from the same jackdaw source commit `8eb474ef`. |
| M8 | 19 | The parent's blank cells are available: `13.392` blinds, `6.719` JM/g. |
| M9 | 139 | Cite a source for the post-run `80%` reading or drop it. |

---

## Reconciliation Status

All **R1–R8** and **M1–M9** findings were independently verified against raw artifacts and incorporated into [readout.md](../v3/hand_moves_fork100m/readout.md).
