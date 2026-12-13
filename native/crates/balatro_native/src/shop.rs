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

use jackdaw_core::game::Game;
use jackdaw_core::state::Phase;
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

struct Centers {
    by_key: HashMap<String, Center>,
    id: HashMap<String, u32>,
    n: u32,
}

static CENTERS_JSON: &str = include_str!("../../../third_party/jackdaw/jackdaw/engine/data/centers.json");

fn centers() -> &'static Centers {
    static C: OnceLock<Centers> = OnceLock::new();
    C.get_or_init(|| {
        let v: Value = serde_json::from_str(CENTERS_JSON).expect("centers.json");
        let obj = v.as_object().expect("centers.json is an object");
        let mut keys: Vec<&String> = obj.keys().collect();
        keys.sort();
        let id = keys.iter().enumerate().map(|(i, k)| ((*k).clone(), (i + 1) as u32)).collect();
        let by_key = obj
            .iter()
            .map(|(k, c)| {
                let set = c.get("set").and_then(Value::as_str).unwrap_or("").to_owned();
                let config = c.get("config").and_then(Value::as_object).cloned().unwrap_or_default();
                let consumeable = truthy(c.get("consumeable").unwrap_or(&Value::Null));
                (k.clone(), Center { set, config, consumeable })
            })
            .collect();
        Centers { by_key, id, n: keys.len() as u32 }
    })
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
        let n_cards = fa.cards.as_ref().map_or(0, Vec::len);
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

/// `ShopActionsWrapper._augment`'s key for the live game: `describe(snapshot_of(cache).raw, ...)` in the shop
/// phases (one snapshot), zeros elsewhere (no snapshot taken).
pub fn shop_actions(game: &Game, table: &[TableEntry], cap: usize, swaps: bool) -> Result<Vec<f32>, ObsError> {
    let phase = game.gs.phase;
    if !SHOP_PHASES.contains(&phase) {
        return Ok(vec![0.0f32; cap * n_features(swaps)]);
    }
    describe(&game.snapshot(), phase, table, cap, swaps)
}

/// shop09 obs v2: [`shop_actions`] with the CARD rows scrubbed (`ShopActionsWrapper` with `obs_version="v2"`).
pub fn shop_actions_public(game: &Game, table: &[TableEntry], cap: usize, swaps: bool) -> Result<Vec<f32>, ObsError> {
    let phase = game.gs.phase;
    if !SHOP_PHASES.contains(&phase) {
        return Ok(vec![0.0f32; cap * n_features(swaps)]);
    }
    describe_with(&game.snapshot(), phase, table, cap, swaps, true)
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
/// action index i of a shop entry `shop_refs[i] = [base, t1, t2, t3]`, one-based (0 = absent), targets in hand order.
/// An entry whose base row or a target does not fit (more than 64 distinct entries, a target past 32 cards, more than 3
/// targets) keeps an all-zero ref and sets `overflow` (`shop/ref_overflow`). Python twin: `rust_shop_view.shop_refs_v3`.
pub fn shop_refs_v3(game: &Game, table: &[TableEntry], actions: usize) -> Result<ShopRefs, ObsError> {
    let mut out = ShopRefs {
        base: vec![0.0f32; SHOP_BASE_ROWS_V3 * SHOP_BASE_WIDTH_V3],
        cards: vec![0.0f32; SHOP_CARD_ROWS_V3 * D_PLAYING_CARD],
        refs: vec![0.0f32; actions * SHOP_REF_WIDTH_V3],
        overflow: false,
    };
    if !SHOP_PHASES.contains(&game.gs.phase) {
        return Ok(out);
    }
    let snap = game.snapshot();
    let raw = Raw::new(&snap)?;
    for (k, d) in raw.area("hand").iter().take(SHOP_CARD_ROWS_V3).enumerate() {
        let c = CardV::new(d)?;
        let v = &mut out.cards[k * D_PLAYING_CARD..(k + 1) * D_PLAYING_CARD];
        encode_playing_card(&c, k as u32, v)?;
        crate::public::scrub_shop_card(v, c.center == crate::public::STONE, c.facing_back());
    }
    let mut slots: Vec<(u8, Option<u32>)> = Vec::new();
    for (i, fa) in table.iter().take(actions).enumerate() {
        let t = fa.action_type;
        if !((REROLL..=PICK).contains(&t) || t == BUY_USE) {
            continue;
        }
        let b = match slots.iter().position(|s| *s == (t, fa.entity)) {
            Some(b) => b,
            None if slots.len() < SHOP_BASE_ROWS_V3 => {
                let b = slots.len();
                slots.push((t, fa.entity));
                let row = &mut out.base[b * SHOP_BASE_WIDTH_V3..(b + 1) * SHOP_BASE_WIDTH_V3];
                fill_row(&raw, t, fa.entity, 0, true, row)?;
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
    }
    Ok(out)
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
