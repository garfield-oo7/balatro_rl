//! Network-learned hand card reordering (`--hand-moves`, `MoveCard`).
//!
//! Three-step pending-move state machine mirroring `joker_moves.rs` with zero scripted play:
//! - Top-level (`PendingHandMove::None`) in `SelectingHand` or `PackOpening` (whenever `hand.len() >= 2`):
//!   appends one `Move Card` entry (`action_type = HMOVE_BEGIN_TYPE = 17`, `entity = None`) whenever
//!   `moves_used < cap`, not visit-capped, and at least one `(from, to)` move passes Rule (d).
//! - `PendingHandMove::PickFrom`: table has `n = hand.len().min(32)` entries
//!   (`action_type = HMOVE_FROM_TYPE = 17`, `entity = Some(p)`); mask marks each slot `p` with >= 1 legal `to`.
//! - `PendingHandMove::PickTo { from }`: table has `n` entries (`action_type = HMOVE_TO_TYPE = 18`,
//!   `entity = Some(s)`); mask marks each slot `s != from` passing Rule (d). Stepping `To(s)` executes
//!   `|s - from|` adjacent `SwapHandLeft`/`SwapHandRight` swaps through `Game::step` in one agent step.
//!
//! Rule (d) loop guard (owner locked 16-17 Dec 2026):
//! - Maintains the active decision's order path stack (`path`, internal `sort_id` sequences never exposed in obs)
//!   and `blocked` set.
//! - Stepping back to `path[len - 2]` is allowed as an undo, popping the abandoned order onto `blocked`.
//! - Moving to any other order in `path` or `blocked` is masked.
//! - Move cap: `max(4, n_hand + 2)` per decision (`10` for an 8-card hand). Resets only on committing game actions.

use jackdaw_core::game::Game;
use jackdaw_core::state::Phase;

use crate::types::{
    HAND_MOVE_SLOTS, HAND_PENDING_DIM, HMOVE_BEGIN_TYPE, HMOVE_FROM_TYPE, HMOVE_REF_ROWS, HMOVE_REF_WIDTH,
    HMOVE_SLOT_SENTINEL, HMOVE_TO_TYPE, TableEntry,
};

/// Sub-step state for `--hand-moves`.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub enum PendingHandMove {
    #[default]
    None,
    PickFrom,
    PickTo { from: usize },
}

/// Carried per-decision and per-episode hand-move state inside `WrapperState` (only present when `hand_moves` is on).
#[derive(Clone, Debug, Default, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct HandMoveState {
    pub pending: PendingHandMove,
    /// Active decision's Rule (d) path stack of hand `sort_id` orders (`path.last()` is the current order).
    pub path: Vec<Vec<u32>>,
    /// Orders abandoned by an undo in this decision (blocked for the rest of the decision).
    pub blocked: Vec<Vec<u32>>,
    /// Completed hand moves in this decision (resets on every committing game action, never on joker moves).
    pub moves_used: u16,
    /// Slot positions of the last completed move in this decision (never `sort_id`).
    pub last_from: Option<u8>,
    pub last_to: Option<u8>,
    /// Memory floats: best scored-menu ratio before the last move and max seen across orders in this decision.
    pub best_before_last: f32,
    pub best_seen: f32,
    /// Scored-menu best ratio at decision start before any hand move (`< 0.0` until first observation).
    #[serde(default)]
    pub decision_initial_best: f32,
    /// Episode diagnostic counters.
    pub ep_moves: i64,
    pub ep_undos: i64,
    pub ep_cap_hits: i64,
    #[serde(default)]
    pub ep_plays_after_move: i64,
    #[serde(default)]
    pub ep_play_order_changed: i64,
    #[serde(default)]
    pub ep_held_order_changed: i64,
    #[serde(default)]
    pub ep_score_improved_plays: i64,
}

/// Phases where `Move Card` is offered: `SelectingHand` and `PackOpening` (Arcana/Spectral dealt hands).
#[inline]
pub fn in_hand_move_phase(phase: Phase) -> bool {
    matches!(phase, Phase::SelectingHand | Phase::PackOpening)
}

