//! shop09 obs v2 (the public view) on the native route: the mirror of `scripts/public_view.py`, which is the spec.
//!
//! Nothing here runs unless `EnvConfig::obs_version` is public (`ObsVersion::V2` or `V3`, `ObsVersion::is_public`); obs v1 (the default) keeps every call, draw
//! and field of the pre-shop09 crate. The v2 helpers that replace v1 pieces live beside them as new functions
//! (`combos::structural_combos_v2`, `combos::keep_sets_v2`, `bounds::score_bounds_v2`, `honest::hand_summary_v2`,
//! `discard::compute_discard_menu_v2`, `shop::shop_actions_public`); this file holds the gates, the shared public card
//! key, the base-observation scatter (global, hand_card, pack_card) and S9.
//!
//! Python's arithmetic is kept: every value is computed in f64 and stored once to f32, except the deck tallies, which
//! accumulate in f32 one card at a time as `honest::deck_features` does (NEP 50); orders are Python's (stable sorts,
//! first maxima, dict insertion order where it matters).

use std::cmp::Ordering;
use std::fmt::Write as _;
use std::sync::LazyLock;

use jackdaw_core::card::{Card, EditionKind, Facing, Seal, Suit};
use jackdaw_core::game::Game;
use jackdaw_data::centers;

use crate::env::BaseObs;
use crate::pyint::PyInt;
use crate::types::{D_GLOBAL, ObsError};

/// `public_view.OBS_VERSIONS`.
pub const OBS_VERSIONS: [&str; 2] = ["v1", "v2"];
/// `public_view.GATED_BOSSES`: the four bosses whose `stay_flipped` deals hand cards face down (gate F).
pub const GATED_BOSSES: [&str; 4] = ["bl_wheel", "bl_house", "bl_mark", "bl_fish"];
/// `public_view.STONE`.
pub const STONE: &str = "m_stone";
/// `public_view.STONE_SUPPRESS`.
pub const STONE_SUPPRESS: [&str; 2] = ["j_vampire", "j_midas_mask"];
/// `public_view.TALLY_SUPPRESS`.
pub const TALLY_SUPPRESS: [&str; 3] = ["j_steel_joker", "j_stone", "j_drivers_license"];
/// `public_view.S9_SEED`: the table generator's seed at every v2 reset.
pub const S9_SEED: u128 = 909_309;
/// The message prefix of the fail-closed error (`public_view.FaceDownOutsideGate`); `py.rs` raises it as the
/// `FaceDownOutsideGate` exception.
pub const FACE_DOWN_GATE: &str = "FaceDownOutsideGate";
/// Bumped when the native v2 implementation changes (recorded in the training manifest).
pub const OBS_V2_VERSION: u32 = 1;

const HIST0: usize = 159;
const HIST1: usize = 211;
const PROX0: usize = 227;
const OUTS0: usize = 230;
/// `STONE_ROW_COLS`: rank id, suit, rank chips, face flag.
const STONE_ROW_COLS: [usize; 4] = [0, 1, 2, 8];
const TIMES_PLAYED_COL: usize = 11;
const SCORING_COL: usize = 13;
/// Row width of hand_card and pack_card (`D_PLAYING_CARD`).
const CARD_W: usize = 15;

/// Bumped when the native v3 implementation changes (v3 build plan, `notes/decisions/v3/build_plan.md`).
pub const OBS_V3_VERSION: u32 = 1;

/// `obs_version`.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Hash)]
pub enum ObsVersion {
    #[default]
    V1,
    V2,
    /// v3.0 (build plan section 2): v2's public processing plus the v3 shapes and keys.
    V3,
}

impl ObsVersion {
    /// `public_view.check_version`: "v1", "v2" or "v3", else the Python ValueError's message.
    pub fn parse(s: &str) -> Result<ObsVersion, String> {
        match s {
            "v1" => Ok(ObsVersion::V1),
            "v2" => Ok(ObsVersion::V2),
            "v3" => Ok(ObsVersion::V3),
            _ => Err(format!("obs_version must be one of ('v1', 'v2', 'v3'), got {}", py_repr(s))),
        }
    }

    pub fn name(self) -> &'static str {
        match self {
            ObsVersion::V1 => "v1",
            ObsVersion::V2 => "v2",
            ObsVersion::V3 => "v3",
        }
    }

    /// The public view (v2's gates, scatters and S9) is on: v2 and v3.
    pub fn is_public(self) -> bool {
        matches!(self, ObsVersion::V2 | ObsVersion::V3)
    }

    /// Entity rows kept per array: v3 keeps 8 jokers and 4 consumables (build plan 2.1).
    pub fn max_counts(self) -> [usize; 5] {
        match self {
            ObsVersion::V3 => crate::types::MAX_COUNTS_V3,
            _ => crate::types::MAX_COUNTS,
        }
    }
}

// ------------------------------------------------------------------------------------------------- card fields
/// `is_stone(c)`: the center key is `m_stone`.
pub fn is_stone(c: &Card) -> bool {
    c.center.key() == STONE
}

/// `is_face_down(c)`.
pub fn is_face_down(c: &Card) -> bool {
    c.facing == Facing::Back
}

/// A snapshot number as Python reads it back: `num()` writes whole values below 2^53 as JSON integers (so `-0.0`
/// reads as `0`), the rest as floats; `float()` of either is this.
fn snap_num(x: f64) -> f64 {
    if x.is_finite() && x == x.trunc() && x.abs() < 9_007_199_254_740_992.0 { (x as i64) as f64 } else { x }
}

/// The shared public card key (`public_view.public_key`): `(rank, suit, key, edition, seal, debuff, bonus)`, rank and
/// suit `(-1, "")` for a Stone. Totally ordered as Python orders the tuple.
#[derive(Clone, Debug, PartialEq)]
pub struct PublicKey {
    pub rank: i64,
    pub suit: &'static str,
    pub key: &'static str,
    pub edition: &'static str,
    pub seal: &'static str,
    pub debuff: bool,
    pub bonus: f64,
}

impl PublicKey {
    /// `public_key(card)` of a card as `Game.hand` / `Game.deck` show it (a CardView: rank from `base.value`, the
    /// edition's `type`, the seal's name, `float(bonus) + float(perma_bonus)`).
    pub fn of(c: &Card) -> Result<PublicKey, ObsError> {
        let (rank, suit) = if is_stone(c) {
            (-1, "")
        } else {
            let b = c.base.as_ref().ok_or_else(|| {
                ObsError::Value(format!("card {} has no base (public_key: RANK_ID[None])", c.sort_id))
            })?;
            (i64::from(b.id()), b.suit.name())
        };
        Ok(PublicKey {
            rank,
            suit,
            key: c.center.key(),
            edition: c.edition.as_ref().map_or("", |e| e.kind.name()),
            seal: c.seal.map_or("", |s| s.name()),
            debuff: c.debuff,
            bonus: snap_num(c.ability.bonus) + snap_num(c.ability.perma_bonus),
        })
    }

