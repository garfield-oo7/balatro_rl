//! Piece B tests against the recorder's fixture files ($NOBS_FX_DIR, default ~/jru/native_obs/data/fx1).
//! Run: `NOBS_FX_DIR=... cargo test --release --test b_fixtures -- --nocapture --test-threads 1`.
//! With no fixture files the tests print SKIPPED (the counts printed are 0).
//!
//! G1-B: for every record, `hand_summary(Game::from_snapshot(fx.snap), fx.state.phase, fx.bounds)` must equal the
//! recorded raw `hand_summary` bit for bit.
//!
//! Face-down variants (no fx1 record holds a face-down hand card): two derived cases whose Python value follows
//! from the recorded one without running the scorer.
//! - All hand cards face down in hand play: Python's `score_bounds` returns `(need, [])` (`honest_view.py:110-111`)
//!   with `need` as recorded, so `compute_honest_features` gives `f[0] = min(3, -1/need)`, `f[1] = 0`, `f[2] = 1`,
//!   `f[3:26] = 0`, `f[26] = f[27] = 1` (`draw_gaps([])`), `f[28:46]` unchanged (the deck is untouched),
//!   `f[46:60] = 0`, `f[60] = len(hand)/8`.
//! - Outside hand play, the first k hand cards face down (plus any already face down): bounds stay None, so only
//!   `f[60] = (face-down count)/8` changes.
use balatro_native::fixtures::{FxReader, fixture_files};
use balatro_native::honest::hand_summary;
use balatro_native::types::{Bounds, N_HONEST};
use jackdaw_core::card::Facing;
use jackdaw_core::game::Game;
use jackdaw_core::state::Phase;
use serde_json::Value;

fn bits_diff(ours: &[f32], rec: &[f32]) -> Vec<(usize, f32, f32)> {
    ours.iter().zip(rec).enumerate().filter(|(_, (a, b))| a.to_bits() != b.to_bits()).map(|(i, (a, b))| (i, *b, *a)).collect()
}

fn phase_of(rec_fx: &Value) -> Phase {
    let name = rec_fx["state"]["phase"].as_str().expect("fx.state.phase");
    Phase::from_name(name).unwrap_or_else(|| panic!("unknown phase {name}"))
}

#[test]
fn b_fixture_hand_summary() {
    let files = fixture_files();
    if files.is_empty() {
        println!("G1-B SKIPPED: no fixture files");
        return;
    }
    let (mut total, mut n_diff_records) = (0u64, 0u64);
    let mut diffs: Vec<String> = Vec::new();
    let (mut b_null, mut b_empty, mut b_some, mut fd_any, mut fd_all, mut nondet) = (0u64, 0u64, 0u64, 0u64, 0u64, 0u64);
    let (mut neg_f0, mut snap_errs, mut no_raw) = (0u64, 0u64, 0u64);
    // discriminating cases: a face-down card with scored combos (draw_gaps over the face-up subset); a suit tally
    // where float32 accumulation differs from one rounding of the exact count/13; ace-low windows
    let (mut fd_partial_scored, mut nep50_discriminating, mut fd_by_phase) = (0u64, 0u64, std::collections::BTreeMap::<&str, u64>::new());
    let mut by_phase = std::collections::BTreeMap::<&str, u64>::new();
    for path in &files {
        let name = path.file_name().unwrap().to_string_lossy().to_string();
        let mut n_file = 0u64;
        for rec in FxReader::open(path).unwrap() {
            let Some(snap) = rec.snap() else {
                if rec.snap_err().is_some() {
                    snap_errs += 1;
                }
                continue;
            };
            let Some(want) = rec.raw("hand_summary") else {
                no_raw += 1;
                continue;
            };
            assert_eq!(want.len(), N_HONEST);
            let game = Game::from_snapshot(&serde_json::from_str::<Value>(snap).unwrap()).unwrap();
            let phase = phase_of(rec.fx().unwrap());
            assert_eq!(phase, game.gs.phase, "fx.state.phase vs snapshot phase (k={} t={})", rec.k, rec.t);
            *by_phase.entry(phase.name()).or_default() += 1;
            let bounds = rec.bounds();
            match &bounds {
                None => b_null += 1,
                Some(b) if b.entries.is_empty() => b_empty += 1,
                Some(b) => {
                    b_some += 1;
                    if b.entries.iter().any(|e| e.low != e.high) {
                        nondet += 1;
                    }
                }
            }
            let hand = game.gs.areas.hand();
            let down = hand.iter().filter(|c| c.facing == Facing::Back).count();
            if down > 0 {
                fd_any += 1;
                *fd_by_phase.entry(phase.name()).or_default() += 1;
                if bounds.as_ref().is_some_and(|b| !b.entries.is_empty()) {
                    fd_partial_scored += 1;
                }
                if down == hand.len() {
                    fd_all += 1;
                }
            }
            let mut out = [0.0f32; N_HONEST];
            hand_summary(&game, phase, bounds.as_ref(), &mut out).unwrap();
            if out[0] < 0.0 {
                neg_f0 += 1;
            }
            let mut counts = [0u32; 4];
            for c in game.gs.areas.deck().iter() {
                let su = c.base.as_ref().unwrap().suit.name();
                counts[balatro_native::types::SUITS.iter().position(|&x| x == su).unwrap()] += 1;
            }
            if counts.iter().any(|&n| (f64::from(n) / 13.0) as f32 != (0..n).fold(0.0f32, |a, _| a + (1.0f64 / 13.0) as f32)) {
                nep50_discriminating += 1;
            }
            let d = bits_diff(&out, &want);
            if !d.is_empty() {
                n_diff_records += 1;
                for (i, w, o) in d {
                    if diffs.len() < 200 {
                        diffs.push(format!("{name} k={} t={} hand_summary[{i}] recorded={w:?} ours={o:?}", rec.k, rec.t));
                    }
                }
            }
            n_file += 1;
        }
        println!("G1-B {name}: {n_file} records compared");
        total += n_file;
    }
    println!(
        "G1-B: {total} records, {n_diff_records} with differences; bounds null {b_null}, empty {b_empty}, non-empty {b_some} \
         (low != high in {nondet}); face-down card in hand {fd_any}, all face down {fd_all}; negative f[0] {neg_f0}; \
         snap_err {snap_errs}, no raw {no_raw}; by phase {by_phase:?}; face-down by phase {fd_by_phase:?}, with scored \
         combos {fd_partial_scored}; records where f32 suit accumulation != one rounding {nep50_discriminating}"
    );
    for d in diffs.iter().take(50) {
        println!("  {d}");
    }
    assert!(total > 0, "no records compared");
    assert_eq!(n_diff_records, 0, "hand_summary differences");
}

