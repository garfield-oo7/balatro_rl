# Pre-registration: No-AO 200M Horizon Scaling (`v3_noao200m`)

Date: 2026-12-19 (owner-approved explicit launch at 17:52 IST / 20:22 SGT on AC power, gated by a read-only, blockers-only pre-launch review from GPT-6.3-Astra at `high` reasoning effort).

## Question & Hypothesis

In `v3_noao100m`, the zero-scripted-play `V3Policy` (`arm V3`, no AO1 joker reorder) climbed steadily from `4.50%` win rate at `30M` steps (`135/3,000`) to `11.73%` at `60M` (`352/3,000`) and `22.10% ± 1.13 pp` at `100M` (`663/3,000`, `s1=214`, `s2=215`, `s3=234`), gaining `+10.37 pp` over `60M → 100M` and still climbing at roughly `+3 pp / 10M` steps until its linear learning-rate schedule reached `3e-5`.

**Hypothesis:** With zero scripted play (`arm V3`), zero architecture/observation/reward/engine code changes, and fresh random weights (no warm-start from `v3_noao100m`), doubling the training budget and linear LR/entropy schedule horizon from **100M to 200M steps** on the exact same binary (`origin/main` `77565a0b` / patched Metal 4 + AMX code head `da53f784`, jackdaw `1.3.0` fork `02635fb9`) will:
1. Deliver a clean, single-variable **horizon scaling curve** (`100M → 150M → 200M`) and test whether `V3Policy` pushes substantially past `22.10%` win rate on `V3_DEV` (and how close it gets to the `50%` consistent-win bar for Blue Deck).
2. Measure the **schedule-stretch effect at 100M** directly: comparing `v3_noao200m` at `100M` (mid-schedule: `lr = 1.65e-4`, `ent_coef = 0.0175`) against `v3_noao100m` at `100M` (end-of-schedule: `lr = 3e-5`, `ent_coef = 0.005`) on paired deals and seeds.
3. Measure whether `V3Policy`'s **joker-order tax** (`242` blinds lost after rescue at `100M`, `on_best_order_share = 66.72%`) grows or plateaus as runs reach Ante 7–8 more often — giving a clean baseline for deciding on `--joker-moves` in its own thread.

## Recipe (single-variable change vs. `v3_noao100m`)

Exact `NO_AO` recipe on `origin/main` `77565a0b` (zero code changes vs. `da53f784`; `.venvs/py-j130/bin/python`, jackdaw `1.3.0` fork `02635fb9`, `module_sha256` `f54126f2b97a7fea846fb8e648e59005f1e4b99c4c46546606e1443ad7b17e69`, `v2_digest` `64cabfd48d1777cd4f3517ca5464fc3ed852110324bbe5b90d292d6ffa8eda06`, `v3_policy.py` `b93fd05a...`, `v3_train.py` `c1cfa115...`, `official: true`, `native_dirty: false`):

- **Changed flags only (horizon & milestone retention):**
  - `--timesteps 200000000 --schedule-steps 200000000` (was `100000000`)
  - `--run-name v3_noao200m_s$K` (was `v3_noao100m_s$K`)
  - `--keep-ckpt-at 60000000 100000000 130000000 150000000` (was `30000000 60000000`)
- **Unchanged flags:**
  `--policy v3 --native --discard-menu --shop-actions --obs-version v3 --actions 2304 --max-steps 1000 --shop-visit-cap 30 --reward v3 --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 --gamma 0.99 --gae-lambda 0.95 --lr 3e-4 --lr-schedule linear --lr-final 3e-5 --ent-coef 0.03 --ent-schedule linear --ent-final 0.005 --norm-reward --seed-in-prefix --seed $K --keep-ckpt 2 --torch-threads 2 --native-threads 3`, `K in {1, 2, 3}`.
- **Fresh weights only:** No `--init-from`, no `--resume`, no `--joker-moves`, no scripted play anywhere.

## Expected Runtime & Disk Budget

- **Machine:** MacBook Pro M5 Pro (`Darwin arm64`, `15` cores, `24.0 GB` RAM, `277 GiB` free on `/`, AC power verified via `pmset -g batt` before launch).
- **Expected wall time:** `v3_noao100m` completed `100M` steps per copy (3 concurrent copies) in `106.8 min` (`~15,607 steps/s` per copy). Scaling linearly to `200M` steps gives **~3.3–3.7 hours** (`~200–220 min`) for all 3 concurrent copies, plus ~15–25 min for the three `V3_DEV` evaluations.
- **Expected disk use (`jobs/v3noao200m`):**
  - Clean APFS clone of `origin/main` (`77565a0b`): `~1.9 GB` apparent in `du -sk` (`0` net new disk blocks due to APFS copy-on-write).
  - `--keep-ckpt 2` retains the newest 2 saves plus 1 checkpoint per `1M` steps (`~202` saves × `~27–28.6 MB` ≈ `~5.5–5.8 GB` per copy, `~16.5–17.4 GB` across 3 copies).
  - `deals.jsonl` (`~155–165 MB`/copy ≈ `0.5 GB`), TensorBoard `tb/` (`~68 MB`/copy ≈ `0.2 GB`), `final.zip` (`~27 MB`/copy ≈ `0.08 GB`), `logs/` (`~0.2 GB`).
  - **Training total (`du -sk jobs/v3noao200m`):** **~19.5–21.0 GB** apparent (`~18–19 GB` new blocks).
  - **Post-training evaluations (`eval/` for 100M, 150M, 200M):** `~1.6 GB` (`~21–23 GB` total before close-out compression).
  - **Guard cap:** `DISK_KB_MAX=33554432` (**32 GiB**), leaving `> 10 GB` of headroom so `guard_200m.sh` will never prematurely terminate a healthy 200M run while still catching runaway disk growth.

