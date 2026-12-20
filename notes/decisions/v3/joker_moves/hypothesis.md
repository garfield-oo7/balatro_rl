# Pre-registration: Network-Learned Joker Reordering (`--joker-moves`, Arm J — `v3_jm100m`)

Date: 2026-12-19 (owner-approved explicit daytime launch at 14:28 SGT on AC power; zero scripted play anywhere).

## Hypothesis

In our clean 100M-step No-AO baseline (`v3_noao100m`, `origin/main` `77565a0b`, jackdaw `1.3.0` fork `02635fb9`), three fresh-weight seeds averaged **22.10% ± 1.13% win rate** (`663/3,000` `V3_DEV` games) with zero joker reordering. The independent `joker_order_check` showed that **242 blinds were lost directly after a hand that a better joker order would have beaten** (`8.07%` of all games; `226/242` in Antes 5–8 including `46` in Ante 8; `66.7%` of searched hands on a best order; `171.6M` chips lost).

Adding **`--joker-moves` (arm J)** — a 3-step `Move Joker → Pick From → Pick To` action in `SelectingHand`, `Shop`, and `BlindSelect` (including Ceremonial Dagger positioning), scored by a dedicated zero-initialized `move_head` sharing `key_emb`, with Rule (d) loop blocking, move cap `max(10, 2 * n_jokers)`, undiscounted sub-step GAE (`γ = λ = 1.0` on `Move`/`From`/`To` sub-steps), and **zero scripted play or strategy reward terms** — trained from scratch for 100M timesteps across 3 seeds (`v3_jm100m_s1/s2/s3`) will:
1. Substantially reduce `joker_order_check` lost blinds (from `242 / 3,000` in `v3_noao100m`) and raise the share of searched hands played on a best joker order above `66.7%` by learning `+Mult` before `×Mult` and Blueprint/Brainstorm copying directly from sparse game outcomes.
2. Convert a meaningful fraction of those rescued Antes 5–8 blinds into additional Ante 8 Boss wins, raising pooled `V3_DEV` win rate above the `22.10%` `v3_noao100m` reference on the exact same 1,000 paired deals × 3 seeds.

## Timestep Budget Note (from Opus 5.5 Review)

Because `Move`, `From`, and `To` sub-steps count toward the `100,000,000` PPO `--timesteps` budget (while NOT consuming the environment's `max_steps = 1000` or `shop_visit_cap = 30`), `v3_jm100m` will take slightly fewer committing game actions per 100M PPO timesteps than `v3_noao100m`. We treat `--timesteps 100000000` as the matched compute/update budget and will report both committing-step counts and `move/moves` per game alongside the paired `V3_DEV` win rates.

## Recipe (Single-Variable Treatment vs. `v3_noao100m`)

Exact `v3_noao100m` recipe from fresh random weights (no warm-start), on branch `v3-joker-moves` (jackdaw `1.3.0` fork `02635fb9`, `v2_digest` `24c3543ee312...`, Metal 4 `MTLMathModeSafe` + `MTLMathFloatingPointFunctionsPrecise` + AMX fail-fast):
- **Single treatment flag added:** `--joker-moves`
- **Identical to `v3_noao100m`:** `--policy v3 --native --discard-menu --shop-actions --obs-version v3 --actions 2304 --max-steps 1000 --shop-visit-cap 30 --reward v3 --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 --gamma 0.99 --gae-lambda 0.95 --lr 3e-4 --lr-schedule linear --lr-final 3e-5 --ent-coef 0.03 --ent-schedule linear --ent-final 0.005 --schedule-steps 100000000 --timesteps 100000000 --norm-reward --seed-in-prefix --seed K --keep-ckpt 2 --keep-ckpt-at 30000000 60000000 --torch-threads 2 --native-threads 3 --run-name v3_jm100m_sK`, `K in {1, 2, 3}`.

## Pre-Launch Verification & Reviews

- **Independent blockers-only reviews:**
  - GPT-6.3-Astra (`high`): `notes/decisions/advisor/joker_moves_review_astra.md` — 2 blockers found & fixed (in-place `vn_returns` aliasing in `v3_buffer.py`; `in_visit(phase)` gating of `visit_capped` in `native.rs`).
  - Claude Opus 5.5 (`high`): `notes/decisions/advisor/joker_moves_review_opus.md` — 1 blocker found (same `vn_returns` aliasing) & fixed.
- **Automated tests after fixes:** `cargo test --lib` 40/40 pass; `golden_v123.py` flag-OFF byte-identical (`6a502b05...`); `pytest` 240 passed, 0 failed, 2 skipped (including 13/13 in `tests/test_v3_joker_moves.py`, 10k-step fuzz, exact CPU vs AMX vs Metal 4 `<1e-5` parity, NaN fail-fast, both blocker regressions, and `v3_noao100m_s1/final.zip` flag-OFF compat).
- **100k smoke & 3-copy throughput benchmark:** 100k smoke + `--resume` + `V3_SMOKE` eval + `ao_check` PASS; 3 concurrent copies averaged **14,252 st/s/copy** (`13,888 / 12,534 / 16,335 st/s`).

## Disk & Runtime Budget

- Expected wall time: ~115–130 min for 3 concurrent copies on MacBook Pro M5 Pro (`15` cores, `24 GB` RAM, AC power).
- Expected disk use: `--keep-ckpt 2` keeps newest 2 + 1 per 1M steps (`~102` saves × `~29 MB` ≈ `~3.0 GB/copy`, `~9.0 GB` total across 3 copies plus `~0.8 GB` deals/TB/logs ≈ `~10 GB` total). Guard cap `DISK_KB_MAX=16777216` (`16 GB`) with 290 GiB free on disk.
- Live safety guard (`jobs/v3jm100m/guard_100m.sh`): monitors RSS (`> 8 GB` peak / `> 6.5 GB` sustained), battery (`< 20%` on battery), swap growth, free memory (`< 15%`), disk (`> 16 GB`), `ref_overflow`/`subsampled != 0` (including `move_ref_overflow_total`), and non-finite (`nan`/`inf`) SB3 log rows.

## Evaluation Plan (Upon Completion)

Evaluate three checkpoints on `V3_DEV` (`1,000` deals × 3 copies = `3,000` games each, `joker_order` ON, `ao_check`, `panel_valid`) paired directly against `v3_noao100m`:
1. `30M` checkpoint (`>= 30,000,000` steps) vs. `v3_noao100m` 30M (`4.50%`).
2. `60M` checkpoint (`>= 60,000,000` steps) vs. `v3_noao100m` 60M (`11.73%`).
3. `100M` `final.zip` vs. `v3_noao100m` 100M (`22.10% ± 1.13%`, `663/3,000` wins, `242` lost blinds).
