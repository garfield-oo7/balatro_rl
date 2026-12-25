//! Two-step Tarot / Spectral targeting (`--tarot-steps`, arm T).
//!
//! Replaces flat combinatorial `(consumable, card_combo)` expansion for all 21 targeting consumables
//! (15 Tarots + 6 Spectrals) in both `PackOpening` (`PickPackCard`) and held `UseConsumable`
//! (`SelectingHand` / `PackOpening`) with a multi-step target-selection state machine:
//!
//! - Top-level (`PendingTarget::None`): each targeting consumable with a legal finish appears ONCE as
//!   `(UseConsumable=11 | PickPackCard=14, entity=Some(e), cards=None)`.
//! - Sub-step (`PendingTarget` active): table holds `Target(c)` (`action_type = TAROT_TARGET_TYPE = 17`,
//!   `entity = Some(c)`) for `c in 0..addr` (`addr = hand.len().min(SHOP_CARD_ROWS_V3)`), plus `Done`
//!   (`action_type = TAROT_DONE_TYPE = 18`, `entity = None`) at index `addr` when `can_done()` holds.
//! - Picking a card that reaches `max_targets` or picking `Done` commits immediately to the engine.
//! - Death (`min = 2, max = 2`): pick 1 is `dst` (card to change), pick 2 is `src` (card to copy).
//!   When `src < dst`, `BaseEnv::step_death_ordered` temporarily moves `dst` left to `src` (preserving
//!   Cerulean Bell's first-forced-card invariant even under duplicate forced cards), executes Death,
//!   and restores hand order afterwards whenever the hand remains live.
//! - Cerulean Bell: the first forced card in hand is always included in the engine's highlight and
//!   counted toward `[min_targets, max_targets]`. Aura is offered only if the forced card has no edition.
//!   Death allows the forced card as either pick 1 or pick 2 (requiring it on pick 2 if pick 1 != forced).

use jackdaw_core::area::AreaId;
use jackdaw_core::card::Card;
use jackdaw_core::game::Game;
use jackdaw_env::action::consumable_target_info;

use crate::types::{
    ObsError, SHOP_CARD_ROWS_V3, TAROT_DONE_TYPE, TAROT_PENDING_DIM, TAROT_TARGET_TYPE, TableEntry,
};

pub const USE_CONSUMABLE_TYPE: u8 = 11;
pub const PICK_PACK_CARD_TYPE: u8 = 14;
pub const AURA_KEY: &str = "c_aura";
pub const DEATH_KEY: &str = "c_death";

/// Where a pending targeted consumable comes from.
#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub enum TargetSource {
    /// Held consumable tray (`ActionType::UseConsumable = 11`, `AreaId::Consumables`).
    Held(usize),
    /// Open booster pack (`ActionType::PickPackCard = 14`, `AreaId::PackCards`).
    Pack(usize),
}

impl TargetSource {
    #[inline]
    pub fn action_type(self) -> u8 {
        match self {
            TargetSource::Held(_) => USE_CONSUMABLE_TYPE,
            TargetSource::Pack(_) => PICK_PACK_CARD_TYPE,
        }
    }

    #[inline]
    pub fn area(self) -> AreaId {
        match self {
            TargetSource::Held(_) => AreaId::Consumables,
            TargetSource::Pack(_) => AreaId::PackCards,
        }
    }

    #[inline]
    pub fn entity(self) -> usize {
        match self {
            TargetSource::Held(e) | TargetSource::Pack(e) => e,
        }
    }
}

/// Active multi-step targeting state.
#[derive(Clone, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub struct PendingTarget {
    pub source: TargetSource,
    /// Hand positions picked so far, in pick order (for Death: `[dst]`).
    pub picked: Vec<usize>,
    pub min_targets: usize,
    pub max_targets: usize,
    pub is_aura: bool,
    pub is_death: bool,
}

/// Result of stepping an action index `a` while `PendingTarget` is active.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum TargetStepOutcome {
    /// Non-committing target selection: update `picked` and continue sub-steps.
    Continue(Vec<usize>),
    /// Committing step: execute `entry` on the engine. `death_pair` is `Some((dst, src))` for Death.
    Commit {
        entry: TableEntry,
        is_death: bool,
        death_pair: Option<(usize, usize)>,
    },
}

