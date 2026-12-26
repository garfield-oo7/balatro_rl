//! `WrapperState` (Sol amendment 3e): everything the stack carries across steps, in one serializable value for
//! tests and the oracle. Piece A owns this file; the component types belong to their pieces.

use crate::discard::DiscardsLeftMemo;
use crate::env::BaseEnv;
use crate::hand_moves::HandMoveState;
use crate::joker_moves::JokerMoveState;
use crate::nprng::NpRngState;
use crate::obscompat::{ObsCompat, RunWrapperState, ScoreCheck, Scored};
use crate::tarot_steps::TarotState;

/// The base layer's counters (BalatroEnvironment and CompatGymEnv), as the recorder's `fx.counters`/`fx.np_rng`.
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct BaseCounters {
    pub seed_prefix: String,
    pub episode_count: u64,
    pub step_count: u64,
    pub game_seed: String,
    pub np_rng: NpRngState,
    pub ep_max_ante: f64,
    pub ep_blinds: u64,
    pub episode_won: bool,
    pub not_ported_count: u64,
    pub last_action_type: Option<u8>,
}

impl BaseCounters {
    pub fn of(b: &BaseEnv) -> BaseCounters {
        BaseCounters {
            seed_prefix: b.seed_prefix.clone(),
            episode_count: b.episode_count,
            step_count: b.step_count,
            game_seed: b.game_seed.clone(),
            np_rng: b.np_rng.state(),
            ep_max_ante: b.ep_max_ante,
            ep_blinds: b.ep_blinds,
            episode_won: b.episode_won,
            not_ported_count: b.not_ported_count,
            last_action_type: b.last_action_type,
        }
    }
}

/// The wrapper stack's carried state above the base env.
#[derive(Clone, Debug, Default, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct WrapperState {
    /// `CompatGymEnv.obs_compat` (piece O).
    pub obs_compat: ObsCompat,
    /// `HandSummaryWrapper.memo` (piece D).
    pub memo: DiscardsLeftMemo,
    /// `HandSummaryWrapper._scored` (behind the current observation; next step's check).
    pub scored: Scored,
    /// `HandSummaryWrapper.score_check` (piece O).
    pub score_check: ScoreCheck,
    /// RunWrapper's fields (piece O).
    pub run: RunWrapperState,
    /// `--joker-moves` pending move and Rule (d) guard state (absent/skipped when flag is off).
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub joker_moves: Option<JokerMoveState>,
    /// `--tarot-steps` pending target and episode counters (absent/skipped when flag is off).
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub tarot_steps: Option<TarotState>,
    /// `--hand-moves` pending move and Rule (d) guard state (absent/skipped when flag is off).
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub hand_moves: Option<HandMoveState>,
}

/// Base counters plus the wrapper state, as JSON (tests, `NativeEnv.wrapper_state_json()`).
pub fn state_json(base: &BaseEnv, ws: &WrapperState) -> String {
    #[derive(serde::Serialize)]
    struct Out<'a> {
        base: BaseCounters,
        wrapper: &'a WrapperState,
    }
    serde_json::to_string(&Out { base: BaseCounters::of(base), wrapper: ws }).expect("state serializes")
}
