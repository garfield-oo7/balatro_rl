//! Piece D: the discard menu (G1-D) and the memo against the recorder's fixtures ($NOBS_FX_DIR, default
//! ~/jru/native_obs/data/fx1), and `keep_sets` against vectors from Python (`tests/data/d_keep_sets.json`, written
//! by `tests/test_native_D_keep_sets.py --write`).
//!
//! Run: `cargo test --release --test D_discard -- --nocapture --test-threads 1`.
//!
//! G1-D uses production `discard::best_low` (piece C's `bounds::Scorer` with `View::Discard`) by default.
//! TEST SCAFFOLDING: `scratch_best_low` and `scratch_structural_combos` below are an independent stand-in for
//! it, written before C landed from `rust_score.Scorer._init_api`/`low`/`_trial`/`_play` (`scripts/rust_score.py`)
//! and `hand_combos.structural_combos` (`:24-63`); `NOBS_D_SCRATCH_SCORER=1` runs G1-D on them. Both gave 0
//! differences (pieces/D.md).
#![allow(non_snake_case)]

use std::collections::BTreeMap;
use std::time::Instant;

use balatro_native::discard::{self, DiscardsLeftMemo, Gate, compute_discard_menu_with, keep_sets};
use balatro_native::fixtures::{FxReader, fixture_files};
use balatro_native::pyint::PyInt;
use balatro_native::types::{CardKey, ObsError, SUITS};
use jackdaw_core::action::Action;
use jackdaw_core::card::{Card, Facing};
use jackdaw_core::debug::SetField;
use jackdaw_core::game::Game;
use jackdaw_core::rng::RollBound;

// ---------------------------------------------------------------- scaffolding: the scratch scorer

const CHANCE_JOKERS: [&str; 6] = ["j_misprint", "j_bloodstone", "j_space", "j_business", "j_reserved_parking", "j_8_ball"];
const CHANCE_CARDS: [&str; 2] = ["m_lucky", "m_glass"];

fn key_of(c: &Card) -> CardKey {
    let b = c.base.as_ref().expect("playing card base");
    CardKey {
        sort_id: c.sort_id,
        rank_id: b.value.id(),
        suit: SUITS.iter().position(|s| *s == b.suit.name()).unwrap() as u8,
        nominal: b.value.nominal() as u8,
        face_down: c.facing == Facing::Back,
    }
}

fn by_nom(hand: &[CardKey], idx: &[usize]) -> Vec<usize> {
    let mut v = idx.to_vec();
    v.sort_by_key(|&i| std::cmp::Reverse(hand[i].nominal));
    v
}

fn sorted(mut v: Vec<usize>) -> Vec<usize> {
    v.sort_unstable();
    v
}

/// SCAFFOLDING: `hand_combos.structural_combos` (`scripts/hand_combos.py:24-63`).
fn scratch_structural_combos(hand: &[CardKey]) -> Vec<Vec<usize>> {
    let mut by_rank: Vec<(u8, Vec<usize>)> = Vec::new();
    let mut by_suit: Vec<(u8, Vec<usize>)> = Vec::new();
    for (i, c) in hand.iter().enumerate() {
        match by_rank.iter_mut().find(|(r, _)| *r == c.rank_id) {
            Some((_, v)) => v.push(i),
            None => by_rank.push((c.rank_id, vec![i])),
        }
        match by_suit.iter_mut().find(|(s, _)| *s == c.suit) {
            Some((_, v)) => v.push(i),
            None => by_suit.push((c.suit, vec![i])),
        }
    }
    let mut out: std::collections::BTreeSet<Vec<usize>> = Default::default();
    let mut groups = by_rank.clone();
    groups.sort_by_key(|(r, idx)| (std::cmp::Reverse(idx.len()), std::cmp::Reverse(*r)));
    for (_, idx) in &groups {
        let idx = by_nom(hand, idx);
        for k in [2, 3, 4] {
            if idx.len() >= k {
                out.insert(sorted(idx[..k].to_vec()));
            }
        }
    }
    let pairs: Vec<Vec<usize>> = groups.iter().filter(|(_, i)| i.len() >= 2).map(|(_, i)| by_nom(hand, i)[..2].to_vec()).collect();
    let trips: Vec<Vec<usize>> = groups.iter().filter(|(_, i)| i.len() >= 3).map(|(_, i)| by_nom(hand, i)[..3].to_vec()).collect();
    for a in 0..pairs.len() {
        for b in a + 1..pairs.len() {
            out.insert(sorted([pairs[a].clone(), pairs[b].clone()].concat()));
        }
    }
    for t in &trips {
        for p in &pairs {
            if hand[p[0]].rank_id != hand[t[0]].rank_id {
                out.insert(sorted([t.clone(), p.clone()].concat()));
            }
        }
    }
    let mut ranks: BTreeMap<u8, usize> = by_rank.iter().map(|(r, i)| (*r, by_nom(hand, i)[0])).collect();
    if let Some(&a) = ranks.get(&14) {
        ranks.insert(1, a);
    }
    for low in 1u8..11 {
        if (low..low + 5).all(|r| ranks.contains_key(&r)) {
            out.insert(sorted((low..low + 5).map(|r| ranks[&r]).collect()));
        }
    }
    for (_, idx) in &by_suit {
        if idx.len() >= 5 {
            out.insert(sorted(by_nom(hand, idx)[..5].to_vec()));
        }
    }
    let all: Vec<usize> = (0..hand.len()).collect();
    let top = by_nom(hand, &all);
    if !top.is_empty() {
        out.insert(vec![top[0]]);
        out.insert(sorted(top[..top.len().min(5)].to_vec()));
    }
    out.into_iter().collect()
}

