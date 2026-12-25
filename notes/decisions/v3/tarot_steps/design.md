# Design Spec: Two-Step Tarot / Spectral Targeting (`arm T`, `--tarot-steps`)

**Date:** 25 Dec 2026
**Driver:** Gemini 4 Neon (`gemini-4-neon-high`)
**Base:** `origin/main` (`519b4bf3`), `(128, 64)` `ent100_200m` backbone (`39.90%` `V3_DEV` / `38.10%` `V3_CONF_1`, `--joker-moves --slot-act silu --jm-substep-gamma 0.997 --jm-substep-lambda 0.95`)
**Modernizes:** `notes/decisions/v3/two_step_tarot/build_plan.md` (draft 4, 16 Dec 2026) onto jackdaw 1.3.0, `--joker-moves`, `V3RolloutBuffer`, exact-FP32 AMX (`v3_amx`, `v3_eval_amx`), `V3MPSHybridTrainer`, and Metal FP32 / Metal 4 NA (`v3_metal_train`).

## 1. Goal & Zero-Script Contract

Replace flat combinatorial `(consumable, card_combo)` action-table expansion (8–92 entries per targeting Tarot/Spectral on an 8-card hand) with a clean multi-step target-selection state machine, AND let `shop_head` score held consumables (`UseConsumable`) outside the shop so the network sees which consumable it is choosing instead of a shifting table index.

- **Zero scripts:** No script picks, filters, or prioritizes any consumable or target card. Only legal game rules (engine highlight limits, Cerulean Bell forced card, Aura editionless filter) are enforced.
- **Zero reward changes:** Reward stays pure v3 (`+1` blind ladder, `+1` ante, `+25` win, `-1` loss, `0` step).
- **Flag-off invariance:** With `--tarot-steps` omitted (`tarot_steps=False`), every observation shape, table entry, mask, state serialization (`WrapperState`), logit, gradient, and golden replay stays **0.0 ULP bit-identical** to `main`.
- **Composability:** Works both **together with `--joker-moves`** (the production `arm T` recipe on top of `ent100_200m`) and **standalone** (`--tarot-steps` without `--joker-moves`, obs v3 only).

## 2. Game Semantics (Verified on jackdaw 1.3.0)

Targeting consumables (`jackdaw_env::action::consumable_target_info(card).2 == true`, 21 centers total):
- **15 Tarots:** Magician (`1..2`), Empress (`1..2`), Hierophant (`1..2`), Lovers (`1..1`), Chariot (`1..1`), Justice (`1..1`), Strength (`1..2`), Hanged Man (`1..2`), Death (`2..2`, ordered), Devil (`1..1`), Tower (`1..1`), Star (`1..3`), Moon (`1..3`), Sun (`1..3`), World (`1..3`).
- **6 Spectrals:** Talisman (`1..1`), Deja Vu (`1..1`), Trance (`1..1`), Medium (`1..1`), Cryptid (`1..1`), Aura (`1..1`, editionless hand card only).

### 2.1 State Machine (`native/crates/balatro_native/src/tarot_steps.rs`)

```rust
pub enum TargetSource {
    Held(usize), // ActionType::UseConsumable (11), AreaId::Consumables
    Pack(usize), // ActionType::PickPackCard  (14), AreaId::PackCards
}

pub struct PendingTarget {
    pub source: TargetSource,
    pub picked: Vec<usize>, // hand indices picked so far, in pick order
    pub min_targets: usize, // 1..=2
    pub max_targets: usize, // 1..=3 (capped at 5)
    pub is_aura: bool,
    pub is_death: bool,
}
```

Stored in `WrapperState::tarot_steps: Option<TarotState>` with `#[serde(default, skip_serializing_if = "Option::is_none")]`, alongside episode diagnostic counters (`ep_uses`, `ep_pack_uses`, `ep_held_uses`, `ep_death_uses`, `ep_death_reorders`, `ep_target_steps`).

### 2.2 Top-Level Begin Entries (`table.rs`)

When `tarot_steps` is ON and `PendingTarget` is `None`:
- For `t in {11 (UseConsumable), 14 (PickPackCard)}` and each entity `e` where `mask.entity_mask(at)[e]` is true and `consumable_target_info(card).2` is true:
  - Emit **one** begin entry `TableEntry::new(t, Some(e as u32), None)` **iff** `can_begin_target(game, card)` is true (guaranteeing a legal finish exists over addressable hand slots `0..hand.len().min(32)`):
    - **Aura:** if Cerulean Bell forces `f`, require `f < addr && hand[f].edition.is_none()`; else require at least one `c < addr` with `hand[c].edition.is_none()`.
    - **Death:** require `addr >= 2` and (`f.is_none() || f < addr`).
    - **Other (`min..=max`):** require `addr >= min` and (`f.is_none() || (f < addr && max >= 1)`).
  - Non-targeting consumables and non-consumable pack cards (Standard/Buffoon/Planet) emit their normal single entry and commit immediately.
