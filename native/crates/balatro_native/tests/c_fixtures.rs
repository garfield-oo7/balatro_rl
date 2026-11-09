//! G1-C: `score_bounds` and the three honest menus against the recorder's fixtures ($NOBS_FX_DIR, default
//! ~/jru/native_obs/data/fx1). Every record is computed twice: on the game imported from `fx.snap` (the snapshot
//! route) and on the live game of a replay from the reset seed with the recorded table entries (piece A's
//! `BaseEnv`, as A-replay), so a difference caused by the snapshot import (it rebuilds the runtime) shows apart.
//! Run: `cargo test --release --test c_fixtures -- --nocapture --test-threads 1`.
use std::collections::BTreeMap;
use std::time::Instant;

use balatro_native::bounds::{Route, Scorer, score_bounds};
use balatro_native::env::BaseEnv;
use balatro_native::fixtures::{FxReader, fixture_files};
use balatro_native::menus::compute_honest_menus;
use balatro_native::nprng::NpRng;
use balatro_native::types::{Bounds, TableEntry, View};
use jackdaw_core::game::Game;

fn show(b: &Option<Bounds>) -> String {
    match b {
        None => "None".into(),
        Some(b) => format!(
            "need {} [{}]",
            b.need,
            b.entries.iter().map(|e| format!("{:?}:{}/{}/{}", e.combo, e.low, e.high, e.low_type)).collect::<Vec<_>>().join(", ")
        ),
    }
}

/// Field-level description of the first differences between two bounds lists.
fn diff_bounds(want: &Option<Bounds>, got: &Option<Bounds>) -> String {
    match (want, got) {
        (Some(w), Some(g)) => {
            let mut out = Vec::new();
            if w.need != g.need {
                out.push(format!("need recorded {} ours {}", w.need, g.need));
            }
            if w.entries.len() != g.entries.len() {
                out.push(format!("{} entries recorded, {} ours", w.entries.len(), g.entries.len()));
            }
            for (a, b) in w.entries.iter().zip(&g.entries) {
                if a != b {
                    out.push(format!(
                        "combo {:?} recorded low/high/type {}/{}/{} ours {:?} {}/{}/{}",
                        a.combo, a.low, a.high, a.low_type, b.combo, b.low, b.high, b.low_type
                    ));
                }
            }
            out.join("; ")
        }
        _ => format!("recorded {} ours {}", show(want), show(got)),
    }
}

#[derive(Default, Debug)]
struct Counts {
    records: u64,
    bounds_some: u64,
    entries: u64,
    det: u64,
    nondet: u64,
    facedown: u64,
    facedown_nondet: u64,
    dict_route: u64,
    blinds: BTreeMap<String, u64>,
    snap_diff: u64,
    live_diff: u64,
    menu_records: u64,
    menu_diff: u64,
    err: u64,
}