/// Carried per-episode tarot-steps state inside `WrapperState` (only present when `tarot_steps` is on).
#[derive(Clone, Debug, Default, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub struct TarotState {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub pending: Option<PendingTarget>,
    /// Episode diagnostic counters.
    pub ep_uses: i64,
    pub ep_pack_uses: i64,
    pub ep_held_uses: i64,
    pub ep_death_uses: i64,
    pub ep_death_reorders: i64,
    pub ep_target_steps: i64,
}

/// First forced card in hand order (matching `jackdaw_core::action::consumable_highlight`).
#[inline]
pub fn forced_card_index(game: &Game) -> Option<usize> {
    game.gs.areas.hand().iter().position(|c| c.ability.forced_selection)
}

/// Addressable hand card count (bounded by `shop_cards` rows = 32).
#[inline]
pub fn addressable_hand(game: &Game) -> usize {
    game.gs.areas.hand().len().min(SHOP_CARD_ROWS_V3)
}

/// True iff `card` is a targeting consumable (`consumable_target_info(card).2`, covering 15 Tarots + 6 Spectrals).
#[inline]
pub fn is_targeting_consumable(card: &Card) -> bool {
    consumable_target_info(card).2
}

/// True iff beginning a two-step target selection on `card` has at least one legal completion within `0..addr`.
pub fn can_begin_target(game: &Game, card: &Card) -> bool {
    let (min_raw, max_raw, needs) = consumable_target_info(card);
    if !needs {
        return false;
    }
    let max_t = max_raw.min(5);
    let min_t = min_raw.max(1);
    if min_t > max_t {
        return false;
    }
    let hand = game.gs.areas.hand();
    let addr = hand.len().min(SHOP_CARD_ROWS_V3);
    if addr < min_t {
        return false;
    }
    let key = card.center.key();
    let forced = forced_card_index(game);
    if let Some(fi) = forced
        && fi >= addr
    {
        return false;
    }
    if key == AURA_KEY {
        return match forced {
            Some(fi) => hand[fi].edition.is_none(),
            None => hand.iter().take(addr).any(|c| c.edition.is_none()),
        };
    }
    if key == DEATH_KEY {
        return addr >= 2;
    }
    true
}

/// If `entry` is a top-level begin entry for a targeting consumable, construct its initial `PendingTarget`.
pub fn begin_pending_for_entry(game: &Game, entry: &TableEntry) -> Option<PendingTarget> {
    if entry.cards.is_some() {
        return None;
    }
    let e = entry.entity? as usize;
    let source = match entry.action_type {
        USE_CONSUMABLE_TYPE => TargetSource::Held(e),
        PICK_PACK_CARD_TYPE => TargetSource::Pack(e),
        _ => return None,
    };
    let card = game.gs.areas.get(source.area()).get(e)?;
    if !can_begin_target(game, card) {
        return None;
    }
    let (min_raw, max_raw, _) = consumable_target_info(card);
    let key = card.center.key();
    Some(PendingTarget {
        source,
        picked: Vec::with_capacity(3),
        min_targets: min_raw.max(1),
        max_targets: max_raw.min(5),
        is_aura: key == AURA_KEY,
        is_death: key == DEATH_KEY,
    })
}

impl PendingTarget {
    #[inline]
    pub fn action_type(&self) -> u8 {
        self.source.action_type()
    }

    #[inline]
    pub fn entity(&self) -> usize {
        self.source.entity()
    }

    /// True iff `Done` is currently legal (commits `self.picked` without selecting another card).
    #[inline]
    pub fn can_done(&self) -> bool {
        !self.is_death && !self.picked.is_empty() && self.picked.len() >= self.min_targets && self.picked.len() < self.max_targets
    }

    /// Action index of `Done` in the sub-step table when `can_done()` is true.
    #[inline]
    pub fn done_index(&self, game: &Game) -> usize {
        addressable_hand(game)
    }

    /// True iff `Target(c)` is legal in the current state.
    pub fn is_legal_target(&self, game: &Game, c: usize) -> bool {
        let hand = game.gs.areas.hand();
        let addr = hand.len().min(SHOP_CARD_ROWS_V3);
        if c >= addr || self.picked.contains(&c) {
            return false;
        }
        let forced = forced_card_index(game);
        if let Some(fi) = forced
            && fi >= addr
        {
            return false;
        }
        if self.is_aura {
            if hand[c].edition.is_some() {
                return false;
            }
            return forced.is_none_or(|fi| fi == c);
        }
        if self.is_death {
            if addr < 2 {
                return false;
            }
            if self.picked.is_empty() {
                return true;
            }
            let dst = self.picked[0];
            if let Some(fi) = forced
                && dst != fi
            {
                return c == fi;
            }
            return c != dst;
        }
        if let Some(fi) = forced
            && self.max_targets == 1
        {
            return c == fi;
        }
        true
    }