fn se(e: jackdaw_core::game::StepError) -> ObsError {
    ObsError::Value(format!("{e:?}"))
}

/// SCAFFOLDING: `best_low(live, hand)` on the API route (`Scorer(live, hand=ids, view="discard")`).
fn scratch_best_low(game: &Game, ids: &[u32]) -> Result<PyInt, ObsError> {
    let mut board = game.clone();
    board.debug_set_hand(ids).map_err(se)?;
    let bkey = |g: &Game| g.gs.blind.as_ref().and_then(|b| b.key).map(|k| k.key());
    if bkey(&board) == Some("bl_hook") {
        board.debug_set_blind_disabled(true).map_err(se)?;
    }
    if bkey(&board) == Some("bl_final_bell") {
        board.debug_clear_forced_selection();
    }
    let tooth = bkey(&board) == Some("bl_tooth") && !board.gs.blind.as_ref().unwrap().disabled;
    let live_dollars = PyInt::from_f64(game.gs.dollars)?;
    let hand: Vec<CardKey> = board.gs.areas.hand().iter().map(key_of).collect();
    let deterministic = !board.gs.areas.jokers().iter().any(|j| CHANCE_JOKERS.contains(&j.center().key))
        && !board.gs.areas.hand().iter().any(|c| CHANCE_CARDS.contains(&c.center().key));
    let low_board = if deterministic {
        None
    } else {
        let mut b = board.clone();
        b.set_roll_bound(Some(RollBound::Low));
        Some(b)
    };
    let mut best: Option<PyInt> = None;
    for c in scratch_structural_combos(&hand) {
        let mut t = low_board.as_ref().unwrap_or(&board).clone();
        if tooth {
            t.debug_set(SetField::Money(live_dollars.add(&PyInt::from(c.len())).to_f64()?));
        }
        t.step(&Action::PlayHand(c.clone())).map_err(se)?;
        let total = t.gs.sim.last_score.as_ref().expect("last_score after a play").total;
        let v = PyInt::from_f64(total)?;
        best = Some(match best {
            None => v,
            Some(b) => b.py_max(v),
        });
    }
    best.ok_or_else(|| ObsError::Value("max() arg is an empty sequence".into()))
}

// ---------------------------------------------------------------- G1-D

fn is_run10(p: &std::path::Path) -> bool {
    p.file_name().unwrap().to_string_lossy().starts_with("run10")
}

