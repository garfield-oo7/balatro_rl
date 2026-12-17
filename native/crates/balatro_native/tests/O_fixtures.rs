//! G1-O: piece O against the recorder's fixture files ($NOBS_FX_DIR, default ~/jru/native_obs/data/fx1), replayed
//! in order per game from its reset. Per record: the game from `fx.snap`; the stepped entry = the previous record's
//! `fx.table[a]`; `ObsCompat::apply` on piece A's base `global` of the snapshot, then `hide_in_base_obs`, compared
//! with the recorded raw `global` on every column (bits); ObsCompat's fields with `fx.obs_compat`; RunWrapper's
//! fields and the score counters with `fx.counters`; reward, term, trunc and the whole `info` (typed canon form)
//! with the record. The pending check reads the previous record's snapshot (mismatch reasons, before the step) and
//! its recorded `fx.counters.scored`; `last_score` is read from this record's snapshot (after the step).
//!
//! Run: `NOBS_FX_DIR=... cargo test --release --test O_fixtures -- --nocapture`.
#![allow(non_snake_case)]

use std::collections::BTreeMap;

use balatro_native::env::{BaseEnv, BaseObs, BaseStep, encode_base, prefix_mask};
use balatro_native::fixtures::{FxReader, FxRecord, fixture_files};
use balatro_native::nprng::NpRng;
use balatro_native::obscompat::{
    ObsCompat, Rules, RunWrapperState, ScoreCheck, Scored, best_hand_base_score, hide_in_base_obs, pending_check,
    record_check, score_counters_info,
};
use balatro_native::types::{D_GLOBAL, Info, InfoValue, TableEntry};
use jackdaw_core::game::Game;
use jackdaw_core::state::Phase;
use jackdaw_env::observation::Encoder;
use jackdaw_env::reward::StateSummary;
use serde_json::{Map, Value, json};
use sha2::{Digest, Sha256};

// ---------------------------------------------------------------- the typed canon form

/// A float as a comparable token: its f64 bits.
fn ftok(x: f64) -> Value {
    Value::String(format!("f:{:016x}", x.to_bits()))
}

fn parse_py_float(s: &str) -> f64 {
    s.parse::<f64>().unwrap_or_else(|_| panic!("float repr {s:?}"))
}

/// The recorder's `canon` form (either recorder version) normalised: floats by bits, tuples and lists both arrays
/// (the fx1 recorder wrote tuples as lists), dataclass markers dropped, keys sorted (`serde_json::Map` is ordered).
fn norm(v: &Value) -> Value {
    match v {
        Value::Object(o) => {
            if let Some(Value::String(s)) = o.get("__f__")
                && o.len() == 1
            {
                return ftok(parse_py_float(s));
            }
            if let Some(Value::Array(a)) = o.get("__tuple__")
                && o.len() == 1
            {
                return Value::Array(a.iter().map(norm).collect());
            }
            let mut m = Map::new();
            for (k, x) in o {
                if k == "__dc__" {
                    continue;
                }
                m.insert(k.clone(), norm(x));
            }
            Value::Object(m)
        }
        Value::Array(a) => Value::Array(a.iter().map(norm).collect()),
        Value::Number(n) => {
            if n.is_i64() || n.is_u64() {
                v.clone()
            } else {
                ftok(n.as_f64().unwrap())
            }
        }
        _ => v.clone(),
    }
}

/// `arr_hash("", a)` of a bool array: sha256 of `"||b1|(n,)|"` + the bytes.
fn bool_arr_hash(m: &[bool]) -> String {
    let mut h = Sha256::new();
    h.update(format!("||b1|({},)|", m.len()).as_bytes());
    h.update(m.iter().map(|&b| u8::from(b)).collect::<Vec<u8>>());
    h.finalize().iter().map(|b| format!("{b:02x}")).collect()
}

fn int_tok(i: &balatro_native::pyint::PyInt) -> Value {
    match i.as_i128().map(i64::try_from) {
        Some(Ok(x)) => json!(x),
        _ => Value::String(format!("i:{i}")),
    }
}

