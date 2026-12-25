//! Piece S: `obs["shop_actions"]`, the shop as a list of actions (shop02/shop03's
//! `evaluate.make_env(..., shop_actions=True)`), ported from the Stage 3 reference on `jackdaw-rust-upgrade` 9a990be:
//! `scripts/rust_shop_view.py` (`describe`, the four 42404f6 entity encoders rebuilt, `PER_FRAME_FIELDS`, the
//! consumable gate, `ShopActionsWrapper`), with the row layout of `scripts/shop_view.py` and the card view of
//! `scripts/rust_shop_state.py` (`ShopSnapshot.raw`, `card`, `ability_of`, `can_afford`).
//!
//! Input is what Python reads: `Game::snapshot()`, the `serde_json::Value` behind `Game.to_dict()`
//! (`jd jackdaw/core/game.py:99-101`: `json.loads(snapshot)` plus the `{"$f": ...}` markers as floats). Numbers keep
//! Python's arithmetic: every value here is an integer below 2^53 or a float, so f64 sums and comparisons equal
//! Python's int/float ones; `int(x)` truncates (raises on inf/nan as Python does). `ability.extra` tables are summed
//! in the Value's map order, which is the wheel's text order: neither build enables serde_json's `preserve_order`
//! (both `Cargo.lock`s list no `indexmap` under serde_json), so both are `BTreeMap`s, sorted by key.
//!
//! Data: `centers.json` of jackdaw cb107f4 (`include_str!`), byte-identical to the reference venv's
//! `jackdaw/engine/data/centers.json` (sha256 6de51cf3...5d71). `center_key_id` = 1 + position in the sorted keys
//! (`jd jackdaw/env/observation.py:71-82`; Python's `sorted` on ASCII keys = byte order).

use std::collections::HashMap;
use std::sync::OnceLock;

use jackdaw_core::area::AreaId;
use jackdaw_core::card::{Card, EditionKind, Extra, ExtraVal, Facing, Rank, Seal, Suit};
use jackdaw_core::game::Game;
use jackdaw_core::state::{GameState, Phase};
use serde_json::{Map, Value};

use crate::types::{ObsError, SHOP_BASE_ROWS_V3, SHOP_BASE_WIDTH_V3, SHOP_CARD_ROWS_V3, SHOP_REF_WIDTH_V3, TableEntry};

/// `shop_view.N_ROWS` (the default cap) and `N_FEATURES`.
pub const N_ROWS: usize = 32;
pub const N_FEATURES: usize = 62;
/// shop08 (`shop_swaps`): one more column, `SWAP` (index 62), marking a SwapJokersLeft row (`shop_view.SWAP`).
pub const N_FEATURES_SWAPS: usize = 63;
const SWAP: usize = 62;
const SWAP_J_L: u8 = 15;

/// The row width: 63 with `shop_swaps`, else 62.
pub fn n_features(swaps: bool) -> usize {
    if swaps { N_FEATURES_SWAPS } else { N_FEATURES }
}
/// `shop_view.SHOP_PHASES`.
pub const SHOP_PHASES: [Phase; 2] = [Phase::Shop, Phase::PackOpening];

// shop_view.py: action types 5..=14 and the column layout.
const REROLL: u8 = 5;
const BUY: u8 = 8;
const SELL_JOKER: u8 = 9;
const SELL_CONS: u8 = 10;
const USE: u8 = 11;
const REDEEM: u8 = 12;
const OPEN: u8 = 13;
const PICK: u8 = 14;
/// BuyAndUse (obs v3 only: v1/v2 tables never hold it).
const BUY_USE: u8 = 22;
/// obs v3 `shop_base` column 62: the BuyAndUse flag (its TYPE one-hot stays zero: type 22 is not one of the ten).
const BUYUSE: usize = 62;
const TYPE0: usize = 0;
const COST: usize = 10;
const AFFORD: usize = 11;
const SHOP0: usize = 12;
const JOKER0: usize = 21;
const CONS0: usize = 36;
const CARD0: usize = 43;
const KEY: usize = 58;
const ENTITY: usize = 59;
const NCARDS: usize = 60;
const VALID: usize = 61;
const D_PLAYING_CARD: usize = 15;
const D_JOKER: usize = 15;
const D_CONSUMABLE: usize = 7;
const D_SHOP: usize = 9;

/// `shop_view.TARGET_LISTS` as snapshot area names (`rust_shop_state.AREAS`).
fn target_area(t: u8) -> Option<&'static str> {
    match t {
        BUY | BUY_USE => Some("shop_jokers"),
        SELL_JOKER => Some("jokers"),
        SELL_CONS | USE => Some("consumables"),
        REDEEM => Some("shop_vouchers"),
        OPEN => Some("shop_booster"),
        PICK => Some("pack_cards"),
        _ => None,
    }
}

// ------------------------------------------------------------------------------------------------ centers.json
struct Center {
    set: String,
    /// `config` coerced to a dict (`[]` -> `{}`), as `ability_of` does.
    config: Map<String, Value>,
    consumeable: bool,
}

/// Pre-parsed per-`CenterId` metadata for zero-allocation direct `&GameState` shop encoding.
#[derive(Clone, Copy)]
struct FastCenter {
    key_id: u32,
    set_idx: f64,
    set_kind: u8, // 0=Other, 1=Joker, 2=Consumable(Tarot|Planet|Spectral), 3=Playing(Default|Enhanced)
    is_stone: bool,
    enh_idx: f64,
    per_frame_mult: Option<f64>,
    per_frame_x_mult: Option<f64>,
    /// `encode_consumable`: `cfg.get("max_highlighted")` / `min_highlighted` (defaults 0.0 when absent).
    enc_max_h: f64,
    enc_min_h: f64,
    /// `can_use_consumable` / `selection_size` fields from `centers.json` `config` (only when `consumeable`).
    cfg_max_h_truthy: Option<f64>,
    cfg_min_h: Option<f64>,
    cfg_mod_num: Option<f64>,
    /// Preclassified consumable gate kind.
    cons_gate: u8,
}

const SET_OTHER: u8 = 0;
const SET_JOKER: u8 = 1;
const SET_CONS: u8 = 2;
const SET_PLAYING: u8 = 3;

const GATE_NONE: u8 = 0;
const GATE_ALWAYS: u8 = 1;
const GATE_NEED_CONS_SLOT: u8 = 2;
const GATE_FOOL: u8 = 3;
const GATE_NEED_JOKER_SLOT: u8 = 4;
const GATE_NEED_ELIGIBLE_JOKER: u8 = 5;
const GATE_ANKH: u8 = 6;
const GATE_AURA: u8 = 7;
const GATE_NEED_HAND_CARDS: u8 = 8;

struct Centers {
    by_key: HashMap<String, Center>,
    id: HashMap<String, u32>,
    n: u32,
    by_center_id: Vec<FastCenter>,
}

static CENTERS_JSON: &str = include_str!("../../../third_party/jackdaw/jackdaw/engine/data/centers.json");