## Stop, Safety, Collapse & Outlier Criteria

- **Live safety guards (`jobs/v3noao200m/guard_200m.sh` + native Metal/AMX fail-fast):**
  - Hard abort before launch if `pmset -g batt` does not show `AC Power` or if any `v3_noao200m_s{1,2,3}` run directory already exists.
  - Every `30 s`: stop all copies if any copy RSS `> 8 GB` (`8,388,608 KB`) or battery `< 20%` on battery power.
  - Every `5 min` heartbeat: stop all copies if peak RSS `> 6.5 GB` (`6,815,744 KB`) twice in a row, swap grows strictly across 3 consecutive intervals (4 samples), `memory_pressure` free `< 15%`, `du -sk jobs/v3noao200m > 32 GiB` (`33,554,432 KB`), or if a full incremental scan of every newly appended complete line across all 3 logs (including already-completed copies, plus a final scan before exiting) finds any non-zero `ref_overflow_total`/`subsampled_total` or any non-finite (`nan`/`inf`/`infinity`) SB3 metric row (except `explained_variance`).
- **Completion integrity checks (before evaluation):**
  - All 3 copies exit `0`.
  - `0` NaNs/Infs, `0` `ref_overflow_total`, `0` `subsampled_total`, `0` `dead_ends`, `0` `truncations`, `0` `forced_exits`.
  - `deals.jsonl` shows distinct deal IDs with `0` repeated IDs across ~1.9M–2.0M training games per copy (~6M total), and first 8 rows are `TRAIN<K>x<i>_0` resets.
- **Copy collapse & outlier criteria (carried verbatim from `noao_baseline/paired_noao.py`):**
  - **Collapse:** `< 33` wins out of `1,000` (`< 3.3%`, half of v3.0's weakest copy).
  - **Outlier (flags for owner review):** `< 63` wins out of `1,000` (`< 6.3%`) OR `< half` of the mean of the other two copies.
  - **No quiet seed drops:** any stopped, collapsed, or outlier copy is reported in full and counts against robustness.

## Primary & Secondary Readouts (Evaluation Plan)

Evaluate three checkpoints on the fixed paired **`V3_DEV`** panel (`1,000` deals `1100000..1100999` × 3 copies = `3,000` games per checkpoint, `--workers 12 --worker-threads 1 --chunks 12` — standard exact-parity native route without `--fast-amx`, matching `v3_noao100m` identically; `joker_order` ON, `ao_check.py` PASS). With `rollout = 8,192` and `ckpt_updates = 6`, uninterrupted training completes `24,415` rollouts and retains checkpoints at `60,014,592`, `100,024,320`, `130,007,040`, `150,011,904`, and `final.zip` at `200,007,680`:
1. **`200M` (`final.zip`, `200,007,680` steps) — Primary endpoint:**
   - Paired comparison (`paired_noao.py --ref-arm V3`) against **`v3_noao100m` (`22.10%`, `663/3,000`, `100,007,936` steps)** by deal and training seed (`s1/s2/s3` exact sign tests, pooled win-rate delta with deal-clustered 95% bootstrap CI, and 3-seed `t95 (df=2)` interval).
   - Also run `scripts/panel_valid.py` and `scripts/ao_check.py`.
   - Record pooled and per-copy `win_rate` (95% Wilson CI + sample sd), `mean_blinds`, Ante 1–8 boss pass rates, skip/Arcana/voucher/economy mechanics, and `joker_order` tax (`blinds_lost_after_rescue`, `on_best_order_share`).
   - Check proximity to the `50%` consistent-win bar for Blue Deck (`AGENTS.md`: ≥50% on the 300-seed panel in two evaluations in a row; note `V3_DEV` is 1,000 deals — if 200M approaches or exceeds 50%, report clearly and consult the owner before any Blue Deck step).
2. **`150M` (`ckpt/ppo_150011904_steps.zip`) — Late-horizon scaling point:**
   - Quantifies marginal gain from `150M → 200M` (whether performance is still climbing or plateauing).
3. **`100M` (`ckpt/ppo_100024320_steps.zip`) — Schedule-stretch control:**
   - Direct paired comparison (`paired_noao.py --ref-arm V3`) against `v3_noao100m` `100M` (`22.10%`, `100,007,936` steps; exact 2-rollout step offset recorded) to separate the effect of a stretched LR/entropy schedule from the additional `100M → 200M` steps.

## Recording & Publishing

Upon completion, record results in:
- `data/jackdaw_1.3.0/v3_noao200m_{100M,150M,200M}_V3_DEV_summary.json`
- `data/jackdaw_1.3.0/v3_noao200m_200M_V3_DEV_v3_eval.json`
- `data/jackdaw_1.3.0/v3_dev_eval.csv`
- `notes/decisions/v3/noao_200m/{readout.json,launch_log.tsv}`
- `README.md`, `site/lab_notebook.html`, and rebuilt `site/results_dashboard.html` (`scripts/build_results_page.py`), then commit & push to `origin/v3-noao-200m`.