#[test]
fn g1_d_fixtures() {
    let files: Vec<_> = fixture_files().into_iter().filter(|p| is_run10(p)).collect();
    if files.is_empty() {
        println!("G1-D SKIPPED: no run10 fixture files");
        return;
    }
    let real = !std::env::var("NOBS_D_SCRATCH_SCORER").is_ok_and(|v| v == "1");
    println!("G1-D scorer: {}", if real { "discard::best_low (piece C's Scorer)" } else { "SCAFFOLDING scratch_best_low" });
    let mut gates: BTreeMap<Gate, u64> = BTreeMap::new();
    let mut diffs: Vec<String> = Vec::new();
    let (mut total, mut drawn, mut seed_eq, mut arr_eq, mut nonzero_slots, mut skipped_no_snap) = (0u64, 0u64, 0u64, 0u64, 0u64, 0u64);
    let mut times: Vec<f64> = Vec::new();
    let mut cover: BTreeMap<&'static str, u64> = BTreeMap::new();
    for path in &files {
        let name = path.file_name().unwrap().to_string_lossy().to_string();
        let mut n_file = 0u64;
        for rec in FxReader::open(path).unwrap() {
            let Some(snap) = rec.snap() else {
                skipped_no_snap += 1;
                continue;
            };
            let (Some(p_rec), Some(r_rec)) = (rec.raw("menu_discard"), rec.raw("menu_discard_ratio")) else {
                panic!("{name} k={} t={}: no raw menu_discard", rec.k, rec.t);
            };
            let value: serde_json::Value = serde_json::from_str(snap).unwrap();
            let game = Game::from_snapshot(&value).unwrap();
            let table = rec.table().unwrap();
            let bounds = rec.bounds();
            let memo = DiscardsLeftMemo { value: rec.memo().map(PyInt::from) };
            let mut p = vec![0f32; p_rec.len()];
            let mut r = vec![0f32; r_rec.len()];
            let hands_before = cover.get("drawn hands scored").copied().unwrap_or(0);
            let t0 = Instant::now();
            let mut counted = |g: &Game, ids: &[u32]| {
                // branch coverage of the drawn hands (counted outside the timing-relevant work only by cheap reads)
                *cover.entry("drawn hands scored").or_default() += 1;
                if ids.len() < g.gs.areas.hand().len() {
                    *cover.entry("short draw (deck smaller than the discard)").or_default() += 1;
                }
                let bk = g.gs.blind.as_ref().and_then(|b| b.key).map(|k| k.key());
                if let Some(k @ ("bl_hook" | "bl_tooth" | "bl_final_bell")) = bk {
                    *cover.entry(k).or_default() += 1;
                }
                let chance_joker = g.gs.areas.jokers().iter().any(|j| CHANCE_JOKERS.contains(&j.center().key));
                let chance_card = ids.iter().any(|id| {
                    g.gs.areas.hand().iter().chain(g.gs.areas.deck().iter()).any(|c| c.sort_id == *id && CHANCE_CARDS.contains(&c.center().key))
                });
                if chance_joker || chance_card {
                    *cover.entry("non-deterministic board (low board)").or_default() += 1;
                }
                if real { discard::best_low(g, ids) } else { scratch_best_low(g, ids) }
            };
            let out = compute_discard_menu_with(&game, game.gs.phase, bounds.as_ref(), &table, 6, &memo, &mut p, &mut r, &mut counted);
            let dt = t0.elapsed().as_secs_f64();
            let (gate, seed) = out.unwrap_or_else(|e| panic!("{name} k={} t={}: {e}", rec.k, rec.t));
            if gate == Gate::Drawn {
                // keep sets scored vs skipped (no Discard slot in table[:A]): 6 scored hands per scored keep set
                let b = bounds.as_ref().unwrap();
                let mut be = &b.entries[0];
                for e in &b.entries[1..] {
                    if e.low > be.low {
                        be = e;
                    }
                }
                let keys: Vec<CardKey> = game.gs.areas.hand().iter().map(key_of).collect();
                let best: Vec<usize> = be.combo.iter().map(|&i| i as usize).collect();
                let n_keeps = keep_sets(&keys, &best).len() as u64;
                let scored = cover.get("drawn hands scored").copied().unwrap_or(0) - hands_before;
                assert_eq!(scored % 6, 0);
                *cover.entry("keep sets scored").or_default() += scored / 6;
                *cover.entry("keep sets skipped (no slot)").or_default() += n_keeps - scored / 6;
                if scored == 0 {
                    *cover.entry("drawn records with every keep skipped").or_default() += 1;
                }
            }
            *gates.entry(gate).or_default() += 1;
            if gate == Gate::FaceDown {
                let fd = game.gs.areas.hand().iter().filter(|c| c.facing == Facing::Back).count();
                println!(
                    "G1-D FaceDown gate: {name} k={} t={} ({fd} of {} hand cards face down, flags.facedown={})",
                    rec.k,
                    rec.t,
                    game.gs.areas.hand().len(),
                    rec.json["flags"]["facedown"]
                );
            }
            let tag = format!("{name} k={} t={}", rec.k, rec.t);
            if seed == rec.dseed() {
                seed_eq += 1;
            } else {
                diffs.push(format!("{tag}: seed ours={seed:?} recorded={:?} gate={gate:?}", rec.dseed()));
            }
            if seed.is_some() {
                drawn += 1;
                times.push(dt);
            }
            let mut same = true;
            for (key, ours, theirs) in [("menu_discard", &p, &p_rec), ("menu_discard_ratio", &r, &r_rec)] {
                for (i, (a, b)) in ours.iter().zip(theirs.iter()).enumerate() {
                    if a.to_bits() != b.to_bits() {
                        same = false;
                        if diffs.len() < 200 {
                            diffs.push(format!("{tag}: {key}[{i}] recorded={b:?} ours={a:?}"));
                        }
                    }
                }
            }
            if same {
                arr_eq += 1;
            }
            nonzero_slots += p_rec.iter().zip(&r_rec).filter(|(a, b)| **a != 0.0 || **b != 0.0).count() as u64;
            n_file += 1;
        }
        println!("G1-D {name}: {n_file} records");
        total += n_file;
    }
    times.sort_by(f64::total_cmp);
    let med = times.get(times.len() / 2).copied().unwrap_or(f64::NAN);
    let max = times.last().copied().unwrap_or(f64::NAN);
    println!("G1-D: {total} records (no snapshot: {skipped_no_snap}); drawn {drawn}; seed equal {seed_eq}/{total}; arrays bit-equal {arr_eq}/{total}; recorded non-zero slots {nonzero_slots}");
    println!("G1-D gates: {gates:?}");
    println!("G1-D drawn-hand coverage: {cover:?}");
    println!("G1-D time per drawn decision: median {:.3} ms, max {:.3} ms", med * 1e3, max * 1e3);
    for d in diffs.iter().take(50) {
        println!("  DIFF {d}");
    }
    assert!(diffs.is_empty(), "G1-D: {} differences", diffs.len());
    assert!(drawn > 0, "no drawn record");
}

