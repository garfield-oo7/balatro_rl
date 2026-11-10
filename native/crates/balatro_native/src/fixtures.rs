//! Reader for the recorder's files (`notes/decisions/rust_port/native_obs/build/record_steps.py`): gzip JSONL,
//! a header line, then one record per observation point (reset `t = 0`, then every step). With `--fixtures`
//! every record has `fx` (the post-step snapshot and the Python intermediates) and `raw` (every observation key
//! as base64 float32). Test helper shared by all pieces; reads only.
//!
//! The action of record `t` indexes `fx.table` of record `t - 1` of the same game (`k`); `t = 0` records have
//! `a: null` and `seed` = the reset seed (int) or `"chain<j>"` for an unseeded reset in a `--chain` file.

use std::io::{BufRead, BufReader};
use std::path::Path;

use base64::Engine as _;
use serde_json::Value;

use crate::nprng::NpRngState;
use crate::types::{BoundEntry, Bounds, TableEntry};

/// One recorded observation point.
#[derive(Clone, Debug)]
pub struct FxRecord {
    pub k: u64,
    pub t: u64,
    /// The reset seed (`t = 0`): `Some(int)` for a seeded reset, None for a chain reset (`"chain<j>"`) or a step.
    pub seed: Option<u128>,
    pub chain_reset: bool,
    pub a: Option<usize>,
    pub reward: Option<String>,
    pub term: bool,
    pub trunc: bool,
    /// The whole JSON record (obs hashes, info, flags, fx, raw).
    pub json: Value,
    /// `fx.np_rng` read from the record's text (its 128-bit ints do not survive serde_json's f64 numbers).
    np_rng: Option<NpRngState>,
}

impl FxRecord {
    pub fn fx(&self) -> Option<&Value> {
        self.json.get("fx").filter(|v| !v.is_null())
    }

    /// `fx.snap`: `_core.Game.snapshot()` of the live game after the reset or step (JSON text).
    pub fn snap(&self) -> Option<&str> {
        self.fx()?.get("snap")?.as_str()
    }

    /// `fx.snap_err` when the snapshot could not be taken.
    pub fn snap_err(&self) -> Option<&str> {
        self.fx()?.get("snap_err")?.as_str()
    }

    /// `fx.table`: the action table after this observation point.
    pub fn table(&self) -> Option<Vec<TableEntry>> {
        let t = self.fx()?.get("table")?.as_array()?;
        Some(t.iter().map(table_entry).collect())
    }

    /// `fx.base_mask` (hex of the uint8 prefix mask `CompatGymEnv.action_masks()`).
    pub fn base_mask(&self) -> Option<Vec<bool>> {
        let h = self.fx()?.get("base_mask")?.as_str()?;
        Some(hex_bytes(h).into_iter().map(|b| b != 0).collect())
    }

    /// `fx.forced_card`.
    pub fn forced_card(&self) -> Option<usize> {
        self.fx()?.get("forced_card")?.as_u64().map(|v| v as usize)
    }

    /// `fx.bounds`: `[need, [[combo, low, high, type], ...]]` or None.
    pub fn bounds(&self) -> Option<Bounds> {
        let b = self.fx()?.get("bounds")?.as_array()?;
        let need = json_int(&b[0]);
        let entries = b[1]
            .as_array()?
            .iter()
            .map(|e| BoundEntry {
                combo: e[0].as_array().unwrap().iter().map(|x| x.as_u64().unwrap() as u32).collect(),
                low: json_int(&e[1]),
                high: json_int(&e[2]),
                low_type: e[3].as_str().unwrap().to_owned(),
            })
            .collect();
        Some(Bounds { need, entries })
    }

    /// `fx.dseed`: the discard menu's crc32 seed when it drew.
    pub fn dseed(&self) -> Option<u32> {
        self.fx()?.get("dseed")?.as_u64().map(|v| v as u32)
    }

    /// `fx.memo`: `DiscardsLeftMemo.value`.
    pub fn memo(&self) -> Option<i64> {
        self.fx()?.get("memo")?.as_i64()
    }

    /// `fx.np_rng`: the table RNG's `bit_generator.state` after this point.
    pub fn np_rng(&self) -> Option<NpRngState> {
        self.np_rng
    }

    /// `fx.counters` (episode_count, step_count, RunWrapper fields, score_check, scored).
    pub fn counters(&self) -> Option<&Value> {
        self.fx()?.get("counters")
    }

    /// `fx.obs_compat` (canonical form of ObsCompat's fields).
    pub fn obs_compat(&self) -> Option<&Value> {
        self.fx()?.get("obs_compat")
    }

    /// `raw[key]` as float32 values (None when the record carries no raw arrays).
    pub fn raw(&self, key: &str) -> Option<Vec<f32>> {
        let r = self.json.get("raw")?.get(key)?.as_array()?;
        assert_eq!(r[0].as_str(), Some("<f4"), "raw dtype for {key}");
        let bytes = base64::engine::general_purpose::STANDARD.decode(r[2].as_str()?).ok()?;
        Some(bytes.chunks_exact(4).map(|c| f32::from_le_bytes([c[0], c[1], c[2], c[3]])).collect())
    }