fn centers() -> &'static Centers {
    static C: OnceLock<Centers> = OnceLock::new();
    C.get_or_init(|| {
        let v: Value = serde_json::from_str(CENTERS_JSON).expect("centers.json");
        let obj = v.as_object().expect("centers.json is an object");
        let mut keys: Vec<&String> = obj.keys().collect();
        keys.sort();
        let id: HashMap<String, u32> = keys.iter().enumerate().map(|(i, k)| ((*k).clone(), (i + 1) as u32)).collect();
        let by_key: HashMap<String, Center> = obj
            .iter()
            .map(|(k, c)| {
                let set = c.get("set").and_then(Value::as_str).unwrap_or("").to_owned();
                let config = c.get("config").and_then(Value::as_object).cloned().unwrap_or_default();
                let consumeable = truthy(c.get("consumeable").unwrap_or(&Value::Null));
                (k.clone(), Center { set, config, consumeable })
            })
            .collect();
        let n = keys.len() as u32;
        let by_center_id: Vec<FastCenter> = jackdaw_data::CENTERS
            .iter()
            .map(|def| {
                let key = def.key;
                let key_id = id.get(key).copied().unwrap_or(0);
                let meta = by_key.get(key);
                let set = meta.map_or("", |c| c.set.as_str());
                let set_idx = card_set_idx(set);
                let set_kind = match set {
                    "Joker" => SET_JOKER,
                    "Tarot" | "Planet" | "Spectral" => SET_CONS,
                    "Default" | "Enhanced" => SET_PLAYING,
                    _ => SET_OTHER,
                };
                let enh_idx = match key {
                    "m_bonus" => 1.0,
                    "m_mult" => 2.0,
                    "m_wild" => 3.0,
                    "m_glass" => 4.0,
                    "m_steel" => 5.0,
                    "m_stone" => 6.0,
                    "m_gold" => 7.0,
                    "m_lucky" => 8.0,
                    _ => 0.0,
                };
                let (per_frame_mult, per_frame_x_mult) = match key {
                    "j_swashbuckler" => (
                        Some(meta.and_then(|c| c.config.get("mult")).and_then(pynum).unwrap_or(0.0)),
                        None,
                    ),
                    "j_stencil" | "j_throwback" => (
                        None,
                        Some(meta.and_then(|c| c.config.get("Xmult")).and_then(pynum).unwrap_or(1.0)),
                    ),
                    _ => (None, None),
                };
                let cons_cfg = meta.filter(|c| c.consumeable).map(|c| &c.config);
                let enc_max_h = cons_cfg.and_then(|c| c.get("max_highlighted")).and_then(pynum).unwrap_or(0.0);
                let enc_min_h = cons_cfg.and_then(|c| c.get("min_highlighted")).and_then(pynum).unwrap_or(0.0);
                let cfg_hand_type = cons_cfg.and_then(|c| c.get("hand_type")).is_some_and(truthy);
                let cfg_max_h_truthy = cons_cfg.and_then(|c| c.get("max_highlighted")).filter(|x| truthy(x)).and_then(pynum);
                let cfg_min_h = cons_cfg.and_then(|c| c.get("min_highlighted")).and_then(pynum);
                let cfg_mod_num = cons_cfg.and_then(|c| c.get("mod_num")).and_then(pynum);
                let cons_gate = if PLANET_KEYS.contains(&key) || ALWAYS_USABLE.contains(&key) || cfg_hand_type {
                    GATE_ALWAYS
                } else if key == "c_fool" {
                    GATE_FOOL
                } else if NEED_CONSUMABLE_SLOT.contains(&key) {
                    GATE_NEED_CONS_SLOT
                } else if NEED_JOKER_SLOT.contains(&key) {
                    GATE_NEED_JOKER_SLOT
                } else if NEED_ELIGIBLE_JOKER.contains(&key) {
                    GATE_NEED_ELIGIBLE_JOKER
                } else if key == "c_ankh" {
                    GATE_ANKH
                } else if key == "c_aura" {
                    GATE_AURA
                } else if NEED_HAND_CARDS.contains(&key) {
                    GATE_NEED_HAND_CARDS
                } else {
                    GATE_NONE
                };
                FastCenter {
                    key_id,
                    set_idx,
                    set_kind,
                    is_stone: key == crate::public::STONE,
                    enh_idx,
                    per_frame_mult,
                    per_frame_x_mult,
                    enc_max_h,
                    enc_min_h,
                    cfg_max_h_truthy,
                    cfg_min_h,
                    cfg_mod_num,
                    cons_gate,
                }
            })
            .collect();
        Centers { by_key, id, n, by_center_id }
    })
}

#[inline]
fn fast_center(c: &Card) -> &'static FastCenter {
    &centers().by_center_id[usize::from(c.center.0)]
}

/// `center_key_id(key)` (0 for an unknown key) and `NUM_CENTER_KEYS`.
pub fn center_key_id(key: &str) -> u32 {
    centers().id.get(key).copied().unwrap_or(0)
}

pub fn num_center_keys() -> u32 {
    centers().n
}

/// `PER_FRAME_FIELDS`: {center: [(field, the value `Card.set_ability` gives it)]} for Swashbuckler (`mult` = config
/// `mult`, default 0), Joker Stencil and Throwback (`x_mult` = config `Xmult`, default 1).
fn per_frame(center: &str) -> Option<(&'static str, Value)> {
    let (field, src, default) = match center {
        "j_swashbuckler" => ("mult", "mult", 0),
        "j_stencil" | "j_throwback" => ("x_mult", "Xmult", 1),
        _ => return None,
    };
    let cfg = centers().by_key.get(center).map(|c| &c.config);
    let v = cfg.and_then(|c| c.get(src)).cloned().unwrap_or(Value::from(default));
    Some((field, v))
}

// ------------------------------------------------------------------------------------------------ Python values
fn bad(msg: impl Into<String>) -> ObsError {
    ObsError::Unsupported(format!("shop_actions: {}", msg.into()))
}

/// Python truthiness of a JSON value as `_from_json` gives it.
fn truthy(v: &Value) -> bool {
    match v {
        Value::Null => false,
        Value::Bool(b) => *b,
        Value::Number(n) => n.as_f64().is_some_and(|x| x != 0.0),
        Value::String(s) => !s.is_empty(),
        Value::Array(a) => !a.is_empty(),
        Value::Object(o) => {
            if let Some(x) = nonfinite(o) {
                x != 0.0
            } else {
                !o.is_empty()
            }
        }
    }
}

/// `{"$f": "inf" | "-inf" | "nan"}` as `_from_json` reads it (a float).
fn nonfinite(o: &Map<String, Value>) -> Option<f64> {
    if o.len() != 1 {
        return None;
    }
    match o.get("$f")?.as_str()? {
        "inf" => Some(f64::INFINITY),
        "-inf" => Some(f64::NEG_INFINITY),
        "nan" => Some(f64::NAN),
        _ => None,
    }
}

/// A Python int or float (bools count as ints, `isinstance(True, int)`); None for any other type.
fn pynum(v: &Value) -> Option<f64> {
    match v {
        Value::Number(n) => n.as_f64(),
        Value::Bool(b) => Some(f64::from(u8::from(*b))),
        Value::Object(o) => nonfinite(o),
        _ => None,
    }
}

/// A number where Python does arithmetic on it (anything else is a TypeError there).
fn num(v: &Value, what: &str) -> Result<f64, ObsError> {
    pynum(v).ok_or_else(|| bad(format!("{what}: not a number ({v})")))
}

/// `d.get(key, default)` used as a number.
fn get_num(d: &Value, key: &str, default: f64) -> Result<f64, ObsError> {
    match d.get(key) {
        None => Ok(default),
        Some(v) => num(v, key),
    }
}

/// Python `int(x)` of a number, held as the integral f64 `trunc(x)`: every `int(finite float)` is exactly an f64,
/// and Python compares an int with a float exactly and converts it to float exactly, so the f64 is that Python int
/// for every use here (`cost > 0`, `cost <= dollars - bankrupt_at`, `float(cost)`, `id / 14.0`, `id in (11, 12,
/// 13)`). `int(nan)` raises ValueError and `int(inf)` OverflowError, as in Python (`pyint::PyNumError`).
fn py_int(x: f64, what: &str) -> Result<f64, ObsError> {
    let _ = what;
    crate::pyint::PyInt::from_f64(x)?;
    Ok(x.trunc())
}

/// `_log_scale` (`math.log2`, libm).
fn log_scale(x: f64) -> f64 {
    if x >= 0.0 { (1.0 + x).log2() } else { -(1.0 - x).log2() }
}

/// Python `min(a, b)`: `a` unless `b < a`.
fn py_min(a: f64, b: f64) -> f64 {
    if b < a { b } else { a }
}

// ------------------------------------------------------------------------------------------------ the card view
/// One snapshot card as `rust_shop_state.card(d)` reads it (`rust_view.adapt` + `ability_of`).
struct CardV<'a> {
    d: &'a Value,
    center: &'a str,
    meta: Option<&'static Center>,
}

impl<'a> CardV<'a> {
    fn new(d: &'a Value) -> Result<CardV<'a>, ObsError> {
        let center = d.get("center").and_then(Value::as_str).ok_or_else(|| bad("card without center"))?;
        Ok(CardV { d, center, meta: centers().by_key.get(center) })
    }

    fn ability(&self) -> &'a Value {
        self.d.get("ability").unwrap_or(&Value::Null)
    }

    /// `card.ability.get(key)` for a snapshot ability key (the derived keys are `set()` and `consumeable()`).
    fn ab(&self, key: &str) -> Option<&'a Value> {
        self.ability().get(key)
    }

    fn ab_num(&self, key: &str, default: f64) -> Result<f64, ObsError> {
        get_num(self.ability(), key, default)
    }

    /// `card.ability["set"]` (`ability_of`: the center's `set`, "" for an unknown center).
    fn set(&self) -> &'static str {
        self.meta.map_or("", |c| c.set.as_str())
    }

    /// `card.ability.get("consumeable", {})` as a dict: the center's config for a consumable center, else `{}`.
    fn consumeable(&self) -> Option<&'static Map<String, Value>> {
        self.meta.filter(|c| c.consumeable).map(|c| &c.config)
    }

    fn facing_back(&self) -> bool {
        self.d.get("facing").and_then(Value::as_str) == Some("back")
    }

    fn debuff(&self) -> bool {
        self.d.get("debuff").is_some_and(truthy)
    }

    /// `card.edition`: the snapshot's edition (None or a dict).
    fn edition(&self) -> &'a Value {
        self.d.get("edition").unwrap_or(&Value::Null)
    }

    fn cost_field(&self, key: &str) -> Option<&'a Value> {
        self.d.get("costs").and_then(|c| c.get(key)).filter(|v| !v.is_null())
    }

    fn sticker(&self, key: &str) -> Option<&'a Value> {
        self.d.get("stickers").and_then(|c| c.get(key))
    }

    fn sticker_bool(&self, key: &str) -> bool {
        self.sticker(key).is_some_and(truthy)
    }

    fn sort_id(&self) -> Option<i64> {
        self.d.get("sort_id").and_then(Value::as_i64)
    }
}

