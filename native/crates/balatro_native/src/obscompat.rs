//! PIECE O (stub from piece A; interface frozen): ObsCompat, the [232] fix, RunWrapper's reward and `run/*` info,
//! and HandSummaryWrapper's score-check hooks.
//!
//! Replaces:
//! - `obs_compat.ObsCompat` (`scripts/obs_compat.py:167-277`: `new_episode`, `apply` `:199`, `_reroll_rule`
//!   `:238`, `_rebuild` `:256`), spec `scratch/wrappers.md` 2.2(a);
//! - `honest_view.hide_in_base_obs` (`scripts/honest_view.py:82-96`), 2.2(b);
//! - `RunWrapper` reward and info (`scripts/balatro_wrappers.py:232-305`), section 4;
//! - `HandSummaryWrapper._pending_check` / `_record_check` and the `score/*` counters
//!   (`scripts/hand_features.py:266-328`), `honest_view.honest_mismatch_reasons` (`scripts/honest_view.py:167`).
//!
//! Call order (Python's, implemented in `native.rs`): reset → `ObsCompat::new_episode`, base reset, table,
//! `ObsCompat::apply(None, None)`, `RunWrapperState::reset`, `ScoreCheck::default`, memo reset, augment
//! (`hide_in_base_obs` on a copy of `global`, bounds, summary, menus). Step → `pending_check` (before), memo,
//! dead end or (`RunWrapperState::before_step`, base step, table, `apply`, `RunWrapperState::after_step`),
//! `record_check` or the end-of-episode `score/*` copy, augment.

use jackdaw_core::game::Game;
use jackdaw_env::reward::StateSummary;

use crate::types::{D_GLOBAL, Info, ObsError, TableEntry};

/// `_Record` (`obs_compat.py:118-125`).
#[derive(Clone, Debug, Default, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct Record {
    /// `BLIND_COLS = (18, 122..129)` values.
    pub blind_cols: Vec<f64>,
    pub blind_chips: f64,
    pub chips: f64,
    pub hands_left: f64,
    pub discards_left: f64,
    pub next_on_deck: Option<String>,
    pub after_boss: bool,
}

/// `ObsCompat`'s fields (`obs_compat.py:175-182`).
#[derive(Clone, Debug, Default, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ObsCompat {
    pub rec: Record,
    pub active: bool,
    pub post_round: bool,
    /// `(blind columns, blind chips, blind_on_deck)` of the last hand-play row.
    pub last_hand: Option<(Vec<f64>, f64, Option<String>)>,
    /// `(phase, hands_left, discards_left)` of the previous out-of-round step.
    pub prev: Option<(String, f64, f64)>,
    pub rr: Option<f64>,
    pub rr_read: bool,
}

impl ObsCompat {
    /// `new_episode()`.
    pub fn new_episode(&mut self) {
        // STUB (piece O): Python's run-start record is hands 0, discards 0, no blind, chips 0, `_active = True`.
        *self = ObsCompat { active: true, ..ObsCompat::default() };
    }

    /// `apply(glob, game, prev_state, action_type)` in place on the base `global` (reset: both None).
    pub fn apply(
        &mut self,
        glob: &mut [f32; D_GLOBAL],
        game: &Game,
        prev_state: Option<&StateSummary>,
        action_type: Option<u8>,
    ) -> Result<(), ObsError> {
        let _ = (glob, game, prev_state, action_type);
        // STUB (piece O): pass through.
        Ok(())
    }
}

/// `hide_in_base_obs`: the [232] fix on the copy of `global` the wrapper hands out (every phase).
pub fn hide_in_base_obs(glob: &mut [f32; D_GLOBAL], game: &Game) {
    let _ = (glob, game);
    // STUB (piece O): unchanged.
}

/// RunWrapper's carried fields (`balatro_wrappers.py:198-205`, reset `:232-242`).
#[derive(Clone, Debug, Default, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RunWrapperState {
    pub blinds: i64,
    pub max_ante: i64,
    pub prev_phase: String,
    pub won: bool,
    pub agent_steps: i64,
    /// `Counter` in insertion order: `ActionType(t).name` → count.
    pub action_counts: Vec<(String, i64)>,
}

impl RunWrapperState {
    /// `RunWrapper.reset` after the base reset (`_max_ante = cache.ante`, `_prev_phase = cache.phase`, ...).
    pub fn reset(&mut self, game: &Game) {
        let _ = game;
        // STUB (piece O)
        *self = RunWrapperState::default();
    }

    /// Before the base step on a table entry (not a dead end): `_agent_steps += 1`, `_action_counts[name] += 1`.
    pub fn before_step(&mut self, entry: &TableEntry) {
        let _ = entry;
        // STUB (piece O)
    }

    /// After the base step: the reward (`-0.02`, blind `+1`, ante `+1 x`, win `+10` / loss `-1`, truncation 0),
    /// the win check (`cache.won`), the episode-end `run/*` keys into `info`, `_prev_phase`. Returns
    /// `(reward, terminated, truncated)`.
    pub fn after_step(&mut self, game: &Game, terminated: bool, truncated: bool, info: &mut Info) -> (f64, bool, bool) {
        let _ = (game, info);
        // STUB (piece O): reward 0.
        (0.0, terminated, truncated)
    }

    /// The dead end (`a >= len(table)`): `run/dead_end` record and the episode-end keys; reward `r_step`.
    /// `base` supplies the counters the record reads (seed_prefix, episode_count, step_count).
    pub fn dead_end(&mut self, game: &Game, action: usize, table_len: usize, base: &crate::env::BaseEnv) -> (f64, Info) {
        let _ = (game, action, table_len, base);
        // STUB (piece O)
        (0.0, Info::new())
    }
}

/// HandSummaryWrapper's `score_check` counters (`hand_features.py:195`, `SCORE_KEYS` order).
#[derive(Clone, Debug, Default, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub struct ScoreCheck {
    pub checks: i64,
    pub matches: i64,
    pub mismatch_random: i64,
    pub mismatch_view: i64,
    pub mismatch_unexplained: i64,
}

/// `_scored`: live-hand combo → `(low, high)`, in the bounds' order.
pub type Scored = Vec<(Vec<u32>, (i128, i128))>;

/// `_pending_check(a)`'s result: the predicted `(low, high)` and `honest_mismatch_reasons(cache)` read before
/// the step.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct PendingCheck {
    pub predicted: (i128, i128),
    pub reasons: Vec<String>,
}

/// `_pending_check(action)` (`hand_features.py:266-283`), before the step.
pub fn pending_check(scored: &Scored, table: &[TableEntry], action: usize, game: &Game) -> Option<PendingCheck> {
    let _ = (scored, table, action, game);
    // STUB (piece O)
    None
}

/// `_record_check(pending, info)` after the step (`hand_features.py:285-304`): counters and `score/last`.
pub fn record_check(pending: &PendingCheck, game: &Game, sc: &mut ScoreCheck, info: &mut Info) -> Result<(), ObsError> {
    let _ = (pending, game, sc, info);
    // STUB (piece O)
    Ok(())
}

/// The episode-end copy of the five `score/*` counters into `info` (`hand_features.py:325-327`).
pub fn score_counters_info(sc: &ScoreCheck, info: &mut Info) {
    let _ = (sc, info);
    // STUB (piece O)
}