/// Our `InfoValue` in the same normal form.
fn norm_info_value(v: &InfoValue) -> Value {
    match v {
        InfoValue::None => Value::Null,
        InfoValue::Bool(b) => json!(b),
        InfoValue::Int(i) => int_tok(i),
        InfoValue::Float(f) => ftok(*f),
        InfoValue::Str(s) => json!(s),
        InfoValue::BoolArray(m) => json!({"__nd__": ["|b1", [m.len()], bool_arr_hash(m)]}),
        InfoValue::List(xs) | InfoValue::Tuple(xs) => Value::Array(xs.iter().map(norm_info_value).collect()),
        InfoValue::Map(kv) => {
            let mut m = Map::new();
            for (k, x) in kv {
                m.insert(k.clone(), norm_info_value(x));
            }
            Value::Object(m)
        }
    }
}

fn norm_info(info: &Info) -> Value {
    norm_info_value(&InfoValue::Map(info.clone()))
}

/// ObsCompat's fields in the recorder's form (`canon(vars(oc))`), normalised.
fn norm_obs_compat(o: &ObsCompat) -> Value {
    let floats = |xs: &[f64]| Value::Array(xs.iter().map(|&x| ftok(x)).collect());
    let r = &o.rec;
    json!({
        "_active": o.active,
        "_last_hand": o.last_hand.as_ref().map(|lh| json!([floats(&lh.cols), ftok(lh.blind_chips), lh.on_deck.map(|s| s.name())])),
        "_post_round": o.post_round,
        "_prev": o.prev.as_ref().map(|p| json!([p.phase, p.hands, p.discards])),
        "_rec": {
            "after_boss": r.after_boss,
            "blind_chips": ftok(r.blind_chips),
            "blind_cols": floats(&r.blind_cols),
            "chips": ftok(r.chips),
            "discards_left": r.discards_left,
            "hands_left": r.hands_left,
            "next_on_deck": r.next_on_deck.map(|s| s.name()),
        },
        "_rr": o.rr.map(ftok),
        "_rr_read": o.rr_read,
        "enabled": true,
    })
}

/// RunWrapper's and the score check's fields as `fx.counters` holds them (only the keys the record has).
fn norm_counters(run: &RunWrapperState, sc: &ScoreCheck, rec_counters: &Value) -> (Value, Value) {
    let mut ours = Map::new();
    let mut theirs = Map::new();
    let mut put = |k: &str, v: Value| {
        if let Some(x) = rec_counters.get(k) {
            ours.insert(k.to_owned(), v);
            theirs.insert(k.to_owned(), norm(x));
        }
    };
    put("rw_blinds", json!(run.blinds));
    put("rw_max_ante", json!(run.max_ante));
    put("rw_prev_phase", json!(run.prev_phase));
    put("rw_won", json!(run.won));
    put("rw_agent_steps", json!(run.agent_steps));
    let mut ac = Map::new();
    for (k, v) in &run.action_counts {
        ac.insert(k.clone(), json!(v));
    }
    put("rw_action_counts", Value::Object(ac));
    put(
        "score_check",
        json!({"checks": sc.checks, "matches": sc.matches, "mismatch_random": sc.mismatch_random,
               "mismatch_view": sc.mismatch_view, "mismatch_unexplained": sc.mismatch_unexplained}),
    );
    (Value::Object(ours), Value::Object(theirs))
}

/// `fx.counters.scored` → `_scored`.
fn scored_of(c: &Value) -> Scored {
    c["scored"]
        .as_array()
        .unwrap()
        .iter()
        .map(|e| {
            let combo = e[0].as_array().unwrap().iter().map(|x| x.as_u64().unwrap() as u32).collect();
            let lh = &e[1];
            ((combo), (lh[0].as_i64().unwrap().into(), lh[1].as_i64().unwrap().into()))
        })
        .collect()
}

fn game_of(rec: &FxRecord) -> Game {
    let v: Value = serde_json::from_str(rec.snap().unwrap()).unwrap();
    Game::from_snapshot(&v).unwrap()
}

