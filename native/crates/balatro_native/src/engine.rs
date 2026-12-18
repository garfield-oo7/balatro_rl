//! The live game and the helpers that touch jackdaw's `Game` directly (piece A).
//!
//! Every function names the Python call it reproduces. jackdaw is never edited; `replace_state` is a copy of
//! jackdaw-py's method (MIT, Tyler Flar, jackdaw `crates/jackdaw-py/src/lib.rs:146-201` at cb107f4).

use jackdaw_core::action::Action;
use jackdaw_core::game::{Game, StepError};
use jackdaw_core::run::RunSpec;
use serde_json::Value;

use crate::types::{ObsError, TableEntry};

/// `_core.Game.new(back, stake, seed, None)` (`jd crates/jackdaw-py/src/lib.rs:127-133`, `gym::run_spec`). The
/// seed string is used as given (Python's `Game.new` maps an empty seed to a random one; the env never passes
/// one).
pub fn new_run(back: &str, stake: u8, seed: &str) -> Result<Game, ObsError> {
    let back = jackdaw_core::card::center_by_key(back).ok_or_else(|| ObsError::Value(format!("unknown back {back:?}")))?;
    let spec = RunSpec { back, stake, seed: seed.to_owned(), challenge: None };
    Game::new_run(&spec).map_err(ObsError::Value)
}

/// `_core.Game.state_hash()`: SHA-256 of the canonical snapshot's encoding.
pub fn state_hash(game: &Game) -> String {
    jackdaw_core::canon::digest(&game.snapshot())
}

/// `_core.Game.snapshot()` (JSON text).
pub fn snapshot_text(game: &Game) -> String {
    game.snapshot().to_string()
}

/// `_core.Game.from_snapshot(text)`.
pub fn from_snapshot_text(text: &str) -> Result<Game, ObsError> {
    let v: Value = serde_json::from_str(text).map_err(|e| ObsError::Value(format!("snapshot: bad JSON: {e}")))?;
    Game::from_snapshot(&v).map_err(|e| ObsError::Value(e.to_string()))
}

/// The engine action a table entry stands for here: `_g.factored_to_engine(t, e, cards)`
/// (`jd crates/jackdaw-py/src/lib.rs:283-292`, `jackdaw_env::action::to_engine`). Python then round-trips it
/// through `json.loads`, `decode_action`, `encode_action`, `json.dumps` and `Action::from_json`
/// (`jd env/rust_env.py:71-74`, `core/game.py:121-124`); [`engine_action_roundtrip`] does the JSON part.
pub fn engine_action(entry: &TableEntry, game: &Game) -> Result<Action, ObsError> {
    let fa = entry.to_factored()?;
    jackdaw_env::action::to_engine(&fa, game).map_err(|e| ObsError::Value(e.to_string()))
}

/// `Action::from_json(action.to_json())`: the tape-form round trip the Python route takes.
pub fn engine_action_roundtrip(a: &Action) -> Result<Action, ObsError> {
    Action::from_json(&a.to_json()).map_err(ObsError::Value)
}

/// What the live step did.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum LiveStep {
    /// The step went through.
    Done,
    /// `NotPortedError` with its message (`str(exc)`, Python's `info["not_ported"]`): the game is unchanged; BalatroEnvironment truncates the episode
    /// (`jd env/balatro_env.py:215-217`, `:237-243`).
    NotPorted(String),
}

/// The live step: `DirectAdapter.step` → `Game.step` → `_core.Game.step` → `Game::step` (clone, apply,
/// commit on success; `jd crates/jackdaw-core/src/action.rs:215-227`). Transactional (Sol amendment 1): on
/// NotPorted or Illegal the game is unchanged. Illegal is returned as `Err(ObsError::Illegal)`
/// (`on_refusal="raise"`).
pub fn step_live(game: &mut Game, action: &Action) -> Result<LiveStep, ObsError> {
    match game.step(action) {
        Ok(()) => Ok(LiveStep::Done),
        Err(StepError::Unported(m)) => Ok(LiveStep::NotPorted(m)),
        Err(StepError::Illegal(m)) => Err(ObsError::Illegal(m)),
    }
}

/// In-place live step for the training fast path (`Game::step_in_place`): illegal actions still
/// fail before mutating `game`; avoids cloning `Game` and keeps `Arc::strong_count(&cards) == 1`
/// so card mutations and reads stay on the zero-overlay fast path.
pub fn step_live_in_place(game: &mut Game, action: &Action) -> Result<LiveStep, ObsError> {
    match game.step_in_place(action) {
        Ok(()) => Ok(LiveStep::Done),
        Err(StepError::Unported(m)) => Ok(LiveStep::NotPorted(m)),
        Err(StepError::Illegal(m)) => Err(ObsError::Illegal(m)),
    }
}

/// `_core.Game.replace_state(text)` (Sol amendment 4), for the face-down boards of piece C: the dict route
/// builds a board as `g.clone().replace_state(edited)` when the phase is unchanged
/// (`scripts/rust_score.py:629-643`). Keeps the runtime a snapshot does not carry and rebuilds the hand's
/// highlights: kept highlights stay unless their card's forced flag was dropped; forced cards are added.
/// Copied from jackdaw-py `lib.rs:154-201` (MIT). Errors as Python's `ValueError`.
pub fn replace_state(game: &mut Game, snapshot: &Value) -> Result<(), ObsError> {
    let fresh = Game::from_snapshot(snapshot).map_err(|e| ObsError::Value(e.to_string()))?;
    let old = &*game;
    if fresh.gs.phase != old.gs.phase {
        return Err(ObsError::Value(format!(
            "replace_state: the snapshot is at {}, the run at {}",
            fresh.gs.phase.name(),
            old.gs.phase.name()
        )));
    }
    let was_forced = |id: u32| old.gs.areas.hand().iter().any(|c| c.sort_id == id && c.ability.forced_selection);
    let hand = fresh.gs.areas.hand();
    let mut highlighted: Vec<u32> = old
        .rt
        .highlighted
        .iter()
        .copied()
        .filter(|&id| {
            hand.iter()
                .find(|c| c.sort_id == id)
                .is_some_and(|c| c.ability.forced_selection || !was_forced(id))
        })
        .collect();
    for c in hand {
        if c.ability.forced_selection && !highlighted.contains(&c.sort_id) {
            highlighted.push(c.sort_id);
        }
    }
    let mut rt = old.rt.clone();
    rt.highlighted = highlighted;
    let trace = jackdaw_core::trace::ScoreTrace { enabled: old.trace.enabled, ..Default::default() };
    *game = Game { gs: fresh.gs, rt, trace };
    Ok(())
}
