//! PIECE E: the project's action table and RunWrapper's mask.
//!
//! Replaces `CompatGymEnv._enumerate_actions` (`scripts/compat_env.py:263-325`) with `_card_actions` →
//! `_unfiltered_card_actions` / `_orig_card_actions` (`:97-118`, the forced-card filter dropped by
//! `install_full_card_table`), `_card_combos` / `_cached_card_actions` (`:76-94`, same output with or without the
//! cache), `_subsample` (`:67-73`, `rng.choice` then sorted), `py_idle_entries` (`:166-177`), `_is_aura` (`:336-340`)
//! and the Aura expansion (edit c), `set_combo_budget(True)` (218), the whole-table subsample to `_jw.MAX_ACTIONS`,
//! upstream's `_selection_sizes` (`jd:env/gymnasium_wrapper.py:100-104`) and type sets (`:70-92`), the TARGETED
//! path's `game._g.consumable_target_info(area, e)` (`jackdaw-py/src/lib.rs:321-330`:
//! `jackdaw_env::action::consumable_target_info` of the area's card, a ValueError when there is none), and
//! `RunWrapper.action_masks` (`scripts/balatro_wrappers.py:214-230`, mask_idle=True) over the base prefix mask
//! `_MASK_TABLE[min(len, A)]`. Spec: `scratch/wrappers.md` 3.1-3.2.
//!
//! The mask is `env_view("vanilla", True)`'s (`jd:env/balatro_env.py:177-178`, `:273-282`): `ActionMask::compute`
//! with `Legality::Vanilla`, never `forbid_free_moves` (`max_free_moves=None`). Python's `t in mask.entity_masks`
//! is `ActionMask::entity_mask(t).is_some()` (`jackdaw-py/src/env.rs` `mask_to_py` writes exactly those types).
//!
//! RNG contract (Sol amendment 3b): the env owns one [`NpRng`] (`BaseEnv::np_rng`, numpy's `_np_rng`), passed
//! `&mut` here; its state persists across steps and unseeded resets. Draw order inside a call: t=0's combos,
//! t=1's, then each targeting entity in order, then the whole-table subsample.

use std::sync::OnceLock;

use jackdaw_core::area::AreaId;
use jackdaw_core::game::Game;
use jackdaw_core::state::Phase;
use jackdaw_env::action::{ActionType, NUM_ACTION_TYPES, consumable_target_info};
use jackdaw_env::mask::ActionMask;

use crate::nprng::NpRng;
use crate::types::{HAND_REF_ROWS_V31, HAND_REF_SENTINEL, HAND_REF_WIDTH_V31, HAND_ROWS_V31, ObsError, TableEntry};

/// `compat_env.FULL_COMBO_BUDGET` (`set_combo_budget(True)`, every run07/run10 env).
pub const CARD_COMBO_BUDGET: usize = 218;
/// Edit (a): RerollBoss, BuyAndUse, skipped under obs v1/v2. Obs v3 (build plan 2.4) enumerates them at their type
/// position (after every other type, so the entries before them keep their indices).
const SKIPPED: [u8; 2] = [21, 22];
/// Edit (b): SwapJokersLeft/Right, SwapHandLeft/Right, SortHandRank/Suit (also RunWrapper's IDLE_ACTION_TYPES).
const SWAP_J_L: u8 = 15;
const SWAP_J_R: u8 = 16;
const SWAP_H_L: u8 = 17;
const SWAP_H_R: u8 = 18;
const SORT_RANK: u8 = 19;
const SORT_SUIT: u8 = 20;
const AURA_KEY: &str = "c_aura";

/// `_jw._SIMPLE_TYPES` (no entity, no cards).
fn is_simple(t: u8) -> bool {
    matches!(t, 2..=7 | 19 | 20 | 21)
}

/// `_jw._ENTITY_ONLY_TYPES`.
fn is_entity_only(t: u8) -> bool {
    matches!(t, 8 | 9 | 10 | 12 | 13 | 15..=18 | 22)
}

/// `_jw._CARD_ONLY_TYPES` (PlayHand, Discard; also RunWrapper's CARD_SELECT_TYPES).
fn is_card_only(t: u8) -> bool {
    t <= 1
}

/// `_jw._TARGETED_ENTITY_SOURCES`.
fn targeted_area(t: u8) -> Option<AreaId> {
    match t {
        11 => Some(AreaId::Consumables),
        14 => Some(AreaId::PackCards),
        _ => None,
    }
}