/// Per-decision hand move cap (owner, 16 Dec 2026): `max(4, n_hand + 2)` (`10` for an 8-card hand).
#[inline]
pub fn hand_move_cap(n_hand: usize) -> u16 {
    (n_hand.saturating_add(2).max(4)).min(usize::from(u16::MAX)) as u16
}

/// Current live hand order as internal `sort_id`s (never exposed in observations).
pub fn live_hand_order(game: &Game) -> Vec<u32> {
    game.gs.areas.hand().iter().map(|c| c.sort_id).collect()
}

/// Order produced by removing element at `from` and inserting it at `to` (identical to `|to - from|` neighbour swaps).
pub fn apply_move_order(order: &[u32], from: usize, to: usize) -> Vec<u32> {
    let mut out = order.to_vec();
    let item = out.remove(from);
    out.insert(to, item);
    out
}

/// True iff `entry` is the top-level `Move Card` begin entry (`action_type == 17 && entity.is_none() && cards.is_none()`).
#[inline]
pub fn is_hmove_begin_entry(entry: &TableEntry) -> bool {
    entry.action_type == HMOVE_BEGIN_TYPE && entry.entity.is_none() && entry.cards.is_none()
}

/// Construct the top-level `Move Card` begin table entry.
#[inline]
pub fn hmove_begin_entry() -> TableEntry {
    TableEntry::new(HMOVE_BEGIN_TYPE, None, None)
}

impl HandMoveState {
    pub fn new_episode(&mut self, game: &Game) {
        self.ep_moves = 0;
        self.ep_undos = 0;
        self.ep_cap_hits = 0;
        self.ep_plays_after_move = 0;
        self.ep_play_order_changed = 0;
        self.ep_held_order_changed = 0;
        self.ep_score_improved_plays = 0;
        self.reset_decision(game);
    }

    pub fn reset_decision(&mut self, game: &Game) {
        self.pending = PendingHandMove::None;
        self.path.clear();
        self.path.push(live_hand_order(game));
        self.blocked.clear();
        self.moves_used = 0;
        self.last_from = None;
        self.last_to = None;
        self.best_before_last = 0.0;
        self.best_seen = 0.0;
        self.decision_initial_best = -1.0;
    }

    /// Ensure `path` is aligned with `game`'s live hand order (e.g., after `inject_snapshot` in tests).
    pub fn sync_with_game(&mut self, game: &Game) {
        let cur = live_hand_order(game);
        if self.path.last().map(Vec::as_slice) != Some(cur.as_slice()) {
            self.reset_decision(game);
        }
    }

    /// Update `best_seen` (and `decision_initial_best` before any move) with the current decision's best menu ratio.
    #[inline]
    pub fn observe_menu_best(&mut self, cur_best: f32) {
        let v = if cur_best.is_finite() && cur_best > 0.0 { cur_best } else { 0.0 };
        if self.moves_used == 0 && self.decision_initial_best < 0.0 {
            self.decision_initial_best = v;
        }
        if v > self.best_seen {
            self.best_seen = v;
        }
    }

    /// Rule (d) check on candidate `next` order: returns `(allowed, is_undo)`.
    pub fn rule_d_allows(&self, next: &[u32]) -> (bool, bool) {
        if self.blocked.iter().any(|b| b.as_slice() == next) {
            return (false, false);
        }
        if self.path.len() >= 2 && self.path[self.path.len() - 2].as_slice() == next {
            return (true, true);
        }
        if self.path.iter().any(|p| p.as_slice() == next) {
            return (false, false);
        }
        (true, false)
    }

    /// Check if moving `from -> to` is legal under phase, addressable range, move cap, and Rule (d).
    /// Returns `Some(is_undo)` when legal, `None` otherwise.
    pub fn check_move(&self, game: &Game, from: usize, to: usize) -> Option<bool> {
        let n = game.gs.areas.hand().len();
        if !in_hand_move_phase(game.gs.phase) || n < 2 || self.moves_used >= hand_move_cap(n) {
            return None;
        }
        let lim = n.min(HAND_MOVE_SLOTS);
        if from == to || from >= lim || to >= lim {
            return None;
        }
        let cur = self.path.last()?;
        if cur.len() != n {
            return None;
        }
        let next = apply_move_order(cur, from, to);
        let (ok, is_undo) = self.rule_d_allows(&next);
        ok.then_some(is_undo)
    }