/// `_edition_idx(edition)`.
fn edition_idx(e: &Value) -> f64 {
    if !truthy(e) {
        return 0.0;
    }
    let has = |k: &str| e.get(k).is_some_and(truthy);
    if has("foil") {
        1.0
    } else if has("holo") {
        2.0
    } else if has("polychrome") {
        3.0
    } else if has("negative") {
        4.0
    } else {
        0.0
    }
}

// ------------------------------------------------------------------------------------------------ the state view
/// The parts of `ShopSnapshot.raw` the rows read.
struct Raw<'a> {
    game: &'a Value,
    areas: &'a Value,
    current_round: &'a Value,
}

impl<'a> Raw<'a> {
    fn new(snap: &'a Value) -> Result<Raw<'a>, ObsError> {
        Ok(Raw {
            game: snap.get("game").ok_or_else(|| bad("snapshot without game"))?,
            areas: snap.get("areas").ok_or_else(|| bad("snapshot without areas"))?,
            current_round: snap.get("current_round").unwrap_or(&Value::Null),
        })
    }

    fn area(&self, name: &str) -> &'a [Value] {
        self.areas.get(name).and_then(Value::as_array).map_or(&[], Vec::as_slice)
    }

    fn scalar(&self, key: &str, default: f64) -> Result<f64, ObsError> {
        get_num(self.game, key, default)
    }

    /// `rust_shop_state.can_afford(raw, cost)`: `cost <= 0 or cost <= dollars - bankrupt_at`.
    fn can_afford(&self, cost: f64) -> Result<bool, ObsError> {
        if cost <= 0.0 {
            return Ok(true);
        }
        Ok(cost <= self.scalar("dollars", 0.0)? - self.scalar("bankrupt_at", 0.0)?)
    }
}

// ------------------------------------------------------------------------------------------------ the encoders
/// `encode_playing_card(card, position, raw)`.
fn encode_playing_card(c: &CardV, position: u32, out: &mut [f32]) -> Result<(), ObsError> {
    let v = &mut out[..D_PLAYING_CARD];
    let base = c.d.get("base").filter(|b| truthy(b));
    let pos = f64::from(position) / 20.0;
    let Some(base) = base.filter(|_| !c.facing_back()) else {
        v[7] = 1.0;
        v[12] = pos as f32;
        return Ok(());
    };
    let id = py_int(num(base.get("id").unwrap_or(&Value::Null), "base.id")?, "base.id")?;
    let rank = base.get("value").map(value_str).unwrap_or_default();
    let suit = base.get("suit").map(value_str).unwrap_or_default();
    let times_played = get_num(base, "times_played", 0.0)?;
    let suit_idx = match suit.as_str() {
        "Hearts" => 0.0,
        "Diamonds" => 1.0,
        "Clubs" => 2.0,
        "Spades" => 3.0,
        _ => 0.0,
    };
    let rank_chips = match rank.as_str() {
        "2" => 2.0,
        "3" => 3.0,
        "4" => 4.0,
        "5" => 5.0,
        "6" => 6.0,
        "7" => 7.0,
        "8" => 8.0,
        "9" => 9.0,
        "10" | "Jack" | "Queen" | "King" => 10.0,
        "Ace" => 11.0,
        _ => 0.0,
    };
    let enh = match c.center {
        "m_bonus" => 1.0,
        "m_mult" => 2.0,
        "m_wild" => 3.0,
        "m_glass" => 4.0,
        "m_steel" => 5.0,
        "m_stone" => 6.0,
        "m_gold" => 7.0,
        "m_lucky" => 8.0,
        _ => 0.0,
    };
    let seal = match c.d.get("seal").and_then(Value::as_str) {
        Some("Gold") => 1.0,
        Some("Red") => 2.0,
        Some("Blue") => 3.0,
        Some("Purple") => 4.0,
        _ => 0.0,
    };
    let debuff = c.debuff();
    v[0] = (id / 14.0) as f32;
    v[1] = (suit_idx / 3.0) as f32;
    v[2] = (rank_chips / 11.0) as f32;
    v[3] = (enh / 8.0) as f32;
    v[4] = (edition_idx(c.edition()) / 4.0) as f32;
    v[5] = (seal / 4.0) as f32;
    v[6] = f32::from(u8::from(debuff));
    v[7] = 0.0;
    v[8] = f32::from(u8::from(id == 11.0 || id == 12.0 || id == 13.0));
    // `bool(raw.get("splash", 0)) or not card.debuff`: the snapshot's game section has no "splash" key.
    v[9] = f32::from(u8::from(!debuff));
    v[10] = log_scale(c.ab_num("bonus", 0.0)? + c.ab_num("perma_bonus", 0.0)?) as f32;
    v[11] = log_scale(times_played) as f32;
    v[12] = pos as f32;
    Ok(())
}

/// `str(x)` of a snapshot string field.
fn value_str(v: &Value) -> String {
    match v {
        Value::String(s) => s.clone(),
        other => other.to_string(),
    }
}

/// `encode_joker(card, position, raw)`, with `_ability`'s `PER_FRAME_FIELDS` override.
fn encode_joker(c: &CardV, position: u32, out: &mut [f32]) -> Result<(), ObsError> {
    let v = &mut out[..D_JOKER];
    let pos = f64::from(position) / 20.0;
    if c.facing_back() {
        v[9] = pos as f32;
        return Ok(());
    }
    let fix = per_frame(c.center);
    let ab_num = |key: &str, default: f64| -> Result<f64, ObsError> {
        if let Some((f, val)) = &fix
            && *f == key
        {
            return num(val, key);
        }
        c.ab_num(key, default)
    };
    let n = f64::from(num_center_keys().max(1));
    v[0] = (f64::from(center_key_id(c.center)) / n) as f32;
    v[1] = match c.cost_field("base_cost") {
        Some(b) if truthy(b) => py_min(num(b, "base_cost")? / 20.0, 1.0) as f32,
        _ => 0.0,
    };
    v[2] = (edition_idx(c.edition()) / 4.0) as f32;
    let sell = c.cost_field("sell_cost").ok_or_else(|| bad("joker without sell_cost"))?;
    v[3] = log_scale(num(sell, "sell_cost")?) as f32;
    v[4] = f32::from(u8::from(c.sticker_bool("eternal")));
    let perishable = c.sticker_bool("perishable");
    v[5] = f32::from(u8::from(perishable));
    v[6] = if perishable {
        let tally = c.sticker("perish_tally").ok_or_else(|| bad("perishable joker without perish_tally"))?;
        (num(tally, "perish_tally")? / 5.0) as f32
    } else {
        1.0
    };
    v[7] = f32::from(u8::from(c.sticker_bool("rental")));
    v[8] = f32::from(u8::from(c.debuff()));
    v[9] = pos as f32;
    v[10] = log_scale(ab_num("mult", 0.0)? + ab_num("t_mult", 0.0)?) as f32;
    v[11] = ab_num("x_mult", 1.0)? as f32;
    v[12] = log_scale(ab_num("t_chips", 0.0)? + ab_num("bonus", 0.0)?) as f32;
    match c.ab("extra") {
        Some(Value::Object(o)) if nonfinite(o).is_none() => {
            let mut total = 0.0f64;
            for val in o.values() {
                if let Some(x) = pynum(val) {
                    total += x;
                }
            }
            v[13] = log_scale(total) as f32;
        }
        Some(e) => {
            if let Some(x) = pynum(e) {
                v[13] = log_scale(x) as f32;
            }
        }
        None => {}
    }
    v[14] = f32::from(u8::from(!c.debuff()));
    Ok(())
}

/// `_CARD_SET_IDX.get(set, 0)`.
fn card_set_idx(set: &str) -> f64 {
    match set {
        "Enhanced" => 1.0,
        "Joker" => 2.0,
        "Tarot" => 3.0,
        "Planet" => 4.0,
        "Spectral" => 5.0,
        "Voucher" => 6.0,
        "Booster" => 7.0,
        "Back" => 8.0,
        "Edition" => 9.0,
        _ => 0.0, // "", "Default"
    }
}

/// `encode_consumable(card, raw)`.
fn encode_consumable(c: &CardV, raw: &Raw, out: &mut [f32]) -> Result<(), ObsError> {
    let v = &mut out[..D_CONSUMABLE];
    let n = f64::from(num_center_keys().max(1));
    v[0] = (f64::from(center_key_id(c.center)) / n) as f32;
    v[1] = (card_set_idx(c.set()) / 9.0) as f32;
    let sell = c.cost_field("sell_cost").ok_or_else(|| bad("consumable without sell_cost"))?;
    v[2] = log_scale(num(sell, "sell_cost")?) as f32;
    v[3] = f32::from(u8::from(can_use(c, raw)?));
    let empty = Map::new();
    let cfg = c.consumeable().unwrap_or(&empty);
    let max_h = cfg.get("max_highlighted").map_or(Ok(0.0), |x| num(x, "max_highlighted"))?;
    let min_h = cfg.get("min_highlighted").map_or(Ok(0.0), |x| num(x, "min_highlighted"))?;
    v[4] = f32::from(u8::from(max_h > 0.0));
    v[5] = (py_min(max_h, 5.0) / 5.0) as f32;
    v[6] = (py_min(min_h, 5.0) / 5.0) as f32;
    Ok(())
}

