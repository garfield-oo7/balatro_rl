//! A-fixture and A-replay against the recorder's fixture files ($NOBS_FX_DIR, default ~/jru/native_obs/data/fx1).
//! Run: `NOBS_FX_DIR=... cargo test --release --test base_fixtures -- --nocapture`. With no fixture files the
//! tests print SKIPPED (they do not pass silently in the report: the count printed is 0).
use balatro_native::engine;
use balatro_native::env::{BaseEnv, BaseObs, encode_base};
use balatro_native::fixtures::{FxReader, fixture_files};
use balatro_native::nprng::NpRng;
use balatro_native::types::{ENTITY_KEYS, TableEntry};
use jackdaw_env::observation::{D_PLAYING_CARD, Encoder};

/// `global` columns ObsCompat or the [232] fix may change (wrappers.md 2.2; brief: 6-9, 13, 14, 18-21, 122-133,
/// 226, 232, 234).
fn excluded(c: usize) -> bool {
    matches!(c, 6..=9 | 13 | 14 | 18..=21 | 122..=133 | 226 | 232 | 234)
}

/// The v1 features jackdaw 1.3.0's player view changed (upgrade 17 Dec 2026,
/// notes/decisions/upstream/jackdaw_130/repin.md; jackdaw-env `observation.rs` module doc, "Player view"). The fx1
/// fixtures were recorded on 0.2.3, so these differ by design: the discard histogram `global[159:211]`, the draw
/// proximity `global[227:229]`, the draw outs `global[230:232]`, a playing card's times played (column 11), and a Stone
/// card's rank, suit, rank chips and face flag (columns 0, 1, 2, 8). `col` is the global index or the card row's column.
fn changed_in_130(key: &str, col: usize, stone_row: bool) -> bool {
    match key {
        "global" => matches!(col, 159..=210 | 227 | 228 | 230 | 231),
        "hand_card" | "pack_card" => col == 11 || (stone_row && matches!(col, 0 | 1 | 2 | 8)),
        _ => false,
    }
}

#[test]
fn a_fixture_base_encoder() {
    let files = fixture_files();
    if files.is_empty() {
        println!("A-fixture SKIPPED: no fixture files");
        return;
    }
    let mut total = 0u64;
    let mut diffs: Vec<String> = Vec::new();
    let mut excl_diffs = std::collections::BTreeMap::<usize, u64>::new();
    let mut v130_diffs = std::collections::BTreeMap::<String, u64>::new();
    let mut snap_errs = 0u64;
    let mut no_raw = 0u64;
    let mut checked_roundtrip = false;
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
            let Some(glob_rec) = rec.raw("global") else {
                no_raw += 1;
                continue;
            };
            let value: serde_json::Value = serde_json::from_str(snap).unwrap();
            let game = jackdaw_core::game::Game::from_snapshot(&value).unwrap();
            if !checked_roundtrip {
                // "compute it the same way": digest of the recorded snapshot == digest of the imported game's export
                assert_eq!(jackdaw_core::canon::digest(&value), engine::state_hash(&game), "snapshot round trip digest");
                checked_roundtrip = true;
            }
            let mut enc = Encoder::new();
            let mut obs = BaseObs::default();
            encode_base(&mut enc, &game, &mut obs);
            let areas = &game.gs.areas;
            let mut cmp = |key: &str, ours: &[f32], rec_v: &[f32], is_global: bool| {
                assert_eq!(ours.len(), rec_v.len(), "{key} length");
                let stones: Vec<bool> = match key {
                    "hand_card" => areas.hand().iter().map(|c| c.is_stone()).collect(),
                    "pack_card" => areas.pack_cards().iter().map(|c| c.is_stone()).collect(),
                    _ => Vec::new(),
                };
                for (i, (a, b)) in ours.iter().zip(rec_v).enumerate() {
                    if a.to_bits() != b.to_bits() {
                        let (col, stone) = if key.ends_with("_card") {
                            (i % D_PLAYING_CARD, stones.get(i / D_PLAYING_CARD).copied().unwrap_or(false))
                        } else {
                            (i, false)
                        };
                        if is_global && excluded(i) {
                            *excl_diffs.entry(i).or_default() += 1;
                        } else if changed_in_130(key, col, stone) {
                            *v130_diffs.entry(format!("{key}[{col}]{}", if stone { " stone" } else { "" })).or_default() += 1;
                        } else if diffs.len() < 200 {
                            diffs.push(format!("{name} k={} t={} {key}[{i}] recorded={b:?} ours={a:?}", rec.k, rec.t));
                        } else {
                            diffs.push(String::new());
                        }
                    }
                }
            };
            cmp("global", &obs.global, &glob_rec, true);
            for (k, key) in ENTITY_KEYS.iter().enumerate() {
                cmp(key, obs.entity(k), &rec.raw(key).unwrap(), false);
            }
            cmp("entity_counts", &obs.entity_counts, &rec.raw("entity_counts").unwrap(), false);
            n_file += 1;
        }
        println!("A-fixture {name}: {n_file} records compared");
        total += n_file;
    }
    println!(
        "A-fixture: {total} records, {} differences outside the excluded columns; snap_err {snap_errs}, no raw {no_raw}",
        diffs.len()
    );
    println!("A-fixture: differences at excluded global columns (ObsCompat/[232], informational): {excl_diffs:?}");
    println!(
        "A-fixture: differences in the v1 features jackdaw 1.3.0 changed (informational, {} in all): {v130_diffs:?}",
        v130_diffs.values().sum::<u64>()
    );
    for d in diffs.iter().filter(|d| !d.is_empty()).take(50) {
        println!("  DIFF {d}");
    }
    assert!(total > 0);
    assert!(diffs.is_empty(), "{} differences", diffs.len());
}