/// RunWrapper's IDLE_ACTION_TYPES.
pub fn is_idle(t: u8) -> bool {
    (SWAP_J_L..=SORT_SUIT).contains(&t)
}

/// `_subsample(items, budget, rng)`: the items if within budget, else `rng.choice(len, budget, replace=False)`,
/// sorted, the items at those indices.
fn subsample<T>(items: Vec<T>, budget: usize, rng: &mut NpRng) -> Vec<T> {
    if items.len() <= budget {
        return items;
    }
    let mut idx = rng.choice(items.len(), budget);
    idx.sort_unstable();
    let mut slots: Vec<Option<T>> = items.into_iter().map(Some).collect();
    idx.into_iter().map(|i| slots[i].take().expect("distinct indices")).collect()
}

/// Clear `table` before refilling (`TableCards::Inline` needs no heap recycling).
pub fn recycle_table(table: &mut Vec<TableEntry>, _pool: &mut Vec<Vec<u32>>) {
    table.clear();
}

/// Precomputed static card-combo tables for `t in {0 (PlayHand), 1 (Discard)}`, `h in 0..=8`,
/// `legal = [0..h]`, `min_select = 1`, `max_select = 5` (all <= 218 entries -> never subsampled).
fn static_card_actions() -> &'static [[Vec<TableEntry>; 9]; 2] {
    static TABLES: OnceLock<[[Vec<TableEntry>; 9]; 2]> = OnceLock::new();
    TABLES.get_or_init(|| {
        std::array::from_fn(|t| {
            std::array::from_fn(|h| {
                let pool: Vec<u32> = (0..h as u32).collect();
                let mut v = Vec::new();
                let upper = h.min(5);
                let lower = 1usize.min(upper);
                let mut dummy_pool = Vec::new();
                push_combos_pooled(&mut v, &mut dummy_pool, t as u8, None, &pool, lower, upper + 1);
                v
            })
        })
    })
}

/// `itertools.combinations(pool, k)` for `k` in `first..stop`, each in lexicographic order (`_card_combos` with
/// `required=None`), appended to `out` as `(t, e, combo)` entries. `k = 0` gives one empty selection.
fn push_combos_pooled(
    out: &mut Vec<TableEntry>,
    _vec_pool: &mut Vec<Vec<u32>>,
    t: u8,
    e: Option<u32>,
    pool: &[u32],
    first: usize,
    stop: usize,
) {
    let n = pool.len();
    let mut idx = [0usize; 16];
    let mut idx_spill: Vec<usize> = Vec::new();
    let mut cards_buf = [0u32; 5];
    for k in first..stop {
        if k > n {
            break;
        }
        if k <= 5 {
            for (j, slot) in idx[..k].iter_mut().enumerate() {
                *slot = j;
            }
            loop {
                for j in 0..k {
                    cards_buf[j] = pool[idx[j]];
                }
                out.push(TableEntry::with_cards_slice(t, e, &cards_buf[..k]));
                let Some(i) = (0..k).rev().find(|&i| idx[i] != i + n - k) else { break };
                idx[i] += 1;
                for j in i + 1..k {
                    idx[j] = idx[j - 1] + 1;
                }
            }
        } else if k <= idx.len() {
            for (j, slot) in idx[..k].iter_mut().enumerate() {
                *slot = j;
            }
            loop {
                let cards: Vec<u32> = idx[..k].iter().map(|&i| pool[i]).collect();
                out.push(TableEntry::new(t, e, Some(cards)));
                let Some(i) = (0..k).rev().find(|&i| idx[i] != i + n - k) else { break };
                idx[i] += 1;
                for j in i + 1..k {
                    idx[j] = idx[j - 1] + 1;
                }
            }
        } else {
            idx_spill.clear();
            idx_spill.extend(0..k);
            loop {
                let cards: Vec<u32> = idx_spill.iter().map(|&i| pool[i]).collect();
                out.push(TableEntry::new(t, e, Some(cards)));
                let Some(i) = (0..k).rev().find(|&i| idx_spill[i] != i + n - k) else { break };
                idx_spill[i] += 1;
                for j in i + 1..k {
                    idx_spill[j] = idx_spill[j - 1] + 1;
                }
            }
        }
    }
}

#[cfg(test)]
fn push_combos(out: &mut Vec<TableEntry>, t: u8, e: Option<u32>, pool: &[u32], first: usize, stop: usize) {
    let mut vp = Vec::new();
    push_combos_pooled(out, &mut vp, t, e, pool, first, stop);
}

