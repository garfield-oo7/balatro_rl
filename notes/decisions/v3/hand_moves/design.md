# Design Spec: Hand Card Moves (`MoveCard`, `--hand-moves`)

**Date:** 26 Dec 2026
**Driver:** Gemini 4 Neon (`gemini-4-neon-high`)
**Base:** `origin/main` (`a49ca771`), `(128, 64)` `ent100_200m` backbone (`39.90%` `V3_DEV` / `38.10%` `V3_CONF_1`, `--joker-moves --slot-act silu --jm-substep-gamma 0.997 --jm-substep-lambda 0.95`)
**Modernizes:** Hand moves section of `notes/decisions/v3/two_step_tarot/build_plan.md` (draft 4, 16 Dec 2026) onto jackdaw 1.3.0, `--joker-moves`, `--tarot-steps`, `V3RolloutBuffer`, exact-FP32 AMX (`v3_amx`, `v3_eval_amx`), `V3MPSHybridTrainer`, and Metal FP32 / Metal 4 NA (`v3_metal_train`).

## 1. Goal & Zero-Script Contract

Give the network direct, factorized control over hand card order (`MoveCard -> PickFrom -> PickTo`) in `SelectingHand` and `PackOpening` (whenever `hand.len() >= 2`), so it can learn left-to-right scoring order (Hanging Chad, Photograph, Glass after `+Mult`, held Shoot the Moon left of Baron/Steel) and Death card direction without any scripted play.

- **Zero scripts:** No script chooses, filters, or prioritizes any hand card move. Only legal game rules and the anti-loop guard (Rule (d) + per-decision move cap) are enforced.
- **Zero reward changes:** Pure v3 reward (`+1` blind ladder, `+1` ante, `+25` win, `-1` loss, `0` step).
- **Flag-off invariance:** With `--hand-moves` omitted (`hand_moves=False`), every observation shape, table entry, mask, state serialization (`WrapperState`), logit, gradient, and golden replay stays **0.0 ULP bit-identical** to `main` (`a49ca771`).
- **Composability:** Works standalone (`--hand-moves`), together with `--joker-moves` (the controlled overnight experiment on top of `ent100_200m`), and together with `--joker-moves --tarot-steps`.

## 2. Game Semantics (Verified on jackdaw 1.3.0)

- `Action::SwapHandLeft(i)` / `Action::SwapHandRight(i)` are legal in `Phase::SelectingHand` and `Phase::PackOpening` whenever `hand.len() >= 2` (`jackdaw-core/src/legal.rs:139-145`, `action.rs:894-915`).
- `PlayHand` sorts selected hand indices ascending (`action.rs:344-379`), so played cards always score left-to-right by hand position; held-in-hand triggers (`Shoot the Moon`, `Baron`, `Steel`) also evaluate left-to-right.
- Moving a card from `from` to `to` executes `|to - from|` adjacent `SwapHandRight` (`to > from`) or `SwapHandLeft` (`to < from`) actions through `Game::step` in one agent step, without incrementing `base.step_count` or `visit_actions`.
- **Cerulean Bell:** `Card.ability.forced_selection` travels with the moved card; recomputing `ActionMask::compute(game, Legality::Vanilla)` immediately updates `mask.forced_card` to the card's new hand index.
- **Face-down cards:** `shop_cards` encodes every hand card through `encode_playing_card_gs` + `public::scrub_shop_card` (only `face_down=1` and `pos/20` visible; rank/suit/enhancement/edition/seal/bonus strictly zeroed). `HandMoveState` tracks internal `sort_id` sequences solely for Rule (d) permutation deduplication and never exposes any `sort_id` in observations.
- **No sort buttons:** Only `MoveCard -> PickFrom -> PickTo` is added (zero non-zero-initialized `action_net` entries, complete permutation freedom, exact symmetry with `MoveJoker`).

## 3. State Machine (`native/crates/balatro_native/src/hand_moves.rs`)

```rust
pub enum PendingHandMove {
    None,
    PickFrom,
    PickTo { from: usize },
}
```