    /// All legal `(to, is_undo)` targets for `from` in the current state.
    pub fn legal_to_slots(&self, game: &Game, from: usize) -> Vec<(usize, bool)> {
        let n_full = game.gs.areas.hand().len();
        let n = n_full.min(HAND_MOVE_SLOTS);
        let mut out = Vec::new();
        if !in_hand_move_phase(game.gs.phase) || n < 2 || self.moves_used >= hand_move_cap(n_full) {
            return out;
        }
        for to in 0..n {
            if let Some(is_undo) = self.check_move(game, from, to) {
                out.push((to, is_undo));
            }
        }
        out
    }

    /// True iff `from` has at least one legal `to` target.
    pub fn has_legal_to(&self, game: &Game, from: usize) -> bool {
        let n_full = game.gs.areas.hand().len();
        let n = n_full.min(HAND_MOVE_SLOTS);
        if !in_hand_move_phase(game.gs.phase) || n < 2 || self.moves_used >= hand_move_cap(n_full) {
            return false;
        }
        (0..n).any(|to| self.check_move(game, from, to).is_some())
    }

    /// All legal `from` slots in the current state.
    pub fn legal_from_slots(&self, game: &Game) -> Vec<usize> {
        let n_full = game.gs.areas.hand().len();
        let n = n_full.min(HAND_MOVE_SLOTS);
        if !in_hand_move_phase(game.gs.phase) || n < 2 || self.moves_used >= hand_move_cap(n_full) {
            return Vec::new();
        }
        (0..n).filter(|&from| self.has_legal_to(game, from)).collect()
    }

    /// True iff top-level `Move Card` may be offered.
    pub fn can_begin(&self, game: &Game, visit_capped: bool) -> bool {
        if self.pending != PendingHandMove::None || visit_capped || !in_hand_move_phase(game.gs.phase) {
            return false;
        }
        let n = game.gs.areas.hand().len();
        if n < 2 || self.moves_used >= hand_move_cap(n) {
            return false;
        }
        let lim = n.min(HAND_MOVE_SLOTS);
        (0..lim).any(|from| self.has_legal_to(game, from))
    }

    /// Populate `table` for a pending sub-step (`PickFrom` or `PickTo`).
    pub fn fill_substep_table(&self, game: &Game, table: &mut Vec<TableEntry>) {
        table.clear();
        let n = game.gs.areas.hand().len().min(HAND_MOVE_SLOTS);
        match self.pending {
            PendingHandMove::None => {}
            PendingHandMove::PickFrom => {
                for p in 0..n {
                    table.push(TableEntry::new(HMOVE_FROM_TYPE, Some(p as u32), None));
                }
            }
            PendingHandMove::PickTo { .. } => {
                for s in 0..n {
                    table.push(TableEntry::new(HMOVE_TO_TYPE, Some(s as u32), None));
                }
            }
        }
    }

    /// Write the sub-step action mask into `dst` (length `max_actions`). Returns `true` iff at least one legal action exists.
    pub fn fill_substep_mask_u8(&self, game: &Game, dst: &mut [u8]) -> bool {
        dst.fill(0);
        let n = game.gs.areas.hand().len().min(HAND_MOVE_SLOTS).min(dst.len());
        let mut any = false;
        match self.pending {
            PendingHandMove::None => false,
            PendingHandMove::PickFrom => {
                for p in 0..n {
                    if self.has_legal_to(game, p) {
                        dst[p] = 1;
                        any = true;
                    }
                }
                any
            }
            PendingHandMove::PickTo { from } => {
                for s in 0..n {
                    if self.check_move(game, from, s).is_some() {
                        dst[s] = 1;
                        any = true;
                    }
                }
                any
            }
        }
    }