/// Flips the first `k` hand cards of a snapshot face down (`facing: "back"`).
fn face_down(snap: &str, k: Option<usize>) -> (Game, usize) {
    let mut v: Value = serde_json::from_str(snap).unwrap();
    let hand = v["areas"]["hand"].as_array_mut().expect("snapshot areas.hand");
    let n = k.unwrap_or(hand.len()).min(hand.len());
    for c in hand.iter_mut().take(n) {
        c["facing"] = Value::from("back");
    }
    (Game::from_snapshot(&v).unwrap(), n)
}

#[test]
fn b_face_down_variants() {
    let files = fixture_files();
    if files.is_empty() {
        println!("B face-down SKIPPED: no fixture files");
        return;
    }
    let (mut n_all, mut n_out, mut diffs) = (0u64, 0u64, Vec::<String>::new());
    for path in &files {
        let name = path.file_name().unwrap().to_string_lossy().to_string();
        for rec in FxReader::open(path).unwrap() {
            let (Some(snap), Some(want)) = (rec.snap(), rec.raw("hand_summary")) else { continue };
            let phase = phase_of(rec.fx().unwrap());
            let bounds = rec.bounds();
            let mut out = [0.0f32; N_HONEST];
            if let Some(b) = &bounds {
                // all face down in hand play: Python's bounds are (need, [])
                let (game, n) = face_down(snap, None);
                if n == 0 {
                    continue;
                }
                assert!(game.gs.areas.hand().iter().all(|c| c.facing == Facing::Back));
                let empty = Bounds { need: b.need.clone(), entries: vec![] };
                hand_summary(&game, phase, Some(&empty), &mut out).unwrap();
                let mut exp = want.clone();
                exp[0..28].fill(0.0);
                exp[46..60].fill(0.0);
                let m = -1.0f64 / b.need.to_f64().unwrap(); // |-1| and need < 2^53 here: exact as Python's int/int
                exp[0] = (if m < 3.0 { m } else { 3.0 }) as f32;
                exp[2] = 1.0;
                exp[26] = 1.0;
                exp[27] = 1.0;
                exp[60] = (n as f64 / 8.0) as f32;
                assert!(exp[0] < 0.0);
                for (i, w, o) in bits_diff(&out, &exp) {
                    diffs.push(format!("{name} k={} t={} all-down [{i}] expected={w:?} ours={o:?}", rec.k, rec.t));
                }
                n_all += 1;
            } else {
                let hand_len = Game::from_snapshot(&serde_json::from_str::<Value>(snap).unwrap()).unwrap().gs.areas.hand().len();
                if hand_len == 0 {
                    continue;
                }
                let k = 1 + (rec.t as usize % hand_len);
                let (game, _) = face_down(snap, Some(k));
                // cards already face down in the record stay so: count them all
                let n = game.gs.areas.hand().iter().filter(|c| c.facing == Facing::Back).count();
                hand_summary(&game, phase, None, &mut out).unwrap();
                let mut exp = want.clone();
                exp[60] = (n as f64 / 8.0) as f32;
                for (i, w, o) in bits_diff(&out, &exp) {
                    diffs.push(format!("{name} k={} t={} {k}-down outside hand play [{i}] expected={w:?} ours={o:?}", rec.k, rec.t));
                }
                n_out += 1;
            }
        }
    }
    println!("B face-down: {n_all} all-face-down hand-play variants, {n_out} outside-hand-play variants, {} differences", diffs.len());
    for d in diffs.iter().take(50) {
        println!("  {d}");
    }
    assert!(n_all > 0 && n_out > 0);
    assert!(diffs.is_empty());
}
