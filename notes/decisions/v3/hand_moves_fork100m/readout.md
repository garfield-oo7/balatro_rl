# Readout — `v3_hand_moves_fork100m` (Option H1: Warm-Start Anchored `--hand-moves` from `ent100_200m` `100M`)

- **Date:** 27 Dec 2026 (`04:25:23–06:15:02 SGT` / `01:55:23–03:45:02 IST`)
- **Merged `main` commit:** `4c53b1e3` (second parent `4e06a8da`; pre-launch GPT-6.3-Astra **`APPROVE`** on `21284ed1` after resolving 3 Round-1 blockers from `3362f1c7`)
- **Isolated native extension:** `_native.abi3.so` SHA-256 `0ddf0796d20eee0b4e4a129780560deac47f3eccfb523801d82b358641bbd2e0` (`jackdaw 8eb474efd23f21eb12bc4f68648512a808fdfdcd`)
- **Job folder:** `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_hand_moves_fork100m`
- **Gate verdict:** **`PASS_HEALTHY`** (`gate_hm_fork100m.py` exit `2`; `G0=true`, `G1=true`, `G2=true`, `G3_new_record=false`)
- **Raw-artifact audit:** Reconciled against fresh read-only Claude Opus 5.6 raw-artifact audit ([v3_hand_moves_fork100m_readout_opus_review.md](../../advisor/v3_hand_moves_fork100m_readout_opus_review.md); per owner Astra-quota guidance) across all `6,000` evaluation games (`20` gzipped files verified on compressed & decompressed SHA-256 and byte counts) and `4,149` training log blocks.
- **Holdouts:** **`V3_CONF_1` and `V3_CONF_2` remain strictly untouched.** `ent100_200m` (`39.90%` `V3_DEV` / `38.10%` `V3_CONF_1`) remains the standing record.

---

## 1. Headline `V3_DEV` Results (`3 × 1,000 = 3,000` Deals per Milestone)

Parent baseline (`ent100_200m` `100M` checkpoints, before fork) shown for reference alongside the `50M` additional (`150M` cum.) and `100M` additional (`200M` cum.) milestones:

| Milestone | `s1` WR | `s2` WR | `s3` WR | Pooled WR (`wins/3000`) | Copy Mean ± SD | Wilson 95% CI | Mean Blinds | `JM/g` (pooled) | `HM/g` (pooled) | Dead / Mask / Trunc |
|---|---|---|---|---|---|---|---|---|---|---|
| `100M` parent (`ent100_200m`) | `24.70%` | `25.90%` | `25.70%` | `25.43%` (`763/3000`) | `25.43% ± 0.64%` | `[23.91%, 27.02%]` | `13.392` | `6.719` | `—` (off) | `0 / 0 / 0` |
| `150M` cum. (`+50M`) | `11.10%` | `29.80%` | `29.50%` | `23.47%` (`704/3000`) | `23.47% ± 10.71%` | `[21.98%, 25.02%]` | `14.278` | `5.615` | `2.822` | `0 / 0 / 0` |
| **`200M` cum. (final, `+100M`)** | **`12.10%`** | **`34.70%`** | **`33.20%`** | **`26.67%` (`800/3000`)** | **`26.67% ± 12.64%`** | **`[25.11%, 28.28%]`** | **`14.227`** | **`4.961`** | **`1.436`** | **`0 / 0 / 0`** |

### Paired Comparisons on `V3_DEV` (`1,000` Shared Game Seeds `1100000–1100999`)