    /// Python's tuple comparison (floats by `<`/`==`: -0.0 equals 0.0; no NaN reaches here).
    pub fn py_cmp(&self, o: &PublicKey) -> Ordering {
        self.rank
            .cmp(&o.rank)
            .then_with(|| self.suit.cmp(o.suit))
            .then_with(|| self.key.cmp(o.key))
            .then_with(|| self.edition.cmp(o.edition))
            .then_with(|| self.seal.cmp(o.seal))
            .then_with(|| self.debuff.cmp(&o.debuff))
            .then_with(|| self.bonus.partial_cmp(&o.bonus).unwrap_or(Ordering::Equal))
    }

    /// `repr(public_key(c))`.
    pub fn repr_into(&self, out: &mut String) -> Result<(), ObsError> {
        let _ = write!(out, "({}, ", self.rank);
        py_repr_str(out, self.suit)?;
        out.push_str(", ");
        py_repr_str(out, self.key)?;
        out.push_str(", ");
        py_repr_str(out, self.edition)?;
        out.push_str(", ");
        py_repr_str(out, self.seal)?;
        out.push_str(if self.debuff { ", True, " } else { ", False, " });
        py_float_repr_into(self.bonus, out);
        out.push(')');
        Ok(())
    }
}

/// Python's `repr(str)` for ASCII names (the quote Python picks; backslashes and that quote escaped).
pub fn py_repr_str(out: &mut String, s: &str) -> Result<(), ObsError> {
    if !s.bytes().all(|b| (0x20..0x7f).contains(&b)) {
        return Err(ObsError::Unsupported(format!("non-ASCII name in a public key: {s:?}")));
    }
    let q = if s.contains('\'') && !s.contains('"') { '"' } else { '\'' };
    out.push(q);
    for ch in s.chars() {
        if ch == '\\' || ch == q {
            out.push('\\');
        }
        out.push(ch);
    }
    out.push(q);
    Ok(())
}

pub(crate) fn py_repr(s: &str) -> String {
    let mut o = String::new();
    if py_repr_str(&mut o, s).is_err() {
        return format!("{s:?}");
    }
    o
}

/// Append Python's `repr(float)` directly into `out` (zero allocations for `0.0`, `-0.0`, non-finite).
pub fn py_float_repr_into(x: f64, out: &mut String) {
    if x.is_nan() {
        out.push_str("nan");
        return;
    }
    if x.is_infinite() {
        out.push_str(if x > 0.0 { "inf" } else { "-inf" });
        return;
    }
    if x == 0.0 {
        out.push_str(if x.is_sign_negative() { "-0.0" } else { "0.0" });
        return;
    }
    out.push_str(&py_float_repr(x));
}

/// Python's `repr(float)`: the shortest round-trip digits, fixed notation for decimal exponents -4..16, else
/// `d.ddde+XX`.
pub fn py_float_repr(x: f64) -> String {
    if x.is_nan() {
        return "nan".into();
    }
    if x.is_infinite() {
        return if x > 0.0 { "inf".into() } else { "-inf".into() };
    }
    if x == 0.0 {
        return if x.is_sign_negative() { "-0.0".into() } else { "0.0".into() };
    }
    // Rust's `{:e}` is the shortest round-trip form: "-1.2345e-7"
    let s = format!("{x:e}");
    let (mant, exp) = s.split_once('e').expect("LowerExp has an exponent");
    let exp: i32 = exp.parse().expect("exponent");
    let (neg, mant) = match mant.strip_prefix('-') {
        Some(m) => (true, m),
        None => (false, mant),
    };
    let digits: String = mant.chars().filter(|c| *c != '.').collect();
    let mut out = String::new();
    if neg {
        out.push('-');
    }
    if (-4..16).contains(&exp) {
        if exp >= 0 {
            let int_len = (exp + 1) as usize;
            if digits.len() <= int_len {
                out.push_str(&digits);
                out.extend(std::iter::repeat_n('0', int_len - digits.len()));
                out.push_str(".0");
            } else {
                out.push_str(&digits[..int_len]);
                out.push('.');
                out.push_str(&digits[int_len..]);
            }
        } else {
            out.push_str("0.");
            out.extend(std::iter::repeat_n('0', (-exp - 1) as usize));
            out.push_str(&digits);
        }
    } else {
        out.push_str(&digits[..1]);
        if digits.len() > 1 {
            out.push('.');
            out.push_str(&digits[1..]);
        }
        let _ = write!(out, "e{}{:02}", if exp < 0 { '-' } else { '+' }, exp.abs());
    }
    out
}

/// `public_pool(deck)`: the draw pile sorted by the public key, stable (identical-looking cards keep pile order).
pub fn public_pool<'a>(deck: impl IntoIterator<Item = &'a Card>) -> Result<Vec<&'a Card>, ObsError> {
    let mut keyed: Vec<(PublicKey, &Card)> =
        deck.into_iter().map(|c| PublicKey::of(c).map(|k| (k, c))).collect::<Result<_, _>>()?;
    keyed.sort_by(|a, b| a.0.py_cmp(&b.0)); // slice::sort_by is stable
    Ok(keyed.into_iter().map(|(_, c)| c).collect())
}

