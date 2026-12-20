# Claude Opus 5.5 Blockers-Only Review — Fast-Scorer Merge + `--joker-moves` Fidget-Tax Fix

- **Reviewer:** Claude Opus 5.5 (`claudeAgent` / `claude-opus-5-5`, `effort: high`, read-only)
- **Date:** 20 Dec 2026
- **Reviewed Commit:** `8bf83f06` on `v3-joker-moves` (merge of `origin/main` `d0edf3ec` + Fix A + Fix B + `PIN_DIGEST`)
- **Verdict:** `VERDICT: 0 BLOCKERS`

## Review Summary (Verbatim)

- **Merge resolutions (`ce96fde9`), checked with `git show --remerge-diff`:**
  - `lib.rs`, `v3_amx.cpp`, `v3_buffer.py` (`batch_vn` off with joker moves), `v3_metal_train.mm` (shared `logits_ppo<fused>` / `write_logits_grad`, buffer indices 23–29 and 17–20, `det_emb8_bwd_shop_csr` with `g_mv_emb` at index 5, `encode_col_sum` for `P_MOVE_ROW_B`), `v3_metal_train.py`, and `export_rows.py` (`8eb474ef -> 1.3.0`) all verified clean.
- **Fix A (entropy over real actions only):**
  - CPU (`v3_policy.py:155`) and Metal agree on `is_sub` (`pend[0] <= 0.5`), `move_refs[..., 1]`, zero entropy gradient on `z_move`, barriers, NaN fail-fast, unfused path, and flag-OFF math.
- **Fix B (budget counted in real steps):**
  - Bounded by `move_cap = max(10, 2 * n_jokers)`, no double subtraction, flag-OFF checkpoint timing identical, `capture`/`restore` backward-compatible with `total_env_steps`.
- **`PIN_DIGEST` (`8bf83f06`):** Independently recomputed from git objects (`dc6b7cdf...` matches HEAD).
- **Non-blocking notes:**
  1. Older models (`64cabfd4`, `24c3543e`) must be re-scored on the commits they were trained on (`v3_eval.py:381` digest check).
  2. Document in the next pre-registration that `--timesteps` and `--keep-ckpt-at` now count real committing steps when `--joker-moves` is ON.
  3. Stopped rollouts in `_super_collect` (also resolved by Astra Blocker #2 fix, since substeps are now accounted for per step before `on_step()`).