- `PlayHand` (0) and `Discard` (1) remain strictly first (`< 436` for hands `<= 8`), preserving `MENU_PREFIX_LEN = 436`.
- `PendingMove` (`--joker-moves`) and `PendingTarget` (`--tarot-steps`) are **mutually exclusive**: while one is active, the other is inactive and offers no begin entry.

### 2.3 Target Sub-Steps (`Target(c)` and `Done`)

When `PendingTarget` is active:
- Sub-step table entries reuse valid idle `ActionType` codes `< 23` unused by `joker_moves`:
  - Indices `0..addr`: `TableEntry::new(TAROT_TARGET_TYPE=17, Some(c as u32), None)` (`Target(c)`).
  - Index `addr` (appended iff `can_done` is true): `TableEntry::new(TAROT_DONE_TYPE=18, None, None)` (`Done`).
- **Cerulean Bell (`f = hand.iter().position(|c| c.ability.forced_selection)`):**
  - **Aura:** if `f = Some(fi)`, only `Target(fi)` is legal; picking it auto-commits `[fi]`. If `f = None`, every editionless `c < addr` is legal; picking commits `[c]`.
  - **Death (`min = 2, max = 2`):**
    - Pick 1 (`picked = []`): any `dst < addr` is legal (including `fi`).
    - Pick 2 (`picked = [dst]`): if `f = Some(fi)` and `dst != fi`, **only** `Target(fi)` is legal; otherwise any `src < addr` with `src != dst` is legal. Auto-commits on pick 2!
    - `Done` is never offered (`min == max == 2`).
  - **Other targeting consumables (`min = 1, max in {1, 2, 3}`):**
    - If `f = Some(fi)` and `max == 1`: only `Target(fi)` is legal; picking it auto-commits `[fi]`.
    - If `f = Some(fi)` and `max >= 2`:
      - At `picked = []`: every `c < addr` is legal. Picking `fi` sets `picked = [fi]` (len 1). Picking `c != fi` sets `picked = [fi, c]` (len 2, explicitly recording the forced card so the network sees every card that will actually be modified!).
      - If `picked.len() == max`, auto-commit immediately with explicit targets `picked` (which always includes `fi`).
      - Otherwise (`1 <= picked.len() < max`), offer `Target(c)` for `c < addr` not in `picked`, plus `Done` (commits `picked`).
    - If `f = None`: picking `c` pushes `c` to `picked`; if `picked.len() == max`, auto-commit immediately; else offer `Target(c')` for `c' not in picked`, plus `Done` whenever `picked.len() >= min`.
- **No cancel step; fail closed:** An all-false sub-step mask raises `ObsError::State` (unreachable by `can_begin_target`).

### 2.4 Death Order Preservation

In jackdaw 1.3.0 (`jackdaw-core/src/consumables/hand.rs:27-41`), Death copies the **rightmost** highlighted card (by hand position) onto the other.
- Pick 1 = `dst` (card to change), Pick 2 = `src` (card to copy).
- If `p_src > p_dst`: execute `UseConsumable`/`PickPackCard` directly with `[p_dst, p_src]`.
- If `p_src < p_dst`:
  1. Record `id_dst = hand[p_dst].sort_id`, `id_src = hand[p_src].sort_id`.
  2. Move `dst` left to `p_src` via `p_dst - p_src` `Action::SwapHandLeft` calls (without incrementing `base.step_count`). Moving `dst` left (rather than `src` right) preserves Cerulean Bell's `first_forced ∈ {dst, src}` invariant even if an earlier Death left two forced cards in hand with the second forced card sitting between `p_src` and `p_dst`.
  3. Re-locate `new_p_dst` and `new_p_src` by `sort_id`, then execute `UseConsumable`/`PickPackCard` with `[new_p_dst, new_p_src]`.
  4. **Post-Death restore:** ONLY if the episode did not end, `phase` is still `SelectingHand` or `PackOpening`, and `id_dst` is still in `areas.hand()` at `cur_p_dst < p_dst` (with `p_dst < hand.len()`), move `id_dst` back right to `p_dst` via `Action::SwapHandRight` (without incrementing `step_count`) and recompute `mask` and `StateSummary`. On the closing pick of a pack (`PackClose` -> `Shop`/`BlindSelect`, hand returned to deck), restore is skipped cleanly.
  5. On transactional `step()` (non-fast), clone `Game` before pre-swaps so any unexpected engine error leaves the env untouched.

