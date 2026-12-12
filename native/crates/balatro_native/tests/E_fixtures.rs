//! G1-E: the action table, the table RNG and both masks against every record of the fixture files
//! ($NOBS_FX_DIR, default ~/jru/native_obs/data/fx1). Run:
//! `NOBS_FX_DIR=... cargo test --release --test E_fixtures -- --nocapture --test-threads 1`.
//! With no fixture files the tests print SKIPPED and a count of 0.
//!
//! Per record: the game from `fx.snap`, its vanilla mask, the RNG before the enumeration (a seeded reset:
//! `default_rng(seed)`; anything else: the previous record's `fx.np_rng`), then `table::enumerate` compared with
//! `fx.table` entry for entry, the RNG after with `fx.np_rng` (state, inc, buffered u32), the prefix mask with
//! `fx.base_mask`, `table::wrapper_mask` with `raw_mask`. An episode-end record (term or trunc): Python builds no
//! table, so the table must be empty, the RNG unchanged and `raw_mask` the recorder's `zeros(1)`.
#![allow(non_snake_case)]

use std::collections::BTreeMap;
use std::time::Instant;

use balatro_native::env::prefix_mask;
use balatro_native::fixtures::{FxReader, fixture_files};
use balatro_native::nprng::{NpRng, NpRngState};
use balatro_native::table::{self, is_idle};
use balatro_native::types::TableEntry;
use jackdaw_core::area::AreaId;
use jackdaw_core::game::Game;
use jackdaw_core::state::Phase;
use jackdaw_env::mask::{ActionMask, Legality};

fn actions_for(name: &str) -> usize {
    if name.starts_with("run07") {
        500
    } else if name.starts_with("run10") {
        640
    } else {
        panic!("unknown fixture file {name}")
    }
}

fn game_of(snap: &str) -> Game {
    let value: serde_json::Value = serde_json::from_str(snap).unwrap();
    Game::from_snapshot(&value).unwrap()
}

fn fmt_entry(e: Option<&TableEntry>) -> String {
    e.map_or("-".into(), |e| format!("({}, {:?}, {:?})", e.action_type, e.entity, e.cards))
}

#[derive(Default, Debug)]
struct Counts {
    records: u64,
    compared: u64,
    terminal: u64,
    snap_err: u64,
    entries: u64,
    per_type_subsample_records: u64,
    per_type_subsample_draws: u64,
    whole_table_subsample: u64,
    rng_moved: u64,
    idle_only_fallback: u64,
    bell: u64,
    bell_forced_mismatch: u64,
    aura_records: u64,
    aura_entries: u64,
    targeting_records: u64,
    targeting_entries: u64,
    empty_selection_entries: u64,
    hand_9plus: u64,
    seeded_resets: u64,
    chain_resets: u64,
}

