# Handoff (updated 2 Jan 2027, 00:30 SGT: longer-horizon run in progress)

## Current
- **Champion: `v3_synergy_compact` at 200M, 44.80% on V3_DEV and 44.53% on V3_CONF_1.** Six healthy 200M copies of the recipe family average 44.0% (95% range over copies 41 to 47). Networks: `archive/v3_synergy_compact/models/` and `archive/v3_anneal_200m/models/`, sha256 in each `manifest.sha256.tsv`.
- **`main` has everything** up to `v3_anneal_200m`; `data/` has every finished V3 campaign.
- **Finished:** half the starting learning rate on 1 Jan 2027: **failed by the frozen rule** (V3_DEV -5.90 points, 38.1% against 44.0%; `notes/decisions/v3/half_lr/readout.md`, entry 94). The starting rate stays at 3e-4. Archive: `archive/v3_half_lr/`. `jobs/v3_half_lr/` was deleted on 2 Jan with the owner's approval.
- **Running: the longer horizon** (`gamma` 0.995; `notes/decisions/v3/long_horizon/prereg.md`). Six copies s19-s24 x 200M in `jobs/v3_long_horizon/`, launchd label `balatro.v3gamma.supervisor`, started 00:30 SGT on 2 Jan 2027, expected end 06:00 to 06:30 SGT. Status: `python3 jobs/v3_long_horizon/run/notes/decisions/v3/long_horizon/watch.py jobs/v3_long_horizon --once`. After a crash, from `jobs/v3_long_horizon/run`: `bash notes/decisions/v3/long_horizon/launch.sh resume SEED...`, then `launch.sh run`. Verdict: `readout.py JOB_DIR`.
- **Finished: the copier-facts test.** Not learned from these copies, by the frozen rule (`notes/decisions/v3/copier_facts/readout.md`, entry 95). Archive: `archive/v3_copier_facts/`. The code stays on `main`, off by default.
- **Waiting for the owner:** the scored-menu ablation (promised 16 Dec, no plan yet).
- **Copier facts on fresh copies: not now** (owner, 2 Jan). Wait for the longer-horizon result. If that run works, propose adding the facts to the next full run on the better recipe; that run still needs the owner's approval.
- **Low-rate tail:** finished on 1 Jan 2027: plateau by the frozen rule (+1.17 points, 44.0% to 45.2%; `notes/decisions/v3/low_rate_tail/readout.md`). The champion replay shows it takes 42.7% of the multiplying jokers it can afford in Antes 1 to 5 (`offers_readout.md` beside it).
- **Standing rulings of 1 Jan 2027** (`notes/decisions/v3/decisions.md`, last row): training aids stay unchanged while tuning; the 50% bar needs six fresh copies for each of its two evaluations; V3_CONF_2 stays untouched until then. Hand moves stay in the model (owner, 27 Dec).
- **The home checkout's engine module is old** (`native/python/balatro_native/_native.abi3.so`, sha256 `f54126f2...`, 18 Dec). v3 tests fail there. Run them from a checkout that holds the pinned module, `e1001479297e...`, with an absolute `PYTHONPATH`.
- **What is archived and what still lives only under `jobs/`:** `notes/decisions/v3/champion_closeout/retention.md`.

## Before 27 December
- **`v3_hand_moves` (Hand Card Moves `--hand-moves` / `MoveCard`) closed out (26 Dec 2026, entry 91) and merged to `main`; `ent100_200m` (`39.90%` `V3_DEV` / `38.10%` `V3_CONF_1`) remains the standing 3-seed project record (`V3_CONF_1` and `V3_CONF_2` strictly untouched for `v3_hand_moves`). Next step (owner approved 26 Dec): prepare a warm-started active `MoveCard` fork from `ent100_200m` (`100M` or `150M`, where `ent_coef = 0.005`) for the next approved overnight compute window.**
  - **Batch 0 (`hand_moves_200m`, 3 fresh copies `s1–s3` × 200M, `d80b5139`, isolated `_native.abi3.so` sha256 `e24633d4...`, exact SiLU, `--hand-moves` on `ent100_200m`, `+22,977` params `+1.05%`, zero-init `hmove_out`):** **`36.57%`** `V3_DEV` (`1,097/3,000`, Wilson `[34.86%, 38.31%]`; `s1` 34.4% / `s2` 35.5% / `s3` 39.8%, SD **`2.85 pp`**, full `.VALID`, `ao_check=0`), `157 min` (`s1` 153.3 / `s2` 157.0 / `s3` 149.4 min; `~63.7k` agg. st/s, peak RSS `1.211 GiB`, `0` guard stops/NaNs). Milestones: 100M `22.37%` → 150M `31.57%` → 200M `36.57%`. Paired delta: **`−3.33 pp`** vs `ent100_200m` (SE `0.97 pp`, 95% CI `[−5.24, −1.42]` pp), **`−3.20 pp`** vs `arm_t_200m` (SE `1.01 pp`, 95% CI `[−5.17, −1.23]` pp).
  - **Gate, diagnostics, & Astra raw-artifact audit (`notes/decisions/advisor/v3_hand_moves_readout_astra_review.md`):** `gate_hand_moves.py` returned **`PASS_HEALTHY`** (`G0`/`G1`/`G2` PASS, `G3_new_record` = False). Economy and joker moves stayed healthy (`3.97` strict shop sales/g; `5.54` joker moves/g, `74.43%` best order; `2.462` pooled lost-blind extra steps at 200M after `s2` transiently hit `27.752` at 150M; `73.41%` losses in Antes 6–8; `1` training dead end in `s3` at `168.2M` in `PackOpening`, `0` eval dead ends across all `9,000` games). However, **`MoveCard` was rarely exercised for scoring**: at `200M`, `67` of `68` hand moves occurred in `PackOpening` and `1` before a Blind-1 discard (`0` plays after move; `4` plays after move on `s2` at `150M`; `0` score-improved plays across all `9,000` games). `diag/p_hand_move` fell from `1.3e-3–2.8e-3` (`~81k`) to `1.4e-11–1.3e-8` (`31M`) while `0–30M` hand entropy averaged `3.66–3.78` nats vs `0.77–0.78` in shop, with transient late spikes (`s2` `0.0407` at `150M`, `s1` `0.0287` at `177M`).
  - **Retention:** Kept artifacts (`322` files, `876.2 MiB`) SHA-256 archived to `archive/v3_hand_moves/` (`notes/decisions/v3/hand_moves/retention.md`); `jobs/v3_hand_moves` (`18.96 GiB`) kept untouched pending explicit deletion path-list approval (`128 GiB` currently free).
- **`v3_arm_t_tarot_steps` (`arm T` — Two-Step Tarot / Spectral Targeting, `--tarot-steps`) closed out (26 Dec 2026, entry 90) and merged to `main`; `ent100_200m` (`39.90%` V3_DEV / `38.10%` `V3_CONF_1`) remains the standing 3-seed project record (`arm T` matched it at `39.77%` / `37.97%`, `−0.13 pp` on both blocks).**
  - **Batch 0 (`arm_t_200m`, 3 fresh copies `s1–s3` × 200M, `bcc553b6`, isolated `_native.abi3.so` sha256 `8aee29e9...`, exact SiLU, `--tarot-steps` on `ent100_200m`, `2,181,221` vs `2,179,141` serialized params [`+2,080`]):** **`39.77%`** `V3_DEV` (`1,193/3,000`, 1k-deal CI `[37.42%, 42.11%]`, Wilson `[38.03%, 41.53%]`; `s1` 40.7% / `s2` 39.1% / `s3` 39.5%, descriptive SD **`0.83 pp`**, full `.VALID`, `ao_check=0`), `137 min 36 s` (`72,674` avg comb. real st/s). Milestones: 100M `26.57%` → 150M `32.93%` → 200M `39.77%` (`+6.83 pp` in 150M→200M).
  - **Owner-approved unseen holdout (`V3_CONF_1`, `1200000–1200999`, `ao_check=0`, `0` integrity errors; `V3_CONF_2` strictly untouched):** **`37.97%`** (`1,139/3,000`, 1k-deal CI `[35.66%, 40.28%]`, Wilson `[36.25%, 39.72%]`; `s1` 37.0% / `s2` 38.1% / `s3` 38.8%, SD `0.91 pp`, `mean_blinds = 14.368`, `moves = 5.957/g`, `best_ord = 76.3%`, `arcana = 0.483/g`, `spectral = 0.166/g`), **`−0.13 pp`** vs `ent100_200m` (`38.10%`, Welch `p = 0.880`) and **`−0.20 pp`** vs `fork50m_200m` (`38.17%`, Welch `p = 0.876`) — zero `V3_DEV` overfitting.
  - **Gate, mechanics, & Astra audit (`notes/decisions/advisor/v3_arm_t_tarot_steps_readout_astra_review.md`):** `gate_tarot.py` returned **`PASS_HEALTHY`** (`G0`/`G1`/`G2` PASS, `G3_new_record` = False). Decisively unlocked pack play: `OpenBooster/arcana` **`9.29×`** (`1,514 / 163`, `0.505` vs `0.054/g`), `OpenBooster/spectral` **`1.86×`** (`488 / 262`, `0.163` vs `0.087/g`), Tarot+Spectral `PickPackCard` **`3.17×`** (`2,605` vs `822`), `UseConsumable/Tarot` **`+32.3%`**, `3/3` active movers (`6.05/g`, `76.6%` best order), `0.1212` pooled extra steps/lost blind, `0.258/g` targeting uses (`31` `Death` with `15` reorders; `6` held targeting uses vs `344` recorded targeting sales), and `75.26%` of losses in Antes 6–8 (vs `73.77%`).
  - **Retention:** Kept artifacts (`126` files, `433 MB`) SHA-256 archived to `archive/v3_arm_t_tarot/` (`notes/decisions/v3/tarot_steps/retention.md`); `jobs/v3_arm_t_tarot` (`19 GB`) kept untouched pending deletion path-list approval (`185 GiB` free).
  - **Next direction (owner approved 26 Dec, overnight through `~11:00 AM SGT`):** Build, parity-test, GPT-6.3-Astra blocker-review, and train **Hand Card Moves (`MoveCard`)** on the `(128, 64)` `ent100_200m` backbone in a dedicated worktree thread.
- **`v3_jm_silu_cap256` (Option 2 — Network Capacity Scaling `--trunk-width 256 --head-width 128`) closed out as a negative result (25 Dec 2026, entry 89) and merged to `main`; `ent100_200m` (`39.90%` V3_DEV / `38.10%` `V3_CONF_1`) remains the standing 3-seed project record. Next step (owner approved 25 Dec): pivot straight to Two-Step Tarot / Spectral Targeting (`arm T`) on the proven `(128, 64)` `ent100_200m` backbone + clean up closed `jobs/*` disk space upon path-list approval.**
  - **Batch 0 (`jm_silu_200m_cap256`, 3 fresh copies `s1–s3` × 200M, `e53e208d`, exact SiLU, `--trunk-width 256 --head-width 128`, `4,487,941` vs `2,179,141` serialized params [`2.06×`], unchanged `ent100_200m` LR/entropy schedule):** **26.60%** V3_DEV (`798/3,000`, Wilson `[25.05%, 28.21%]`, 1k-deal CI `[24.54%, 28.66%]`; `s1` 23.1% / `s2` 24.4% / `s3` 32.3%, copy sd **4.98 pp**, `.VALID`, `ao_check=0`). Milestones: 100M `11.97%` → 150M `19.50%` → 200M `26.60%` (`+14.63 pp` in 100M→200M, matching `ent100_200m`'s `+14.47 pp`, after opening the entire `−13.47 pp` deficit by 100M).
  - **Gate, recovery, & holdouts:** `gate_cap256.py` returned **`FAIL`** (`G0` PASS with no unresolved guard stop after `R0` recovery from a macOS `PerfPowerServicesSignpostReader` swap stop at 144–149M [discarded `188k–356k` logged steps per copy], `G1` PASS [`0.0114` pooled extra steps/lost blind], `G2` FAIL [`1/3` active movers], `G3` FAIL). Both `V3_CONF_1` and `V3_CONF_2` remain strictly untouched.
  - **Paired comparisons & Astra audit (`notes/decisions/advisor/v3_jm_silu_cap256_readout_astra_review.md`):** `−13.30 pp` vs `ent100_200m` (`39.90%`; 1k-deal CI `[-15.31, -11.29]` pp, sign `p = 4.4e-32`; Welch `p = 0.026`), `−11.73 pp` vs `fork50m_200m` (`38.33%`; Welch `p = 0.039`), `−9.57 pp` vs `entmv015` (`36.17%`; Welch `p = 0.072`), `−0.50 pp` vs `v3_noao200m` (`27.10%`; Welch `p = 0.879`). All 3 copies kept healthy selling (`3,869–4,009` strict shop sales/1k; min training `sells/g ≥ 1.88` past 25M) and zero integrity errors across 9,000 games; across the full 50M–150M window, `cap256` had `2.33×` higher mean `approx_kl` (`0.0410` vs `0.0176`) and `1.54×` higher `clip_fraction` (`0.0839` vs `0.0545`) while `−entropy_loss` (`0.585` vs `0.493`) and `explained_variance` (`0.787` vs `0.780`) stayed healthy. Only `s3` became a sustained joker mover (`7.13/g`, `75.2%` best order, `32.3%` wins), while `s1`/`s2` stayed infrequent movers.
  - **Retention & disk cleanup:** Kept artifacts (`107` files, `580.9 MB`: finals, 100M/150M milestones, finalized evals, logs) archived with SHA-256 verification to `archive/v3_jm_silu_cap256/` (`notes/decisions/v3/jm_silu_cap256/retention.md`). Deletion path list for `jobs/v3_jm_silu_cap256` (`33 GB`) and earlier closed `jobs/*` folders submitted for owner approval (zero deletions yet).
  - **Next direction (owner approved 25 Dec):** Pivot straight to **Two-Step Tarot / Spectral Targeting (`arm T`, `notes/decisions/v3/two_step_tarot/build_plan.md`)** on the proven `(128, 64)` `ent100_200m` backbone.
- **`v3_jm_silu_ent_move` (Option A1 — `--jm-ent-move 0.015`) closed out (25 Dec 2026, entry 88) and merged to `main`; `ent100_200m` (`39.90%` V3_DEV / `38.10%` `V3_CONF_1`) remains the standing 3-seed project record. Next step (owner approved 25 Dec): Network Capacity Scaling.**
  - **Batch 0 (`jm_silu_200m_entmv015`, 3 fresh copies `s1–s3` × 200M, `ab1c708d`, exact SiLU, `--ent-coef 0.030 -> 0.005` over 200M, `--jm-ent-move 0.015` flat):** **36.17%** V3_DEV (`1,085/3,000`, Wilson `[34.47%, 37.90%]`, 1k-deal CI `[33.86%, 38.47%]`; `s1` 34.8% / `s2` 36.9% / `s3` 36.8%, copy sd **1.18 pp**, `.VALID`, `ao_check=0`), 131 min on AC Power with zero guard stops and zero selling alarms. Milestones: 100M `20.60%` → 150M `31.43%` → 200M `36.17%` (`+4.73 pp` in 150M→200M).
  - **Gate & holdouts:** `gate_ent_move.py` returned **`PASS_HEALTHY`** (`G0`/`G1`/`G2` all PASS, `G3_new_record` = False). Conditional Batch 1 (`s4–s6`) was **not launched**; both `V3_CONF_1` and `V3_CONF_2` remain strictly untouched for this run.
  - **Paired comparisons & Astra audit (`notes/decisions/advisor/v3_jm_silu_ent_move_readout_astra_review.md`):** `−3.73 pp` vs `ent100_200m` (`39.90%`; 1k-deal CI `[-5.65, -1.82]` pp, sign `p = 6.0e-4`; Welch `p = 0.115`), `−2.17 pp` vs `fork50m_200m` (`38.33%`; 1k-deal CI `[-4.14, -0.20]`, Welch `p = 0.219`), `+0.23 pp` vs identical `jm_silu_200m` without `--jm-ent-move` (`35.93%`, sd `8.98 pp`; 3/3 active movers vs 1/3), `+9.07 pp` vs `v3_noao200m` (`27.10%`; Welch `p = 0.00062`). All 3 copies kept healthy selling (`4,211–4,425` strict shop sales/1k), active moves (`2.62–6.77/g`; `8,415` shop + `4,661` non-shop including all `2,623` on `s3`), and low average losing-blind overhead (`0.0924` extra steps/lost blind pooled across 1,915 lost blinds; two tail `s3` losses at 36 and 27). Best joker order dipped `75.50% → 72.80%` from 150M→200M (`76.06% → 73.75%` across 25,650 matched cells; `s2` improved `+2.67 pp`, leaving late over-suppression as a plausible hypothesis rather than isolated proof). `73.8%–76.4%` of all remaining losses across the 4 entropy recipes occur in Antes 6–8.
  - **Job folder retention:** `jobs/v3_jm_silu_ent_move` (~18 GB) kept untouched until owner approves an explicit deletion path list (`notes/decisions/v3/jm_silu_ent_move/retention.md`; `97 GiB` free disk).
  - **Next direction (owner approved 25 Dec):** Move off entropy tuning to **Network Capacity Scaling** (widening `V3Policy` beyond `[128, 128]` / `VF_ROW = 64` on top of the `ent100_200m` recipe, including backend support in `scripts/v3_metal_train.{py,mm}` and `scripts/v3_eval_amx.{py,cpp}` + fresh Astra review before training).
- **`V3_CONF_1` unseen holdout check completed & Option A1 (`v3_jm_silu_ent_move`, `--jm-ent-move 0.015`) implemented, Astra-reviewed, and merged to `main` (23 Dec 2026).**
  - **`V3_CONF_1` (1,000 unseen deals `1200000–1200999`, exact-FP32 `--fast-amx`, `ao_check=0`, finalized `.gz`, 0 integrity errors; `V3_CONF_2` untouched):**
    - **`ent100_200m` (`V3_DEV` 39.90%):** **38.10%** (`1,143/3,000`, Wilson `[36.38%, 39.85%]`, copy sd **1.11 pp**; `s1` 39.1%, `s2` 36.9%, `s3` 38.3%, `mean_blinds = 14.49`, `moves = 5.32/g`, `cap_hits = 8`, `best_ord = 75.1%`).
    - **`fork50m_200m` (`V3_DEV` 38.33%):** **38.17%** (`1,145/3,000`, Wilson `[36.44%, 39.92%]`, copy sd **1.82 pp**; `s1` 38.5%, `s2` 39.8%, `s3` 36.2%, `mean_blinds = 14.53`, `moves = 5.99/g`, `cap_hits = 35`, `best_ord = 76.2%`).
    - Exported to `data/jackdaw_1.3.0/v3_{ent100_jm200,fork50m_jm200_fork50m}_s1-3_200M_V3_CONF_1_{summary,v3_eval}.json`. Confirms real generalization with zero overfitting to `V3_DEV` (+0.07 pp between the two recipes on unseen deals).
  - **Option A1 (`--jm-ent-move`, decoupled `MoveJoker` entropy tax) built & merged:**
    - Code (`scripts/v3_policy.py`, `scripts/v3_metal_train.{mm,py}`, `scripts/v3_mps.py`, `scripts/v3_buffer.py`, `scripts/v3_train.py`, `scripts/train_ppo_baseline.py`, `scripts/v3_eval.py`): decouples top-level `MoveJoker` tax (`-jm_ent_move * p_M * H_real`) from real-action exploration (`ent_coef * H_real`) across CPU PyTorch, Metal FP32 (fused & unfused), Metal NA, and `V3MPSHybridTrainer`, with `0.0 ULP` bit-for-bit invariance when `--jm-ent-move` is omitted.
    - Fresh **GPT-6.3-Astra** read-only blocker review archived at `notes/decisions/advisor/v3_jm_silu_ent_move_astra_review.md` (caught 5 blockers: `V3MPSHybridTrainer` missing `jm_move_scale` forward, Bash 3.2 empty `RES_ARGS[@]` expansion, chronological second-resume log sort in `gate_ent_move.py`, `guard.STOPPED` preservation across smoke/resume/chain, and non-finite/FP32-overflowing CLI validation — all 5 fixed and regression-tested in `tests/test_v3_jm_ent_move.py`).
    - Pre-registration and all 7 launchers ready in `notes/decisions/v3/jm_silu_ent_move/{prereg.md,launchers/*}` (`--ent-coef 0.030 --ent-final 0.005 --schedule-steps 200M --ent-schedule-steps 200M --jm-ent-move 0.015`, 3 fresh copies `s1–s3`). **Not staged or launched** — ready to stage, smoke, and launch on a later day once the owner approves a compute window.
- **`v3_jm_silu_ent_fork50m` (Option B — paired 50M fork from `ent100_200m`) closed out (23 Dec 2026, entry 87); `ent100_200m` (39.90%) remains the standing 3-seed V3_DEV record.**
  - **Batch 0 (`jm_silu_200m_fork50m`, 3 × 150M from `ent100_200m` 50M checkpoints, `8d995343`, exact SiLU, piecewise `0:0.030,50M:0.0175,200M:0.005`):** **38.33%** V3_DEV (1,150/3,000; `s1` 37.2%, `s2` 40.8%, `s3` 37.0%, sd **2.14 pp**, `.VALID`). Milestones: 100M `21.43%` → 150M `28.90%` → 200M `38.33%` (+9.43 pp surge in 150M→200M). Paired against exact `ent100_200m` twins: **−1.57 pp** (`s1` −4.30, `s2` +3.90, `s3` −4.30; 95% CI `[-3.44, +0.31]` pp, deal sign `p = 0.109`, recipe Welch `p = 0.467`). `gate_fork50m.py` returned **`PASS_HEALTHY_FLAT`** (`G0`/`G1`/`G1b`/`G2` all PASS, `G3` = False).
  - **All 3 zero-script safeguards verified:** 3/3 healthy selling (`4,317 / 4,515 / 4,162` strict shop sales/1k, 0 hand sales, `diag/p_sell_full_shop` steady 10–13%, min training sells/g past 60M ≥ 2.71), 3/3 active shop reordering (`3.78–8.78` moves/g, `76.8%` best order, 32 cap hits in 3,000 games), near-zero lost-blind stalling (`0.01–1.25` extra steps/lost blind vs `< 15.0` ceiling), `mean H@150M = 0.554`. Cleanly falsifies higher late entropy as a primary lever; all 9 healthy 200M–300M SiLU joker-move copies now cluster at 38.1%–39.9% (+11–13 pp above `v3_noao200m`, Welch `p = 0.0084`).
  - **Job folder retention:** `jobs/v3_jm_silu_ent_fork50m` (~13 GB) kept until owner approves archival/deletion (`notes/decisions/v3/jm_silu_ent_fork50m/retention.md`).
- **`v3_jm_silu_ent_floor` (`ent_coef 0.020 -> 0.005` over 200M) closed out (23 Dec 2026, entry 86); `ent100_200m` (39.90%) remains the 3-seed record.**
  - **Batch 0 (`jm_silu_200m_ent020_005`, 3 × 200M, `0b729c22`, exact SiLU):** **28.43%** V3_DEV (853/3,000; `s1` 39.5%,
    `s2` 33.0%, `s3` 12.8%, sd 13.92 pp, `.VALID`), 134 min 41 s on AC power. Milestones: 100M `16.93%` → 150M `23.53%`
    → 200M `28.43%`. `-11.47 pp` vs `ent100_200m` (`39.90%`; deal sign test `p = 1.91e-29`, recipe Welch `p = 0.29`).
    `gate_200m.py` returned **`STOP`** (failed G1 on `s3` and G3; G4 did not route), saving ~3.5 h of Batch 1/2 compute.
  - **Root-cause diagnosis (GPT-6.3-Astra + Claude Opus 5.6 raw-log reviews):** Two distinct failures — (1) early
    **`SellJoker` collapse** on `s2`/`s3` (`0.123%`/`0.126%` vs `2.071%` on 9 earlier `0.030` copies; `s2` recovered at
    57–64M → 33.0%; `s3` made **1** strict shop sale in 1,000 games vs 4,292 on `ent100 s3`, keeping its Ante 4 board
    through Ante 6 on 55.7% of 404 matched deals); (2) separate late **losing-blind stalling** on `s3` (`48.5` extra
    steps/lost blind vs `1.06` beaten, `1,249` cap hits, driven by `-1` loss + `0.997^3` substep discounting as the
    `H_eff` brake weakened).
  - **Interactive explainer:** `site/v3_jm_silu_ent_floor_explainer.html` (Astra 7 interactive visuals + Neon report,
    reviewed by Opus 5.6, linked from `site/index.html`). Job folder `jobs/v3_jm_silu_ent_floor` (~17 GB) kept until
    owner approves archival/deletion (`notes/decisions/v3/jm_silu_ent_floor/retention.md`).
  - **Next experiment (owner approved Option B + immediate daytime launch, 23 Dec):** Add the 3 zero-script safeguards
    (early selling alarm, required losing-blind extra-step ceiling, per-phase entropy logging) + piecewise entropy
    schedule & narrow resume override, run fresh GPT-6.3-Astra blocker review, merge to `main`, and launch **Option B**
    (paired fork from `ent100_200m`'s 3 healthy 50M checkpoints, decaying `ent_coef 0.0175 -> 0.005` over `50M -> 200M`).
- **`v3_jm_silu_ent100` (gated 3×200M → 3×300M, `--ent-schedule-steps 100M`) closed out (22 Dec 2026, entry 85).**
  - **Batch 0 (`jm_silu_200m_ent100`, 3 × 200M, `b407d365`, exact SiLU):** **39.90%** V3_DEV (1,197/3,000; `s1` 41.5%,
    `s2` 36.9%, `s3` 41.3%, sd 2.60 pp, `.VALID`) — **new 3-seed project record** (`+3.97 pp` vs `jm_silu_200m`,
    `p = 9.89e-5`; `+8.23 pp` vs `jm_silu_100m`, `p = 4.71e-16`; `+12.80 pp` vs `v3_noao200m`, `p = 2.16e-38`).
    Milestones: 100M `25.43%` → 150M `33.87%` → 200M `39.90%`. Passed all 4 gates in `gate_200m.py`.
  - **Batch 1 (`jm_silu_300m_ent100`, 3 × 300M, `b407d365`, exact SiLU):** **38.10%** V3_DEV (1,143/3,000; `s1` 38.7%,
    `s2` 38.8%, `s3` 36.8%, sd 1.13 pp, `.VALID`) — `-1.80 pp` vs Batch 0 (`p = 0.0645`). Milestones: 100M `24.50%` →
    200M `32.70%` → 250M `37.07%` → 300M `38.10%`.
  - **Mechanism:** `6/6` seeds unlocked joker moves (`75.1%` / `74.8%` best joker order, only 5 and 11 cap hits in 3k
    games), confirming `--ent-schedule-steps 100M` eliminated permanent move starvation. However, flooring
    `ent_coef = 0.005` at 100M collapsed policy entropy to `0.10–0.17` (vs `0.47–0.78` on `jm_silu_200m s1` 46.3%),
    locking all 6 copies into skipping more blinds (`5.69–5.92/g` vs `4.83/g`), opening fewer packs (`5.50–6.06/g` vs
    `7.81/g`), and redeeming fewer vouchers (`0.71–0.72/g` vs `1.00/g`), while high mid-run LR spiked Batch 1
    `approx_kl` to `0.021–0.030`.
  - **Interactive explainer:** `site/v3_jm_silu_ent100_explainer.html` (Astra visualizations + Nano Banana illustrations
    + Neon novice-friendly prose, linked from `site/index.html`).
  - **Next experiment pre-registered (Option A, owner selected 22 Dec; NOT launched):**
    `notes/decisions/v3/jm_silu_ent_floor/prereg.md` (`--ent-coef 0.020 --ent-final 0.012 --ent-schedule-steps 200M`).
    Awaiting owner compute-window approval and fresh GPT-6.3-Astra launcher review before staging/launch. Job folder
    `jobs/v3_jm_silu_ent100` (~44 GB) kept until owner approves archival/deletion.
- **`v3_jm_silu_disc` (100M) and `v3_jm_silu_200m` (200M) closed out (22 Dec 2026, entry 84).**
  - **Canary (`canary_jm_silu`, 15M): `PASS`** on all 3 seeds (`substep_share` 0.0013–0.0317 vs `< 0.15`).
  - **`jm_silu_100m` (3 × 100M, `1416f548`, exact SiLU):** **31.67%** V3_DEV (950/3,000; `s1` 33.9%, `s2` 29.5%, `s3`
    31.6%, sd 2.20 pp, `.VALID`) — **+8.30 pp** over 100M `noao_silu` (`p = 0.0089`), `on_best_order_share` `66.8% →
    75.0%`, order-lost blinds `-43%` (`75.2 → 43.0/1k`). Adopted as new v3 default.
  - **`jm_silu_200m` (3 × 200M, `1416f548`, exact SiLU):** **35.93%** V3_DEV pooled (1,078/3,000, `.VALID`; `+8.83 pp`
    vs 200M `tanh`): **`s1` hit 46.3%** (`0` cap hits, `4.20` moves/g, climbing +11.9 pp 150M→200M), while `s2` (31.1%)
    and `s3` (30.4%) hit **early move starvation** (`0.02` moves/g) under the slow 200M `ent_coef` decay.
  - **Next campaign (owner-approved, 22 Dec 12:35 SGT):** Add `--ent-schedule-steps` to decouple entropy decay (100M)
    from LR decay (200M/300M), review with GPT-6.3-Astra, merge to `main`, and run **gated 3×200M → 3×300M**
    (`v3_jm_silu_ent100`) immediately once built/exported (pending AC power check). Job folders `jobs/v3_jm_silu_disc`
    and `jobs/v3_jm_silu_200m` kept until owner approves archival/deletion.
- **`v3_silu_confirm` closed and merged to `main` (22 Dec 2026, entry 83).**
  - **6v6 SiLU vs `tanh` confirmation (`s7-s12`, 100M steps, commit `1892563d`, exact SiLU):** `noao_silu` **23.37%**
    (1,402/6,000, sd 1.64 pp) vs `noao_tanh` **22.15%** (1,329/6,000, sd 2.17 pp) -> **+1.22 pp**, Welch `t = 1.096`,
    `p = 0.3005` (`NOT_SEPARATED`), leading at all 8 antes. Owner adopted **`--slot-act silu`** as the default slot
    activation for future campaigns (zero speed penalty, 9 copies averaging 23.37%, zero collapses; 80% power for
    +1.22 pp would require 30-40 copies/arm). All 12 copies exported to `data/jackdaw_1.3.0/v3_dev_eval.csv`, entry 83
    added, `site/results_dashboard.html` rebuilt, 385 kept files (1.64 GB) archived with SHA-256 verification to
    `archive/v3_silu_confirm/` (`retention.md`, `delete_paths.txt` awaiting owner approval for 37.18 GB cleanup).
  - **Joker-moves `H_eff` canary (`s1-s3`, 15M real steps): `FAIL`.** `s2` (0.077) and `s3` (0.048) passed all gates,
    but `s1` spiked to 0.390 sub-step share / 1.086 cap hits/ep at 15M. Root cause identified in
    `scripts/v3_buffer.py:381-385`: move sub-steps still override discounting to `gamma = 1.0, gae_lambda = 1.0`
    (17 Dec decision). Waiting on owner decision on restoring standard discounting (`gamma = 0.99, gae_lambda = 0.95`)
    for move sub-steps + Astra review + gated canary/100M run.
- **Activation and joker-moves sweep closed (21 Dec 2026, entry 82; merged via `v3-jm-heff-and-silu-build`).**
  SiLU in the slot head 23.37% on V3_DEV against 22.04% for nine `tanh` copies (not significant; 6-copy confirmation
  staged in `notes/decisions/v3/silu_confirm/`). Hardtanh not advanced. Joker moves collapsed to 2.03% because Fix A's
  entropy bonus could be farmed by moving; the branch replaces it with H_eff = (1 - p_M) * H_real and refuses to resume
  a Fix A run. The Neon perf review is folded in (`976f9183`: sub-step NaN-gradient fix, single-pass Metal H_eff,
  opt-in fast SiLU, off by default and pinned off in the launchers). Astra round 1 found 5 blockers in the staged
  night and the resume path (`notes/decisions/advisor/v3_jm_heff_silu_astra_review.md`), all fixed in the next commit
  (fresh confirmation seeds 7-12, per-batch disk count, canary PASS needs complete copies, readout only on validated
  panels, resume checkpoint must be in the run's ledger). Round 2 found one more (the readout read stale `ckpt/` part
  files), fixed in `178fefa7`; round 3: **PASS, 0 blockers** (`advisor/v3_jm_heff_silu_astra_review_r3.md`). Not
  pushed. Waiting on the owner:
  (1) push and merge of the branch; (2) tonight's canary and confirmation launches (job copies need the pushed head;
  the staging smoke must rerun at that head); (3) 6 vs 6 or 9 vs 9; (4) the deletion path list in
  `notes/decisions/v3/act_jm_sweep/retention.md` (kept files are already copied to `archive/v3_act_jm_sweep/`).
- **Default training stack for new campaigns (owner, 21 Dec 2026):** Run B of the No-AO Metal NA validation
  (`notes/decisions/v3/noao100m_metal_na/readout.md`): `.venvs/py-j130-fast` with
  `BALATRO_MPS_HYBRID=1 BALATRO_AMX_ACTOR=1 BALATRO_METAL_TRAIN=1 BALATRO_PINGPONG=1 BALATRO_AMX_THREADS=2
  BALATRO_GPU_FLOCK=1 BALATRO_METAL_NA=1 BALATRO_METAL_FAST_TANH=1 BALATRO_AMX_FAST_TANH=1`. It trained the
  v3-noao-100m recipe in 55.7 min (baseline 106.8) and won 21.73% of V3_DEV against the FP32 baseline's 22.10%
  (deal-paired −0.37 pts, 95% CI −2.03 to +1.30: parity for these copies). The switches stay off by default in code, so
  tests and FP32 resumes are unchanged: a launcher sets them, as `noao100m_metal_na/launchers/train_arm.sh b1b2` does.
  A resume must keep the switches its manifest recorded (`train_ppo_baseline.py` refuses a mismatch). Compare a new
  arm with Run A or Run B (same code and setup), not with `v3_noao100m`; evaluation stays exact-FP32 (no switch set).
  **Where the code is:** the NA trainer and Tier A are on `perf-100k-neon` (`902c860f`), not yet on `main`. Merging
  them into `main` conflicts with the joker-moves work (`v3_metal_train.mm` 12 hunks, `v3_amx.cpp` 6, `v3_buffer.py` 4,
  `v3_amx.py` 2; 21 Dec 2026): that port is an owner decision with its own tests and review. Only the results and
  notes landed on `main`.
The Round 33 / Round 34 handoff further down is historical: the project reset to v3 on 12 Dec 2026, and the rounds,
the shop experiments and scripted play are closed.
- **Decisions:** `notes/decisions/v3/decisions.md`, newest at the bottom. Its newest rows are on
  `a2-two-step-tarot` until that branch merges into `main`.
- **Order the owner set on 17 Dec 2026:** (1) GitHub branch clean-up (done, `notes/decisions/disk/branches/`);
  (2) the `main` clean-up (`notes/decisions/disk/main_cleanup/`); (3) a performance pass on training and evaluation
  speed and memory, with Gemini 4 Neon; (4) the No-AO baseline's night 1 (plan on `a2-two-step-tarot`:
  `notes/decisions/v3/noao_baseline/`). Training waits for a new go from the owner.