## 3. Observation & Network Architecture (Zero New Heads!)

### 3.1 Observation Space

- Reuses existing `shop_base (64, 63)`, `shop_cards (32, 15)`, `shop_refs (2304, 4)` (uint8 in rollout buffer).
- Adds one compact 8-float flattened key **`tarot_pending (8,)`** when `tarot_steps=True` (automatically included in `V3ActorExtractor` and `V3CriticExtractor`, adding only `8 * 128 * 2 + 8 * 2 * 2 = 2,080` trunk parameters, `+0.095%` of 2.18M params):
  - `[0]`: `1.0` when `PendingTarget` is active, else `0.0`
  - `[1]`: `picked.len() / 3.0`
  - `[2]`: `min_targets / 3.0`
  - `[3]`: `max_targets / 3.0`
  - `[4]`: `1.0` if `is_death` else `0.0`
  - `[5]`: `1.0` if `is_aura` else `0.0`
  - `[6]`: `1.0` if `source == Pack` else `0.0`
  - `[7]`: `1.0` if `Done` is currently legal else `0.0`
- When both `--joker-moves` and `--tarot-steps` are ON, `pending[0]` is `1.0` iff **both** are at top-level (`PendingMove::None && PendingTarget::None`), and `0.0` on any sub-step (`pending[1..=2]` mark `PickFrom`/`PickTo`; `tarot_pending[0]` marks `PendingTarget`).

### 3.2 `shop_refs` Population (`shop.rs`)

When `tarot_steps=True`:
1. **`Shop` / `PackOpening` top-level:** Identical to `main`, except targeting `PickPackCard` / `UseConsumable` entries now appear once each with `[base, 0, 0, 0]`.
2. **Non-shop top-level (`SelectingHand`, `BlindSelect`, `RoundEval`):** Populate `shop_base`, `shop_cards` (hand cards in `SelectingHand`), and `shop_refs` for every `UseConsumable` (type 11) entry in `table`! If the player has no usable held consumable, all three buffers stay cleanly empty (`dirty == 0`, zero copy cost in `py_vec.rs`).
3. **`PendingTarget` sub-step:**
   - `shop_base[0]` = `fill_row_gs` for the active consumable (`t = 11` or `14`, `entity = e`, `NCARDS = 0`).
   - `shop_cards[0..n_hand]` = scrubbed live hand cards (up to 32).
   - For each legal `Target(c)` at action index `c`: `shop_refs[c] = [1, p0+1, ..., c+1]` (1..=3 card slots -> `NCARDS = (n_picked + 1) / 5`). Order is preserved in `[t1, t2, t3]`, so for Death `t1` is always the card to change and `t2` is the card to copy!
   - For `Done` (when legal, at action index `addr`): `shop_refs[addr] = [1, p0+1, ...]` (`NCARDS = n_picked / 5`, with the next card slot all zeros — unambiguously distinct from every `Target(c)` row).

### 3.3 Unified Logit & Critic Rules Across All 6 Backends

Define two orthogonal flags per row:
- `is_tarot_sub = ("tarot_pending" in obs) & (obs["tarot_pending"][:, 0] > 0.5)`
- `is_move_sub = ("pending" in obs) & (obs["pending"][:, 0] <= 0.5) & (~is_tarot_sub)`
- `is_any_sub = is_move_sub | is_tarot_sub`
- `is_shop_replace = is_tarot_sub | ((~is_any_sub) & (Shop | PackOpening))`

Then:
- **Slot head:** active iff `SelectingHand & hand_size <= 8 & h > 0 & v3_hand <= 8 & (~is_any_sub)`.
- **`shop_rows`:** when `tarot_steps=False`, scans `shop_refs[..., 0] > 0.5` on `shop_phase` rows (0.0 ULP unchanged). When `tarot_steps=True`, scans `shop_refs[..., 0] > 0.5` on all non-`is_move_sub` rows (covering `Shop`, `PackOpening`, `PendingTarget` sub-steps, AND non-shop top-level held `UseConsumable`!).
- **Actor logits:**
  - Start with `action_net + menu_bias + slot_term`.
  - If `is_shop_replace`: fill row with `NEG (-1e8)`.
  - If `is_move_sub`: fill row with `NEG (-1e8)`.
  - Scatter `z_shop = shop_head(shop_rows)` onto `(b_sh, a_sh)` (overwriting `-1e8` on `is_shop_replace` rows, and overwriting ONLY the held `UseConsumable` indices on `SelectingHand`/`BlindSelect`/`RoundEval` top-level rows!).
  - Scatter `z_move = move_head(move_rows)` onto `(b_mv, a_mv)`.