    /// Commit a validated `(from, to)` move into the Rule (d) path/blocked state and counters.
    /// Returns `is_undo`.
    pub fn record_commit(&mut self, game: &Game, from: usize, to: usize, cur_best_before: f32) -> bool {
        let new_order = live_hand_order(game);
        let is_undo = self.path.len() >= 2 && self.path[self.path.len() - 2] == new_order;
        if is_undo {
            if let Some(abandoned) = self.path.pop() {
                self.blocked.push(abandoned);
            }
            self.ep_undos += 1;
        } else {
            self.path.push(new_order);
        }
        let cap = hand_move_cap(game.gs.areas.hand().len());
        let was_below = self.moves_used < cap;
        self.moves_used = self.moves_used.saturating_add(1);
        if was_below && self.moves_used >= cap {
            self.ep_cap_hits += 1;
        }
        self.ep_moves += 1;
        self.last_from = Some(from as u8);
        self.last_to = Some(to as u8);
        self.best_before_last = if cur_best_before.is_finite() && cur_best_before > 0.0 { cur_best_before } else { 0.0 };
        self.pending = PendingHandMove::None;
        is_undo
    }

    /// Read-only play telemetry called right before a committing `PlayHand` executes in `SelectingHand`:
    /// counts plays after >= 1 hand move, played-card relative order changes, held-card relative order changes,
    /// and scored-menu improvements over the decision's starting hand order.
    pub fn record_play_hand_telemetry(&mut self, game: &Game, cards: &[u32], cur_best: f32) {
        if self.moves_used == 0 || game.gs.phase != Phase::SelectingHand {
            return;
        }
        self.ep_plays_after_move += 1;
        if self.decision_initial_best >= 0.0 && cur_best.is_finite() && cur_best > self.decision_initial_best + 1e-6 {
            self.ep_score_improved_plays += 1;
        }
        let Some(init) = self.path.first() else { return };
        let hand = game.gs.areas.hand();
        let mut played: Vec<usize> = cards.iter().map(|&c| c as usize).filter(|&i| i < hand.len()).collect();
        played.sort_unstable();
        played.dedup();
        let played_ids: Vec<u32> = played.iter().map(|&i| hand[i].sort_id).collect();
        let init_played: Vec<u32> = init.iter().copied().filter(|id| played_ids.contains(id)).collect();
        if played_ids != init_played {
            self.ep_play_order_changed += 1;
        }
        let held_ids: Vec<u32> = hand
            .iter()
            .enumerate()
            .filter(|(i, _)| !played.contains(i))
            .map(|(_, c)| c.sort_id)
            .collect();
        let init_held: Vec<u32> = init.iter().copied().filter(|id| held_ids.contains(id)).collect();
        if held_ids != init_held {
            self.ep_held_order_changed += 1;
        }
    }

