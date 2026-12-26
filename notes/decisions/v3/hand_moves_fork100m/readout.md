# Readout — `v3_hand_moves_fork100m` (Option H1: Warm-Start Anchored `--hand-moves` from `ent100_200m` `100M`)

- **Date:** 27 Dec 2026 (`04:25:23–06:15:02 SGT` / `01:55:23–03:45:02 IST`)
- **Merged `main` commit:** `4c53b1e3` (second parent `4e06a8da`; pre-launch GPT-6.3-Astra **`APPROVE`** on `21284ed1` after resolving 3 Round-1 blockers from `3362f1c7`)
- **Isolated native extension:** `_native.abi3.so` SHA-256 `0ddf0796d20eee0b4e4a129780560deac47f3eccfb523801d82b358641bbd2e0` (`jackdaw 8eb474efd23f21eb12bc4f68648512a808fdfdcd`)
- **Job folder:** `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_hand_moves_fork100m`
- **Gate verdict:** **`PASS_HEALTHY`** (`gate_hm_fork100m.py` exit `2`; `G0=true`, `G1=true`, `G2=true`, `G3_new_record=false`)
- **Raw-artifact audit:** Pending fresh read-only Claude Opus 5.6 raw-artifact audit (per owner Astra-quota guidance) across all `6,000` evaluation games (`20` gzipped files SHA-256 verified) and `4,149` training log blocks.
- **Holdouts:** **`V3_CONF_1` and `V3_CONF_2` remain strictly untouched.** `ent100_200m` (`39.90%` `V3_DEV` / `38.10%` `V3_CONF_1`) remains the standing record.

---

## 1. Headline `V3_DEV` Results (`3 × 1,000 = 3,000` Deals per Milestone)

Parent baseline (`ent100_200m` `100M` checkpoints, before fork) shown for reference alongside the `50M` additional (`150M` cum.) and `100M` additional (`200M` cum.) milestones:

| Milestone | `s1` WR | `s2` WR | `s3` WR | Pooled WR (`wins/3000`) | Copy Mean ± SD | Wilson 95% CI | Mean Blinds | `JM/g` (pooled) | `HM/g` (pooled) | Dead / Mask / Trunc |
|---|---|---|---|---|---|---|---|---|---|---|
| `100M` parent (`ent100_200m`) | `24.70%` | `25.90%` | `25.70%` | `25.43%` (`763/3000`) | `25.43% ± 0.64%` | `[23.91%, 27.02%]` | — | — | `—` (off) | `0 / 0 / 0` |
| `150M` cum. (`+50M`) | `11.10%` | `29.80%` | `29.50%` | `23.47%` (`704/3000`) | `23.47% ± 10.71%` | `[21.98%, 25.02%]` | `14.278` | `5.615` | `2.822` | `0 / 0 / 0` |
| **`200M` cum. (final, `+100M`)** | **`12.10%`** | **`34.70%`** | **`33.20%`** | **`26.67%` (`800/3000`)** | **`26.67% ± 12.64%`** | **`[25.11%, 28.28%]`** | **`14.227`** | **`4.961`** | **`1.436`** | **`0 / 0 / 0`** |

### Paired Comparisons on `V3_DEV` (`1,000` Shared Game Seeds `1100000–1100999`)

| Baseline | Baseline `V3_DEV` WR | `v3_hm_fork100m` (`200M`) WR | Paired Delta (pp) | SE (pp) | 95% CI (pp) |
|---|---|---|---|---|---|
| `ent100_200m` (`200M`, standing record) | `39.90%` (`1197/3000`) | `26.67%` (`800/3000`) | **`−13.23`** | `0.97` | `[−15.14, −11.33]` |
| `arm_t_200m` (`200M`, two-step Tarot) | `39.77%` (`1193/3000`) | `26.67%` (`800/3000`) | **`−13.10`** | `0.97` | `[−15.00, −11.20]` |
| `v3_hand_moves` (`200M`, from-scratch Entry 91) | `36.57%` (`1097/3000`) | `26.67%` (`800/3000`) | **`−9.90`** | `0.96` | `[−11.79, −8.01]` |
| `ent100_200m` (`100M` parent) | `25.43%` (`763/3000`) | `26.67%` (`800/3000`) | `+1.23` | `0.97` | `[−0.66, +3.13]` |

### Twin-Paired Comparison vs Uninterrupted `ent100_200m` Twins (`1,000` Shared Deals per Copy)

