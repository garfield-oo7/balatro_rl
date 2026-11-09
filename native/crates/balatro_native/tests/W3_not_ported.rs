//! G9 NotPorted applicability (W3, Sol build review r1 finding 1).
//!
//! jackdaw cb107f4 raises `StepError::Unported` from game data in exactly two places
//! (`grep -rn "unported(" crates/jackdaw-core/src`, besides the debug-only `debug.rs:117,412`):
//! - a joker whose center has no ported dispatch: `joker/mod.rs:172` (`lookup(key).map_or(Dispatch::Unported, ..)`),
//!   raised at `joker/mod.rs:337-338`; `joker::is_ported` (`:227-229`) is that test;
//! - a tag whose name has no arm in the four tag passes with an `other => self.unported(..)` fallback:
//!   `tags.rs:172` (immediate), `:196` (new_blind_choice), `:262` (store_joker_create), `:290` (store_joker_modify).
//!   The other passes (`round_start_bonus` :104, `eval` :123, `shop_start` :216, `voucher_add` :304,
//!   `shop_final_pass` :317, and `tag_add` in `add_tag`) test for their own tags and skip the rest; they never raise.
//!
//! Test 1 enumerates every joker center in jackdaw's data and asserts `is_ported`. Test 2 enumerates every tag in
//! jackdaw's data and asserts that its type is one of the known passes and, for the four raising passes, that its name
//! is in that pass's arm list (copied from `tags.rs` at cb107f4; the module is private). Test 3 runs it: each tag
//! awarded by skipping the Small blind (the `immediate` and `new_blind_choice` passes run on that step) gives no
//! Unported. If all pass, NotPorted is unreachable for game data in this engine version.

use jackdaw_core::action::Action;
use jackdaw_core::game::{Game, StepError};
use jackdaw_core::run::RunSpec;
use jackdaw_data::{CENTERS, CenterSet, TAGS};

#[test]
fn every_joker_center_has_a_ported_dispatch() {
    let jokers: Vec<&str> = CENTERS.iter().filter(|c| c.set == CenterSet::Joker).map(|c| c.key).collect();
    assert_eq!(jokers.len(), 150, "jackdaw's data has 150 jokers");
    let missing: Vec<&str> = jokers.iter().copied().filter(|k| !jackdaw_core::joker::is_ported(k)).collect();
    assert!(missing.is_empty(), "jokers without a ported dispatch (NotPorted reachable): {missing:?}");
    println!("jokers: {} of {} ported", jokers.len() - missing.len(), jokers.len());
}

/// The names each raising pass handles (`tags.rs` at cb107f4).
const ARMS: &[(&str, &[&str])] = &[
    ("immediate", &["Top-up Tag", "Skip Tag", "Garbage Tag", "Handy Tag", "Economy Tag", "Orbital Tag"]),
    ("new_blind_choice", &["Charm Tag", "Meteor Tag", "Ethereal Tag", "Standard Tag", "Buffoon Tag", "Boss Tag"]),
    ("store_joker_create", &["Rare Tag", "Uncommon Tag"]),
    ("store_joker_modify", &["Foil Tag", "Holographic Tag", "Polychrome Tag", "Negative Tag"]),
];
/// Passes that only act on their own tags and never raise.
const QUIET: &[&str] = &["round_start_bonus", "eval", "shop_start", "voucher_add", "shop_final_pass", "tag_add"];

#[test]
fn every_tag_type_and_name_has_an_arm() {
    let mut bad = Vec::new();
    for t in TAGS.iter() {
        let ty = t.config("type").and_then(|v| v.as_str()).unwrap_or("");
        match ARMS.iter().find(|(p, _)| *p == ty) {
            Some((_, names)) if names.contains(&t.name) => {}
            Some(_) => bad.push(format!("{} ({}): no arm in its pass", t.key, ty)),
            None if QUIET.contains(&ty) => {}
            None => bad.push(format!("{} ({}): unknown tag type", t.key, ty)),
        }
    }
    assert_eq!(TAGS.len(), 24);
    assert!(bad.is_empty(), "tags that could raise NotPorted: {bad:?}");
}

#[test]
fn every_tag_awarded_by_a_skip_steps_without_unported() {
    let spec = RunSpec {
        back: jackdaw_core::card::center_by_key("b_red").unwrap(),
        stake: 1,
        seed: "789001".into(),
        challenge: None,
    };
    let g0 = Game::new_run(&spec).unwrap();
    let mut fails = Vec::new();
    for t in TAGS.iter() {
        let mut snap = g0.snapshot();
        snap["round_resets"]["blind_tags"]["Small"] = serde_json::Value::String(t.key.into());
        let mut g = Game::from_snapshot(&snap).unwrap();
        match g.step(&Action::SkipBlind) {
            Ok(()) => {}
            Err(StepError::Unported(m)) => fails.push(format!("{}: {m}", t.key)),
            Err(e) => fails.push(format!("{}: other error {e}", t.key)),
        }
    }
    assert!(fails.is_empty(), "{fails:?}");
}
