# Readout: Paired 50M Fork (`v3_jm_silu_ent_fork50m` — Option B)

**Date:** 23 Dec 2026
**Commit (staged run):** `8d995343` (launchers updated for daytime swap recovery at `984af711`, run code unchanged)
**Native engine:** `_native.abi3.so` sha256 `8226a973...` (wheel `7feed160`, jackdaw `8eb474ef`), exact SiLU (`BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`), zero scripted play.
**Gate verdict:** **`PASS_HEALTHY_FLAT`** (`gate_fork50m.py` rc = 2; `G0`/`G1`/`G1b`/`G2` all PASS, `G3` beat-39.90% = False).

---

## 1. Plain-Language Takeaway

We tested one clean question: **if we start from the three healthy 50M checkpoints of our record-holding run (`ent100_200m`, 39.90%) and decay the exploration bonus (`ent_coef`) gently from `0.0175` to `0.005` over 50M–200M instead of dropping it to `0.005` by 100M, do the agents win more games?**

**Answer: No — it came out healthy, tight, and essentially flat at 38.33% (−1.57 pp vs `ent100_200m`'s 39.90%, recipe Welch `p = 0.47`, deal-paired sign test `p = 0.11`).**

- **Every safeguard worked cleanly:** 3 of 3 copies kept healthy joker selling (**4.16–4.52** strict shop sales/game, zero selling-collapse alarms), 3 of 3 actively reordered jokers (**3.78–8.78** moves/game, `76.8%` best order), and losing-blind stalling stayed near zero (**0.008–1.248** extra steps per lost blind, far under the `< 15.0` ceiling).
- **The late-entropy hypothesis did not produce a jump:** Keeping entropy right in the hypothesized `0.50–0.75` window at 150M (`mean H@150M = 0.554`, vs `0.16–0.44` on `ent100_200m`) slowed mid-run win rates (21.4% at 100M, 28.9% at 150M), then triggered a **+9.43 pp** final-50M surge (`28.90% -> 38.33%`) once `ent_coef` cooled near `0.005` — landing within noise of `ent100_200m` (`39.90%`).
- **Big picture:** All three healthy 3-copy SiLU joker-move runs now cluster tightly at **38.1%–39.9%** (`ent100_200m` **39.90%**, `fork50m_200m` **38.33%**, `ent100_300m` **38.10%**), a solid **+11–13 pp** over `v3_noao200m` (`27.10%`, Welch `p = 0.0084`), while confirming that **further tweaks to the `ent_coef` decay curve are unlikely to break past ~40%**.

---

## 2. Results on Exact-FP32 V3_DEV (1,000 deals × 3 copies = 3,000 games)

### Milestones (`100M -> 150M -> 200M`) vs `ent100_200m`

| Recipe | 100M | 150M | 200M | 150M → 200M gain | Copy SD (200M) |
|---|---:|---:|---:|---:|---:|
| **`ent100_200m`** (control: `0.030 → 0.005` by 100M, flat to 200M) | 25.43% | 33.87% | **39.90%** | +6.03 pp | 2.60 pp |
| **`fork50m_200m`** (Option B: `0.0175 → 0.005` over 50M–200M) | 21.43% | 28.90% | **38.33%** | **+9.43 pp** | **2.14 pp** |
| *Ref: `ent100_300m` (300M / ent 100M)* | 24.50% | — | 32.70% | *(300M: 38.10%)* | 1.13 pp |
| *Ref: `jm_silu_200m` (200M / ent 200M; 2/3 starved)* | 20.73% | 27.87% | 35.93% (`s1` 46.3%) | +8.06 pp | 8.98 pp |
| *Ref: `ent_floor_200m` (`0.020 → 0.005`; `s3` collapsed)* | 16.93% | 23.53% | 28.43% | +4.90 pp | 13.92 pp |
| *Ref: `v3_noao200m` (`tanh`, no joker moves)* | 16.30% | 23.43% | 27.10% | +3.67 pp | 0.98 pp |

### Per-Copy 200M Table (Exact-FP32 `--fast-amx`, `.VALID`, `ao_check=0`)

| Copy | Wins / 1,000 | Win% `[Wilson 95%]` | Mean Blinds | Strict Shop Sales | Moves/g (Cap hits) | Lost-Blind Extra Steps (max) | Best Order% | `H@150M` | Twin `ent100` Win% | Paired Twin Δ `[95% CI]` |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `s1` | 372 | **37.2%** `[34.3, 40.2]` | 15.05 | 4,317 | 8.78 (28) | 1.25 (30) | 77.2% | 0.508 | 41.5% | **−4.30 pp** `[-7.70, -0.90]` |
| `s2` | 408 | **40.8%** `[37.8, 43.9]` | 15.01 | 4,515 | 3.78 (2) | 0.07 (6) | 75.7% | 0.592 | 36.9% | **+3.90 pp** `[+0.66, +7.14]` |
| `s3` | 370 | **37.0%** `[34.1, 40.0]` | 14.54 | 4,162 | 6.12 (2) | 0.01 (3) | 77.5% | 0.564 | 41.3% | **−4.30 pp** `[-7.36, -1.24]` |
| **Pooled** | **1,150 / 3,000** | **38.33%** `[36.61, 40.09]` | **14.87** | **4,331 / 1k** | **6.23 (32)** | **0.44** | **76.8%** | **0.554** | **39.90%** | **−1.57 pp** `[-3.44, +0.31]` |

- **100M per copy:** `s1` 18.9% (`0.46` mv/g), `s2` 22.0% (`3.34` mv/g), `s3` 23.4% (`4.54` mv/g) → pooled **21.43%** (sd 2.30 pp).
- **150M per copy:** `s1` 30.0% (`8.60` mv/g), `s2` 27.4% (`4.48` mv/g), `s3` 29.3% (`5.55` mv/g) → pooled **28.90%** (sd 1.35 pp).
- **150M → 200M paired gains:** `s1` +7.20 pp (`p = 1.1e-5`), `s2` **+13.40 pp** (`p = 2.8e-15`), `s3` +7.70 pp (`p = 1.2e-6`).
- **Integrity:** Zero dead ends, zero forced exits, zero truncations, zero masked actions, zero `ao1` firings across all 9,000 games (100M + 150M + 200M).

### Statistical Comparisons (Deal-Level & Recipe-Level)

| Comparison | Pooled Δ | Deal-Paired Sign Test | Recipe-Level Welch `t` (`df`) | Recipe-Level Welch `p` | Interpretation |
|---|---:|---|---:|---:|---|
| vs `ent100_200m` (exact twins) | **−1.57 pp** | +388 / −435, `p = 0.109` | −0.806 (`3.86`) | **0.467** | Flat — indistinguishable |
| vs `ent100_300m` | +0.23 pp | — | +0.168 (`3.01`) | **0.878** | Flat |
| vs `jm_silu_200m` | +2.40 pp | — | +0.450 (`2.23`) | **0.693** | Higher floor, tighter sd (2.14 vs 8.98 pp) |
| vs `ent_floor_200m` (`0.020` start) | +9.90 pp | — | +1.217 (`2.09`) | **0.343** | Avoided selling collapse (3/3 vs 1/3) |
| vs `v3_noao200m` (no moves, `tanh`) | **+11.23 pp** | — | +8.805 (`2.27`) | **0.0084** | Clear recipe-level gain |

*(With 3 copies per recipe, recipe-level power only detects large shifts; even the deal-paired test across 3,000 twin-pairs is non-significant at `p = 0.109`.)*

---

## 3. What the New Per-Phase Diagnostics Revealed

The read-only `phase_diagnostics` probe ran every 10 rollouts across all 3 copies (`55M → 100M → 150M → 198M`):

| Metric (mean across s1/s2/s3) | 55M | 100M | 150M | 198M | What it shows |
|---|---:|---:|---:|---:|---|
| Overall entropy (`-H_loss`) | 1.23 | 0.86 | 0.55 | 0.40 | Smooth decay, right in `0.50–0.75` at 150M |
| Shop entropy (`diag/h_shop`) | 0.49 | 0.37 | 0.25 | 0.17 | Cooled steadily; never collapsed early |
| Hand entropy (`diag/h_hand`) | 2.81 | 2.13 | 1.46 | 1.13 | Hand combos carry most of total entropy |
| Full-board sell prob (`diag/p_sell_full_shop`) | 12.5% | 11.6% | 11.1% | 10.6% | Rock-solid ~10–13% on 5-joker shops throughout |
| Training sells/game (`balatro/sells_per_game`) | 3.56 | 3.87 | 4.03 | 4.10 | Never dropped below 2.71 on any copy past 60M |
| Shop move prob (`diag/p_move_shop`) | 5.1% | 6.5% | 7.4% | 9.2% | Clean shop reordering (`s1` woke ~100M) |
| Hand move prob (`diag/p_move_hand`) | 0.03% | 0.05% | 0.12% | 0.68% | Near-zero mid-blind moving — no stalling |

### Interesting Secondary Observations
1. **Higher intermediate survival, slightly fewer Ante 8 clears:** `fork50m` averaged **14.87** blinds beaten (higher than `ent100_200m`'s **14.57**), **76.8%** best joker order (vs **75.1%**), **6.53** packs/game (vs **6.06**), **0.77** vouchers/game (vs **0.72**), and **4.33** shop sales/game (vs **4.11**). It reached Ante 8 at **59.6%** and cleared Ante 8 Boss at **38.33%** (vs `ent100_200m`'s **39.90%**).
2. **No cooldown runway at `0.005`:** Because `ent_coef` only hit `0.005` right at step 200M, `fork50m` surged **+9.43 pp** in its last 50M (`28.9% -> 38.3%`), whereas `ent100_200m` had 100M steps at `0.005` to polish. That explains the mid-run lag — and confirms that once entropy cools, both schedules converge to the same ~38–40% plateau.
3. **Daytime crash-recovery note (`R0`):** At 14:30 SGT (16 min in, ~58M steps), the overnight `guard.sh` swap check tripped on daytime background desktop paging (`3.89 -> 4.89 GB` swap while Python max RSS was `0.38–0.85 GB` and free RAM was `31–38%`). Narrowing the swap stop to require real memory pressure (`free_pct < 25%` or `swap > 8 GB`) and resuming cleanly via `--resume` (`s1@58.00M`, `s2@57.00M`, `s3@58.01M`, ~0.5M steps lost) ran the remaining ~142M steps without a single warning.

---

## 4. Where We Stand & Proposed Next Steps (Pending Owner Decision)

`ent100_200m` (**39.90%**, 3/3 healthy) remains the project's standing 3-seed V3_DEV record, and **we now have 9 healthy 200M–300M joker-move SiLU copies across 3 experiments (`ent100_200m`, `ent100_300m`, `fork50m_200m`) all sitting tightly between 36.8% and 41.5%**.

To break cleanly past the ~40% plateau toward our 50% Red Deck goal (and verify generalization beyond reused `V3_DEV`), the next decision is which structural lever to pull:

1. **Option 1 (Recommended): Structural lever — decouple the `MoveJoker` entropy tax (`ent_move`) from main `ent_coef`, or upgrade capacity/representation (e.g., wider trunk/heads or `v3.1` `hand_cap=32` + joker moves).**
   - *Why:* Entropy schedules are now well-mapped (0.030 start is safe; 100M vs 200M decay both land ~38.3–39.9%). One shared `ent_coef` still conflates shop exploration with the `MoveJoker` tax (`H_eff`), and the network itself (`[128, 128]` trunk + `64` heads) hasn't been scaled since v3.0.
   - *Next step if chosen:* Design and pre-register a clean single-change structural experiment (with fresh Astra/Opus review) before running.
2. **Option 2: Quick 50M cooldown test (`200M -> 250M` at flat `ent_coef = 0.005`, `lr = 3e-5` or gentle tail) from `fork50m`'s 200M checkpoints (~35 min).**
   - *Why:* `fork50m` gained **+9.43 pp** in 150M→200M and never got a cooldown plateau at `0.005`. Cheap (~35 min) check of whether the steep late curve breaks past 40–42% — though `ent100_300m` (38.1%) suggests upside may be modest (~1–3 pp).
3. **Option 3: Confirm `ent100_200m` (39.90%) on held-out `V3_CONF_1` (1,000 unseen deals × 3 copies = 3,000 games, ~8 min, zero training).**
   - *Why:* `V3_DEV` has now been evaluated across many experiments; scoring `ent100_200m` (and `fork50m`) on `V3_CONF_1` checks whether ~39–40% generalizes honestly to unseen deals before investing in the next big architecture change.
4. **Close-out housekeeping (can be done alongside any option above):**
   - Merge `v3-jm-silu-ent-fork50m` readout + Entry 87 (`data/jackdaw_1.3.0/v3_dev_eval.csv`, `docs/experiments.md`, `site/lab_notebook.html`, `site/results_dashboard.html`, `notes/decisions/handoff.md`) into `main`. (Hold deleting any job folders until explicit path-list approval.)