/// `encode_shop_item(card, raw)`.
fn encode_shop_item(c: &CardV, raw: &Raw, out: &mut [f32]) -> Result<(), ObsError> {
    let v = &mut out[..D_SHOP];
    let n = f64::from(num_center_keys().max(1));
    v[0] = (f64::from(center_key_id(c.center)) / n) as f32;
    let set = c.set();
    v[1] = (card_set_idx(set) / 9.0) as f32;
    let cost = num(c.cost_field("cost").ok_or_else(|| bad("shop item without cost"))?, "cost")?;
    v[2] = log_scale(cost) as f32;
    v[3] = f32::from(u8::from(raw.can_afford(cost)?));
    v[4] = match set {
        "Joker" => {
            let e = c.edition();
            let negative = e.is_object() && e.get("negative").is_some_and(truthy);
            let free = (raw.area("jokers").len() as f64) < raw.scalar("joker_slots", 5.0)?;
            f32::from(u8::from(free || negative))
        }
        "Tarot" | "Planet" | "Spectral" => {
            f32::from(u8::from((raw.area("consumables").len() as f64) < raw.scalar("consumable_slots", 2.0)?))
        }
        _ => 1.0,
    };
    v[5] = (edition_idx(c.edition()) / 4.0) as f32;
    v[6] = f32::from(u8::from(c.sticker_bool("eternal")));
    v[7] = f32::from(u8::from(c.sticker_bool("perishable")));
    v[8] = f32::from(u8::from(c.sticker_bool("rental")));
    Ok(())
}

// ------------------------------------------------------------------------------------------------ the consumable gate
const ALWAYS_USABLE: [&str; 3] = ["c_hermit", "c_temperance", "c_black_hole"];
const NEED_CONSUMABLE_SLOT: [&str; 3] = ["c_fool", "c_emperor", "c_high_priestess"];
const NEED_JOKER_SLOT: [&str; 3] = ["c_judgement", "c_soul", "c_wraith"];
const NEED_ELIGIBLE_JOKER: [&str; 3] = ["c_wheel_of_fortune", "c_ectoplasm", "c_hex"];
const NEED_HAND_CARDS: [&str; 6] = ["c_familiar", "c_grim", "c_incantation", "c_immolate", "c_sigil", "c_ouija"];
const PLANET_KEYS: [&str; 12] = [
    "c_mercury", "c_venus", "c_earth", "c_mars", "c_jupiter", "c_saturn", "c_uranus", "c_neptune", "c_pluto",
    "c_planet_x", "c_ceres", "c_eris",
];

/// `can_use_consumable(card, highlighted=..., ...)` over the snapshot view.
fn can_use_consumable(c: &CardV, highlighted: &[&Value], raw: &Raw) -> Result<bool, ObsError> {
    let key = c.center;
    if PLANET_KEYS.contains(&key) || ALWAYS_USABLE.contains(&key) {
        return Ok(true);
    }
    let empty = Map::new();
    let cfg = c.consumeable().unwrap_or(&empty); // `_config(card)`
    if cfg.get("hand_type").is_some_and(truthy) {
        return Ok(true);
    }
    let consumables = raw.area("consumables");
    let jokers = raw.area("jokers");
    let consumable_limit = raw.scalar("consumable_slots", 2.0)?;
    let joker_limit = raw.scalar("joker_slots", 5.0)?;
    if NEED_CONSUMABLE_SLOT.contains(&key) {
        let me = c.sort_id();
        let held = consumables.iter().any(|x| x.get("sort_id").and_then(Value::as_i64) == me && me.is_some());
        let effective = consumables.len() as f64 - if held { 1.0 } else { 0.0 };
        if effective < consumable_limit {
            if key == "c_fool" {
                let ltp = raw.game.get("last_tarot_planet").unwrap_or(&Value::Null);
                return Ok(truthy(ltp) && ltp.as_str() != Some("c_fool"));
            }
            return Ok(true);
        }
        return Ok(false);
    }
    if NEED_JOKER_SLOT.contains(&key) {
        return Ok((jokers.len() as f64) < joker_limit);
    }
    if NEED_ELIGIBLE_JOKER.contains(&key) {
        return Ok(jokers.iter().any(|j| !j.get("edition").is_some_and(truthy) && !j.get("debuff").is_some_and(truthy)));
    }
    if key == "c_ankh" {
        return Ok(!jokers.is_empty() && joker_limit > 1.0);
    }
    if key == "c_aura" {
        return Ok(highlighted.len() == 1 && !highlighted[0].get("edition").is_some_and(truthy));
    }
    if NEED_HAND_CARDS.contains(&key) {
        return Ok(raw.area("hand").len() > 1);
    }
    if let Some(max_h) = cfg.get("max_highlighted").filter(|x| truthy(x)) {
        let max_h = num(max_h, "max_highlighted")?;
        let min_h = cfg.get("min_highlighted").map_or(Ok(1.0), |x| num(x, "min_highlighted"))?;
        let mod_num = cfg.get("mod_num").map_or(Ok(max_h), |x| num(x, "mod_num"))?;
        let n = highlighted.len() as f64;
        return Ok(min_h <= n && n <= mod_num);
    }
    Ok(false)
}

/// `_selection_size(card)`.
fn selection_size(c: &CardV) -> Result<Option<f64>, ObsError> {
    if c.center == "c_aura" {
        return Ok(Some(1.0));
    }
    let empty = Map::new();
    let cfg = c.consumeable().unwrap_or(&empty); // `_config(card)`
    if cfg.get("max_highlighted").is_some_and(truthy) {
        let m = cfg.get("min_highlighted").map_or(Ok(1.0), |x| num(x, "min_highlighted"))?;
        if m.fract() != 0.0 {
            return Err(bad(format!("min_highlighted {m} is not an int")));
        }
        return Ok(Some(m)); // an integral value (Python's int from centers.json), compared exactly below
    }
    Ok(None)
}

/// `_ok(card, raw, sel)`.
fn ok_sel(c: &CardV, raw: &Raw, sel: &[usize]) -> Result<bool, ObsError> {
    let hand = raw.area("hand");
    let hl: Vec<&Value> = sel.iter().map(|&i| &hand[i]).collect();
    can_use_consumable(c, &hl, raw)
}

/// Next k-combination of 0..n in lexicographic order (`itertools.combinations`), in place; false at the end.
fn next_combination(idx: &mut [usize], n: usize) -> bool {
    let k = idx.len();
    let mut i = k;
    while i > 0 {
        i -= 1;
        if idx[i] != i + n - k {
            idx[i] += 1;
            for j in i + 1..k {
                idx[j] = idx[j - 1] + 1;
            }
            return true;
        }
    }
    false
}

/// `default_use_targets(card, raw)`.
fn default_use_targets(c: &CardV, raw: &Raw) -> Result<Option<Vec<usize>>, ObsError> {
    let Some(min_h) = selection_size(c)? else { return Ok(None) };
    let n = raw.area("hand").len();
    if (n as f64) < min_h {
        return Ok(None);
    }
    // range(min_h) for min_h <= 0 is empty; combinations(range(n), r < 0) raises, never reached (default first).
    let k = if min_h > 0.0 { min_h as usize } else { 0 }; // min_h <= n here
    let default: Vec<usize> = (0..k).collect();
    if ok_sel(c, raw, &default)? {
        return Ok(Some(default));
    }
    if min_h < 0.0 {
        return Err(bad("combinations with a negative size"));
    }
    let mut sel: Vec<usize> = (0..k).collect();
    if k <= n {
        loop {
            if sel != default && ok_sel(c, raw, &sel)? {
                return Ok(Some(sel));
            }
            if !next_combination(&mut sel, n) {
                break;
            }
        }
    }
    Ok(None)
}

/// `consumable_block_reason(card, raw) is None`.
fn can_use(c: &CardV, raw: &Raw) -> Result<bool, ObsError> {
    let selection = default_use_targets(c, raw)?;
    if selection.is_none() && selection_size(c)?.is_some() {
        return Ok(false);
    }
    ok_sel(c, raw, selection.as_deref().unwrap_or(&[]))
}

// ------------------------------------------------------------------------------------------------ the rows
/// `_cost(raw, t, card)`.
fn row_cost(raw: &Raw, t: u8, card: Option<&CardV>) -> Result<f64, ObsError> {
    if matches!(t, BUY | REDEEM | OPEN | BUY_USE)
        && let Some(c) = card
    {
        // int(getattr(card, "cost", 0) or 0)
        return match c.cost_field("cost") {
            Some(v) if truthy(v) => py_int(num(v, "cost")?, "cost"),
            _ => Ok(0.0),
        };
    }
    if t == REROLL {
        let cr = if truthy(raw.current_round) { raw.current_round } else { &Value::Null };
        if get_num(cr, "free_rerolls", 0.0)? > 0.0 {
            return Ok(0.0);
        }
        return py_int(get_num(cr, "reroll_cost", 5.0)?, "reroll_cost");
    }
    Ok(0.0)
}