fn num_f64(v: &Value) -> f64 {
    v.as_f64().unwrap()
}

// ---------------------------------------------------------------- the replay

#[derive(Default)]
struct Tally {
    records: u64,
    steps: u64,
    global_cols: u64,
    diffs: Vec<String>,
    v130_diffs: BTreeMap<usize, u64>,
    classes: BTreeMap<String, u64>,
    chips: (f64, f64),
    bc: (f64, f64),
    base: (i128, i128),
}

impl Tally {
    fn class(&mut self, k: &str) {
        *self.classes.entry(k.to_owned()).or_default() += 1;
    }

    fn diff(&mut self, s: String) {
        if self.diffs.len() < 300 {
            println!("DIFF {s}");
        }
        self.diffs.push(s);
    }
}

/// The state carried across one game's records.
struct GameReplay {
    oc: ObsCompat,
    run: RunWrapperState,
    sc: ScoreCheck,
    prev: Option<(FxRecord, Game)>,
    last_base: [f32; D_GLOBAL],
}

/// The v1 `global` features jackdaw 1.3.0's player view changed (upgrade 17 Dec 2026,
/// notes/decisions/upstream/jackdaw_130/repin.md; jackdaw-env `observation.rs` module doc, "Player view"). The fx1
/// fixtures were recorded on 0.2.3, so these differ by design: the discard histogram `[159:211]`, the draw proximity
/// `[227:229]` and the draw outs `[230:232]`.
fn changed_in_130(col: usize) -> bool {
    matches!(col, 159..=210 | 227 | 228 | 230 | 231)
}

fn base_global(enc: &mut Encoder, game: &Game) -> [f32; D_GLOBAL] {
    let mut obs = BaseObs::default();
    encode_base(enc, game, &mut obs);
    obs.global
}