| Baseline | Baseline `V3_DEV` WR | `v3_hm_fork100m` (`200M`) WR | Paired Delta (pp) | SE (pp) | 95% CI (pp) |
|---|---|---|---|---|---|
| `ent100_200m` (`200M`, standing record) | `39.90%` (`1197/3000`) | `26.67%` (`800/3000`) | **`−13.23`** | `0.97` | `[−15.14, −11.33]` |
| `arm_t_200m` (`200M`, two-step Tarot) | `39.77%` (`1193/3000`) | `26.67%` (`800/3000`) | **`−13.10`** | `0.97` | `[−15.00, −11.20]` |
| `fork50m_200m` (`200M`, preregistered fork ref.) | `38.33%` (`1150/3000`) | `26.67%` (`800/3000`) | **`−11.67`** | `1.01` | `[−13.65, −9.68]` |
| `v3_hand_moves` (`200M`, from-scratch Entry 91) | `36.57%` (`1097/3000`) | `26.67%` (`800/3000`) | **`−9.90`** | `0.96` | `[−11.79, −8.01]` |
| `ent100_200m` (`100M` parent) | `25.43%` (`763/3000`) | `26.67%` (`800/3000`) | `+1.23` | `0.97` | `[−0.66, +3.13]` |

*Scope & build notes:*
- The pooled SEs and 95% CIs above capture **deal-sampling variance only**, conditional on these three training copies. Across the three copies, the delta vs `ent100_200m` is `−13.23 pp` with sample SD `14.31 pp` (t-based 95% CI `≈ ±35.6 pp`), and the `+1.23 pp` pooled delta vs the `100M` parent averages divergent copy outcomes (`−12.60`, `+8.80`, `+7.50 pp`) rather than "no change".
- The archived baseline panels were scored on earlier native extension builds (`8226a973`, `8aee29e9`, `e24633d4`), all compiled from the same `jackdaw` source commit (`8eb474ef`).

### Twin-Paired Comparison vs Uninterrupted `ent100_200m` Twins (`1,000` Shared Deals per Copy)

| Copy | Parent `100M` WR | `v3_hm_fork100m` `150M` WR | `v3_hm_fork100m` `200M` WR | Uninterrupted `ent100_200m` `200M` WR | Delta vs Parent `100M` (pp, 95% CI) | Delta vs `ent100_200m` `200M` Twin (pp, 95% CI) |
|---|---|---|---|---|---|---|
| `s1` | `24.70%` | `11.10%` | `12.10%` | `41.50%` | **`−12.60`** (`[−15.54, −9.66]`) | **`−29.40`** (`[−32.66, −26.14]`) |
| `s2` | `25.90%` | `29.80%` | `34.70%` | `36.90%` | **`+8.80`** (`[+5.45, +12.15]`) | `−2.20` (`[−5.48, +1.08]`) |
| `s3` | `25.70%` | `29.50%` | `33.20%` | `41.30%` | **`+7.50`** (`[+4.37, +10.63]`) | **`−8.10`** (`[−11.40, −4.80]`) |

---

## 2. Per-Copy `200M` Safety, Economy & Move Telemetry (`V3_DEV` + Final Training Logs)

| Copy | `V3_DEV` WR | Blinds | `Sells/g` (eval actions / train last-5) | `Rerolls/g` | `Skips/g` | `JMove/g` (caps) | `HMove/g` (moves / games / caps) | `Lost-Blind Extra` | `Train Last-5 Comb. Share` | `Train H @ 150M` |
|---|---|---|---|---|---|---|---|---|---|---|
| `s1` | `12.10%` | `13.883` | `3.07` / `3.15` | `8.48` | `1.89` | `3.304` (`0`) | `0.000` (`0` / `0` / `0`) | `0.000` | `10.79%` (`10.78% + 0.01%`) | `0.1027` |
| `s2` | `34.70%` | `14.712` | `4.17` / `4.21` | `11.82` | `5.27` | `4.741` (`1`) | `0.000` (`0` / `0` / `0`) | `0.014` | `9.20%` (`9.19% + 0.01%`) | `0.1083` |
| `s3` | `33.20%` | `14.087` | `4.12` / `4.01` | `10.80` | `5.59` | `6.839` (`5`) | **`4.309`** (`4309` / `587` / `101`) | **`14.425`** | `21.03%` (`11.57% + 9.46%`) | `0.0886` |
| **Pooled / Mean** | **`26.67%`** | **`14.227`** | **`3.79` / `3.79`** | **`10.37`** | **`4.25`** | **`4.961` (`6`)** | **`1.436` (`4309` / `587` / `101`)** | **`4.384`** | **`13.67%`** | **`0.0999`** |