| Copy | Parent `100M` WR | `v3_hm_fork100m` `150M` WR | `v3_hm_fork100m` `200M` WR | Uninterrupted `ent100_200m` `200M` WR | Delta vs Parent `100M` (pp, 95% CI) | Delta vs `ent100_200m` `200M` Twin (pp, 95% CI) |
|---|---|---|---|---|---|---|
| `s1` | `24.70%` | `11.10%` | `12.10%` | `41.50%` | **`−12.60`** (`[−15.54, −9.66]`) | **`−29.40`** (`[−32.66, −26.14]`) |
| `s2` | `25.90%` | `29.80%` | `34.70%` | `36.90%` | **`+8.80`** (`[+5.45, +12.15]`) | `−2.20` (`[−5.48, +1.08]`) |
| `s3` | `25.70%` | `29.50%` | `33.20%` | `41.30%` | **`+7.50`** (`[+4.37, +10.63]`) | **`−8.10`** (`[−11.40, −4.80]`) |

---

## 2. Per-Copy `200M` Safety, Economy & Move Telemetry (`V3_DEV` + Final Training Logs)

| Copy | `V3_DEV` WR | Blinds | `Sells/g` (eval / train last-5) | `Rerolls/g` | `Skips/g` | `JMove/g` (caps) | `HMove/g` (moves / games / caps) | `Lost-Blind Extra` | `Train Last-5 Comb. Share` | `Train H @ 150M` |
|---|---|---|---|---|---|---|---|---|---|---|
| `s1` | `12.10%` | `13.883` | `3.04` / `3.15` | `8.48` | `1.89` | `3.304` (`0`) | `0.000` (`0` / `0` / `0`) | `0.000` | `10.79%` (`10.78% + 0.01%`) | `0.1027` |
| `s2` | `34.70%` | `14.712` | `4.17` / `4.21` | `11.82` | `5.27` | `4.741` (`1`) | `0.000` (`0` / `0` / `0`) | `0.014` | `9.20%` (`9.19% + 0.01%`) | `0.1083` |
| `s3` | `33.20%` | `14.087` | `4.11` / `4.01` | `10.80` | `5.59` | `6.839` (`5`) | **`4.309`** (`4309` / `587` / `101`) | **`14.425`** | `21.03%` (`11.57% + 9.46%`) | `0.0886` |
| **Pooled / Mean** | **`26.67%`** | **`14.227`** | **`3.77` / `3.79`** | **`10.37`** | **`4.25`** | **`4.961` (`6`)** | **`1.436` (`4309` / `587` / `101`)** | **`4.384`** | **`13.67%`** | **`0.0999`** |

### Preregistered Secondary Metrics (`200M` `V3_DEV`, `3,000` Games)

| Metric | Value (`150M` cum.) | Value (`200M` cum.) |
|---|---|---|
| Best joker order share | `78.03%` (`93,524` searched) | **`77.17%`** (`93,192` searched; `101` blinds lost after rescue) |
| Strict shop sales (`SellJoker` in shop) | `11,358 / 3,000` (`3.786/g`) | **`11,205 / 3,000` (`3.735/g`)** |
| Ante 5 / 6 / 7 / 8 Boss clear rates | `71.97%` / `57.67%` / `40.43%` / `23.47%` | **`75.03%` / `60.90%` / `45.50%` / `26.67%`** |
| Ante 1–8 loss counts | `139, 89, 61, 165, 387, 429, 517, 509` (`2,296`; A6–8 `63.37%`) | **`140, 77, 62, 144, 326, 424, 462, 565`** (`2,200`; **Antes 6–8 share: `65.95%`**, `1,451/2,200`) |
| Training dead ends (`dead_ends.jsonl`) | `0` | **`0`** (`0` eval dead ends across all `6,000` games) |

### Hand-Move & Lost-Blind Milestone Evolution (`V3_DEV`, All Activity from `s3`)

| Milestone | Hand Moves / Games / Caps | Undos | Plays After HMove | Played / Held Order Changes | Score-Improved Plays | Pooled Lost-Blind Extra Steps (`s3` value) |
|---|---|---|---|---|---|---|
| `150M` cum. (`+50M`) | `8,465` / `523` / `661` (`279` games) | `932` | `987` (`s3`) | `666` / `501` (`s3`) | `6` (`s3`, `6` games) | `8.277` (**`s3 = 26.952`** across `705` losses; max `305`) |
| **`200M` cum. (final)** | **`4,309` / `587` / `101`** (`73` games) | **`430`** | **`1,440`** (`s3`) | **`796` / `444`** (`s3`) | **`11`** (`s3`, `11` games) | **`4.384`** (**`s3 = 14.425`** across `668` losses; max `192`) |