#[test]
fn g1_e_table_rng_masks() {
    let files = fixture_files();
    if files.is_empty() {
        println!("G1-E SKIPPED: no fixture files (0 records compared)");
        return;
    }
    let mut c = Counts::default();
    let mut diffs: Vec<String> = Vec::new();
    let mut by_type: BTreeMap<u8, u64> = BTreeMap::new();
    let note = |diffs: &mut Vec<String>, s: String| {
        if diffs.len() < 100 {
            diffs.push(s);
        } else {
            diffs.push(String::new());
        }
    };
    for path in &files {
        let name = path.file_name().unwrap().to_string_lossy().to_string();
        let a = actions_for(&name);
        let mut prev_rng: Option<NpRngState> = None;
        let mut n_file = 0u64;
        let mut overflow_file = 0u64;
        for rec in FxReader::open(path).unwrap() {
            c.records += 1;
            let at = format!("{name} k={} t={}", rec.k, rec.t);
            let before = if let Some(s) = rec.seed {
                assert_eq!(rec.t, 0, "{at}: a seed on a step record");
                c.seeded_resets += 1;
                NpRng::default_rng(s).state()
            } else {
                if rec.chain_reset {
                    c.chain_resets += 1;
                }
                prev_rng.unwrap_or_else(|| panic!("{at}: the first record of a file must be a seeded reset"))
            };
            let after = rec.np_rng().unwrap_or_else(|| panic!("{at}: no fx.np_rng"));
            prev_rng = Some(after);
            let rec_table = rec.table().unwrap_or_else(|| panic!("{at}: no fx.table"));
            let flags = &rec.json["flags"];
            let sub: Vec<(u64, u64)> = flags["subsample"]
                .as_array()
                .map(|v| v.iter().map(|p| (p[0].as_u64().unwrap(), p[1].as_u64().unwrap())).collect())
                .unwrap_or_default();

            if rec.term || rec.trunc {
                c.terminal += 1;
                if !rec_table.is_empty() {
                    note(&mut diffs, format!("{at}: terminal record with a table of {}", rec_table.len()));
                }
                if after != before {
                    note(&mut diffs, format!("{at}: terminal record moved the RNG"));
                }
                if rec.raw_mask(8) != Some(vec![false; 8]) {
                    note(&mut diffs, format!("{at}: terminal raw_mask not zeros(1)"));
                }
                continue;
            }
            let Some(snap) = rec.snap() else {
                assert!(rec.snap_err().is_some(), "{at}: neither snap nor snap_err");
                c.snap_err += 1;
                continue;
            };
            let game = game_of(snap);
            let mask = ActionMask::of(&game, Legality::Vanilla);
            let mut rng = NpRng::from_state(before);
            let table = table::enumerate(&game, &mask, game.gs.phase, &mut rng, a, false).expect("enumerate");
            c.compared += 1;
            n_file += 1;

            // table
            if table != rec_table {
                let i = table.iter().zip(&rec_table).position(|(x, y)| x != y).unwrap_or(table.len().min(rec_table.len()));
                note(&mut diffs, format!(
                    "{at}: table differs (ours {} entries, recorded {}); first at {i}: ours {} recorded {}",
                    table.len(), rec_table.len(), fmt_entry(table.get(i)), fmt_entry(rec_table.get(i))));
            }
            // RNG after
            if rng.state() != after {
                note(&mut diffs, format!("{at}: RNG after differs: ours {:?} recorded {after:?}", rng.state()));
            }
            // base prefix mask
            let base = prefix_mask(table.len(), a);
            let rec_base = rec.base_mask().unwrap();
            if base != rec_base {
                note(&mut diffs, format!("{at}: base mask differs (len ours {} recorded {})", base.len(), rec_base.len()));
            }
            // forced card: the snapshot's mask vs the recorded last_mask.forced_card
            let fx_forced = rec.forced_card();
            if mask.forced_card != fx_forced {
                c.bell_forced_mismatch += 1;
                note(&mut diffs, format!("{at}: forced card from the snapshot {:?}, recorded {fx_forced:?}", mask.forced_card));
            }
            // wrapper mask (with the recorded forced card)
            let wm = table::wrapper_mask(&table, fx_forced, a, &table::consumable_maxes(&game));
            let rm = rec.raw_mask(a).unwrap();
            if wm != rm {
                let i = wm.iter().zip(&rm).position(|(x, y)| x != y).unwrap();
                note(&mut diffs, format!("{at}: wrapper mask differs first at {i}: ours {} recorded {}", wm[i], rm[i]));
            }
            if table::wrapper_mask(&table, mask.forced_card, a, &table::consumable_maxes(&game)) != wm {
                note(&mut diffs, format!("{at}: wrapper mask with the snapshot's forced card differs"));
            }

            // coverage counts
            c.entries += table.len() as u64;
            for e in &table {
                *by_type.entry(e.action_type).or_default() += 1;
            }
            if rng.state() != before {
                c.rng_moved += 1;
            }
            let draws218 = sub.iter().filter(|p| p.1 == 218).count() as u64;
            if draws218 > 0 {
                c.per_type_subsample_records += 1;
                c.per_type_subsample_draws += draws218;
            }
            if sub.iter().any(|p| p.1 as usize == a) {
                c.whole_table_subsample += 1;
                overflow_file += 1;
            }
            if (rng.state() != before) != !sub.is_empty() {
                note(&mut diffs, format!("{at}: RNG moved = {} but flags.subsample = {sub:?}", rng.state() != before));
            }
            if game.gs.phase == Phase::SelectingHand && game.gs.areas.hand().len() >= 9 {
                c.hand_9plus += 1;
            }
            if !table.is_empty() && table.iter().all(|e| is_idle(e.action_type)) {
                c.idle_only_fallback += 1;
            }
            if fx_forced.is_some() {
                c.bell += 1;
            }
            let (mut aura, mut targ) = (0u64, 0u64);
            for e in &table {
                let area = match e.action_type {
                    11 => AreaId::Consumables,
                    14 => AreaId::PackCards,
                    _ => continue,
                };
                let Some(cards) = &e.cards else { continue };
                if cards.is_empty() {
                    c.empty_selection_entries += 1;
                }
                let card = game.gs.areas.get(area).get(e.entity.unwrap() as usize).unwrap();
                if card.center.key() == "c_aura" {
                    aura += 1;
                } else {
                    targ += 1;
                }
            }
            if aura > 0 {
                c.aura_records += 1;
                c.aura_entries += aura;
            }
            if targ > 0 {
                c.targeting_records += 1;
                c.targeting_entries += targ;
            }
        }
        println!("G1-E {name}: {n_file} records compared (A = {a}), {overflow_file} whole-table overflows");
    }
    println!("G1-E counts: {c:#?}");
    println!("G1-E entries by type: {by_type:?}");
    let n = diffs.len();
    for d in diffs.iter().filter(|d| !d.is_empty()) {
        println!("DIFF {d}");
    }
    println!("G1-E: {} records, {} compared, {n} differences", c.records, c.compared);
    assert_eq!(n, 0, "G1-E differences");
    assert!(c.compared > 0);
}