- **Keep `jobs/v3a2`** until the No-AO baseline closes: its prelaunch tests and readout read A2's models and
  V3_DEV evaluation (`noao_baseline/make_job_copy.md` on a2).
- **When `a2-two-step-tarot` merges:** its AGENTS.md "Setup" still names `.venvs/py-rust023/` (jackdaw 0.2.3). The
  baseline needs 1.3.0: the tests run in `py-j130` and the job in `py-v3noao` (`noao_baseline/make_job_copy.md` and
  `night_plan.md` on a2). Update "Setup" in the merge.
- **Next work after the baseline:** the card-order versions (Hand moves, Joker moves, Tarot targets, Play order),
  `notes/decisions/v3/two_step_tarot/build_plan.md` on a2.


## Historical (27 Nov 2026, before the v3 reset): Round 33 closed (Step 1: the R teacher stops); next, the Round 34 lever council
- **Experiment:** Round 33 Step 1, `rust_port/round33/step1_prereg.md` v3 (frozen), amendment A1, build notes
  `round33/build_design.md`. Campaign log `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (Round 33 rows from
  2026-11-25T18:04Z). Notebook entry 74.
- **Heartbeat:** deleted (`76a53301`). Arm a new one bound to the new thread before its first long unit.
- **Running:** nothing on either machine. The Mac is released (mac-release row 27 Nov).
- **Result (Sol result review AGREE, `advisor/round33_result_review_sol.md`):** gates 1-3 all stop, so no teacher.
  (a) shadow: 160 of 900 positive copy-deals (gate 2 needs 264; gate 1 180 and per-cell floors). (b1) RAO1C on 15
  copies x 939000-939999: D = +0.2373 blinds per game (SE 0.0121, 95% CI +0.211 to +0.264) against +0.24; positive on
  all 15 copies (+0.137 to +0.311); wins 396 vs 317 of 15,000 (descriptive); the agent later sells 49.9% of R's buys.
  (b2) RR78AO1C capped at 7,342 of 7,500 games: unresolved, gates nothing. I0, I1, I2, I3 all passed.
- **Routing (prereg section 10):** Round 33 closes with Step 1's facts. A new council starts from (b2) and RRL's
  facts; RRL may be reopened only with a measured forecast of about +0.17 blinds. LHF2RR78AOa4 stays the baseline.
- **Outputs:** Mac `archive/round33/out/` (364 MB after `finalize_panel.py`; (b2) gzipped), second copy Linux
  `~/balatro_backup/from_mac/round33/out/` (1,245 files, sha256 list beside it). Small files in git under
  `round33/results/`. `round33/retention.md`. The Mac job copy and 11 Linux agent worktrees were removed with the
  owner's approval (27 Nov).
- **Merge state:** `main` (data_csv_gz landing, da06287ff and 04d1a4998) merged into `round33` at the close-out. The
  Step 1 run added no `data/` cell CSVs, so no gzip conversion was needed. `main` and `jackdaw-rust-upgrade` are
  fast-forwarded to `round33` at the close-out (log row) so the tailnet notebook shows entry 74.
- **Open owner decisions:** none for Round 33.
- **Standing owner instructions (26-27 Nov):** code reviews: at most 3 rounds, then the owner; one real-job smoke per
  changed launch path (the owner waived it for Round 33); manual preflight before each launch (job copy notes, the
  official venv, host id, `pmset` on AC); the Mac first when idle and on AC (owner may keep Firefox open: size
  workers by measured RSS, about 0.35 GB per worker, and log it); GLM 5.3 runs on `opencode-go/glm-5.3` only (global
  AGENTS.md); the advisor stays on Fable (owner, 27 Nov); reviewers sort findings by tier (normal run / crash, stop or
  resume / tampering or cosmetic) so niggles do not block launches.
- **Next steps (new thread):** pick-up (protocol step 1) -> Round 34 lever council (Sol + Opus, AGENTS.md Autonomy)
  reading Round 33's facts (incl. the win readout and undo rate), (b2) as unresolved, RRL's facts, Round 32 and
  Stage C -> pre-registration -> build -> runs.

# (earlier header) Handoff (updated 26 Nov 2026 about 22:40 SGT by the Round 33 Step 1 build-and-runs thread; fix merged; waiting on the owner)

## Current: Round 33 Step 1, all review findings fixed and merged; launch waits on the owner
- **Owner decision (26 Nov, 21:33 SGT), overriding A1.2's "no fifth round":** GPT-6.2 Sol fixed all 13 findings
  (Sol r4 and both Gemini reviews) on `r33-fix5`; two independent reviews followed: GLM 5.3 PASS, Gemini 4 Neon FIX
  with one Tier 2 gap (a systemd group stop after `done.json`). The owner chose to fix that gap with no further
  review; done in `round33_watchdog.py` with `test_group_stop_after_done_can_resume_and_republish`. Reports:
  `round33/fix5_report.md`, `advisor/round33_fix5_review_{gemini,glm}.md`; design note `round33/build_design.md`
  (last section).
- **Code head:** `round33` after the merge (campaign log row of 26 Nov, about 22:40 SGT). Linux suites: 381 passed.
- **Open owner question:** launch now (Mac suites at the final code, refresh the Mac job copy from 9947fa2ca, one
  smoke, Mac I0, then (a), (b1), (b2) with I1-I4) or stay paused until the owner's sit-down. Deadline for every arm
  to start: 29 Nov 2026 03:37 SGT.
- **Do not** start smokes, Mac games or runs before the owner says launch; remove no files.

# (earlier header) Handoff (updated 26 Nov 2026 about 12:40 SGT by the Round 33 Step 1 build-and-runs thread; r4 FIX; waiting on the owner)

## Current: Round 33 Step 1, build done, r4 returned FIX: owner decision pending (A1.2)
- **State:** amendment A1 (v4, passed) allowed one scoped verification round, r4. Attempts 1 and 2 (Sol) were stopped
  by the provider's content filter with no verdict; attempt 3 (Sol, head 9947fa2ca) returned **FIX** with five blocking
  findings, all naming (a), (b1) and (b2): `advisor/round33_build_review_sol_r4.md`, its pytest scenarios
  `advisor/round33_r4_tests/` (7 failures, reproduced in the build checkout).
- **Under A1.2:** every arm is blocked from launch and pending; with no other route, all three become unresolved at
  29 Nov 2026 03:37 SGT (section 7's 72 h clause) and the teacher stops (Q4). No fifth round; the council cannot
  authorise a launch. A1 binds the council; the owner has the final word.
- **Decision put to the owner (26 Nov, about 12:40 SGT):** (A) launch at the reviewed head unchanged under a narrower
  rule (a run with more than one segment, a signal stop or an `oob_pause` is unresolved; no commit in the job copy
  during I0; the I0 report's and each priced `done.json`'s sha256 logged before any manifest); (B) fix the five,
  accepted by r4's 7 tests, the suites on both hosts and one smoke, with no further review; (C) A1.2 as written.
  Whichever is chosen is recorded as a dated amendment.
- **Do not:** commit under `scripts/`, `native/` or `tests/` on `round33`; start a fix build; play Mac games; remove
  files.
- **Ready:** Mac job copy `jobs/round33/run` at 9947fa2ca (clean), 15 models sha256-checked; Mac suites 343 passed,
  32 skipped; Linux suites pass. Code head 9947fa2ca; build notes `round33/build_design.md` (last three sections).

# (earlier header) Handoff (updated 26 Nov 2026 about 03:45 SGT by the Round 33 lever/plan thread; Step 1 FROZEN; next: build and runs in a new thread)

## Current: Round 33 Step 1 (R current-shelf teacher, facts step): FROZEN, build next
- **Pre-registration:** `rust_port/round33/step1_prereg.md` **v3 FROZEN**, sha256 8a2851f0... (full hash and head in the
  campaign log freeze row 2026-11-25T19:37:48Z). Read it end to end first; then `round33/lever_decision.md` (lever
  council, passed r3), `round33/facts/step1_facts.md` (with corrections C1-C4), plan council notes
  `advisor/round33_plan_{sol,opus}_r{1,2}.md` (passed r2, both AGREE).
- **Campaign log:** `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (Round 33 rows from 2026-11-25T18:04:20Z).
- **The clock:** an arm not started within 72 h of the freeze row is unresolved (prereg sections 7-8), and an
  unresolved (a) or (b1) stops the teacher. **Deadline: 29 Nov 2026 03:37 SGT** (28 Nov 19:37:48Z) for starting (a),
  (b1) and (b2). Budget build, review and I0 against it.
- **What Step 1 is:** no training, spent deals 939000-939999, the 15 Stage C P copies `shop26c2p{1..5}_s{1,2,3}+ov2`.
  (a) shadow R count on the slot-1 copies x 300 hash-ordered deals (900 games); (b1) RAO1C, all 15 x 1,000 (gating);
  (b2) RR78AO1C, 15 x 939000-939499 (facts only). Gates T2 1-3 in prereg section 6. Mac is the launch host (section 7).
- **Build (prereg sections 3, 8, 12; pstack poteto-mode; builders in their own worktrees):** suggested units, each
  ending in a check (advisor, Fable tool, 26 Nov):
  1. Plain AO1C at this head with no new code: reproduce a few archived C2-O games exactly with the comparator that
     I0-I4 need (two scripts differ from C2-O's pins and the Round 33 merge touched the AO exit line; the 320/320 Linux
     match was at Stage C's head). Keep development runs off the frozen 939000 allocation (the C2-O archive also has
     974000-974999) so no gate number is seen early; the fixture smoke block is 989000-989099.
  2. Arms RAO1C, RR78AO1C and the shadow arm with their own route admission (validity step count for R/RR steps;
     `tests/test_ao_rule.py` passing).
  3. The shadow check with isolation and the chosen-pair mask assertion.
  4. The gate script on synthetic logs, with the allocation list hash pinned (2470e6fe...).
  5. The cap watchdog on the run host (time and disk, through the final write, across resumes).
  Review per section 12: full fresh-Sol review (at most 3 rounds) only for admission, I0-I4, isolation and mask
  assertion, step reconciliation and gate arithmetic; one round for low-impact input validation. Fixes briefed as
  properties; a probe-named fix under 10 lines goes to one child (red test, then fix).