    /// `raw_mask`: RunWrapper's `action_masks()` unpacked (numpy packbits order), length A. At an episode end
    /// (`term or trunc`) the recorder stores `np.zeros(1, bool)`: ask for `len = 1` there.
    pub fn raw_mask(&self, len: usize) -> Option<Vec<bool>> {
        let h = self.json.get("raw_mask")?.as_str()?;
        let bytes = hex_bytes(h);
        Some((0..len).map(|i| bytes.get(i / 8).is_some_and(|b| b & (0x80 >> (i % 8)) != 0)).collect())
    }
}

/// `[t, e, cards]` → TableEntry.
pub fn table_entry(v: &Value) -> TableEntry {
    TableEntry {
        action_type: v[0].as_u64().unwrap() as u8,
        entity: v[1].as_u64().map(|e| e as u32),
        cards: v[2].as_array().map(|c| c.iter().map(|x| x.as_u64().unwrap() as u32).collect()),
    }
}

fn json_int(v: &Value) -> crate::pyint::PyInt {
    if let Some(i) = v.as_i64() {
        return i.into();
    }
    if let Some(u) = v.as_u64() {
        return u.into();
    }
    panic!("not an int that fits 64 bits: {v} (serde_json without arbitrary_precision reads larger literals as floats)")
}

/// The integer literal after `"key":` at or after `from` in `text`.
fn int_after(text: &str, from: usize, key: &str) -> Option<u128> {
    let pat = format!("\"{key}\":");
    let i = text[from..].find(&pat)? + from + pat.len();
    let digits: String = text[i..].chars().take_while(char::is_ascii_digit).collect();
    digits.parse().ok()
}

/// `fx.np_rng` from the record text: the recorder's key-sorted canonical form
/// `{"bit_generator":"PCG64","has_uint32":h,"state":{"inc":I,"state":S},"uinteger":u}`. serde_json without
/// `arbitrary_precision` (which must stay off: it would change how jackdaw parses snapshots) turns 128-bit ints
/// into f64, so the digits are read from the text.
fn np_rng_from_text(line: &str) -> Option<NpRngState> {
    let at = line.find("\"np_rng\":{")?;
    let st = line[at..].find("\"state\":{")? + at;
    Some(NpRngState {
        state: int_after(line, st + 9, "state")?,
        inc: int_after(line, st, "inc")?,
        has_uint32: int_after(line, at, "has_uint32")? != 0,
        uinteger: int_after(line, at, "uinteger")? as u32,
    })
}

fn hex_bytes(h: &str) -> Vec<u8> {
    (0..h.len() / 2).map(|i| u8::from_str_radix(&h[2 * i..2 * i + 2], 16).unwrap()).collect()
}

/// Reads a recorder file: `(header, records)`. Streams the gzip; each record keeps its whole JSON.
pub struct FxReader {
    lines: std::io::Lines<BufReader<flate2::read::GzDecoder<std::fs::File>>>,
    pub header: Value,
}

impl FxReader {
    pub fn open(path: &Path) -> std::io::Result<FxReader> {
        let f = std::fs::File::open(path)?;
        let mut lines = BufReader::new(flate2::read::GzDecoder::new(f)).lines();
        let first = lines.next().ok_or_else(|| std::io::Error::other("empty file"))??;
        let header: Value = serde_json::from_str(&first).map_err(std::io::Error::other)?;
        Ok(FxReader { lines, header })
    }
}

impl Iterator for FxReader {
    type Item = FxRecord;

    fn next(&mut self) -> Option<FxRecord> {
        // Observation records only: the recorder also writes per-game `game_seed` lines and `exc` lines.
        let (line, json) = loop {
            let line = self.lines.next()?.expect("read error");
            let json: Value = serde_json::from_str(&line).expect("bad record JSON");
            if json.get("obs").is_some() {
                break (line, json);
            }
        };
        let np_rng = np_rng_from_text(&line);
        let seed_v = &json["seed"];
        let (seed, chain_reset) = match seed_v {
            Value::Number(n) => (Some(u128::from(n.as_u64().expect("seed"))), false),
            Value::String(s) if s.starts_with("chain") => (None, true),
            _ => (None, false),
        };
        Some(FxRecord {
            k: json["k"].as_u64().unwrap(),
            t: json["t"].as_u64().unwrap(),
            seed,
            chain_reset,
            a: json["a"].as_u64().map(|v| v as usize),
            reward: json["r"].as_str().map(str::to_owned),
            term: json["term"].as_bool().unwrap_or(false),
            trunc: json["trunc"].as_bool().unwrap_or(false),
            json,
            np_rng,
        })
    }
}

/// The fixture files: `$NOBS_FX_DIR/*.jsonl.gz` (default `~/jru/native_obs/data/fx1`), sorted.
pub fn fixture_files() -> Vec<std::path::PathBuf> {
    let dir = std::env::var("NOBS_FX_DIR").unwrap_or_else(|_| format!("{}/jru/native_obs/data/fx1", std::env::var("HOME").unwrap_or_default()));
    let mut v: Vec<_> = std::fs::read_dir(&dir)
        .map(|rd| rd.filter_map(|e| e.ok().map(|e| e.path())).filter(|p| p.to_string_lossy().ends_with(".jsonl.gz")).collect())
        .unwrap_or_default();
    v.sort();
    v
}