/// `_card_actions(t, e, legal_cards, min_select, max_select, rng)` (the unfiltered form): every combo of sizes
/// `_selection_sizes(n, min, max)`, subsampled to `CARD_COMBO_BUDGET` when there are more.
#[allow(clippy::too_many_arguments)]
fn push_card_actions(
    out: &mut Vec<TableEntry>,
    vec_pool: &mut Vec<Vec<u32>>,
    t: u8,
    e: Option<u32>,
    legal: &[u32],
    min_select: usize,
    max_select: usize,
    rng: &mut NpRng,
) {
    if e.is_none()
        && t <= 1
        && min_select == 1
        && max_select == 5
        && legal.len() <= 8
        && legal.iter().enumerate().all(|(i, &c)| c == i as u32)
    {
        out.extend_from_slice(&static_card_actions()[usize::from(t)][legal.len()]);
        return;
    }
    let upper = legal.len().min(max_select);
    let lower = min_select.min(upper);
    let start = out.len();
    push_combos_pooled(out, vec_pool, t, e, legal, lower, upper + 1);
    let added = out.len() - start;
    if added > CARD_COMBO_BUDGET {
        let tail = out.split_off(start);
        out.extend(subsample(tail, CARD_COMBO_BUDGET, rng));
    }
}

/// `_enumerate_actions(mask, info)` for the live `game` at `phase`, with the vanilla `mask` of that state
/// (`env_view`'s mask, legality "vanilla", free moves allowed), drawing from `rng`, capped at `max_actions`
/// (500 or 640; `_jw.MAX_ACTIONS`). Python's only caught error (the ValueError of `consumable_target_info` for a
/// missing card) skips the entity, as in Python; nothing else here can fail.
pub fn enumerate(
    game: &Game,
    mask: &ActionMask,
    phase: Phase,
    rng: &mut NpRng,
    max_actions: usize,
) -> Result<Vec<TableEntry>, ObsError> {
    let mut actions = Vec::with_capacity(512);
    let mut pool = Vec::new();
    enumerate_into(game, mask, phase, rng, max_actions, false, &mut actions, &mut pool)?;
    Ok(actions)
}

/// obs v3 (build plan 2.2, 2.4): [`enumerate`] with types 21 (RerollBoss) and 22 (BuyAndUse) enumerated (edit (a)
/// off), and a whole-table subsample that never moves PlayHand/Discard: past `max_actions` the `count(type <= 1)`
/// entries (the first ones, in type order) are kept and only the rest is subsampled to `max_actions` minus that count.
/// Returns the table and whether it was subsampled (`table/subsampled`). Python twin: `CompatGymEnv._enumerate_actions`
/// with `obs_version="v3"`.
pub fn enumerate_v3(
    game: &Game,
    mask: &ActionMask,
    phase: Phase,
    rng: &mut NpRng,
    max_actions: usize,
) -> Result<(Vec<TableEntry>, bool), ObsError> {
    let mut actions = Vec::with_capacity(512);
    let mut pool = Vec::new();
    let sub = enumerate_into(game, mask, phase, rng, max_actions, true, &mut actions, &mut pool)?;
    Ok((actions, sub))
}

/// Zero-allocation table enumeration reusing `actions` and a `Vec<u32>` card buffer pool.
#[allow(clippy::too_many_arguments)]
pub fn enumerate_into(
    game: &Game,
    mask: &ActionMask,
    phase: Phase,
    rng: &mut NpRng,
    max_actions: usize,
    v3: bool,
    actions: &mut Vec<TableEntry>,
    vec_pool: &mut Vec<Vec<u32>>,
) -> Result<bool, ObsError> {
    enumerate_into_with_tarot(game, mask, phase, rng, max_actions, v3, false, actions, vec_pool)
}