- **Machines:** Mac idle and on AC at 03:39 SGT 26 Nov (up 30 days). Mac launches: pmset line, mac-claim row (worker
  count, caps, host id, after I0 each arm's price); check the shop26 Stage C close-out thread's Mac use first (its
  storage copies). Host ids pinned: Mac IOPlatformUUID 0C954A82-D967-5DA6-9D85-A6A71A8941BC, Linux /etc/machine-id
  ac75ff33f4294166a162f854b16a56d8. Job copies `jobs/round33/{build,run}` (APFS clones of a pushed head); the 15 models
  by explicit copy with sha256 (facts 2.3).
- **Heartbeat:** the lever/plan thread's `b498b046` is deleted at hand-off; arm a new one bound to the new thread
  before the first long unit.
- **Merge state:** `round33` holds round32 and shop26-stageC-build; `main` and `jackdaw-rust-upgrade` are at 4f60b4ee2
  (tailnet pages serve entries 72 and 73). The local `jackdaw-rust-upgrade` branch in worktree `shop26c-log` is behind
  origin.
- **Known test failure (pre-existing):** `tests/test_round30.py::test_worker_checks_admission_before_reset_and_before_cached_rows`
  needs `runs/` models absent from worktrees; fails identically before the merge.
- **Open owner decisions:** none for Round 33. The Round 32 removal list stays with the Round 32 Phase 2 thread;
  Stage C's compression (F1/F2) and removal list stay with the Stage C close-out thread (no dependency on Step 1, Q13).
- **Next steps (new thread):** pick-up (protocol step 1) -> build -> minimum tests -> fixture smoke -> I0 on the Mac ->
  (a), I1 -> (b1), I2/I3 -> (b2), I4 -> gates and readouts -> fresh Sol result review -> routing (prereg section 10)
  -> close-out (protocol step 7).

# (earlier header) Handoff (updated 26 Nov 2026 about 03:05 SGT by the Round 33 thread; lever chosen; merge published)

## Round 33 lever chosen (superseded by the section above)
- **Lever:** `rust_port/round33/lever_decision.md` (council passed r3: Sol AGREE, Opus AGREE). Teach the learned shop
  R's current-shelf joker upgrades, gated by a no-training Step 1 on spent 939000-939999 with the 15 Stage C P copies:
  (a) shadow R count (900 games), (b1) RAO1C gating arm (15,000 games), (b2) RR78AO1C facts only (7,500 games). Stop
  gates T2 1-4. RRL is facts only. Nothing trains in Step 1.
- **Thread:** the Round 33 thread (branch `round33`, worktree `round33-1f71c1ca1ad317c3`). Campaign log
  `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`.
- **Heartbeat:** `scheduled-task:b498b046-661d-45e7-b2b3-7ac50cc8fc69`, every 2 h, bound to the Round 33 thread.
- **Merge done:** `round32` and `shop26-stageC-build` merged into `round33`; `main` and `jackdaw-rust-upgrade`
  fast-forwarded to 4f60b4ee2; tailnet results page and notebook serve entries 72 and 73. obs v2 digest is now
  c700a58e (Stage C native/).
- **Running:** nothing on either machine.
- **Open owner decisions:** none for Round 33. The Round 32 removal list stays with the Round 32 Phase 2 thread; Stage
  C's compression and removal list stay with the Stage C close-out thread.
- **Next:** Step 1 facts and pre-registration (protocol step 2) with its Sol + Opus plan council and freeze, then the
  build (pstack poteto-mode), identity batch, and the runs on the Mac when idle and on AC.

# (earlier header) Handoff (updated 26 Nov 2026 about 02:05 SGT by the Round 32 Phase 2 thread; Round 32 CLOSED; next: Round 33 lever council)

## Round 33 lever council (choice of lever): DONE (see the section above)
- **Experiment:** none running. Round 32 is closed (below). The next thread runs the Round 33 lever council under
  AGENTS.md "Autonomy": a Sol (codex `gpt-6.2-sol`, high, normal speed) + Opus (`claude-opus-5-5`, high) council, at
  most 3 rounds, more conservative text if they still disagree. Campaign log: `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`
  (Round 32 rows on branch `round32`).
- **Heartbeat:** deleted (Round 32's `2bfd5e09`). Arm a new one bound to the new thread before its first long unit.
- **Running:** nothing on either machine for Round 32. The Mac was released to shop26 Stage C at 01:33 SGT 26 Nov.
- **Council inputs, read all of them:**
  1. Round 32 result: `round32/facts/phase2_result/facts.md` (with section 6), `advisor/round32_phase2_result_sol.md`
     (RESULT SOUND), `round32/results/phase2_rule_table.md`, entry 73, `round32/closeout/process_note.md`.
     Carry forward: eight unresolved late rules, zero validated cells, no win-rate estimate, no ranking, no pilot.
     No per-cell change or W number is evidence (Sol's reporting rule).
  2. shop26 Stage C's proposal (corrected version): `notes/decisions/rust_port/shop26/stageC/closeout/next_step_proposal.md`
     on `origin/shop26-stageC-build` (entry 72 there). Recommended as a hypothesis: teach the learned shop
     score-checked upgrades from rules R/RR, starting with a no-training same-state check on recorded AO1C shop
     exits; drop AO1-in-training as its own lever. Round 32's shop records are the natural input to that check.
  3. The owner's direction (25 Nov 2026): keep shop26 Stage C and Round 32 separate until each closes and merge them
     at this council; "give the agentic shop a better try i think we have very few trys for that right now", so
     learned-shop levers get real weight beside scripted rules.
  4. The process lesson: any new same-state design passes a feasibility gate first (allocation-only label support,
     attainable pooled and own-rule AUC bounds, best rule-level ceiling after winner charges, a plausible
     missing-draw width) before its freeze.
- **Merge hold:** `round32` and `shop26-stageC-build` merge at the Round 33 council, not before. Both add to the same
  blocks (`site/lab_notebook.html` entry 72 then 73, the README results table, `scripts/build_results_page.py`
  tables and placeholders, this file); keep both sides. `shop26-stageC-build`'s native/ change moves the obs digest.
  After the merge, rebuild the results page, republish the page and notebook, and give the owner the URLs.
- **Open owner decisions:**
  - **Round 32 removal list** (`round32/closeout/retention.md`, "Proposed removals", seven items, about 21 GB Linux
    and about 18 GB Mac, each under a per-file ignored-file check). Approve as written (recommended) or keep. The
    Round 32 Phase 2 thread stays open for the answer; it does not block Round 33.
- **Next steps (Round 33 thread):** pick-up (protocol step 1); the lever council over the inputs above; then the
  merge; then the chosen lever's facts plan and pre-registration (protocol step 2).

## Round 32 (shop-records facts pass): CLOSED (no rule judged; all late rules unresolved)
- **Verdict (frozen rule):** all eight late rules K1, K2, K4, K5, K7, K9, K11, K12 are unresolved, reason
  "unvalidated horizon"; Phase 1 statuses carry through for every other row (13 failed rows incl. K13 late). Nothing
  adopted; LHF2RR78AOa4 stays the baseline.
- **Why:** five target cells could not validate at the frozen allocation (allocation-only ceilings 0.0075-0.027; the
  saturated winner reserves took 458 of 600 clear slots at the Ante 8 Boss); the Ante 8 Boss could and missed
  (pooled AUC lower bound 0.640 vs the 0.70 gate; point 0.756).
- **Run:** Mac, 23:12-01:33 SGT 25-26 Nov, D 128, 1,075 units, 8,459 s charged (8,520 s with timing). Record `mac_b`
  (fresh record after the Mac's host name changed to `Mac.lan`).
- **Reviews:** result review Sol SOUND (byte-for-byte recompute); trail review Sol FIX, all applied
  (`advisor/round32_trail_review_sol.md`).
- **Write-up:** entry 73, README row, results-page Round 32 table, all committed on `round32`, unpublished (merge
  hold).
- **Storage:** second copies made both ways (sha256); kept in place under `runs/round32_phase{1,2}/` because the
  records pin absolute paths; removals wait for the owner.

# (earlier header) Handoff (updated 25 Nov 2026 about 06:30 SGT by the Round 32 Phase 1 thread; Phase 1 DONE; Phase 2 roster FROZEN)

## Current: Round 32 Phase 2 (capped same-state estimate), handed to a new thread
- **Phase 1: done and reviewed.**
  - Capture: 1,655 of 1,655 games on the Mac at capture head `cb467126a`, run `20261124T145450-767ddae5`, 5.09 h
    active, 437 MB.
  - Raw output: `~/personal_projects/balatro_rl/runs/round32_phase1/phase1_mac` on both hosts, sha256-verified
    (`phase1_mac.SHA256SUMS`).
  - Result v2: `round32/results/phase1_table_v2.tsv`, `phase1_result_v2.json.gz`, digest 6420081d.... v1 is kept,
    along with the diff `phase1_diff_v1_v2.json`.
  - Reviews: the fresh Sol result review r1 was NOT SOUND (blank card set; fix F); r2 was SOUND.
- **Phase 2 roster:** FROZEN in `round32/phase2_roster.md`. Late window only: K1, K2, K4, K5, K7, K9, K11, K12. It
  includes the full-cap allocation for the code to reproduce.
- **Frozen texts:** plan v4 (section 6 is the Phase 2 specification), amendments A1 v2 and A2 v4, and the lever
  decision. Read `round32/disclosure_addendum.md` for later reads of Phase 1 data.
- **Process lesson:** `round32/process_note_review_rounds.md`.
  - Brief each fix as a property; write the acceptance tests in a separate child before any fix.
  - Split review stages by what they gate.
  - Freeze interpretations as reviewed amendments before any fix brief.
  - Run analysis from a checkout that holds the notes; capture from the pinned capture head.
- **Code:** `round32` at `5f4c3b9e3` or later holds the capture head's code plus the analysis fix.
  - Capture head: `cb467126a` (`t3/round32-r3fix`).
  - Mac job copies: `jobs/round32/run` (capture head) and `jobs/round32/analysis` (round32).
  - Linux worktree: `round32-r3`, scratch. The coordinator's notes worktree is `round32`.
- **Mac:** shop26 Stage C holds it for training and evaluation (log rows). Write a mac-claim row before any Round 32
  Mac launch, and fit around their waves. Do not merge `shop26-stageC-build` into round32. Its native/ change moves
  the obs digest, so Stage C's merge waits for Round 32's close.
- **Next, in the Phase 2 thread:**
  1. Phase 2 build per plan section 6, for the frozen roster only.
  2. Fresh Sol code review, with tests written by a separate child first.
  3. The 20-firing RR78 replay gate, then timing and D.
  4. The Phase 2 runs on the Mac, capped at 6 Mac h.
  5. Statuses and the rule table.
  6. Round 32 close-out (protocol step 7) and hand-off (step 8).
- **Heartbeat:** the scheduled task `scheduled-task:edaca7cd-...` is bound to the Phase 1 thread. Move or recreate it
  in the Phase 2 thread before its first long unit.
- **Open owner decisions:** none.

## Standing owner direction (25 Nov 2026, Round 32 Phase 2 thread)
- Keep shop26 Stage C and Round 32 separate until each closes; merge them at Round 33's lever council, which reads both results.
- Give the agentic (learned) shop a better try: it has had very few tries. The Round 33 council brief carries this, so learned-shop levers get real weight beside scripted rules.

# (earlier header) Handoff (updated 24 Nov 2026 about 23:00 SGT by the Round 32 thread; Phase 1 production running on the Mac)

## Current: Round 32 (shop-records facts pass): Phase 1 capture running
- **Plan and amendments:**
  - `rust_port/round32_plan.md` v4 FROZEN.
  - Amendment A1 v2 FROZEN.
  - Amendment A2 v4 FROZEN (`round32/amendment_A2.md`, sha256 39659fda...).
  - Later Phase 1 reads are listed in `round32/disclosure_addendum.md`.
- **Code:** the capture head is `cb467126a` on `t3/round32-r3fix`, merged into `round32`.
  - Code reviews r1-r3 (Sol) all returned FIX. No round 4 was held: the route was pre-declared in
    `round32/process_note_review_rounds.md`, and acceptance was the r3 named tests green plus Sol r3's probes rerun
    unchanged (30 of 31 pass; the one failure is a case Sol r3 accepted).
  - After acceptance, one more fix (`cb467126a`, macOS EPERM in `ProcessRunner`) needed fresh identity runs at that
    head.
- **Identity:** certified on both hosts at `cb467126a`: 30 of 30 pairs, and 11 of 11 coverage fields on all 30.
  - Linux run `20261124T133057-3d66ebd3`, output `runs/round32_phase1/identity_linux2`.
  - Mac run `20261124T133054-802efed1`, output `identity_mac2`.
  - Outputs are under `~/personal_projects/balatro_rl/runs/round32_phase1/` on each host.
- **Reprice:** `round32/reprice_note.md` (sha256 7b4ea7e5...). The Mac forecast is 5.85 h, against a 6 h cap. The
  Linux forecast is 36.4 h, past its 22 h cap, so production runs on the Mac. The receipt is `round32/receipt_mac.json`
  (sha256 c7ecaaad...).
- **Running:** Phase 1 production on the Mac, launched 22:55 SGT.
  - Job copy `jobs/round32/run`, OUT `runs/round32_phase1/phase1_mac`, exit marker `phase1_mac.exit`.
  - W=10, active cap 20,687 s.
  - The census of 341 arrivals runs first, then a barrier, then the rest.
  - A background watch and the 2 h heartbeat (scheduled task bound to the Round 32 thread) wake the thread.
- **Next:**
  1. When it exits, finalize the run and take the snapshot.
  2. Build the analysis checkout: `t3/round32-analysis` is merged into `cb467126a`'s tree, and the driver is
     `scripts/round32_phase1.py`.
  3. Run the Phase 1 driver: gates, statuses, roster.
  4. Report the Phase 1 results.
  5. Phase 2 build and review (section 6), only for rules that pass.
- **Worktrees:** on 24 Nov the owner's clean-up thread removed the finished Round 32 worktrees. The saved smokes are
  in `runs/round32_phase1/saved_smokes/`.
- **Open owner decisions:** none for Round 32.

# (earlier header) Handoff (updated 24 Nov 2026 about 11:15 SGT, by the Round 31 close-out thread; Round 31 CLOSED; Round 32 lever chosen)

## shop26 Stage C: verdicts final; close-out storage pending (added 26 Nov 2026 about 00:00 SGT by the Stage C close-out thread; Round 32's sections below are unchanged)
- **Experiment:** `rust_port/shop26/stageC_prereg.md` (frozen v3, sha256 d2e8fd03...). Campaign log
  `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (Stage C rows from 2026-11-21T15:27Z). Heartbeat: deleted.
  Branch `shop26-stageC-build` (worktree `shop26c-run`; log rows also on `jackdaw-rust-upgrade` via `shop26c-log`).
- **Results (both Sol AGREE):** C1 (`stageC/c1/c1_result.md`): O NO BUYING CHANGE; OT bought more Blueprints in all
  three lineages but the teacher did not take; no conditional C2. C2-O (`stageC/c2o/c2o_result.md`): **UNRESOLVED**,
  B_O -0.030 blinds, 95% CI [-0.181, +0.122], p 0.69, 15 against 15 copies; C1's +0.434 did not repeat. Stage C
  yields no confirmed blinds gain. Recorded rows `data/jackdaw_0.2.3/shop26c/{C1,C2O}`.
- **Close-out:** lab-notebook entry **72** (number agreed with Round 32, which takes 73), results card
  (`shop26c_table()`), README row, failure facts (`stageC/closeout/failure_facts.{py,txt,json}`), trail audit
  (`closeout/trail_audit.md`), fresh Sol trail review (`advisor/shop26_stageC_closeout_trail_sol.md`).
- **Merge hold:** do not merge `shop26-stageC-build` into `jackdaw-rust-upgrade` or main, and do not merge round32 into
  it. The Round 33 lever council merges both (plain merges). Expected conflicts, all additive (keep both sides):
  `site/lab_notebook.html` (entry 72 before the footer; Round 32's 73 goes after it), README results table,
  `scripts/build_results_page.py` (RUST_CARD intro and obs-v2 sentences, the `__SHOP26C_TABLE__` placeholder and its
  replace in `main()`), this file, the campaign TSV. Rebuild the page after the merge, then publish from main
  (README has the URLs). Also recheck the Stage C digest note (log 21:32:00Z 24 Nov: the merge was held until Round 32
  closes because a Round 32 check pins obs v2 digest 7d6e2895).
- **Next step: the Round 33 lever council** (Sol + Opus), reading Round 32's result and Stage C's proposal
  `stageC/closeout/next_step_proposal.md`. Owner direction (25 Nov): give the learned (agentic) shop a better try.
  Stage C recommends teaching the learned shop score-checked upgrades from rules R/RR, starting with a no-training
  same-state check of how often R/RR pass at the learned agent's own shop exits (descriptively, the learned shop holds
  a median $76 entering Ante 5 shops and $153 at Ante 8 in the control arm; 74-75% of Ante 8 visits enter with $50 or
  more and buy no joker or planet and open no pack; not shown to cost blinds). A repaired copier teacher is not
  recommended as a blinds lever (low exposure: Stage B's scripted buy-and-keep moved all games by +0.049, not a ceiling
  for a trained policy). Drop AO1-in-training as a lever. Sizing: 15 against 15 copies detects about 0.21 blinds. No new Stage C experiment or
  thread unless the owner or the council asks.
- **Storage:** `stageC/retention.md`. Copies (Mac `archive/shop26c/` by `cp -c`, Linux second copies, Linux
  `archive/shop26/stageB/`) run after Round 32 releases the Mac. Compression (F1 Linux C2-O copy, F2 Mac archive outs)
  and the removal list wait for Agam's approval. The Stage C close-out thread does them and stays open until done.
- **Storage exception:** Stage B's raw outs (`jobs/shop26/run/out`, 3.5 GB) are archived uncompressed, an exception to
  protocol step 7, because Stage C's probe rebuilds read them as raw files (`stageC/retention.md`).
- **Not Stage C's:** the AO2-vs-AO baseline test (prereg section 10; AO2 and AO1 stay out of the baseline).

## Current: Round 32 (shop-records facts pass): lever chosen by the council; next is pick-up and the pre-registration (protocol steps 1-2)
- **Lever:** `rust_port/round32/lever_decision.md` (read first; it holds the agreed 12-item text). A spent-deal facts
  pass on LHF2RR78AOa4 (AO v1): 1,655 games on 599 deals (every copy on 500 hash-chosen deals of 980000-980999 plus
  every Ante 8 Boss arrival), every shop and pack decision in Antes 1-8 recorded with shelves (including RR78's reroll
  shelves, which today's offer log misses: `rr_step`, `scripts/rust_scripted_shop.py:2045`), pack contents, cash,
  board, deck, hand levels and a decision-state artifact; identity checks (archive replay, 30-pair on/off with
  per-step hashes, coverage) before any record is read; Phase 2 capped same-state estimate only for classes passing
  the Phase 1 exposure ceiling; floor 0.363 win-rate points; statuses pass / failed / unresolved with reasons. Caps:
  Phase 1 6 active Mac h (22 Linux h), Phase 2 6 Mac h, 1 GB per machine. Nothing new acts in the games.
- **Council** r1-r3 (`round32/lever_brief{,_r2,_r3}.md`, `advisor/round32_lever_{sol,opus}_r{1,2,3}.md`): r3 Opus
  AGREE, Sol DISAGREE on item 9 only; the more conservative option was taken (Sol's r3 item 9 text verbatim), with both
  seats' agreed non-blocking points folded in.
- **Deals:** spent 980000-980999 only (facts, no verdict). 981000-982499 still reserved for Round 29. 983000-985999
  and 953000-955999 released by Round 30; a later fresh test takes 983000-985999 only after rechecking the ledger and
  shop26 Stage C's reservations, in its own reviewed build.
- **Baseline:** LHF2RR78AOa4 (unchanged by Rounds 30 and 31). **Nothing running** on either machine. **No heartbeat**
  (arm one before a long unit).

## Round 31 (LD): CLOSED (pilot stop by the go rule; adopt nothing)
- Entry 71 (`round31-ld-pilot`), results card (read from `data/round31_ld_980000/pairs.csv`), README row.
  `scripts/round31_closeout.py` -> `round31/closeout/closeout_facts.json` (incl. the post-hoc go readings) and the
  data rows; the Linux checker rerun is byte-identical (`round31/closeout/pilot_check_linux.json`).
- Trail audit (`round31/trail_audit.md`, 4 corrections appended) and fresh Sol trail review
  (`advisor/round31_trail_review_sol.md`, NEEDS FIXES, all applied: U bounds the control's chosen play only; zero
  losses is a pilot observation; the shop explanation is a hypothesis; explicit removal paths).
- Storage: merged, ao-checked and finalized panels on the Mac; Mac `archive/round31/` (2,283 files) with a Linux second
  copy `~/balatro_backup/from_mac/round31/`; Linux scratch in `archive/round31/linux_tmp/` with a Mac second copy;
  `round31/retention.md`. **Nothing removed.**
- Merged: main and jackdaw-rust-upgrade fast-forwarded to round31; the tailnet site serves entry 71.

### Open owner decisions
- **Round 31 removal list** (`round31/retention.md`, "Removal request"): Mac `jobs/round31/{run,out,closeout}` and the
  four launchers (about 4.8 GB); Linux worktrees `t3-c20f8c85-d5161de4c845ab70`, `t3-b4754545-7eccd4a96193b5cd`,
  `t3-ff5350f9-38266c1cdb4e6124`, `round31-fix3` (about 16.6 GB), `/tmp/round31_cr_sol4/checkout` and the 14 listed
  `/tmp/round31_*` scratch folders. Approve as written (recommended) or keep. On approval, recheck each path against
  the inventory, remove exactly that list, and add a "Removals done" section to the retention note. The Round 31 close-out thread asked Agam and acts on the answer (it stays open for that); the answer does not block
  Round 32.

### Next steps (Round 32 thread)
1. Pick-up (protocol step 1) in a new worktree on a new branch `round32` from `origin/jackdaw-rust-upgrade` (main is the
   same commit); `uptime -s` on both machines; nothing should be running.
2. Phase 0 joins on Linux (no games), then the pre-registration from `round32/lever_decision.md` with expected disk use,
   its own Sol + Opus plan council and freeze (protocol step 2).
3. Build under pstack poteto-mode (capture fields, the decision-state artifact, Round 32 LHF admission, identity
   tooling), fresh Sol code review, then the identity batch, Phase 1 (Mac when idle and on AC), and Phase 2 only for
   classes passing the Phase 1 gate.
4. Coordinate Mac time with the shop26 Stage C thread (Mac-claim rows).

### Machines and standing instructions
- Mac when idle and on charge (pmset AC line + Mac-claim row; on battery ask Agam with a 5-minute timer, else Linux);
  Linux for identity checks and fallback; deletions only with Agam's path-list approval; times in SGT; joker reorder
  never drops; AO2 out of the baseline; Sol + Opus council decides moves; pstack poteto-mode for code; new threads
  Opus 5.5 high; every sub-agent at high effort. Linux Python `~/.cache/jdvenvs/py-rust023/bin/python`; Mac
  `~/personal_projects/balatro_rl/.venvs/py-rust023/bin/python`. On the Mac three minimum tests fail for known,
  pre-existing reasons (two Linux-only Round 30 fixtures; the Round 29 pin-archive test's Linux layout).
- Round 31's own close-out thread left: Linux `archive/round31/` (linux_tmp only) and the `round31-notes` worktree
  (branch round31, merged; not on the removal list).

# (earlier header) Handoff (updated 24 Nov 2026 about 10:25 SGT [header said 10:55; corrected, log row 1160], by the Round 31 LD thread; pilot done, verdict "adopt nothing"; close-out next)

## Current: Round 31 (LD, the last-hand dig): verdict ADOPT NOTHING by the frozen rule; close-out (protocol step 7) next
- **Pre-registration:** `rust_port/round31_plan.md` v3 FROZEN (sha256 9999c71a...) + `round31/amendment_A1.md`.
  Campaign log `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (Round 31 rows 23-24 Nov).
- **Build:** scripts `ld_rule.py`, `round31_check.py`, `round31_dispatch.py`, `round31_lists.py` and tests; code
  review r5 PASS (`advisor/round31_code_review_sol_r{1..5}.md`), merged to round31 (c268e5012); run head `c236e8c12`
  (plus a test-only fix to the Round 30 golden test; `round31/build_report.md` "Mac minimum tests").
- **Stage F: all pass, closed** by a fresh Sol review (`advisor/round31_stageF_sol.md`, CLOSE). Report
  `round31/facts/stageF.md` (F7 engine/power; F1/F2/F4 tests; F3(a-b) `facts/stageF_F3ab.md`, no exclusions; F6
  shadow 467/467, F3(c) 334/334; F5 p99 0.109 s; F8 smoke 36/36, R = 5.56 h, receipt c9ed0b4f...).
- **Stage P pilot (Mac, 05:48-10:15 SGT 24 Nov, 4.45 active h, no pauses): complete, stops 1-9 clear.** Report
  `round31/facts/stageP.md`, data `facts/pilot_check.json`, go rule `facts/go_rule.py` / `go_rule.out`. 1,245 trigger
  games, 3,377 LD discards, 9 saves, 26 blinds gained, 0 wins gained, 0 paired losses, Ante 8 Boss 0/152; deal-level
  blinds mean 0.00867 (sd 0.117). Go rule: (a) H = 25.33 h > 16 at base and every sensitivity; (b) 0 net wins < 9.
- **Verdict council r1** (fresh Sol + Opus, `advisor/round31_verdict_{sol,opus}_r1.md`): both AGREE. **Adopt
  nothing.** Round 31 closes with its facts and pilot readouts. The offer collection goes to a separate shop-records
  facts pass (both seats recommend it as the next experiment; Opus: scope it to the Ante 7-8 Boss scoring gap; drop
  further LD variants). LHF2RR78AOa4 stays the baseline.
- **Heartbeat:** deleted (scheduled-task:55128d66...). **Nothing running** on either machine. The Mac is free (shop26
  Stage C thread told).

### What the close-out thread does (protocol step 7)
1. AGENTS.md "After every training run": data rows (export scripts; the CSVs are the only place numbers live), lab
   notebook entry (next number after 70; plain language; the primer section that explains it), results page rebuild
   and republish (URLs in README), README row; give Agam the published URLs.
2. Failure analysis and next hypothesis: start from the council notes (U/need at the Ante 8 Boss median 0.23 vs 0.61
   in saved games, per Opus; check it before using it). Propose the shop-records facts pass as the next experiment
   with its hypothesis; it goes to its own Sol + Opus council.
3. show-me-your-work trail audit and an independent fresh-Sol trail review with an "Attention" section.
4. Storage step: `round31_dispatch.py merge` on the pilot out, then `scripts/ao_check.py` and
   `scripts/finalize_panel.py` on the merged panel (plan section 4: treat the cells as one panel; never feed one cell
   alone), and finalize the shadow and smoke outs too if the tools accept them. Pilot out about 245 MB, shadow 87 MB,
   smoke 7 MB, all on the Mac only under `~/personal_projects/balatro_rl/jobs/round31/out/`. Write
   `rust_port/round31/retention.md`; second-copy Mac-only files to Linux `~/balatro_backup/from_mac/round31/` (explicit
   list, sha256); move kept files to `archive/round31/` on the Mac; `scripts/disk_report.py` into the close-out row.
5. Removal request: a path list in `retention.md` (Mac `jobs/round31/{run,out,*.sh}`, Linux round31 worktrees no
   longer needed); **remove nothing until Agam approves it.**
6. Merge round31 into jackdaw-rust-upgrade and main (plain merge), pull the main checkout so the site serves the new
   page; update this handoff; launch the next experiment's thread (Opus 5.5 high) per step 8.

### Open owner decisions
- None now. The close-out's removal list will need Agam's approval.

### Machines and standing instructions
- Mac when idle and on charge (pmset AC line + Mac-claim row; on battery ask Agam with a 5-minute timer, else Linux);
  Linux for identity checks and fallback; deletions only with Agam's path-list approval; times in SGT; joker reorder
  never drops; AO2 out of the baseline; Sol + Opus council decides moves; pstack poteto-mode for code; new threads
  Opus 5.5 high; every sub-agent at high effort. Linux Python `~/.cache/jdvenvs/py-rust023/bin/python`; Mac
  `~/personal_projects/balatro_rl/.venvs/py-rust023/bin/python`. On the Mac, three minimum tests fail for known,
  pre-existing reasons (two Linux-only Round 30 fixtures; the Round 29 pin-archive test expects the Linux
  `archive/round27/from_mac` layout).
- The Mac's shop13c `manifest.json` files live in `archive/jru/shop19_work/aov/runs/...` (finals in shop20_work).

# (earlier header) Handoff (updated 23 Nov 2026 about 22:00 SGT, by the Round 30 close-out thread; Round 30 closed; Round 31 lever chosen)

## Current: Round 31 (LD, the last-hand dig): lever chosen by the council; next is the facts plan (protocol step 2)
- **Lever:** `rust_port/round31/lever_decision.md` (read first). When LH v2 or LHF's plain path faces its last hand
  with a legal discard and its search scores every play at zero, it discards first. Council r1-r3
  (`advisor/round31_lever_{sol,opus}_r{1,2,3}.md`): r3 Opus AGREE, Sol DISAGREE on one blocking point (The Hook is
  disabled in the score previews, so the preview does not bound the live score), so the more conservative option was
  taken: the r3 text (`round31/lever_brief_r3.md` items 1-7) with Sol's item 1 and 4 replacements and Opus r3's
  facts-plan checks, all written out in `lever_decision.md`.
- **Exposure (spent 980000-980999, both seats recounted):** 1,245 of 3,000 baseline games end on this state outside
  the LHF hidden path, all 152 Ante 8 Boss triggers among them (before the stricter Hook / score-roll bound, which
  removes more). Central forecast about 2.6 extra wins in 3,000 (+0.09 points); go gate 9 net wins in the pilot, so
  the likely outcome is "adopt nothing, then the shop-records capture". The pilot measures the Ante 8 Boss save rate.
- **Plan shape to pre-register:** facts stage (legality, public-only inputs, the upper bound incl. The Hook and money
  rolls, cost limit) -> one spent-deal pilot (cap 8 active Mac h, start only if the reprice is about 7 h or less,
  complete pilot required) -> fresh test only on both blinds power within 16 h and 9 net wins (2 copies, none negative);
  fresh deals from 983000 upward (guard lifted for exactly that range in the Round 31 build); wins a declared
  secondary; offer log after an on/off identity check.
- **Baseline:** LHF2RR78AOa4 (unchanged by Round 30). **Nothing running.** No heartbeat (arm one before a long unit).

## Round 30 (DC): CLOSED (stopped at Stage A, S2)
- Entry 70, results card, README row; trail audit and Sol trail review applied; storage done on both machines
  (`round30/retention.md`; nothing removed). See the section below for detail.

### Open owner decisions
- **Round 30 removal list** (`round30/retention.md`, "Removal request"; Linux job copies and seven worktrees about
  37 GB nominal, Mac `jobs/round30/` and `/tmp/round30_rescan/` about 4.4 GB): approve as written (recommended; every
  file has a checked archive copy, and a second copy on the other machine where it existed on one only) or keep. On
  approval, remove exactly that list and add a "Removals done" section to the retention note.

### Next steps
1. Round 31 thread: pick up (protocol step 1), then the facts plan from `lever_decision.md` with its own Sol + Opus plan
   council and freeze (protocol step 2), then the build under pstack poteto-mode.
2. Coordinate Mac time and deal blocks with the shop26 Stage C thread (its draft section 8; it avoids 980000-980999).

### Machines and standing instructions
- Mac when idle and on charge (pmset AC line + Mac-time claim row); Linux for identity checks and fallback; deletions
  only with Agam's path-list approval; times in SGT; joker reorder never drops; AO2 out of the baseline; Sol + Opus
  council decides moves; pstack poteto-mode for code; new threads Opus 5.5 high. Linux Python
  `~/.cache/jdvenvs/py-rust023/bin/python`. The two Linux-only Round 30 test fixtures (test_round30.py:700, 773) still
  fail on the Mac.

# (earlier header) Handoff (updated 23 Nov 2026 about 21:24 SGT, by the Round 30 close-out thread; close-out done except the Mac storage half; Round 31 lever council r1 running)

## Current: Round 30 (DC) CLOSED (stopped at Stage A, S2); Round 31 choice-of-lever council round 1 running
- **Round 30 result:** H_A -0.0357 blinds before the Ante 8 Boss per deal [-0.0664, -0.0049]; S2 fired; LHF2RR78AOa4
  stays the baseline; 983000-985999 and 953000-955999 released unplayed (the `ROUND30_RESERVED` / `ROUND30_HELD`
  refusals stay in `scripts/rust_scripted_shop.py`; a plan that takes either block lifts the guard in its own reviewed
  build; Sol trail review: acceptable).
- **Write-up done:** lab notebook entry 70 (`round30-dc-stop`; entry 69 has a superseded pointer), Round 30 results
  card, README row, `scripts/round30_closeout.py` -> `round30/closeout/closeout_facts.json` (failure analysis; all 52
  rerolls match a `get_new_boss` replica; the 23-of-34 concentration recurs in the replica and is unexplained).
  Merged into jackdaw-rust-upgrade and main (6ae464046 or later); main checkout pulled, tailnet pages live.
- **Trail:** `round30/trail_audit.md` (Opus child; 3 wrong claims + 1 missing row, correction rows appended) and the
  fresh Sol trail review `advisor/round30_trail_review_sol.md` (NEEDS FIXES, S2 stands; all four blocking items
  applied verbatim after checks; log rows of 23 Nov about 13:50Z).
- **Storage: done on both machines** (Mac side 21:55 SGT): archives `archive/round30/` on Linux (229 files) and the Mac
  (161), one-machine files second-copied (16 Mac-only to Linux `~/balatro_backup/from_mac/round30/`, 84 Linux-only to
  Mac `~/balatro_backup/from_linux/round30/`), lists in `notes/decisions/disk/backup/round30/`. Nothing removed. The
  complete removal request (Linux about 37 GB nominal, Mac about 4.4 GB) is in `round30/retention.md`, waiting for Agam.
- **Round 31 lever council:** r1 no pass (same lever, last-hand dig; designs differ); r2 brief `round31/lever_brief_r2.md`; seats running as T3 delegated tasks (Sol gpt-6.2-sol
  xhigh priority; Opus claude-opus-5-5 high); outputs `advisor/round31_lever_{sol,opus}_r{1,2}.md` (Sol r2 DISAGREE on synthesis items 2-3; Opus r2 pending). Passes on both AGREE,
  at most 3 rounds, else the more conservative option.
- **Heartbeat:** none (nothing long-running). **Nothing running** on either machine except the two council seats.

### Open owner decisions
- **Round 30 removal list** (`round30/retention.md`, "Removal request"; Linux job copies and seven worktrees, Mac
  `jobs/round30/` and `/tmp/round30_rescan/`): approve as written (recommended; every file has a checked archive
  copy and a second copy on the other machine where it existed on one only) or keep.

### Next steps
1. Read both council notes; check their numbers; round 2 if they disagree (new delegate_task per seat with the
   earlier findings); log the result; then the Round 31 facts or plan per the agreed lever (protocol step 2), in a new
   thread (Opus 5.5 high) per protocol step 8.
2. On Agam's approval, the removals in `round30/retention.md`, then a "Removals done" section there.

### Machines and standing instructions
- As in the sections below: Mac when idle and on charge (pmset AC line + Mac-time claim row); Linux for identity checks
  and fallback; deletions only with Agam's path-list approval; times in SGT; joker reorder never drops; AO2 out of the
  baseline; Sol + Opus council decides moves; pstack poteto-mode for code; new threads Opus 5.5 high. Linux Python
  `~/.cache/jdvenvs/py-rust023/bin/python`.

# (earlier header) Handoff (updated 23 Nov 2026 about 21:15 SGT, by the Round 30 run thread; Round 30 STOPPED at Stage A, close-out next)

## Current: Round 30 (DC) STOPPED at Stage A under plan 7.5 S2 (harm); close-out (protocol step 7) not started
- **Plan:** `rust_port/round30_plan.md` v4 FROZEN, amended by A1 (`round30/amendment_A1.md`, reroll as a Python
  scripted step) and A2 (`round30/amendment_A2.md`, sha256 8491f49c..., Stage A timing after the battery pause; council
  `advisor/round30_timing_{sol,opus}_r1.md`; checker change reviewed by Sol r1 NEEDS FIXES, r2 PASS). Campaign log
  `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`, rows tagged Round 30.
- **Run head d75ca286b** (code a821a5a2b + notes). Smoke PASS on the Mac and Linux (`round30/smoke/`; 6 purchases and
  2 rerolls per copy). Mac unit tests 101 passed, 2 Linux-only fixture failures (test_round30.py:700,773 hardcode
  platform 'linux'; fix deferred, test-only).
- **Stage A** on the Mac, W = 12, 599 games, valid evidence (all gates PASS). Paused on battery 16:21-17:57 SGT; A2
  subtracts that pause from the 12 in-flight games (t 122.4 s, not 252.2). Readout `round30/stageA/stageA.json`
  (ff7da44a), sizing record `sizing.json` (72166bda, go false, unused), checker log `stageA_check.txt`; run once from
  `jobs/round30/checker` at 9c0f6be65 with `--build-head d75ca286bc3dd9e51b9c45524028dd91b26a05ed`.
- **Result:** H_A = -0.0357 blinds before the Ante 8 Boss per deal [-0.0664, -0.0049], per copy -0.003 / -0.040 /
  -0.064, so **S2 fires**. S1 clear (R_c 14 / 16 / 22), S3 clear (1.84 active h; region would have been council,
  N 950, T 16.4 h). W_A (in-sample, descriptive) +0.0013 [-0.0024, +0.0050]; rerolled games 12 gained / 1 lost,
  kept-boss buyers 2 gained / 9 lost. Purchase cost: Ante 8 cash 77.3 vs 88.8, interest 1.24 per buyer.
- **Verdict council PASS** (Sol and Opus AGREE STOP, `advisor/round30_verdict_{sol,opus}_r1.md`): Round 30 closes, no
  Stage B, **LHF2RR78AOa4 stays the baseline**, **983000-985999 and 953000-955999 released unplayed**, the A1 hold on
  `native/` and `V2_SOURCES` lifted, no honesty-5 reminder needed. Failure analysis: the $10 purchase's early-ante cost
  (Opus: -82 of -107 blinds from Ante 4 buys), not the reroll; a late-only DC keeps about 27 of 52 rerolls, about +0.2
  points, below the +0.3 gate; both seats lean to another lever. Opus open item: replacement bosses look skewed toward
  the deadly three (23 of 34 rerolled deals; Leaf 4/34); check against the engine's boss replica before any DC variant.
- **Heartbeat:** deleted (scheduled-task:227798d2). **Nothing running** on either machine. Mac idle (shop26 told).

### Open owner decisions
- None.

### Next steps (protocol step 7, then step 8 / a lever council)
1. Write-up per both verdict files' close-out items: lab-notebook entry (entry 69 update or entry 70), in plain words;
   honesty condition 4's wins by final boss with rerolled games apart (by-boss arrivals unpaired across arms; Ante 8
   cash gap compares different game sets); disclose A1.7 (facts-stage premise error) and A2 (battery pause); the
   battery-pause lesson. Data rows in `data/` via the export scripts if a Round 30 export applies (descriptive Stage A).
   Rebuild and republish the results page and notebook, give Agam the URLs (README).
2. README results row; failure analysis and next hypothesis (protocol 6.4 / AGENTS.md step 4).
3. show-me-your-work audit and an independent trail review with an "Attention" section.
4. Storage: `scripts/finalize_panel.py` already ran on every out (smoke and Stage A, Mac copies); write
   `notes/decisions/rust_port/round30/retention.md` (models: shop13c finals unchanged; outs on the Mac
   `jobs/round30/out/*` and Linux `jobs/round30/{out,from_mac}`; checker worktree `jobs/round30/checker`; their sha256
   lists); copy what git cannot carry to the other machine (explicit list, sha256); move kept files to
   `archive/round30/`; removals of `jobs/round30/` copies, child worktrees (round30-trackD, round30-trackS, the T3 child
   worktrees of the build, reviews, rescan and A2) and the Mac `/tmp/round30_rescan/` go to Agam with a path list
   first. Print `scripts/disk_report.py` into the close-out row.
5. Then the next lever council (Sol + Opus) for Round 31, with Round 30's failure analysis and Opus's boss-skew item.

### Machines and standing instructions
- Mac when idle and on charge (pmset AC line + Mac-time claim row per launch); Linux for identity checks and fallback.
  Deletions only with Agam's path-list approval. Times in SGT. Joker reorder never drops. Sol + Opus council decides
  moves. pstack poteto-mode for code. New threads Opus 5.5 high. Linux /tmp was cleared of one stale session folder on
  Agam's approval (23 Nov); if tool output fails with EDQUOT, route output through /dev/shm.

# (earlier header) Handoff (updated 23 Nov 2026 about 15:15 SGT, by the Round 30 continuation thread; mid-experiment hand-off)

## Current: Round 30 (DC) BUILT and merged; next is the smoke, then Stage A (no Round 30 game played yet)
- **Plan:** `rust_port/round30_plan.md` v4 FROZEN (sha256 8484b832378d457716ec7322639f768cb6d87efd602bf3011dd0f0c02a8f1280,
  commit f6b0baa46) **as amended by A1** (`rust_port/round30/amendment_A1.md`, IN EFFECT, sha256 33b514f4..., commit
  cb790190b; A1 wins where they differ: the reroll is a Python scripted step in `scripts/dc_rule.py`; tests D1-D7b).
  Campaign log `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (rows tagged Round 30).
- **Build:** merged into round30, jackdaw-rust-upgrade and main (merge 94c6d7dd5 or later; build branch
  `t3/round30-shop-build` a821a5a2b). Built by Opus children under poteto-mode; fresh Sol code review r1-r3 (`advisor/
  round30_code_review_sol_r{1,2,3}.md`), three fix rounds; fix round 3 checked by this thread (review rounds exhausted).
  Tests: combined test_round30 + test_round30_check + test_ao_rule + test_round29 = 185 passed; integrity: no diff since
  f6b0baa46 to native/, V2_SOURCES or the A1.5 files; obs v2 digest 7d6e2895. **Read `rust_port/round30/build_report.md`**
  (item-to-file map, deviations, and the "Command changes for the thread" in Fix rounds 1-3) before any launch.
- **Freeze-time rescan of 983000-985999: PASS** (`round30/facts/block_rescan_freeze.md`).
- **Deals:** 983000-985999 reserved for Round 30 (Stage B); 953000-955999 held (second block, only under plan 7.6 (ii)
  after a dated amendment with its own Track D rescan: command in build_report "Fix round 3"); smoke and Stage A replay
  spent 980000-980999 under `--round30-production smoke|A`; probe 988006 used.
- **Machines:** Mac back online and on AC (owner, relayed 23 Nov; checked 12:22 SGT idle). Linux is the smoke's identity
  partner and the checker. **No `native/` or `V2_SOURCES` change may land on round30, jackdaw-rust-upgrade or main until
  Round 30 closes** (shop26 Stage C agreed, 7d6e3db09).
- **Heartbeat:** none armed. Arm one (T3 `schedule_task`, bound to the new thread, about 2 h) before the first long unit.
- **Nothing running** on either machine.

### Open owner decisions
- None. Round 29, Round 27 and Round 28 removals were approved and done (23 Nov; each `retention.md` "Removals done").

### Next steps, in order (plan 7.1-7.6, 9; A1.6)
1. **Job copies** per `notes/decisions/disk/move_home.md` from the pushed merged head (Linux and Mac `jobs/round30/run`;
   models by explicit copy with sha256: shop13c finals 164f0d2c / e0a25f7e / 68de30e4 and their manifests).
2. **Smoke (plan 7.1 + A1.6), once, on the Mac and on Linux:** the committed smoke list `round30/lists/` (24 games,
   6-game ranked extension only if a copy lacks a purchase or a reroll); each run with its own empty
   `BALATRO_CRASH_DIR`; `rust_shop_panel.py --round30-production smoke ...` (see build_report for flags and manifest);
   Mac launch rules: `ssh mac 'pmset -g batt'` AC line in the launch row, idle check, `scripts/machine.py` sizing, a
   Mac-time claim row for the shop26 thread. Then on Linux `round30_check.py smoke` with one `--crash-dir` per out (and
   `--extension-admission` if played). PASS writes the smoke receipt.
3. **Stage A (plan 7.2-7.5) on the Mac**, about 2.5 h: treatment list (533), control rerun (36), skip check (30), with the
   smoke receipt; then `round30_check.py stage-a --smoke-receipt ... --wall-seconds ... --active-hours ...`; S1-S3 stop
   rules; the sizing record (7.6, exact M). W_A is in-sample and never read for sizing or a council.
4. **Route by 7.6:** launch region -> Stage B after the logged sizing record and the honesty-5 owner reminder (a
   plain-words note to Agam, logged, before the first Stage B game); council region -> Sol + Opus council with the
   sizing record only; stop region -> close with Stage A's descriptive result.
5. Interim lab-notebook update (entry 69 or a new interim entry) once results arrive, at least daily (protocol 6.1).

### Known items for close-out
- `/tmp/round30_rescan/` left on the Mac by the rescan child (removal needs Agam's approval).
- Child worktrees of this round (round30-trackD, round30-trackS, the T3 child worktrees of the build, review and rescan).

# (earlier header) Handoff 23 Nov 2026 about 10:25 SGT, by the Round 30 continuation thread

## Earlier: Round 30 (DC) plan FROZEN; build (superseded by the section above)
- **Experiment:** Round 30, DC: arm **LHF2RR78DCAOa4** (LHF2RR78AOa4 + `dc=True`, `ao=True`) vs **LHF2RR78AOa4**, the three
  shop13c finals +ov2, greedy. The rule buys Director's Cut at the first shop visit entry of an ante offering it with
  `dollars_in >= 35`, before the network and RR; at the Ante 8 Boss select it pays $10 to reroll Violet Vessel, Amber
  Acorn or Crimson Heart; Retcon masked; the Director's Cut obs bit hidden from the network (frozen; diagnostic logged).
- **Plan FROZEN:** `rust_port/round30_plan.md` v4, sha256 8484b832378d457716ec7322639f768cb6d87efd602bf3011dd0f0c02a8f1280,
  commit f6b0baa46. Council r1 and r2 both DISAGREE (all items applied), r3 Opus AGREE and Sol DISAGREE on one item whose
  text was applied verbatim (`advisor/round30_plan_{sol,opus}_r{1,2,3}.md`; plan sections 15-17).
- **Deals:** **983000-985999 reserved for Round 30** (Stage B; LHF2RR78AOa4 and LHF2RR78DCAOa4 only). **953000-955999 held
  for Round 30** (second block, used only under plan 7.6 (ii) after a dated amendment with its own Track D check; no
  play before). Smoke and Stage A replay spent 980000-980999 (Round 29's played block) under Round 30 routes only;
  981000-982499 stay Round 29's. Probe deal 988006 used. shop26 Stage C told (its draft avoids all three).
- **Design in one paragraph:** smoke 24 games on the Mac and Linux; Stage A on 980000-980999 against the archived Round
  29 LHF world (533 purchase-qualified games + 36 control reruns + 30 skip checks, about 2.5 Mac h; stops S1 rerolls
  below half of 13/13/25 or zero, S2 harm on blinds before the Ante 8 Boss, S3 cost); sizing N_sized =
  ceil(7.85 x (1.10 s_A)^2 / 0.009727^2) offered deals; launch region N <= 1,200 and T <= 16 h (budget filled to 16 h),
  council region N <= 2,440 and T <= 30 h, else stop; Stage B on offered deals of 983000-985999 (F1 list screen, 1-in-40
  screen check in both arms, floor 20 per block), primary deal-paired win difference, HARM guard on blinds before the
  Ante 8 Boss, reroll exposure floor.
- **Power (planning):** realistic N likely 950-1,450 offered deals, 15-23 Mac h (the AOV precedent flips wins at 2.64%
  of redeeming games; checked); power at a net +0.30 points about 56%.
- **Branch:** `round30` (worktree `~/.t3/worktrees/balatro_rl/round30-notes`), merged into `jackdaw-rust-upgrade` and
  `main` at the freeze.
- **Heartbeat:** none yet. Arm one before the first long unit (Stage A).
- **Nothing running** on either machine.

### Open owner decision
- None from Round 30. The Round 29 removal list was approved by Agam and the removals are done (23 Nov about 10:24 SGT,
  commit ed7163e83, `round29/retention.md` "Removals done"). The Round 27 and Round 28 cleanups were approved by Agam
  on 23 Nov and done (about 13:35 SGT; `round27/retention.md` and `round28/retention.md` "Removals done").

### Amendment A1 (in effect) and the build
- **A1** (`rust_port/round30/amendment_A1.md`, sha256 33b514f4..., commit cb790190b; council PASS r2, Sol and Opus AGREE):
  the reroll is a Python scripted step in `scripts/dc_rule.py`, not a `native/` change (the panel games never run on
  `native/`, and the obs v2 digest covers `native/` and `V2_SOURCES`). Tests D1-D7b. No `native/` or `V2_SOURCES` change
  may land on round30, jackdaw-rust-upgrade or main until Round 30 closes (shop26 Stage C told; its draft agrees,
  7d6e3db09).
- **Build v1** stopped correctly before any edit (`round30/build_report.md`, prototype `round30/build_stop/`).
  **Build v2** running (T3 delegate_task, Opus 5.5 high, worktree from round30 9d33d6b52, brief
  `round30/build_brief.md` v2). **Freeze-time rescan** of 983000-985999 running (brief `round30/rescan_brief.md`).

### Next steps, in order
1. **Freeze-time rescan** of 983000-985999 with the Track D method on both machines (plan 8.1), logged before any Round
   30 game; explain every new hit (today's Round 30 notes, reviews, entry 69, shop26 draft, the log) in the log row.
2. **Build** (plan section 11) by an Opus 5.5 high child in its own worktree under pstack poteto-mode: the scripted-only
   RerollBoss route in `native/` (sequenced with shop26 Stage C's `native/` change; clean-clone regression and golden
   records), `scripts/dc_rule.py`, the ARMS entry and hooks, Round 30 routes and reservations, `boss_list.py`
   substitutions and lists for 983000-985999, `finalize_panel.py`, `round30_check.py`, `tests/test_round30.py`,
   `ROUND30_*` constants in `tests/test_ao_rule.py`. Then the fresh Sol code review (at most 3 rounds, convergence rule),
   minimum tests, the smoke at the final code.
3. Arm the heartbeat, then Stage A on the Mac (idle and on AC), the sizing record, and Stage B per plan 7.6.
4. Owner reminder (honesty condition 5) before the first Stage B game.

### Machines and standing instructions
- As in the section below (Mac when idle and on charge; Linux for identity checks and fallback; size from
  `scripts/machine.py`; Sol + Opus council decides moves; deletions only with Agam's path-list approval; times in SGT;
  joker reorder never drops; AO2 out of the baseline; pstack poteto-mode for code).

# (earlier header) Handoff 23 Nov 2026 about 08:05 SGT, by the Round 30 thread

## Earlier: Round 30 (DC) Stage F DONE (superseded by the section above)

- **Experiment:** Round 30, **DC**: a scripted rule that buys the Director's Cut voucher at the first shop visit entry
  of an ante offering it with `dollars_in` >= $35 (before the network and RR act), then pays $10 to reroll the Ante 8
  Boss at blind select when it is Violet Vessel, Amber Acorn or Crimson Heart. Arm **LHF2RR78DCAOa4** against the
  baseline **LHF2RR78AOa4** (shop13c_s1-s3 finals +ov2, greedy); AO kept; never buys Retcon.
- **How it was chosen:** lever council (Sol gpt-6.2-sol xhigh priority + Opus claude-opus-5-5 high) PASS r2
  (`rust_port/advisor/round30_lever_{sol,opus}_r{1,2}.md`; briefs `rust_port/round30/lever_brief{,_r2}.md`): option (c),
  one facts stage checking DC with a bounded Ante 7-8 trace. Honesty ruling (both seats): honest under five conditions
  (`round30_lever_opus_r2.md` "Ruling on honesty"): public information only; engine reroll matches the Lua; never
  buys Retcon; wins reported by final boss with rerolled games shown separately; owner told before any fresh game
  (told in the thread's reply of 23 Nov; log row "owner notice").
- **Stage F plan FROZEN:** `rust_port/round30/facts_plan.md` v3, sha256 a3a4c773171c66f6fa008964a60876a0dd85e781b456b2f0004378c0b5d7b545,
  plan council PASS r3 (`advisor/round30_factsplan_{sol,opus}_r{1,2,3}.md`). Section 4 holds the go-forward rule and
  the **Stage A defaults**; section 2 F2 items 6-8 are DC-plan build items.
- **Track D results** (`rust_port/round30/facts/trackD.{md,json}`, f1/f2/f4 json, `f4_games.tsv`, voucher lists): all
  PASS. Candidate block **983000-985999** unplayed and unreserved (recorded unreserved; the DC plan reserves it at its
  freeze). F1 engine = replica on 34,400 cells; all 12,917 shop19 probe visit entries match (rechecked by the thread
  from the Mac originals); 0 skips and 0 redemptions in Round 29 Stage B. Director's Cut offered on **40.67%** of
  candidate deals. F2 items 1-5 PASS on probe deal 988006 (real engine mask and env_step). **F4 gate +0.396 points**
  (in-sample +0.39555, Round 27 sensitivity +0.48827); 533 of 3,000 games buy, 51 reroll, predicted rerolls per copy
  **13 / 13 / 25** (recomputed by the thread from the archive: same 51 games). **Narrow:** a deal bootstrap puts
  13% of resamples below +0.3. F4 is gross: 482 of the 533 purchases never reach a reroll, so the net effect is below
  +0.40. The forecast is now **at most +0.40 points gross**, not +0.5.
- **Track S results** (`rust_port/round30/facts/trackS{.md,.json,_candidates.md}`): no candidate passes section 3;
  closes as a facts note for shop26 Stage C and the learning lane. Ante 7 Big losses lack scoring power (best hand
  median 23% of target vs 45% for clears); losses and clears enter alike in hands, discards, jokers and cash; 146 of
  154 losses with discards left had LH's last-hand estimate at 0 (depth-2, 8 draws, no discards in the rollout).
  Records gap: no shop offer lists and no pre-action snapshots.
- **Branch:** `round30` (worktree `~/.t3/worktrees/balatro_rl/round30-notes`), head pushed; Track D and Track S
  branches merged into it. Not yet merged into `jackdaw-rust-upgrade` or `main`.
- **Heartbeat:** none armed (no long unit has run in Round 30). Arm one before the first Stage A unit.
- **Nothing running** on either machine (Mac idle on AC at the start of Round 30).

### Open owner decision
- **Round 29 removal list** (`rust_port/round29/retention.md`, "Removal request"): Linux `jobs/round29/{run,out,logs,
  stageB}` and `~/.t3/worktrees/balatro_rl/round29-sched`; Mac `jobs/round29/{run,out,panel,stageB,stageA.sh}`; about
  12.6 GB nominal; nothing on it is a last copy. Options: approve as written (recommended) or keep. Asked again in the
  Round 30 thread; no answer yet. Round 27 and Round 28 cleanups also unanswered.

### Next steps, in order
1. **Interim lab-notebook entry for Round 30 within the day** (owner's view): the lever choice, DC in plain words,
   the honesty ruling, Stage F results with the narrow F4 pass and the "at most +0.40 gross" forecast; republish;
   merge `round30` into `jackdaw-rust-upgrade` and `main` (plain merge), pull the site checkout.
2. **Power check at the F4 value before drafting.** The frozen default sizes power at min(+0.5, F4) = +0.396 within 16
   active Mac hours. Rough: within-offered-deal sd 0.13 (Opus r2) and the 40.7% share give about 1,400 offered deals,
   about 20 Mac hours with both arms; if only the ~44% of offered-deal games that buy can diverge, sd nearer 0.09 gives
   about 660 offered deals, about 9-10 h. Stage A measures the real spread. If the projection exceeds 16 h, the plan
   council chooses explicitly: Opus r2's 30-hour ceiling, a stratified design, or the mechanism readout (Ante 8 Boss
   win rate by arm on listed-boss deals) as the stated fallback.
3. **DC Stage A plan** (own Sol + Opus plan council and freeze; protocol step 2), starting from facts_plan.md section 4
   rule 2 defaults: spent deals 980000-980999, control reused after a sampled identity check on the new route; reroll
   stop at half of F4's per-copy prediction (about 6 / 6 / 12) or zero; harm on blinds before the Ante 8 Boss;
   purchase cost a named readout; all carried requirements in section 4.2 (Retcon masked, screen-negative sampling,
   live offer/skip/tag/redeem logging, original and selected boss logged, Round 30 LHF admission). The council
   recomputes Track D from the files in its brief (no separate Sol result round for Stage F: no run, mechanical gate;
   logged).
4. **Build** (pstack poteto-mode, Opus 5.5 high): the scripted-only RerollBoss route in `native/` (never in the
   network mask; Boss-on-deck only; clean-clone regression), the DC arm with `ao=True` and its route constant added to
   `tests/test_ao_rule.py`'s scan, F2 item 7 readers, F2 item 8 (owned-voucher bit; needs live decision states), the
   smoke in F2 item 6.
5. Coordinate the Mac with the shop26 Stage C thread (mcp:launch:98f2476db24aad35acc8a44bc495b48adfbe99669ddf609851796f7e364edffa;
   steered 23 Nov with the Track S note and Round 30's likely Mac window).

### Machines and standing instructions
- **Unusual on the box:** Round 30 worktrees `round30-notes`, `round30-trackD` (its ignored `jobs/round30_trackD/` holds
  the copied shop19 probe records `shop19_full2/` and the block-scan outputs `block_scan/`, 4.2 MB; record them in
  Round 30's retention note), `round30-trackS`. The Round 29 worktrees listed in the section below are unchanged.
- **Machines:** the Mac when idle and on charge (AGENTS.md); Linux for identity checks and fallback. Size workers from
  `scripts/machine.py` or disclose why not.
- **Standing:** AGENTS.md (Sol + Opus council decides moves; deletions only with the owner's path-list approval; times
  in SGT; new threads Opus 5.5 high; pstack poteto-mode for code; joker reorder never drops; AO2 out of the baseline
  until its test). Linux Python `~/.cache/jdvenvs/py-rust023/bin/python`.

# (earlier header) Round 29 trail-fix child, 23 Nov 2026 about 04:40 SGT

## Earlier: Round 29 (LHF) CLOSED, HELPS on blinds; LHF2RR78AOa4 is the baseline; next is a choice-of-lever council for Round 30
- **Experiment:** Round 29, LHF. LH v2 also plays the four face-down-card bosses (The Wheel, The House, The Mark, The
  Fish) at Antes 4-7 from public information. Arm LHF2RR78AOa4 against LH2RR78AOa4, the three shop13c finals +ov2,
  greedy. Pre-registration `rust_port/round29_plan.md` (frozen 21 Nov, sha256 e7e6a836...) and amendment A1 (all Stage B
  chunks on the Mac). Campaign log `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (rows tagged Round 29).
- **Verdict HELPS on blinds; LHF2RR78AOa4 is the baseline.** Both verdict council seats agreed (Sol r1 and Opus r1,
  `rust_port/advisor/round29_verdict_{sol,opus}_r1.md`). The Stage B numbers go together: **P = +0.153 blinds per deal
  [+0.108, +0.197]; 105 vs 104 wins in 3,000 games; 8 gained / 7 lost; win difference +0.0003 [-0.0022, +0.0029]
  per game.** The win-rate effect is unresolved: in points of win rate, +0.03 [-0.22, +0.29]. Keep the win interval
  next to every Stage B estimate and next to the baseline decision.
  Readout `rust_port/round29/stageB/readoutB.json` (sha256 d99bef1c, receipt-bound, never rewritten) and HELPS
  receipt `readoutB.receipt.json` (d6ac05f9); the declared-secondaries supplement `round29/stageB/secondaries.{md,json}`;
  the exported pairs `data/round29_lhf_980000/pairs.csv` (`scripts/round29_record.py check` reproduces the readout).
- **Panel complete (descriptive, outside the verdict):** LHF2RR78AOa4 on 100000-100299, 28 of 900 wins (3.1%) against
  LH2RR78AOa4's 28 of 900; 2 gained / 2 lost. Paired by deal: +0.126 blinds [+0.022, +0.230], win difference 0.000
  [-0.004, +0.004]. `round29_check.py panel` PASS (`round29/panel/panel_check.txt`, receipt
  `panel_check.receipt.json`); rows in `data/jackdaw_0.2.3/` (`shop13c_s{1,2,3}+ov2+shopLHF2RR78AOa4`).
- **Write-up and trail:** lab notebook entry 68 (`round29-lhf-face-down-bosses`), README row, results card;
  `round29/trail_audit.md`; the fresh Sol trail review `rust_port/advisor/round29_trail_review_sol.md` (TRAIL: NEEDS
  FIXES), all fixes applied on branch `round29-trailfix` (not merged by the child; the Round 29 thread merges).
- **Deals:** 980000-982499 stay reserved for Round 29 (plan section 10). 980000-980999 have been played (Stage B);
  981000-982499 are unplayed but still reserved, not free. The pinned code admits LHF only on the Round 29 routes, so
  any future fresh evaluation of LHF (including as a control) needs its own admission in its own plan. Frozen controls
  stay as their own plans specify: an experiment whose frozen control is LH2RR78AOa4 (for example shop26 Stage C's
  pinned code) keeps it unless its own plan is amended.
- **Joker reorder never drops (owner, 22 Nov 00:00 SGT):** every baseline, treatment and evaluation route reorders
  jokers (AO or better); exceptions need Agam's sign-off. AGENTS.md "Joker reorder: never drop it";
  `tests/test_ao_rule.py` (minimum test 5), `scripts/ao_check.py`, and the `finalize_panel.py` refusal.
- **AO2 is not in the baseline.** A dedicated AO2 vs AO test comes first. The shop26 Stage C thread plans it
  (`shop26/stageC_prereg.md` draft: LHF2RR78AOa4 vs LHF2RR78AO2a4, which needs code and its own LHF admission).
- **shop26 Stage C plan FROZEN (24 Nov, about 23:20 SGT):** `shop26/stageC_prereg.md` v3, council r3 Sol + Opus AGREE.
  Arms P, O (AO1 at Antes 1-8 as a free scripted move, owner R2-1) and OT (AO1-consistent copier buy teacher), K0. C1 plays
  971000-971999 and 973000-973999 for every copy; C2-O (939000-939999 + 974000-974999) and conditional C2 (scan
  934000-938999) as frozen; 944000-949999 stays for the separate AO2-vs-AO test. Next: the build on its own branch; no
  Mac job before its acceptance checks and a `mac-claim` row.
- **Heartbeat:** no Round 29 heartbeat appears in the T3 scheduled-task list (checked 23 Nov about 04:30 SGT; only two
  old disabled tasks are listed). The campaign log's last heartbeat mention is "re-enabled" at the second resume
  (22 Nov); it records no deletion. Nothing is running for Round 29 on either machine.
- **Storage:** archives `archive/round29/` on both machines (Linux 824 files, Mac 972, sha256 checked), second copies
  in `~/balatro_backup/from_{mac,linux}/round29/`, lists in `notes/decisions/disk/backup/round29/`;
  `round29/retention.md`.

### Open owner decision
- **Round 29 removal list** (`rust_port/round29/retention.md`, "Removal request"): Linux `jobs/round29/{run,out,logs,
  stageB}` and `~/.t3/worktrees/balatro_rl/round29-sched`; Mac `jobs/round29/{run,out,panel,stageB,stageA.sh}`; about
  12.6 GB nominal (the Mac APFS clone frees less); nothing on it is a last copy. Waits for Agam's approval. Options:
  approve the list as written (recommended: every file has a checked second copy), or keep it. The Round 27 and
  Round 28 cleanups are not approved either (their lists are in the sections below).

### Next steps, in order
1. The Round 29 thread merges `round29-trailfix` into `jackdaw-rust-upgrade` and `main`, republishes the notebook and
   results page, and launches the next thread (protocol step 8.2).
2. **A choice-of-lever council for Round 30** (Sol + Opus) on the new baseline LHF2RR78AOa4. Inputs: entry 68's
   failure analysis and the Opus verdict note's breakdown (`rust_port/advisor/round29_verdict_opus_r1.md`, Q3): the
   first F fight from the same state (114 saves, 33 new losses); The House as LHF's weakest boss (23 saves against 13
   same-state losses; 3 of the 7 lost wins ended at The House); where the carried games end (20 at Ante 5, 36 at 6, 52
   at 7, 44 reach Ante 8 and 6 win; 14% wins at Ante 8 against 31% for control games reaching it); Amber Acorn, Violet
   Vessel and Crimson Heart ending 157 of the 230 control Ante 8 losses. Present "deck strength at Antes 7-8 limits
   wins" as a hypothesis to test: the deaths show where games end, not why. Candidates named in entry 68: a stronger
   deck by Ante 7 (shop and economy), a boss-aware check at Ante 8, a House refinement.
3. Coordinate Mac time with the shop26 Stage C thread (mcp:launch:98f2476db24aad35acc8a44bc495b48adfbe99669ddf609851796f7e364edffa).

### Machines and standing instructions
- **Unusual on the box:** other Round 29 worktrees on Linux are not on the removal list: the thread's own
  `round29-d0b6d924b04f5652`, `round29-notes`, and the T3 child worktrees of `round29-stageB`, `round29-panel`,
  `round29-secondaries` and this child's `round29-trailfix` (about 4 GB each, clean, heads on origin). The owner or
  the Round 29 thread decides on them.
- **Machines:** the Mac when it is idle and on charge (AGENTS.md machines section and the MacBook power rule); Linux
  for identity checks and as the fallback. Size `--workers` from `scripts/machine.py` or disclose why not (Round 29
  used 12 on the Mac where it printed 8-10).
- **Standing:** AGENTS.md (the Sol + Opus council decides moves; deletions only with the owner's path-list approval;
  times in SGT; new threads Opus 5.5 high; pstack poteto-mode for code; joker reorder never drops). Linux Python
  `~/.cache/jdvenvs/py-rust023/bin/python`.

# (earlier header) Round 29 thread, 23 Nov 2026 about 01:45 SGT

## Earlier: Round 29 (LHF) Stage B VERDICT HELPS, council PASS; descriptive panel PENDING (superseded by the section above)
- **Verdict HELPS** (`rust_port/round29/stageB/readoutB.json`, sha256 d99bef1c; HELPS receipt d6ac05f9): P = +0.153
  blinds per deal [+0.108, +0.197] on 1,000 fresh deals 980000-980999 (20 chunks, all on the Mac), per copy +0.144 /
  +0.167 / +0.147, exposure 391 / 376 / 373 (floor 181), all gates PASS, AO check PASS on all 40 outs.
- **Wins did not move:** 8 gained, 7 lost in 3,000 paired games; win difference +0.0003 [-0.0022, +0.0029] (too few
  games to tell, not "no effect"). The extra blinds come from the Ante 4-7 face-down bosses (first F fight: 114 saved,
  33 newly lost); the carried games mostly die at Ante 7-8. Report the win interval next to P wherever P appears.
- **Council (verdict route) PASS r1:** Sol AGREE, Opus AGREE (`rust_port/advisor/round29_verdict_{sol,opus}_r1.md`).
- **Pending before close-out:** the descriptive 300-seed panel of LHF2RR78AOa4 on 100000-100299 (Mac, run head
  e1bb69cf9, HELPS receipt; `round29_check.py panel` PASS before export; `ao_check.py` on its output); the supplement
  with the three missing declared secondaries (seconds per game, boss-list agreement, Obelisk line); then protocol
  step 7 (data, page, notebook, README, retention; removals only with Agam's approval) and step 8.
- Future fresh evaluations of LHF need their own admission: the pinned code admits LHF only on the Round 29 routes.

# (earlier header) Round 28 thread, 21 Nov 2026 about 18:30 SGT

## Earlier: Round 29 (LHF) to FACTS and PLAN; Round 28 (B1) CLOSED, PILOT STOP (superseded)
- **Round 29 plan FROZEN 21 Nov 2026** (`rust_port/round29_plan.md`, sha256 e7e6a836..., council Sol + Opus r1-r3;
  r3 Opus AGREE, Sol's last blocking text applied verbatim as the conservative option). **Reserved for Round 29:
  980000-982499** (Stage B, LH2RR78AOa4 and LHF2RR78AOa4 only, `--round29-production B`); smoke pairs on 964000-965249
  and Stage A on 966000-966599 under `--round29-production smoke|A` with committed lists. Next: build on branch round29.
- **Owner, 23:25 SGT 21 Nov:** Round 29 smoke, Stage A and Stage B and any Stage C jobs run on the **Mac when idle and on
  charge**, Linux only as identity-check partner or fallback (Round 29 amendment A1: all Stage B chunks on the Mac).
  shop25/round24 job copies removed (approved list only); Round 27 and Round 28 cleanups NOT approved. shop26 Stage C
  planning thread: mcp:launch:98f2476db24aad35acc8a44bc495b48adfbe99669ddf609851796f7e364edffa (planning only; no
  deletion without Agam's approval; Sol on gpt-6.2-sol).
- **Round 29 = LHF**, fixed by Round 28's plan section 8 (`rust_port/round28_plan.md`): LH v2 plays the face-down-card
  boss blinds (The Wheel / The House / The Mark / The Fish) from public information. Its own facts and plan council;
  **no new choice-of-lever council**. Baseline: **LH2RR78AOa4** (shop13c_s1-s3 finals +ov2, greedy). Arm name proposed
  by Opus: LHF2RR78AOa4 (`rust_port/advisor/next_after_round27_opus_r1.md` section 1).
- **Blocking items for LHF's plan council** (Sol r2, `advisor/next_after_round27_sol_r2.md`; Round 28 plan section 8):
  a public unseen pool; no face-down discard identities; a proved deal screen or full controls. Opus r1 notes an
  honesty leak in the earlier by-boss estimate (about 8 points is an upper bound) and three unread premises
  (`structural_combos_v2` on face-down cards, the boss stream in `select.rs`, the remaining-deck list under gate F).
  The honesty contract comes before any build.
- **Machines (owner, 21 Nov):** use the Mac whenever it is idle and on charge (AGENTS.md machines section); re-check the
  machine choice whenever the plan changes how much a stage plays. Linux is free.
- **Deals:** Round 28 reserved 976200-976219 and 977000-979999 for its Stage 2, which never ran: unspent. Round 28 plan
  section 7 lets LHF's plan amend that permission row to reuse them. Spent by Round 28: 963000-963019
  (smokes; the 963020-963059 supplement did not run), 964000-965249 and 966000-966599 (again, replays of spent Round 27 deals).

## Round 28 (B1) CLOSED, PILOT STOP (21 Nov 2026)
- **What:** B1 = RR78 with a $0 reroll floor and $0 trade reserve only where RR78 stops on its cash floor at the last
  shop before the Ante 8 Boss. Stage 1 exact-pair pilot on 388 pairs of spent Round 27 deals (353 floor stops + 35
  skip pairs), Linux, build head 550cda510; Stage 1a identity vs the Mac record 388/388 PASS.
- **Result:** all 9 gates PASS; net flips +1 (2 gained, 1 lost), P1 +0.00018 wins/deal [-0.00043, +0.00079] over 1,850
  deals, exact sign-flip p 1; 21 trades (7/6/8), projected 2.27/1.95/2.59 per copy < 5; **go False -> pilot stop; B1
  not adopted; baseline stays LH2RR78AOa4.** Result council PASS r1 (Sol + Opus AGREE,
  `advisor/round28_result_{sol,opus}_r1.md`). Lesson: the last-shop cash lever has little room (median boss-entry cash
  $27 -> $3 under B1; boss score changed in 96 games, outcome in 3).
- **Write-up:** notebook entry 67 (`round28-b1-last-shop`), `data/round28_b1_stage1/pairs.csv` (+ `scripts/round28_record.py`),
  results card, README row; main at 7f896b7d1. Readout files `rust_port/round28/stage1/`.
- **Storage:** `rust_port/round28/retention.md`; archive `archive/round28/` (Linux) and Mac
  `~/balatro_backup/from_linux/round28/` (128 files, sha256 OK). Heartbeat deleted.
- **Open owner decision (removal path list, nothing unique):** Linux `jobs/round28/run` (git worktree at 550cda510,
  4.1 GB), `jobs/round28/out` (381 MB), `jobs/round28/logs` (100 KB), `~/.t3/worktrees/balatro_rl/round28-main-merge`
  (4.0 GB, merge-only worktree). Asked in the Round 28 thread. Mac Round 27 copies and shop25's list stay open in their
  own threads.
- **Standing owner instructions:** AGENTS.md (council Sol + Opus decides moves; deletions only with the owner's
  path-list approval; MacBook power rule and use the Mac when idle and on charge; times in SGT; new threads Opus 5.5
  high; pstack poteto-mode for code). Linux Python `~/.cache/jdvenvs/py-rust023/bin/python`.

# (earlier header) Round 27 thread, 21 Nov 2026 about 02:30 SGT

## Earlier: Round 28 (B1) to PLAN; Round 27 CLOSED HELPS (superseded by the section above)
- **Next experiment (council PASS r2, 21 Nov):** Sol r1-r2 and Opus r2 chose **B1**: RR78 with a **$0 reroll floor and a
  $0 trade reserve only where RR78 stops on its cash floor at the last shop before the Ante 8 Boss** (blinds_done 23,
  Ante 8), against the new baseline **LH2RR78AOa4** (three fixed shop13c finals +ov2, greedy). Notes
  `rust_port/advisor/next_after_round27_{sol,opus}_r{1,2}.md`. Stage 1: an exact-pair replay of the recorded floor-stop
  forks on spent Round 27 deals (113 floor stops at that shop, 85 of those games lost; Opus: 66 of the 85 lost to
  Crimson Heart / Amber Acorn / Violet Vessel, about 19 plausibly convertible) with a stop rule frozen before it runs;
  a fresh paired confirmation only if the replay shows enough net extra wins (Opus: realistic +0.15 to +0.25 pp wins,
  below Sol's +0.5 pp planning figure; a fresh confirmation would need about 1,700-2,900 deals, 17-30 Mac h). Opus's
  plan-stage conditions are in its r2 note. **Proposed Round 29: LHF** (LH v2 plays The Wheel / House / Mark / Fish
  boss blinds at Antes 4-7 from public information; needs an honesty rule first).
- **Machines:** Linux is free (shop26 Stage B banked and released it; shop26 Stage C not started and needs its own
  plan). The Mac is the owner's laptop: MacBook power rule. Owner (20 Nov 14:32 SGT, Round 27): Round 27 Stage B on the
  Mac only; that decision was for Round 27 — ask or let the plan council decide machines for Round 28.
- **Round 27 code** (RR78 arm, `--round27-production`, `--lh-deal-list`, `--round27-head` strict manifests,
  `scripts/round27_check.py`, `tests/test_round27.py`) is on jackdaw-rust-upgrade and main (build head 2342c2b9f). The
  Stage B dispatcher pair (`round27/stageB/stageB_mac.sh` Mac side with a per-minute power gate, `stageB_linux.sh` Linux
  committer with list commits and validity-only chunk checks) is a reusable pattern; lessons: create every output
  folder in the script (git does not carry empty folders), Mac and Linux timing per chunk 37-43 min, and the 2-hour
  limit on background waits (use the heartbeat).
- **Heartbeat:** Round 27's (scheduled-task:aae96510) deleted 21 Nov. The Round 28 thread arms its own before its first
  long job.
- **Open owner decisions:** (1) Round 27 close-out: remove three job copies with nothing unique (about 12 GB): Linux
  `jobs/round27/run` (git worktree, `git worktree remove`), Mac `jobs/round27/run` and `jobs/round27/panel` (APFS
  clones) — `rust_port/round27/retention.md`; asked in the Round 27 thread. (2) shop25's earlier list (about 15 GB,
  `round25/retention.md`), asked in the shop25 thread. Whoever gets a yes removes and logs `scripts/disk_report.py`. Exception (Round 28, 21 Nov) for Linux `jobs/round27/run` ended: Round 28 Stage 1a passed its identity gate 21 Nov 03:46Z.
- **Standing owner instructions:** AGENTS.md (council Sol + Opus decides moves; deletions only with the owner's
  path-list approval; MacBook power rule; times in SGT; new threads Opus 5.5 high; Fable sub-agents allowed in this
  project). Linux Python `~/.cache/jdvenvs/py-rust023/bin/python`; never edit a running script in place.

## Earlier: Round 27 (RR78) CLOSED, VERDICT HELPS (21 Nov 2026)
- **Result:** Stage B P = LH2RR78AOa4 - LH2RRAOa4 = +0.0494 blinds [+0.0256, +0.0733], N 600 deals 966000-966599,
  copies +0.042 / +0.062 / +0.045, exposure 40/30/34 (floor 17), all gates PASS; result council PASS (Sol + Opus).
  Wins 51 -> 66 of 1,800 (descriptive). Panel rows (descriptive): LH2RRAOa4 22 of 900, **LH2RR78AOa4 28 of 900
  (3.1%)**. **LH2RR78AOa4 is the baseline.** Write-up entry 66 (`round27-rr78-late-rerolls`),
  `data/round27_rr78_966000/`, README row, results page; trail review (Sol) fixes applied (e63a74b2c).
- **Storage:** archives `archive/round27/` on both machines (Linux 530 files, Mac 618, sha256 checked), second copies in
  `~/balatro_backup/from_{mac,linux}/round27/`; `rust_port/round27/retention.md`.

## Earlier: Round 27 (RR78) Stage B RAN on the Mac; plan FROZEN; Stage A PASS (N = 600)
- **Experiment:** RR78 = shop25's rule RR unchanged, scope Antes 4-8, arm **LH2RR78AOa4** vs the baseline **LH2RRAOa4**
  (three fixed shop13c finals +ov2, greedy). Plan `rust_port/round27_plan.md`, **FROZEN** (sha256 5c21485c...,
  484c685c0; council Sol + Opus r1 DISAGREE -> r2 both AGREE). Facts `rust_port/round27/facts/`. Campaign log
  `jackdaw_rust_upgrade_campaign.tsv` (rows tagged Round 27). Heartbeat **scheduled-task:aae96510** (2 h, bound to the
  Round 27 thread).
- **Build head 2342c2b9f** (branch `round27`; merged into jackdaw-rust-upgrade after shop26's written release; game code
  identical). Every Round 27 out is bound to it (strict manifest). Job copies: Mac `jobs/round27/run` (APFS clone),
  Linux `jobs/round27/run` (git worktree); both detached at 2342c2b9f, finals = pins.
- **Done:** smoke PASS (Mac); panel row LH2RRAOa4 on 100000-100299: 15.78 / 15.70 / 16.05 blinds, 22 wins of 900
  (descriptive, not yet recorded to data/); Stage A PASS, all gates, no stop (`round27/stageA/readoutA.*`, descriptive
  D_A +0.033 [+0.018, +0.048]); sizing record `round27/stageA/sizing.json` (sha256 01688182): **N = 600**, deals
  966000-966599, HELPS exposure floor 17 per copy.
- **Running (Stage B):** 12 chunks B01-B12 (`round27/stageB/chunks.tsv`). Mac `jobs/round27/logs/stageB_mac.sh` under
  caffeinate (status `out/stageB_status.txt`; markers `Bk_control_DONE`, `Bk_TOKEN`, `Bk_treatment_DONE`,
  `stageB_WAIT_AC`, `stageB_FAILED`, `stageB_games_DONE`; stop between chunks with `out/STOP_stageB`). Linux systemd
  unit **round27-stageB-linux** (`jobs/round27/logs/stageB_linux.sh`, status `logs/stageB_linux_status.txt`, failure
  marker `jobs/round27/out/STAGEB_FAILED`, end `STAGEB_ALL_DONE`): pulls each control to `jobs/round27/from_mac`,
  derives and commits the list from its own notes checkout `~/.t3/worktrees/balatro_rl/round27-sched`, writes the token,
  pulls the treatment, runs the validity-only chunk check, marks the row done. Expected about 7 h from 15:10 SGT.
- **Rules in force:** no outcome reads before all 12 chunks are done (only `round27_check.py chunk`); verdict once with
  `round27_check.py stage-b --schedule ... --sizing ... --build-head 2342c2b9f...`, then the result council (Sol + Opus).
  **Owner (14:35 SGT 20 Nov): Stage B on the Mac only**; the Linux-Mac identity check was cancelled (Linux half kept,
  not used). Power: on battery the Mac job is paused and the thread asks the owner (5-minute timer); without a yes it
  waits for AC (stated deviation, plan section 6). A yes = Mac `out/PERMIT_BATTERY` with line 1 an expiry epoch (removed
  automatically on return to AC). 7-day deadline from the first Stage B launch.
- **Notes checkouts:** the Round 27 thread commits log rows from `~/.t3/worktrees/balatro_rl/round27-notes`
  (detached, push HEAD:jackdaw-rust-upgrade); the committer unit uses `round27-sched`. Always `pull --rebase` and keep
  both sides' TSV rows.
- **shop26:** Stage B DONE and BANKED (its thread released Linux and the code). Its Stage C must pin the code it rebuilds
  saved states with (e.g. 97fa9d015). Do not touch `jobs/shop26/run` (about 4 GB).
- **Open owner decision (from shop25):** removing about 15 GB of old job copies (`round25/retention.md`).

## Earlier: Round 27 (RR78) to PLAN; shop25 CLOSED HELPS; shop26 runs on Linux
- **Next experiment (council PASS, 20 Nov):** Sol and Opus both chose **RR78**: shop25's rule RR, unchanged, allowed to
  act at the Ante 7-8 shops too, against the new baseline **LH2RRAOa4**; primary = change in mean blinds (wins
  descriptive), deal the unit, three fixed shop13c copies (+ov2), greedy. Notes:
  `notes/decisions/rust_port/advisor/next_after_shop25_{sol,opus}_r1.md`. They differ on stage 1, which the plan
  settles: Sol, a 150-deal pilot of how often late RR finds an executable upgrade; Opus, a sizing Stage A replaying
  only the new arm on the 1,148 shop25 games that reached Ante 7 against the recorded baseline (stop if too few late
  trades or N > 2,000), then Stage B on fresh deals (about 1,000-1,250; the new arm may skip pre-Ante-7 play only if
  the plan council approves). Opus's risks: fewer trades per look in late antes (10% at Ante 4 to 4% at Ante 6),
  forecast +0.03 to +0.10 blinds (may be too small to resolve), the Ante 8 boss and R's one-hand check, the panel
  tool's deal-list option is tied to shop26's run path. Deferred: rerolling below the interest floor (needs a
  saved-shop replay first). Check deal block 966000-967249 against the campaign log before reserving it. Optional: a
  300-seed panel row for LH2RRAOa4 (about 2-3 h Mac) to put the headline win rate on the baseline.
- **Machines:** Linux belongs to shop26 (its scan, AO2 replays and K arms; its own heartbeat
  scheduled-task:1c4be51e; never `systemctl stop` its units). Round 27 runs on the **Mac** under the MacBook power
  rule; the owner said the Mac is home until about 10:00 SGT 20 Nov, and the Mac is idle (no shop25 process).
- **shop26:** shop25's new baseline is a Round 27 matter only; shop26 keeps its frozen controls (both council seats).
- **Heartbeat:** shop25's (scheduled-task:d8d45637) deleted 20 Nov. The Round 27 thread arms its own before its first
  long job.
- **Open owner decision (shop25 close-out):** removing about 15 GB of job copies with nothing unique: Linux
  `jobs/shop25/run`, `jobs/shop25/rd`, `jobs/round24/run`; Mac `jobs/shop25/run`, `jobs/round24/run`
  (`round25/retention.md`). Asked in the shop25 thread; whoever gets the owner's yes removes them and logs
  `scripts/disk_report.py`.
- **Standing owner instructions:** AGENTS.md (council Sol + Opus decides moves; deletions only with the owner's path-list
  approval; MacBook power rule; times in SGT; new threads Opus 5.5 high; Fable sub-agents allowed again in this
  project since 20 Nov). shop25 lessons: on Linux the Python is `~/.cache/jdvenvs/py-rust023/bin/python`
  (`~/personal_projects/balatro_rl/.venvs/` exists only on the Mac); background waits stop after 2 h and must be
  re-armed; never edit a running bash script in place.

## Earlier: shop25 CLOSED, VERDICT HELPS (20 Nov 2026)
- **Write-up:** entry 64, `data/shop25_rr_964000/` (`scripts/shop25_record.py`), README row, results page; published
  (main at 2735d149d). Trail review `advisor/shop25_trail_review_sol.md` (Attention items corrected or logged).
- **Storage:** raw record in Linux `archive/shop25/` (1,801 files, 117 MB) with a second copy on the Mac
  `~/balatro_backup/from_linux/shop25/`; Mac originals in Mac `archive/shop25/` (`round25/retention.md`).
- **Result:** Stage B P = LH2RRAOa4 - LH2RAOa4 = +0.366 +/- 0.092 blinds (CI +0.274 to +0.459), N 1,250 deals
  964000-965249, copies +0.517 / +0.326 / +0.257, exposure gate met, validity PASS. Result council PASS (Sol r1 +
  Opus r1 AGREE, `advisor/shop25_result_{sol,opus}_r1.md`). Route: RR replaces R in the reference shop rule;
  **LH2RRAOa4 is the next baseline.** Readout `round25/stageB/readoutB.txt`, disclosures `readoutB_notes.md`
  (A4 interim looks, paused chunks, mechanism split), analysis `round25/stageB/final_stageB.sh`.
- **All Stage B jobs ended:** Mac dispatcher exited 06:18 SGT 20 Nov (queue empty after QUEUE_FINAL); no shop25 unit
  on Linux. Linux is shared with shop26 (its own units).
- **Next:** write-up by a delegated Opus 5.5 child (record script `scripts/shop25_record.py` -> `data/shop25_rr_964000/`,
  README row, notebook entry, results page, URLs); then close-out (retention.md, archive, removal path list for the
  owner covering Round 24 + shop25 job copies, delete heartbeat scheduled-task:d8d45637); then the council picks the
  next experiment and a new Opus 5.5 high thread takes it.

## Earlier: shop25 Stage B RAN under amendments A1 + A2 + A3 + A4 (Mac on its queue; Linux only while the Mac cannot run)
- **Done:** build, tests, smoke, Stage A (all gates PASS; RRAO - RAO +0.591, CI +0.339..+0.843, descriptive), identity
  Linux = Mac PASS, sizing N = 1,250 -> A1 (ADOPTED: block 964000-965249, `round25/amendment_A1.md`).
- **A2 (ADOPTED 19 Nov ~10:35 SGT as the conservative option after 3 council rounds, `round25/amendment_A2.md` r5,
  sha256 65f28192):** owner: the Mac runs every unstarted chunk; Linux finishes B26 (965200-965249, its only chunk)
  and takes nothing more (`logs/STOP_queue_linux`). **No 14:00 SGT cutoff.** Manifest `round25/chunks.tsv`: B01-B25
  Mac (`from_mac/B<k>_mac_<start>`), B26 Linux. On battery without the owner's yes the Mac pauses and the work waits
  for AC (never Linux).
- **Mac dispatch:** `jobs/shop25/logs/dispatcher.sh` (under `caffeinate -i`) on `logs/queue_mac_A2.tsv` (B05-B25),
  started by `handover.sh` when the retired `runner.sh` exits (STOP_queue_mac). Events: Mac `logs/power_events.log`
  (ids). **Battery permission** (only after the owner's yes): write Mac `logs/PERMIT_BATTERY` with line 1 an expiry
  epoch, line 2 the owner's words and time, line 3 the **episode id** = the id of the current `BATTERY` event. A
  failed chunk stops the dispatcher: rerun it whole as `B<k>_mac2_<start>` (manifest row first; A2 item 7). Restart
  the dispatcher only after checking `dispatcher.lock` holder and the `chunk.pgid` group are gone.
- **A3 (ADOPTED 19 Nov ~12:55 SGT, council PASS r3, `round25/amendment_A3.md`, sha256 ea47e59a):** Linux starts a chunk
  only while the Mac is away (owner's word; `logs/mac_away` on Linux), unreachable (`logs/mac_unreach` + a fresh
  failed probe), or on battery with the owner's no / no answer for that episode (ask + 5-min timer first). Linux runs
  only claimed rows: `jobs/shop25/logs/claim.sh B<k>` (witness fence; manifest row owner linux, out
  `out/B<k>_linux_<start>`, only after CLAIM OK). It keeps one claimed reserve (now **B25**, claimed ~12:56 SGT, not
  started). Launch: `systemd-run --user --unit shop25-B<k>-linux` running `runner.sh` (W=8) over
  `logs/queue_linux_B<k>.tsv`; a background wait on the unit; result from DONE/FAILED. After each Linux start, claim
  the next reserve. A stale `logs/queue_edit.lock` on the Mac (ssh drop) is cleared by hand.
- **Linux shared with shop26 (19 Nov ~23:50 SGT):** the shop26 run thread (thread id
  `mcp:launch:7b23b5fcf7c8cb99f17f45e7cba90ff717485aedf9e3f4f806f29b9d2133e468`) runs systemd unit `shop26-scan-initial`
  (8 workers, to about 06:00 SGT 20 Nov) while the Mac is on AC. If shop25 needs Linux (reserve B22 must start under
  A3 item 1): message that thread first; if no answer in a few minutes, `systemctl --user kill -s STOP
  shop26-scan-initial` and tell it. **Never `systemctl stop` that unit** (a cut checkpoint forces a full rerun).
- **Watching:** Linux `jobs/shop25/logs/watch4.sh` (A3; replaced watch2/3) in the background (re-arm every heartbeat; after handling events
  write the last id to `logs/power_ack`; `linux_ended_ack` after B26 is recorded). Heartbeat scheduled-task:d8d45637.
- **Each finished Mac chunk:** `jobs/shop25/logs/pull_chunk.sh <folder>` (finalize, rsync, sha256, spot check).
  Done: B01-B07 (Mac) + B26 (Linux). Owner answered the away question (B) -> A3.
- **After all chunks:** manifest statuses done/excluded -> `shop25_check.py validity --stage B --sizing
  round25/stageA/sizing.json --council-confirmed "A1 amendment row 2026-11-19" --manifest round25/chunks.tsv` ->
  stage-b -> verdict -> result council -> write-up -> close-out (Round 24 + shop25 job copies to the owner).

## Also current: shop26 (Round 26) Stage B DONE and BANKED, gate "C1: value confirmed" (council PASS); Stage C needs its own plan step
- **Experiment:** shop26, the agent learns what copy jokers (Blueprint, Brainstorm) are worth. Plan
  `rust_port/shop26_plan.md` v4, owner-approved 19 Nov 17:30 SGT (stages B, C1, C2). Stage B pre-registration
  `rust_port/shop26/stageB_prereg.md`, frozen 19 Nov 21:05 SGT at code 97fa9d015 (prereg sha256 9e71f086...,
  `expected_identity.json` sha256 28c8713d...). Campaign log `jackdaw_rust_upgrade_campaign.tsv` (rows tagged shop26).
- **Run thread** (`mcp:launch:7b23b5fcf7c8cb99f17f45e7cba90ff717485aedf9e3f4f806f29b9d2133e468`, heartbeat
  scheduled-task:1c4be51e deleted 20 Nov after Stage B banked). Everything ran on Linux, W=8, frozen code; amendment M1 (Mac for unstarted arms) was
  NOT adopted after 3 council rounds (`shop26/amendment_M1.md`).
- **Stage B results (20 Nov):** scan 15,000 AO26 games 23:51-06:40 SGT, validity PASS; AO2 1,629 games, validity and
  300 controls PASS; extension not needed (Blueprint-only 573 / 572); O2 = AO2 - AO +0.107 (CI -0.116..+0.331, N 363),
  idle copiers 158 -> 41, family **AO2**; K tranche and rest (KkAO2, KfAO2 on 982 eligible games) validity, pairs,
  rank-order PASS. **Gate (records/gate.txt): V Blueprint = Kk - base +0.832 (CI +0.553..+1.111, 572 games, 324
  deals), Kf - base +0.131 (-0.141..+0.403), Kk - Kf +0.701; Brainstorm Kk - base +0.634; all-scan V +0.049; coverage
  met; route C1: value confirmed.** Bank: 1,336 labels, sha256 1f6f13cf... (records/bank.txt). Decision records
  `shop26/stageB/records/{extension,o2}.json`, lists `shop26/stageB/lists/`. Raw outputs
  `~/personal_projects/balatro_rl/jobs/shop26/run/out/` (git-ignored; about 4 GB; not yet finalized).
- **Council:** gate council PASS (Opus r1 AGREE, Sol r2 AGREE after the late KfAO2 rank-order PASS; deviation logged;
  `advisor/shop26_gate_{sol,opus}_r*.md`). Not read: K lift counts and copier-removal counts (recorded, no committed
  code prints them outside STOP). Check logs `shop26/stageB/checks/`.
- **Machines:** Linux released to Round 27 in writing (20 Nov ~09:35 SGT); Round 27 may push its CODE_FILES edits. Stage C
  must pin the code it rebuilds Stage B's side files with (e.g. 97fa9d015), not branch head.
- **Raw outputs kept for Stage C** (probe rebuilds read the side files): `jobs/shop26/run/out/` on Linux, not finalized
  or archived yet; the storage close-out waits for the Stage C plan to say what it needs.
- **Deals:** spent 922000-926999 (Stage B initial block), 972000-972009 (smoke), 972018 (smoke K arms), 972010-972029
  (tests; M1 fixture AO26/AO2 on Linux). Unspent: 927000-929999 (extension not taken), 934000-939999, 971000-971999,
  973000-973999.
- **Published:** entry 65 and the results page are on `main` (merged by later threads) and served on the tailnet site;
  the claude.ai copies are an archive since 24 Oct (README), so no republish (owner chose the merge, 25 Nov).
- **Next:** Stage C's own plan step, carrying both
  gate seats' Stage C points (buy-only labels never teach keeping or declining; Kf +0.13 is the nearer guide for a
  buy-only teacher; Brainstorm rows in the bank; C2 effect size and power fixed before any C1 readout; AO2 inside
  training speed; code pin against Round 27) -> Stage B storage close-out when Stage C says what it needs.

# Handoff (updated 19 Nov 2026, about 06:35 SGT, by the Round 25 planning thread)

## Current: shop25 (Round 25) PLAN FROZEN; next = build, tests, smoke, Stage A + identity, Stage B, in its own thread
- **Experiment:** shop25, rule **RR** = shop21's R plus up to 5 score-checked rerolls at the agent's shop exit in
  Antes 4-6 (reroll only after R finds no passing pair or no offer, while `dollars - reroll_cost >= max(25,
  interest_cap)`, never with Bull or Bootstraps held; at most one swap per exit). Plan
  `rust_port/shop25_plan.md` **FROZEN** (sha256 9a830a89..., commit b2a333cbb; log row `freeze`). Council (owner's
  rule, Sol + Opus): r1 both DISAGREE, r2 Sol DISAGREE / Opus AGREE, r3 Sol AGREE -> PASS
  (`rust_port/advisor/shop25_plan_{sol,opus}_r*.md`). Campaign log `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`.
- **Why (facts `rust_port/round25/facts/facts.md`):** the reference dies rich (median $62 at an Ante 5 loss), holds
  $39-57 above $25 at Antes 5-6 exits (about 5 rerolls) unspent; R finds no passing pair at 91% of exits; unscored
  spend rules were all flat; the score-checked R helped (+0.340).
- **Owner decisions (round25/owner_questions.md):** Q1-Q6 all A (19 Nov). Round 24 storage steps 1-2 done
  (`round24/retention.md`); both `jobs/round24/run` job copies kept until shop25 says it needs nothing from them, then
  their removal goes to the owner.
- **Standing owner instructions added 19 Nov (AGENTS.md):** new threads launch on Opus 5.5 at **high** effort; the
  **Sol + Opus council decides the moves** (plans, freezes, amendments, verdict routes, the next experiment) and work
  continues autonomously toward the goal; deletions and the Blue Deck move stay with the owner. Report each finished
  step to the owner plainly, times in SGT.
- **Machines:** the MacBook (`ssh mac`, W=12, on AC) is home until **14:00 SGT 19 Nov** (owner): no power check needed
  before then; after that the power rule (AGENTS.md). Linux W=8 (`~/.cache/jdvenvs/py-rust023`; the home has no
  `.venvs/` on Linux). Models pinned and present on both (Linux `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/
  jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/final.zip`, Mac `archive/jru/shop20_work/run/runs/...`).
- **Next, in order (plan sections 2-8):** build (RR in `scripts/replacement_rule.py`, arms RRAO / LH2RRAOa4,
  `--shop25-production A|B`, `rr_log`, logging-only boundary columns in `rao_log`, `scripts/shop25_check.py`) ->
  minimum tests (section 8, once at the final code) -> smoke 963000-963009 (Linux) -> Stage A 963100-963249 on the Mac
  + identity 963010-963019 (both machines) -> stop rules -> sizing record (N > 600: council confirms; early-launch
  exception in section 5) -> chunk manifest `rust_port/round25/chunks.tsv` -> Stage B 964000+ -> verdict -> result
  council -> write-up -> close-out (incl. Round 24 job copies).
- **Deals reserved by shop25:** 963000-963059, 963100-963249, 964000-964999. Unseen otherwise as in the shop22
  section below.

# Handoff (updated 19 Nov 2026, about 05:00 SGT, by the Round 24 thread, close)

## Current: Round 24 (facts pass 2, clear-the-target shop estimate) DONE: reading 2 "little to act on"; next = Round 25, its own thread
- **Experiment:** Round 24 facts pass (no training, no new games). Plan `rust_port/round24/facts2_plan.md` (v3 + sections
  11-12); plan council (Sol, 3 rounds) ended DISAGREE, owner chose to proceed (option A, `round24/owner_questions.md`).
  Facts `round24/facts/facts.md` (records only). Campaign log `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`
  (rows 18-19 Nov). Heartbeat scheduled-task:9a1bd5c8 deleted at close.
- **Result** (`round24/results/results.md`, `pooled_summary.txt`): replays of shop21 Stage B (LH2RAOa4, shop13c copies
  1-3, deals 952000-952449, spent) with every rule-R exit captured; 8,764 exits scored by an engine clear estimate (the
  engine plays the next blind from the shop's public state with a fixed policy). Water / Needle / Wall (367 fights):
  AUC 0.975 on observed boards; the selected one-joker trade (wide set, $25) raised the clear chance by a confirmed 0.10
  or more before **6.3% [3.5%, 13.0%]** of fights (R's own pairs 3.3%). Reading 2 (little to act on). Copy 1 alone
  5.9% [1.7%, 15.0%] (reading 3). Result council (owner: Sol + Opus) r1-r2 wording fixes, **r3 both AGREE**.
- **Identity:** Linux replay = Mac records on all 450 deals x 3 copies (every stream); Linux and Mac score identically.
  Cross-machine panels of LH2RAOa4 are therefore safe to mix.
- **Write-up:** notebook entry 63 `#round24-clear-the-target`, README row; merged into main and live (HTTP 200).
- **Storage:** retention list `notes/decisions/round24/retention.md`; **removals wait for the owner's approval**
  (job copies Linux and Mac `jobs/round24/run`, about 4 GB each; raw outputs to `archive/round24/`). Nothing removed.
- **Next (Round 25, hypotheses from reading 2, unranked):** more options per shop (rerolls, packs, several moves per
  exit), the economy that funds them, or the hand player. Not decided. Start with facts -> advisor -> questions round ->
  plan -> council -> owner. Useful tools from Round 24: `scripts/round24_replay.py` (capture shop states from a replay of
  spent deals), `scripts/round24_clear.py` (engine clear estimate; public deck, preview RNG split), the saved 8,764
  shop states (Linux `jobs/round24/run/replay_*/exits/`).
- **Owner's standing instructions added in Round 24:** reviews of plans and results are a **council of Sol + Opus**
  (codex gpt-6.2-sol xhigh priority, and claude-opus-5-5; pass when both AGREE, at most 3 rounds, then the owner);
  "continue building like this". Process lesson (log): gate the expensive step on its own soundness; review offline
  analysis on its result, so councils do not keep reviewing new code.
- **Deals spent by Round 24:** none new (952000-952449 were already spent by shop21). Unseen deals as in the shop22
  section below.
- **Machines:** Linux main (8 workers); MacBook (`ssh mac`, 12 workers, on AC overnight) available until 10:00 SGT
  19 Nov, then the power rule. Mac scores about 2.6-3x faster per exit than Linux.

# Handoff (updated 18 Nov 2026, about 12:45 SGT, by the shop22 owning Linux thread, close)

## Current: shop22 CLOSED STOPPED (Stage A exposure stop: RB decided differently from R in 24 of 450 games); next = Round 24, a no-games facts stage for a clear-the-target scorer, in its own thread
- **Experiment:** shop22, rule RB = shop21's R scored against the coming boss's first-play rules. Plan
  `rust_port/shop22_plan.md` FROZEN (sha256 3d24fbd7..., commit 174041c67; Sol plan r1/r2 DISAGREE, r3 AGREE). Campaign log
  `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (rows from 2026-11-17T18:13Z). Heartbeat scheduled-task:737f9016 deleted.
- **Result:** smoke PASS (961000-961009). Stage A (961100-961249, 3 copies, RAO vs RBAO, 900 games, Linux, 28 min) VALID
  EVIDENCE, all five gates PASS, 0 failures of 25,075 attempts; **stop rule 1 FIRED: 24 of 450 games diverged (need 45; per
  copy 4/11/9)**. Descriptive: blinds +0.011 +/- 0.058, wins 7 vs 7. Sol Stage A review (gpt-6.2-sol) AGREE
  (`rust_port/advisor/shop22_stageA_sol_r1.md`): the boss changed a score at 606 of 1,439 scored exits but 530 had no passing
  pair on either side; 27 divergences, 21 under Psychic/Club/Plant; Water/Needle/Wall (123 of 189 Ante 5-6 encounters lost
  in shop21's R arm) never change a one-hand score. Closed STOPPED by the owner, no verdict, no Stage B.
- **Write-up:** entry 62 `#shop22-boss-aware-replacement`, Rust card shop22 row (STOPPED), README row; on main and the live
  site (tailnet URLs HTTP 200 with shop22). Facts `rust_port/shop22/facts/facts.md` (incl. the F3 correction: 13 bosses, not 8).
- **Storage:** done (`notes/decisions/shop22/retention.md`): raw results compressed in `archive/shop22/` on Linux (11 MB),
  second copy on the Mac `~/balatro_backup/from_linux/shop22/` (231 files sha256 OK); job worktrees and branches removed
  (owner approved). `jobs/` is empty.
- **Next (owner, 18 Nov "yes to all"): Round 24 = a no-games facts stage** for a clear-the-target scorer (chance to beat the
  boss target with the round's hands and discards). Sol's start: from shop21's saved reference records
  (`data/shop21_rao_952000/`), target shortfall and resources by boss; losses joined to earlier scoped exits with an affordable,
  eligible trade; whether a public clear-probability estimate ranks boards differently from R; held-out prediction of clears;
  per-exit cost; how often a boss-targeted choice must first survive a Small or Big Blind. Then its own questions round
  and plan (facts -> advisor -> plan -> owner approval).
- **Deals spent by shop22:** 961000-961009 (smoke), 961020-961023 (build fixtures), 961100-961249 (Stage A). Reserved
  but unused: 961010-961019 (identity check), 962000-962999 (Stage B): treat as unseen. Unseen otherwise: 922000-929999,
  933300-940999, 944000-949999, 951800-951999, 952450-959999, 961250-961999 (except as above), 963000-969999, 971000-974999,
  976100+. 976000-976099: avoid (disk thread's test panel deals unrecorded).
- **Machines:** Linux is the main machine (setup `~/.cache/jdvenvs/py-rust023`, 8 workers; LH games about 280 worker-s each,
  AO about 15). MacBook (`ssh mac`, `.venvs/py-rust023`, 12 workers) available for training and evaluation until 18:00
  SGT 18 Nov (owner), then by the **MacBook power rule** (AGENTS.md: AC power or the owner's permission; no answer in 5
  min -> Linux). A cross-machine panel needs the identity check first (shop22 plan section 6).
- **Standing owner instructions in force:** Sol reviews use `gpt-6.2-sol` (xhigh, priority) from 18 Nov; never delete runs,
  checkpoints or files without the owner's explicit approval; "Decision needed" first in every waiting reply; times in SGT;
  questions in one round; no Fable sub-agents.

# Handoff (updated 17 Nov 2026 by the disk-review thread mcp:1c1e0b19)

## Current: disk review CLOSED (18 Nov 2026); NEW RUNS ALLOWED; next = Round 23 (shop22), its own thread
- Disk review done: steps 1-7 and the `~/jru` retirement (Mac about 196 GB freed, Linux about 10.5 GB). `~/jru/main`
  is removed once the disk-review thread ends. Step 8 (uv cache trim) not done: both caches are locked by always-on
  services of other projects (Mac: the Blender MCP server via `uvx`; Linux: `f1-backend.service` via `uv run`), and
  the gain (at most about 8 GB each, plenty of free space) is not worth stopping them.
- Next experiment: see the shop21 section below ("Next candidate": a boss-aware replacement scorer vs unchanged
  LH2RAOa4 on fresh deals). Follow `notes/campaign_protocol.md` from step 1, with the storage rules in `AGENTS.md`.
  Linux is the main machine; the Mac helps when it is free.

## Earlier: project home moved; NEW RUNS ALLOWED again (owner, 17 Nov 2026, after the disk process changes)
- **Home on both machines: `~/personal_projects/balatro_rl`** (owner, 17 Nov 2026). This supersedes "single checkout
  `~/jru/main`" below. Python: `.venvs/py-rust023/bin/python` (identical packages and engine binary to
  `~/jru/venvs/py-rust023`). Job copies: clone-copy recipe into `jobs/<experiment>/` (`notes/decisions/disk/move_home.md`);
  `archive/` will hold closed experiments. Both are git-ignored. Commit only from this home; `~/jru/main` is read-only
  from now on.
- **Sync:** GitHub for code, notes and data CSVs. Models and raw results go over ssh with rsync from an explicit list,
  checked by sha256 on arrival. Never use a whole-folder or deleting sync. No bundles.
- **Second copy done:** every model file that existed on only one machine is now on both, sha256 verified
  (`notes/decisions/disk/backup/README.md`): Mac -> Linux `~/balatro_backup/from_mac/`, Linux -> Mac `~/balatro_backup/from_linux/`.
- **Disk clean-up:** steps 2-8 approved in principle (`notes/decisions/disk/synthesis.md`). Each step goes to the owner with
  its path list before anything is removed. "No cleanup of `~/jru`" below is lifted only step by step. Done: steps 1-3
  (`step2_paths.md`, `step3_paths.md`; raw results' second copy in `backup/README.md`). Next: steps 4-8.
- **Old experiment copies archived (disk step 5):** every `~/jru/shop1X_run`, `~/jru/shopNN_work/...` and `~/jru/wt_launch`
  path named in the sections below now lives at `archive/jru/<same path>` in the home (files git does not hold, and
  checkpoints the notes name; manifest `notes/decisions/disk/step5_manifest.tsv.gz`). The shop13c finals are at
  `archive/jru/shop20_work/run/runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/final.zip`: copy them into a job,
  checking sha256, never link.
- **New-run rules (`notes/campaign_protocol.md`):** work in `jobs/<experiment>/`; train with `--keep-ckpt 2` unless the
  plan names other checkpoints (`--keep-ckpt-at`); at close-out run `scripts/finalize_panel.py` on every recorded panel,
  write the retention list, copy what git cannot carry to the other machine, archive, remove the job copies, and print
  `scripts/disk_report.py`. A 10-deal LH2RAOa4 test panel passed with these changes (16.5 min on 2 workers).

# Handoff (updated 17 Nov 2026, about 04:30 SGT, by the shop21 owning Mac thread, close)

## Current: shop21 CLOSED: rule R (score-checked one-joker replacement, Antes 4-6) HELPS (+0.340 +/- 0.086) on the fixed shop13c finals; LH2RAOa4 is the reference; NEW RUNS PAUSED by the owner pending the disk-space review
- **Result** (fresh 952000-952449, 450 deals x 3 copies x 2 arms, 20:01-03:11 SGT, 7 h 10 min W=10): valid evidence,
  exposure 132/120/123; **P = LH2RAOa4 - LH2AOa4 +0.340 +/- 0.086 (CI +0.254 to +0.426): HELPS**; per copy +0.280 /
  +0.380 / +0.360; wins 44 vs 31 of 1,350 (descriptive). Sol result r1 AGREE, loophole review clean
  (`advisor/shop21_eval_sol_r1.md`). Scope: test-time rule, three fixed copies, deal the unit, mean blinds.
- Stage A (933150-933299, AO) PASS; plan `rust_port/shop21_plan.md` frozen da8d17bd (Sol plan r1/r2 DISAGREE, r3 AGREE).
- Data `data/shop21_rao_952000/` (recorder `scripts/shop21_record.py`); write-up entry 61 `#shop21-board-replacement`,
  Rust card shop21 table (main 9fbed694/4c5ecb83/22a33c4b), README f950cf1a/58060fd6; both URLs HTTP 200 with shop21.
- **Owner pause (17 Nov about 01:15 SGT):** no new runs until the disk-space review in thread mcp:1c1e0b19-3a71-49b5-ba1a-ee4bc86dd083
  (`notes/decisions/disk/`) is done and the owner has decided. Then Round 23 by recommendation.
- **Next candidate (Sol next-pass view, hypothesis only):** a boss-aware replacement scorer vs unchanged LH2RAOa4 on fresh
  deals (R scores a neutral Small Blind; R-arm games still end 334 + 355 times in Antes 5-6). Needs a new frozen plan.
- **Open:** pad-inert fixture (plan test 3) not written; two registry tests (test_shop09_versioning, test_shop10_registry)
  fail on main before shop21 too.
- Deals spent by shop21: 976010-976029, 933150-933299, 952000-952449. Unseen: 922000-929999, 933300-940999, 944000-949999,
  951800-951999, 952450-959999, 961000-969999, 971000-974999, 976030+ (976030-976039 allowed to reviewers, unused).
- Machines: Mac `~/jru/shop21_work/{run,run_b}` (production copies) and `stageA_games_A_933150/`, `stageB_games_B_952000/`
  (raw results): keep, read-only. `build`, `design`, `page_writeup`: scratch. Linux box back (ssh devbox), serves the
  site from its main checkout. Heartbeat scheduled-task:d2e324f0 deleted at close. Sync, Mac adaptations: below.

# Handoff (updated 16 Nov 2026 by the Mac T3 thread "Balatro RL: Mac status", mid-experiment hand-off at the owner's request)

## Current: shop21 PLAN DRAFTED, not frozen; next = Sol plan review r1 (not yet run), then freeze, build, smoke, Stage A
- **Machines (owner, 16 Nov, about 17:30 SGT; campaign log rows `owner` and `takeover`):** the MacBook is the ONLY
  machine. The Linux box is unreachable (Tailscale up, ping ok, its sshd resets every connection before the banner;
  owner will check `df -h; free -h; systemctl status ssh` at the keyboard later). The Linux shop21 thread mcp:72f2af83
  (launched 04:52:48Z) has unknown state: nothing pushed after ef85aa59, nothing on the Mac touched. If the box
  returns, stop that thread before it pushes; reconcile any deal block it reserved.
- **Sync:** GitHub only (`origin` = garfield-oo7/balatro_rl). Single checkout `~/jru/main` on `jackdaw-rust-upgrade`.
  Before every push: `git pull --ff-only`; if the remote moved unexpectedly, stop and read it, never merge blind or
  force. Commit and push at every protocol step. **No bundles.** Rule 9 and "push only when asked" are superseded
  for this branch. Job copies: `cp -c` (APFS copy-on-write) of `~/jru/main` at a committed head; raw outputs in
  `~/jru/shop21_work/` outside git. **No cleanup of `~/jru`** (owner): scratch folders and bundles stay.
- **Mac adaptations of the protocol:** no systemd; long jobs as
  `nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash <script> > <log> 2>&1 &` (shop20 pipeline.sh pattern);
  heartbeat = T3 `schedule_task` bound to the owning thread (about 2 h) before the first long job. Python only from
  `~/jru/venvs/py-rust023/bin/python` (`~/.cache/jdvenvs` links there). The shop13c finals are not in `~/jru/main/runs`:
  copy (never move or link) from the read-only `~/jru/shop18_work/run` / `~/jru/shop20_work/run` and check sha256
  164f0d2c / e0a25f7e / 68de30e4; `runs/jackdaw_0.2.3+scoreapi.597d581` likewise.
- **Round 22** decided by recommendation (`owner_questions.md`: Q1-5 what and order; Q6-13 spec choices from the plan
  draft section 10). shop21 = score-checked full-board sell-then-buy replacement at the agent's NextRound in Antes 4-6,
  fixed shop13c finals, no training.
- **Plan draft:** `rust_port/shop21_plan.md` (sections 1-11; Opus 5.5 sub-agent). Design measurement (section 9; scratch
  `~/jru/shop21_work/design/`): shadow scoring 1.24 s per AO game, 0.248 s mean / 0.434 s max per scored visit, 323
  pairs, 0 failures (coordinator re-ran `summarize.py m_a.jsonl m_b.jsonl`); 3-4 of 10 games had a passing trade.
  Risks to turn into tests (section 11): sort the scorer's card pool (live deck order leaks), per-board money (shop C's
  cache/edit hook ignore dollars), disable the hand-size silent fallback, refused buy after a sale = invalid run,
  retention tracker by joker id, audit every sellable key's sale/buy side effects in the engine source.
- **Sol plan review r1:** a first attempt was cancelled unfinished at this hand-off; nothing was written. Rerun it from
  the owning thread (protocol: codex `gpt-6.1-sol`, reasoningEffort xhigh, serviceTier priority; output
  `rust_port/advisor/shop21_plan_sol_r1.md`; read-only, at most 2 cores, games only on 976030-976039 if any).
- **Deals:** 933150-933299 reserved for Stage A (spent from Round 22); 976010-976019 spent (design measurement); smoke
  976020-976029; Stage B proposed 952000-952999. Everything else as in the shop20 section below.
- **Next, in order:** Sol plan r1 (council: AGREE with no open objection, at most 3 rounds, then the owner) -> freeze
  (sha256 + commit in a log row) -> build in a `cp -c` copy (rule R, arm RAO, Stage A pipeline, tests from section 7
  and 11) -> one smoke on 976020-976029 -> heartbeat -> Stage A 900 games (about 7 min + overhead) -> stop rules ->
  advisor round -> Stage B only if Stage A passes.
- **Open for the owner:** Linux box check; nothing else blocking (rounds by recommendation, standing instruction 14 Nov).

# Handoff (updated 16 Nov 2026 by the shop20 thread mcp:e90638fd, close)

## Current: shop20 CLOSED: LH v2 from Ante 4 HELPS (+0.160 +/- 0.077) on the fixed shop13c finals; LH2AOa4 is the reference hand player; next = shop21 (Round 22), its own thread
- **Facts** (`rust_port/shop20/facts/facts.md` A-C; selection block 933000-933149, now spent): LH2AO - AO +0.307 +/- 0.172;
  draws 4 vs 8 +0.067 +/- 0.161; a peeking LH (diagnostic only, never recorded; not a ceiling) +0.167 / +0.244 over LH2AO
  at depth 2 / 3; in 43-55% of peek losses no winning line within the search; LH's preview of a clearing play falls short
  in 2-4% (peek cells, `scripts/shop20_preview_check.py`); LH at Ante 4 only: Ante 4 Boss 20 saved / 7 reverse.
- **Board facts** (`rust_port/shop20/board_facts.md`, no games, 24,000 AO games 950000-950999): at Ante 5 entry, boards
  that reach Ante 7+ vs boards lost at Ante 5: any xMult 0.42 vs 0.34, board Mult median 47.5 vs 38.0, money $71 vs $63
  (24/24 copies); 95-98% hold 5 jokers; decaying jokers 38% vs 50%; hand levels not recorded (blind recorder would need
  the snapshot's `hands` levels); deal luck large (345 of 1,000 deals: no copy deep).
- Round 21 decided by recommendation (`owner_questions.md`, Q5 narrowed after Sol plan r1). Plan `rust_port/shop20_plan.md`
  (sections 1-10; 9 = Sol plan r1 DISAGREE fixes, r2 AGREE; 10 = result). Sol result r1 AGREE (`advisor/shop20_eval_sol_r1.md`).
- **Result** (fresh 951000-951799, 800 deals x 3 copies x 2 arms, 02:43-12:31 SGT 16 Nov, 9.8 h W=12): gates PASS (prefix
  800/800 per copy, exposure 705/700/700); **P = LH2AOa4 - LH2AO +0.160 +/- 0.077 (CI +0.084 to +0.237): HELPS**; per copy
  +0.140 / +0.224 / +0.117; wins 42 vs 40 of 2,400 (descriptive). Only the HELPS route fired (upper end not below +0.15).
  Scope: test-time, fixed finals, deal is the unit. Data `data/shop20_lh4_951000/` (blinds gzipped; raw results.json on the
  Mac `~/jru/shop20_work/games_951000/`, sha256 50837c22...).
- Obelisk: 16 / 16 games of 2,400 hold it; no exposure change, no build; the tracking line stays in every readout.
- Built: arms LH2AO{d16,d4,a4,a1,a4only,pk,pk3} (`lookahead_hand_rule.LookaheadHandV2Var`; peek arms refused by
  `rust_shop_panel.record`), production guard `--shop20-production` (951000-951799), `scripts/shop20_check.py`
  (pins / validity / readout), `scripts/shop20_record.py`, `scripts/shop20_facts.py`, `scripts/shop20_board_facts.py`,
  `shop20/results/pipeline.sh`, tests `test_shop20_arms.py`, `test_shop20_check.py`. Sol should-fix for reuse:
  `shop20_record.py` tests validity by string, and `shop20_check.py` lacks an explicit blinds > 24 check (not
  contaminating this result).
- Costs measured: LH2AO 73-77 s per game, LH2AOa4 96-101 s (worker seconds, W=12); 4,800 games 9.8 h. AO 4.3 s, LH draws-4
  20 s, peek 5-9 s.
- **Next (Sol result r1 next-pass view), Round 22 by recommendation:** one change for shop21. Sol's candidate: a
  score-checked full-board sell-then-buy replacement at shop exit, Antes 4-6, fixed checkpoints (whole-board chips and
  Mult with cash after the trade, a frozen margin, at most one pair per visit); first a capped AO exposure diagnostic on
  150 fresh deals (opportunities, completed swaps, retention: the agent resold 67% of rule buys in shop17), then an
  LH2AOa4-in-both-arms confirmation on fresh deals (about 11 h for 800 deals). Training needs 15 copies per arm for +0.15
  (about 6-8 h incl. AO evaluation) and a stronger mechanism first. Hand-play work is not shown exhausted; moving to the
  board is a resource decision. Never reward terms.
- Deals spent: panel 100000-100299, 900000-900499, 910000-910299, 920000-921999, 930000-930149, 931000-931049,
  932000-932299, 933000-933149, 941000-943599, 950000-950999, 951000-951799, 960000-960009, 970000-970999, 975000-975029,
  976000-976009, 796020-796029 (unit tests). Unseen: 922000-929999, 933150-940999, 944000-949999, 951800-959999,
  961000-969999, 971000-974999, 976010+.
- Incidents (campaign log): facts sub-agent ran Part B over its cap (about 159 min incl. a solo test run), launched
  production before tests finished, cd'd into a read-only folder over ssh (reads only), one inline python heredoc in its
  clone, foreground sleeps; board sub-agent ran `python3 --version` on the Mac outside a clone, a sleep in ssh, a stray
  folder `~/jru/shop20_work/board_bundle/`; build sub-agent one foreground wait loop on Linux and `sleep 0` in ssh;
  coordinator one `sed -i` on a tracked file on Linux. No python on Linux by anyone.
- Machines: Mac `~/jru/shop20_work/run` (production clone) and `games_951000/` (raw results): **keep, read-only**.
  `~/jru/shop20_work/{facts,coord,build,board,page_writeup}`: scratch (facts/games holds the raw facts results). Four idle
  orphan workers from `~/jru/shop19_work/money/build` (0% CPU) left alone. Heartbeat deleted at close.

## Current: shop19 CLOSED: training-deal stream NO MEASURED READING; training-copy spread 0.144; voucher arm NO MEASURED READING; next = shop20 (Round 21), its own thread
- **Correction carried forward:** legacy warm starts (`--init-from`/`--resume`) restored the parent zip's PPO seed;
  `--seed` changed only the training-deal prefix. So shop18d differed from shop18c in training deals only, and every
  continuation in a lineage shared PPO seed K. New opt-in `--reseed` (and `--deal-seed N`) in `train_ppo_baseline.py`;
  absent = legacy byte-identical. Each env's first reset plays a numeric seed; prefix deals start at `_1`.
- Facts: `rust_port/shop19/facts/stream.md` (a), `money.md` (b; unseen 932000-932299: 0 vouchers redeemed at ~6,000 late
  visits though affordable from surplus at ~90%; agent keeps 79% of its own late joker buys). Round 20 decided by
  recommendation (`owner_questions.md`; Q7 voucher arm at 15:47 SGT). Plan `rust_port/shop19_plan.md` (sections 1-11;
  9 = Sol plan r1 must-fixes, r2 AGREE; 10 = AM1 voucher arm frozen 16:16 SGT; 11 = results + Sol result r1 AGREE).
- **Stream (18 new reseeded +1M copies from the shop13c finals, 3 per lineage x {replayed, fresh} stream, all done, 0
  stops, 0 recoveries; fresh block 950000-950999, AO):** S = F - R **+0.039, 95% CI -0.109 to +0.187 (t 12): NO MEASURED
  READING.** N: copy-mean sd s **0.144 (CI 0.103-0.237)**, sigma_train about 0.094 (descriptive). Budget for +0.15 at 80%
  power: **15 copies per arm (40 at the CI upper end)**; 3 copies per arm read about +0.33. Fresh training deals stay a
  convention for continuations (pass `--reseed` and a fresh seed), not a finding.
- **Vouchers (AM1, fixed shop13c finals, block 970000-970999):** V = AOV - AO **-0.010 +/- 0.088: NO MEASURED READING**,
  exposure met (66-74% of games); upper end < +0.10 -> vouchers set aside for the fixed agents (package scope).
  Seven test-time shop arms now at or below zero.
- Obelisk: 78-88 of 9,000 fresh AO games per stream; 20 / 21 of 3,000 AO / AOV; no exposure change, no build; the
  tracking line stays in every readout.
- Write-up: entry 59 (main `site/lab_notebook.html#shop19-noise-stream`; main e808fc8d / 0012b539 / 268e35c1), Rust card
  shop19 table; branch README 2f0df1cf; both URLs HTTP 200 with shop19 (checked by this thread). The shop18 card and
  README row still say "seed and stream" for shop18d; the correction lives in entry 59.
- Costs measured: six waves of three +1M lanes 15:32-17:37 SGT (about 21 min each); 24,000 fresh AO games 2 h 52 min and
  10,800 panel games 1 h 19 min (W=12); 6,000 AO/AOV games 44 min (W=12).
- **Next (Sol result r1 next-pass view + this thread), Round 21 by recommendation:** stop small test-time shop variants.
  One mechanistically justified **large-effect** change, with a facts stage showing it addresses a documented failure
  (shop17: 51% of losses end with a discard unused, lost blinds reach a median 0.76 of target; LH headroom +0.38-0.40 on
  fresh deals) before any training. A trained comparison must state its copy budget from s = 0.144 (3 copies/arm only
  for effects near +0.33 or more); fixed-checkpoint tests when a new high-exposure mechanism exists. No repeat of the
  teacher without a new mechanism. Never reward terms. Primer gap still open: 01_rl_primer.md 6.6 covers deal noise
  only; training-copy variability (now measured) deserves a section.
- Deals spent: panel 100000-100299, 900000-900499, 910000-910299, 920000-921999, 930000-930149, 931000-931049,
  932000-932299, 941000-943599, 950000-950999, 960000-960009, 970000-970999, 975000-975029. Unseen: 922000-929999,
  933000-940999, 944000-949999, 951000-959999, 961000-969999, 971000-974999, 976000+.
- Tools: `scripts/shop19_check.py` (lanes, pins, expected, validity, record, readout incl. S/N/budget and the Obelisk line;
  its diagnostics footer mixes blocks: label before quoting), `scripts/shop19_mac_lanes.sh`, `scripts/shop19_aov_check.py`,
  `scripts/voucher_rule.py` (whitelist v1), arm AOV in `rust_scripted_shop.py` (`--aov-production` for reserved blocks),
  `scripts/shop19_money_facts.py`, tests `test_shop19*.py`, `shop19/results/{pipeline,aov}.sh`.
- Incidents: coordinator ran `python3 -c "pass"` in an ssh command inside read-only `~/jru/shop18_work/run` (zsh failed
  first; nothing ran); coordinator's first AOV wait matched "stream pipeline ALLDONE" and woke early. Sub-agents: money
  agent `sed -i` once and `awk > file` rewrites on Linux, files in Mac /tmp, one unwrapped launch (killed in seconds), scp
  of a result bundle, one invalid discarded run; build agent one blocked foreground sleep, `sleep 1`/`sleep 5` inside ssh,
  scp of smoke bundle back, an untested draft commit; write-up agent did not invoke technical-writing. No python on Linux
  by anyone.
- Machines: Mac `~/jru/shop19_work/run` (production clone: 18 shop19 finals, raw fresh/panel results.json, uncompressed
  blinds.csv) and `~/jru/shop19_work/aov` (raw AOV results.json): **keep, read-only**. `~/jru/shop19_work/{build,money,
  voucher,page_writeup}`: scratch (money/ holds the raw money-facts games). `~/jru/shop10_run`-`shop17_run`,
  `~/jru/shop18_work/run` read-only; `~/jru/wt_launch` untouched. Heartbeat deleted at close.

# Handoff (updated 15 Nov 2026 by the shop18 thread mcp:9ed59ae1, close)

## Current: shop18 CLOSED: teacher v2 (exact slots the network can see) NO MEASURED READING on fresh deals; plain-vs-plain continuations differ +0.252; next = shop19 (Round 20), its own thread
- Facts (`rust_port/shop18/facts/facts.md` 1-5; deals 930000-930149, 931000-931049): LH2AO - AO +0.402 +/- 0.167 on
  fresh deals; LHK (LH cut to what shop12's loss could teach) - AO +0.233 +/- 0.167; LH's exact discards +0.169 +/- 0.110;
  shop12's teacher moved agreement only where its loss asked and plateaued by update ~80; LH's discard slot is among the
  ~3.5 ratio-scored discard slots (of ~200 legal) in 92% of labels, students copy it 14-24%; 16-19% of discard labels tie.
- Round 19 decided by recommendation (`owner_questions.md`, + AM1 at 07:24:55 SGT: gate on exact discard only; the
  original gate would also have passed). Plan `rust_port/shop18_plan.md` (sections 1-10). Sol plan r1 AGREE, result r1 AGREE.
- Built: `--teacher-target v2` (`lh_teacher.py`: exact slot on scored plays and ratio-scored untied discards, else
  play-or-discard; v1 unchanged), arms LHK and AOS (shadow LH labels on the network's own games) in
  `rust_scripted_shop.py`, `scripts/shop18_facts.py`, `shop18_ratio_check.py`, `shop18_probe.py`, `shop18_check.py`,
  `shop18_mac_lanes.sh`, tests `test_shop18*.py`, `shop18/results/{labels,pipeline}.sh`. Reserved-range guards now
  920000-921999.
- Result (fresh 920000-921999, 2,000 deals, AO): gate MET (+0.179 / +0.143 / +0.097); **P = shop18t - shop18c +0.064 +/-
  0.135 (CI -0.071 to +0.199), per copy -0.314 / +0.385 / +0.120: NO MEASURED READING**; route: another teacher round only
  with a new reason; shop18t not promoted. Descriptive: shop18d - shop18c +0.252 +/- 0.129; shop18t - shop18d -0.188 +/-
  0.133; panel AO t - c +0.087 +/- 0.341; wins 95 / 115 / 116 of 6,000; Obelisk 38 / 41 / 43 games, lead >= 10 on 1-4%.
- **Read the scope:** the intervals are deal uncertainty for these fixed trained copies, not training variability.
  shop18d differs from shop18c in seed AND in training on fresh deals: training deals are `TRAIN{seed}x<i>_<counter>`
  from counter 0 in every continuation since shop05, so seed-K continuations replay the lineage's deals (plan section 10
  correction; Sol r1 assumed seed-only). shop12's and shop13's trained verdicts carry the same scope.
- Write-up: entry 58 (main `site/lab_notebook.html#shop18-teacher-v2`, main aaed119c / 10481b98), Rust card shop18
  table; branch README a0934948; both URLs HTTP 200 with shop18 (checked by this thread).
- Costs measured: facts arms 900 LH games 1 h 59 min (W=9); shadow labels 1,800 games 3 h 29 min (W=8); training three
  waves of three lanes 62 min (786-821 steps/s per lane); fresh 18,000 AO games 2 h 00 min and panel 5,400 games 41 min (W=12).
- **Next (Sol result r1 next-pass view + built-in advisor), Round 20 by recommendation:**
  1. Noise or stream first: plain continuations from the shop13c finals on more fresh-stream seeds (and/or seed K with a
     fresh counter offset), evaluated at AO speed on a never-played block (e.g. 950000+), with the rule fixed before
     data. If they scatter as widely as shop18d, any recipe test needs many training copies (Sol: ~44 pairs for +0.15 at
     sd 0.35, illustrative); if they sit above shop18c, replaying lineage training deals costs blinds (a recipe finding).
  2. Then the late-game money ($48 -> $134 at shop entry, entry 57): the facts stage must first show what the money would
     buy and that it stays on the board (shop17: rule buys add no next-blind score and are often sold); only then a
     fixed-checkpoint rule.
  3. No further teacher round without a new mechanism. One cheap headroom check exists: a scripted "top-ratio discard" arm.
  Obelisk: tracking line stays in every readout; no build.
- Deals spent: panel 100000-100299, 900000-900499, 910000-910299, 920000-921999 (no base promoted on it, shop18d
  included), facts 930000-930149 and 931000-931049, labels 941000-943599. Unseen: 950000+ (and 922000-929999,
  932000-940999 are unplayed).
- Primer gap (write-up agent): `01_rl_primer.md` 6.6 covers deal noise only, not training-copy variability; worth a section.
- Incidents: sub-agents used foreground waits and `sed -i`/`perl -pi` on Linux, ran `python3 -c 1` on the Mac inside
  read-only folders twice (nothing written), scp'd probe outputs once; the coordinator ran one `git switch --detach` in a
  Mac scratch clone (failed on the `-q` bundle step before running; replaced by `git archive`). No python on Linux by anyone.
- Machines: Mac `~/jru/shop18_work/run` (production clone; raw fresh/panel results.json, the shadow labels
  `runs/shop18_labels/`, the nine finals shop18t/c/d_sK, uncompressed fresh `blinds.csv`): **keep, read-only**.
  `~/jru/shop18_work/{build,build2,lsmoke,smoke18,facts,tcheck,tcheck_old,page_writeup}`: scratch (facts holds the
  shadow and arms raw outputs; keep `facts/` for reference). `~/jru/shop10_run`-`shop17_run` read-only; `~/jru/wt_launch`
  untouched. Fresh-block `blinds.csv` committed gzipped. Heartbeat deleted at close.

# Handoff (updated 15 Nov 2026 by the shop17 thread mcp:12cd43c9, close)

## Current: shop17 CLOSED: LH v2 hand-play headroom on the shop13c finals HELPS, confirmed on fresh deals; next = shop18 (a stronger hand-play teacher), its own thread
- Facts stage: failure diagnosis on non-panel deals 900000-900399 (AO and OSAO, 1,200 games each; `shop17/facts/diagnosis.md`,
  `diagnosis.txt`, `scripts/shop17_diagnose.py`): 76% of AO games end at Ante 5+ or win; 807 of 1,177 losses at a Boss; lost
  blind median 0.76 of target; 51% of losses with a discard unused; Needle / Wall lose 2.5x / 2.0x the ante base rate; OSAO
  - AO -0.177 +/- 0.125 (unplanned, exploratory); the agent sells 30% of rule-bought jokers within one blind (4% of its own);
  money climbs $48 (Ante 4) to $134 (Ante 8) at shop entry.
- Round 18 decided by recommendation (`owner_questions.md`): measure LH v2 + AO (frozen as shop11) on shop13c_s1-s3; Obelisk:
  no build (3 of 1,200 AO games hold it), tracking kept; OSAO not promoted; late money = leading Round 19 candidate if
  hand-play teaching is set aside; shop13l vs shop13c recorded as an unread trained comparison.
- Result (plan `rust_port/shop17_plan.md` sections 9 AM1 forecast 0.129, 10 result): panel P = LH2AO - AO **+0.380 +/- 0.119**
  (CI +0.261 to +0.499; +0.273 / +0.317 / +0.550; gate 239 / 237 / 225; exploratory, reused panel); confirmation on fresh
  deals 910000-910299 (AO rerun as comparator) **+0.382 +/- 0.122** (CI +0.260 to +0.504; +0.417 / +0.383 / +0.347). Both
  HELPS, loophole reviews clean; **teacher pass ELIGIBLE** under the frozen rule (panel lower >= 0.17, confirmation lower > 0).
  Wins descriptive: 13 vs 8 (panel), 23 vs 16 (fresh) of 900. Sol plan r1 AGREE, result r1 AGREE.
- Evidence: `shop17/results/out/` (panel), `out_confirm/` (confirmation, decide_final.txt), `loophole_review.md`; data
  `data/jackdaw_0.2.3/` (+shopLH2AO rows and folders, adds only) and `data/shop17_confirm910000/`; reviews
  `advisor/shop17_plan_sol_r1.md`, `shop17_eval_sol_r1.md`. Tools: `scripts/shop17_check.py` (pins, expected, validity,
  record, readout with the Obelisk line, decide, smoke and calibration reports), `tests/test_shop17.py`, `shop17/build/*.sh`,
  `shop17/results_panel.sh`, `shop17/confirm.sh`.
- Write-up: entry 57 (main `site/lab_notebook.html#shop17-lh-headroom`), Rust card shop17 table; main 403ee315 / 5b2252d8 /
  aa71dcbf; branch README af71fafb; both URLs HTTP 200 with shop17 (checked by this thread).
- Costs measured: diagnosis games 1,800 in 20 min (W=8); calibration 600 games 45 min, panel 1,800 games 2 h 06 min,
  confirmation 1,800 games 2 h 22 min (W=9; LH games 62-74 s, AO 4-5 s).
- **Next (Sol result r1 next-pass view, built-in advisor):** shop18 = a stronger hand-play teacher. Eligibility authorises
  planning it, not an expected +0.38 for a student: shop12's teacher raised held-out agreement to 0.60-0.65 yet read
  +0.097 +/- 0.310. Freeze before data: matched plain continuations from the same finals, budget and deal streams; several
  training copies; identical test-time AO; separate label deals, held-out imitation checks and about 1,000 genuinely unseen
  evaluation deals (910000-910299 are now seen; use 920000+ or another fresh block); imitation measured on consequential
  late-game and student-visited states (DAgger-style labels on the student's own states are worth weighing), not
  agreement alone; predeclare the meaningful effect (1,000 deals reads about +/-0.17 at shop12's variance). Never reward terms.
  Obelisk: standing tracking line stays in every readout.
- Incidents: build sub-agent ran one `git checkout -- diagnosis.txt` in the Mac scratch clone (forbidden; nothing lost,
  rerun byte-identical) and short foreground sleeps; facts sub-agent two foreground waits; no python on Linux by anyone.
- Machines: Mac `~/jru/shop17_run` (clone at 08adcb1 + results commit a59515d) holds the raw panel and confirmation
  results.json: keep (read-only). `~/jru/shop17_work/` (build clone, smoke17, cal_out, diag_out, dev, probe, page_writeup):
  scratch; `smoke17` is shop17's smoke reference. `~/jru/shop10_run`-`shop16_run` read-only; `~/jru/wt_launch` untouched.
  Heartbeat deleted at close.

# Handoff (updated 14 Nov 2026 by the shop16 thread mcp:85ac75cc, close)

## Current: shop16 CLOSED: owner-fit xMult buy filter OSAO NO MEASURED READING (-0.046 +/- 0.140); next = shop17, its own thread, starting with a failure diagnosis on non-panel deals
- What ran: OSAO = OH's executor, variant O (owner-fit xMult buys: shop15 fit + Flower Pot never + Baron only if deck
  < 52 or >= 5 Kings, Mime not required; shop14's sale step unchanged; no Planets), then AO, on the fixed shop13c_s1-s3
  finals, no training. Plan `notes/decisions/rust_port/shop16_plan.md` (8 Sol plan should-fixes, 9 AM1 forecast 0.144
  from non-panel calibration 900000-900099, 10 result); Round 17 decided by recommendation (`owner_questions.md`).
- Result (95%, k = 1; gate MET 149 / 158 / 154): P = OSAO - AO -0.046 +/- 0.140 (CI -0.186 to +0.095), per copy
  +0.10 / -0.23 / -0.01: **NO MEASURED READING**; the forecast held. Descriptive: OSAO - FSAO +0.022 +/- 0.052 (stated
  uninformative before data: O differs from FS in 4-7% of games); OSAO - OHAO +0.123 +/- 0.133 (cannot rescue the
  primary); wins 13 vs 8 of 900 (no claim). In practice O = "never buy Flower Pot or Baron": 79 Flower Pot and 46 Baron
  offers declined (36 / 38 / 44 games per copy with a decline); Baron's condition never held (123 of 125 owner checks
  read 52 cards and 4 Kings, 2 read 53 cards with 3 or 4 Kings; never < 52 cards, never 5 Kings). Sol plan r1 AGREE, result r1 AGREE (awk).
- Evidence: `shop16/results/out/` (readout incl. the Obelisk line, validity, E16, results.sha256 65f7c0d0), build
  `shop16/build/` (smoke incl. refactor check, calibration, obelisk_repro), reviews `advisor/shop16_plan_sol_r1.md`,
  `shop16_eval_sol_r1.md`; data `data/jackdaw_0.2.3/` (shop13c_sK+ov2+shopOSAO rows and folders incl. oh_owner.csv).
- Write-up: entry 56 (main `site/lab_notebook.html#shop16-owner-fit`), Rust card shop16 table; main 21eaecd2 / b8bca528 /
  e4f137fc; branch README 21771cae; both URLs HTTP 200 with shop16 (checked by this thread).
- Costs measured: build + smoke + calibration 25 min (Opus sub-agent; calibration 900 games 7 min at W=9); panel 1,800
  games 20 min at W=8.
- New tools: variant "O" in `owner_habits_rule.py` (owner fit, deck count = 4 card areas + sim.pending_deck_bottom,
  Stone not a King, O-only `owner_rejects` / `oh_owner` stream; shop14/15 configs byte-identical, pinned by hash in
  tests), arm OSAO, `scripts/shop16_check.py` (verify-pins, expected, validity incl. FSAO control, record, readout with
  the **Obelisk tracking line built in**, `obelisk` reproduction, smoke-report, calibration-report), `tests/test_shop16.py`,
  `shop16/results_panel.sh`.
- **Next (built-in advisor, Sol result r1 next-pass view):** six test-time shop arms on these copies (OH, P, X, F, FS, OS)
  all contain zero with point estimates at or below zero; do not make shop17 another buy-list variant on this panel.
  The owner's conditions (Baron's deck fixing, Obelisk's lead) are about deck building and hand play around the buy,
  which the agent does not do. shop17's facts stage: a failure diagnosis on non-panel deals 900000+ (calibration games
  exist; about 7 min per 900 more): where AO games end; whether a rule-bought joker's condition is met in later hands;
  what the sold joker was contributing. Then Round 18 (by recommendation) chooses: a training-side feature or teacher,
  the sale valuation, or other; plus whether to build a fresh confirmation deal set (about 1,000 unseen deals, about an
  hour on the Mac). **Obelisk:** under test-time passes with fixed weights the AO line cannot move (identical every
  pass); the fix question (feature, teacher scenarios, or buy filter) goes to Round 18. Never reward terms.
- Process correction (/correct): a build sub-agent ran python on the Linux box in two passes running (shop15 `python3 -`,
  shop16 `python3 --version`; nothing computed). Every sub-agent brief now opens with the no-python rule and names
  version checks explicitly as forbidden.
- Machines: Mac `~/jru/shop16_run` (clone at 31ef3d6 + results commit a5f5aef) holds the raw results.json: keep
  (read-only). `~/jru/shop16_work/smoke_out` (and `cal_out`) is shop16's smoke reference: keep until the next refactor check.
  `~/jru/shop14_work/smoke_out` and `~/jru/shop15_work/smoke_out` keep too (shop16's check passed against them; OSAO
  and variant code still in use). `~/jru/shop10_run`-`shop15_run` read-only. `~/jru/wt_launch` untouched.

# Handoff (updated 14 Nov 2026 by the shop15 thread mcp:0e00df25, close)

## Current: shop15 CLOSED: OH component ablation, four arms all NO MEASURED READING; next = shop16 (owner-fit buy filter), its own thread
- What ran: four test-time arms on the fixed shop13c_s1-s3 finals, each one part of shop14's OH then AO, no training:
  PAO (Planets only), XAO (xMult buys, 23 keys, no sale), FAO (xMult buys that fit: Duo/Trio/Family/Order/Tribe only if
  the most-played hand contains their trigger; other 18 keys pass), FSAO (fit + shop14's sale step). Plan
  `notes/decisions/rust_port/shop15_plan.md` (sections 8 Sol plan should-fixes, 9 AM1 forecasts from non-panel
  calibration 900000-900099, 10 result should-fixes); Round 16 decided by recommendation (`owner_questions.md`).
- Result (Bonferroni k=4, z 2.4977; gates all MET): PAO -0.023 +/- 0.134, XAO -0.076 +/- 0.103, FAO -0.056 +/- 0.107,
  FSAO -0.068 +/- 0.186: **all NO MEASURED READING**. Descriptive: FSAO-FAO -0.012 +/- 0.124; FAO-XAO +0.020 +/- 0.028
  (uninformative, stated before data); each arm minus shop14's OHAO +0.09 to +0.15 (cannot rescue a primary). PAO's
  forecast missed (0.070 vs 0.134). Exploratory follow-up on a reused panel. Sol plan r1 AGREE, result r1 AGREE (awk).
- Evidence: `notes/decisions/rust_port/shop15/results/out/` (readout, validity, E15, results.sha256 74c7510a),
  `shop15/results/obelisk_tracking.txt`, build `shop15/build/` (smoke incl. refactor check, calibration), reviews
  `advisor/rust_port/shop15_plan_sol_r1.md`, `shop15_eval_sol_r1.md`; data `data/jackdaw_0.2.3/` (shop13c_sK+ov2+shopPAO /
  XAO / FAO / FSAO rows and folders). Write-up: entry 55 (main `site/lab_notebook.html#shop15-oh-ablation`), Rust card
  shop15 table; main 159b2e50 / b457001a / 306d7f35; branch README 562cf29c / a66f8318; both URLs HTTP 200 with shop15.
- Costs measured: build + smoke + calibration 28 min (Opus sub-agent); 15-cell panel 43 min at W=9.
- New tools: `owner_habits_rule.fire(..., variant=)` with variants P / X / F / FS (`VARIANTS`, `fits`, `CONTAINS`,
  `HAND_TRIGGER`, `config(variant)`; True = shop14's OH byte for byte), arms PAO XAO FAO FSAO, `scripts/shop15_check.py`
  (verify-pins, expected, validity, record, readout with Bonferroni, smoke-report, calibration-report),
  `tests/test_shop15.py`, `shop15/results_panel.sh`.
- **Owner input this pass (for Round 17, recorded in owner_questions.md Round 16 follow-up and design_ideas.md):**
  owner-fit buy filter: Flower Pot never; Baron only if the deck is < 52 cards or holds >= 5 Kings (Mime not required);
  on Pair / Two Pair games Trio, Family, Tribe do not fit, Duo does. Obelisk: build a lead of about 10 (early) / 6-7
  (late) on the most-played hand, then play only other hand types; the agent never builds it (lead >= 10 on 0-2% of
  Obelisk hands). **Standing item: every pass reports the Obelisk tracking line** (games holding per copy, top-hand rate
  vs same antes without, lead >= 6 / >= 10 by Antes 1-5 / 6+, board xMult); a fix goes to a questions round after a few
  passes if nothing changes.
- Next (Sol eval r1 note 6): shop16 = the owner-fit filter as a new test-time policy on the same copies against AO
  (with or without the sale step), primary and precision expectation frozen
  before data, non-panel calibration for exposure, independent deals or copies before any exploratory gain is treated
  as confirmed. Round 17 decided by recommendation in its own thread. Nothing tuned on panel deals 100000-100299:
  Flower Pot, Baron and Trio/Family/Tribe rest on the owner's words; dropping Obelisk from the buy list may rest only on
  the owner's words (the owner said: track it a few passes, fix later) or on a re-measurement on non-panel deals 900000+, never on
  the Obelisk numbers above (measured on panel deals). shop15's per-key panel counts have now been seen too.
- Incidents: build sub-agent ran one empty `python3 -` on Linux (nothing computed, logged); write-up agent used awk/ps/ss
  on Linux (no python). Owner-input time labels corrected to commit times.
- Machines: Mac `~/jru/shop15_run` (clone at bb6d80fd + results commit) holds the raw results.json: keep (read-only).
  Keep `~/jru/shop14_work/smoke_out` and `~/jru/shop15_work/smoke_out` until shop16's refactor check has passed (it compares
  OH/OHAO and the shop15 arms against them); the rest of `shop15_work` / `shop14_work` can go.
  `~/jru/shop10_run`-`shop14_run` read-only. `~/jru/wt_launch` untouched. Heartbeat deleted at close.

# Handoff (updated 14 Nov 2026 by the shop14 thread mcp:d7bc5196, close)

## Current: shop14 CLOSED: owner's shop habits as test-time rule OH NO MEASURED READING (-0.169 +/- 0.169, upper end +0.000294); next = shop15 (OH component ablation), its own thread
- What ran: OH (`scripts/owner_habits_rule.py`) on the fixed shop13c_s1-s3 finals, no training: at the agent's own shop
  exit, before AO: (b) buy the leftmost affordable xMult joker (23-key list, Round 15 Q2), (c) on a full board sell a
  decaying joker first, else the min `Valuation.remove`, guards J and M; (a) buy and use every affordable Planet for the
  most-played hand. Arms OHAO (primary), OH, and A/AO reruns that matched shop13's record row for row. Plan
  `notes/decisions/rust_port/shop14_plan.md` (sections 8 Sol should-fixes, 9 AM1 forecast ~0.2, 10 Baseball correction);
  Round 15 decided by recommendation (`owner_questions.md`).
- Result: gate MET (194/213/214 changed games). P = OHAO - AO -0.169 +/- 0.169 (CI -0.338 to +0.000294), per copy
  -0.10 / -0.23 / -0.18: **NO MEASURED READING**, narrowly (HURTS needs upper < 0). Descriptive: OH - A -0.164 (CI
  -0.321 to -0.008); OHAO - OH +0.293; Antes 1-4 -0.014; wins 13 vs 8 of 900 (no claim). Post-treatment groups (not
  effects): any-sale games 510 / -76 paired blinds, xMult without sale 63 / -52, Planet only 48 / -24. OH made 933 xMult
  buys with 784 sales (581 by valuation, not decaying). Sol plan r1 AGREE, result r1 AGREE (awk recomputation).
- Evidence: `notes/decisions/rust_port/shop14/results/out/` (readout, validity, verify_pins, E14), build `shop14/build/`
  (smoke), reviews `advisor/rust_port/shop14_plan_sol_r1.md`, `shop14_eval_sol_r1.md`; data `data/jackdaw_0.2.3/`
  (shop13c_sK+ov2+shopOH / +shopOHAO rows and shop_baseline folders incl. oh_log.csv). Write-up: entry 54 (main
  `site/lab_notebook.html#shop14-owner-habits`), Rust card shop14 table, main febe5b76 / 49b8d58d / 07466c13 pushed,
  both URLs HTTP 200 with shop14; branch README row 6ff04478.
- Costs measured: build + smoke 14 min (Opus sub-agent); 12-cell panel 38 min at W=9 (about 1.7 s per game).
- New tools: `scripts/owner_habits_rule.py` (OH, Tracker, config), arms OH / OHAO in `rust_scripted_shop.ARMS`,
  flag-keyed oh stream/identity/summary/record in `rust_shop_panel.py`, `scripts/shop14_check.py` (verify-pins,
  expected, validity with control reproduction + prefix identity + OH accounting, record, readout, smoke-report),
  `tests/test_shop14.py` (24), pipeline `shop14/results_panel.sh`.
- Next (Sol eval r1 note 8, built-in advisor): do not promote OH as a teacher. shop15 (thread mcp:0e00df25-b445-4485-bdfe-c7d635569786, launched at close) = an ablation of OH's parts on the
  same shop13c copies against AO: Planets only; xMult buys without sales; xMult with a fit-to-hand condition (a joker
  whose trigger matches the copy's played hands). **Every variant is fixed on non-panel deals before any panel; nothing
  is tuned on these 300 deals** (selection after data). Primary frozen before running; minimum checks; reuse OH's code.
  Round 16 decided by recommendation in its own thread.
- Machines: Mac `~/jru/shop14_run` (clone at 0154a4dc + results commit) holds the raw results.json (sha in
  `shop14/results/out/results.sha256`): keep. `~/jru/shop14_work/` (build, pre, smoke, checks, page_writeup) can go.
  `~/jru/shop10_run`-`shop13_run` kept read-only. `~/jru/wt_launch` untouched. Heartbeat deleted at close.

# Handoff (updated 14 Nov 2026 by the shop13 thread mcp:2be92d77, close)

## Current: shop13 CLOSED: late-game training starts NO MEASURED READING (+0.084 +/- 0.333); next = shop14 (owner's shop habits as a test-time rule, fixed in Round 14 Q9)
- What ran: shop13l_sK = shop12c_sK final +1M steps on obs v2 with half the training games started from a saved Ante 4+
  state of copy K's own greedy game on training-only deals 13,000,000 + K x 100,000 + j (`scripts/late_starts.py`;
  restore = exact replay of the deal and actions via reset_one/step_one, state hash checked on every restore; no native
  change); shop13c_sK = the plain +1M. Plan `notes/decisions/rust_port/shop13_plan.md` (AM1: exposure gate 0.25 -> 0.15
  from smoke episode lengths, 15:28 SGT, before production); Round 14 decided by recommendation (`owner_questions.md`).
- Result: exposure gate MET (0.245 of policy steps in every copy; late games 33 steps vs 104 fresh). P = shop13l+AO -
  shop13c+AO +0.084 +/- 0.333 (CI -0.249 to +0.418), per copy -0.37 / +0.26 / +0.37: **NO MEASURED READING** (forecast).
  Descriptive: arm A +0.068; vs shop12c+AO +0.351 +/- 0.330 (confounded with +1M training); Antes 1-4 -0.077; Ante 5+
  among reaching games +0.26 (unpaired); wins AO 21 vs 8, A 17 vs 7 of 900 (no win-rate claim). Sol plan r1 AGREE, result r1 AGREE.
- Evidence: `notes/decisions/rust_port/shop13/results/` (out/readout, validity, training/ manifests + late-start logs,
  banks_status, pipeline.sh), build `shop13/build/` (spike, replaytest, smoke); data `data/jackdaw_0.2.3/` (shop13l/shop13c rows).
- Costs measured: banks 3 x 10,000 games in 6.5 min (parallel); training wave shop13c 21 min, wave shop13l 23 min;
  12-cell panel 27 min at W=12.
- New tools: `scripts/late_starts.py` (record / replaytest / exposure / summary; LateStartLayer), trainer flags
  `--late-starts DIR --late-frac P` (absent by default), `scripts/shop13_mac_lanes.sh`, `scripts/shop13_check.py`.
  Note: GATE_EVERY must sit on the 50k checkpoint grid (smoke 1 stopped on 51,200).
- Known stale tests (before shop13): test_reevaluate_modes (v2 rows), test_shop09_versioning and test_shop10_registry
  (registry assertions predating shop12's v2 rows); fix when convenient.
- Next: shop14 = the owner's habits as test-time shop rule OH on the **shop13c finals** (Sol eval r1 note 7), OH+AO vs AO,
  firing-exposure gate, reads to about +/-0.11; its own thread.
- Machines: Mac `~/jru/shop13_run` (clone at 4ba22ae6 + results commit) holds the six finals, banks (runs/shop13_banks)
  and raw results.json (sha b3a281f4): keep. `~/jru/shop13_work/` (spike, smoke, smoke_old, banktest, page_writeup) can go.
  `~/jru/shop10_run`, `shop11_run`, `shop12_run` kept. `~/jru/wt_launch` untouched. Heartbeat deleted at close. Write-up done: entry 53 (`site/lab_notebook.html#shop13-late-starts`) and the Rust card shop13 table on main bd1a984a/2f00ec07/e4a89074, README row f5b67c5b; both URLs HTTP 200 with shop13 content. Thread settled.

# Handoff (updated 14 Nov 2026 by the shop12 thread mcp:67713d3e, close)

## Current: shop12 CLOSED: LH v2 hand-play teacher NO MEASURED READING (+0.097 +/- 0.310); next = the pass after shop12
- What ran: LH v2 as a teacher (an imitation step after every PPO update toward LH's choice; plays exact, discards by
  kind; never a reward term) on the shop10v_s1-s3 finals, +1M steps on obs v2 (shop12t_sK), against the plain +1M
  continuation (shop12c_sK); labels from each copy's own 600 LH2AO games on fresh deals 31K000-31K599 (5,333-5,668
  used labels per copy, 10% held out). Plan `notes/decisions/rust_port/shop12_plan.md`; Round 13 decided by
  recommendation (`owner_questions.md`); Sol plan r1 DISAGREE (hook saved into checkpoints; fixed, smoke-tested).
- Result: manipulation gate MET (held-out agreement with LH +0.175 / +0.167 / +0.171 over the control). P =
  shop12t+AO - shop12c+AO +0.097 +/- 0.310 (CI -0.214 to +0.407): **NO MEASURED READING** (forecast before data).
  Descriptive: arm A +0.163; vs shop10v+AO +0.234; vs LH2AO (reference) -0.186; Antes 1-4 +0.05 (no measured early
  loss); wins AO 14 vs 10 of 900; rerolls per visit up in copies 1-2, down in copy 3. Sol result r1 AGREE.
- Evidence: `notes/decisions/rust_port/shop12/results/` (readout, validity, labels/, training/), build evidence
  `shop12/build/` (pilot, smoke, smoke2, preflight); reviews `advisor/shop12_plan_sol_r1.md`, `shop12_eval_sol_r1.md`;
  data `data/jackdaw_0.2.3/` (shop12t/shop12c rows). Write-up: entry 52 on main (`site/lab_notebook.html#shop12-lh-teacher`),
  Rust card shop12 table, main 17c33e34 / 0eb0fe37 / a1107d3a pushed (both URLs HTTP 200 with shop12); branch README row
  6f9b8734.
- Costs measured: labels 1,800 LH2AO games in 3 h 27 min (W=10-11); training 2 waves x 3 lanes, 21 min each; 12-cell
  panel 26 min at W=12.
- New tools: `scripts/lh_teacher.py` (record / summary / agree; teacher_nll; attach), trainer flags
  `--teacher-labels/-coef/-steps/-batch` (absent by default), `scripts/shop12_mac_lanes.sh`, `scripts/shop12_check.py`,
  `play_seed(..., lh_sink=...)`, build checks `smoke_check.py`, `replay_check.py`.
- Owner this session: Round 10 Q7 answered (own play: level the most-played hand, hunt xMult incl. scaling; sell weak or
  decaying jokers for xMult unless they feed the only Mult source; `owner_questions.md`, examples under
  `rust_port/shop12/owner_play/`). Upstream jackdaw issue: the owner asked for a Sol audit and, if not already
  reported/fixed, an Opus fix and a PR upstream; thread "jackdaw upstream: obs leak audit + PR"
  (mcp:e633592d-6173-4968-9981-003ae44f46bb) owns it.
- Next (rule of the plan for this outcome, Sol's view): the next round weighs late-game training starts (Round 10 Q1 C)
  against a larger teacher pass, plus the owner's shop habits as a test-time scripted rule; decided by recommendation
  under the standing instruction, in thread "shop13 next pass" (mcp:2be92d77-a5df-4033-93b0-f8bf04d3d29d, Opus 5.5
  medium, this worktree), launched at the shop12 close.
- Machines: Mac `~/jru/shop12_run` (clone at 3f327d6) holds the six finals (shop12t/shop12c), the labels
  (runs/shop12_labels, 31 MB) and the raw results.json (sha 9d4a7dd4): keep. `~/jru/shop12_work/` (pilot, smoke,
  check_build, page_writeup) can go. `~/jru/shop10_run`, `~/jru/shop11_run` kept. `~/jru/wt_launch` untouched.
  Heartbeat deleted at close.

# Handoff (updated 14 Nov 2026 by the shop11 thread mcp:69c2031c, close)

## Current: shop11 CLOSED: LH v2 + AO HELPS (Round 10 Q1 rule); next = an LH hand-play teacher plan
- What ran: LH v2 (scripted honest lookahead hand play from Ante 5) and AO as a 2x2 on the shop10v_s1-s3 finals, all on
  obs v2, panel 100000-100299. New cells LH2 and LH2AO (6 x 300), paired with shop10's recorded A and AO. Plan
  `notes/decisions/rust_port/shop11_plan.md` (Sol plan r1 AGREE); Round 12 decided by recommendation (`owner_questions.md`).
  Build: arm `LH2AO` (lh=2, ao=True), flag-keyed panel summary/export, `scripts/shop11_check.py`, `tests/test_shop11.py`.
- Result: P = LH2AO - AO +0.420 +/- 0.122 (CI +0.298 to +0.542), per copy +0.470 / +0.480 / +0.310; exposure gate met
  (229 / 225 / 227 games); loophole review clean; Sol result r1 AGREE: **HELPS**. Descriptive: LH2 - A +0.352,
  LH2AO - LH2 +0.337, AO - A +0.269, interaction +0.068 (CI -0.017 to +0.153; gains roughly add). Wins of 900: A 7, AO 9,
  LH2 11, LH2AO 12 (no win-rate claim). Validity PASS incl. Ante 1-4 identity with shop10's A/AO on every deal.
- Cost measured: 1,800 LH games in 3.3 h at W=12 (about 45-54 s per LH game, vs about 2 s without LH).
- Evidence: `notes/decisions/rust_port/shop11/results/` (readout.txt/json, validity.txt/json, loophole_review.md,
  panel_status.txt, smoke.txt, panel.sh, smoke.sh); reviews `advisor/shop11_plan_sol_r1.md`, `advisor/shop11_eval_sol_r1.md`;
  data `data/jackdaw_0.2.3/` (+shopLH2, +shopLH2AO rows). Write-up: entry 51 (main `site/lab_notebook.html#shop11-lh-v2-ao-2x2`),
  Rust card shop11 table, main fc0af819 pushed; branch README row c1f81c0c. Published:
  http://lostcase.taile462c1.ts.net:8080/lab_notebook.html and http://lostcase.taile462c1.ts.net:8080/results_dashboard.html
- Next (fixed by the rule, decided by recommendation under the standing instruction, reported to the owner): a plan that
  teaches hand play from LH as a teacher, never a reward term. Sol's notes for it (eval r1 note 5): labels on fresh training
  deals, never the panel; keep LH's gates, independent RNG, legal mapping and isolation; report teacher coverage,
  step-asides and changed-label rates; a pre-registered controlled continuation, AO kept consistently, several copies on
  the unchanged panel with wins/tail diagnostics. Earlier lookahead clones (entries 33-34) did worse than PPO + C.
- Next pass LAUNCHED (correction, about 08:15 SGT): thread "shop12 LH hand-play teacher" mcp:67713d3e-f38f-4ae3-a943-7fadfdc784e4. Rule: a pass is not closed until its next-pass thread is launched.
- Machines: Mac `~/jru/shop11_run` (clone at 1c53de3) holds the only copies of the two raw results.json
  (sha 06b76494 / 6a046c37) and their checkpoints: keep until the teacher pass no longer needs them. `~/jru/shop10_run`
  kept (shop10v finals). Scratch `~/jru/shop11_work` (build clone, page_writeup) can go. `~/jru/wt_launch` untouched.
  Heartbeat deleted.
- Still open, not urgent: Round 10 Q7 (owner's own play); the upstream jackdaw issue needs the owner's yes.

# Handoff (updated 14 Nov 2026 by the shop10 build thread mcp:d8d24530, close)

## Current: shop10 CLOSED (shop10v finals = the base); shop11 LH v2 + AO 2x2 running in its own thread
- What ran: the three shop04c finals continued +1M steps on obs v2 (shop10v_s1-s3, shop08c's recipe + `--obs-version v2`),
  then a 12-cell v2 panel (shop10v and shop08c, arms A and AO). Plan `notes/decisions/rust_port/shop09_next_plan.md`
  (owner-approved 14 Nov about 00:29 SGT). Frozen pre-registration `notes/decisions/rust_port/shop10/preregistration.md`
  (sha256 b62035c7..., freeze commit 3a76505, `freeze.sha256`); amendment AM1 (concrete panel commands, `results/panel.sh`).
- Result (descriptive; no decision rule): R1 shop10v+AO minus shop04c+ov2+AO -0.066 [-0.373, +0.242]; R2 vs shop08c+ov2+AO
  -0.183 [-0.523, +0.157]; arm A -0.016 and -0.143. Wins AO 9 / 9 / 13, A 7 / 5 / 14 of 900. Training 20.6 min, all gates
  pass, no recovery, finals at START + 1,000,960. Validity PASS. The shop10v finals are the base (fixed before the data).
- Evidence: `notes/decisions/rust_port/shop10/results/` (README.md, readout.txt, training/); data `data/jackdaw_0.2.3/`
  (+ov2 rows for shop10v and shop08c). Reviews `notes/decisions/rust_port/advisor/shop10_{code_sol_r1,r2,r3,freeze_sol_r1,eval_sol_r1}.md`
  (code r1/r2 DISAGREE fixed, r3 AGREE; freeze r1 AGREE; eval r1 AGREE). Write-up: entry 50 (main
  `site/lab_notebook.html#shop10-obs-v2-continuation`), Rust card shop10 table, main 9fd7e7ca pushed; branch README row.
  Published: http://lostcase.taile462c1.ts.net:8080/lab_notebook.html and http://lostcase.taile462c1.ts.net:8080/results_dashboard.html
- Owner instructions from this session (in force): AGENTS.md "Tests: the minimum, then run" and `notes/minimum_tests.md`;
  decide next-pass questions on the recommendation and keep the owner updated (`owner_questions.md`, standing
  instruction, with its exceptions); the Mac is available until the owner says no.
- Next: thread "shop11 LH v2 + AO 2x2" (mcp:69c2031c-7d80-4fc0-8aee-d7fdbfba09a2) owns the next pass (plan
  `notes/decisions/rust_port/shop11_plan.md`, Round 12 decided by recommendation); its panel is projected at 7-8 h.
- Still open, not urgent: Round 10 Q7 (owner's own play); posting the upstream jackdaw issue needs the owner's yes.
- Machines: Mac `~/jru/wt_launch` clean at 4bbcc87. `~/jru/shop10_run` (frozen clone 3a76505, shop10v finals, panel
  outputs) and `~/jru/shop10_work/module` (the pinned training module a6471310) are kept for shop11; scratch under
  `~/jru/shop10_work/` (smoke, smoke2, smoke_r1, idsmoke*, devA/devB/devFix, t2/t3, clean1, page_writeup) can go once
  shop11 no longer needs the smoke models. Build heartbeat deleted.

The shop09 build-thread handoff follows, unchanged.

# Handoff (updated 13 Nov 2026 by the shop09 build thread mcp:e0016466, close)

## Current: shop09 CLOSED: ESCALATE_TO_OWNER (D -0.107 [-0.369, +0.156]); owner answered Round 11 (Train first); next: the plan from "shop09 escalation questions"
- What ran: obs v2 (the public observation, both routes: gates F and J, fail-closed, Stone rankless/suitless with
  {Vampire, Midas Mask} suppression over every owned card, L7 tally suppression, times_played zeroed, S9 constant table
  seed, versioning/provenance with +ov2 names), LH v2 (built and tested, not run), and the re-evaluation of the shop04c
  finals (trained on v1) under obs v2: arms A and AO, 300 panel deals x 3 copies, no training. Plan
  `notes/decisions/shop09_plan.md` (owner-approved fc65ff9). Frozen pre-registration
  `notes/decisions/rust_port/shop09/preregistration.md` (sha256 9e22b600..., freeze commit 70731034; pins
  `expected_identities.json` aa597138, `v1_reference_manifest.json` b40e4fc6, v2 digest 7d6e2895; `freeze.sha256`).
- Result: validity PASS (six cells, no masks taken, dead ends or truncations; identities equal the pin). D = (v2 + AO)
  minus recorded v1 shop04c_sK+shopAO = -0.107 +/- 0.263 (CI -0.369 to +0.156) -> **ESCALATE_TO_OWNER** (lower end below
  -0.3; at this width any estimate below about -0.037 fires). Per copy -0.293 / +0.107 / -0.133. Arm A descriptive -0.114
  (-0.358 to +0.129). Wins AO 9 v 10, A 5 v 8 of 900. Exposure: about 1 decision in 42 with a condition present.
  Panel 25 min 52 s on 9 workers.
- Evidence: `notes/decisions/rust_port/shop09/results/` (README.md, validity, readout, panel_log.txt); data
  `data/jackdaw_0.2.3/` (per_seed shop04c_sK+ov2 and +ov2+shopAO; shop_baseline/shop04c_sK+ov2+ownshop, +ov2+shopAO).
  Build evidence `notes/decisions/rust_port/shop09/{facts,blast,build}/`, `stone_audit.md`, Stone sweep
  (`build/stone_sweep_report.md`). Reviews `notes/decisions/rust_port/advisor/shop09_{code_sol_r1,code_sol_r2,
  freeze_sol_r1,freeze_sol_r2,eval_sol_r1}.md` (code r1 DISAGREE fixed, r2 AGREE; freeze r1 DISAGREE fixed, r2 AGREE;
  eval r1 AGREE).
- Write-up: entry 49 (main `site/lab_notebook.html#shop09-obs-v2`), dated corrections to entries 47 and 48 and the
  shop07/shop08 card text, the shop09 table on the Rust card (page rebuilt on the Mac), main b64f0c7 pushed; README
  obs v1/v2 note and +ov2 row on this branch; correction rows in the campaign log (12:20Z). Published:
  http://lostcase.taile462c1.ts.net:8080/lab_notebook.html and http://lostcase.taile462c1.ts.net:8080/results_dashboard.html
- Upstream: `notes/decisions/rust_port/shop09/upstream_issue_draft.md` (base encoder: discard histogram, outs on the
  exact pile, Stone fields, times_played). DRAFT: posting needs the owner's yes.
- Owner Round 11 (`owner_questions.md`): "go with all your recommendations": Q1 Train first (training permission
  granted), Q2 base = v2-trained copies with two descriptive readouts (vs the shop04c finals on v2, vs shop08c on v2),
  Q3 Mac back, Q4 Keep (3 x 300, rule shape), Q5 2x2 measurement next; Q6 (Round 10 Q7, own play) still open. The
  questions thread "shop09 escalation questions" (mcp:1901b26b-e458-4eff-aea6-98d43b7319be) writes
  `notes/decisions/rust_port/shop09_next_plan.md` (facts, advisor, Sol) and needs the owner's explicit approval of that
  plan before any build or training; then a new build thread from the plan.
- Known limits carried forward: no cross-route test of info score/* after a score-suppressed observation; the v1 golden
  covers the shop03 flags only; the Stone sweep covers single-joker boards and the specified Pareidolia and Blueprint variants, not arbitrary boards or multi-step search; the native module hash depends
  on the build directory (the source is pinned by the v2 digest).
- Machines: Mac `~/jru/wt_launch` clean at 4bbcc87; nothing running. Done at the close (after Sol close-out r2
  AGREE): Mac `~/jru/shop09_run`, `~/jru/shop09_work` and `~/jru/shop09_freeze_7073103.bundle` removed; build
  heartbeat deleted (see the close row). The run's results.json
  (sha256 49e9ce1f) is not kept beyond the committed rows and readouts.

The shop09 questions-thread handoff (at the build launch) follows, unchanged.

# Handoff (updated 13 Nov 2026 by the shop09 questions thread, at launch of the build thread)

## Current: shop09 plan APPROVED; build thread "shop09 build" (mcp:e0016466-10cf-4624-b367-8d0e6ea70166) launched
- Plan `notes/decisions/shop09_plan.md` (obs v2 honesty fix on both routes, LH v2, re-evaluation of the shop04c finals
  with the 6b rule; no training). Sol plan r1 OBJECT, r2 OBJECT, r3 AGREE (`advisor/rust_port/shop09_plan_sol_r{1,2,3}.md`).
  Owner approval 13 Nov 2026 ("sure do this"), all six section-10 decisions as recommended (`owner_questions.md`
  "shop09 plan approval").
- Owner round 10: Q1-Q5 as recommended; Q6 = fix hidden information first; 6a, 6b = A; Q7 open (refining). Audit
  `advisor/rust_port/shop09_honesty_audit_sol_r1.md`; facts `shop09_facts.md` (section 8 corrects the legacy-preview claim).
- Build thread "shop09 build" (Opus 5.5 medium, this worktree) runs plan section 7 and launches "shop09 runs" after the
  freeze. Next after it: a questions thread for the LH v2 + AO measurement on obs v2 (all four cells).
- Machines: nothing runs at launch; Mac `~/jru/wt_launch` clean at 4bbcc87 per the shop08 close.

The shop08 build-thread handoff follows, unchanged.

# Handoff (updated 12 Nov 2026 by the shop08 build thread mcp:3abfd0a1, close)

## Current: shop08 CLOSED: NO MEASURED READING (-0.040 [-0.345, +0.265]); next: the questions round for the next pass
- What ran: learned joker reordering. shop08r_s1-s3 (shop-only SwapJokersLeft, cap 10 per visit, SWAP column 62, AM1
  swap-logit offset) against shop08c_s1-s3 (plain +1M continuation), both from the shop04c finals, both evaluated greedy
  with AO on (primary) and off. Frozen pre-registration `notes/decisions/rust_port/shop08/preregistration.md` (sha256
  1975e480..., freeze commit ffe0599, amendment AM1 owner-approved before production). Plan `notes/decisions/shop08_plan.md`
  (owner-approved, 3161179). Campaign log: this pass from 2026-11-11T12:42Z.
- Result (order T -> V -> E -> P): T pass x6; V pass (12 cells x 300, no masks taken, dead ends or truncations; control 0
  swaps); E met (169 / 122 / 45 AO-on games with an agent swap; bar 30); primary shop08r+AO minus shop08c+AO = -0.040
  [-0.345, +0.265], per copy +0.410 / -0.353 / -0.177: **NO MEASURED READING** (not evidence of no effect). Descriptive:
  AO off -0.029 [-0.317, +0.259]; AO effect r +0.302, c +0.313, interaction -0.011; vs shop04c+AO r +0.126, c +0.166.
  Wins AO-on 16 vs 12 of 900. Swap readouts: undo shares 41 / 33 / 34% (greedy panel; training 20 / 13 / 7%, not matched),
  cap-hit visits 67 / 22 / 9 hold 58.6 / 44.4 / 50.6% of swaps; ante rise is s1 only (Sol eval r1 finding 6).
- Evidence: `notes/decisions/rust_port/shop08/results/` (training/{control,treatment}_arm_summary.md; eval/RESULTS.md,
  verdict.txt, readouts.txt, primary_ungated.txt, secondary_*.txt, V.json, E.json). Data `data/jackdaw_0.2.3/` (per_seed
  shop08{c,r}_sK and +shopAO; shop_baseline/shop08{c,r}_sK+ownshop, +shopAO with swaps.csv). Reviews
  `advisor/rust_port/shop08_*` (facts, plan, code, freeze: OBJECT fixed, then AGREE; A3 escalation r1: RECOMMEND B, which became AM1; runs control /
  treatment / eval r1: AGREE).
- Write-up: entry 48 (main `site/lab_notebook.html`, id `shop08-learned-order`), shop08 table on the Rust card (main
  `scripts/build_results_page.py`, page rebuilt on the Mac, only the card line changed), main 32b7057, wording fix 288bf2c, recorder correction d2f585f (Sol close-out r1 F1), card scope 6ca1464 (r1 F2); pushed
  after Sol close-out r2 AGREE. README row "shop08" on this branch. Published:
  http://lostcase.taile462c1.ts.net:8080/lab_notebook.html and http://lostcase.taile462c1.ts.net:8080/results_dashboard.html
- Closed: Sol close-out r1 OBJECT (fixed), r2 AGREE (`advisor/rust_port/shop08_closeout_sol_r{1,2}.md`); build heartbeat deleted. Open: the questions round for the next pass, owned by thread "shop09 questions (round 10)" mcp:183d8574-24df-4513-945c-d0496a59a522. Entry 48's
  proposal for that round (not a decision): read the cap-hit and undo traces first (Sol eval r1 finding 7), no training;
  if they show undirected churn, consider a swap-row feature scoring the board after the move (for example AO's S),
  with AO on at evaluation. No cap increase proposed, no reward term.
- Machines: nothing runs. Mac `~/jru/wt_launch` clean at 4bbcc87; panel `runs/shop08_panels/panel_20261112T0809Z`; scratch
  `~/jru/shop08_work/` (module, migrated_am1, smoke, smoke2, regress, eval, page). Run thread "shop08 runs" mcp:41623056
  handed back (row 2026-11-12T08:41:12Z).

The shop08 questions-thread handoff follows, unchanged.

# Handoff (updated 12 Nov 2026 by the shop08 questions thread mcp:6420cdba)

## Current: shop08 plan OWNER-APPROVED (12 Nov 2026: 3a = A, cap 10); build thread "shop08 build" mcp:3abfd0a1 launched
- Round 9 answered (all recommendations) and its follow-up 3a asked: `notes/decisions/owner_questions.md` round 9.
  LH landed between the thresholds (LH-A +0.346 [+0.233, +0.458]); branch A by the pre-fixed "otherwise A" clause,
  which the owner confirms.
- Facts `notes/decisions/shop08_facts.md` (Sol `advisor/rust_port/shop08_facts_sol_r{1,2}.md`: OBJECT fixed, AGREE).
- Plan `notes/decisions/shop08_plan.md` (branch A: shop-only Left joker swaps with a SWAP column, cap 10 per visit,
  +1M continuation `shop08r` vs plain +1M `shop08c`, both evaluated with AO on; AO out of training). Sol plan
  `shop08_plan_sol_r{1,2}.md` (xhigh: OBJECT 4 blocking fixed; AGREE). Section 6 is the build spec.
- Done in round 9: main pushed (now pushed after every write-up); `.gitattributes` marks recorder CSVs -diff; in-blind
  copy switching added to `design_ideas.md`. shop07 build thread settled.
- Owner approved 12 Nov 2026 (`owner_questions.md` "shop08 plan approval"). Build thread "shop08 build"
  (mcp:3abfd0a1-0dc7-48a2-874e-3f137e37fe94, Opus 5.5 medium, this worktree) runs plan section 6 and launches "shop08
  runs" after the freeze. The questions thread mcp:6420cdba is settled. Nothing runs on either machine; Mac `~/jru/wt_launch` clean at c65f1ac.
- Not ours: the jackdaw #49 upstream fix (thread "jackdaw #49 fix", mcp:5a294d7d).

The shop07 build handoff follows, unchanged.

# Handoff (updated 12 Nov 2026 by the shop07 build thread mcp:f0d3f959)

## Current: shop07 CLOSED: AO HELPS (+0.311); LH descriptive (+0.346; LH minus AO +0.034 [-0.119, +0.188]); round 9 in the questions thread
- LH update (12 Nov): run on the owner's round 9 Q1 A past the timing gate; paused at 336/900 and resumed per game
  (amendment rows); validity PASS; readout `results/lh_readout.txt`, `results/lh_minus_ao_descriptive.txt`; Sol
  `advisor/rust_port/shop07_results_lh_sol_r1.md` (xhigh, AGREE); entry 47 updated, main e4e1818 pushed. Mac
  `~/jru/wt_launch` restored clean at c65f1ac (records in `~/jru/attic/wt_launch_20261112_shop07`). Sol reviews now run at
  xhigh + priority (owner, 12 Nov). The lines below about LH waiting and the dirty Mac checkout are superseded.
- Pre-registration (frozen): `notes/decisions/rust_port/shop07/preregistration.md` (sha256 9370d132..., all frozen hashes in
  `rust_port/shop07/freeze.sha256`, freeze commit c65f1ac). Plan `notes/decisions/shop07_plan.md` (owner-approved, 40ffae1).
  Campaign log `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (this pass from 2026-11-11T09:14Z).
- Result: AO (joker-order rule at shop exit, Antes 3-8, no training) minus A = +0.311 +/- 0.106 (CI +0.205 to +0.417),
  **HELPS**, every copy positive (+0.337 / +0.277 / +0.320); exposure 96/91/98 games (MET); 486 of 8,608 firings changed
  the order (917 swaps; 26 equal-S P tie-breaks); wins 10 vs 8 (no win-rate claim). G0 replay identical to the recorded
  games on all 900 (no DIAG lines). Mechanism: AO plus the policy's reaction, not pure scoring (Sol results r1).
  Results `notes/decisions/rust_port/shop07/results/`; data `data/jackdaw_0.2.3/` (per_seed rows shop04c_sK+shopAO;
  shop_baseline/shop04c_sK+ownshopG0, shop04c_sK+shopAO with ao_firings.csv).
- LH (lookahead hand play from Ante 5): built, tested, frozen; NOT run. Timing pilot (shop04c_s1, deals 900000-900019,
  W=10): T = 340.42 s > 320 s, projection 4.26 h > 4 h -> owner decision (round 9 Q1). If approved: pass 7 of the
  pre-registration's runs section at c65f1ac, W=10, `--chunks 30`, validity with `--control runs/shop07_panels/g0_20261111T1219Z/results.json`.
- Deviation disclosed: G0/AO ran with W=10 (frozen at the pilot) where the runs text says machine.py at launch (11);
  operational, immaterial (Sol results r1.2).
- New tools: `scripts/joker_order_rule.py` (AO v1), `scripts/lookahead_hand_rule.py` (LH v1), `scripts/shop07_check.py`
  (g0 / validity / exposure / readouts), `rust_score.rng_context`, `Lookahead(scorer=)`; arms AO, LH in rust_scripted_shop.py.
- Reviews: code `advisor/rust_port/shop07_code_sol_r{1,2}.md` (OBJECT fixed, AGREE); freeze `shop07_freeze_sol_r{1,2}.md`
  (OBJECT fixed: G0 gates only the plan's comparisons; AGREE); results `shop07_results_sol_r1.md` (AGREE). review-diff
  `rust_port/shop07/build/review_diff_r1*.md`.
- Write-up: entry 47 (main `site/lab_notebook.html`, id `shop07-joker-order`), shop07 table on the Rust card, main 08c41ab
  (local, not pushed); README row "shop07" on this branch. Published: http://lostcase.taile462c1.ts.net:8080/lab_notebook.html
  and http://lostcase.taile462c1.ts.net:8080/results_dashboard.html
- Machines: nothing runs. Mac `~/jru/wt_launch` on local branch shop07 at c65f1ac, working tree DIRTY with the recorded
  CSVs and +ownshopG0/+shopAO folders (copied to this branch byte-identical); kept so LH can run there at the frozen
  commit; restore (attic + clean checkout) after LH is run or dropped. Panel caches `runs/shop07_panels/{g0_20261111T1219Z,
  ao_20261111T1227Z,lh_pilot_20261111T121247Z}`; scratch `~/jru/shop07_work/` (dev, old, freeze, freeze2 clones; fz_tests; page).
- Threads: run thread "shop07 runs (G0 + AO)" mcp:7ed58dd9 (settled). Next: questions thread for round 9 (launched by the
  build thread). Not ours: the jackdaw #49 upstream fix (thread "jackdaw #49 fix", mcp:5a294d7d).

The shop07 questions-thread handoff follows, unchanged.

# Handoff (updated 11 Nov 2026 by the shop07 questions thread mcp:c3624158)

## Current: shop07 approved; build thread next
- Plan (owner-approved, "yes approved proceed with the build"): `notes/decisions/shop07_plan.md` (40ffae1). Facts
  `notes/decisions/shop07_facts.md` (readouts `rust_port/shop07/facts/`). Reviews: facts `advisor/rust_port/shop07_facts_sol_r{1,2}.md`
  (OBJECT, AGREE); plan `shop07_plan_sol_r{1,2,3}.md` (OBJECT x3; r3's blocking points were on withdrawn alternatives).
- Owner answers: `notes/decisions/owner_questions.md` round 8 and "shop07 plan approval".
- What it is: arm AO, a test-time joker-order rule at shop exit (Antes 3-8) on the shop04c finals, no training, paired vs
  a recorded arm-A replay (G0) on the 300 panel deals x 3 copies; side arm LH (lookahead hand play from Ante 5, honest
  view, timing-gated <= 4 h). Plan sections 3-6 are the build spec; section 4 the decision procedure.
- Machines: everything on the Mac; the Linux box gets git and file edits only. Mac `~/jru/wt_launch` clean at 9edf123 (local
  branch shop06) at pick-up; scratch `~/jru/shop07_facts/` (readout scripts only).
- Campaign log: `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (this pass from 2026-11-11T08:32Z).
- Nothing pushed. Not ours: the jackdaw #49 upstream fix (thread "jackdaw #49 fix", mcp:5a294d7d).
- Next: build thread "shop07 build" (mcp:f0d3f959-b28f-4116-afae-cf8cf5c593ad, Opus 5.5 medium, this worktree) follows plan section 6 (steps 0-7); its run thread owns the runs.

The shop06 build handoff follows, unchanged.

# Handoff (updated 11 Nov 2026 by the shop06 build thread mcp:38af4b58)

## Current: shop06 CLOSED (HURTS; Sol close-out r1 AGREE); next pass in a questions thread
- Pre-registration (frozen): `notes/decisions/rust_port/shop06/preregistration.md` (sha256 b5a9fedd..., freeze commit 4bfe3b3,
  Sol freeze r1 AGREE). Plan `notes/decisions/shop06_plan.md` (owner-approved at 142e065). Campaign log
  `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (this pass from 2026-11-11T07:11Z, phase tags start/build/test/review/freeze/...).
- Result: AF (no Popcorn / Ice Cream acquisitions in Antes 4-7) minus A = -0.29 +/- 0.10 (CI -0.40 to -0.19), **HURTS**,
  every copy negative; exposure 74/74/84 games (MET). Consistent with interrupted sell-then-buy swaps (in 60/63/72 affected
  games the first changed decision follows a five-joker sale): rejects the restriction, does not value the two jokers. G1 recorder
  (shop04c_s1): every loss on the last hand; Ante 4-7 losing blinds at a median 0.70-0.86 of target, full boards,
  0.9-2.4 discards unused. Results `notes/decisions/rust_port/shop06/results/`; data `data/jackdaw_0.2.3/`
  (per_seed rows shop04c_sK+shopAF; shop_baseline/shop04c_s1+ownshopG1, shop04c_sK+shopAF with blinds/hands/game_end CSVs,
  about 64 MB in git, local only).
- New tools: `scripts/blind_recorder.py` (in every arm of rust_shop_panel.py from now on; cache identity `recorder` v1),
  `scripts/fading_ban_rule.py` (arm AF), `scripts/shop06_check.py` (gates / exposure / readout); `record()` now refuses to
  overwrite a shop_baseline folder without `--overwrite`; `--ownshop-name`.
- Reviews: code `advisor/rust_port/shop06_code_sol_r{1,2}.md` (OBJECT fixed, AGREE); freeze `shop06_freeze_sol_r1.md`
  (AGREE); results `shop06_results_sol_r1.md` (AGREE with wording corrections, applied). review-diff
  `rust_port/shop06/build/review_diff_r1.md`.
- Write-up: entry 46 (main `site/lab_notebook.html`, id `shop06-fading-ban`), shop06 table on the Rust card, main 4141859, wording corrections a7396dc and later;
  README row "shop06". Published: http://lostcase.taile462c1.ts.net:8080/lab_notebook.html and
  http://lostcase.taile462c1.ts.net:8080/results_dashboard.html
- Machines: nothing runs. Mac `~/jru/wt_launch` clean at 9edf123 (local branch shop06); panel caches
  `runs/shop06_panels/{g1_20261111T0811Z,af_20261111T0815Z}` there; scratch `~/jru/shop06_work/` (test clones, timing,
  page build); attic `~/jru/attic/wt_launch_20261111_shop06`. Linux: busy with other work (owner): git and edits only.
- Heartbeat: deleted by the run thread ("shop06 runs" mcp:19b48c7e, settled). Nothing pushed.
- Next: the questions thread "shop07 questions" (mcp:c3624158-4065-4cae-8f25-b1a43f898a7d; launched by the build thread; one round; facts -> advisor -> plan ->
  owner approval). Candidates: joker reordering in the shop (owner round 7 Q6: next pass); a branching sell-and-buy vs
  keep test; why discards go unused late; whether the 64 MB of recorder CSVs stay in git.
- Not ours: the jackdaw #49 upstream fix (thread "jackdaw #49 fix", mcp:5a294d7d).

The shop06 planning handoff follows, unchanged.

# Handoff (updated 11 Nov 2026 by the shop06 planning thread mcp:d4977a47)

## Current: shop06 approved; build thread next (waits for the owner's "Mac is up")
- Plan (approved by the owner, "1 a 2 b"): `notes/decisions/shop06_plan.md` (142e065). Facts `notes/decisions/shop06_facts.md`;
  readouts `notes/decisions/rust_port/shop06/facts/`. Reviews: facts `advisor/rust_port/shop06_facts_sol_r{1,2}.md`
  (OBJECT, AGREE); plan `shop06_plan_sol_r{1,2,3}.md` (OBJECT, AGREE, AGREE on the amendment).
- Owner answers: `notes/decisions/owner_questions.md` round 7, its follow-up (G2 bans Popcorn and Ice Cream only;
  Gros Michel not banned) and "shop06 plan approval".
- **Machines (owner):** everything on the Mac, code and tests included. The Linux dev box is busy with other work: no
  runs, builds or tests on it (git and file edits only). Nothing runs before the owner says the Mac is up.
- Next: the build thread "shop06 build" (mcp:38af4b58-ca18-4d72-8b3a-a200e6c67e58) follows plan section 4 (steps 0-7); the run thread it launches owns step 5.
- Campaign log: `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (this pass from 2026-11-11, phase tags shop06-*).
- Not ours: the jackdaw #49 upstream fix (thread "jackdaw #49 fix", mcp:5a294d7d).
- Next pass candidates (recorded): unmask joker reordering in the shop (owner round 7 Q6; Blueprint); owner's late buys
  in `notes/design_ideas.md`.

The shop05 handoff follows, unchanged.

# Handoff (updated 11 Nov 2026 by the shop05 build thread)

## Current: shop05 closed (step 1 NO MEASURED READING; owner chose no training); next pass in planning
- Pre-registration (frozen): `notes/decisions/rust_port/shop05/preregistration.md` (sha256 1dbf1015..., freeze commit
  370ac66, Sol freeze r2 AGREE standing in for the owner's approval). Plan `notes/decisions/shop05_plan.md`.
- Campaign log: `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (this pass: rows from 2026-11-10; step 1 from
  2026-11-11T00:39:44Z).
- Step 1 (no training; shop04c_s1-3 x arms A, AM, AR on panel deals 100000-100299; Mac 08:39-08:57 SGT): primary AM minus A
  +0.031 +/- 0.169 (CI -0.138 to +0.200), NO MEASURED READING -> no step 2. AR minus A +0.201 +/- 0.168 is descriptive.
  Arm A identical to the recorded shop04c games on 900. Joker-sale review flag fired (20.4%); every sale examined by
  script (`results/step1_sales_review.*`): no same-visit sell/buy trade made money (per joker and grouped per pack);
  591 round trips (18%): 579 losses, 12 break-even.
- Results: `notes/decisions/rust_port/shop05/results/` (step1_primary, step1_secondary_AR, step1_readouts, step1_am_sales,
  step1_sales_review, step1_logs). Data: `data/jackdaw_0.2.3/` (per_seed, eval_summary, eval_histogram,
  shop_baseline/shop04c_s*+{ownshop,shopAM,shopAR}, offers.csv).
- Write-up: lab-notebook entry 45 (main `site/lab_notebook.html`, id `shop05-shop-search-step1`, final, main eb7b6c9), Rust card on the results page, README row "shop05 step 1".
- Reviews: results `notes/decisions/advisor/rust_port/shop05_step1_results_sol_r1.md` (OBJECT: sales examination and
  wording; both fixed), `shop05_step1_results_sol_r2.md` (AGREE; two non-blocking wording/check items applied).
- Heartbeat: deleted (shop05-step1-heartbeat, 11 Nov). Nothing runs on either machine. Mac `~/jru/wt_launch` clean.
- Owner answered (11 Nov): close AM; no AM training; next pass studies the shop head's buying in Antes 4-7 (planning
  thread "shop06 plan", mcp:d4977a47-5e2a-43ad-a149-68ffc59c540b: facts -> advisor -> questions -> plan -> owner approval).
  jackdaw issue posted: https://github.com/TylerFlar/jackdaw-balatro/issues/49; the upstream fix runs in thread
  "jackdaw #49 fix" (mcp:5a294d7d-ab70-4617-9cbf-a152f90d3836; asks the owner before any push or PR).

The round-6 handoff follows, unchanged.

# Handoff (updated 11 Nov 2026 by the round-6 questions thread mcp:b29a43f5)

## Current: shop05 build (plan approved)
- Round 6 answered (owner: all recommendations; plan approval delegated to a Sol council): `notes/decisions/owner_questions.md`
  round 6, including "Correction found while planning".
- Plan: `notes/decisions/shop05_plan.md` (approved by Sol r2 AGREE, commit 082a69e); facts `notes/decisions/shop05_facts.md`;
  reviews `notes/decisions/advisor/rust_port/shop05_plan_sol_r{1,2}.md`. Section 4b is a binding checklist for the code and
  freeze reviews.
- Next: the shop05 build thread runs plan section 4, steps 0-4 (facts step, build, acceptance, pre-registration and freeze,
  step-1 panels), then the branch. Nothing runs on either machine yet. Heartbeat: none (the run thread arms its own).
- Open owner item: who posts the jackdaw bug report after Sol reviews the corrected draft (recorded default: the owner).

The shop04 handoff follows, unchanged.

# Handoff (written 11 Nov 2026 by the shop04 runs-and-results thread mcp:4aa5a50a)

Supersedes the handoff of 10 Nov (87ab642). **shop04 is trained, evaluated, reviewed and written up. Nothing runs on
either machine. The next step is a questions round for the owner (round 6), then a plan, then a build.** Times in SGT
for the owner; the campaign log stays in UTC.

## The experiment (closed)
- Pre-registration (frozen): `notes/decisions/rust_port/shop04/preregistration.md` (sha256 547dfbdd..., freeze commit
  b1fe1a4). Plan `notes/decisions/shop04_plan.md`. Owner answers: `notes/decisions/owner_questions.md` rounds 1-5.
- Campaign log: `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (this pass: rows from 2026-11-10T11:08:39Z).
- Results: `notes/decisions/rust_port/shop04/results/` (verdicts, attribution, Spectral use test and training, failure
  readouts, drift, checkpoint rows, win panel). Data: `data/jackdaw_0.2.3/` (per_seed, eval_summary, eval_histogram,
  win_panel, shop_baseline/shop04*).
- Write-up: lab-notebook entry 44 (main `site/lab_notebook.html`, id `shop04-spectral-nudge`), the Rust card on the
  results page (main `scripts/build_results_page.py`), README row "shop04" on this branch. Published (tailnet, served
  from main's `site/` on disk): http://lostcase.taile462c1.ts.net:8080/lab_notebook.html and
  http://lostcase.taile462c1.ts.net:8080/results_dashboard.html
- Reviews: results `notes/decisions/advisor/rust_port/shop04_results_sol_r{1,2}.md` (r2 AGREE); close-out
  `shop04_closeout_sol_r{1,2}.md` (r2 AGREE). Main commits 323ea17, dde8baf, e91213e.
- Heartbeat: deleted (scheduled-task:command:mcp:88ca1a65-1ceb-49dd-8f14-c405ff63c853:schedule-task:shop04-runs-heartbeat-1, deleted 11 Nov at close-out).

## Results in one screen
| | shop03 | shop04c (control) | shop04s (Spectral recipe) |
|---|---|---|---|
| own-shop blinds per game, copies 1/2/3 | 13.55 / 13.60 / 14.22 | 13.92 / 14.17 / 14.37 | 14.66 / 14.05 / 14.06 |
| panel wins (900 games) | 8 | 8 | 8 |
| win panel, 3,000 deals per copy | 0.53 / 0.60 / 1.10% | 0.97 / 1.20 / 0.87% | 1.20 / 0.67 / 1.53% |
- Primary shop04s minus shop04c: +0.10 +/- 0.28, NO MEASURED READING. Secondary shop04c minus shop03: +0.37 +/- 0.32,
  HELPS (these copies, this panel; no win-rate claim).
- Pack rules fired 0 times in 1,800 test games (rules on = rules off on every deal). Spectral packs the agent bought
  itself: test 1 / 6 / 0 per 300 games; training 63 / 177 / 7 in about 10,000 games per copy. The Spectral idea did
  not take: exposure worked (about 1 nudged pack per nudged game), uptake did not.
- Failure: about 60% of games end at Antes 5-6; agents hold about $63-66 at the Ante 5 shop and about $100 at Ante 7.
- Crash: shop04c_s2 at about 2.6M, jackdaw mask/engine mismatch under The Cerulean Bell (proven by replay), resumed
  from 2,552,432 under the frozen rule. Evidence and an UNPOSTED upstream issue draft:
  `notes/decisions/rust_port/shop04/crash/`.
- Open, not decidable from the files: the Ankh guard case (shop04s_s2, deal 100153). Not done: board dumps; entropy
  and critic curves.

## For the questions thread (round 6; one round, "Decision needed" first, each question self-contained)
1. **The jackdaw bug report** (asked in the run thread, unanswered): A. Sol reviews the draft, then the owner posts
   it or asks the agent to; B. keep it as a draft; C. never post. Recommendation A (round 5 Q4 (i): the owner sees the
   draft first, Sol reviews before filing).
2. **The shop-offers check** (build thread; `notes/decisions/rust_port/shop04/offers_check/`): when shop C, judging the
   offers the agent's own choices displayed, would buy an affordable upgrade at Antes 4-7 with more than $25, the
   agent bought it 86-92% of the time (missed 2.1-3.7% of rich visits). Across all Ante 4-7 visits shop C rerolled in
   about 96% of visits, shop03 in 27-65%, but C arrives with about $18 and the agent with $62-67 (not like for like).
   Build thread's recommendation: not a scored shop as a hoarding fix; ask about an offer-generation question
   (rerolls when money is above the interest cap). Limitation: the check sees only offers the agent's choices
   displayed; what extra rerolls would show was never measured.
3. **Sol's next hypothesis** (results r1): the late-game bottleneck is finding upgrades while holding ample cash, not
   rare-card exposure; first measure what extra rerolls would show in rich late shops, then a pre-registered
   money-aware shop search against an equally trained control. Proposal, not a plan; never a reward term.
4. **Continue shop04c?** Continuing helped blinds (+0.37) and the checkpoint rows were still rising for most copies;
   wins did not move. A 2M continuation is a candidate.
5. **The Spectral arm's future:** the nudge gave exposure but no uptake; the Ghost Deck fallback (round 5 Q8e) was for
   too little exposure, which did not happen. Options: drop, keep as a side arm, or something else the owner wants.
6. **Ankh guard and board dumps:** add board dumps to the next pass's panel readout so the guard can be decided?
Follow `~/.claude/AGENTS.md` "After a pass of runs": the questions thread records answers, turns them into a plan
(facts -> advisor -> plan), gets the owner's approval, then a new build thread.

## On the machines
- Mac `~/jru/wt_launch` at b1fe1a4 with `data/jackdaw_0.2.3/` CSVs modified and shop_baseline folders added by the
  panels (all copied to this branch; a `RECOVER=1` preflight would refuse a dirty checkout; nothing trains). Panel
  caches `runs/shop04_panels/`; win panel `~/jru/shop04_work/win_panel/shop04{c,s}`; panel queue scripts and logs
  `~/jru/shop04_work/panels/`; crash replay `~/jru/shop04_work/crash_replay/`. Crash capture kept:
  `~/jru/wt_launch/logs/crash_capture/crash_20261110T132657.814700Z_69321_0.json` (copy on this branch). Campaign venv
  (module c25bdbf6) untouched.
- Linux: no job.

## Standing owner instructions
Questions in one round with "Decision needed" first, repeated in every waiting reply; times in SGT; plain language;
steer/auto to other threads, never queue; no pushes; the port backlog stays parked; no Fable sub-agents; settle a
thread when its work is committed and nothing of it is running.