    /// Fill `hand_pending` (16 floats) and `hmove_refs` (`32 x 5` floats). Returns `true` on slot overflow (`> 32`).
    pub fn fill_obs(
        &self,
        game: &Game,
        table: &[TableEntry],
        visit_capped: bool,
        cur_best: f32,
        pending_out: &mut [f32; HAND_PENDING_DIM],
        refs_out: &mut [f32],
    ) -> bool {
        pending_out.fill(0.0);
        refs_out.fill(0.0);
        let n_hand = game.gs.areas.hand().len();
        let cap = hand_move_cap(n_hand).max(1);
        let cur_b = if cur_best.is_finite() && cur_best > 0.0 { cur_best } else { 0.0 };
        match self.pending {
            PendingHandMove::None => pending_out[0] = 1.0,
            PendingHandMove::PickFrom => pending_out[1] = 1.0,
            PendingHandMove::PickTo { from } => {
                pending_out[2] = 1.0;
                pending_out[11] = ((from + 1).min(HAND_MOVE_SLOTS + 1) as f32) / 32.0;
            }
        }
        pending_out[3] = (f32::from(self.moves_used) / f32::from(cap)).min(1.0);
        pending_out[4] = (f32::from(cap.saturating_sub(self.moves_used)) / 16.0).min(1.0);
        pending_out[5] = ((self.path.len().saturating_sub(1)) as f32 / 16.0).min(1.0);
        pending_out[6] = if self.path.len() >= 2 { 1.0 } else { 0.0 };
        pending_out[7] = (self.blocked.len() as f32 / 16.0).min(1.0);
        if let (Some(lf), Some(lt)) = (self.last_from, self.last_to) {
            pending_out[8] = 1.0;
            pending_out[9] = ((usize::from(lf) + 1).min(HAND_MOVE_SLOTS + 1) as f32) / 32.0;
            pending_out[10] = ((usize::from(lt) + 1).min(HAND_MOVE_SLOTS + 1) as f32) / 32.0;
        }
        pending_out[12] = self.best_before_last;
        pending_out[13] = self.best_seen;
        if game.gs.phase == Phase::SelectingHand {
            if self.last_from.is_some() {
                pending_out[14] = (cur_b - self.best_before_last).clamp(-3.0, 3.0);
            }
            if self.best_seen > 0.0 || cur_b > 0.0 {
                pending_out[15] = (cur_b - self.best_seen).clamp(-3.0, 0.0);
            }
        }

        let mut overflow = n_hand > HAND_MOVE_SLOTS;
        let encode_slot = |slot: usize, ov: &mut bool| -> f32 {
            if slot < HAND_MOVE_SLOTS {
                (slot + 1) as f32
            } else {
                *ov = true;
                HMOVE_SLOT_SENTINEL
            }
        };

        match self.pending {
            PendingHandMove::None => {
                if !visit_capped
                    && let Some(idx) = table.iter().position(is_hmove_begin_entry)
                {
                    refs_out[0] = 1.0;
                    refs_out[1] = idx as f32;
                }
            }
            PendingHandMove::PickFrom => {
                let mut r = 0usize;
                for p in self.legal_from_slots(game) {
                    if r >= HMOVE_REF_ROWS {
                        overflow = true;
                        break;
                    }
                    let row = &mut refs_out[r * HMOVE_REF_WIDTH..(r + 1) * HMOVE_REF_WIDTH];
                    row[0] = 2.0;
                    row[1] = p as f32;
                    row[2] = encode_slot(p, &mut overflow);
                    r += 1;
                }
            }
            PendingHandMove::PickTo { from } => {
                let from_code = encode_slot(from, &mut overflow);
                let mut r = 0usize;
                for (s, is_undo) in self.legal_to_slots(game, from) {
                    if r >= HMOVE_REF_ROWS {
                        overflow = true;
                        break;
                    }
                    let row = &mut refs_out[r * HMOVE_REF_WIDTH..(r + 1) * HMOVE_REF_WIDTH];
                    row[0] = 3.0;
                    row[1] = s as f32;
                    row[2] = from_code;
                    row[3] = encode_slot(s, &mut overflow);
                    row[4] = if is_undo { 1.0 } else { 0.0 };
                    r += 1;
                }
            }
        }
        overflow
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rule_d_two_cards_undo_and_exhaust() {
        let mut st = HandMoveState::default();
        st.path.push(vec![101, 202]);
        assert_eq!(st.rule_d_allows(&[202, 101]), (true, false));
        st.path.push(vec![202, 101]);
        assert_eq!(st.rule_d_allows(&[101, 202]), (true, true));
        let abandoned = st.path.pop().unwrap();
        st.blocked.push(abandoned);
        assert_eq!(st.rule_d_allows(&[202, 101]), (false, false));
    }

    #[test]
    fn hand_move_cap_matches_cards_plus_two() {
        assert_eq!(hand_move_cap(2), 4);
        assert_eq!(hand_move_cap(5), 7);
        assert_eq!(hand_move_cap(8), 10);
        assert_eq!(hand_move_cap(14), 16);
    }

    #[test]
    fn apply_move_order_matches_neighbor_swaps() {
        let base = vec![10, 20, 30, 40, 50];
        assert_eq!(apply_move_order(&base, 0, 3), vec![20, 30, 40, 10, 50]);
        assert_eq!(apply_move_order(&base, 4, 1), vec![10, 50, 20, 30, 40]);
    }
}