/// [`enumerate_into`] with optional `--tarot-steps` (arm T): targeting consumables emit one begin entry
/// `(t, Some(e), None)` iff a legal finish exists, instead of expanding flat card combinations.
#[allow(clippy::too_many_arguments)]
pub fn enumerate_into_with_tarot(
    game: &Game,
    mask: &ActionMask,
    phase: Phase,
    rng: &mut NpRng,
    max_actions: usize,
    v3: bool,
    tarot_steps: bool,
    actions: &mut Vec<TableEntry>,
    vec_pool: &mut Vec<Vec<u32>>,
) -> Result<bool, ObsError> {
    recycle_table(actions, vec_pool);
    let areas = &game.gs.areas;
    let n_hand = mask.card_mask.len();
    let n_jokers = areas.jokers().len();
    // py_idle_entries(phase, len(mask.card_mask), len(game.jokers))
    let hand_idle = phase == Phase::SelectingHand && n_hand > 1;
    let joker_idle = matches!(phase, Phase::SelectingHand | Phase::Shop) && n_jokers > 1;
    let mut legal_cards: Option<Vec<u32>> = None;
    let legal_of = |m: &ActionMask| -> Vec<u32> {
        m.card_mask.iter().enumerate().filter(|(_, b)| **b).map(|(i, _)| i as u32).collect()
    };

    for ti in 0..NUM_ACTION_TYPES {
        let t = ti as u8;
        if !v3 && SKIPPED.contains(&t) {
            continue;
        }
        if is_idle(t) {
            // Edit (b): the type mask is ignored.
            match t {
                SORT_RANK | SORT_SUIT if hand_idle => actions.push(TableEntry::new(t, None, None)),
                SWAP_H_L if hand_idle => actions.extend((1..n_hand).map(|i| TableEntry::new(t, Some(i as u32), None))),
                SWAP_H_R if hand_idle => {
                    actions.extend((0..n_hand - 1).map(|i| TableEntry::new(t, Some(i as u32), None)));
                }
                SWAP_J_L if joker_idle => {
                    actions.extend((1..n_jokers).map(|i| TableEntry::new(t, Some(i as u32), None)));
                }
                SWAP_J_R if joker_idle => {
                    actions.extend((0..n_jokers - 1).map(|i| TableEntry::new(t, Some(i as u32), None)));
                }
                _ => {}
            }
            continue;
        }
        if !mask.type_mask[ti] {
            continue;
        }
        if (t == 9 || t == 10) && phase == Phase::RoundEval {
            continue; // edit (e)
        }
        let at = ActionType::from_index(ti).expect("type index < NUM_ACTION_TYPES");

        if is_simple(t) {
            actions.push(TableEntry::new(t, None, None));
        } else if is_entity_only(t) {
            if let Some(em) = mask.entity_mask(at) {
                actions.extend(em.iter().enumerate().filter(|(_, b)| **b).map(|(i, _)| TableEntry::new(t, Some(i as u32), None)));
            }
        } else if is_card_only(t) {
            let legal = legal_cards.get_or_insert_with(|| legal_of(mask));
            push_card_actions(actions, vec_pool, t, None, legal, mask.min_card_select, mask.max_card_select, rng);
        } else if let Some(area) = targeted_area(t) {
            let Some(em) = mask.entity_mask(at) else { continue };
            let cards = areas.get(area);
            for e in em.iter().enumerate().filter(|(_, b)| **b).map(|(i, _)| i) {
                // game._g.consumable_target_info(area, e): ValueError ("no card") skips the entity.
                let Some(card) = cards.get(e) else { continue };
                let (min_cards, max_cards, needs) = consumable_target_info(card);
                if tarot_steps {
                    if needs {
                        if crate::tarot_steps::can_begin_target(game, card) {
                            actions.push(TableEntry::new(t, Some(e as u32), None));
                        }
                    } else {
                        actions.push(TableEntry::new(t, Some(e as u32), None));
                    }
                } else if needs && card.center.key() != AURA_KEY {
                    let legal = legal_cards.get_or_insert_with(|| legal_of(mask));
                    push_card_actions(actions, vec_pool, t, Some(e as u32), legal, min_cards, max_cards, rng);
                } else if card.center.key() == AURA_KEY {
                    // Edit (c): `_is_aura` (e < len(cards) holds: the card exists), then one entry per editionless
                    // hand card of the live hand view.
                    for (i, c) in areas.hand().iter().enumerate() {
                        if c.edition.is_none() {
                            actions.push(TableEntry::with_cards_slice(t, Some(e as u32), &[i as u32]));
                        }
                    }
                } else {
                    actions.push(TableEntry::new(t, Some(e as u32), None));
                }
            }
        }
    }

    if !v3 {
        if actions.len() > max_actions {
            let taken = std::mem::take(actions);
            *actions = subsample(taken, max_actions, rng);
        }
        return Ok(false);
    }
    if actions.len() <= max_actions {
        return Ok(false);
    }
    let keep = actions.iter().filter(|e| is_card_only(e.action_type)).count();
    let rest = actions.split_off(keep);
    actions.extend(subsample(rest, max_actions - keep, rng));
    Ok(true)
}