/// `describe(raw, phase, table, cap, swaps)` on a snapshot: `cap * n_features(swaps)` floats, row-major. With `swaps`
/// (shop08 plan 3.3) a SwapJokersLeft row in phase `shop` describes the moving joker j: `JOKER` = `encode_joker` of
/// joker j, `KEY` its center key id, `ENTITY` (j + 1) / 10, `AFFORD` 1, `VALID` 1, `SWAP` 1; every other column 0.
pub fn describe(snap: &Value, phase: Phase, table: &[TableEntry], cap: usize, swaps: bool) -> Result<Vec<f32>, ObsError> {
    describe_with(snap, phase, table, cap, swaps, false)
}

/// [`describe`] with `public` (shop09 obs v2, `describe(..., public=True)`): each CARD block passes through
/// `public_view.scrub_shop_card` (column 11 zeroed; a face-up Stone's rank, suit, rank chips and face flag zeroed).
pub fn describe_with(
    snap: &Value,
    phase: Phase,
    table: &[TableEntry],
    cap: usize,
    swaps: bool,
    public: bool,
) -> Result<Vec<f32>, ObsError> {
    let nf = n_features(swaps);
    let mut out = vec![0.0f32; cap * nf];
    if !SHOP_PHASES.contains(&phase) {
        return Ok(out);
    }
    let raw = Raw::new(snap)?;
    for (i, fa) in table.iter().take(cap).enumerate() {
        let t = fa.action_type;
        if swaps && t == SWAP_J_L && phase == Phase::Shop {
            let row = &mut out[i * nf..(i + 1) * nf];
            let j = fa.entity.ok_or_else(|| bad("a SwapJokersLeft entry without an entity"))?;
            let jokers = raw.area("jokers");
            let c = CardV::new(jokers.get(j as usize).ok_or_else(|| bad("a SwapJokersLeft entry past the jokers"))?)?;
            encode_joker(&c, j, &mut row[JOKER0..JOKER0 + D_JOKER])?;
            row[KEY] = center_key_id(c.center) as f32;
            row[ENTITY] = ((f64::from(j) + 1.0) / 10.0) as f32;
            row[AFFORD] = 1.0;
            row[VALID] = 1.0;
            row[SWAP] = 1.0;
            continue;
        }
        if !(REROLL..=PICK).contains(&t) {
            continue;
        }
        let n_cards = fa.cards.as_ref().map_or(0, |c| c.len());
        fill_row(&raw, t, fa.entity, n_cards, public, &mut out[i * nf..(i + 1) * nf])?;
    }
    Ok(out)
}

/// Columns 0-61 of the row of table entry `(t, e)` with `n_cards` card targets (`shop_view`'s layout): TYPE, COST,
/// AFFORD, the SHOP / JOKER / CONS / CARD block of the target, KEY, ENTITY, NCARDS, VALID. `t` is one of the ten shop
/// types, or BuyAndUse (obs v3), which reads as a BuyCard row of the same item without a TYPE column.
fn fill_row(raw: &Raw, t: u8, e: Option<u32>, n_cards: usize, public: bool, row: &mut [f32]) -> Result<(), ObsError> {
    if (REROLL..=PICK).contains(&t) {
        row[TYPE0 + usize::from(t - REROLL)] = 1.0;
    }
    let pool = target_area(t).map_or(&[][..], |a| raw.area(a));
    let card = match e {
        Some(e) if (e as usize) < pool.len() => Some(CardV::new(&pool[e as usize])?),
        _ => None,
    };
    let cost = row_cost(raw, t, card.as_ref())?;
    // cost_feature: np.float32(np.log1p(max(float(dollars), 0.0)))
    row[COST] = py_min_max0(cost).ln_1p() as f32;
    row[AFFORD] = if cost > 0.0 { f32::from(u8::from(raw.can_afford(cost)?)) } else { 1.0 };
    if let Some(c) = &card {
        let e = e.expect("a card has an entity");
        let s = c.set();
        if matches!(t, BUY | REDEEM | OPEN | BUY_USE) {
            encode_shop_item(c, raw, &mut row[SHOP0..SHOP0 + D_SHOP])?;
        }
        if s == "Joker" {
            encode_joker(c, e, &mut row[JOKER0..JOKER0 + D_JOKER])?;
        } else if matches!(s, "Tarot" | "Planet" | "Spectral") {
            encode_consumable(c, raw, &mut row[CONS0..CONS0 + D_CONSUMABLE])?;
        } else if matches!(s, "Default" | "Enhanced") {
            encode_playing_card(c, e, &mut row[CARD0..CARD0 + D_PLAYING_CARD])?;
            if public {
                crate::public::scrub_shop_card(&mut row[CARD0..CARD0 + D_PLAYING_CARD], c.center == crate::public::STONE, c.facing_back());
            }
        }
        row[KEY] = center_key_id(c.center) as f32;
    }
    row[ENTITY] = match e {
        None => 0.0,
        Some(e) => ((f64::from(e) + 1.0) / 10.0) as f32,
    };
    row[NCARDS] = (n_cards as f64 / 5.0) as f32;
    row[VALID] = 1.0;
    Ok(())
}

/// `max(x, 0.0)` (Python: `x` unless `0.0 > x`).
fn py_min_max0(x: f64) -> f64 {
    if 0.0 > x { 0.0 } else { x }
}

// ------------------------------------------------------------------------------------------------ direct &GameState path
// Reproduces `describe_with(&game.snapshot(), ...)` and `shop_refs_v3` bit for bit without constructing a JSON snapshot.

/// Matches `snapshot::num(x)` -> `pynum` round-trip: `-0.0` becomes `+0.0`, all other finite/non-finite floats stay bit-exact.
#[inline]
fn snap_num(x: f64) -> f64 {
    if x == 0.0 { 0.0 } else { x }
}

#[inline]
fn target_area_id(t: u8) -> Option<AreaId> {
    match t {
        BUY | BUY_USE => Some(AreaId::ShopJokers),
        SELL_JOKER => Some(AreaId::Jokers),
        SELL_CONS | USE => Some(AreaId::Consumables),
        REDEEM => Some(AreaId::ShopVouchers),
        OPEN => Some(AreaId::ShopBooster),
        PICK => Some(AreaId::PackCards),
        _ => None,
    }
}

#[inline]
fn gs_can_afford(gs: &GameState, cost: f64) -> bool {
    if cost <= 0.0 {
        return true;
    }
    cost <= snap_num(gs.dollars) - snap_num(gs.bankrupt_at)
}

#[inline]
fn gs_edition_idx(c: &Card) -> f64 {
    match c.edition.as_ref().map(|e| e.kind) {
        Some(EditionKind::Foil) => 1.0,
        Some(EditionKind::Holo) => 2.0,
        Some(EditionKind::Polychrome) => 3.0,
        Some(EditionKind::Negative) => 4.0,
        None => 0.0,
    }
}

fn encode_playing_card_gs(c: &Card, fc: &FastCenter, position: u32, out: &mut [f32]) -> Result<(), ObsError> {
    let v = &mut out[..D_PLAYING_CARD];
    let pos = f64::from(position) / 20.0;
    let Some(base) = c.base.as_ref().filter(|_| c.facing != Facing::Back) else {
        v[7] = 1.0;
        v[12] = pos as f32;
        return Ok(());
    };
    let id = f64::from(base.id());
    let suit_idx = match base.suit {
        Suit::Hearts => 0.0,
        Suit::Diamonds => 1.0,
        Suit::Clubs => 2.0,
        Suit::Spades => 3.0,
    };
    let rank_chips = match base.value {
        Rank::Two => 2.0,
        Rank::Three => 3.0,
        Rank::Four => 4.0,
        Rank::Five => 5.0,
        Rank::Six => 6.0,
        Rank::Seven => 7.0,
        Rank::Eight => 8.0,
        Rank::Nine => 9.0,
        Rank::Ten | Rank::Jack | Rank::Queen | Rank::King => 10.0,
        Rank::Ace => 11.0,
    };
    let seal = match c.seal {
        Some(Seal::Gold) => 1.0,
        Some(Seal::Red) => 2.0,
        Some(Seal::Blue) => 3.0,
        Some(Seal::Purple) => 4.0,
        None => 0.0,
    };
    let debuff = c.debuff;
    v[0] = (id / 14.0) as f32;
    v[1] = (suit_idx / 3.0) as f32;
    v[2] = (rank_chips / 11.0) as f32;
    v[3] = (fc.enh_idx / 8.0) as f32;
    v[4] = (gs_edition_idx(c) / 4.0) as f32;
    v[5] = (seal / 4.0) as f32;
    v[6] = f32::from(u8::from(debuff));
    v[7] = 0.0;
    v[8] = f32::from(u8::from(matches!(base.value, Rank::Jack | Rank::Queen | Rank::King)));
    v[9] = f32::from(u8::from(!debuff));
    v[10] = log_scale(snap_num(c.ability.bonus) + snap_num(c.ability.perma_bonus)) as f32;
    v[11] = log_scale(snap_num(base.times_played)) as f32;
    v[12] = pos as f32;
    Ok(())
}

