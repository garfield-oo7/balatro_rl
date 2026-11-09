# Piece S: the shop rows (`obs["shop_actions"]`) for shop02/shop03

10 Nov 2026, Opus 5.5 sub-agent, branch `worktree-agent-a17bf5dd548058501` (from `rust-native-obs` 7c5f9da). Mandate:
`../plan.md` section 10.5. Reference: `jackdaw-rust-upgrade` at 9a990be (`scripts/rust_shop_view.py`,
`rust_shop_state.py`, `rust_view.py`, `shop_view.py`), run from the Mac export `~/jru/native_obs/ref_upgrade_9a990be`
(sha256 of `rust_shop_view.py` and `rust_view.py` equal to `git show 9a990be:...`). That branch was not modified.

## Result

The native shop03 env (`make_native_env(honest_menu=True, discard_menu=True, actions=640, shop_actions=True)`)
equals the Python reference stack (`evaluate.make_env(..., shop_actions=True)` of 9a990be) on every recorded field.

| Gate | What | Result |
|---|---|---|
| G1-S (`tests/S_fixtures.rs`) | 20 games 787001-787020, shop02_s1 driving, `--fixtures`: `shop_actions` from `Game::from_snapshot(fx.snap)` (live path, the game's own `snapshot()`) and from the parsed snapshot, vs the recorded raw array | 2,204 records, **0 differences**; 749 shop-phase records (718 shop, 31 pack), 1,455 all-zero outside the shop. Control: the reversed table changes the rows on all 749 shop records |
| G3-S fixture seeds | the same 20 games, Python vs native, `compare_steps.py` | 2,204 steps, 0 differing games |
| **G3-S end to end** | 300 games 787101-787400, shop02_s1 driving (deterministic), Python reference (dict route, patched wheel) vs native; every obs key incl. `shop_actions`, mask, table, reward, term, trunc, info, carried state `ws`, game seeds | **32,081 steps, 0 differing games**, 0 exceptions |
| G3-S training factory | 10 chains x 3 games (`--factory train --index 2 --chain 3`, seeds 787501-787510: `train_ppo_baseline.make_env`, `reward_shaping=True`, prefix `NOBS2`, unseeded resets in between), Python vs native | 3,114 steps, 30 games, 0 differing |
| Negative controls | `--corrupt` obs_bit, obs_key, mask, table, info, reward, term, seed, rng on the native copy | each fails the comparison |
| **G2-S** (`build/g2_shop.py`) | spaces `==` (Dict and Discrete); `MaskablePPO.load(shop02_s{1,2,3}_final.zip, env=...)` on both envs, **no `custom_objects`**, policy `ShopHeadPolicy`; one game each (787901-787903) with predictions on both envs | spaces equal; all three load and predict; 104/94/113 steps, every observation and every predicted action equal |
| G5 | `cargo test --release` (all files), `pytest tests/test_native_base.py test_native_spaces.py test_native_E_live.py` | all pass (13 passed, 2 skipped) |

Coverage in the 300 games (Python flags): 11,084 shop-phase steps (10,537 shop, 547 pack opening); described rows
by type in the fixtures: Reroll 669, NextRound 718, SkipPack 31, BuyCard 706, SellJoker 3,006, SellConsumable 46,
UseConsumable 46, RedeemVoucher 573, OpenBooster 1,321, PickPackCard 76 (blocks: shop 2,600, joker 3,426,
consumable 449, playing card 5). **PER_FRAME_FIELDS rows** (the encoder called on the joker, counted by a hook on
`rust_shop_view._ability`): Swashbuckler 2,021, Joker Stencil 104, Throwback 20 (fixtures: 76, 3, 3). **Over-cap
tables:** 3 pack-opening tables longer than 32 in 3 games; `shop/table_over_cap/pack_opening` = 1 in those games'
final info, equal on both routes.

## What was built

| File | Change |
|---|---|
| `native/crates/balatro_native/src/shop.rs` (new) | `describe(snapshot, phase, table, cap)`, `shop_actions(game, table, cap)` (zeros outside the shop phases with no snapshot taken), `OverCap`, `center_key_id`/`num_center_keys` (from `centers.json` of cb107f4, `include_str!`), the four encoders, `PER_FRAME_FIELDS`, the consumable gate (`can_use_consumable`, `_selection_size`, `default_use_targets` with itertools order, `consumable_block_reason is None`), `_cost`, `can_afford`; 3 unit tests |
| `native/crates/balatro_native/tests/S_fixtures.rs` (new) | G1-S ($NOBS_FX_DIR_S, default `~/jru/native_obs/agents/S/data/fxS`) |
| `notes/.../build/g2_shop.py` (new) | G2-S |
| `notes/.../build/record_steps.py` | env kind `shop03` (both routes); HandSummaryWrapper handle `hs` for `memo`/`score_check`/`_scored` (ShopActionsWrapper does not forward attributes); `getattr(rs, "api_available", ...)` (the 9a990be `rust_score` has the dict route only); flags `shop`, `shop_table`, `perframe`. run07/run10 behaviour unchanged |

Python replaced: `rust_shop_view.py` 9a990be (whole module: encoders :105-215, gate :218-317, `_cost`/`describe`
:327-363, `ShopActionsWrapper` :366-424), `rust_shop_state.ShopSnapshot.raw`/`card`/`ability_of`/`can_afford`, and
`shop_view.py`'s layout constants.

**Input is the snapshot.** Python reads `Game.to_dict()` (`json.loads(snapshot)` with `$f` markers as floats); the
port reads `Game::snapshot()`'s `serde_json::Value`, so the card fields, the `num()` int/float forms and the
`ability.extra` table order are the ones Python sees. Map order: neither build enables serde_json `preserve_order`
(no `indexmap` under serde_json in either `Cargo.lock`), so `extra` sums run in sorted key order on both. `centers.json`
is byte-identical to the reference venv's (sha256 6de51cf3...5d71). One snapshot per shop-phase observation, as
`snapshot_of`; none outside the shop.

**Everything the wrapper does besides the key** (checked against the source, not assumed): `action_masks`,
`action_table`, reward, term, trunc pass through; the only info change is `shop/table_over_cap/shop` and
`.../pack_opening` (ints, both keys, only on term or trunc steps, counted per episode, cleared after the inner reset,
including the dead-end path's re-augment); the observation space adds `Box(-inf, inf, (cap, 62), float32)`
(gymnasium sorts the keys; `shop_actions` sits between `pack_card` and `shop_item` on both).

**rust_view / rust_score differences.** `rust_shop_view` reaches `rust_view` only through `rust_shop_state.card` →
`rv.adapt`, and reads the Stage 3 fields `cost`, `sell_cost`, `base_cost`, `edition`, `eternal`, `perishable`,
`perish_tally`, `rental` that our `scripts/rust_view.py` lacks (our `adapt` would fail on them); it does not import
`rust_score`. So the reference must run from the 9a990be export, and it did. Consequence: the reference's
`hand_summary`, `menu*` and `menu_discard*` come from the dict route; the native port is the API route; they were
equal on all 32,081 steps.

## Shared-file changes (all additive; listed for the coordinator)

| File | Change |
|---|---|
| `native.rs` | `EnvConfig` fields `shop_actions: bool`, `shop_cap: Option<usize>` (`run07()` sets false/None), `EnvConfig::shop03()`, `shop_rows()` (`shop_cap or 32`); `Obs.shop_actions: Option<Vec<f32>>`; `NativeEnv.over_cap: OverCap`; `augment_shop` called at the end of `reset` (after clearing the counter) and `step` (then the two info keys on term/trunc) |
| `py.rs` | `NativeEnv(..., rng_seed=None, shop_actions=False, shop_cap=None)`; `obs_dict` adds `shop_actions` when present |
| `lib.rs` | `pub mod shop;` |
| `native/python/balatro_native/__init__.py` | `shapes(actions, discard_menu, shop_rows=None)` |
| `scripts/native_env.py` | `observation_space(..., shop_rows=None)`, `NativeEnv`/`make_native_env(..., shop_actions=False, shop_cap=None)` |

Any other literal `EnvConfig { .. }` or `Obs { .. }` (piece F's branch, if it builds one) needs the new fields.
`types.rs`, `state.rs` unchanged; `over_cap` is not in `WrapperState`/`wrapper_state_json` (the recorder's `ws` does
not carry it; its effect is checked through the episode-end info).

## Not exercised / caveats

- Playing-card rows (Standard packs): 5 rows in the fixtures (more in the 300 games, not counted per block there).
- Face-down shop jokers or pack cards, perishable/rental stickers (White Stake has none), non-finite `extra` values,
  `shop_cap` other than 32: code paths follow the Python, not exercised by a recorded step.
- `shop/table_over_cap/shop` > 0 never occurred (all 3 over-cap tables were pack openings); a dead end with
  `shop_actions` on never occurred (piece A lists the same gap).
- Integer arithmetic is f64; equal to Python's ints below 2^53 (every value seen is far below).
- Speed not measured: the shop rows take one `snapshot()` per shop-phase step.

## Provenance

Mac, `~/jru/native_obs/agents/S/`; tested `_native.abi3.so` sha256
`4f76e8351a702acf6f1b8599f5b663c71cc552c89330244fa1ea663d36216b99` (default features, system allocator), venv
`agents/S/venv` (req_nojd + maturin 1.16.0 + the patched jackdaw wheel). Python reference:
`~/jru/native_obs/venv` with `--port ~/jru/native_obs/ref_upgrade_9a990be`. Checkpoints `~/jru/native_obs/ckpt/shop02_s{1,2,3}_final.zip`.
Data: `agents/S/data/fxS/shop03_ckpt.jsonl.gz` (fixtures), `agents/S/data/nat_fx/`, `agents/S/data/g3/{py,nat}.jsonl.gz`.
Commands: section 4 of `A.md` with letter S, plus

```bash
venv/bin/python $B/record_steps.py python shop03 ckpt:$CK/shop02_s1_final.zip 787101 300 agents/S/data/g3/py.jsonl.gz --port ~/jru/native_obs/ref_upgrade_9a990be
agents/S/venv/bin/python $B/record_steps.py native shop03 ckpt:$CK/shop02_s1_final.zip 787101 300 agents/S/data/g3/nat.jsonl.gz --port ~/jru/native_obs/agents/S/wt
agents/S/venv/bin/python $B/compare_steps.py agents/S/data/g3/py.jsonl.gz agents/S/data/g3/nat.jsonl.gz
agents/S/venv/bin/python $B/g2_shop.py ~/jru/native_obs/ref_upgrade_9a990be ~/jru/native_obs/ckpt
```

Seeds used: 787001-787020, 787101-787400, 787501-787510, 787901-787903.

Rule touch: the first Python-route run wrote `~/jru/native_obs/ref_upgrade_9a990be/scripts/__pycache__/` (created
02:36, bytecode only; later runs set `PYTHONDONTWRITEBYTECODE=1`). Left in place; the coordinator may delete it.