/// Median time of one `enumerate` on an 8-card `selecting_hand` fixture state (no RNG draw: 218 + 218 combos).
#[test]
fn speed_enumerate_8_cards() {
    let files = fixture_files();
    if files.is_empty() {
        println!("speed SKIPPED: no fixture files");
        return;
    }
    for path in &files {
        let name = path.file_name().unwrap().to_string_lossy().to_string();
        let a = actions_for(&name);
        for rec in FxReader::open(path).unwrap() {
            if rec.term || rec.trunc {
                continue;
            }
            let Some(snap) = rec.snap() else { continue };
            let game = game_of(snap);
            if game.gs.phase != Phase::SelectingHand || game.gs.areas.hand().len() != 8 {
                continue;
            }
            let mask = ActionMask::of(&game, Legality::Vanilla);
            let rng0 = NpRng::default_rng(1);
            let mut times = Vec::with_capacity(5000);
            let mut len = 0;
            for _ in 0..5000 {
                let mut rng = rng0.clone();
                let t0 = Instant::now();
                let table = table::enumerate(&game, &mask, game.gs.phase, &mut rng, a, false).unwrap();
                times.push(t0.elapsed().as_nanos());
                len = std::hint::black_box(table).len();
            }
            times.sort_unstable();
            let mask_t0 = Instant::now();
            for _ in 0..1000 {
                std::hint::black_box(ActionMask::of(&game, Legality::Vanilla));
            }
            let mask_ns = mask_t0.elapsed().as_nanos() / 1000;
            println!(
                "speed {name} k={} t={}: 8-card hand, table {len} entries: enumerate median {} ns, p10 {} ns, p90 {} ns \
                 (5000 calls); ActionMask::of mean {mask_ns} ns",
                rec.k, rec.t, times[2500], times[500], times[4500]
            );
            return;
        }
    }
    panic!("no 8-card selecting_hand record");
}
