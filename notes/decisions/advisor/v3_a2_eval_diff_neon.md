# A2 council step 2 (the `v3-a2` diff: evaluator fields and ABLATION_A2): Gemini 4 Neon, thought level high, 14 Dec 2026

Saved by the coordinator from the delegate's final message; local paths shortened. Reviewed `git diff 5fad5af3
origin/v3-a2` (8bf74223, 6d8e486b). Coordinator's checks: `notes/decisions/v3/ablation_a2/council.md`.

### Verdicts

1. **New fields correct?** **Yes, with one minor edge case:** `SkipBlind` slot/tag lookup, `RedeemVoucher` lookup in `shop_vouchers`, and `win_rate_by_skips` bucketing are accurate on real jackdaw games; `mean_blinds_distinct` accurately deduplicates replayed `(ante, slot)` pairs, though it also counts Ante 0 blinds after an Ante 1 Hieroglyph (allowing >24 distinct blinds in a 24-blind game).
2. **Invariance & backwards compatibility?** **Yes:** the diff is strictly passive observation/readout code; agent actions, game trajectories, deals, AO1, and every existing summary metric are unchanged, and legacy outputs (`v3_0_30M_dev`, `v3_0_myopic_30M_dev`) re-summarise with identical values for all existing keys.
3. **`ABLATION_A2` exactness?** **Yes:** parsed `ABLATION_A2` differs from `RECIPE` in only `gamma` (`0.998 -> 0.99`), `gae_lambda` (`0.98 -> 0.95`), and `run_name` (`v3_0_s1 -> v3_0_short_s1`), keeps `--reward v3`, and matches `env.sh`'s `recipe_args 1` (plus `--keep-ckpt-at 500000`) and v3.0's `manifest.json`.
4. **Tests test real behaviour?** **Mostly yes, with three gaps:** they exercise real engine skips/redemptions and readout math, but do not verify the exact tag/voucher against engine truth, do not test multi-voucher indexing (`entity_target > 0`), and do not test that non-`"beaten"` rows in `blinds` are excluded from `distinct`.

### Blockers

None. Nothing in `5fad5af3..origin/v3-a2` risks wasting a night of compute or compromising the Ablation A2 readout.

### Other findings (ranked)

1. **`mean_blinds_distinct` counts Ante 0 blinds after an Ante 1 Hieroglyph, allowing >24 distinct blinds** (`scripts/v3_eval.py:317-318` on `origin/v3-a2`). When `v_hieroglyph` is redeemed in Ante 1 (after Small or Big), `round_resets.ante` drops to `0`, so beating Ante 0 Big/Boss adds `(0, "Big")` / `(0, "Boss")` to `distinct` in addition to Antes 1–8. Verified on `jobs/v3a/run/eval/v3_0_myopic_30M_dev/results.json`: 73 of 3,000 games record Ante 0 beaten blinds and 9 games exceed 24 distinct blinds (up to 26 on seed `1100131`), shifting `mean_blinds_distinct` by `+0.030` to `+0.047` per copy relative to `1 <= ante <= 8`. Fix: filter `1 <= int(b["ante"]) <= 8`, or document that Ante 0 blinds count as distinct.

2. **Test gaps in `tests/test_v3_eval.py` would miss three real regressions** (`:134-160`, `:442-454`). Non-beaten blinds in `distinct`: every `blinds` row created by `game()` has `outcome="beaten"`, and `test_readout_on_real_games` only checks `mean_blinds_distinct > 0`; dropping the `outcome == "beaten"` filter would still pass. Exact skip tag and voucher identity: line 442 checks only prefixes, never cross-checking against `sim.tag_history` or `sets.used_vouchers`, nor a 2-voucher shop (`entity_target = 1`). The `"3+"` clamp above 3 is never tested.

3. **Unversioned `mech` cache identity and shared denominator `nm` if an old checkpoint directory were resumed** (`scripts/v3_eval.py:334`, `:366-367`; `scripts/rust_shop_panel.py:278-323`). On fresh A2 `--out` directories this is harmless, but resuming an incomplete pre-`v3-a2` checkpoint with post-`v3-a2` code would silently dilute `SkipBlind/<tag>` and `RedeemVoucher/<key>` rates.

4. **`win_rate_by_skips` is conditioned on full-run skip count (survival-coupled)** (`scripts/v3_eval.py:347-349`). Not a code bug. Flag it so the readout is not misread causally: on `v3_0_30M_dev`, `3+` skips shows 9.8% win rate vs 3.0% for `0` skips largely because runs surviving to late antes have more blinds available to skip.

### What I checked (and could not check)

- **Checked:** the full diff; merge cleanliness into `HEAD` and `origin/main` via `git merge-tree` (both clean); direct `jackdaw` checks (`.venvs/py-rust023`) of `ActionType` values, `SkipBlind` `blind_states`/`blind_on_deck`/`blind_tags`/`sim.tag_history` across normal skips, pack-opening skip tags (`tag_charm`, seed `1100002`), Ante 1 `v_hieroglyph` (seed `1100011`), and a 2-voucher shop via `tag_voucher` (`entity_target=1`, seed `1100024`); trajectory invariance on 20 real games (`1098060-1098079`) comparing base vs branch `v3_eval.py` in memory: `rows`, `blinds`, `game_end`, and all existing `mech` fields bit-for-bit identical, all 11 skips matched `sim.tag_history` and all 3 voucher redemptions matched `sets.used_vouchers`; in-memory execution of the new and updated tests (all passed); re-summarisation of both `jobs/v3/run/eval/v3_0_30M_dev` and `jobs/v3a/run/eval/v3_0_myopic_30M_dev` (3,000 games each): zero changed or removed keys, and 0 mismatches between `row["blinds"]` and beaten rows across all 6,000 games; parsed `ABLATION_A2` vs `RECIPE`, `env.sh` `recipe_args 1` and v3.0's manifests, plus downstream consumers (`export_rows.py`, `paired.py`, `prelaunch_check.sh`) and all callers of `v3_eval.readout`.
- **Could not check:** the full test list against a merged checkout with the rebuilt `.venvs/py-v3a2` native module; `v3_eval.py` end-to-end on a trained obs-v3 model zip on `origin/v3-a2`.

### Score: **9 / 10** — ready to merge and use for A2

Raising it to 10/10 would only take: (1) adding a non-`"beaten"` blind row and engine-truth tag/voucher assertions (including a 2-voucher `entity_target=1` case and a `>=4`-skip bucket check) to `tests/test_v3_eval.py`, and (2) deciding explicitly whether `mean_blinds_distinct` should filter to `1 <= ante <= 8` or keep Ante 0 blinds.
