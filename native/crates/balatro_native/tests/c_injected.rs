//! Piece C: injected branches against Python (`tests/data/gen_c_injected.py` → `tests/data/c_injected.json`):
//! The Tooth, The Hook, Cerulean Bell, Lucky/Glass cards and Misprint (non-deterministic boards), a face-down card
//! on each of those (the dict route's board), and the discard view with a hand of sort ids (`debug_set_hand` on the
//! API route, the snapshot swap on the dict route). The snapshot of a recorded state is edited exactly as the
//! generator edits it (`edit` below = `VARIANTS` there), then `score_bounds` and `Scorer(View::Discard,
//! Some(ids)).low(combo)` are compared with Python's outputs. Needs the fixture files (NOBS_FX_DIR).
use std::collections::HashMap;

use balatro_native::bounds::{Route, Scorer, score_bounds};
use balatro_native::combos::structural_combos;
use balatro_native::fixtures::{FxReader, fixture_files};
use balatro_native::pyint::py_int_from_f64_i128;
use balatro_native::types::{Bounds, ObsError, View};
use jackdaw_core::game::Game;
use serde_json::{Value, json};

fn set_blind(d: &mut Value, key: &str) {
    d["blind"]["key"] = json!(key);
    d["blind"]["disabled"] = json!(false);
}

/// Hand card 0 becomes `key` with the center's config in its ability (`ENHANCE` in the generator).
fn enhance(d: &mut Value, key: &str) {
    enhance_at(d, 0, key);
}

fn enhance_at(d: &mut Value, i: usize, key: &str) {
    let c = &mut d["areas"]["hand"][i];
    c["center"] = json!(key);
    if key == "m_lucky" {
        c["ability"]["mult"] = json!(20);
        c["ability"]["p_dollars"] = json!(20);
    } else {
        c["ability"]["x_mult"] = json!(2);
        c["ability"]["extra"] = json!(4);
    }
}

fn edit(d: &mut Value, variant: &str) {
    let face_down = |d: &mut Value| {
        let n = d["areas"]["hand"].as_array().unwrap().len();
        d["areas"]["hand"][1.min(n - 1)]["facing"] = json!("back");
    };
    let bell = |d: &mut Value| {
        set_blind(d, "bl_final_bell");
        let n = d["areas"]["hand"].as_array().unwrap().len();
        d["areas"]["hand"][n - 1]["ability"]["forced_selection"] = json!(true);
    };
    let misprint = |d: &mut Value| {
        if !d["areas"]["jokers"].as_array().unwrap().is_empty() {
            d["areas"]["jokers"][0]["center"] = json!("j_misprint");
            d["areas"]["jokers"][0]["ability"]["extra"] = json!({"min": 0, "max": 23});
        }
    };
    match variant {
        "plain" => {}
        "tooth" => set_blind(d, "bl_tooth"),
        "hook" => set_blind(d, "bl_hook"),
        "bell" => bell(d),
        "lucky" => enhance(d, "m_lucky"),
        "glass" => enhance(d, "m_glass"),
        "fd" => face_down(d),
        "fd_lucky" => {
            enhance(d, "m_lucky");
            face_down(d);
        }
        "fd_glass" => {
            enhance(d, "m_glass");
            face_down(d);
        }
        "fd_tooth" => {
            set_blind(d, "bl_tooth");
            face_down(d);
        }
        "fd_bell" => {
            bell(d);
            face_down(d);
        }
        "misprint" => misprint(d),
        "fd_misprint" => {
            misprint(d);
            face_down(d);
        }
        // probabilities_normal >= 4: the dict route's stream search runs on the Python side
        "oops5_lucky" | "fd_oops5_lucky" | "oops4_lucky_glass" | "fd_oops4_lucky_glass" => {
            let n = if variant.contains("oops5") { 5 } else { 4 };
            d["game"]["probabilities_normal"] = json!(n);
            enhance(d, "m_lucky");
            if variant.contains("glass") {
                enhance_at(d, 2, "m_glass");
            }
            if variant.starts_with("fd_") {
                face_down(d);
            }
        }
        v => panic!("unknown variant {v}"),
    }
}

fn bounds_json(b: &Option<Bounds>) -> Value {
    match b {
        None => Value::Null,
        Some(b) => json!([b.need as i64, b.entries.iter().map(|e| json!([e.combo, e.low as i64, e.high as i64, e.low_type])).collect::<Vec<_>>()]),
    }
}

