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

use jackdaw_core::card::{Card, Facing};
use jackdaw_core::game::Game;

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
        out.push_str(&py_float_repr(self.bonus));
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
    let hand: Vec<&Card> = areas.hand().iter().collect();
    if deck.iter().any(is_stone) || hand.iter().any(|c| is_stone(c) && !is_face_down(c)) {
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
    scrub_card_rows(&mut base.hand_card, &hand);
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
            let (r, s) = rank_suit(c)?;
            let ri = i32::from(r) - 2;
            if (0..13).contains(&ri) {
                f[28 + ri as usize] += quarter;
            }
            if let Some(si) = ["Spades", "Hearts", "Clubs", "Diamonds"].iter().position(|&x| x == s) {
                f[41 + si] += thirteenth;
            }
        }
    }
    f[45] = PyInt::from(deck.len()).truediv(&PyInt::from(52i64))? as f32;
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
}
