# `v3_anneal_200m` Design: `3 × 200M` Campaign of `128/64` `--compact-actor` + Linearly Annealed Sell Floor (`V3_DEV`)

- **Date:** 29 Dec 2026 (overnight Option 3 — Phase 2 of 2, owner-approved)
- **Branch & base commit:** `v3-capacity-sell-anneal` (zero code changes relative to `7eec9206` / `39443bc8`)
- **Pinned native module:** `_native.abi3.so` SHA-256 `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592`
- **Training precision flags:** `BALATRO_METAL_NA=1 BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0 BALATRO_METAL_FAST_TANH=0 BALATRO_AMX_FAST_TANH=0`
- **Evaluation precision flags:** `BALATRO_AMX_FAST_SILU=0 BALATRO_AMX_FAST_TANH=0 --fast-amx`
- **Confirmatory isolation:** **`V3_CONF_1` (`1200000–1200999`) and `V3_CONF_2` (`1300000–1300999`) MUST NOT be evaluated or created overnight.** Confirmatory evaluation waits for explicit owner approval in the morning if `V3_DEV` improves over the standing `44.80%` champion.

---

## 1. Motivation & Promotion Basis

Phase 1 (`v3_capacity_lr_screen`, `readout.md`) falsified `256/128` even at width-scaled `LR = 1.5e-4 -> 1.5e-5` (`12.05%` two-seed mean vs `17.90%` for `128/64` annealed, `-5.85 pp`) while confirming healthy-seed non-regression of `128/64` + linearly annealed sell floor (`s5_sellanneal = 17.30%`, `+0.80 pp` vs `s5` ctrl `16.50%`, `13.82` mean blinds, no sustained post-`30M` collapse). The owner explicitly waived Phase 1's 69-second L3 AC-power disconnect (`00:32:45–00:33:54 IST`) and approved launching Phase 2 at `29 Dec 2026 02:10 IST`.

Across both `50M` training seeds (`seed 4`, `seed 5`), `128/64` `--compact-actor` + linearly annealed sell floor (`0.04 -> 0.0` over `30M`, `--jm-substep-gamma 0.997`) averaged **`17.90%`** (`18.50%` / `17.30%`), rescuing `seed 4` by `+13.30 pp` with no sustained post-`30M` selling relapse.

**Hypothesis:** Training `3` copies of this recipe on **3 unseen training seeds for this recipe (`seed 7, 8, 9`)** to **`200M` steps** under the champion `200M` rollout & schedule geometry (`--schedule-steps 200000000 --ent-schedule-steps 100000000`) will keep shop selling healthy on all `3` seeds while removing the sell-floor penalty after `30M`, testing whether the recipe improves over the standing pure-RL champion `v3_synergy_compact` (`200M`, `44.80%` `V3_DEV` across `s1 = 48.10%`, `s2 = 42.90%`, `s3 = 43.40%`, sample SD `2.87 pp`).

---

## 2. Exact Recipe & Launch Command Template

Staged clone (to be created once the owner grants the Phase 1 L3 waiver and approves pushing `v3-capacity-sell-anneal`): `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_anneal_200m/run`, cloned from the clean pushed head, with pinned `_native.abi3.so` `e1001479…` copied and verified and `runs/logs/` created without pre-creating `runs/jackdaw_1.3.0/<run_name>`.

The command matches `v3_synergy_compact` (`s1, s2, s3` `200M` champion manifests) on rollout geometry, `128/64` `--compact-actor` architecture, `--lr 3e-4 --lr-schedule linear --lr-final 3e-5 --schedule-steps 200000000`, `--ent-coef 0.03 --ent-schedule linear --ent-final 0.005 --ent-schedule-steps 100000000`, `--jm-substep-gamma 0.997 --jm-substep-lambda 0.95`, `--move-prior-coef 0.04 --move-prior-mode floor --jm-prior 0.01 --hm-prior 0.005`, and checkpoint cadence (`--keep-ckpt 2 --keep-ckpt-every 50000000 --keep-ckpt-at 100000000 150000000`), differing in adding the linearly annealed sell floor (`--sell-prior-coef 0.04 --sell-prior 0.02 --sell-prior-schedule linear --sell-prior-final 0.0 --sell-prior-schedule-steps 30000000`), training seeds (`7, 8, 9`), and training-code commit (`56ba957d -> HEAD`, which adds the gated sell-floor code while leaving `native/` unchanged).

