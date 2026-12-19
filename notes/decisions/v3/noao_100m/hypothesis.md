# Pre-registration: No-AO 100M Horizon Test (`v3_noao100m`)

Date: 2026-12-19 (owner-approved explicit daytime launch at 14:38 SGT on AC power; options 1A, 2A, 3A).

## Hypothesis

With zero scripted play (`arm V3`, no AO1 joker reorder) and zero architecture/observation/reward changes from `NO_AO`, extending the training budget and linear LR/entropy schedules from **30M to 100M steps** on the patched safe+precise Metal 4 + AMX trainer (`main` `da53f784`, jackdaw fork `02635fb9`) will:
1. Deliver a clean, all-patched `30M` No-AO baseline (`s1`, `s2`, `s3` all trained from step 0 on `da53f784`, eliminating the mixed-binary provenance of `v3_noao`).
2. Test whether `V3Policy`'s win rate and Ante 5–8 survival continue climbing cleanly from `30M → 60M → 100M` (in `v3_noao` 30M, all three copies were still climbing at 30M with healthy entropy `-0.77` and `s2` reached `9.50%`), and measure whether `s2`/`s3`'s skip/Arcana/voucher habits self-correct with a longer budget — cleanly unconfounded from `--joker-moves`, which comes next.

## Recipe (single-variable change vs. `NO_AO`)

Exact `NO_AO` recipe on `main` `da53f784` (`.venvs/py-j130/bin/python`, jackdaw `1.3.0` fork `02635fb9`, `v2_digest` `64cabfd48d...`, Metal 4 safe+precise + AMX fail-fast):
- Changed flags only: `--timesteps 100000000 --schedule-steps 100000000 --keep-ckpt-at 30000000 60000000` (replacing `30000000` and `--keep-ckpt-at 15000000`).
- Unchanged: `--policy v3 --native --discard-menu --shop-actions --obs-version v3 --actions 2304 --max-steps 1000 --shop-visit-cap 30 --reward v3 --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 --gamma 0.99 --gae-lambda 0.95 --lr 3e-4 --lr-schedule linear --lr-final 3e-5 --ent-coef 0.03 --ent-schedule linear --ent-final 0.005 --norm-reward --seed-in-prefix --seed K --keep-ckpt 2 --torch-threads 2 --native-threads 3 --run-name v3_noao100m_sK`, `K in {1, 2, 3}`.

## Disk & runtime budget

- Expected wall time: ~65–75 min for 3 concurrent copies on MacBook Pro M5 Pro (`15` cores, `24 GB` RAM, AC power).
- Expected disk use: `--keep-ckpt 2` keeps newest 2 + 1 per 1M steps (`~102` saves × `~28.6 MB` ≈ `~2.9 GB/copy`, `~8.7 GB` total across 3 copies plus `~0.6 GB` deals/TB/logs ≈ `~9.5 GB` total). Guard cap set to `DISK_KB_MAX=16777216` (`16 GB`) with 243 GiB free on disk.
- Live safety guards: native Metal + AMX fail-fast NaN/Inf exceptions (`da53f784`) plus a background guard monitoring RSS (`> 8 GB` 5s peak / `> 6.5 GB` sustained), battery (`< 20%`), disk (`> 16 GB`), `ref_overflow`/`subsampled != 0`, and live `nan`/`inf` log rows.

## Evaluation plan (upon completion)

Evaluate three checkpoints on `V3_DEV` (`1,000` deals × 3 copies = `3,000` games each, `joker_order` ON, `ao_check`, `panel_valid`):
1. `30M` checkpoint (`>= 30,000,000` steps) — clean all-patched 30M No-AO reference.
2. `60M` checkpoint (`>= 60,000,000` steps) — mid-horizon scaling point.
3. `100M` `final.zip` — full-horizon endpoint.

Report pooled and per-copy `win_rate` (95% Wilson CI + sample sd), `mean_blinds`, Ante 1–8 boss pass rates, skip/Arcana/voucher mechanics, and `joker_order_check` lost-blind delta across `30M → 60M → 100M` to guide the `--joker-moves` design.