/// Precomputed exact ASCII lexicographic rank for every `CenterId` key in `jackdaw_data::CENTERS`,
/// allowing [`public_pool_sort_ids_into`] to compare packed `u64` keys with zero `memcmp`.
static CENTER_LEX_RANK: LazyLock<Vec<u16>> = LazyLock::new(|| {
    let n = jackdaw_data::CENTERS.len();
    let mut order: Vec<(usize, &'static str)> = jackdaw_data::CENTERS
        .iter()
        .enumerate()
        .map(|(i, c)| (i, c.key))
        .collect();
    order.sort_by(|a, b| a.1.cmp(b.1));
    let mut ranks = vec![0u16; n];
    for (rank, &(idx, _)) in order.iter().enumerate() {
        ranks[idx] = rank as u16;
    }
    ranks
});

#[inline]
fn pack_public_key(c: &Card) -> Result<(u64, f64), ObsError> {
    let (rank_u8, suit_u8): (u8, u8) = if is_stone(c) {
        (0, 0) // rank -1 -> 0, suit "" -> 0
    } else {
        let b = c.base.as_ref().ok_or_else(|| {
            ObsError::Value(format!("card {} has no base (public_key: RANK_ID[None])", c.sort_id))
        })?;
        // Lexicographic suit order: ""(0) < "Clubs"(1) < "Diamonds"(2) < "Hearts"(3) < "Spades"(4).
        let s = match b.suit {
            Suit::Clubs => 1,
            Suit::Diamonds => 2,
            Suit::Hearts => 3,
            Suit::Spades => 4,
        };
        (b.id() + 1, s)
    };
    let center_lex = CENTER_LEX_RANK[usize::from(c.center.0)];
    // Lexicographic edition order: ""(0) < "foil"(1) < "holo"(2) < "negative"(3) < "polychrome"(4).
    let ed_u8: u8 = match c.edition.map(|e| e.kind) {
        None => 0,
        Some(EditionKind::Foil) => 1,
        Some(EditionKind::Holo) => 2,
        Some(EditionKind::Negative) => 3,
        Some(EditionKind::Polychrome) => 4,
    };
    // Lexicographic seal order: ""(0) < "Blue"(1) < "Gold"(2) < "Purple"(3) < "Red"(4).
    let seal_u8: u8 = match c.seal {
        None => 0,
        Some(Seal::Blue) => 1,
        Some(Seal::Gold) => 2,
        Some(Seal::Purple) => 3,
        Some(Seal::Red) => 4,
    };
    let packed = (u64::from(rank_u8) << 40)
        | (u64::from(suit_u8) << 32)
        | (u64::from(center_lex) << 16)
        | (u64::from(ed_u8) << 8)
        | (u64::from(seal_u8) << 4)
        | u64::from(c.debuff);
    let bonus = snap_num(c.ability.bonus) + snap_num(c.ability.perma_bonus);
    Ok((packed, bonus))
}

#[inline]
fn push_u64_ascii(out: &mut String, mut v: u64) {
    let mut tmp = [0u8; 20];
    let mut len = 0usize;
    if v == 0 {
        out.push('0');
        return;
    }
    while v > 0 {
        tmp[len] = b'0' + (v % 10) as u8;
        v /= 10;
        len += 1;
    }
    for i in (0..len).rev() {
        out.push(tmp[i] as char);
    }
}

#[inline]
fn fast_public_key_repr_into(c: &Card, out: &mut String) -> Result<(), ObsError> {
    out.push('(');
    if is_stone(c) {
        out.push_str("-1, '', ");
    } else {
        let b = c.base.as_ref().ok_or_else(|| {
            ObsError::Value(format!("card {} has no base (public_key: RANK_ID[None])", c.sort_id))
        })?;
        const RANK_STR: [&str; 15] = [
            "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14",
        ];
        let rid = usize::from(b.id());
        if rid < RANK_STR.len() {
            out.push_str(RANK_STR[rid]);
        } else {
            push_u64_ascii(out, rid as u64);
        }
        out.push_str(match b.suit {
            Suit::Spades => ", 'Spades', ",
            Suit::Hearts => ", 'Hearts', ",
            Suit::Clubs => ", 'Clubs', ",
            Suit::Diamonds => ", 'Diamonds', ",
        });
    }
    match c.center {
        centers::C_BASE => out.push_str("'c_base', "),
        centers::M_BONUS => out.push_str("'m_bonus', "),
        centers::M_MULT => out.push_str("'m_mult', "),
        centers::M_WILD => out.push_str("'m_wild', "),
        centers::M_GLASS => out.push_str("'m_glass', "),
        centers::M_STEEL => out.push_str("'m_steel', "),
        centers::M_STONE => out.push_str("'m_stone', "),
        centers::M_GOLD => out.push_str("'m_gold', "),
        centers::M_LUCKY => out.push_str("'m_lucky', "),
        _ => {
            py_repr_str(out, c.center.key())?;
            out.push_str(", ");
        }
    }
    out.push_str(match c.edition.map(|e| e.kind) {
        None => "'', ",
        Some(EditionKind::Foil) => "'foil', ",
        Some(EditionKind::Holo) => "'holo', ",
        Some(EditionKind::Polychrome) => "'polychrome', ",
        Some(EditionKind::Negative) => "'negative', ",
    });
    out.push_str(match c.seal {
        None => "''",
        Some(Seal::Red) => "'Red'",
        Some(Seal::Blue) => "'Blue'",
        Some(Seal::Gold) => "'Gold'",
        Some(Seal::Purple) => "'Purple'",
    });
    out.push_str(if c.debuff { ", True, " } else { ", False, " });
    let bonus = snap_num(c.ability.bonus) + snap_num(c.ability.perma_bonus);
    if bonus == 0.0 && !bonus.is_sign_negative() {
        out.push_str("0.0)");
    } else if bonus == 30.0 {
        out.push_str("30.0)");
    } else if bonus == 50.0 {
        out.push_str("50.0)");
    } else if bonus.is_finite() && bonus == bonus.trunc() && bonus > 0.0 && bonus < 1_000_000.0 {
        push_u64_ascii(out, bonus as u64);
        out.push_str(".0)");
    } else {
        py_float_repr_into(bonus, out);
        out.push(')');
    }
    Ok(())
}

/// Zero-allocation [`public_pool`] writing sorted `sort_id`s into reusable buffers using a packed
/// `u64` integer sort key (exact match with [`PublicKey::py_cmp`], zero `memcmp`).
pub(crate) fn public_pool_sort_ids_into(
    deck: jackdaw_core::area::Cards<'_>,
    keyed: &mut Vec<(u64, f64, u32)>,
    out: &mut Vec<u32>,
) -> Result<(), ObsError> {
    keyed.clear();
    out.clear();
    for c in deck.iter() {
        let (pk, bonus) = pack_public_key(c)?;
        keyed.push((pk, bonus, c.sort_id));
    }
    keyed.sort_by(|a, b| a.0.cmp(&b.0).then_with(|| a.1.partial_cmp(&b.1).unwrap_or(Ordering::Equal)));
    out.extend(keyed.iter().map(|&(_, _, id)| id));
    Ok(())
}

/// The `repr` key of `state_seed_v2(hand, deck_len, need, gs)`:
/// `([public_key(c) for c in hand], deck_len, need, hands_left, discards_left)`.
pub fn state_seed_v2_key(
    hand: &[&Card],
    deck_len: usize,
    need: &PyInt,
    hands_left: &PyInt,
    discards_left: &PyInt,
) -> Result<String, ObsError> {
    let mut k = String::with_capacity(64 * hand.len() + 32);
    k.push_str("([");
    for (i, c) in hand.iter().enumerate() {
        if i > 0 {
            k.push_str(", ");
        }
        PublicKey::of(c)?.repr_into(&mut k)?;
    }
    let _ = write!(k, "], {deck_len}, {need}, {hands_left}, {discards_left})");
    Ok(k)
}

/// `state_seed_v2`: `zlib.crc32(key.encode())`.
pub fn state_seed_v2(
    hand: &[&Card],
    deck_len: usize,
    need: &PyInt,
    hands_left: &PyInt,
    discards_left: &PyInt,
) -> Result<u32, ObsError> {
    Ok(crate::nprng::crc32(state_seed_v2_key(hand, deck_len, need, hands_left, discards_left)?.as_bytes()))
}

/// Zero-allocation [`state_seed_v2`] directly over `jackdaw_core::area::Cards` and a reusable `String`
/// buffer using direct static string slices (P3-E).
pub(crate) fn state_seed_v2_area(
    hand: jackdaw_core::area::Cards<'_>,
    deck_len: usize,
    need: &PyInt,
    hands_left: &PyInt,
    discards_left: &PyInt,
    buf: &mut String,
) -> Result<u32, ObsError> {
    buf.clear();
    buf.push_str("([");
    for (i, c) in hand.iter().enumerate() {
        if i > 0 {
            buf.push_str(", ");
        }
        fast_public_key_repr_into(c, buf)?;
    }
    buf.push_str("], ");
    push_u64_ascii(buf, deck_len as u64);
    let _ = write!(buf, ", {need}, {hands_left}, {discards_left})");
    Ok(crate::nprng::crc32(buf.as_bytes()))
}

// ------------------------------------------------------------------------------------------------- gates
/// The live blind's key as the snapshot writes it (`""` for the empty blind), None without a blind.
fn blind_key(game: &Game) -> Option<&'static str> {
    game.gs.blind.as_ref().map(|b| b.key.map_or("", jackdaw_data::BlindId::key))
}

