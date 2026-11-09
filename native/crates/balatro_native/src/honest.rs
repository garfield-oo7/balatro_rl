//! PIECE B (stub from piece A; interface frozen): `hand_summary` (61 floats).
//!
//! Replaces `honest_view.compute_honest_features(cache, phase, bounds)` (`scripts/honest_view.py:126-145`),
//! `hand_features.features_from` and `deck_features` (float32 accumulation of `1/13` and `0.25`, NEP 50), and
//! `hand_combos.draw_gaps` (`scripts/hand_combos.py:66-76`). Spec: `scratch/wrappers.md` 2.3, 10. Ratios with
//! `pyint::py_truediv_i128`. `any_phase_hand` is the hand in every phase.

use jackdaw_core::game::Game;
use jackdaw_core::state::Phase;

use crate::types::{Bounds, N_HONEST, ObsError};

/// Writes `hand_summary` into `out` (the caller zeroes it first).
pub fn hand_summary(game: &Game, phase: Phase, bounds: Option<&Bounds>, out: &mut [f32; N_HONEST]) -> Result<(), ObsError> {
    let _ = (game, phase, bounds, out);
    // STUB (piece B): all zeros.
    Ok(())
}
