//! Network-learned joker reordering (`--joker-moves`, arm J).
//!
//! Three-step pending-move state machine with zero scripted play:
//! - Top-level (`PendingMove::None`) in `SelectingHand`, `Shop`, or `BlindSelect`: appends one `Move Joker` entry
//!   (`action_type = MOVE_BEGIN_TYPE`, `entity = None`) whenever >= 2 movable jokers are held, `moves_used < cap`,
//!   not visit-capped, and at least one `(from, to)` move passes pinned-joker legality and Rule (d).
//! - `PendingMove::PickFrom`: table has `n_jokers` entries (`action_type = MOVE_FROM_TYPE`, `entity = Some(p)`);
//!   mask marks each slot `p` that has at least one legal `to`.
//! - `PendingMove::PickTo { from }`: table has `n_jokers` entries (`action_type = MOVE_TO_TYPE`, `entity = Some(s)`);
//!   mask marks each slot `s != from` that passes pinned-joker legality and Rule (d). Stepping `To(s)` executes
//!   `|s - from|` adjacent `SwapJokersLeft/Right` swaps through `Game::step` in one agent step.
//!
//! Rule (d) (owner locked 16-17 Dec 2026):
//! - Maintains the active decision's order path stack (`path`, internal `sort_id` sequences never exposed in obs)
//!   and `blocked` set.
//! - Stepping back to the immediate previous order (`path[len - 2]`) is allowed (an undo), popping the current order
//!   onto `blocked` so an undone order cannot be redone in the same decision.
//! - Moving to any other already-visited order (in `path` or `blocked`) is masked.
//! - Move cap: `max(10, 2 * n_jokers)` per decision. Resets on every committing game action.

use jackdaw_core::game::Game;
use jackdaw_core::state::Phase;

use crate::types::{
    MOVE_BEGIN_TYPE, MOVE_FROM_TYPE, MOVE_JOKER_ROWS, MOVE_REF_ROWS, MOVE_REF_WIDTH, MOVE_SLOT_SENTINEL,
    MOVE_TO_TYPE, PENDING_DIM, TableEntry,
};

/// Sub-step state for `--joker-moves`.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub enum PendingMove {
    #[default]
    None,
    PickFrom,
    PickTo { from: usize },
}

/// Carried per-decision and per-episode joker-move state inside `WrapperState` (only present when `joker_moves` is on).
#[derive(Clone, Debug, Default, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct JokerMoveState {
    pub pending: PendingMove,
    /// Active decision's Rule (d) path stack of joker `sort_id` orders (`path.last()` is the current order).
    pub path: Vec<Vec<u32>>,
    /// Orders abandoned by an undo in this decision (blocked for the rest of the decision).
    pub blocked: Vec<Vec<u32>>,
    /// Completed joker moves in this decision (resets on every committing game action).
    pub moves_used: u16,
    /// Slot positions of the last completed move in this decision (never `sort_id`).
    pub last_from: Option<u8>,
    pub last_to: Option<u8>,
    /// Memory floats (owner, 17 Dec 2026): best scored-menu ratio (`min(3.0, best_low / need)`) before the last move
    /// and the maximum seen across orders in this decision (0.0 outside hand play or when menus are gated off).
    pub best_before_last: f32,
    pub best_seen: f32,
    /// Episode diagnostic counters.
    pub ep_moves: i64,
    pub ep_undos: i64,
    pub ep_cap_hits: i64,
}

/// Phases where `Move Joker` is offered (owner, 17 Dec 2026): Hand Play, Shop, Blind Select (NOT RoundEval or Packs).
#[inline]
pub fn in_move_phase(phase: Phase) -> bool {
    matches!(phase, Phase::SelectingHand | Phase::Shop | Phase::BlindSelect)
}

/// Per-decision move cap (owner, 17 Dec 2026): `max(10, 2 * n_jokers)`.
#[inline]
pub fn move_cap(n_jokers: usize) -> u16 {
    ((2 * n_jokers).max(10)) as u16
}