#[test]
fn g1_c_bounds_and_menus() {
    let files = fixture_files();
    if files.is_empty() {
        println!("G1-C SKIPPED: no fixture files");
        return;
    }
    let mut c = Counts::default();
    let mut diffs: Vec<String> = Vec::new();
    let mut times_ns: Vec<u128> = Vec::new();
    for path in &files {
        let name = path.file_name().unwrap().to_string_lossy().to_string();
        let reader = FxReader::open(path).unwrap();
        let a_size = if reader.header["header"]["env"] == "run10" { 640 } else { 500 };
        let prefix = reader.header["header"]["prefix"].as_str().unwrap_or("NOBS").to_owned();
        let mut env = BaseEnv::with_rng(&prefix, 600, NpRng::default_rng(0));
        let mut prev_table: Vec<TableEntry> = Vec::new();
        let mut n_file = 0u64;
        for rec in reader {
            let at = format!("{name} k={} t={}", rec.k, rec.t);
            // replay (A-replay pattern)
            if rec.t == 0 {
                env.reset(if rec.chain_reset { None } else { Some(rec.seed.unwrap()) }).unwrap();
            } else {
                let a = rec.a.unwrap();
                if a < prev_table.len() {
                    env.step(&prev_table[a]).unwrap();
                }
            }
            prev_table = rec.table().unwrap_or_default();
            let Some(snap) = rec.snap() else { continue };
            c.records += 1;
            n_file += 1;
            let want = rec.bounds();
            let flags = &rec.json["flags"];
            // snapshot route
            let sgame = Game::from_snapshot(&serde_json::from_str(snap).unwrap()).unwrap();
            let got_snap = match score_bounds(&sgame, sgame.gs.phase) {
                Ok(b) => b,
                Err(e) => {
                    c.err += 1;
                    diffs.push(format!("{at}: snapshot route error {e:?}"));
                    continue;
                }
            };
            // live route (timed)
            let lgame = env.game().unwrap();
            let t0 = Instant::now();
            let got_live = score_bounds(lgame, lgame.gs.phase);
            let dt = t0.elapsed().as_nanos();
            let got_live = match got_live {
                Ok(b) => b,
                Err(e) => {
                    c.err += 1;
                    diffs.push(format!("{at}: live route error {e:?}"));
                    continue;
                }
            };
            if want.is_some() {
                times_ns.push(dt);
                c.bounds_some += 1;
                c.entries += want.as_ref().unwrap().entries.len() as u64;
                let fd = flags["facedown"].as_bool().unwrap_or(false);
                let any_up = lgame.gs.areas.hand().iter().any(|x| x.facing == jackdaw_core::card::Facing::Front);
                if any_up {
                    let sc = Scorer::new(lgame, View::Honest, None).unwrap();
                    if sc.deterministic() { c.det += 1 } else { c.nondet += 1 }
                    if sc.route() == Route::Dict {
                        c.dict_route += 1;
                    }
                    if fd && !sc.deterministic() {
                        c.facedown_nondet += 1;
                    }
                    if flags.get("det").and_then(|v| v.as_bool()) != Some(sc.deterministic()) {
                        diffs.push(format!("{at}: det flag recorded {} ours {}", flags["det"], sc.deterministic()));
                    }
                }
                if fd {
                    c.facedown += 1;
                }
                if let Some(bk) = flags.get("blind").and_then(|v| v.as_str()) {
                    *c.blinds.entry(bk.to_owned()).or_default() += 1;
                }
            }
            if got_snap != want {
                c.snap_diff += 1;
                diffs.push(format!("{at}: SNAPSHOT route facedown={} det={}: {}", flags["facedown"], flags["det"], diff_bounds(&want, &got_snap)));
            }
            if got_live != want {
                c.live_diff += 1;
                diffs.push(format!("{at}: LIVE route facedown={} det={}: {}", flags["facedown"], flags["det"], diff_bounds(&want, &got_live)));
            }
            // menus from fx.table and our (live) bounds, against the recorded raw arrays
            if let (Some(rm), Some(rh), Some(rd)) = (rec.raw("menu"), rec.raw("menu_high"), rec.raw("menu_hidden")) {
                assert_eq!(rm.len(), a_size, "{at}: menu length");
                let table = rec.table().unwrap();
                let (mut lo, mut hi, mut hd) = (vec![0f32; a_size], vec![0f32; a_size], vec![0f32; a_size]);
                compute_honest_menus(&table, got_live.as_ref(), lgame, &mut lo, &mut hi, &mut hd).unwrap();
                c.menu_records += 1;
                for (key, ours, theirs) in [("menu", &lo, &rm), ("menu_high", &hi, &rh), ("menu_hidden", &hd, &rd)] {
                    let bad: Vec<usize> = (0..a_size).filter(|&i| ours[i].to_bits() != theirs[i].to_bits()).collect();
                    if !bad.is_empty() {
                        c.menu_diff += 1;
                        let i = bad[0];
                        diffs.push(format!(
                            "{at}: {key} differs at {} slots, first [{i}] recorded {} ours {}",
                            bad.len(),
                            theirs[i],
                            ours[i]
                        ));
                    }
                }
            }
        }
        println!("G1-C {name}: {n_file} records");
    }
    times_ns.sort_unstable();
    let pct = |p: f64| times_ns.get(((times_ns.len() as f64 - 1.0) * p).round() as usize).copied().unwrap_or(0) as f64 / 1e3;
    println!("G1-C counts: {c:?}");
    println!(
        "G1-C score_bounds time per hand-play record (live game, release): median {:.1} us, p90 {:.1} us, max {:.1} us over {}",
        pct(0.5),
        pct(0.9),
        pct(1.0),
        times_ns.len()
    );
    for d in diffs.iter().take(80) {
        println!("  DIFF {d}");
    }
    println!("G1-C: {} difference lines", diffs.len());
    assert!(c.records > 0);
    assert!(diffs.is_empty(), "{} differences", diffs.len());
}
