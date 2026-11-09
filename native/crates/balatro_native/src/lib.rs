//! balatro_native: the project's run07/run10 env in Rust, on jackdaw's engine (decision 21).
//!
//! Module ownership (one file per piece so parallel agents do not collide; shared types live in files
//! piece A owns):
//! - A: `types` (shared types), `nprng`, `pyint`, `engine` (live game helpers, `replace_state`), `env` (base
//!   layer: BalatroEnvironment + CompatGymEnv's base observation), `state` (`WrapperState`), `native` (the
//!   wrapper-stack orchestration in Python's call order), `fixtures` (recorder file reader), `py` (PyO3).
//! - E: `table` (action table and masks). O: `obscompat` (ObsCompat, [232] fix, RunWrapper reward/info, score
//!   check hooks). B: `honest` (hand_summary). C: `combos`, `bounds`, `menus` (what-if boards and menus).
//!   D: `discard` (run10 discard menu and memo).

#[global_allocator]
static GLOBAL: mimalloc::MiMalloc = mimalloc::MiMalloc;

pub mod nprng;
pub mod pyint;