/// v3.1 `hand_refs` (`notes/decisions/v3/v31/build_plan.md` section 2, `hand_cap=32`): row i (`HAND_REF_ROWS_V31` x
/// `HAND_REF_WIDTH_V31`, row-major) is `[kind, c1..c5]` for table entry i, kind 1 PlayHand, 2 Discard, 0 anything else,
/// c the one-based hand positions of its cards in ascending order (0 = absent); all zero outside hand play. A card past
/// `HAND_ROWS_V31` (no visible row) is written as `HAND_REF_SENTINEL`, so the card count and order stay right, and the
/// overflow flag is set (`hand/ref_overflow`). A play/discard entry at index 436 or later is an error (the table rule
/// keeps them first).
/// Python twin: `public_view.hand_refs_v31`.
pub fn hand_refs_v31(table: &[TableEntry], phase: Phase) -> Result<(Vec<f32>, bool), ObsError> {
    let mut refs = vec![0.0f32; HAND_REF_ROWS_V31 * HAND_REF_WIDTH_V31];
    let mut overflow = false;
    if phase != Phase::SelectingHand {
        return Ok((refs, overflow));
    }
    for (i, e) in table.iter().enumerate().filter(|(_, e)| is_card_only(e.action_type)) {
        if i >= HAND_REF_ROWS_V31 {
            return Err(ObsError::State(format!("hand_refs: play/discard entry at index {i} (rows {HAND_REF_ROWS_V31})")));
        }
        let mut cards = e.cards.as_deref().map(|s| s.to_vec()).unwrap_or_default();
        cards.sort_unstable();
        let row = &mut refs[i * HAND_REF_WIDTH_V31..(i + 1) * HAND_REF_WIDTH_V31];
        row[0] = f32::from(e.action_type + 1);
        for (slot, &k) in row[1..].iter_mut().zip(&cards) {
            let visible = (k as usize) < HAND_ROWS_V31;
            overflow |= !visible;
            *slot = if visible { (k + 1) as f32 } else { HAND_REF_SENTINEL };
        }
    }
    Ok((refs, overflow))
}

/// shop05 crash guard version (`balatro_wrappers.BELL_GUARD_VERSION`).
pub const BELL_GUARD_VERSION: u32 = 1;
const USE_CONSUMABLE: u8 = 11;

/// `balatro_wrappers.consumable_max` for every consumable of `game`, in area order: how many highlighted cards it
/// accepts, `consumable_target_info`'s max capped at 5 (the engine's `min(max_highlighted, 5)`), Aura 1 (its
/// metadata says 0; the engine needs exactly one card, jd consumables.rs:241-249). Reads the cards only.
pub fn consumable_maxes(game: &Game) -> Vec<usize> {
    game.gs
        .areas
        .consumables()
        .iter()
        .map(|c| if c.center.key() == AURA_KEY { 1 } else { consumable_target_info(c).1.min(5) })
        .collect()
}

/// `RunWrapper.action_masks()` (mask_idle=True): the prefix mask of `table` (length `max_actions`), idle types
/// 15..20 cleared (restored if nothing is left), then with Cerulean Bell's `forced_card` (the current state's
/// `ActionMask::forced_card`, RunWrapper's `cache.forced_card` = `last_mask.forced_card`) every PlayHand/Discard
/// entry without it cleared, and the shop05 crash guard (`balatro_wrappers.bell_guard`): a card-targeted
/// UseConsumable entry without the forced card cleared when its distinct targets + 1 exceed that consumable's max
/// (`cons_max`, from `consumable_maxes`; only read when a card is forced). Untargeted entries are never touched.
pub fn wrapper_mask(table: &[TableEntry], forced_card: Option<usize>, max_actions: usize, cons_max: &[usize]) -> Vec<bool> {
    let base = crate::env::prefix_mask(table.len(), max_actions);
    let mut mask = base.clone();
    for (i, fa) in table.iter().enumerate().take(max_actions) {
        if is_idle(fa.action_type) {
            mask[i] = false;
        }
    }
    if !mask.iter().any(|&b| b) {
        mask = base;
    }
    if let Some(f) = forced_card {
        for (i, fa) in table.iter().enumerate().take(max_actions) {
            if is_card_only(fa.action_type) && !fa.cards.as_ref().is_some_and(|c| c.iter().any(|&x| x as usize == f)) {
                mask[i] = false;
            }
        }
        for (i, fa) in table.iter().enumerate().take(max_actions) {
            if !mask[i] || fa.action_type != USE_CONSUMABLE {
                continue;
            }
            let (Some(cards), Some(e)) = (fa.cards.as_ref(), fa.entity) else { continue };
            if cards.is_empty() || cards.iter().any(|&x| x as usize == f) {
                continue;
            }
            let mut distinct = cards.to_vec();
            distinct.sort_unstable();
            distinct.dedup();
            // `cons_max` holds every consumable of the live game, and table entities index it (enumerate reads the same
            // area); a missing entry would be a table/game mismatch, so it fails loudly, as the Python twin does.
            let max = cons_max[e as usize];
            if distinct.len() + 1 > max {
                mask[i] = false;
            }
        }
    }
    mask
}