#[allow(clippy::too_many_lines)]
fn replay_record(
    tag: &str,
    rec: FxRecord,
    g: &mut Option<GameReplay>,
    enc: &mut Encoder,
    actions: usize,
    prefix: &str,
    t: &mut Tally,
) {
    let where_ = format!("{tag} k={} t={}", rec.k, rec.t);
    let Some(_) = rec.snap() else {
        // An exception line or a record without a snapshot ends this game's replay.
        t.class("record without fx.snap (replay of the game stopped)");
        *g = None;
        return;
    };
    let fx = rec.fx().unwrap().clone();
    let game = game_of(&rec);
    let table = rec.table().unwrap();
    let rec_global = rec.raw("global").expect("raw global");
    let phase = game.gs.phase;
    t.records += 1;
    t.class(&format!("phase {}", phase.name()));

    let mut glob;
    let info: Info;
    if rec.t == 0 {
        // Reset: new_episode, base reset (snapshot), apply(None, None), RunWrapper.reset, score_check, memo.
        let mut st = GameReplay {
            oc: ObsCompat::default(),
            run: RunWrapperState::default(),
            sc: ScoreCheck::default(),
            prev: None,
            last_base: [0.0; D_GLOBAL],
        };
        st.oc.new_episode();
        glob = base_global(enc, &game);
        if let Err(e) = st.oc.apply(&mut glob, &game, None, None) {
            t.diff(format!("{where_} apply error {e:?}"));
        }
        st.run.reset(&game).expect("reset");
        st.sc = ScoreCheck::default();
        st.last_base = glob;
        info = vec![("action_mask".into(), InfoValue::BoolArray(prefix_mask(table.len(), actions)))];
        *g = Some(st);
        t.class("reset");
    } else {
        let Some(st) = g.as_mut() else {
            return;
        };
        let Some((prev_rec, prev_game)) = st.prev.take() else {
            return;
        };
        t.steps += 1;
        let a = rec.a.unwrap();
        let prev_table = prev_rec.table().unwrap();
        let prev_counters = prev_rec.counters().unwrap();
        // HandSummaryWrapper.step: the pending check before the step (previous state).
        let scored = scored_of(prev_counters);
        if prev_game.gs.phase == Phase::SelectingHand
            && prev_game.gs.blind.as_ref().is_some_and(|b| b.key.is_none())
        {
            t.class("UNEXPECTED: hand play with a blind without key (Python blind_name would raise)");
        }
        let pending = pending_check(&scored, &prev_table, a, &prev_game);
        if let Some(p) = &pending {
            t.class("pending check");
            for r in &p.reasons {
                t.class(&format!("mismatch reason {r}"));
            }
        }
        let rec_info = &rec.json["info"];
        let (reward, term, trunc, mut inf);
        if a >= prev_table.len() {
            // Dead end: no step, `_last_obs` (the previous base global after ObsCompat) re-augmented.
            t.class("dead end");
            let mut base = BaseEnv::with_rng(prefix, 600, NpRng::default_rng(0));
            base.set_game(prev_game.clone());
            base.episode_count = prev_counters["episode_count"].as_u64().unwrap();
            base.step_count = prev_counters["step_count"].as_u64().unwrap();
            (reward, term, trunc, inf) = st.run.dead_end(Rules::default(), &prev_game, a, prev_table.len(), &base).unwrap();
            glob = st.last_base;
        } else {
            let entry: TableEntry = prev_table[a].clone();
            st.run.before_step(&entry, prev_game.gs.phase, Rules::default());
            glob = base_global(enc, &game);
            let prev_summary = StateSummary::of(&prev_game);
            let oc_before = st.oc.clone();
            if let Err(e) = st.oc.apply(&mut glob, &game, Some(&prev_summary), Some(entry.action_type)) {
                t.diff(format!("{where_} apply error {e:?}"));
            }
            classify_transition(t, &oc_before, &st.oc, prev_game.gs.phase, phase, entry.action_type, &glob, &game);
            st.last_base = glob;
            // The base env's term/trunc and info (piece A's step_info with the recorded episode stats).
            let summ = StateSummary::of(&game);
            let counters = rec.counters().unwrap();
            let step_count = counters["step_count"].as_u64().unwrap();
            let not_ported = rec_info.get("not_ported").and_then(Value::as_str).map(str::to_owned);
            let b_term = summ.done || summ.won;
            // The base env's cap: 600 in the fx1 recordings; the O reference recorder writes its per-game cap.
            let max_steps = counters.get("max_steps").and_then(Value::as_u64).unwrap_or(600);
            let b_trunc = step_count >= max_steps || not_ported.is_some();
            let mut base = BaseEnv::with_rng(prefix, 600, NpRng::default_rng(0));
            base.set_game(game.clone());
            base.ep_max_ante = num_f64(&counters["ep_max_ante"]);
            base.ep_blinds = counters["ep_blinds"].as_u64().unwrap();
            base.episode_won = summ.won;
            base.step_count = step_count;
            let bs = BaseStep { terminated: b_term, truncated: b_trunc, not_ported };
            inf = base.step_info(&bs, prefix_mask(table.len(), actions));
            let (r, te, tr) = st.run.after_step(Rules::default(), &game, Some(&prev_summary), b_term, b_trunc, &mut inf).expect("after_step");
            (reward, term, trunc) = (r, te, tr);
        }
        // HandSummaryWrapper: the score check (this record's last_score) or the counters at the episode end.
        if let Some(p) = &pending {
            if game.gs.sim.last_score.is_none() {
                t.class("pending check with last_score None");
            }
            if let Err(e) = record_check(p, &game, &mut st.sc, &mut inf) {
                t.diff(format!("{where_} record_check error {e:?}"));
            }
        } else if term || trunc {
            score_counters_info(&st.sc, &mut inf);
        }
        // score/last is Python's nested tuple `((low, high), actual, reasons)` (the canon form cannot tell tuples
        // from lists in fx1, so the type is checked here); run/action_counts a dict.
        if let Some((_, v)) = inf.iter().find(|(k, _)| k == "score/last") {
            let ok = matches!(v, InfoValue::Tuple(x) if x.len() == 3
                && matches!(&x[0], InfoValue::Tuple(p) if p.len() == 2)
                && matches!(x[1], InfoValue::Int(_)) && matches!(x[2], InfoValue::Str(_)));
            if !ok {
                t.diff(format!("{where_} score/last is not ((int, int), int, str): {v:?}"));
            }
            t.class("score/last written (nested tuple)");
        }
        if let Some((_, v)) = inf.iter().find(|(k, _)| k == "run/action_counts") {
            assert!(matches!(v, InfoValue::Map(_)), "run/action_counts is a dict");
        }
        info = inf;
        // reward, term, trunc
        let rec_r = parse_py_float(rec.reward.as_deref().unwrap());
        if rec_r.to_bits() != reward.to_bits() {
            t.diff(format!("{where_} reward recorded={rec_r:?} ours={reward:?}"));
        }
        if rec.term != term || rec.trunc != trunc {
            t.diff(format!("{where_} term/trunc recorded=({}, {}) ours=({term}, {trunc})", rec.term, rec.trunc));
        }
        if term {
            t.class(if st.run.won { "end: won" } else { "end: lost (terminated)" });
        } else if trunc {
            t.class("end: truncated");
        }
        if reward.to_bits() != (-0.02f64).to_bits() {
            t.class(&format!("reward {reward:?}"));
        }
    }

    // [232] and the whole global, every column, bits.
    let mut out = glob;
    hide_in_base_obs(&mut out, &game);
    if out[232].to_bits() != glob[232].to_bits() {
        t.class("[232] rewritten (face-down card in hand)");
    }
    if game.gs.areas.hand().iter().any(|c| c.facing == jackdaw_core::card::Facing::Back) {
        t.class(&format!("face-down card in hand ({})", phase.name()));
    }
    for (i, (ours, theirs)) in out.iter().zip(&rec_global).enumerate() {
        t.global_cols += 1;
        if ours.to_bits() != theirs.to_bits() {
            if changed_in_130(i) {
                *t.v130_diffs.entry(i).or_default() += 1;
            } else {
                t.diff(format!("{where_} global[{i}] recorded={theirs:?} ours={ours:?}"));
            }
        }
    }
    let st = g.as_mut().unwrap();
    // ObsCompat's fields.
    let ours = norm_obs_compat(&st.oc);
    let theirs = norm(&fx["obs_compat"]);
    if ours != theirs {
        t.diff(format!("{where_} obs_compat\n  recorded={theirs}\n  ours    ={ours}"));
    }
    // RunWrapper's fields and the score counters.
    let (o, th) = norm_counters(&st.run, &st.sc, &fx["counters"]);
    if o != th {
        t.diff(format!("{where_} counters\n  recorded={th}\n  ours    ={o}"));
    }
    // The whole info.
    let ours = norm_info(&info);
    let theirs = norm(&rec.json["info"]);
    if ours != theirs {
        t.diff(format!("{where_} info\n  recorded={theirs}\n  ours    ={ours}"));
    }
    st.prev = Some((rec, game));
}