/// The memo's update (`hand_features.py:317-322`) replayed over every fixture file: record t's `fx.memo` equals
/// record t-1's after `before_step(game_{t-1}, table_{t-1}[a_t])` (a reset sets None).
#[test]
#[allow(clippy::type_complexity)]
fn memo_replay() {
    let files = fixture_files();
    if files.is_empty() {
        println!("memo SKIPPED: no fixture files");
        return;
    }
    let (mut n, mut plays, mut bad) = (0u64, 0u64, Vec::<String>::new());
    let mut values: BTreeMap<String, u64> = BTreeMap::new();
    for path in &files {
        let name = path.file_name().unwrap().to_string_lossy().to_string();
        let mut prev: Option<(u64, Option<Game>, Vec<balatro_native::types::TableEntry>, Option<i64>)> = None;
        for rec in FxReader::open(path).unwrap() {
            let want = rec.memo();
            *values.entry(match want { None => "None".into(), Some(v) if v > 0 => "positive".into(), Some(v) => format!("{v}") }).or_default() += 1;
            let got = if rec.t == 0 {
                None
            } else {
                let (k, g, table, pv) = prev.take().expect("a step record follows a record of the same game");
                assert_eq!(k, rec.k);
                let mut m = DiscardsLeftMemo { value: pv.map(PyInt::from) };
                let a = rec.a.unwrap();
                if a < table.len() {
                    if table[a].action_type == discard::PLAY_HAND_TYPE {
                        plays += 1;
                    }
                    m.before_step(g.as_ref().expect("previous snapshot"), &table[a]).unwrap();
                }
                m.value.map(|v| v.as_i128().and_then(|x| i64::try_from(x).ok()).expect("small memo"))
            };
            if got != want {
                bad.push(format!("{name} k={} t={}: ours={got:?} recorded={want:?}", rec.k, rec.t));
            }
            let g = rec.snap().map(|s| Game::from_snapshot(&serde_json::from_str(s).unwrap()).unwrap());
            prev = Some((rec.k, g, rec.table().unwrap_or_default(), want));
            n += 1;
        }
    }
    println!("memo: {n} records, {plays} PlayHand steps replayed, {} differences; recorded values {values:?}", bad.len());
    for b in bad.iter().take(20) {
        println!("  DIFF {b}");
    }
    assert!(bad.is_empty());
}

// ---------------------------------------------------------------- keep_sets vs Python

#[test]
fn keep_sets_python_vectors() {
    let path = concat!(env!("CARGO_MANIFEST_DIR"), "/tests/data/d_keep_sets.json");
    let v: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(path).expect("d_keep_sets.json")).unwrap();
    let cases = v["cases"].as_array().unwrap();
    let mut bad = 0;
    for (ci, c) in cases.iter().enumerate() {
        let hand: Vec<CardKey> = c["hand"]
            .as_array()
            .unwrap()
            .iter()
            .map(|x| CardKey {
                sort_id: 0,
                rank_id: x[0].as_u64().unwrap() as u8,
                suit: x[1].as_u64().unwrap() as u8,
                nominal: x[2].as_u64().unwrap() as u8,
                face_down: false,
            })
            .collect();
        let best: Vec<usize> = c["best"].as_array().unwrap().iter().map(|x| x.as_u64().unwrap() as usize).collect();
        let want: Vec<Vec<usize>> = c["keep"].as_array().unwrap().iter().map(|k| k.as_array().unwrap().iter().map(|x| x.as_u64().unwrap() as usize).collect()).collect();
        let got = keep_sets(&hand, &best);
        if got != want {
            bad += 1;
            if bad <= 10 {
                println!("keep_sets case {ci}: hand {:?} best {best:?}\n  ours {got:?}\n  python {want:?}", c["hand"]);
            }
        }
    }
    println!("keep_sets: {} cases, {bad} differences", cases.len());
    assert_eq!(bad, 0);
    assert!(cases.len() >= 1000);
}
