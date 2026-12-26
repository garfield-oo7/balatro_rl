//! balatro_native: the project's run07/run10 env in Rust, on jackdaw's engine (decision 21).
//!
//! Module ownership (one file per piece so parallel agents do not collide; shared types live in files
//! piece A owns):
//! - A: `types` (shared types), `nprng`, `pyint`, `engine` (live game helpers, `replace_state`), `env` (base
//!   layer: BalatroEnvironment + CompatGymEnv's base observation), `state` (`WrapperState`), `native` (the
//!   wrapper-stack orchestration in Python's call order), `fixtures` (recorder file reader), `py` (PyO3).
//! - E: `table` (action table and masks). O: `obscompat` (ObsCompat, [232] fix, RunWrapper reward/info, score
//!   check hooks). B: `honest` (hand_summary). C: `combos`, `bounds`, `menus` (what-if boards and menus).
//!   D: `discard` (run10 discard menu and memo). F: `pool`, `vector`, `py_vec` (the vector env).
//!   S: `shop` (`obs["shop_actions"]`, shop02/shop03).

#[cfg(feature = "mimalloc")]
#[global_allocator]
static GLOBAL: mimalloc::MiMalloc = mimalloc::MiMalloc;

// piece A
pub mod engine;
pub mod env;
pub mod fixtures;
pub mod native;
pub mod nprng;
pub mod pyint;
pub mod state;
pub mod types;
// pieces B-E, O (stubs with frozen signatures until each piece lands)
pub mod bounds;
pub mod combos;
pub mod discard;
pub mod honest;
pub mod menus;
pub mod obscompat;
pub mod table;
// piece F (vector env)
pub mod pool;
pub mod vector;
// piece S (shop02/shop03's shop rows)
pub mod shop;
// shop09: obs v2, the public view (`scripts/public_view.py`); every branch gated on `EnvConfig::obs_version`
pub mod public;
// arm J: network-learned joker reordering (`--joker-moves`, gated on `EnvConfig::joker_moves`)
pub mod joker_moves;
// arm T: two-step Tarot / Spectral targeting (`--tarot-steps`, gated on `EnvConfig::tarot_steps`)
pub mod tarot_steps;
// MoveCard: network-learned hand card reordering (`--hand-moves`, gated on `EnvConfig::hand_moves`)
pub mod hand_moves;
// Pillar 1+: zero-mutation MiniCard + bitmask poker-hand evaluator (and compiled fast scorer)
pub mod fast_scorer;

#[cfg(feature = "python")]
mod py;
#[cfg(feature = "python")]
mod py_vec;
#[cfg(feature = "python")]
mod py_w2;