/// Name the ObsCompat classes a step exercised (from the fields before and after `apply`).
#[allow(clippy::too_many_arguments)]
fn classify_transition(
    t: &mut Tally,
    before: &ObsCompat,
    after: &ObsCompat,
    prev_phase: Phase,
    phase: Phase,
    action_type: u8,
    glob: &[f32; D_GLOBAL],
    game: &Game,
) {
    let oor = matches!(phase, Phase::RoundEval | Phase::Shop | Phase::PackOpening | Phase::BlindSelect);
    if oor {
        t.class(&format!("out of round {} -> {} after type {}", prev_phase.name(), phase.name(), action_type));
        if before.last_hand.is_some() {
            t.class(&format!(
                "round end: record written (B, C, H){}",
                if after.rec.after_boss { " after a boss (A)" } else { "" }
            ));
        }
        if before.last_hand.is_none() && before.prev.is_some() {
            let refill = before.prev.as_ref().unwrap().phase == "round_eval" && phase == Phase::Shop;
            if refill {
                t.class("H: round_eval -> shop refill skipped");
            } else if action_type == 12 {
                t.class("H: RedeemVoucher skipped");
            } else if (&before.rec.hands_left, &before.rec.discards_left) != (&after.rec.hands_left, &after.rec.discards_left) {
                t.class("H: drift applied (record changed)");
            } else {
                t.class("H: drift applied (no change)");
            }
        }
        if after.active && after.post_round && after.rec.next_on_deck.is_some() && phase != Phase::BlindSelect {
            t.class(&format!("D: next on deck written ({})", phase.name()));
        }
        if !after.active {
            t.class("out of round, not active (pass through)");
        }
        if after.active {
            let r = &after.rec;
            t.chips = (t.chips.0.min(r.chips), t.chips.1.max(r.chips));
            t.bc = (t.bc.0.min(r.blind_chips), t.bc.1.max(r.blind_chips));
            if let Ok(b) = best_hand_base_score(glob, game).map(|b| b.as_i128().expect("small in the fixtures")) {
                if b > 0 {
                    t.class("[226]/[234] with a hand type set (pack with a hand)");
                    t.base = (t.base.0.min(b), t.base.1.max(b));
                }
            }
        }
    }
    if phase == Phase::GameOver {
        t.class("game_over");
        if before.rr.is_some() {
            t.class("[21] written at game_over");
        }
    }
    if phase == Phase::SelectingHand {
        if after.rr_read && !before.rr_read {
            t.class("[21] fields read after SelectBlind");
        } else if after.rr_read && matches!(action_type, 9 | 11) {
            t.class("[21] fields re-read after SellJoker/UseConsumable");
        }
        if let Some(v) = after.rr {
            t.class("[21] written in hand play (temp_reroll_cost set)");
            if v == 0.0 {
                t.class("[21] written as 0 (free rerolls)");
            }
        }
    }
}