- **Gate verdict (`PASS_HEALTHY`):**
  - `G0_complete_valid`: **PASS** (`3/3` `final.zip`, both `200M` and `150M` `.VALID`, `ao_check=0`, `panel_valid=0`, zero guard stops/alarms).
  - `G1_no_fidget_and_lost_blind_ceiling`: **PASS** (final pooled lost-blind extra steps `4.384 < 15.0`, max copy `s3 = 14.425 < 15.0` — note `s3` passed with only `0.575` margin after peaking at `26.952` at `150M`; last-5 combined substep share `9.20%–21.03% < 25%`; joker cap hits/g `≤ 0.005 < 1.0`, hand cap hits/g `≤ 0.101 < 1.0`).
  - `G2_active_moves_3of3`: **PASS** (`joker_moves/g = 3.30–6.84 >= 1.0` on `3/3` copies; `sells/g = 3.15–4.21`). Descriptive `active_hand_moves_copies = 1/3` (`s3`).
  - `G3_new_record`: **FAIL** (`26.67% <= 39.90%`; `0/3` copies `>= 35.0%`).

---

## 3. Diagnostic Findings: Two Separate Mechanisms

This run produced **two clean, distinct empirical findings**:

### Finding A — Fresh-Adam Warm-Start Shock (`--init-from` at `lr = 1.65e−4` with Zeroed Optimizer Moments)

Although `--init-from` preserved step-0 action logits, values, and `VecNormalize` `ret_rms` from the `100M` parents, resetting Adam's first/second moments (`exp_avg`, `exp_avg_sq`) to zero while starting immediately at `lr = 1.65e−4` severely disrupted all three policies in the first `2–5M` steps (`approx_kl` `0.03–0.065`, `clip_fraction` `0.06–0.08`):

| Copy | Parent `100M` `V3_DEV` | Initial Train Win (`~70k`) | Early Trough (`0.2M–20M`) | `50M` (`150M` cum.) `V3_DEV` | `100M` (`200M` cum.) `V3_DEV` | Outcome |
|---|---|---|---|---|---|---|
| `s1` | `24.70%` | `24.5%` | `2.5%` at `4.29M` | `11.10%` | `12.10%` | **Permanent collapse** (lost skips `1.89/g`, shop sales `3.04/g`) |
| `s2` | `25.90%` | `20.5%` | `3.5%` at `2.89M` | `29.80%` | `34.70%` | Recovered, within `−2.20 pp` (`95% CI [−5.48, +1.08]`) of `ent100 s2` |
| `s3` | `25.70%` | `28.0%` | `6.0%` at `4.73M` | `29.50%` | `33.20%` | Recovered to `33.2%`, trailed `ent100 s3` by `−8.10 pp` |

**Takeaway for future warm-starts:** Never apply full mid-run `lr` (`1.65e−4`) with zeroed Adam moments to a `100M`-step network; either transfer Adam moments (expanding only the new input columns) or add a short LR warmup (`0 -> lr` over `2–5M` steps) — or train from scratch when adding new heads cleanly.

### Finding B — `--hmove-anchor` Fixed Underflow and Activated `MoveCard` on `s3`, But Exposed Doomed-Blind Stalling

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

- **Anchoring worked mechanically:** All 3 copies started right at the intended `~1.8%` (`exp(-4.0)`) and never underflowed to FP32 zero (`1e−5` floor vs `1e−26..1e−31` in Entry 91).
- **Spontaneous activation on `s3` (`42.82M` = `142.8M` cum., peaking at `p_hand_move = 0.340` at `61.93M`):** `s3` produced the project's **first nonzero eval `score_improved_plays`** (`6` at `150M` and `11` at `200M`, including won seed `1100429` at `200M` and won seed `1100505` at `150M`, vs `0` across all `9,000` games in Entry 91).
- **Critical honesty check — most `s3` `MoveCard` volume is doomed-blind stalling, not scoring optimization:**
  - At `200M`, only **`11` of `1,440` (`0.76%`)** `plays_after_move` improved hand score (`10` of those `11` games were still losses).
  - `s3` moved **`3.57×` more often in lost games (`5.662` HM/g across `668` losses) than in won games (`1.587` HM/g across `332` wins)**, while `MoveJoker` was slightly *higher* in won games (`7.681` vs `6.421` JM/g).
  - On lost blinds, `s3` averaged **`14.425` extra steps** (`397/668` nonzero, `176 >= 15`, `119 >= 30`, max `192` on Ante 8 Boss seed `1100428` with `65` hand moves and `4` hand cap hits vs `8` real actions) compared to **`0.248` extra steps** on won blinds. On the `68` lost games with hand cap hits, lost-blind extra steps averaged **`69.22`** vs `8.21` on the `600` lost games without cap hits.
  - At `150M`, this stalling was even more pronounced (`lost_blind_extra_steps = 26.952`, `661` hand cap hits, `won_blind_extra_mean = 0.434`, `lost_extra = 70.39` on `250` lost games with cap hits), before partially receding by `200M` as `LR` decayed and `plays_after_move` rose (`987 -> 1,440`).
  - **Bottom line:** `--hmove-anchor` successfully eliminated FP32 underflow and enabled `MoveCard` learning without `PackOpening` spam, **but** with `jm_substep_gamma = 0.997` and rare genuine card-order scoring payoffs (`~0.76%` of post-move plays), an active `MoveCard` head is still strongly attracted to delaying doomed blinds rather than systematically finding card-order score gains.