| Lane | Run Name | Training Seed | Steps | Width | LR Schedule (`200M` Horizon) | Sell Prior |
|---|---|---:|---:|---|---|---|
| Lane 1 | `v3_anneal_200m_s7` | 7 | `200,000,000` | `128/64` | `3.0e-4 -> 3.0e-5` | Linear `0.04 -> 0.0` (`30M`) |
| Lane 2 | `v3_anneal_200m_s8` | 8 | `200,000,000` | `128/64` | `3.0e-4 -> 3.0e-5` | Linear `0.04 -> 0.0` (`30M`) |
| Lane 3 | `v3_anneal_200m_s9` | 9 | `200,000,000` | `128/64` | `3.0e-4 -> 3.0e-5` | Linear `0.04 -> 0.0` (`30M`) |

```bash
BALATRO_METAL_NA=1 BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0 \
BALATRO_METAL_FAST_TANH=0 BALATRO_AMX_FAST_TANH=0 PYTHONPATH=native/python \
/Users/garfield007/personal_projects/balatro_rl/.venvs/py-j130-fast/bin/python \
scripts/train_ppo_baseline.py \
  --policy v3 --obs-version v3 --reward v3 --actions 2304 \
  --honest-menu --discard-menu --discard-draws 6 --shop-actions --shop-visit-cap 30 \
  --native --native-threads 3 --torch-threads 2 --device cpu --seed-in-prefix \
  --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 --max-steps 1000 \
  --gamma 0.99 --gae-lambda 0.95 --norm-reward \
  --lr 3e-4 --lr-schedule linear --lr-final 3e-5 --schedule-steps 200000000 \
  --ent-coef 0.03 --ent-schedule linear --ent-final 0.005 --ent-schedule-steps 100000000 \
  --joker-moves --jmove-anchor --tarot-steps --hand-moves --hmove-anchor \
  --jm-substep-gamma 0.997 --jm-substep-lambda 0.95 \
  --slot-act silu --slot-center --move-phase-bias --compact-actor \
  --trunk-width 128 --head-width 64 \
  --move-prior-coef 0.04 --move-prior-mode floor --jm-prior 0.01 --hm-prior 0.005 \
  --sell-prior-coef 0.04 --sell-prior 0.02 \
  --sell-prior-schedule linear --sell-prior-final 0.0 --sell-prior-schedule-steps 30000000 \
  --timesteps 200000000 --keep-ckpt 2 --keep-ckpt-every 50000000 --keep-ckpt-at 100000000 150000000 \
  --seed <SEED> --run-name <RUN_NAME>
```

---

## 3. Single Paired `V3_DEV` Evaluation Panel (`6 × 1,000` Deals, `1100000–1100999`)

All `6` `200M` finals are scored together in one `--fast-amx --workers 12` `V3_DEV` panel (`BALATRO_AMX_FAST_SILU=0 BALATRO_AMX_FAST_TANH=0`), followed by `ao_check.py`, `finalize_panel.py`, and the `6 × 200` exact-FP32 PyTorch confidence probe on all 6 copies (`s7, s8, s9` + hash-matched champions `s1, s2, s3`):