/// `gate_f(game)`: the live blind is one of `GATED_BOSSES`, disabled or not.
pub fn gate_f(game: &Game) -> bool {
    blind_key(game).is_some_and(|k| GATED_BOSSES.contains(&k))
}

/// `gate_j(game)`: any joker is face down.
pub fn gate_j(game: &Game) -> bool {
    game.gs.areas.jokers().iter().any(is_face_down)
}

/// `check_fail_closed(game, hand, f_on)`: a face-down hand card while F is off is an error whose message starts with
/// `FACE_DOWN_GATE` (then Python's own message).
pub fn check_fail_closed(game: &Game, f_on: bool) -> Result<(), ObsError> {
    if f_on {
        return Ok(());
    }
    let down: Vec<String> =
        game.gs.areas.hand().iter().enumerate().filter(|(_, c)| is_face_down(c)).map(|(i, _)| i.to_string()).collect();
    if down.is_empty() {
        return Ok(());
    }
    let (key, disabled) = match game.gs.blind.as_ref() {
        Some(b) => (py_repr(b.key.map_or("", jackdaw_data::BlindId::key)), if b.disabled { "True" } else { "False" }),
        None => ("None".to_owned(), "None"),
    };
    Err(ObsError::Unsupported(format!(
        "{FACE_DOWN_GATE}: face-down hand cards at [{}] with gate F off (blind {key}, disabled {disabled}, phase {})",
        down.join(", "),
        game.gs.phase.name()
    )))
}

/// `owns_stone(game, hand)`: a Stone in the deck, hand, discard pile or play area.
pub fn owns_stone(game: &Game) -> bool {
    let a = &game.gs.areas;
    a.deck().iter().chain(a.hand().iter()).chain(a.discard().iter()).chain(a.play().iter()).any(is_stone)
}

/// `scores_allowed(game, hand, f_on, j_on)`.
pub fn scores_allowed(game: &Game, f_on: bool, j_on: bool) -> bool {
    if j_on {
        return false;
    }
    let jokers = game.gs.areas.jokers();
    let has = |set: &[&str]| jokers.iter().any(|j| set.contains(&j.center.key()));
    if has(&STONE_SUPPRESS) && owns_stone(game) {
        return false;
    }
    if f_on && has(&TALLY_SUPPRESS) && game.gs.areas.hand().iter().any(is_face_down) {
        return false;
    }
    true
}

/// The gates of one observation, computed in `_augment_v2`'s order (F, J, the fail-closed check, the suppression).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Gates {
    pub f_on: bool,
    pub j_on: bool,
    pub allowed: bool,
}

pub fn gates(game: &Game) -> Result<Gates, ObsError> {
    let f_on = gate_f(game);
    let j_on = gate_j(game);
    check_fail_closed(game, f_on)?;
    Ok(Gates { f_on, j_on, allowed: scores_allowed(game, f_on, j_on) })
}

// ------------------------------------------------------------------------------------------------- base-obs scatter
/// `(rank id, suit name)` of a non-Stone card (`_rank_suit` of a CardView).
fn rank_suit(c: &Card) -> Result<(u8, &'static str), ObsError> {
    let b = c.base.as_ref().ok_or_else(|| ObsError::Value(format!("card {} has no base (RANK_ID[None])", c.sort_id)))?;
    Ok((b.id(), b.suit.name()))
}

/// `SUITS_ENC` (jackdaw-env observation.rs `suit_index`).
fn suit_enc(s: &str) -> Result<usize, ObsError> {
    match s {
        "Hearts" => Ok(0),
        "Diamonds" => Ok(1),
        "Clubs" => Ok(2),
        "Spades" => Ok(3),
        _ => Err(ObsError::Value(format!("KeyError: {}", py_repr(s)))),
    }
}