---

## 4. Next Steps & Handoff

Per owner direction during tonight's session (`27 Dec 2026`), the next pure-RL campaign — **3-way synergy stack (`--joker-moves` + `--tarot-steps` + `--hand-moves --hmove-anchor`, trained from scratch to avoid fresh-Adam warm-start shock, plus raw bottleneck diagnosis)** — has already been sharpened and queued in a dedicated Gemini 4 Neon thread (`v3_synergy_stack`) to start cleanly now that `v3_hand_moves_fork100m` has completed (`0` overlap).
- **`V3_CONF_1` and `V3_CONF_2` remain untouched**; `ent100_200m` (`39.90%` `V3_DEV` / `38.10%` `V3_CONF_1`) remains the standing record.
- **Keep `--hmove-anchor` on `main`** (opt-in, default off, bit-identical for non-anchored models) and carry forward two concrete engineering lessons:
  1. Do not warm-start `100M`-step networks with zeroed Adam moments at full mid-run `lr` (`1.65e−4`).
  2. Watch `lost_blind_extra_steps` and won-vs-lost `MoveCard` ratio closely on `v3_synergy_stack` — `MoveCard` stalling on doomed blinds is a real failure mode that nearly tripped `G1` (`14.425` vs `15.0`) on `s3`.

---

## 5. Runtime, Provenance & Resource Accounting

- **Parent checkpoints (`parents/`, SHA-256 verified against `archive/v3_jm_silu_ent100`):**
  - `s1`: `ppo_100006617_steps.zip` (`5cb8c7ca...`) + `.resume.pkl` (`31ddf56a...`), `--deal-seed 101`
  - `s2`: `ppo_100004578_steps.zip` (`a8441375...`) + `.resume.pkl` (`9c6b13e7...`), `--deal-seed 102`
  - `s3`: `ppo_100006787_steps.zip` (`60f806af...`) + `.resume.pkl` (`07bbc49f...`), `--deal-seed 103`
- **Training completion times:** `s1 = 99.1 min` (`16,824` steps/s), `s2 = 101.0 min` (`16,501` steps/s), `s3 = 106.7 min` (`15,618` steps/s); overall wall `106.8 min` (`04:25:23 -> 06:12:10 SGT`, `~46,800` aggregate steps/s across all 3 copies).
- **Eval wall time (`6,000` `V3_DEV` games across `200M` + `150M`):** `2 min 50 s` (`06:12:10 -> 06:15:00 SGT`, `9` workers, `--fast-amx`: `87 s` final + `83 s` `150M` milestone).
- **Peak RSS (from `heartbeats.tsv`):** `1,248,704 KiB = 1.191 GiB` / copy (row 12 at `21:21:16Z`; well below `6.5 GiB` soft / `8.0 GiB` hard guard limits).
- **Disk footprint:** `10.60 GiB` (`11,119,728 KiB`) whole job (`8.55 GiB` in guard-monitored `runs/` + `logs/` vs `24 GiB` cap; `48.5 MiB` `eval/`; `82.8 MiB` `parents/`).
- **Power & guard:** On `AC Power` at launch (`80%`, not charging), eval/gate completion (`76%`, charging), and post-run check (`80%`, not charging); `guard.out` empty (`0` bytes, zero battery/disk/RSS/time-cutoff/sell-collapse stops).
- **File lifecycle:** `100` rolling `1M`-step checkpoints retained per copy under `--keep-ckpt 2` + `--keep-ckpt-at 50000000`; `finalize_panel.py` compressed `20` eval files (`625.2 MB -> 25.1 MB` at `200M`, `620.9 MB -> 25.0 MB` at `150M`, `20/20` SHA-256 verified); **zero manual close-out deletions** have been performed (retention/close-out awaits owner path-list approval).