Stored in `WrapperState::hand_moves: Option<HandMoveState>` with `#[serde(default, skip_serializing_if = "Option::is_none")]`:
- **Phases:** `SelectingHand` and `PackOpening` when `hand.len() >= 2` and `!visit_capped`.
- **Action types (all `< 23`, reusing idle hand-swap codes):**
  - Top-level begin entry: `TableEntry::new(HMOVE_BEGIN_TYPE=17, None, None)` (`entity.is_none()` distinguishes it unambiguously from idle `SwapHandLeft(Some(i))`; mutual exclusion with `PendingTarget` guarantees zero collision with `TAROT_TARGET_TYPE=17`).
  - `PickFrom`: `n = hand.len().min(32)` entries `TableEntry::new(HMOVE_FROM_TYPE=17, Some(p), None)`.
  - `PickTo { from }`: `n` entries `TableEntry::new(HMOVE_TO_TYPE=18, Some(s), None)`.
- **Table budget:** Top-level enumeration reserves 1 slot per active begin entry (`actions - can_begin_joker - can_begin_hand`), keeping `table.len() <= 2304` and `PlayHand`/`Discard` strictly `< 436`.
- **Rule (d) loop guard & per-decision cap:**
  - Exact same Rule (d) stack (`path`, `blocked`) as `JokerMoveState`: moving to `path[len - 2]` is an undo (popping the abandoned order onto `blocked`); all other visited/blocked orders are masked.
  - Cap: `hand_move_cap(n_hand) = (n_hand + 2).max(4) as u16` (10 for an 8-card hand, 16 for a 14-card hand).
  - **Cross-area independence:** `JokerMoveState` and `HandMoveState` reset **only** on committing game actions (never on each other's moves), so alternating joker and hand moves can never reset either move cap.
  - `PendingMove`, `PendingHandMove`, and `PendingTarget` are mutually exclusive.
- **Step accounting & diagnostics:**
  - All `HandMove` steps (`Begin`, `PickFrom`, `PickTo`) return `substep_kind = SUBSTEP_HAND_MOVE (3)` (`info["substep"] = True`), do not increment `base.step_count`, `visit_actions`, or `model.num_timesteps`, and record a completed `PickTo` in `ws.run.record_hand_move()` (`SwapHandRight`).
  - Episode-end `info` emits:
    - `hand_move/moves`, `hand_move/undos`, `hand_move/cap_hits`, `hand_move/ref_overflow`
    - `hand_move/plays_after_move` (PlayHand commits following >= 1 hand move in that decision)
    - `hand_move/play_order_changed` (played cards' relative left-to-right order changed vs decision start)
    - `hand_move/held_order_changed` (held-in-hand cards' relative left-to-right order changed vs decision start)
    - `hand_move/score_improved_plays` (PlayHand commits where scored-menu best ratio improved over decision start)

## 4. Observation Space & Network Architecture

### 4.1 Observation Keys (`v3_shapes.py`, `types.rs`)

When `hand_moves=True` (all absent when `hand_moves=False`):
- **`hand_pending (16,)`** (float32, flattened into actor & critic trunks, exact mirror of `pending (16,)`):
  - `[0]`: `1.0` iff top-level (`PendingHandMove::None && PendingMove::None && PendingTarget::None`), else `0.0`
  - `[1]`: `1.0` on `PickFrom`, `[2]`: `1.0` on `PickTo`
  - `[3]`: `min(1.0, moves_used / cap)`, `[4]`: `min(1.0, (cap - moves_used) / 16.0)`
  - `[5]`: `min(1.0, (path.len() - 1) / 16.0)`, `[6]`: `1.0` if undo available
  - `[7]`: `min(1.0, blocked.len() / 16.0)`
  - `[8]`: `1.0` if `last_from.is_some()`, `[9]`: `(last_from + 1) / 32.0`, `[10]`: `(last_to + 1) / 32.0`, `[11]`: `(from + 1) / 32.0` during `PickTo`
  - `[12..16]`: `best_before_last`, `best_seen`, `(cur_best - best_before_last).clamp(-3, 3)`, `(cur_best - best_seen).clamp(-3, 0)` (in `SelectingHand`, inform-only)
- **`hmove_refs (32, 5)`** (float32, in `ROW_KEYS` — never flattened): packed `[kind, action_idx, from_1based, to_1based, is_undo]` (`kind = 0` terminates, `1 = Begin`, `2 = PickFrom`, `3 = PickTo`).
- **Reuses `shop_cards (32, 15)`** (zero extra rollout-buffer RAM): whenever `hand_moves=True` and `hand.len() > 0`, `shop.rs` populates `shop_cards[0..n_hand]` with scrubbed public hand-card rows (leaving `shop_base` and `shop_refs` untouched outside shop/pack unless `tarot_steps` populates them). `py_vec.rs` tracks `shop_slot_dirty` as two bitflags (`base/refs` vs `cards`) to skip clearing untouched `shop_base`/`shop_refs` on `SelectingHand` steps.

### 4.2 Dedicated Zero-Initialized `hand_move_head`

Mirror of `move_head`, sized for 32 hand slots and 15-float card rows (no `key_emb` lookup needed):
- Per populated row in `hmove_refs`:
  `x = [kind_oh(3), from_card(15), from_slot_oh(32), to_card(15), to_slot_oh(32), is_undo(1), dir_dist(1)]` -> **`HMOVE_ROW_IN_W = 99`** floats (`dir_dist = (to - fr) / 32.0` on `kind == 3`).
- Layers (`hw = head_width = 64`, `tw = trunk_width = 128`):
  - `hmove_row: Linear(99, hw)`
  - `hmove_ctx: Linear(tw, hw, bias=False)`
  - `hmove_mid: Linear(hw, hw)`
  - `hmove_out: Linear(hw, 1)` — **zero-initialized (`weight = 0, bias = 0`)** so initial `MoveCard` probability starts tiny and does not disrupt early learning or `SellJoker`.
- Total parameter delta over `ent100_200m`: **`+22,977` params (`+1.05%`)** (`18,817` head + `4,160` trunk for `hand_pending (16,)`).

### 4.3 Unified Sub-Step Rules, `H_eff`, and Metal Buffer Packing

- `is_tarot_sub = ("tarot_pending" in obs) & (tarot_pending[:, 0] > 0.5)`
- `is_move_sub = (((pending[:, 0] <= 0.5) if "pending" in obs else False) | ((hand_pending[:, 0] <= 0.5) if "hand_pending" in obs else False)) & (~is_tarot_sub)`
- On `is_move_sub`: slot head is OFF, `shop_head` is OFF, logits are filled with `NEG (-1e8)` before scattering `move_head` / `hand_move_head`, and PPO entropy is `0.0`.
- At top-level: `real_mask` excludes BOTH `move_refs` and `hmove_refs` action indices, so `_jm_effective_entropy` computes exact **`H_eff = (1 - p_move_any) * H_real`** where `p_move_any = p_joker_move + p_hand_move`.
- **GAE discounting (`V3RolloutBuffer`):** `substeps == 1` (`SUBSTEP_MOVE`) and `substeps == 3` (`SUBSTEP_HAND_MOVE`) both use `--jm-substep-gamma 0.997 --jm-substep-lambda 0.95`; `substeps == 2` (`SUBSTEP_TAROT`) uses `1.0 / 1.0`; `substeps == 0` uses `0.99 / 0.95`.
- **Metal 4 (`v3_metal_train.mm`):** Adds 7 `ParamSlice` entries (`P_HMOVE_*`, 49 total; zero-sized when `has_hmove_head == 0`). Packs both `move_head` (`z_move`) and `hand_move_head` (`z_hmove`) into the existing unified per-decision sparse move-logit stream `(mv_offs, mv_a, z_move_all, g_z_move_all)` consumed by `logits_ppo` / `logits_bwd_mv` — staying within Metal's 31-buffer kernel limit while giving exact `H_eff = (1 - p_move_any) * H_real` in both FP32 and Metal 4 NA.