fn discard_json(game: &Game, ids: &[u32]) -> Result<Value, ObsError> {
    let mut sc = Scorer::new(game, View::Discard, Some(ids))?;
    let mut out = Vec::new();
    for combo in structural_combos(sc.hand()) {
        let s = sc.low(&combo)?;
        out.push(json!([combo, py_int_from_f64_i128(s.total)? as i64, s.hand_type]));
    }
    let route = if sc.route() == Route::Api { "api" } else { "dict" };
    Ok(json!([route, sc.deterministic(), out]))
}

/// Python's `{"ok": v}` / `{"err": [type, msg]}` against ours: values equal, or both raised.
fn same(py: &Value, ours: &Result<Value, ObsError>) -> bool {
    match (py.get("ok"), ours) {
        (Some(v), Ok(o)) => v == o,
        (None, Err(_)) => true,
        _ => false,
    }
}

#[test]
fn c_injected_branches() {
    let path = concat!(env!("CARGO_MANIFEST_DIR"), "/tests/data/c_injected.json");
    let Ok(text) = std::fs::read_to_string(path) else {
        println!("c_injected SKIPPED: no {path}");
        return;
    };
    let files = fixture_files();
    if files.is_empty() {
        println!("c_injected SKIPPED: no fixture files");
        return;
    }
    let data: Value = serde_json::from_str(&text).unwrap();
    let cases = data["cases"].as_array().unwrap();
    // the snapshots the cases need
    let want: std::collections::HashSet<(String, u64, u64)> = cases
        .iter()
        .map(|c| (c["file"].as_str().unwrap().to_owned(), c["k"].as_u64().unwrap(), c["t"].as_u64().unwrap()))
        .collect();
    let mut snaps: HashMap<(String, u64, u64), String> = HashMap::new();
    for p in &files {
        let name = p.file_name().unwrap().to_string_lossy().to_string();
        for rec in FxReader::open(p).unwrap() {
            let key = (name.clone(), rec.k, rec.t);
            if want.contains(&key) {
                snaps.insert(key, rec.snap().unwrap().to_owned());
            }
        }
    }
    let mut per_variant: std::collections::BTreeMap<String, (u64, u64, u64, u64)> = Default::default(); // cases, diffs, py errs, dict routes
    let mut diffs = Vec::new();
    for c in cases {
        let variant = c["variant"].as_str().unwrap();
        let key = (c["file"].as_str().unwrap().to_owned(), c["k"].as_u64().unwrap(), c["t"].as_u64().unwrap());
        let at = format!("{} k={} t={} {variant}", key.0, key.1, key.2);
        let mut d: Value = serde_json::from_str(&snaps[&key]).unwrap();
        edit(&mut d, variant);
        let slot = per_variant.entry(variant.to_owned()).or_default();
        slot.0 += 1;
        let game = match Game::from_snapshot(&d) {
            Ok(g) => g,
            Err(e) => {
                if c.get("load_err").is_none() {
                    slot.1 += 1;
                    diffs.push(format!("{at}: our import failed ({e}), Python loaded it"));
                }
                continue;
            }
        };
        if c.get("load_err").is_some() {
            slot.1 += 1;
            diffs.push(format!("{at}: Python's import failed ({}), ours loaded it", c["load_err"]));
            continue;
        }
        let ids: Vec<u32> = c["ids"].as_array().unwrap().iter().map(|x| x["sort_id"].as_u64().or(x.as_u64()).unwrap() as u32).collect();
        let ob = score_bounds(&game, game.gs.phase).map(|b| bounds_json(&b));
        let od = discard_json(&game, &ids);
        if c["bounds"].get("err").is_some() || c["discard"].get("err").is_some() {
            slot.2 += 1;
        }
        if let Some(r) = c["discard"]["ok"].get(0).and_then(Value::as_str)
            && r == "dict"
        {
            slot.3 += 1;
        }
        if !same(&c["bounds"], &ob) {
            slot.1 += 1;
            diffs.push(format!("{at}: bounds python {} ours {:?}", c["bounds"], ob));
        }
        if !same(&c["discard"], &od) {
            slot.1 += 1;
            diffs.push(format!("{at}: discard python {} ours {:?}", c["discard"], od));
        }
    }
    println!("c_injected: {} cases; per variant (cases, differences, python errors, dict-route discard Scorers):", cases.len());
    for (v, n) in &per_variant {
        println!("  {v:12} {n:?}");
    }
    for d in diffs.iter().take(40) {
        println!("  DIFF {d}");
    }
    println!("c_injected: {} differences", diffs.len());
    assert!(diffs.is_empty());
}