/// `_draws_public(hand)`: (flush proximity, straight proximity, best suit, its count, gap rank bits).
fn draws_public(hand: &[&Card]) -> Result<(f64, f64, Option<&'static str>, i64, u32), ObsError> {
    let mut seen: Vec<(&'static str, i64)> = Vec::new();
    let mut ranks: u32 = 0;
    let mut any_up = false;
    for c in hand {
        if is_face_down(c) {
            continue;
        }
        any_up = true;
        if is_stone(c) {
            continue;
        }
        let (r, s) = rank_suit(c)?;
        match seen.iter_mut().find(|(k, _)| *k == s) {
            Some(slot) => slot.1 += 1,
            None => seen.push((s, 1)),
        }
        ranks |= 1u32 << r;
    }
    if !any_up {
        return Ok((0.0, 0.0, None, 0, 0));
    }
    let (mut best_suit, mut best_count): (Option<&'static str>, i64) = (None, 0);
    for &(s, n) in &seen {
        if best_suit.is_none() || n > best_count {
            best_suit = Some(s);
            best_count = n;
        }
    }
    let fp = best_count as f64 / 5.0;
    let flush_prox = if fp < 1.0 { fp } else { 1.0 };
    if ranks & (1 << 14) != 0 {
        ranks |= 1 << 1;
    }
    let (mut best_run, mut best_start, mut rest) = (0i32, 0i32, ranks);
    while rest != 0 {
        let start = rest.trailing_zeros() as i32;
        let mut length = 0i32;
        while start + length < 32 && rest & (1u32 << (start + length)) != 0 {
            length += 1;
        }
        if length > best_run {
            best_run = length;
            best_start = start;
        }
        let run_mask = if length >= 32 { u32::MAX } else { ((1u32 << length) - 1) << start };
        rest &= !run_mask;
    }
    let sp = f64::from(best_run) / 5.0;
    let straight_prox = if sp < 1.0 { sp } else { 1.0 };
    let mut gaps: u32 = 0;
    if best_run >= 3 {
        let run_end = best_start + best_run - 1;
        let lo = (best_start - 3).max(0);
        let below = (lo + 1..best_start).rev(); // range(best_start - 1, max(best_start - 3, 0), -1)
        let above = run_end + 1..(run_end + 3).min(15); // range(run_end + 1, min(run_end + 3, 15))
        for r in below.chain(above) {
            if (2..=14).contains(&r) && ranks & (1u32 << r) == 0 {
                gaps |= 1u32 << r;
            }
        }
    }
    Ok((flush_prox, straight_prox, best_suit, best_count, gaps))
}

/// `scatter_global(g, game, hand, f_on)` in place on the global copy.
pub fn scatter_global(g: &mut [f32; D_GLOBAL], game: &Game, f_on: bool) -> Result<(), ObsError> {
    if f_on {
        g[HIST0..HIST1].fill(0.0);
        g[PROX0..PROX0 + 2].fill(0.0);
        g[OUTS0..OUTS0 + 2].fill(0.0);
        return Ok(());
    }
    let areas = &game.gs.areas;
    let discard = areas.discard();
    if discard.iter().any(is_stone) {
        g[HIST0..HIST1].fill(0.0);
        for c in discard.iter() {
            if !is_stone(c) {
                let (r, s) = rank_suit(c)?;
                g[HIST0 + suit_enc(s)? * 13 + (usize::from(r) - 2)] = 1.0;
            }
        }
    }
    let deck = areas.deck();
    let hand_area = areas.hand();
    if deck.iter().any(is_stone) || hand_area.iter().any(|c| is_stone(c) && !is_face_down(c)) {
        let hand: Vec<&Card> = hand_area.iter().collect();
        let (fp, sp, suit, count, gaps) = draws_public(&hand)?;
        g[PROX0] = fp as f32;
        g[PROX0 + 1] = sp as f32;
        g[OUTS0] = 0.0;
        g[OUTS0 + 1] = 0.0;
        if !deck.is_empty() {
            let n = deck.len() as f64;
            if let Some(suit) = suit
                && count < 5
            {
                let mut k = 0usize;
                for c in deck.iter() {
                    if !is_stone(c) && rank_suit(c)?.1 == suit {
                        k += 1;
                    }
                }
                g[OUTS0] = (k as f64 / n) as f32;
            }
            if gaps != 0 {
                let mut k = 0usize;
                for c in deck.iter() {
                    if !is_stone(c) && gaps & (1u32 << rank_suit(c)?.0) != 0 {
                        k += 1;
                    }
                }
                g[OUTS0 + 1] = (k as f64 / n) as f32;
            }
        }
    }
    Ok(())
}

/// `scrub_card_rows(rows, cards)` in place on a `rows x 15` block whose rows follow `cards`.
pub fn scrub_card_rows(rows: &mut [f32], cards: &[&Card]) {
    let cap = rows.len() / CARD_W;
    let n = cards.len().min(cap);
    for r in 0..cap {
        rows[r * CARD_W + TIMES_PLAYED_COL] = 0.0;
    }
    for (i, c) in cards.iter().take(n).enumerate() {
        if !is_face_down(c) && is_stone(c) {
            for col in STONE_ROW_COLS {
                rows[i * CARD_W + col] = 0.0;
            }
        }
    }
    let all_up: Vec<usize> = (0..cards.len()).filter(|&i| !is_face_down(cards[i])).collect();
    if !all_up.is_empty() && all_up.iter().all(|&i| is_stone(cards[i])) {
        for r in 0..n {
            rows[r * CARD_W + SCORING_COL] = 0.0;
        }
        if all_up[0] < n {
            rows[all_up[0] * CARD_W + SCORING_COL] = 1.0;
        }
    }
}

/// The base-observation part of `_augment_v2` (after `hide_in_base_obs`): `scatter_global`, then `scrub_card_rows` on
/// `hand_card` (the hand in any phase) and `pack_card` (`game.pack_cards`).
pub fn scatter_base(base: &mut BaseObs, game: &Game, f_on: bool) -> Result<(), ObsError> {
    scatter_global(&mut base.global, game, f_on)?;
    let hand: Vec<&Card> = game.gs.areas.hand().iter().collect();
    scrub_card_rows(base.entity_mut(0), &hand);
    let pack: Vec<&Card> = game.gs.areas.pack_cards().iter().collect();
    scrub_card_rows(&mut base.pack_card, &pack);
    Ok(())
}

/// `scrub_shop_card(v, card)` on a shop CARD block (15 numbers) of a snapshot card: column 11 zeroed; a face-up Stone's
/// rank, suit, rank chips and face flag zeroed.
pub fn scrub_shop_card(v: &mut [f32], stone: bool, face_down: bool) {
    v[TIMES_PLAYED_COL] = 0.0;
    if stone && !face_down {
        for col in STONE_ROW_COLS {
            v[col] = 0.0;
        }
    }
}

/// `deck_tallies(f, deck, f_on)` into `hand_summary[28:46]` (the caller zeroes `f`): Stones out of the rank and suit
/// numerators, nothing under F; the pile size always.
pub fn deck_tallies(f: &mut [f32], game: &Game, f_on: bool) -> Result<(), ObsError> {
    let quarter = 0.25f64 as f32;
    let thirteenth = (1.0f64 / 13.0) as f32;
    let deck = game.gs.areas.deck();
    if !f_on {
        for c in deck.iter() {
            if is_stone(c) {
                continue;
            }
            let b = c.base.as_ref().ok_or_else(|| ObsError::Value(format!("card {} has no base (RANK_ID[None])", c.sort_id)))?;
            let ri = i32::from(b.id()) - 2;
            if (0..13).contains(&ri) {
                f[28 + ri as usize] += quarter;
            }
            let si = match b.suit {
                jackdaw_core::card::Suit::Spades => 0,
                jackdaw_core::card::Suit::Hearts => 1,
                jackdaw_core::card::Suit::Clubs => 2,
                jackdaw_core::card::Suit::Diamonds => 3,
            };
            f[41 + si] += thirteenth;
        }
    }
    f[45] = PyInt::from(deck.len()).truediv(&PyInt::from(52i64))? as f32;
    Ok(())
}

// ------------------------------------------------------------------------------------------------- obs v3 (S2)
// Build plan 2.1 (the `v3` key) and 2.3 (the public-information fixes); the Python twin is `public_view.py`'s v3
// section. Everything here runs only under `ObsVersion::V3`.

/// The 28 boss keys in jackdaw's blind order (`jackdaw_data::BLINDS` minus `bl_small`, `bl_big`; `public_view.BOSS_KEYS`).
pub const BOSS_KEYS: [&str; 28] = [
    "bl_hook", "bl_ox", "bl_house", "bl_wall", "bl_wheel", "bl_arm", "bl_club", "bl_fish", "bl_psychic", "bl_goad",
    "bl_water", "bl_window", "bl_manacle", "bl_eye", "bl_mouth", "bl_plant", "bl_serpent", "bl_pillar", "bl_needle",
    "bl_head", "bl_tooth", "bl_flint", "bl_mark", "bl_final_acorn", "bl_final_leaf", "bl_final_vessel",
    "bl_final_heart", "bl_final_bell",
];
/// The 24 tag keys, sorted (jackdaw-env `observation.rs` `TAG_KEYS`; `public_view.TAG_KEYS`).
pub const TAG_KEYS: [&str; 24] = [
    "tag_boss", "tag_buffoon", "tag_charm", "tag_coupon", "tag_d_six", "tag_double", "tag_economy", "tag_ethereal",
    "tag_foil", "tag_garbage", "tag_handy", "tag_holo", "tag_investment", "tag_juggle", "tag_meteor", "tag_negative",
    "tag_orbital", "tag_polychrome", "tag_rare", "tag_skip", "tag_standard", "tag_top_up", "tag_uncommon",
    "tag_voucher",
];
/// `v3[104:112]`: the enhancement order of the unseen-pool counts.
pub const V3_ENHANCEMENTS: [&str; 8] = ["m_bonus", "m_mult", "m_wild", "m_glass", "m_steel", "m_stone", "m_gold", "m_lucky"];
/// `v3[112:115]`: the edition order (jackdaw's edition kind names).
pub const V3_EDITIONS: [&str; 3] = ["foil", "holo", "polychrome"];
/// `v3[115:119]`: the seal order.
pub const V3_SEALS: [&str; 4] = ["Gold", "Red", "Blue", "Purple"];

const V3_BOSS: usize = 0;
const V3_ACTIVE: usize = 28;
const V3_TAG_SMALL: usize = 56;
const V3_TAG_BIG: usize = 80;
const V3_ENH: usize = 104;
const V3_EDI: usize = 112;
const V3_SEAL: usize = 115;
const V3_POOL: usize = 119;
const V3_FOOL: usize = 120;
const V3_OBELISK: usize = 121;
const V3_OBELISK_LEAD: usize = 133;
const V3_MAIL: usize = 134;
const V3_CASTLE: usize = 147;
const V3_ANCIENT: usize = 151;
const V3_IDOL_RANK: usize = 155;
const V3_IDOL_SUIT: usize = 168;
const V3_TODO: usize = 172;
/// The actual number of hand cards / 16, clipped to 1: above 8 jackdaw subsamples the play/discard combos, so the
/// slot head turns off (`slot_head.slot_layout`; fix round 1, B1).
const V3_HAND: usize = 184;
const _: () = assert!(V3_TODO + 12 == V3_HAND && V3_HAND + 1 == crate::types::D_V3);

/// How hidden hand cards shape the deck-derived features under v3 (`public_view.hidden_mode`).
///
/// The real game's unseen pool (its "remaining" deck view) is the draw pile, the face-down hand cards and the cards
/// discarded face down this round under a live gated boss (Lua `ability.wheel_flipped`, notes/decisions/rust_port/
/// round29/facts/engine_facts.md A1-A3). jackdaw keeps no such flag, so a face-down discard cannot be told apart.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum HiddenMode {
    /// No hand card face down and no possible face-down discard: the unseen pool is the draw pile (v2's F-off path).
    Open,
    /// A hand card is face down and no discard was made this round under the live gated boss: the unseen pool is the
    /// draw pile plus the face-down hand cards; HIST and proximity zero; the discard menu off.
    Pool,
    /// A live (not disabled) gated boss with a discard this round and a non-empty discard pile: a face-down card may
    /// sit in the discard pile, so the pool is unknown and v2's gate-F zeroing applies (an S2 deviation from build
    /// plan 2.3, reported).
    Concealed,
}

/// `hidden_mode(game)`.
pub fn hidden_mode(game: &Game) -> HiddenMode {
    let live_gate = game
        .gs
        .blind
        .as_ref()
        .is_some_and(|b| !b.disabled && b.key.is_some_and(|k| GATED_BOSSES.contains(&k.key())));
    if live_gate && game.gs.current_round.discards_used > 0.0 && !game.gs.areas.discard().is_empty() {
        return HiddenMode::Concealed;
    }
    if game.gs.areas.hand().iter().any(is_face_down) { HiddenMode::Pool } else { HiddenMode::Open }
}

/// `unseen_pool(game, mode)`: the draw pile, then (mode Pool) the face-down hand cards in hand order; empty when
/// Concealed.
pub fn unseen_pool(game: &Game, mode: HiddenMode) -> Vec<&Card> {
    let a = &game.gs.areas;
    match mode {
        HiddenMode::Concealed => Vec::new(),
        HiddenMode::Open => a.deck().iter().collect(),
        HiddenMode::Pool => a.deck().iter().chain(a.hand().iter().filter(|c| is_face_down(c))).collect(),
    }
}

/// `scatter_global_v3(g, game, hand, mode)`: Open is v2's F-off path; Concealed is v2's F-on zeroing; Pool zeroes HIST
/// and proximity and recomputes the outs over the unseen pool (Stones out of the numerators).
pub fn scatter_global_v3(g: &mut [f32; D_GLOBAL], game: &Game, mode: HiddenMode) -> Result<(), ObsError> {
    match mode {
        HiddenMode::Open => return scatter_global(g, game, false),
        HiddenMode::Concealed => return scatter_global(g, game, true),
        HiddenMode::Pool => {}
    }
    g[HIST0..HIST1].fill(0.0);
    g[PROX0..PROX0 + 2].fill(0.0);
    g[OUTS0..OUTS0 + 2].fill(0.0);
    let hand: Vec<&Card> = game.gs.areas.hand().iter().collect();
    let (_, _, suit, count, gaps) = draws_public(&hand)?;
    let pool = unseen_pool(game, mode);
    if pool.is_empty() {
        return Ok(());
    }
    let n = pool.len() as f64;
    if let Some(suit) = suit
        && count < 5
    {
        let mut k = 0usize;
        for c in &pool {
            if !is_stone(c) && rank_suit(c)?.1 == suit {
                k += 1;
            }
        }
        g[OUTS0] = (k as f64 / n) as f32;
    }
    if gaps != 0 {
        let mut k = 0usize;
        for c in &pool {
            if !is_stone(c) && gaps & (1u32 << rank_suit(c)?.0) != 0 {
                k += 1;
            }
        }
        g[OUTS0 + 1] = (k as f64 / n) as f32;
    }
    Ok(())
}

/// `scatter_base_v3`: [`scatter_base`] with [`scatter_global_v3`] for the global block.
pub fn scatter_base_v3(base: &mut BaseObs, game: &Game, mode: HiddenMode) -> Result<(), ObsError> {
    scatter_global_v3(&mut base.global, game, mode)?;
    scrub_card_rows_area(base.entity_mut(0), game.gs.areas.hand());
    scrub_card_rows_area(&mut base.pack_card, game.gs.areas.pack_cards());
    Ok(())
}

/// Zero-allocation [`scrub_card_rows`] directly over a `jackdaw_core::area::Cards` view.
fn scrub_card_rows_area(rows: &mut [f32], cards: jackdaw_core::area::Cards<'_>) {
    let cap = rows.len() / CARD_W;
    let n = cards.len().min(cap);
    for r in 0..cap {
        rows[r * CARD_W + TIMES_PLAYED_COL] = 0.0;
    }
    let mut first_up: Option<usize> = None;
    let mut all_up_stone = true;
    for (i, c) in cards.iter().enumerate() {
        let up = !is_face_down(c);
        let stone = is_stone(c);
        if i < n && up && stone {
            for col in STONE_ROW_COLS {
                rows[i * CARD_W + col] = 0.0;
            }
        }
        if up {
            if first_up.is_none() {
                first_up = Some(i);
            }
            if !stone {
                all_up_stone = false;
            }
        }
    }
    if let Some(first) = first_up
        && all_up_stone
    {
        for r in 0..n {
            rows[r * CARD_W + SCORING_COL] = 0.0;
        }
        if first < n {
            rows[first * CARD_W + SCORING_COL] = 1.0;
        }
    }
}

/// `tallies_v3(f, game, mode)`: `hand_summary[28:46]` rewritten (zeroed first). Open: v2's tallies over the draw pile;
/// Pool: the same tallies over the unseen pool, `[45]` its size / 52; Concealed: v2's gate-F tallies (zero, `[45]` the
/// draw pile size / 52).
pub fn tallies_v3(f: &mut [f32], game: &Game, mode: HiddenMode) -> Result<(), ObsError> {
    f[28..46].fill(0.0);
    match mode {
        HiddenMode::Open => deck_tallies(f, game, false),
        HiddenMode::Concealed => deck_tallies(f, game, true),
        HiddenMode::Pool => {
            let quarter = 0.25f64 as f32;
            let thirteenth = (1.0f64 / 13.0) as f32;
            let pool = unseen_pool(game, mode);
            for c in &pool {
                if is_stone(c) {
                    continue;
                }
                let (r, s) = rank_suit(c)?;
                let ri = i32::from(r) - 2;
                if (0..13).contains(&ri) {
                    f[28 + ri as usize] += quarter;
                }
                if let Some(si) = ["Spades", "Hearts", "Clubs", "Diamonds"].iter().position(|&x| x == s) {
                    f[41 + si] += thirteenth;
                }
            }
            f[45] = (pool.len() as f64 / 52.0) as f32;
            Ok(())
        }
    }
}

fn index_of(keys: &[&str], k: &str) -> Option<usize> {
    keys.iter().position(|&x| x == k)
}

/// A blind slot's skip tag is still on offer: the slot is up for selection or upcoming.
fn tag_offered(state: &str) -> bool {
    matches!(state, "Select" | "Upcoming")
}

/// `v3_key(d, mode)`: the `v3` key (build plan 2.1), every value public (zero when not applicable).
pub fn v3_key(game: &Game, mode: HiddenMode) -> Result<Vec<f32>, ObsError> {
    let mut v = vec![0.0f32; crate::types::D_V3];
    v3_key_into(game, mode, &mut v)?;
    Ok(v)
}

/// Zero-allocation [`v3_key`] writing into a caller-provided slice of length `D_V3` (zeroed first).
pub fn v3_key_into(game: &Game, mode: HiddenMode, v: &mut [f32]) -> Result<(), ObsError> {
    use jackdaw_core::card::{EditionKind, Seal};
    use jackdaw_core::hand_eval::HandType;
    use jackdaw_core::state::BlindSlot;
    use jackdaw_data::centers::{M_BONUS, M_GLASS, M_GOLD, M_LUCKY, M_MULT, M_STEEL, M_STONE, M_WILD};

    const HAND_ORDER: [HandType; 12] = [
        HandType::HighCard,
        HandType::Pair,
        HandType::TwoPair,
        HandType::ThreeOfAKind,
        HandType::Straight,
        HandType::Flush,
        HandType::FullHouse,
        HandType::FourOfAKind,
        HandType::StraightFlush,
        HandType::FiveOfAKind,
        HandType::FlushHouse,
        HandType::FlushFive,
    ];

    v.fill(0.0);
    let gs = &game.gs;
    let rr = &gs.round_resets;
    // [0:28] the ante's Boss Blind; [28:56] the live boss in hand play and round eval
    if let Some(k) = rr.blind_choice(BlindSlot::Boss).and_then(|b| index_of(&BOSS_KEYS, b.key())) {
        v[V3_BOSS + k] = 1.0;
    }
    if matches!(gs.phase, jackdaw_core::state::Phase::SelectingHand | jackdaw_core::state::Phase::RoundEval)
        && let Some(k) = gs.blind.as_ref().and_then(|b| b.key).and_then(|b| index_of(&BOSS_KEYS, b.key()))
    {
        v[V3_ACTIVE + k] = 1.0;
    }
    // [56:104] the skip tags on offer
    if let Some(tags) = rr.blind_tags {
        for (slot, off) in [(BlindSlot::Small, V3_TAG_SMALL), (BlindSlot::Big, V3_TAG_BIG)] {
            if tag_offered(rr.blind_state(slot))
                && let Some(k) = tags[slot.index()].and_then(|t| index_of(&TAG_KEYS, t.key()))
            {
                v[off + k] = 1.0;
            }
        }
    }
    // [104:120] the unseen pool by enhancement, edition and seal, and its size (zero when Concealed)
    if mode != HiddenMode::Concealed {
        let (mut enh, mut edi, mut seal) = ([0usize; 8], [0usize; 3], [0usize; 4]);
        let mut pool_len = 0usize;
        let mut tally = |c: &Card| {
            pool_len += 1;
            match c.center {
                M_BONUS => enh[0] += 1,
                M_MULT => enh[1] += 1,
                M_WILD => enh[2] += 1,
                M_GLASS => enh[3] += 1,
                M_STEEL => enh[4] += 1,
                M_STONE => enh[5] += 1,
                M_GOLD => enh[6] += 1,
                M_LUCKY => enh[7] += 1,
                _ => {}
            }
            if let Some(e) = &c.edition {
                match e.kind {
                    EditionKind::Foil => edi[0] += 1,
                    EditionKind::Holo => edi[1] += 1,
                    EditionKind::Polychrome => edi[2] += 1,
                    _ => {}
                }
            }
            if let Some(s) = c.seal {
                match s {
                    Seal::Gold => seal[0] += 1,
                    Seal::Red => seal[1] += 1,
                    Seal::Blue => seal[2] += 1,
                    Seal::Purple => seal[3] += 1,
                }
            }
        };
        for c in gs.areas.deck().iter() {
            tally(c);
        }
        if mode == HiddenMode::Pool {
            for c in gs.areas.hand().iter() {
                if is_face_down(c) {
                    tally(c);
                }
            }
        }
        let per52 = |n: usize| (n as f64 / 52.0) as f32;
        for (i, n) in enh.into_iter().enumerate() {
            v[V3_ENH + i] = per52(n);
        }
        for (i, n) in edi.into_iter().enumerate() {
            v[V3_EDI + i] = per52(n);
        }
        for (i, n) in seal.into_iter().enumerate() {
            v[V3_SEAL + i] = per52(n);
        }
        v[V3_POOL] = per52(pool_len);
    }
    // [120] The Fool's card
    if let Some(c) = gs.last_tarot_planet {
        v[V3_FOOL] = (f64::from(crate::shop::center_key_id(c.key())) / f64::from(crate::shop::num_center_keys())) as f32;
    }
    // [121:134] Obelisk: the most-played hand(s) and the lead over the next count
    let mut played = [0.0f64; 12];
    let (mut top0, mut top1) = (f64::NEG_INFINITY, f64::NEG_INFINITY);
    for (i, &h) in HAND_ORDER.iter().enumerate() {
        let p = gs.hand(h).played;
        played[i] = p;
        if p >= top0 {
            top1 = top0;
            top0 = p;
        } else if p > top1 {
            top1 = p;
        }
    }
    if top0 > 0.0 {
        for (i, &p) in played.iter().enumerate() {
            if p == top0 {
                v[V3_OBELISK + i] = 1.0;
            }
        }
        v[V3_OBELISK_LEAD] = ((top0 - top1) / 10.0) as f32;
    }
    // [134:184] the held conditional jokers' public conditions (any facing: the player knows what it holds)
    let cr = &gs.current_round;
    let jokers = gs.areas.jokers();
    let rank_i = |r: jackdaw_core::card::Rank| usize::from(r.id()) - 2;
    for j in jokers.iter() {
        match j.center.key() {
            "j_mail" => v[V3_MAIL + rank_i(cr.mail_card)] = 1.0,
            "j_castle" => v[V3_CASTLE + suit_enc(cr.castle_card.name())?] = 1.0,
            "j_ancient" => {
                if let Some(s) = cr.ancient_card {
                    v[V3_ANCIENT + suit_enc(s.name())?] = 1.0;
                }
            }
            "j_idol" => {
                v[V3_IDOL_RANK + rank_i(cr.idol_card.1)] = 1.0;
                v[V3_IDOL_SUIT + suit_enc(cr.idol_card.0.name())?] = 1.0;
            }
            "j_todo_list" => {
                if let Some(i) = j.ability.to_do_poker_hand.and_then(|h| index_of(&crate::honest::HAND_TYPES, h.name())) {
                    v[V3_TODO + i] = 1.0;
                }
            }
            _ => {}
        }
    }
    // [184] the hand length (public: the player sees every card in hand, face down or not)
    v[V3_HAND] = (gs.areas.hand().len().min(16) as f64 / 16.0) as f32;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn float_repr_as_python() {
        for (x, want) in [
            (0.0, "0.0"),
            (-0.0, "-0.0"),
            (30.0, "30.0"),
            (1.5, "1.5"),
            (0.1 + 0.2, "0.30000000000000004"),
            (1e16, "1e+16"),
            (1.5e16, "1.5e+16"),
            (1e15, "1000000000000000.0"),
            (123456789012345.6, "123456789012345.6"),
            (0.0001, "0.0001"),
            (0.00001, "1e-05"),
            (-2.5e-7, "-2.5e-07"),
            (1e100, "1e+100"),
            (f64::INFINITY, "inf"),
        ] {
            assert_eq!(py_float_repr(x), want, "{x}");
        }
    }

    #[test]
    fn version_parse() {
        assert_eq!(ObsVersion::parse("v2"), Ok(ObsVersion::V2));
        assert_eq!(ObsVersion::parse("v3"), Ok(ObsVersion::V3));
        assert_eq!(ObsVersion::parse("v4").unwrap_err(), "obs_version must be one of ('v1', 'v2', 'v3'), got 'v4'");
        assert!(ObsVersion::V3.is_public() && ObsVersion::V2.is_public() && !ObsVersion::V1.is_public());
        assert_eq!(ObsVersion::default(), ObsVersion::V1);
    }

    #[test]
    fn v3_key_orders_follow_jackdaw() {
        let bosses: Vec<&str> =
            jackdaw_data::BLINDS.iter().map(|b| b.key).filter(|k| *k != "bl_small" && *k != "bl_big").collect();
        assert_eq!(bosses, BOSS_KEYS);
        let mut tags: Vec<&str> = jackdaw_data::TAGS.iter().map(|t| t.key).collect();
        tags.sort_unstable();
        assert_eq!(tags, TAG_KEYS);
        for h in crate::honest::HAND_TYPES {
            assert!(jackdaw_core::hand_eval::HandType::ALL.iter().any(|t| t.name() == h), "{h}");
        }
    }
}