/// v3 build plan 2.4, the visit cap (`RunWrapper._cap_mask`): in a shop visit that has used its cap, `mask` keeps only
/// the entries of the visit's exit (`obscompat::visit_exit`: NextRound in `shop`, SkipPack in `pack_opening`). Outside
/// those phases nothing changes. When no exit entry is legal (an Arcana or Spectral pack with no hand cannot be
/// skipped, jackdaw `can_skip_booster`) the cap cannot be honoured and `mask` stays as it was.
pub fn visit_cap_mask(mask: &mut [bool], table: &[TableEntry], phase: Phase) {
    let Some(exit) = crate::obscompat::visit_exit(phase) else { return };
    let is_exit = |i: usize| table.get(i).is_some_and(|e| e.action_type == exit);
    if (0..mask.len()).any(|i| mask[i] && is_exit(i)) {
        for (i, m) in mask.iter_mut().enumerate() {
            *m = *m && is_exit(i);
        }
    }
}

/// Zero-allocation `u8` (0/1) version of [`wrapper_mask`] writing directly into `dst` (length `max_actions`).
pub fn wrapper_mask_u8_into(
    table: &[TableEntry],
    forced_card: Option<usize>,
    max_actions: usize,
    cons_max: &[usize],
    dst: &mut [u8],
) {
    debug_assert_eq!(dst.len(), max_actions);
    let n = table.len().min(max_actions);
    let mut any_non_idle = false;
    for i in 0..n {
        let ok = u8::from(!is_idle(table[i].action_type));
        dst[i] = ok;
        any_non_idle |= ok != 0;
    }
    dst[n..max_actions].fill(0);
    if !any_non_idle && n > 0 {
        dst[..n].fill(1);
    }
    if let Some(f) = forced_card {
        for i in 0..n {
            let fa = &table[i];
            if is_card_only(fa.action_type) && !fa.cards.as_ref().is_some_and(|c| c.iter().any(|&x| x as usize == f)) {
                dst[i] = 0;
            }
        }
        for i in 0..n {
            if dst[i] == 0 {
                continue;
            }
            let fa = &table[i];
            if fa.action_type != USE_CONSUMABLE {
                continue;
            }
            let (Some(cards), Some(e)) = (fa.cards.as_ref(), fa.entity) else { continue };
            if cards.is_empty() || cards.iter().any(|&x| x as usize == f) {
                continue;
            }
            let mut distinct = cards.to_vec();
            distinct.sort_unstable();
            distinct.dedup();
            let max = cons_max[e as usize];
            if distinct.len() + 1 > max {
                dst[i] = 0;
            }
        }
    }
}

/// Zero-allocation `u8` (0/1) version of [`visit_cap_mask`].
pub fn visit_cap_mask_u8(mask: &mut [u8], table: &[TableEntry], phase: Phase) {
    let Some(exit) = crate::obscompat::visit_exit(phase) else { return };
    let n = table.len().min(mask.len());
    let has_exit = (0..n).any(|i| mask[i] != 0 && table[i].action_type == exit);
    if has_exit {
        for i in 0..n {
            if table[i].action_type != exit {
                mask[i] = 0;
            }
        }
        mask[n..].fill(0);
    }
}

/// shop08 swap rule (`scripts/shop_swap_rule.py` CONFIG; plan `notes/decisions/shop08_plan.md` 3.2): the agent may take
/// SwapJokersLeft (type 15) in phase `shop` at a table index below `SWAP_MAX_INDEX` (the shop head's rows). The per-visit
/// cap is applied by the Python layer that owns the counter (`shop_swap_rule.SwapLayer`); this is the stateless part.
pub const SWAP_RULE_VERSION: u32 = 1;
pub const SWAP_MAX_INDEX: usize = 32;