1. `v3_synergy_compact_s1` (`final.zip`, SHA-256 `909823578d031efb2b94e76c1000bfd352f4151966a5b8dc0dc79678e1ad2ab4`)
2. `v3_synergy_compact_s2` (`final.zip`, SHA-256 `9b2c0d73c5cdcd6205534df6068520bc32c53d454470fda562862f03ec176f88`)
3. `v3_synergy_compact_s3` (`final.zip`, SHA-256 `12c99da491a98912e1b085d51d879e6cf6599a549e5577a5028e794abed80cd9`)
4. `v3_anneal_200m_s7` (`final.zip`)
5. `v3_anneal_200m_s8` (`final.zip`)
6. `v3_anneal_200m_s9` (`final.zip`)

---

## 4. Preregistered Evaluation Criteria

| Criterion | Definition |
|---|---|
| **A1 (Non-regression / zero selling collapse across 3 seeds)** | Non-regression check (all 3 champions stayed `>= 0.109` in `30–200M` without a floor, so A1 verifies no copy collapses rather than proving the floor alone prevented collapse): every copy (`s7, s8, s9`) maintains top-level shop `SellJoker/g >= 3.0` on `V3_DEV` at `200M` and keeps all `10M`-window means of `diag/p_sell_full_shop` across `30–200M` `>= 0.08` (slightly wider than Phase 1's `0.10` `30–50M` bar to allow gradual late-game full-board selectivity at `100–200M`, while reporting minimum `1M` window means and pointwise dips `< 0.10` transparently). |
| **A2 (`V3_DEV` headline vs `44.80%` champion)** | Report 3-copy mean `±` sample SD, the **paired `1,000`-deal recipe-mean `t(999)`** (deal-level uncertainty for these 6 copies: mean of `{s7,s8,s9}` minus mean of `{s1,s2,s3}` per deal, two-sided `t(999)` `p` and 95% CI), **and** the **across-copy Welch 95% CI** (`n = 3` vs `3`, capturing training-seed variance). Recommend owner approval for `V3_CONF_1` confirmatory evaluation ONLY IF `v3_anneal_200m` 3-copy mean exceeds `44.80%` with paired two-sided `t(999)` `p < 0.05` and clean mechanics per **A3** (flagging any across-copy Welch overlap honestly). |
| **A3 (Mechanics & late-run reordering health)** | Per-copy targets matching the champion standard: `shop-only SellJoker/g >= 3.0`, `best-order >= 73%`, `p >= 0.90` confident joker moves `>= 0.5/g` (`200`-deal exact-FP32 PyTorch probe run across all 6 copies), eval joker-move cap hits `< 0.1/g`, and `lost_blind_extra < 2.0` per copy (noting champion `s3` itself scored `2.41`, so a single-copy overshoot above `2.0` is flagged explicitly for owner review rather than auto-failing). Also report `rescued losses`, Tarot uses/g, and `150–200M` `move/substep_share`. |
| **A4 (Integrity, power logging & confirmatory isolation)** | `ao_check = PASS` (`6,000` games, `0` firings), `0` eval `forced_exits` / `truncations` / `dead_ends` / `masked_taken` / overflows / unexplained score mismatches / self-check mismatches, `scripts_dirty = False`, `native_dirty = False`, `pin == disk == ledger` across all 6 models, **`V3_CONF_1` / `V3_CONF_2` strictly untouched**. Power policy: check `pmset -g batt` at launch and audit `pmset -g log` afterwards; brief macOS adapter/OBC battery intervals without sleep/wake or crash are disclosed honestly in the readout without invalidating step-indexed training runs. |

---

## 5. Estimated Runtime & Disk

- **Training (`3 × 200M` parallel at `128/64`, `~16–18k` steps/s):** `~3.0–3.5 hours` (expected finish `~05:15–05:45 IST`).
- **Evaluation (`6 × 1,000` `V3_DEV` + `finalize` + `3 × 200` probe):** `~5 min`.
- **Disk:** `~750 MiB` (`3` runs with `50M / 100M / 150M / final` checkpoints) + `~55 MiB` finalized eval (`~805 MiB` total; `173 GiB` free on `/`).