/// The fixture reader's accessors against what the records themselves imply, on every record: the mask hash vs
/// `raw_mask`, `base_mask` vs the table length, `np_rng` (the text parser) vs `default_rng(seed)` at seeded resets
/// and vs the previous record at chain resets, and that bounds/dseed/memo/obs_compat parse. Prints coverage.
#[test]
fn fixture_reader_accessors() {
    use sha2::{Digest, Sha256};
    let files = fixture_files();
    if files.is_empty() {
        println!("fixture reader SKIPPED: no fixture files");
        return;
    }
    let (mut n, mut n_bounds, mut n_entries, mut n_dseed, mut n_memo, mut n_rng_seeded, mut n_rng_chain) = (0u64, 0u64, 0u64, 0u64, 0u64, 0u64, 0u64);
    for path in &files {
        let name = path.file_name().unwrap().to_string_lossy().to_string();
        let reader = FxReader::open(path).unwrap();
        let a = if reader.header["header"]["env"] == "run10" { 640 } else { 500 };
        let mut prev_rng = None;
        for rec in reader {
            let at = format!("{name} k={} t={}", rec.k, rec.t);
            let done = rec.term || rec.trunc;
            let mask = rec.raw_mask(if done { 1 } else { a }).unwrap();
            let bytes: Vec<u8> = mask.iter().map(|&b| u8::from(b)).collect();
            let h: String = Sha256::digest(&bytes).iter().map(|b| format!("{b:02x}")).collect();
            assert_eq!(h, rec.json["mask"].as_str().unwrap(), "{at}: raw_mask vs mask hash");
            let table = rec.table().unwrap();
            assert_eq!(rec.base_mask().unwrap(), balatro_native::env::prefix_mask(table.len(), a), "{at}: base_mask");
            let rng = rec.np_rng().expect("np_rng parses");
            if rec.t == 0 && !rec.chain_reset {
                // the reset table (blind select: two entries) draws nothing
                assert_eq!(table.len(), 2, "{at}");
                assert_eq!(rng, NpRng::default_rng(rec.seed.unwrap()).state(), "{at}: np_rng at a seeded reset");
                n_rng_seeded += 1;
            } else if rec.t == 0 {
                assert_eq!(Some(rng), prev_rng, "{at}: np_rng carried over an unseeded reset");
                n_rng_chain += 1;
            }
            prev_rng = Some(rng);
            if let Some(b) = rec.bounds() {
                n_bounds += 1;
                n_entries += b.entries.len() as u64;
            }
            n_dseed += u64::from(rec.dseed().is_some());
            n_memo += u64::from(rec.memo().is_some());
            assert!(rec.obs_compat().is_some_and(|v| v.is_object()), "{at}: obs_compat");
            n += 1;
        }
    }
    println!(
        "fixture reader: {n} records; mask hash, base_mask ok; np_rng = default_rng(seed) at {n_rng_seeded} seeded resets, carried at {n_rng_chain} chain resets; bounds on {n_bounds} records ({n_entries} entries), dseed on {n_dseed}, memo set on {n_memo}"
    );
}