/// The flag-on agent mask before the per-visit cap (`shop_swap_rule.stateless_mask`): today's mask (`wrapper_mask`,
/// fallback and Bell filtering included), every type 15-20 entry cleared, then every type-15 entry set that is in the
/// prefix (base) mask, in phase `shop`, at an index below `SWAP_MAX_INDEX`. Fails closed (an error with diagnostics)
/// when today's idle fallback fired (only idle entries were legal) or when the result has no legal action: a forbidden
/// idle action is never restored.
pub fn swap_mask(table: &[TableEntry], forced_card: Option<usize>, max_actions: usize, cons_max: &[usize], phase: Phase)
    -> Result<Vec<bool>, String> {
    let base = crate::env::prefix_mask(table.len(), max_actions);
    let fallback = !table.iter().enumerate().take(max_actions).any(|(i, fa)| base[i] && !is_idle(fa.action_type));
    let diag = |why: &str| {
        let types: Vec<u8> = table.iter().map(|fa| fa.action_type).collect();
        format!("shop08 swap mask fails closed: {why} (phase {phase:?}, table types {types:?}, forced {forced_card:?})")
    };
    if fallback {
        return Err(diag("only idle entries are legal (flag-off fallback)"));
    }
    let mut mask = wrapper_mask(table, forced_card, max_actions, cons_max);
    for (i, fa) in table.iter().enumerate().take(max_actions) {
        if is_idle(fa.action_type) {
            mask[i] = false;
        }
    }
    if phase == Phase::Shop {
        for (i, fa) in table.iter().enumerate().take(max_actions.min(SWAP_MAX_INDEX)) {
            if fa.action_type == SWAP_J_L && base[i] {
                mask[i] = true;
            }
        }
    }
    if !mask.iter().any(|&b| b) {
        return Err(diag("no legal action"));
    }
    Ok(mask)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn swap_mask_rules() {
        let e = |t: u8, ent: Option<u32>| TableEntry::new(t, ent, None);
        // shop: NextRound, a Left at 1 and 2, a Right, nothing idle legal but Left
        let t = vec![e(6, None), e(15, Some(1)), e(15, Some(2)), e(16, Some(0)), e(16, Some(1))];
        assert_eq!(swap_mask(&t, None, 8, &[], Phase::Shop).unwrap(), vec![true, true, true, false, false, false, false, false]);
        // the same table outside the shop: no swap
        assert_eq!(swap_mask(&t, None, 8, &[], Phase::SelectingHand).unwrap(), vec![true, false, false, false, false, false, false, false]);
        // a Left past the head's rows stays masked
        let mut long: Vec<TableEntry> = (0..32).map(|_| e(8, Some(0))).collect();
        long.push(e(15, Some(1)));
        let m = swap_mask(&long, None, 640, &[], Phase::Shop).unwrap();
        assert!(!m[32] && m[31]);
        // ... and a Left at 31 is legal
        let mut edge: Vec<TableEntry> = (0..31).map(|_| e(8, Some(0))).collect();
        edge.push(e(15, Some(1)));
        assert!(swap_mask(&edge, None, 640, &[], Phase::Shop).unwrap()[31]);
        // idle-only table: today's fallback would fire -> fails closed, in the shop too (a Left is eligible there)
        let idle = vec![e(15, Some(1)), e(16, Some(0)), e(19, None)];
        assert!(swap_mask(&idle, None, 4, &[], Phase::Shop).is_err());
        assert!(swap_mask(&idle, None, 4, &[], Phase::SelectingHand).is_err());
        // an empty table: fails closed
        assert!(swap_mask(&[], None, 4, &[], Phase::Shop).is_err());
        // flag-off mask unchanged by the new function's existence
        assert_eq!(wrapper_mask(&t, None, 8, &[]), vec![true, false, false, false, false, false, false, false]);
    }

    fn combos(n: u32, first: usize, stop: usize) -> Vec<Vec<u32>> {
        let pool: Vec<u32> = (0..n).collect();
        let mut v = Vec::new();
        push_combos(&mut v, 0, None, &pool, first, stop);
        v.into_iter().map(|e| e.cards.unwrap().to_vec()).collect()
    }

    #[test]
    fn combos_match_itertools() {
        // C(8,1..5) = 8 + 28 + 56 + 70 + 56 = 218; C(9,1..5) = 381.
        assert_eq!(combos(8, 1, 6).len(), 218);
        assert_eq!(combos(9, 1, 6).len(), 381);
        assert_eq!(combos(4, 2, 3), vec![vec![0, 1], vec![0, 2], vec![0, 3], vec![1, 2], vec![1, 3], vec![2, 3]]);
        assert_eq!(combos(0, 0, 1), vec![Vec::<u32>::new()]);
        assert_eq!(combos(3, 0, 2), vec![vec![], vec![0], vec![1], vec![2]]);
        assert_eq!(combos(3, 3, 4), vec![vec![0, 1, 2]]);
        assert_eq!(combos(2, 3, 4), Vec::<Vec<u32>>::new());
        let c = combos(6, 3, 4);
        assert_eq!(c.first().unwrap(), &vec![0, 1, 2]);
        assert_eq!(c.last().unwrap(), &vec![3, 4, 5]);
        let mut s = c.clone();
        s.sort();
        assert_eq!(s, c, "lexicographic");
    }

    #[test]
    fn subsample_draws_only_over_budget() {
        let mut r = NpRng::default_rng(0);
        let st = r.state();
        let v: Vec<u32> = (0..218).collect();
        assert_eq!(subsample(v.clone(), 218, &mut r), v);
        assert_eq!(r.state(), st);
        let w: Vec<u32> = (0..381).collect();
        let mut r2 = NpRng::default_rng(0);
        let mut idx = r2.choice(381, 218);
        idx.sort_unstable();
        let s = subsample(w, 218, &mut r);
        assert_eq!(s, idx.iter().map(|&i| i as u32).collect::<Vec<_>>());
    }

    #[test]
    fn visit_cap_mask_keeps_only_the_exit() {
        let e = |t: u8| TableEntry::new(t, None, None);
        let t = vec![e(5), e(6), e(8), e(13), e(15)];
        let mut m = vec![true, true, true, true, false, false];
        visit_cap_mask(&mut m, &t, Phase::Shop);
        assert_eq!(m, vec![false, true, false, false, false, false]);
        let t = vec![e(14), e(14), e(7)];
        let mut m = vec![true, true, true];
        visit_cap_mask(&mut m, &t, Phase::PackOpening);
        assert_eq!(m, vec![false, false, true]);
        // other phases untouched; with no legal exit (a pack that cannot be skipped) the mask stays as it was
        let mut m = vec![true, true, false];
        visit_cap_mask(&mut m, &t, Phase::BlindSelect);
        assert_eq!(m, vec![true, true, false]);
        let mut m = vec![true, true, false];
        visit_cap_mask(&mut m, &t, Phase::PackOpening);
        assert_eq!(m, vec![true, true, false]);
    }

    #[test]
    fn wrapper_mask_rules() {
        let e = |t: u8, c: Option<Vec<u32>>| TableEntry::new(t, None, c);
        // idle-only table: restored
        let t = vec![e(19, None), e(20, None)];
        assert_eq!(wrapper_mask(&t, None, 4, &[]), vec![true, true, false, false]);
        // idle cleared, Bell filtering
        let t = vec![e(0, Some(vec![0])), e(0, Some(vec![1])), e(1, Some(vec![0, 1])), e(19, None), e(3, None)];
        assert_eq!(wrapper_mask(&t, Some(1), 6, &[]), vec![false, true, true, false, true, false]);
        // idle-only fallback then Bell (types 0/1 absent: nothing more cleared)
        let t = vec![e(17, None)];
        assert_eq!(wrapper_mask(&t, Some(0), 2, &[]), vec![true, false]);
        // shop05 crash guard, forced card 2; consumable 0 max 1 (Tower), 1 max 2 (Strength)
        let u = |e: u32, c: Option<Vec<u32>>| TableEntry::new(11, Some(e), c);
        let t = vec![u(0, Some(vec![1])), u(0, Some(vec![2])), u(1, Some(vec![1])), u(1, Some(vec![1, 3])),
                     u(1, Some(vec![1, 2])), u(2, None), e(3, None)];
        assert_eq!(wrapper_mask(&t, Some(2), 8, &[1, 2, 0]), vec![false, true, true, false, true, true, true, false]);
        // no forced card: nothing cleared, whatever the maxima
        assert_eq!(wrapper_mask(&t, None, 7, &[0, 0, 0]), vec![true; 7]);
    }
}