fn encode_joker_gs(c: &Card, fc: &FastCenter, position: u32, out: &mut [f32]) -> Result<(), ObsError> {
    let v = &mut out[..D_JOKER];
    let pos = f64::from(position) / 20.0;
    if c.facing == Facing::Back {
        v[9] = pos as f32;
        return Ok(());
    }
    let n = f64::from(centers().n.max(1));
    v[0] = (f64::from(fc.key_id) / n) as f32;
    let bc = snap_num(c.base_cost);
    v[1] = if bc != 0.0 { py_min(bc / 20.0, 1.0) as f32 } else { 0.0 };
    v[2] = (gs_edition_idx(c) / 4.0) as f32;
    v[3] = log_scale(snap_num(c.sell_cost)) as f32;
    v[4] = f32::from(u8::from(c.ability.eternal));
    let perishable = c.ability.perishable;
    v[5] = f32::from(u8::from(perishable));
    v[6] = if perishable {
        let tally = c.ability.perish_tally.get().ok_or_else(|| bad("perishable joker without perish_tally"))?;
        (snap_num(tally) / 5.0) as f32
    } else {
        1.0
    };
    v[7] = f32::from(u8::from(c.ability.rental));
    v[8] = f32::from(u8::from(c.debuff));
    v[9] = pos as f32;
    let mult = fc.per_frame_mult.unwrap_or_else(|| snap_num(c.ability.mult));
    let x_mult = fc.per_frame_x_mult.unwrap_or_else(|| snap_num(c.ability.x_mult));
    v[10] = log_scale(mult + snap_num(c.ability.t_mult)) as f32;
    v[11] = x_mult as f32;
    v[12] = log_scale(snap_num(c.ability.t_chips) + snap_num(c.ability.bonus)) as f32;
    match &c.ability.extra {
        Extra::Nil | Extra::Str(_) => {}
        Extra::Num(x) => {
            v[13] = log_scale(snap_num(*x)) as f32;
        }
        Extra::Table(t) => {
            // Sum numeric/bool fields in lexicographic key order to match serde_json::Map (BTreeMap).
            let mut pairs: [(&'static str, f64); 16] = [("", 0.0); 16];
            let mut len = 0usize;
            let mut spill: Vec<(&'static str, f64)> = Vec::new();
            let mut sorted = true;
            let mut prev_k: Option<&str> = None;
            for (k, ev) in t.entries() {
                let x = match ev {
                    ExtraVal::Num(x) => snap_num(*x),
                    ExtraVal::Bool(b) => f64::from(u8::from(*b)),
                    ExtraVal::Str(_) => continue,
                };
                if let Some(pk) = prev_k
                    && k < pk
                {
                    sorted = false;
                }
                prev_k = Some(k);
                if spill.is_empty() && len < pairs.len() {
                    pairs[len] = (k, x);
                    len += 1;
                } else {
                    if spill.is_empty() {
                        spill.extend_from_slice(&pairs[..len]);
                    }
                    spill.push((k, x));
                }
            }
            let mut total = 0.0f64;
            if spill.is_empty() {
                if !sorted {
                    pairs[..len].sort_unstable_by(|a, b| a.0.cmp(b.0));
                }
                for &(_, x) in &pairs[..len] {
                    total += x;
                }
            } else {
                if !sorted {
                    spill.sort_unstable_by(|a, b| a.0.cmp(b.0));
                }
                for &(_, x) in &spill {
                    total += x;
                }
            }
            v[13] = log_scale(total) as f32;
        }
    }
    v[14] = f32::from(u8::from(!c.debuff));
    Ok(())
}

fn gs_can_use_consumable_sel(c: &Card, fc: &FastCenter, gs: &GameState, sel_len: usize, first_has_no_ed: bool) -> bool {
    match fc.cons_gate {
        GATE_ALWAYS => true,
        GATE_FOOL | GATE_NEED_CONS_SLOT => {
            let consumables = gs.areas.consumables();
            let held = consumables.iter().any(|x| x.sort_id == c.sort_id);
            let effective = consumables.len() as f64 - if held { 1.0 } else { 0.0 };
            if effective < snap_num(gs.consumable_slots) {
                if fc.cons_gate == GATE_FOOL {
                    gs.last_tarot_planet.is_some_and(|k| k.key() != "c_fool")
                } else {
                    true
                }
            } else {
                false
            }
        }
        GATE_NEED_JOKER_SLOT => (gs.areas.jokers().len() as f64) < snap_num(gs.joker_slots),
        GATE_NEED_ELIGIBLE_JOKER => gs.areas.jokers().iter().any(|j| j.edition.is_none() && !j.debuff),
        GATE_ANKH => !gs.areas.jokers().is_empty() && snap_num(gs.joker_slots) > 1.0,
        GATE_AURA => sel_len == 1 && first_has_no_ed,
        GATE_NEED_HAND_CARDS => gs.areas.hand().len() > 1,
        _ => {
            if let Some(max_h) = fc.cfg_max_h_truthy {
                let min_h = fc.cfg_min_h.unwrap_or(1.0);
                let mod_num = fc.cfg_mod_num.unwrap_or(max_h);
                let n = sel_len as f64;
                min_h <= n && n <= mod_num
            } else {
                false
            }
        }
    }
}

fn gs_can_use(c: &Card, fc: &FastCenter, gs: &GameState) -> Result<bool, ObsError> {
    if fc.cons_gate == GATE_AURA {
        // selection_size == Some(1.0); needs at least one hand card with no edition.
        return Ok(gs.areas.hand().iter().any(|h| h.edition.is_none()));
    }
    if fc.cfg_max_h_truthy.is_some() {
        let min_h = fc.cfg_min_h.unwrap_or(1.0);
        if min_h.fract() != 0.0 {
            return Err(bad(format!("min_highlighted {min_h} is not an int")));
        }
        let n = gs.areas.hand().len();
        if (n as f64) < min_h {
            return Ok(false);
        }
        let k = if min_h > 0.0 { min_h as usize } else { 0 };
        if gs_can_use_consumable_sel(c, fc, gs, k, false) {
            return Ok(true);
        }
        if min_h < 0.0 {
            return Err(bad("combinations with a negative size"));
        }
        // For non-Aura consumables, can_use_consumable depends only on selection length `k`,
        // so if the default k-tuple failed, no other k-tuple can succeed.
        return Ok(false);
    }
    Ok(gs_can_use_consumable_sel(c, fc, gs, 0, false))
}

fn encode_consumable_gs(c: &Card, fc: &FastCenter, gs: &GameState, out: &mut [f32]) -> Result<(), ObsError> {
    let v = &mut out[..D_CONSUMABLE];
    let n = f64::from(centers().n.max(1));
    v[0] = (f64::from(fc.key_id) / n) as f32;
    v[1] = (fc.set_idx / 9.0) as f32;
    v[2] = log_scale(snap_num(c.sell_cost)) as f32;
    v[3] = f32::from(u8::from(gs_can_use(c, fc, gs)?));
    v[4] = f32::from(u8::from(fc.enc_max_h > 0.0));
    v[5] = (py_min(fc.enc_max_h, 5.0) / 5.0) as f32;
    v[6] = (py_min(fc.enc_min_h, 5.0) / 5.0) as f32;
    Ok(())
}

fn encode_shop_item_gs(c: &Card, fc: &FastCenter, gs: &GameState, out: &mut [f32]) -> Result<(), ObsError> {
    let v = &mut out[..D_SHOP];
    let n = f64::from(centers().n.max(1));
    v[0] = (f64::from(fc.key_id) / n) as f32;
    v[1] = (fc.set_idx / 9.0) as f32;
    let cost = snap_num(c.cost);
    v[2] = log_scale(cost) as f32;
    v[3] = f32::from(u8::from(gs_can_afford(gs, cost)));
    v[4] = match fc.set_kind {
        SET_JOKER => {
            let negative = c.edition.as_ref().is_some_and(|e| e.kind == EditionKind::Negative);
            let free = (gs.areas.jokers().len() as f64) < snap_num(gs.joker_slots);
            f32::from(u8::from(free || negative))
        }
        SET_CONS => f32::from(u8::from((gs.areas.consumables().len() as f64) < snap_num(gs.consumable_slots))),
        _ => 1.0,
    };
    v[5] = (gs_edition_idx(c) / 4.0) as f32;
    v[6] = f32::from(u8::from(c.ability.eternal));
    v[7] = f32::from(u8::from(c.ability.perishable));
    v[8] = f32::from(u8::from(c.ability.rental));
    Ok(())
}

fn row_cost_gs(gs: &GameState, t: u8, card: Option<&Card>) -> Result<f64, ObsError> {
    if matches!(t, BUY | REDEEM | OPEN | BUY_USE)
        && let Some(c) = card
    {
        let cost = snap_num(c.cost);
        return if cost != 0.0 { py_int(cost, "cost") } else { Ok(0.0) };
    }
    if t == REROLL {
        if snap_num(gs.current_round.free_rerolls) > 0.0 {
            return Ok(0.0);
        }
        return py_int(snap_num(gs.current_round.reroll_cost), "reroll_cost");
    }
    Ok(0.0)
}

fn fill_row_gs(gs: &GameState, t: u8, e: Option<u32>, n_cards: usize, public: bool, row: &mut [f32]) -> Result<(), ObsError> {
    if (REROLL..=PICK).contains(&t) {
        row[TYPE0 + usize::from(t - REROLL)] = 1.0;
    }
    let card: Option<&Card> = match (target_area_id(t), e) {
        (Some(area), Some(idx)) => gs.areas.get(area).get(idx as usize),
        _ => None,
    };
    let cost = row_cost_gs(gs, t, card)?;
    row[COST] = py_min_max0(cost).ln_1p() as f32;
    row[AFFORD] = if cost > 0.0 { f32::from(u8::from(gs_can_afford(gs, cost))) } else { 1.0 };
    if let Some(c) = card {
        let e = e.expect("a card has an entity");
        let fc = fast_center(c);
        if matches!(t, BUY | REDEEM | OPEN | BUY_USE) {
            encode_shop_item_gs(c, fc, gs, &mut row[SHOP0..SHOP0 + D_SHOP])?;
        }
        match fc.set_kind {
            SET_JOKER => encode_joker_gs(c, fc, e, &mut row[JOKER0..JOKER0 + D_JOKER])?,
            SET_CONS => encode_consumable_gs(c, fc, gs, &mut row[CONS0..CONS0 + D_CONSUMABLE])?,
            SET_PLAYING => {
                encode_playing_card_gs(c, fc, e, &mut row[CARD0..CARD0 + D_PLAYING_CARD])?;
                if public {
                    crate::public::scrub_shop_card(&mut row[CARD0..CARD0 + D_PLAYING_CARD], fc.is_stone, c.facing == Facing::Back);
                }
            }
            _ => {}
        }
        row[KEY] = fc.key_id as f32;
    }
    row[ENTITY] = match e {
        None => 0.0,
        Some(e) => ((f64::from(e) + 1.0) / 10.0) as f32,
    };
    row[NCARDS] = (n_cards as f64 / 5.0) as f32;
    row[VALID] = 1.0;
    Ok(())
}

fn describe_gs(gs: &GameState, phase: Phase, table: &[TableEntry], cap: usize, swaps: bool, public: bool) -> Result<Vec<f32>, ObsError> {
    let nf = n_features(swaps);
    let mut out = vec![0.0f32; cap * nf];
    if !SHOP_PHASES.contains(&phase) {
        return Ok(out);
    }
    for (i, fa) in table.iter().take(cap).enumerate() {
        let t = fa.action_type;
        if swaps && t == SWAP_J_L && phase == Phase::Shop {
            let row = &mut out[i * nf..(i + 1) * nf];
            let j = fa.entity.ok_or_else(|| bad("a SwapJokersLeft entry without an entity"))?;
            let c = gs.areas.jokers().get(j as usize).ok_or_else(|| bad("a SwapJokersLeft entry past the jokers"))?;
            let fc = fast_center(c);
            encode_joker_gs(c, fc, j, &mut row[JOKER0..JOKER0 + D_JOKER])?;
            row[KEY] = fc.key_id as f32;
            row[ENTITY] = ((f64::from(j) + 1.0) / 10.0) as f32;
            row[AFFORD] = 1.0;
            row[VALID] = 1.0;
            row[SWAP] = 1.0;
            continue;
        }
        if !(REROLL..=PICK).contains(&t) {
            continue;
        }
        let n_cards = fa.cards.as_ref().map_or(0, |c| c.len());
        fill_row_gs(gs, t, fa.entity, n_cards, public, &mut out[i * nf..(i + 1) * nf])?;
    }
    Ok(out)
}

/// `ShopActionsWrapper._augment`'s key for the live game: directly from `&game.gs` (bit-identical to `describe(&game.snapshot(), ...)`).
pub fn shop_actions(game: &Game, table: &[TableEntry], cap: usize, swaps: bool) -> Result<Vec<f32>, ObsError> {
    describe_gs(&game.gs, game.gs.phase, table, cap, swaps, false)
}

/// shop09 obs v2: [`shop_actions`] with the CARD rows scrubbed (`ShopActionsWrapper` with `obs_version="v2"`).
pub fn shop_actions_public(game: &Game, table: &[TableEntry], cap: usize, swaps: bool) -> Result<Vec<f32>, ObsError> {
    describe_gs(&game.gs, game.gs.phase, table, cap, swaps, true)
}

/// obs v3's shop keys (build plan 2.2, reference storage), row-major: `shop_base` (`SHOP_BASE_ROWS_V3` x 63),
/// `shop_cards` (`SHOP_CARD_ROWS_V3` x 15), `shop_refs` (actions x 4); `overflow` when a shop entry got no ref.
#[derive(Clone, Debug, PartialEq)]
pub struct ShopRefs {
    pub base: Vec<f32>,
    pub cards: Vec<f32>,
    pub refs: Vec<f32>,
    pub overflow: bool,
}

/// obs v3 (build plan 2.2), in `shop` / `pack_opening` (zeros elsewhere): one `shop_base` row per distinct
/// `(type, entity)` among the table's shop entries (types 5-14 and 22), in order of first appearance, with columns 0-61
/// as the v2 public row of that entry with NCARDS 0 and column 62 BUYUSE for type 22; `shop_cards` the public hand-card
/// rows (`encode_playing_card` at the hand index, then `scrub_shop_card`, as the CARD block) by hand position; and per
impl ShopRefs {
    pub fn blank(actions: usize) -> Self {
        ShopRefs {
            base: vec![0.0f32; SHOP_BASE_ROWS_V3 * SHOP_BASE_WIDTH_V3],
            cards: vec![0.0f32; SHOP_CARD_ROWS_V3 * D_PLAYING_CARD],
            refs: vec![0.0f32; actions * SHOP_REF_WIDTH_V3],
            overflow: false,
        }
    }
}

/// action index i of a shop entry `shop_refs[i] = [base, t1, t2, t3]`, one-based (0 = absent), targets in hand order.
/// An entry whose base row or a target does not fit (more than 64 distinct entries, a target past 32 cards, more than 3
/// targets) keeps an all-zero ref and sets `overflow` (`shop/ref_overflow`). Python twin: `rust_shop_view.shop_refs_v3`.
pub fn shop_refs_v3(game: &Game, table: &[TableEntry], actions: usize) -> Result<ShopRefs, ObsError> {
    let mut out = ShopRefs::blank(actions);
    let mut dirty_base = 0usize;
    let mut dirty_cards = 0usize;
    let mut dirty_refs = 0usize;
    shop_refs_v3_into(game, table, actions, &mut out, &mut dirty_base, &mut dirty_cards, &mut dirty_refs)?;
    Ok(out)
}

/// Zero-allocation [`shop_refs_v3`] writing into a pre-allocated [`ShopRefs`] with exact dirty-range clearing.
/// On non-shop phases where the buffers are already clean, does zero allocations and zero memsets.
pub(crate) fn shop_refs_v3_into(
    game: &Game,
    table: &[TableEntry],
    actions: usize,
    out: &mut ShopRefs,
    dirty_base: &mut usize,
    dirty_cards: &mut usize,
    dirty_refs: &mut usize,
) -> Result<(), ObsError> {
    shop_refs_v3_into_with_tarot(game, table, actions, false, None, out, dirty_base, dirty_cards, dirty_refs)
}

/// [`shop_refs_v3_into`] with optional `--tarot-steps` (arm T):
/// - On a `PendingTarget` sub-step: fills `shop_base[0]` with the active consumable, `shop_cards` with live
///   hand cards, and `shop_refs[a]` for each legal `Target(c)` (`[1, picked..., c+1]`) and `Done` (`[1, picked...]`).
/// - Outside `SHOP_PHASES` at top level (`SelectingHand`, `BlindSelect`, `RoundEval`): fills `shop_base`,
///   `shop_cards` (when hand is non-empty), and `shop_refs` for held `UseConsumable` entries (zero cost if none).
/// - When `tarot_steps` is false: identical to [`shop_refs_v3_into`].
#[allow(clippy::too_many_arguments)]
pub(crate) fn shop_refs_v3_into_with_tarot(
    game: &Game,
    table: &[TableEntry],
    actions: usize,
    tarot_steps: bool,
    pending_target: Option<&crate::tarot_steps::PendingTarget>,
    out: &mut ShopRefs,
    dirty_base: &mut usize,
    dirty_cards: &mut usize,
    dirty_refs: &mut usize,
) -> Result<(), ObsError> {
    shop_refs_v3_into_with_flags(
        game,
        table,
        actions,
        tarot_steps,
        pending_target,
        false,
        out,
        dirty_base,
        dirty_cards,
        dirty_refs,
    )
}

/// Populate only `out.cards[0..n_hand]` with scrubbed public hand-card rows (used by `--hand-moves`
/// outside shop/pack or during a `PendingHandMove` sub-step so `hand_move_head` can read `shop_cards`).
pub(crate) fn fill_hand_cards_v3(
    game: &Game,
    out: &mut ShopRefs,
    dirty_cards: &mut usize,
) -> Result<(), ObsError> {
    if *dirty_cards > 0 {
        out.cards[..*dirty_cards * D_PLAYING_CARD].fill(0.0);
        *dirty_cards = 0;
    }
    let hand = game.gs.areas.hand();
    if hand.is_empty() {
        return Ok(());
    }
    *dirty_cards = SHOP_CARD_ROWS_V3;
    let mut n_cards = 0usize;
    for (k, c) in hand.iter().take(SHOP_CARD_ROWS_V3).enumerate() {
        let fc = fast_center(c);
        let v = &mut out.cards[k * D_PLAYING_CARD..(k + 1) * D_PLAYING_CARD];
        encode_playing_card_gs(c, fc, k as u32, v)?;
        crate::public::scrub_shop_card(v, fc.is_stone, c.facing == Facing::Back);
        n_cards = k + 1;
    }
    *dirty_cards = n_cards;
    Ok(())
}

/// [`shop_refs_v3_into_with_tarot`] plus `hand_moves`: when `hand_moves=True` and the hand is non-empty,
/// always populates `out.cards` with scrubbed public hand rows even outside `SHOP_PHASES` (without
/// writing `shop_base` or `shop_refs` when no shop/tarot entries exist).
#[allow(clippy::too_many_arguments)]
pub(crate) fn shop_refs_v3_into_with_flags(
    game: &Game,
    table: &[TableEntry],
    actions: usize,
    tarot_steps: bool,
    pending_target: Option<&crate::tarot_steps::PendingTarget>,
    hand_moves: bool,
    out: &mut ShopRefs,
    dirty_base: &mut usize,
    dirty_cards: &mut usize,
    dirty_refs: &mut usize,
) -> Result<(), ObsError> {
    out.overflow = false;
    if *dirty_base > 0 {
        out.base[..*dirty_base * SHOP_BASE_WIDTH_V3].fill(0.0);
        *dirty_base = 0;
    }
    if *dirty_cards > 0 {
        out.cards[..*dirty_cards * D_PLAYING_CARD].fill(0.0);
        *dirty_cards = 0;
    }
    if *dirty_refs > 0 {
        out.refs[..*dirty_refs * SHOP_REF_WIDTH_V3].fill(0.0);
        *dirty_refs = 0;
    }
    let gs = &game.gs;

    if tarot_steps && let Some(pt) = pending_target {
        *dirty_base = SHOP_BASE_ROWS_V3;
        *dirty_cards = SHOP_CARD_ROWS_V3;
        *dirty_refs = actions;
        let mut n_cards = 0usize;
        for (k, c) in gs.areas.hand().iter().take(SHOP_CARD_ROWS_V3).enumerate() {
            let fc = fast_center(c);
            let v = &mut out.cards[k * D_PLAYING_CARD..(k + 1) * D_PLAYING_CARD];
            encode_playing_card_gs(c, fc, k as u32, v)?;
            crate::public::scrub_shop_card(v, fc.is_stone, c.facing == Facing::Back);
            n_cards = k + 1;
        }
        *dirty_cards = n_cards;
        let row = &mut out.base[0..SHOP_BASE_WIDTH_V3];
        fill_row_gs(gs, pt.action_type(), Some(pt.entity() as u32), 0, true, row)?;
        let mut max_ref = 0usize;
        for c in 0..n_cards.min(actions) {
            if !pt.is_legal_target(game, c) {
                continue;
            }
            let preview = pt.preview_cards_for_target(game, c);
            if preview.len() >= SHOP_REF_WIDTH_V3 || preview.iter().any(|&k| k >= SHOP_CARD_ROWS_V3) {
                out.overflow = true;
                continue;
            }
            let r = &mut out.refs[c * SHOP_REF_WIDTH_V3..(c + 1) * SHOP_REF_WIDTH_V3];
            r[0] = 1.0;
            for (slot, &k) in r[1..].iter_mut().zip(&preview) {
                *slot = (k + 1) as f32;
            }
            max_ref = c + 1;
        }
        if pt.can_done() {
            let done_idx = pt.done_index(game);
            if done_idx < actions {
                if pt.picked.len() >= SHOP_REF_WIDTH_V3 || pt.picked.iter().any(|&k| k >= SHOP_CARD_ROWS_V3) {
                    out.overflow = true;
                } else {
                    let r = &mut out.refs[done_idx * SHOP_REF_WIDTH_V3..(done_idx + 1) * SHOP_REF_WIDTH_V3];
                    r[0] = 1.0;
                    for (slot, &k) in r[1..].iter_mut().zip(&pt.picked) {
                        *slot = (k + 1) as f32;
                    }
                    max_ref = max_ref.max(done_idx + 1);
                }
            }
        }
        *dirty_base = 1;
        *dirty_refs = max_ref;
        return Ok(());
    }

    let in_shop = SHOP_PHASES.contains(&gs.phase);
    if !in_shop {
        let has_use = tarot_steps && table.iter().take(actions).any(|fa| fa.action_type == USE);
        if !has_use {
            if hand_moves && !gs.areas.hand().is_empty() {
                fill_hand_cards_v3(game, out, dirty_cards)?;
            }
            return Ok(());
        }
    }
    // Mark full buffers dirty before any fallible write so an early `?` error never leaks
    // stale floats into subsequent steps or resets; narrowed to exact written spans on `Ok(())`.
    *dirty_base = SHOP_BASE_ROWS_V3;
    *dirty_cards = SHOP_CARD_ROWS_V3;
    *dirty_refs = actions;
    let mut n_cards = 0usize;
    for (k, c) in gs.areas.hand().iter().take(SHOP_CARD_ROWS_V3).enumerate() {
        let fc = fast_center(c);
        let v = &mut out.cards[k * D_PLAYING_CARD..(k + 1) * D_PLAYING_CARD];
        encode_playing_card_gs(c, fc, k as u32, v)?;
        crate::public::scrub_shop_card(v, fc.is_stone, c.facing == Facing::Back);
        n_cards = k + 1;
    }
    *dirty_cards = n_cards;
    let mut slots: [(u8, Option<u32>); SHOP_BASE_ROWS_V3] = [(0, None); SHOP_BASE_ROWS_V3];
    let mut n_slots = 0usize;
    let mut max_ref = 0usize;
    for (i, fa) in table.iter().take(actions).enumerate() {
        let t = fa.action_type;
        if in_shop {
            if !((REROLL..=PICK).contains(&t) || t == BUY_USE) {
                continue;
            }
        } else if t != USE {
            continue;
        }
        let key = (t, fa.entity);
        let b = match slots[..n_slots].iter().position(|s| *s == key) {
            Some(b) => b,
            None if n_slots < SHOP_BASE_ROWS_V3 => {
                let b = n_slots;
                slots[n_slots] = key;
                n_slots += 1;
                let row = &mut out.base[b * SHOP_BASE_WIDTH_V3..(b + 1) * SHOP_BASE_WIDTH_V3];
                fill_row_gs(gs, t, fa.entity, 0, true, row)?;
                if t == BUY_USE {
                    row[BUYUSE] = 1.0;
                }
                b
            }
            None => {
                out.overflow = true;
                continue;
            }
        };
        let targets = fa.cards.as_deref().unwrap_or(&[]);
        if targets.len() >= SHOP_REF_WIDTH_V3 || targets.iter().any(|&k| k as usize >= SHOP_CARD_ROWS_V3) {
            out.overflow = true;
            continue;
        }
        let r = &mut out.refs[i * SHOP_REF_WIDTH_V3..(i + 1) * SHOP_REF_WIDTH_V3];
        r[0] = (b + 1) as f32;
        for (slot, &k) in r[1..].iter_mut().zip(targets) {
            *slot = (k + 1) as f32;
        }
        max_ref = i + 1;
    }
    *dirty_base = n_slots;
    *dirty_refs = max_ref;
    Ok(())
}

/// `ShopActionsWrapper.over_cap` (per episode): shop-phase observations whose table is longer than the cap.
#[derive(Clone, Debug, Default, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub struct OverCap {
    pub shop: i64,
    pub pack_opening: i64,
}

impl OverCap {
    /// `_augment`'s count: `phase in SHOP_PHASES and len(table) > cap`.
    pub fn observe(&mut self, phase: Phase, table_len: usize, cap: usize) {
        if table_len > cap {
            match phase {
                Phase::Shop => self.shop += 1,
                Phase::PackOpening => self.pack_opening += 1,
                _ => {}
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn combinations_match_itertools_order() {
        let mut v = vec![0, 1];
        let mut all = vec![v.clone()];
        while next_combination(&mut v, 4) {
            all.push(v.clone());
        }
        assert_eq!(all, vec![vec![0, 1], vec![0, 2], vec![0, 3], vec![1, 2], vec![1, 3], vec![2, 3]]);
        let mut e: Vec<usize> = vec![];
        assert!(!next_combination(&mut e, 3));
    }

    #[test]
    fn centers_table() {
        assert_eq!(num_center_keys(), 299);
        assert_eq!(center_key_id("not_a_center"), 0);
        assert!(center_key_id("j_joker") > 0);
        assert_eq!(per_frame("j_swashbuckler"), Some(("mult", Value::from(1))));
        assert_eq!(per_frame("j_stencil"), Some(("x_mult", Value::from(1))));
        assert_eq!(per_frame("j_throwback"), Some(("x_mult", Value::from(1))));
        assert_eq!(per_frame("j_joker"), None);
    }

    #[test]
    fn log_scale_signs() {
        assert_eq!(log_scale(0.0), 0.0);
        assert_eq!(log_scale(1.0), 1.0);
        assert_eq!(log_scale(-1.0), -1.0);
    }
}