#[test]
fn a_replay_states() {
    let files = fixture_files();
    if files.is_empty() {
        println!("A-replay SKIPPED: no fixture files");
        return;
    }
    let mut grand = (0u64, 0u64, 0u64); // records, steps, games
    let mut fails: Vec<String> = Vec::new();
    for path in &files {
        let name = path.file_name().unwrap().to_string_lossy().to_string();
        let reader = FxReader::open(path).unwrap();
        let prefix = reader.header["header"]["prefix"].as_str().unwrap_or("NOBS").to_owned();
        let max_steps = 600;
        // One env for the whole file, as the recorder built one env.
        let mut env = BaseEnv::with_rng(&prefix, max_steps, NpRng::default_rng(0));
        let mut prev_table: Vec<TableEntry> = Vec::new();
        let (mut n_rec, mut n_steps, mut n_games, mut n_dead) = (0u64, 0u64, 0u64, 0u64);
        for rec in reader {
            if fails.len() > 50 {
                break;
            }
            let at = format!("{name} k={} t={}", rec.k, rec.t);
            if rec.t == 0 {
                let seed = if rec.chain_reset { None } else { Some(rec.seed.expect("seeded reset")) };
                env.reset(seed).unwrap();
                n_games += 1;
            } else {
                let a = rec.a.unwrap();
                if a >= prev_table.len() {
                    // RunWrapper's dead end: no base step.
                    n_dead += 1;
                    if !rec.trunc || rec.term {
                        fails.push(format!("{at}: dead end but recorded term={} trunc={}", rec.term, rec.trunc));
                    }
                } else {
                    match env.step(&prev_table[a]) {
                        Ok(st) => {
                            if st.terminated != rec.term || st.truncated != rec.trunc {
                                fails.push(format!(
                                    "{at}: term/trunc ours {}/{} recorded {}/{}",
                                    st.terminated, st.truncated, rec.term, rec.trunc
                                ));
                            }
                            let np_info = rec.json["info"].get("not_ported").and_then(|v| v.as_str()).map(str::to_owned);
                            if st.not_ported != np_info {
                                fails.push(format!("{at}: not_ported ours {:?} recorded {np_info:?}", st.not_ported));
                            }
                        }
                        Err(e) => fails.push(format!("{at}: step error {e:?} on {:?}", prev_table[a])),
                    }
                    n_steps += 1;
                }
            }
            if let Some(snap) = rec.snap() {
                let value: serde_json::Value = serde_json::from_str(snap).unwrap();
                let want = jackdaw_core::canon::digest(&value);
                let got = engine::state_hash(env.game().unwrap());
                if want != got {
                    fails.push(format!("{at}: state hash differs (game seed {})", env.game_seed));
                }
            }
            if let Some(c) = rec.counters() {
                let ec = c["episode_count"].as_u64().unwrap();
                let sc = c["step_count"].as_u64().unwrap();
                if ec != env.episode_count || sc != env.step_count {
                    fails.push(format!(
                        "{at}: counters ours ({}, {}) recorded ({ec}, {sc})",
                        env.episode_count, env.step_count
                    ));
                }
                if c["ep_max_ante"].as_f64() != Some(env.ep_max_ante) || c["ep_blinds"].as_u64() != Some(env.ep_blinds) {
                    fails.push(format!(
                        "{at}: episode stats ours ({}, {}) recorded ({}, {})",
                        env.ep_max_ante, env.ep_blinds, c["ep_max_ante"], c["ep_blinds"]
                    ));
                }
            }
            if rec.fx().is_some() && rec.forced_card() != env.mask().forced_card {
                fails.push(format!("{at}: forced_card ours {:?} recorded {:?}", env.mask().forced_card, rec.forced_card()));
            }
            if rec.chain_reset && rec.t == 0 {
                // the unseeded game seed is f"{prefix}_{count before this reset}"
                assert_eq!(env.game_seed, format!("{prefix}_{}", env.episode_count - 1), "{at}");
            }
            prev_table = rec.table().unwrap_or_default();
            n_rec += 1;
        }
        println!("A-replay {name}: {n_games} games, {n_rec} records, {n_steps} steps replayed, {n_dead} dead ends");
        grand.0 += n_rec;
        grand.1 += n_steps;
        grand.2 += n_games;
    }
    println!("A-replay: {} games, {} records, {} steps; {} failures", grand.2, grand.0, grand.1, fails.len());
    for f in fails.iter().take(50) {
        println!("  FAIL {f}");
    }
    assert!(grand.0 > 0);
    assert!(fails.is_empty());
}