/// Current live joker order as internal `sort_id`s (never exposed in observations).
pub fn live_joker_order(game: &Game) -> Vec<u32> {
    game.gs.areas.jokers().iter().map(|c| c.sort_id).collect()
}

/// Order produced by removing element at `from` and inserting it at `to` (identical to `|to - from|` neighbour swaps).
pub fn apply_move_order(order: &[u32], from: usize, to: usize) -> Vec<u32> {
    let mut out = order.to_vec();
    let item = out.remove(from);
    out.insert(to, item);
    out
}

/// True iff moving the joker at `from` to `to` via adjacent swaps moves no pinned joker and stays within the
/// addressable sub-step table (`MOVE_REF_ROWS`).
pub fn can_swap_range(game: &Game, from: usize, to: usize) -> bool {
    let jokers = game.gs.areas.jokers();
    let n = jokers.len().min(MOVE_REF_ROWS);
    if from == to || from >= n || to >= n {
        return false;
    }
    let (lo, hi) = if from < to { (from, to) } else { (to, from) };
    (lo..=hi).all(|k| !jokers[k].pinned)
}

/// True iff `entry` is the top-level `Move Joker` begin entry (`action_type == 15 && entity.is_none()`).
#[inline]
pub fn is_move_begin_entry(entry: &TableEntry) -> bool {
    entry.action_type == MOVE_BEGIN_TYPE && entry.entity.is_none() && entry.cards.is_none()
}

/// Construct the top-level `Move Joker` begin table entry.
#[inline]
pub fn move_begin_entry() -> TableEntry {
    TableEntry::new(MOVE_BEGIN_TYPE, None, None)
}

impl JokerMoveState {
    pub fn new_episode(&mut self, game: &Game) {
        self.ep_moves = 0;
        self.ep_undos = 0;
        self.ep_cap_hits = 0;
        self.reset_decision(game);
    }

    pub fn reset_decision(&mut self, game: &Game) {
        self.pending = PendingMove::None;
        self.path.clear();
        self.path.push(live_joker_order(game));
        self.blocked.clear();
        self.moves_used = 0;
        self.last_from = None;
        self.last_to = None;
        self.best_before_last = 0.0;
        self.best_seen = 0.0;
    }

    /// Ensure `path` is aligned with `game`'s live joker order (e.g., after `inject_snapshot` in tests).
    pub fn sync_with_game(&mut self, game: &Game) {
        let cur = live_joker_order(game);
        if self.path.last().map(Vec::as_slice) != Some(cur.as_slice()) {
            self.reset_decision(game);
        }
    }