### Preregistered Secondary Metrics (`200M` `V3_DEV`, `3,000` Games)

| Metric | Value (`150M` cum.) | Value (`200M` cum.) |
|---|---|---|
| Best joker order share | `78.03%` (`93,524` searched) | **`77.17%`** (`93,192` searched; `101` blinds lost after rescue) |
| Strict shop sales (`SellJoker` in shop) | `11,358 / 3,000` (`3.786/g`) | **`11,205 / 3,000` (`3.735/g`)** |
| Ante 5 / 6 / 7 / 8 Boss clear rates | `71.97%` / `57.67%` / `40.43%` / `23.47%` | **`75.03%` / `60.90%` / `45.50%` / `26.67%`** |
| Ante 1–8 loss counts | `139, 89, 61, 165, 387, 429, 517, 509` (`2,296`; A6–8 `63.37%`) | **`140, 77, 62, 144, 326, 424, 462, 565`** (`2,200`; **Antes 6–8 share: `65.95%`**, `1,451/2,200`) |
| Training dead ends (`dead_ends.jsonl`) | `0` | **`0`** (`0` eval dead ends across all `6,000` games) |

### Hand-Move & Lost-Blind Milestone Evolution (`V3_DEV`, All Activity from `s3`)

| Milestone | Hand Moves / Games / Caps | Undos | Plays After HMove | Played / Held Order Changes | Menu-Score-Improved Plays (`score_improved_plays`) | Pooled Lost-Blind Extra Steps (`s3` value) |
|---|---|---|---|---|---|---|
| `150M` cum. (`+50M`) | `8,465` / `523` / `661` (`279` games) | `932` | `987` (`s3`) | `666` / `501` (`s3`) | `6` (`s3`, `6` games) | `8.277` (**`s3 = 26.952`** across `705` losses; max `305`) |
| **`200M` cum. (final)** | **`4,309` / `587` / `101`** (`73` games) | **`430`** | **`1,440`** (`s3`) | **`796` / `444`** (`s3`) | **`11`** (`s3`, `11` games) | **`4.384`** (**`s3 = 14.425`** across `668` losses; max `192`) |

