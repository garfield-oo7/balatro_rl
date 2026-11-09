//! PIECE E (stub from piece A; interface frozen): the project's action table and RunWrapper's mask.
//!
//! Replaces `CompatGymEnv._enumerate_actions` (`scripts/compat_env.py:263-325`) with `_card_actions` →
//! `_unfiltered_card_actions` / `_orig_card_actions` (`:97-118`), `_subsample` (`:67-73`, `rng.choice` then sorted),
//! `py_idle_entries` (`:166-177`), `_is_aura` and the Aura expansion (edit c), `set_combo_budget(True)` (218),
//! and `RunWrapper.action_masks` (`scripts/balatro_wrappers.py:214-230`). Spec: `scratch/wrappers.md` 3.1-3.2.
//!
//! RNG contract (Sol amendment 3b): the env owns one [`NpRng`] (`BaseEnv::np_rng`, numpy's `_np_rng`), passed
//! `&mut` here; its state persists across steps and unseeded resets. Draw order inside a call: t=0's combos,
//! t=1's, then each targeting entity in order, then the whole-table subsample.

use jackdaw_core::game::Game;
use jackdaw_core::state::Phase;
use jackdaw_env::mask::ActionMask;

use crate::nprng::NpRng;
use crate::types::{ObsError, TableEntry};

/// `_enumerate_actions(mask, info)` for the live `game` at `phase`, with the vanilla `mask` of that state
/// (`env_view`'s mask, legality "vanilla", free moves allowed), drawing from `rng`, capped at `max_actions`
/// (500 or 640; `_jw.MAX_ACTIONS`). Errors propagate as Python's would (e.g. a `consumable_target_info` failure
/// other than the caught ValueError).
pub fn enumerate(
    game: &Game,
    mask: &ActionMask,
    phase: Phase,
    rng: &mut NpRng,
    max_actions: usize,
) -> Result<Vec<TableEntry>, ObsError> {
    let _ = (game, mask, phase, rng, max_actions);
    Err(ObsError::Unsupported("table::enumerate: piece E not built yet".into()))
}

/// `RunWrapper.action_masks()` (mask_idle=True): the prefix mask of `table` (length `max_actions`), idle types
/// 15..20 cleared (restored if nothing is left), then with Cerulean Bell's `forced_card` (the current state's
/// `ActionMask::forced_card`) every PlayHand/Discard entry without it cleared.
pub fn wrapper_mask(table: &[TableEntry], forced_card: Option<usize>, max_actions: usize) -> Vec<bool> {
    let _ = (table, forced_card);
    // STUB (piece E): returns the base prefix mask only.
    crate::env::prefix_mask(table.len(), max_actions)
}