    /// Update `best_seen` with the current decision's best scored-menu ratio (0.0 outside hand play / gated).
    #[inline]
    pub fn observe_menu_best(&mut self, cur_best: f32) {
        let v = if cur_best.is_finite() && cur_best > 0.0 { cur_best } else { 0.0 };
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

    /// Check if moving `from -> to` is legal under pinned jokers, move cap, phase, and Rule (d).
    /// Returns `Some(is_undo)` when legal, `None` otherwise.
    pub fn check_move(&self, game: &Game, from: usize, to: usize) -> Option<bool> {
        let n = game.gs.areas.jokers().len();
        if !in_move_phase(game.gs.phase) || n < 2 || self.moves_used >= move_cap(n) {
            return None;
        }
        if !can_swap_range(game, from, to) {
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
        let n = game.gs.areas.jokers().len().min(MOVE_REF_ROWS);
        let mut out = Vec::new();
        if !in_move_phase(game.gs.phase) || n < 2 || self.moves_used >= move_cap(game.gs.areas.jokers().len()) {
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
        let n = game.gs.areas.jokers().len().min(MOVE_REF_ROWS);
        if !in_move_phase(game.gs.phase) || n < 2 || self.moves_used >= move_cap(game.gs.areas.jokers().len()) {
            return false;
        }
        (0..n).any(|to| self.check_move(game, from, to).is_some())
    }

    /// All legal `from` slots in the current state.
    pub fn legal_from_slots(&self, game: &Game) -> Vec<usize> {
        let n = game.gs.areas.jokers().len().min(MOVE_REF_ROWS);
        if !in_move_phase(game.gs.phase) || n < 2 || self.moves_used >= move_cap(game.gs.areas.jokers().len()) {
            return Vec::new();
        }
        (0..n).filter(|&from| self.has_legal_to(game, from)).collect()
    }

    /// True iff top-level `Move Joker` may be offered.
    pub fn can_begin(&self, game: &Game, visit_capped: bool) -> bool {
        if self.pending != PendingMove::None || visit_capped || !in_move_phase(game.gs.phase) {
            return false;
        }
        let n = game.gs.areas.jokers().len();
        if n < 2 || self.moves_used >= move_cap(n) {
            return false;
        }
        let lim = n.min(MOVE_REF_ROWS);
        (0..lim).any(|from| self.has_legal_to(game, from))
    }

    /// Populate `table` for a pending sub-step (`PickFrom` or `PickTo`).
    pub fn fill_substep_table(&self, game: &Game, table: &mut Vec<TableEntry>) {
        table.clear();
        let n = game.gs.areas.jokers().len().min(MOVE_REF_ROWS);
        match self.pending {
            PendingMove::None => {}
            PendingMove::PickFrom => {
                for p in 0..n {
                    table.push(TableEntry::new(MOVE_FROM_TYPE, Some(p as u32), None));
                }
            }
            PendingMove::PickTo { .. } => {
                for s in 0..n {
                    table.push(TableEntry::new(MOVE_TO_TYPE, Some(s as u32), None));
                }
            }
        }
    }

    /// Write the sub-step action mask into `dst` (length `max_actions`). Returns `true` iff at least one legal action exists.
    pub fn fill_substep_mask_u8(&self, game: &Game, dst: &mut [u8]) -> bool {
        dst.fill(0);
        let n = game.gs.areas.jokers().len().min(MOVE_REF_ROWS).min(dst.len());
        let mut any = false;
        match self.pending {
            PendingMove::None => false,
            PendingMove::PickFrom => {
                for p in 0..n {
                    if self.has_legal_to(game, p) {
                        dst[p] = 1;
                        any = true;
                    }
                }
                any
            }
            PendingMove::PickTo { from } => {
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
    /// `cur_best_before` is the best scored-menu ratio right before the move executed.
    /// Returns `is_undo`.
    pub fn record_commit(&mut self, game: &Game, from: usize, to: usize, cur_best_before: f32) -> bool {
        let new_order = live_joker_order(game);
        let is_undo = self.path.len() >= 2 && self.path[self.path.len() - 2] == new_order;
        if is_undo {
            if let Some(abandoned) = self.path.pop() {
                self.blocked.push(abandoned);
            }
            self.ep_undos += 1;
        } else {
            self.path.push(new_order);
        }
        let cap = move_cap(game.gs.areas.jokers().len());
        let was_below = self.moves_used < cap;
        self.moves_used = self.moves_used.saturating_add(1);
        if was_below && self.moves_used >= cap {
            self.ep_cap_hits += 1;
        }
        self.ep_moves += 1;
        self.last_from = Some(from as u8);
        self.last_to = Some(to as u8);
        self.best_before_last = if cur_best_before.is_finite() && cur_best_before > 0.0 { cur_best_before } else { 0.0 };
        self.pending = PendingMove::None;
        is_undo
    }

    /// Fill `pending` (16 floats) and `move_refs` (`32 x 5` floats). Returns `true` on slot overflow (`>= 16` or `>= 32`).
    pub fn fill_obs(
        &self,
        game: &Game,
        table: &[TableEntry],
        visit_capped: bool,
        cur_best: f32,
        pending_out: &mut [f32; PENDING_DIM],
        refs_out: &mut [f32],
    ) -> bool {
        pending_out.fill(0.0);
        refs_out.fill(0.0);
        let n_jokers = game.gs.areas.jokers().len();
        let cap = move_cap(n_jokers).max(1);
        let cur_b = if cur_best.is_finite() && cur_best > 0.0 { cur_best } else { 0.0 };
        match self.pending {
            PendingMove::None => pending_out[0] = 1.0,
            PendingMove::PickFrom => pending_out[1] = 1.0,
            PendingMove::PickTo { from } => {
                pending_out[2] = 1.0;
                pending_out[11] = ((from + 1).min(MOVE_JOKER_ROWS + 1) as f32) / 16.0;
            }
        }
        pending_out[3] = (f32::from(self.moves_used) / f32::from(cap)).min(1.0);
        pending_out[4] = (f32::from(cap.saturating_sub(self.moves_used)) / 16.0).min(1.0);
        pending_out[5] = ((self.path.len().saturating_sub(1)) as f32 / 16.0).min(1.0);
        pending_out[6] = if self.path.len() >= 2 { 1.0 } else { 0.0 };
        pending_out[7] = (self.blocked.len() as f32 / 16.0).min(1.0);
        if let (Some(lf), Some(lt)) = (self.last_from, self.last_to) {
            pending_out[8] = 1.0;
            pending_out[9] = ((usize::from(lf) + 1).min(MOVE_JOKER_ROWS + 1) as f32) / 16.0;
            pending_out[10] = ((usize::from(lt) + 1).min(MOVE_JOKER_ROWS + 1) as f32) / 16.0;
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

        let mut overflow = n_jokers > MOVE_JOKER_ROWS;
        let encode_slot = |slot: usize, ov: &mut bool| -> f32 {
            if slot < MOVE_JOKER_ROWS {
                (slot + 1) as f32
            } else {
                *ov = true;
                MOVE_SLOT_SENTINEL
            }
        };

        match self.pending {
            PendingMove::None => {
                if !visit_capped
                    && let Some(idx) = table.iter().position(is_move_begin_entry)
                {
                    refs_out[0] = 1.0;
                    refs_out[1] = idx as f32;
                }
            }
            PendingMove::PickFrom => {
                let mut r = 0usize;
                for p in self.legal_from_slots(game) {
                    if r >= MOVE_REF_ROWS {
                        overflow = true;
                        break;
                    }
                    let row = &mut refs_out[r * MOVE_REF_WIDTH..(r + 1) * MOVE_REF_WIDTH];
                    row[0] = 2.0;
                    row[1] = p as f32;
                    row[2] = encode_slot(p, &mut overflow);
                    r += 1;
                }
            }
            PendingMove::PickTo { from } => {
                let from_code = encode_slot(from, &mut overflow);
                let mut r = 0usize;
                for (s, is_undo) in self.legal_to_slots(game, from) {
                    if r >= MOVE_REF_ROWS {
                        overflow = true;
                        break;
                    }
                    let row = &mut refs_out[r * MOVE_REF_WIDTH..(r + 1) * MOVE_REF_WIDTH];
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
    fn rule_d_two_joker_undo_and_exhaust() {
        let mut st = JokerMoveState::default();
        st.path.push(vec![10, 20]);
        // First move: [10, 20] -> [20, 10] allowed, not undo
        assert_eq!(st.rule_d_allows(&[20, 10]), (true, false));
        st.path.push(vec![20, 10]);
        // Second move: [20, 10] -> [10, 20] allowed, IS undo
        assert_eq!(st.rule_d_allows(&[10, 20]), (true, true));
        // Commit undo: pop [20, 10] onto blocked
        let abandoned = st.path.pop().unwrap();
        st.blocked.push(abandoned);
        // Third move: [10, 20] -> [20, 10] now BLOCKED!
        assert_eq!(st.rule_d_allows(&[20, 10]), (false, false));
    }

    #[test]
    fn apply_move_order_matches_neighbor_swaps() {
        let base = vec![1, 2, 3, 4, 5];
        // Move right: 0 -> 3
        assert_eq!(apply_move_order(&base, 0, 3), vec![2, 3, 4, 1, 5]);
        // Move left: 4 -> 1
        assert_eq!(apply_move_order(&base, 4, 1), vec![1, 5, 2, 3, 4]);
    }
}
