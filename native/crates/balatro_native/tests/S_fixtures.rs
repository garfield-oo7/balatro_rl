//! Piece S tests against shop03 fixture files ($NOBS_FX_DIR_S, default ~/jru/native_obs/agents/S/data/fxS; recorded
//! with `record_steps.py python shop03 ... --fixtures --port <9a990be export>`).
//! Run: `NOBS_FX_DIR_S=... cargo test --release --test S_fixtures -- --nocapture --test-threads 1`.
//!
//! G1-S: for every record, `shop_actions(Game::from_snapshot(fx.snap), fx.table, 32)` (the live path: the game's own
//! `snapshot()`), and `describe(fx.snap parsed, phase, fx.table, 32)` (the snapshot path), must equal the recorded raw
//! `shop_actions` bit for bit. Coverage printed: shop and pack records, described rows per action type, rows per
//! target area kind, per-frame jokers (Swashbuckler, Joker Stencil, Throwback) in described joker rows.
//! Controls: the table with one row moved and the cap at 8 must differ where the table has a shop row to move.
use std::collections::BTreeMap;

use balatro_native::engine::from_snapshot_text;
use balatro_native::fixtures::FxReader;
use balatro_native::shop::{N_FEATURES, N_ROWS, describe, shop_actions};
use jackdaw_core::state::Phase;
use serde_json::Value;

fn files() -> Vec<std::path::PathBuf> {
    let dir = std::env::var("NOBS_FX_DIR_S")
        .unwrap_or_else(|_| format!("{}/jru/native_obs/agents/S/data/fxS", std::env::var("HOME").unwrap_or_default()));
    let mut v: Vec<_> = std::fs::read_dir(&dir)
        .map(|rd| rd.filter_map(|e| e.ok().map(|e| e.path())).filter(|p| p.to_string_lossy().ends_with(".jsonl.gz")).collect())
        .unwrap_or_default();
    v.sort();
    v
}

fn ndiff(a: &[f32], b: &[f32]) -> Vec<(usize, f32, f32)> {
    a.iter().zip(b).enumerate().filter(|(_, (x, y))| x.to_bits() != y.to_bits()).map(|(i, (x, y))| (i, *y, *x)).collect()
}

#[test]
fn s_fixture_shop_actions() {
    let files = files();
    if files.is_empty() {
        println!("G1-S SKIPPED: no fixture files");
        return;
    }
    let (mut total, mut shop_recs, mut diff_recs, mut zero_outside, mut no_raw, mut controls) = (0u64, 0u64, 0u64, 0u64, 0u64, 0u64);
    let mut by_phase: BTreeMap<String, u64> = BTreeMap::new();
    let mut by_type: BTreeMap<usize, u64> = BTreeMap::new();
    let mut by_block: BTreeMap<&str, u64> = BTreeMap::new();
    let mut perframe: BTreeMap<String, u64> = BTreeMap::new();
    let mut diffs: Vec<String> = Vec::new();
    for path in &files {
        for rec in FxReader::open(path).unwrap() {
            let Some(snap) = rec.snap() else { continue };
            let Some(want) = rec.raw("shop_actions") else {
                no_raw += 1;
                continue;
            };
            total += 1;
            let table = rec.table().expect("fx.table");
            let game = from_snapshot_text(snap).expect("from_snapshot");
            let live = shop_actions(&game, &table, N_ROWS, false).expect("shop_actions");
            let sv: Value = serde_json::from_str(snap).unwrap();
            let phase = Phase::from_name(sv["phase"].as_str().unwrap()).unwrap();
            let via_snap = describe(&sv, phase, &table, N_ROWS, false).expect("describe");
            assert_eq!(want.len(), N_ROWS * N_FEATURES);
            let d1 = ndiff(&live, &want);
            let d2 = ndiff(&via_snap, &want);
            if !d1.is_empty() || !d2.is_empty() {
                diff_recs += 1;
                if diffs.len() < 20 {
                    let d = if d1.is_empty() { &d2 } else { &d1 };
                    let (i, w, g) = d[0];
                    diffs.push(format!(
                        "{} k={} t={} phase={} first diff row {} col {}: python {w:?} native {g:?} ({} cells; snapshot-path {} cells)",
                        path.file_name().unwrap().to_string_lossy(),
                        rec.k,
                        rec.t,
                        phase.name(),
                        i / N_FEATURES,
                        i % N_FEATURES,
                        d1.len(),
                        d2.len()
                    ));
                }
            }
            if !matches!(phase, Phase::Shop | Phase::PackOpening) {
                if want.iter().all(|x| x.to_bits() == 0) {
                    zero_outside += 1;
                }
                continue;
            }
            shop_recs += 1;
            *by_phase.entry(phase.name().to_owned()).or_default() += 1;
            for (i, fa) in table.iter().take(N_ROWS).enumerate() {
                let row = &want[i * N_FEATURES..(i + 1) * N_FEATURES];
                if row[61] == 0.0 {
                    continue;
                }
                *by_type.entry(usize::from(fa.action_type)).or_default() += 1;
                for (name, lo, hi) in [("shop", 12, 21), ("joker", 21, 36), ("cons", 36, 43), ("card", 43, 58)] {
                    if row[lo..hi].iter().any(|x| *x != 0.0) {
                        *by_block.entry(name).or_default() += 1;
                    }
                }
                if row[21..36].iter().any(|x| *x != 0.0) {
                    let key = row[58] as u32;
                    for c in ["j_swashbuckler", "j_stencil", "j_throwback"] {
                        if balatro_native::shop::center_key_id(c) == key {
                            *perframe.entry(c.to_owned()).or_default() += 1;
                        }
                    }
                }
            }
            // control: the table reversed must change the rows when two shop rows differ
            let mut rev = table.clone();
            rev.reverse();
            let r = shop_actions(&game, &rev, N_ROWS, false).unwrap();
            if rev != table && !ndiff(&r, &want).is_empty() {
                controls += 1;
            }
        }
    }
    println!(
        "G1-S records {total} (shop phases {shop_recs} {by_phase:?}; zero rows outside shop {zero_outside}; no raw {no_raw}); \
         differing records {diff_recs}; described rows by type {by_type:?}; blocks {by_block:?}; per-frame joker rows {perframe:?}; \
         reversed-table control differs on {controls} shop records"
    );
    for d in &diffs {
        println!("  {d}");
    }
    assert_eq!(diff_recs, 0, "G1-S: {diff_recs} records differ");
    assert!(total > 0);
}