    /// The exact card list that picking `Target(c)` would result in (including Cerulean Bell's forced card
    /// for non-Death consumables so `shop_refs` displays every card that will actually be affected).
    pub fn preview_cards_for_target(&self, game: &Game, c: usize) -> Vec<usize> {
        let mut out = self.picked.clone();
        if !self.is_death
            && !self.is_aura
            && out.is_empty()
            && let Some(fi) = forced_card_index(game)
            && fi != c
        {
            out.push(fi);
        }
        out.push(c);
        out
    }

    /// Populate `table` for a `PendingTarget` sub-step (`Target(0..addr)` + optional `Done` at `addr`).
    pub fn fill_substep_table(&self, game: &Game, table: &mut Vec<TableEntry>) {
        table.clear();
        let addr = addressable_hand(game);
        for c in 0..addr {
            table.push(TableEntry::new(TAROT_TARGET_TYPE, Some(c as u32), None));
        }
        if self.can_done() {
            table.push(TableEntry::new(TAROT_DONE_TYPE, None, None));
        }
    }

    /// Write the sub-step action mask into `dst`. Returns `true` iff at least one action is legal.
    pub fn fill_substep_mask_u8(&self, game: &Game, dst: &mut [u8]) -> bool {
        dst.fill(0);
        let addr = addressable_hand(game).min(dst.len());
        let mut any = false;
        for c in 0..addr {
            if self.is_legal_target(game, c) {
                dst[c] = 1;
                any = true;
            }
        }
        if self.can_done() && addr < dst.len() {
            dst[addr] = 1;
            any = true;
        }
        any
    }

    /// Validate and evaluate choosing action index `a` on this `PendingTarget` sub-step.
    pub fn preview_action(&self, game: &Game, a: usize) -> Result<TargetStepOutcome, ObsError> {
        let addr = addressable_hand(game);
        if self.can_done() && a == addr {
            let cards: Vec<u32> = self.picked.iter().map(|&i| i as u32).collect();
            return Ok(TargetStepOutcome::Commit {
                entry: TableEntry::new(self.action_type(), Some(self.entity() as u32), Some(cards)),
                is_death: false,
                death_pair: None,
            });
        }
        if !self.is_legal_target(game, a) {
            return Err(ObsError::Illegal(format!("tarot_steps: target action {a} is illegal")));
        }
        let next = self.preview_cards_for_target(game, a);
        if next.len() >= self.max_targets {
            let death_pair = if self.is_death {
                if next.len() != 2 {
                    return Err(ObsError::State(format!("tarot_steps: Death expected 2 targets, got {:?}", next)));
                }
                Some((next[0], next[1]))
            } else {
                None
            };
            let cards: Vec<u32> = next.iter().map(|&i| i as u32).collect();
            Ok(TargetStepOutcome::Commit {
                entry: TableEntry::new(self.action_type(), Some(self.entity() as u32), Some(cards)),
                is_death: self.is_death,
                death_pair,
            })
        } else {
            Ok(TargetStepOutcome::Continue(next))
        }
    }
}

impl TarotState {
    pub fn new_episode(&mut self) {
        self.pending = None;
        self.ep_uses = 0;
        self.ep_pack_uses = 0;
        self.ep_held_uses = 0;
        self.ep_death_uses = 0;
        self.ep_death_reorders = 0;
        self.ep_target_steps = 0;
    }

    #[inline]
    pub fn is_pending(&self) -> bool {
        self.pending.is_some()
    }

    /// Fill the 8-float `tarot_pending` observation key.
    pub fn fill_obs(&self, out: &mut [f32; TAROT_PENDING_DIM]) {
        out.fill(0.0);
        if let Some(pt) = &self.pending {
            out[0] = 1.0;
            out[1] = (pt.picked.len() as f32 / 3.0).min(1.0);
            out[2] = (pt.min_targets as f32 / 3.0).min(1.0);
            out[3] = (pt.max_targets as f32 / 3.0).min(1.0);
            out[4] = if pt.is_death { 1.0 } else { 0.0 };
            out[5] = if pt.is_aura { 1.0 } else { 0.0 };
            out[6] = if matches!(pt.source, TargetSource::Pack(_)) { 1.0 } else { 0.0 };
            out[7] = if pt.can_done() { 1.0 } else { 0.0 };
        }
    }
}