- **Critic (`V3CriticExtractor`):** Pools the exact same `shop_rows` via `vf_shop_row -> SiLU -> sum & max`, plus flat `tarot_pending` (and `pending`).
- **Metal FP32 / Metal 4 NA (`v3_metal_train.mm`), AMX Rollout (`v3_amx.cpp`), AMX Eval (`v3_eval_amx.{py,cpp}`), and MPS (`v3_mps.py`):** Implement this exact same rule with verified parity (`< 2e-5` FP32, `< 2e-3` Metal NA, 0 mismatches on AMX eval).

## 4. RL Credit Assignment & Entropy (Why Tarot != Joker Moves)

1. **Step accounting:**
   - Non-committing Tarot sub-steps (`Begin`, non-final `Target`) return `substep_kind = 2` (`info["substep"] = True`), do NOT increment `base.step_count` (`max_steps`), `visit_actions` (`shop_visit_cap`), `agent_steps`, or `model.num_timesteps` (so 200M steps = 200M committing game actions, identical to `ent100_200m`!).
   - The final committing `Target` or `Done` returns `substep_kind = 0` (`info["substep"] = False`) and counts as 1 normal committing action.
2. **GAE discounting (`V3RolloutBuffer` `substeps` uint8 enum: `0=commit, 1=move_substep, 2=tarot_substep`):**
   - `0` (commit): `gamma = 0.99, lambda = 0.95`
   - `1` (joker-move substep): `gamma = 0.997, lambda = 0.95` (anti-stalling brake)
   - `2` (tarot-target substep): **`gamma = 1.0, lambda = 1.0`**!
   - *Why `1.0 / 1.0` instead of `0.997 / 0.95` for Tarot sub-steps:* A Tarot chain cannot loop (strictly `<= 3` steps and consumes the card), whereas `0.997` at `V ≈ 20` (Ante 6–8 winning runs) would impose an artificial `-0.06` TD penalty per extra target card — biasing the agent to click `Done` after 1 card on Sun/Moon/Star/World/Strength/Empress! With `1.0 / 1.0`, picking a 1-, 2-, or 3-target Tarot pays the exact same `0.99` single-step discount as Hermit or Temperance.
3. **Entropy bonus (`V3Policy`, `v3_metal_train.mm`, `v3_mps.py`):**
   - Top-level targeting begin entries (`UseConsumable`, `PickPackCard`) stay in **`real_mask`** (full exploration, no move tax).
   - `PendingTarget` sub-steps (`is_tarot_sub`) get **normal PPO entropy (`ent_coef * H_target`)** so the policy explores hand-card target combinations instead of collapsing onto card slot 0.
   - `PendingMove` sub-steps (`is_move_sub`) and top-level `MoveJoker` keep exact **`H_eff = (1 - p_M) * H_real`** (0 entropy on move sub-steps).

## 5. Evaluation Recorders & Logging

- `NativeEnv::resolve_action(a)` (exposed on `RunFace.committed_action(a)`) maps a chosen table index `a` to:
  - `None` for non-committing sub-steps (Move begin, PickFrom, Tarot begin, non-final Target),
  - `Some(FactoredAction(11 or 14, entity, final_targets))` for committing Tarot `Target`/`Done` steps,
  - `Some(FactoredAction(16, to, None))` for committing `PickTo`,
  - `Some(table[a])` for all other top-level actions.
- `v3_play.py`, `HandEventWrapper`, and `MechanicsWrapper` read `committed_action(a)` so every multi-step targeting use produces **exactly one** `PickPackCard` / `UseConsumable` event and mechanic count (never double-counted), with `targets` attached on the committed shop/hand event row under `tarot_steps=True` (leaving non-`tarot_steps` streams byte-identical).
- Episode-end `info` adds `tarot/uses`, `tarot/pack_uses`, `tarot/held_uses`, `tarot/death_uses`, `tarot/death_reorders`, `tarot/target_steps` (and `v3_eval.py` summarizes them in `summary.json`), and rollout logs record `tarot/tarot_substep_share` separately from `move/substep_share`.