#[test]
fn g1_o_fixture_replay() {
    let files = fixture_files();
    if files.is_empty() {
        println!("G1-O SKIPPED: no fixture files");
        return;
    }
    let mut t = Tally { chips: (f64::INFINITY, f64::NEG_INFINITY), bc: (f64::INFINITY, f64::NEG_INFINITY), base: (i128::MAX, i128::MIN), ..Tally::default() };
    for path in &files {
        let name = path.file_name().unwrap().to_string_lossy().to_string();
        let reader = FxReader::open(path).unwrap();
        let actions = if reader.header["header"]["env"] == "run10" { 640 } else { 500 };
        let prefix = reader.header["header"]["prefix"].as_str().unwrap_or("NOBS").to_owned();
        let mut enc = Encoder::new();
        let mut g: Option<GameReplay> = None;
        let (r0, s0, d0) = (t.records, t.steps, t.diffs.len());
        for rec in reader {
            if rec.json.get("obs").is_none() && rec.json.get("exc").is_none() {
                continue; // a game_seed line
            }
            replay_record(&name, rec, &mut g, &mut enc, actions, &prefix, &mut t);
        }
        println!(
            "G1-O {name}: {} records, {} steps, {} differences",
            t.records - r0,
            t.steps - s0,
            t.diffs.len() - d0
        );
    }
    println!("G1-O classes exercised:");
    for (k, v) in &t.classes {
        println!("  {v:>6}  {k}");
    }
    if t.base.0 > t.base.1 {
        t.base = (0, 0);
    }
    println!(
        "G1-O ranges (out of round, active): chips [{}, {}], blind chips [{}, {}], base [{}, {}]",
        t.chips.0, t.chips.1, t.bc.0, t.bc.1, t.base.0, t.base.1
    );
    println!(
        "G1-O: {} records ({} steps), {} global values compared, {} differences",
        t.records,
        t.steps,
        t.global_cols,
        t.diffs.len()
    );
    println!(
        "G1-O: differences in the global features jackdaw 1.3.0 changed (informational, {} in all): {:?}",
        t.v130_diffs.values().sum::<u64>(),
        t.v130_diffs
    );
    assert!(t.diffs.is_empty(), "{} differences", t.diffs.len());
}