- **Gate verdict (`PASS_HEALTHY`):**
  - `G0_complete_valid`: **PASS** (`3/3` `final.zip`, `200M` `.VALID` verified by `G0`, `ao_check=0`, `panel_valid=0`, zero guard stops/alarms). The `150M` milestone `.VALID` also exists with `ao_check=0` / `panel_valid=0`, though `G0` as coded gates only the `200M` marker.
  - `G1_no_fidget_and_lost_blind_ceiling`: **PASS (marginal — inside sampling noise on `s3`)**: final pooled lost-blind extra steps `4.384 < 15.0`, max copy `s3 = 14.425 < 15.0` with **`SE = 0.99`** (`668` lost blinds, 95% CI `≈ [12.5, 16.4]` spanning the `15.0` ceiling, after peaking at `26.952` at `150M`); last-5 combined substep share `9.20%–21.03% < 25%` (note `89` of `s3`'s `1,480` training blocks exceeded `25%`, peaking at `34.5%` at `84.89M`, while `G1` checks only the last `5` blocks); joker cap hits/g `≤ 0.005 < 1.0`, hand cap hits/g `≤ 0.101 < 1.0`.
  - `G2_active_moves_3of3`: **PASS** (`joker_moves/g = 3.30–6.84 >= 1.0` on `3/3` copies; descriptive `active_hand_moves_copies = 1/3` on `s3`). Separately, training last-5 `sells/g` stayed `3.15–4.21` (monitored by `guard.sh`'s `< 1.0` alarm, not a `G2` criterion).
  - `G3_new_record`: **FAIL** (`26.67% <= 39.90%`; `0/3` copies `>= 35.0%`).

---

## 3. Diagnostic Findings & Hypotheses

### Observation A — Early Warm-Start Disruption (`0–5M`) and `s1` Non-Recovery (Fresh-Adam Shock as Leading Hypothesis)

Although `--init-from` closely matched step-0 outputs (`design.md`: policy L1 `0.0012`, value diff `0.035`) and preserved `VecNormalize` `ret_rms` from the `100M` parents, all three copies experienced a sharp early drop in rolling training win rate within the first `1–5M` steps (`approx_kl` modestly elevated `~1.3–1.7×` over the uninterrupted `ent100_200m` twins, which averaged `~0.017–0.022` KL and `~0.054–0.056` clip over `100M–105M`):

| Copy | Parent `100M` `V3_DEV` | Initial Train Win (`~70k`) | `0–5M` KL Range (Mean) | `0–5M` Clip Range (Mean) | Early Trough (`0.2M–20M`) | Overall Train Min | `200M` `V3_DEV` | Outcome |
|---|---|---|---|---|---|---|---|---|
| `s1` | `24.70%` | `24.5%` | `0.0207–0.0819` (`0.034`) | `0.053–0.080` (`0.065`) | `2.5%` at `4.29M` (also `10.0M`) | **`1.0%` at `58.31M`** | `12.10%` | Did not recover within `100M` steps (skips `1.89/g`, shop sales `3.03/g`) |
| `s2` | `25.90%` | `20.5%` | `0.0149–0.0572` (`0.029`) | `0.052–0.077` (`0.063`) | `3.5%` at `2.89M` | `3.5%` at `2.89M` | `34.70%` | Recovered, within `−2.20 pp` (`[−5.48, +1.08]`) of `ent100 s2` |
| `s3` | `25.70%` | `28.0%` | `0.0155–0.0577` (`0.026`) | `0.048–0.075` (`0.059`) | `6.0%` at `4.73M` | `6.0%` at `4.73M` | `33.20%` | Recovered to `33.2%`, trailed `ent100 s3` by `−8.10 pp` |

- **Leading hypothesis (not isolated by this run):** Resetting Adam's first/second moments (`exp_avg`, `exp_avg_sq`) to zero while starting immediately at `lr = 1.65e−4` is the leading explanation for the initial `0–5M` drop: all three copies dropped within `~1M` steps while their uninterrupted twins stayed flat, and `fork50m_200m` (which preserved Adam state when forking at `50M`, albeit without a new head) reached `38.33%`.
- **Confounds & open gap:** No control arm reset Adam alone. Relative to the uninterrupted twins, this fork also introduced the anchored `MoveCard` head (`~1.8%` initial sampling), expanded trunk inputs, fresh deals (`TRAIN10{1,2,3}x`), and updated native/`v3_policy`/`v3_train` builds. Moreover, standard Adam moments refill within `~0.4M` steps, so zeroed moments alone do not directly explain `s1`'s secondary collapse (`1.0%` at `58.31M`, with mean KL rising from `0.031` in `0–2M` to `0.063–0.067` in `30–40M` and `50–60M`).
- **Engineering precaution:** Treat immediate full-`lr` (`1.65e−4`) warm-starts with zeroed Adam moments as risky; prefer carrying over Adam moments, adding a short LR warmup (`2–5M` steps), or training from scratch when adding new heads cleanly.

### Observation B — `--hmove-anchor` Avoided FP32 Underflow and Activated `MoveCard` on `1/3` Copies (`s3`), Accompanied by Heavy Lost-Blind Extra Steps

Nearest logged `diag/p_hand_move` across training (`+0M` to `+100M` additional steps):

| Additional Steps (`Cum.`) | `s1` `p_hand_move` | `s2` `p_hand_move` | `s3` `p_hand_move` | `s3` `hm_moves/g` (train) | `s3` `hm_pam/g` (train) |
|---|---|---|---|---|---|
| `~70k` (`100.1M`) | `1.71e−2` | `1.84e−2` | `1.79e−2` | `0.855` | `0.625` |
| `1M` (`101M`) | `5.48e−3` | `2.26e−3` | `1.92e−3` | `0.100` | `0.055` |
| `5M` (`105M`) | `1.74e−4` | `4.24e−5` | `2.36e−4` | `0.010` | `0.010` |
| `10M` (`110M`) | `2.71e−5` | `1.92e−5` | `3.52e−5` | `0.000` | `0.000` |
| `25M` (`125M`) | `1.47e−5` | `7.42e−6` | `1.36e−5` | `0.000` | `0.000` |
| `45M` (`145M`) | `1.08e−5` | `8.24e−6` | **`9.54e−2`** | **`8.010`** | **`0.905`** |
| `50M` (`150M`) | `1.01e−5` | `3.94e−6` | **`1.61e−1`** | **`7.960`** | **`0.960`** |
| `75M` (`175M`) | `1.01e−5` | `1.15e−5` | **`1.92e−1`** | **`6.610`** | **`2.540`** |
| `100M` (`200M`) | `1.01e−5` | `2.16e−5` | **`9.36e−2`** | **`5.600`** | **`1.540`** |

- **Anchoring avoided FP32 underflow, but `MoveCard` stayed inactive on `2/3` copies:** All three copies started near the intended `~1.8%` (`exp(-4.0)`) and stayed above `3.62e−6` (`s2` minimum `3.62e−6` with `447` blocks `< 1e−5`; `s3` minimum `8.84e−6` before reactivating; `s1` logged exactly `1.01e−5` in `681/758` blocks after `43M`, indicating a frozen head), avoiding Entry 91's `1e−26..1e−31` underflow while leaving `s1` and `s2` with `0` eval hand moves.
- **Activation on `1/3` copies (`s3`):** After falling to `~1e−5`, `s3` spontaneously reactivated at `42.82M` (`142.8M` cum., peaking at `p_hand_move = 0.340` at `61.93M`) and produced the project's **first nonzero eval `score_improved_plays`** (`6` at `150M` and `11` at `200M`, including won seed `1100429` at `200M` and won seed `1100505` at `150M`, vs `0` across `9,000` games in Entry 91). Note that `score_improved_plays` checks whether `MoveCard` **raised the best available menu score** compared to the start of the decision, not the score of the specific hand actually played.
- **Heavy lost-game `MoveCard` concentration and extra steps on `s3`:**
  - At `200M`, only **`11` of `1,440` (`0.76%`)** `plays_after_move` raised the best available menu score (`10` of those `11` games were still losses).
  - `s3` moved cards **`3.57×` more per lost game (`5.662` HM/g across `668` losses vs `1.587` HM/g across `332` wins)** — and `~4×` more per hand played (`0.174` vs `0.043`) — whereas `MoveJoker` was higher in won games (`7.681` vs `6.421` JM/g).
  - On lost blinds, `s3` averaged **`14.425 ± 0.99` extra steps** (`397/668` nonzero, `176 >= 15`, `119 >= 30`, max `192` in the Ante 8 Boss blind of seed `1100428`, which had `200` total steps vs `8` real actions in that blind and `65` hand moves / `4` hand cap hits across the whole game) vs **`0.248` extra steps** on won blinds. On the `68` lost games with hand cap hits, lost-blind extra steps averaged **`69.22`** vs `8.21` on the `600` lost games without cap hits. Every game without a completed `MoveCard` had `0` lost-blind extra steps (`413` games at `200M`, `477` at `150M`), confirming `s3`'s extra steps come from `MoveCard`.
  - At `150M`, this extra-step spike was larger (`lost_blind_extra_steps = 26.952`, `661` hand cap hits, `won_blind_extra_mean = 0.434`, `lost_extra = 70.39` on `250` lost games with cap hits) before receding to `14.425` by `200M` while `plays_after_move` rose (`987 -> 1,440`).
  - **Caveats on interpretation:** First, these logs do not prove the blinds were already hopeless when `MoveCard` stalling began — `112` of the `176` lost blinds with `>= 15` extra steps still reached `>= 50%` of the blind target. Second, lost-blind stalling predated active `MoveCard` (`ent100_200m s1 = 4.72`, Entry 91 `s2 = 5.69` with only `36` hand moves). Third, while discounting a negative terminal return (`v3` has a `−1` loss reward and zero step cost) under `jm_substep_gamma = 0.997` is a plausible mechanism for why `MoveCard` attracts extra steps on hard/losing blinds — and `LR` decay is a plausible correlate of the `150M -> 200M` drop — neither mechanism is directly isolated by this experiment.

---

## 4. Next Steps & Handoff

Per owner direction during tonight's session (`27 Dec 2026`), the next pure-RL campaign — **3-way synergy stack (`--joker-moves` + `--tarot-steps` + `--hand-moves --hmove-anchor`, trained from scratch as a precaution against warm-start disruption, plus raw bottleneck diagnosis)** — has already been sharpened and queued in a dedicated Gemini 4 Neon thread (`v3_synergy_stack`) to start cleanly now that `v3_hand_moves_fork100m` has completed (`0` overlap).
- **`V3_CONF_1` and `V3_CONF_2` remain untouched**; `ent100_200m` (`39.90%` `V3_DEV` / `38.10%` `V3_CONF_1`) remains the standing record.
- **Keep `--hmove-anchor` on `main`** (opt-in, default off, bit-identical for non-anchored models) and carry forward two concrete engineering precautions:
  1. Avoid warm-starting `100M`-step networks at full mid-run `lr` (`1.65e−4`) with zeroed Adam moments (carry Adam moments, add an LR warmup, or train from scratch).
  2. Track `lost_blind_extra_steps` (with its SE), won-vs-lost `MoveCard` ratio, and mid-run combined substep share closely on `v3_synergy_stack` — `s3`'s `14.425 ± 0.99` sat inside noise of the `15.0` `G1` ceiling.

---

## 5. Runtime, Provenance & Resource Accounting

- **Parent checkpoints (`parents/`, SHA-256 verified against `archive/v3_jm_silu_ent100`, `prereg.md`, and `manifest.json`):**
  - `s1`: `ppo_100006617_steps.zip` (`5cb8c7ca...`) + `.resume.pkl` (`31ddf56a...`), `--deal-seed 101`
  - `s2`: `ppo_100004578_steps.zip` (`a8441375...`) + `.resume.pkl` (`9c6b13e7...`), `--deal-seed 102`
  - `s3`: `ppo_100006787_steps.zip` (`60f806af...`) + `.resume.pkl` (`07bbc49f...`), `--deal-seed 103`
- **Training completion times:** `s1 = 99.1 min` (`16,824` steps/s), `s2 = 101.0 min` (`16,501` steps/s), `s3 = 106.7 min` (`15,618` steps/s); overall wall `106.8 min` (`04:25:23 -> 06:12:10 SGT`, `~46,800` aggregate steps/s across all 3 copies).
- **Eval wall time (`6,000` `V3_DEV` games across `200M` + `150M`):** `2 min 50 s` (`06:12:10 -> 06:15:00 SGT`, `9` workers, `--fast-amx`: `87 s` final + `83 s` `150M` milestone).
- **Peak RSS (from `heartbeats.tsv`):** `1,248,704 KiB = 1.191 GiB` / copy (row 12 at `21:21:16Z`; well below `6.5 GiB` soft / `8.0 GiB` hard guard limits).
- **Disk footprint:** `10.60 GiB` (`11,119,728 KiB`) whole job (`8.48 GiB` / `8,890,632 KiB` in the exact `guard.sh`-monitored directories `runs/jackdaw_1.3.0/v3_hm_fork100m_s{1,2,3}` + `logs/hm_fork100m` vs `24 GiB` cap; `8.55 GiB` across all of `runs/` + `logs/`; `48.5 MiB` `eval/`; `82.8 MiB` `parents/`).
- **Power & guard:** Logged on `AC Power` in `launch_log.tsv` at launch (`80%`, not charging) and eval/gate completion (`76%`, charging); `guard.out` empty (`0` bytes, zero battery/disk/RSS/time-cutoff/sell-collapse stops).
- **File lifecycle:** `100` rolling `1M`-step checkpoints retained per copy under `--keep-ckpt 2` + `--keep-ckpt-at 50000000`; `finalize_panel.py` compressed `20` eval files (`625.2 MB -> 25.1 MB` at `200M`, `620.9 MB -> 25.0 MB` at `150M`, `20/20` compressed & decompressed SHA-256 verified); **zero manual close-out deletions** have been performed (retention/close-out awaits owner path-list approval).
