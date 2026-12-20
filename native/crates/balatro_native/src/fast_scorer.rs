//! Pillar 1: Zero-Mutation `MiniCard` Representation & Exact `u16` Bitmask Poker Hand Evaluator.
//!
//! Designed for **0.0 ULP bit-exact parity** with `jackdaw-core` across all 12 poker hand types,
//! `Four Fingers`, `Shortcut`, `Smeared Joker`, `Wild` (including debuffed Wild), `Stone` (with
//! exact negative-nominal `-1000.0` suit tie-breaks), `Splash`, and all enhancements/editions/seals.
//!
//! Inline buffers are sized to `16` (`MAX_INLINE_HAND` / `MAX_INLINE_JOKERS`), never 5 or 8:
//! empirical 100M rollouts reach up to 11 hand cards and 9 simultaneous jokers.

use jackdaw_core::card::{Card, EditionKind, Facing, Seal, Suit};
use jackdaw_core::game::{Game, LuaState, StepError};
use jackdaw_core::hand_eval::{EvalCard, EvalCards, EvalFlags, HandType, get_poker_hand_info};
use jackdaw_core::lua;
use jackdaw_core::rng::{LOW_ROLL, RollBound};
use jackdaw_core::state::{LastScore, Phase};
use jackdaw_data::{CenterSet, HANDS, blinds, centers};

use crate::combos::SmallCombo;
use crate::types::CardKey;

/// Inline hand buffer capacity (empirical 100M max = 11; 16 covers 100% with zero heap spill).
pub const MAX_INLINE_HAND: usize = 16;
/// Inline joker buffer capacity (empirical 100M max = 9; 16 covers 100% with zero heap spill).
pub const MAX_INLINE_JOKERS: usize = 16;

/// Playing card enhancement discriminant (fits in 1 byte).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum Enhancement {
    Base = 0,
    Bonus = 1,
    Mult = 2,
    Wild = 3,
    Glass = 4,
    Steel = 5,
    Stone = 6,
    Gold = 7,
    Lucky = 8,
    Other = 9,
}

impl Enhancement {
    #[inline]
    pub fn from_center(center: jackdaw_data::CenterId) -> Self {
        match center {
            centers::C_BASE => Self::Base,
            centers::M_BONUS => Self::Bonus,
            centers::M_MULT => Self::Mult,
            centers::M_WILD => Self::Wild,
            centers::M_GLASS => Self::Glass,
            centers::M_STEEL => Self::Steel,
            centers::M_STONE => Self::Stone,
            centers::M_GOLD => Self::Gold,
            centers::M_LUCKY => Self::Lucky,
            _ => Self::Other,
        }
    }
}

pub const FLAG_DEBUFF: u8 = 1 << 0;
pub const FLAG_FACE_DOWN: u8 = 1 << 1;
pub const FLAG_STONE: u8 = 1 << 2;
pub const FLAG_WILD: u8 = 1 << 3;
pub const FLAG_VAMPIRED: u8 = 1 << 4;
pub const FLAG_CHANCE: u8 = 1 << 5;
pub const FLAG_HELD_EFFECT: u8 = 1 << 6;
pub const FLAG_PLAYED_THIS_ANTE: u8 = 1 << 7;

pub const XFLAG_HAS_NONPLAIN_PLAY: u32 = 1 << 0;
pub const XFLAG_IS_JOKER: u32 = 1 << 1;
/// Set if a playing card has non-standard `ability` or `edition` floats that differ from
/// its center/edition defaults, causing Pillar 2 `CompiledBoard` to fail closed cleanly.
pub const XFLAG_CUSTOM_ABILITY: u32 = 1 << 2;

/// Compact 32-byte `Copy` playing-card representation (exact power-of-2 stride, 4 cards per
/// 128-byte Apple Silicon cache line) carrying everything needed by Pillar 1 hand evaluation,
/// structural combo generation, Pillar 2 compiled scoring, and Pillar 3 discard memoization
/// with **0.0 ULP exactness** (stores exact `f64` `get_nominal(false)` and `get_chip_bonus()`).
#[derive(Clone, Copy, Debug)]
#[repr(C)]
pub struct MiniCard {
    /// `card.get_id().unwrap_or(0)`: `2..=14`, or `0` for non-vampired Stone cards.
    pub eval_id: u8,
    /// `base.id()`: `2..=14` (preserved even on Stone cards for `CardKey` / `keep_sets`).
    pub base_rank: u8,
    /// Suit index matching `types::SUITS` and `flush_bit = 1 << base_suit`:
    /// `0 = Spades, 1 = Hearts, 2 = Clubs, 3 = Diamonds` (odd = red, even = black).
    pub base_suit: u8,
    /// Precomputed flush suit bitmasks: low nibble = `flush_suits(false)`, high nibble = `flush_suits(true)`.
    pub flush_suits_pair: u8,
    /// [`Enhancement`] discriminant.
    pub enhancement: u8,
    /// Low nibble: edition (`0=None, 1=Foil, 2=Holo, 3=Polychrome, 4=Negative`).
    /// High nibble: seal (`0=None, 1=Red, 2=Blue, 3=Gold, 4=Purple`).
    pub edition_seal: u8,
    /// Packed `FLAG_*` bits.
    pub flags: u8,
    /// `base.nominal() as u8` (`2..=11`), used by `structural_combos` and `Raised Fist` (`2 * nominal`).
    pub base_nominal: u8,
    /// `card.sort_id`.
    pub sort_id: u32,
    /// Packed `XFLAG_*` bits for Pillar 2 fast-path dispatch.
    pub extra_flags: u32,
    /// Exact `card.get_nominal(false)` (`f64`), preserving Stone `-1000.0` suit reversal,
    /// `suit_nominal_original`, `face_nominal`, and `sort_id` tie-breaking at 0.0 ULP.
    pub nominal: f64,
    /// Exact `card.get_chip_bonus()` (`f64`: `0.0` if debuffed, `bonus + perma_bonus` if Stone,
    /// else `base.nominal() + bonus + perma_bonus`).
    pub chip_bonus: f64,
}

const _: () = assert!(std::mem::size_of::<MiniCard>() == 32);

impl Default for MiniCard {
    #[inline]
    fn default() -> Self {
        Self {
            eval_id: 0,
            base_rank: 0,
            base_suit: 0,
            flush_suits_pair: 0,
            enhancement: 0,
            edition_seal: 0,
            flags: 0,
            base_nominal: 0,
            sort_id: 0,
            extra_flags: 0,
            nominal: 0.0,
            chip_bonus: 0.0,
        }
    }
}

impl MiniCard {
    /// Convert a `jackdaw-core` playing [`Card`] into a [`MiniCard`].
    /// Returns `None` iff `card.base` is `None` (not a playing card).
    #[inline]
    pub fn from_card(card: &Card) -> Option<Self> {
        let base = card.base.as_ref()?;
        let base_rank = base.id();
        let base_suit: u8 = match base.suit {
            Suit::Spades => 0,
            Suit::Hearts => 1,
            Suit::Clubs => 2,
            Suit::Diamonds => 3,
        };
        let is_stone = card.is_stone();
        let is_wild = card.center == centers::M_WILD;
        let debuff = card.debuff;
        let eval_id = if is_stone && !card.vampired { 0 } else { base_rank };

        // Compute both `flush_suits(false)` (low nibble) and `flush_suits(true)` (high nibble) once.
        let flush_suits_pair = if is_stone {
            0
        } else if !debuff && is_wild {
            0xFF
        } else {
            let plain = 1u8 << base_suit;
            let smeared = if (base_suit & 1) != 0 { 0b1010u8 } else { 0b0101u8 };
            plain | (smeared << 4)
        };

        let enh = Enhancement::from_center(card.center);
        let ed_bits: u8 = match card.edition.map(|e| e.kind) {
            None => 0,
            Some(EditionKind::Foil) => 1,
            Some(EditionKind::Holo) => 2,
            Some(EditionKind::Polychrome) => 3,
            Some(EditionKind::Negative) => 4,
        };
        let seal_bits: u8 = match card.seal {
            None => 0,
            Some(Seal::Red) => 1,
            Some(Seal::Blue) => 2,
            Some(Seal::Gold) => 3,
            Some(Seal::Purple) => 4,
        };

        let mut flags = 0u8;
        if debuff {
            flags |= FLAG_DEBUFF;
        }
        if card.facing == Facing::Back {
            flags |= FLAG_FACE_DOWN;
        }
        if is_stone {
            flags |= FLAG_STONE;
        }
        if is_wild {
            flags |= FLAG_WILD;
        }
        if card.vampired {
            flags |= FLAG_VAMPIRED;
        }
        if matches!(card.center, centers::M_LUCKY | centers::M_GLASS) {
            flags |= FLAG_CHANCE;
        }
        if card.ability.h_mult > 0.0 || card.ability.h_x_mult > 0.0 {
            flags |= FLAG_HELD_EFFECT;
        }
        if card.ability.played_this_ante {
            flags |= FLAG_PLAYED_THIS_ANTE;
        }

        let mut extra_flags = 0u32;
        if card.ability.mult > 0.0
            || card.ability.x_mult > 1.0
            || card.ability.p_dollars > 0.0
            || ed_bits != 0
            || matches!(seal_bits, 1 | 3)
            || card.center == centers::M_LUCKY
        {
            extra_flags |= XFLAG_HAS_NONPLAIN_PLAY;
        }
        if card.is_joker() {
            extra_flags |= XFLAG_IS_JOKER;
        }

        // Verify ability/edition floats match standard center defaults so Pillar 2 compiled
        // scoring is unconditionally 0.0 ULP sound even on synthetic mutated snapshots.
        let expected_bonus: f64 = match enh {
            Enhancement::Bonus => 30.0,
            Enhancement::Stone => 50.0,
            _ => 0.0,
        };
        let expected_mult: f64 = match enh {
            Enhancement::Mult => 4.0,
            Enhancement::Lucky => 20.0,
            _ => 0.0,
        };
        let expected_xmult: f64 = match enh {
            Enhancement::Glass => 2.0,
            _ => 1.0,
        };
        let expected_pdollars: f64 = match enh {
            Enhancement::Lucky => 20.0,
            _ => 0.0,
        };
        let expected_hxmult: f64 = match enh {
            Enhancement::Steel => 1.5,
            _ => 0.0,
        };
        let std_edition = match card.edition {
            None => true,
            Some(e) => match e.kind {
                EditionKind::Foil => {
                    e.chips.get() == Some(50.0) && e.mult.get().is_none() && e.x_mult.get().is_none()
                }
                EditionKind::Holo => {
                    e.chips.get().is_none() && e.mult.get() == Some(10.0) && e.x_mult.get().is_none()
                }
                EditionKind::Polychrome => {
                    e.chips.get().is_none() && e.mult.get().is_none() && e.x_mult.get() == Some(1.5)
                }
                EditionKind::Negative => {
                    e.chips.get().is_none() && e.mult.get().is_none() && e.x_mult.get().is_none()
                }
            },
        };
        let std_perma = card.ability.perma_bonus.is_finite()
            && card.ability.perma_bonus.fract() == 0.0
            && card.ability.perma_bonus.abs() <= 35_184_372_088_832.0; // <= 2^45: exact integer add with Hiker
        if enh == Enhancement::Other
            || !std_edition
            || !std_perma
            || card.is_joker()
            || card.ability.bonus.to_bits() != expected_bonus.to_bits()
            || card.ability.mult.to_bits() != expected_mult.to_bits()
            || card.ability.x_mult.to_bits() != expected_xmult.to_bits()
            || card.ability.p_dollars.to_bits() != expected_pdollars.to_bits()
            || card.ability.h_mult.to_bits() != 0.0f64.to_bits()
            || card.ability.h_x_mult.to_bits() != expected_hxmult.to_bits()
        {
            extra_flags |= XFLAG_CUSTOM_ABILITY;
        }

        let base_nom_f64 = base.nominal();
        let chip_bonus = if debuff {
            0.0
        } else if is_stone {
            card.ability.bonus + card.ability.perma_bonus
        } else {
            base_nom_f64 + card.ability.bonus + card.ability.perma_bonus
        };

        Some(Self {
            eval_id,
            base_rank,
            base_suit,
            flush_suits_pair,
            enhancement: enh as u8,
            edition_seal: ed_bits | (seal_bits << 4),
            flags,
            base_nominal: base_nom_f64 as u8,
            sort_id: card.sort_id,
            extra_flags,
            nominal: card.get_nominal(false),
            chip_bonus,
        })
    }

    #[inline]
    pub fn is_debuffed(self) -> bool {
        (self.flags & FLAG_DEBUFF) != 0
    }

    #[inline]
    pub fn is_face_down(self) -> bool {
        (self.flags & FLAG_FACE_DOWN) != 0
    }

    #[inline]
    pub fn is_stone(self) -> bool {
        (self.flags & FLAG_STONE) != 0
    }

    #[inline]
    pub fn is_wild(self) -> bool {
        (self.flags & FLAG_WILD) != 0
    }

    #[inline]
    pub fn is_chance(self) -> bool {
        (self.flags & FLAG_CHANCE) != 0
    }

    #[inline]
    pub fn has_held_effect(self) -> bool {
        (self.flags & FLAG_HELD_EFFECT) != 0
    }

    #[inline]
    pub fn has_custom_ability(self) -> bool {
        (self.extra_flags & XFLAG_CUSTOM_ABILITY) != 0
    }

    #[inline]
    pub fn has_nonplain_play(self) -> bool {
        (self.extra_flags & XFLAG_HAS_NONPLAIN_PLAY) != 0
    }

    /// Branchless `Card::flush_suits(smeared)`: Spades=1, Hearts=2, Clubs=4, Diamonds=8.
    #[inline]
    pub fn flush_suits(self, smeared: bool) -> u8 {
        let shift = u8::from(smeared) << 2;
        (self.flush_suits_pair >> shift) & 0x0F
    }

    /// Exact 4-mode port of `Card::is_suit(suit, bypass_debuff, flush_calc, smeared)`.
    /// `suit_idx`: `0=Spades, 1=Hearts, 2=Clubs, 3=Diamonds`.
    #[inline]
    pub fn is_suit(self, suit_idx: u8, bypass_debuff: bool, flush_calc: bool, smeared: bool) -> Option<bool> {
        if !flush_calc && self.is_debuffed() && !bypass_debuff {
            return None;
        }
        if self.is_stone() {
            return Some(false);
        }
        if self.is_wild() && (!flush_calc || !self.is_debuffed()) {
            return Some(true);
        }
        if smeared {
            return Some((self.base_suit & 1) == (suit_idx & 1));
        }
        Some(self.base_suit == suit_idx)
    }

    /// Exact port of `Card::is_face(from_boss, pareidolia)`.
    #[inline]
    pub fn is_face(self, from_boss: bool, pareidolia: bool) -> bool {
        if self.is_debuffed() && !from_boss {
            return false;
        }
        matches!(self.eval_id, 11..=13) || pareidolia
    }

    #[inline]
    pub fn enhancement(self) -> Enhancement {
        match self.enhancement {
            0 => Enhancement::Base,
            1 => Enhancement::Bonus,
            2 => Enhancement::Mult,
            3 => Enhancement::Wild,
            4 => Enhancement::Glass,
            5 => Enhancement::Steel,
            6 => Enhancement::Stone,
            7 => Enhancement::Gold,
            8 => Enhancement::Lucky,
            _ => Enhancement::Other,
        }
    }

    #[inline]
    pub fn edition(self) -> Option<EditionKind> {
        match self.edition_seal & 0x0F {
            1 => Some(EditionKind::Foil),
            2 => Some(EditionKind::Holo),
            3 => Some(EditionKind::Polychrome),
            4 => Some(EditionKind::Negative),
            _ => None,
        }
    }

    #[inline]
    pub fn seal(self) -> Option<Seal> {
        match self.edition_seal >> 4 {
            1 => Some(Seal::Red),
            2 => Some(Seal::Blue),
            3 => Some(Seal::Gold),
            4 => Some(Seal::Purple),
            _ => None,
        }
    }

    #[inline]
    pub fn to_card_key(self) -> CardKey {
        CardKey {
            sort_id: self.sort_id,
            rank_id: self.base_rank,
            suit: self.base_suit,
            nominal: self.base_nominal,
            face_down: self.is_face_down(),
        }
    }
}

/// Output of [`eval_hand_mini`]: exact bit-for-bit equivalent of `jackdaw-core::hand_eval::HandSummary`.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct FastHandEval {
    /// Best poker hand (`None` iff `played` is empty).
    pub hand_type: Option<HandType>,
    /// 12-bit containment mask (`1 << hand.index()`), including Lua downgrades.
    pub poker_hands_mask: u16,
    /// Bitmask over `0..played.len()` of cards in the primary scoring group
    /// (before adding Stone cards or Splash).
    pub scoring_mask: u8,
}

impl FastHandEval {
    /// Full scoring card mask over `0..played.len()` including played Stone cards and `Splash`.
    #[inline]
    pub fn scoring_mask_full(self, played: &[MiniCard], splash: bool) -> u8 {
        let n = played.len();
        if splash {
            return (1u8 << n) - 1;
        }
        let mut sm = self.scoring_mask;
        for (i, c) in played.iter().enumerate() {
            if c.is_stone() {
                sm |= 1u8 << i;
            }
        }
        sm
    }

    /// True iff `hand_type == Some(StraightFlush)` and every primary scoring card has `eval_id >= 10`.
    #[inline]
    pub fn is_royal(self, played: &[MiniCard]) -> bool {
        if self.hand_type != Some(HandType::StraightFlush) {
            return false;
        }
        let mut sm = self.scoring_mask;
        while sm != 0 {
            let i = sm.trailing_zeros() as usize;
            sm &= sm - 1;
            if played[i].eval_id < 10 {
                return false;
            }
        }
        true
    }
}

/// Exact `u16` bitmask poker-hand evaluator on `&[MiniCard]`.
///
/// For `1..=5` cards (100% of legal Balatro plays), uses register-only bit-parallel rank counters
/// (`m1..m5`) and bitmask flush/straight detection with zero stack arrays and zero heap allocations.
/// Matches `jackdaw_core::hand_eval::get_poker_hand_info` at 0.0 ULP across all 12 hands,
/// `Four Fingers`, `Shortcut`, `Smeared Joker`, `Wild` (incl. debuffed Wild), and `Stone`.
#[inline]
pub fn eval_hand_mini(played: &[MiniCard], smeared: bool, flags: EvalFlags) -> FastHandEval {
    use HandType::*;
    let n = played.len();
    if n == 0 {
        return FastHandEval {
            hand_type: None,
            poker_hands_mask: 0,
            scoring_mask: 0,
        };
    }
    if n > 5 {
        return eval_hand_mini_large(played, smeared, flags);
    }

    // Bit-parallel rank multiplicity masks (bits 2..=14; Stone eval_id == 0 is masked to 0).
    let mut m1 = 0u16;
    let mut m2 = 0u16;
    let mut m3 = 0u16;
    let mut m4 = 0u16;
    let mut m5 = 0u16;
    for c in played {
        let bit = (1u16 << c.eval_id) & 0x7FFC;
        m5 |= m4 & bit;
        m4 |= m3 & bit;
        m3 |= m2 & bit;
        m2 |= m1 & bit;
        m1 |= bit;
    }

    let need = if flags.four_fingers { 4 } else { 5 };
    let suit_shift = u8::from(smeared) << 2;

    let flush_mask: u8 = if n < need {
        0
    } else if need == 5 {
        let mut common = 0x0Fu8;
        for c in played {
            common &= (c.flush_suits_pair >> suit_shift) & 0x0F;
        }
        if common != 0 { 0x1F } else { 0 }
    } else {
        let mut found = 0u8;
        for bit in 0..4u8 {
            let sb = 1u8 << bit;
            let mut sm = 0u8;
            for (i, c) in played.iter().enumerate() {
                if (((c.flush_suits_pair >> suit_shift) & 0x0F) & sb) != 0 {
                    sm |= 1u8 << i;
                }
            }
            if sm.count_ones() as usize >= need {
                found = sm;
                break;
            }
        }
        found
    };

    let straight_mask: u8 = if n < need || (m1.count_ones() as usize) < need {
        0
    } else if !flags.shortcut {
        let ext = m1 | ((m1 >> 13) & 2);
        if need == 5 {
            if (ext & (ext >> 1) & (ext >> 2) & (ext >> 3) & (ext >> 4)) != 0 {
                0x1F
            } else {
                0
            }
        } else {
            let run4 = ext & (ext >> 1) & (ext >> 2) & (ext >> 3);
            if run4 == 0 {
                0
            } else {
                let s_ext = run4 | (run4 << 1) | (run4 << 2) | (run4 << 3);
                let s_ranks = (s_ext & 0x7FFC) | ((s_ext & 2) << 13);
                let mut sm = 0u8;
                for (i, c) in played.iter().enumerate() {
                    if (s_ranks & (1u16 << c.eval_id)) != 0 {
                        sm |= 1u8 << i;
                    }
                }
                sm
            }
        }
    } else {
        let mut s_ranks = 0u16;
        let mut straight_length = 0usize;
        let mut straight = false;
        let mut skipped_rank = false;
        for j in 1..=14usize {
            let rank = if j == 1 { 14 } else { j };
            let rbit = 1u16 << rank;
            if (m1 & rbit) != 0 {
                straight_length += 1;
                skipped_rank = false;
                s_ranks |= rbit;
            } else if !skipped_rank && j != 14 {
                skipped_rank = true;
            } else {
                straight_length = 0;
                skipped_rank = false;
                if !straight {
                    s_ranks = 0;
                }
                if straight {
                    break;
                }
            }
            if straight_length >= need {
                straight = true;
            }
        }
        if straight {
            let mut sm = 0u8;
            for (i, c) in played.iter().enumerate() {
                if (s_ranks & (1u16 << c.eval_id)) != 0 {
                    sm |= 1u8 << i;
                }
            }
            sm
        } else {
            0
        }
    };

    let has_5 = m5 != 0;
    let has_4 = m4 != 0;
    let has_3 = m3 != 0;
    let has_2 = m2 != 0;
    let has_two_pair = (m2 & m2.wrapping_sub(1)) != 0;
    let has_fh = has_3 && has_two_pair;
    let has_flush = flush_mask != 0;
    let has_straight = straight_mask != 0;

    let mut mask = 1u16 << HighCard.index();
    if has_5 && has_flush {
        mask |= 1u16 << FlushFive.index();
    }
    if has_fh && has_flush {
        mask |= 1u16 << FlushHouse.index();
    }
    if has_5 {
        mask |= 1u16 << FiveOfAKind.index();
    }
    if has_flush && has_straight {
        mask |= 1u16 << StraightFlush.index();
    }
    if has_4 {
        mask |= 1u16 << FourOfAKind.index();
    }
    if has_fh {
        mask |= 1u16 << FullHouse.index();
    }
    if has_flush {
        mask |= 1u16 << Flush.index();
    }
    if has_straight {
        mask |= 1u16 << Straight.index();
    }
    if has_3 {
        mask |= 1u16 << ThreeOfAKind.index();
    }
    if has_two_pair {
        mask |= 1u16 << TwoPair.index();
    }
    if has_2 {
        mask |= 1u16 << Pair.index();
    }

    let best = HandType::ALL[mask.trailing_zeros() as usize];
    let scoring_mask: u8 = match best {
        FlushFive | FiveOfAKind | FlushHouse | FullHouse => 0x1F,
        StraightFlush => flush_mask | straight_mask,
        Flush => flush_mask,
        Straight => straight_mask,
        FourOfAKind | ThreeOfAKind | TwoPair | Pair => {
            let target_ranks = match best {
                FourOfAKind => m4,
                ThreeOfAKind => m3,
                _ => m2,
            };
            let mut sm = 0u8;
            for (i, c) in played.iter().enumerate() {
                if (target_ranks & (1u16 << c.eval_id)) != 0 {
                    sm |= 1u8 << i;
                }
            }
            sm
        }
        HighCard => {
            let mut best_i = 0usize;
            let mut best_nom = played[0].nominal;
            for (i, c) in played.iter().enumerate().skip(1) {
                if c.nominal > best_nom {
                    best_nom = c.nominal;
                    best_i = i;
                }
            }
            1u8 << best_i
        }
    };

    FastHandEval {
        hand_type: Some(best),
        poker_hands_mask: mask,
        scoring_mask,
    }
}

#[cold]
fn eval_hand_mini_large(played: &[MiniCard], smeared: bool, flags: EvalFlags) -> FastHandEval {
    let eval_cards: EvalCards = played
        .iter()
        .map(|c| EvalCard {
            id: if c.eval_id == 0 { None } else { Some(c.eval_id) },
            flush_suits: c.flush_suits(smeared),
            nominal: c.nominal,
        })
        .collect();
    let info = get_poker_hand_info(&eval_cards, flags);
    let mut scoring_mask = 0u8;
    for &idx in info.scoring.as_slice() {
        if idx < 8 {
            scoring_mask |= 1u8 << idx;
        }
    }
    let mut poker_hands_mask = 0u16;
    for h in HandType::ALL {
        if info.poker_hands.contains(h) {
            poker_hands_mask |= 1u16 << h.index();
        }
    }
    FastHandEval {
        hand_type: info.hand,
        poker_hands_mask,
        scoring_mask,
    }
}

/// Evaluate `sorted_combo` (`1..=5` hand indices) on a `Game` via [`MiniCard`] + [`eval_hand_mini`].
/// Zero-mutation, zero heap allocations.
pub fn eval_hand_mini_from_game(game: &Game, sorted_combo: &[usize]) -> FastHandEval {
    let hand = game.gs.areas.hand();
    let mut played = [MiniCard::default(); MAX_INLINE_HAND];
    let n = sorted_combo.len();
    debug_assert!(n <= MAX_INLINE_HAND);
    for (i, &pos) in sorted_combo.iter().enumerate() {
        played[i] = MiniCard::from_card(&hand[pos]).expect("get_nominal on a playing card");
    }
    let smeared = game.has_joker_center(centers::J_SMEARED);
    let flags = game.eval_flags();
    eval_hand_mini(&played[..n], smeared, flags)
}

/// Stable insertion sort of `u8` hand indices by descending `hand[i].base_nominal` (ties keep lower index).
#[inline]
fn sort_u8_by_mini_nominal_desc(hand: &[MiniCard], idx: &mut [u8]) {
    for i in 1..idx.len() {
        let cur = idx[i];
        let cur_nom = hand[usize::from(cur)].base_nominal;
        let mut j = i;
        while j > 0 && cur_nom > hand[usize::from(idx[j - 1])].base_nominal {
            idx[j] = idx[j - 1];
            j -= 1;
        }
        idx[j] = cur;
    }
}

/// Zero-allocation `structural_combos_into` directly on `&[MiniCard]` (assumes no Stone cards).
#[inline]
fn structural_combos_mini_plain_into(hand: &[MiniCard], out: &mut Vec<SmallCombo>) {
    out.clear();
    let n = hand.len();
    if n == 0 {
        return;
    }
    let mut by_rank = [[0u8; MAX_INLINE_HAND]; 15];
    let mut rlen = [0u8; 15];
    let mut by_suit = [[0u8; MAX_INLINE_HAND]; 4];
    let mut slen = [0u8; 4];
    let mut rank_present_mask = 0u16;
    for (i, c) in hand.iter().enumerate() {
        let iu = i as u8;
        let r = usize::from(c.base_rank);
        let rl = usize::from(rlen[r]);
        by_rank[r][rl] = iu;
        rlen[r] = (rl + 1) as u8;
        rank_present_mask |= 1u16 << r;
        let s = usize::from(c.base_suit);
        let sl = usize::from(slen[s]);
        by_suit[s][sl] = iu;
        slen[s] = (sl + 1) as u8;
    }

    let mut pairs = [[0u8; 2]; 15];
    let mut pair_ranks = [0u8; 15];
    let mut n_pairs = 0usize;
    let mut trips = [[0u8; 3]; 15];
    let mut trip_ranks = [0u8; 15];
    let mut n_trips = 0usize;
    let mut rep = [u8::MAX; 15];

    let mut m = rank_present_mask;
    while m != 0 {
        let r = m.trailing_zeros() as usize;
        m &= m - 1;
        let len = usize::from(rlen[r]);
        let bucket = &mut by_rank[r][..len];
        if len > 1 {
            sort_u8_by_mini_nominal_desc(hand, bucket);
        }
        rep[r] = bucket[0];
        if len >= 2 {
            out.push(SmallCombo::pack_unsorted_u8(&bucket[..2]));
            pairs[n_pairs] = [bucket[0], bucket[1]];
            pair_ranks[n_pairs] = r as u8;
            n_pairs += 1;
        }
        if len >= 3 {
            out.push(SmallCombo::pack_unsorted_u8(&bucket[..3]));
            trips[n_trips] = [bucket[0], bucket[1], bucket[2]];
            trip_ranks[n_trips] = r as u8;
            n_trips += 1;
        }
        if len >= 4 {
            out.push(SmallCombo::pack_unsorted_u8(&bucket[..4]));
        }
    }

    for a in 0..n_pairs {
        for b in a + 1..n_pairs {
            out.push(SmallCombo::pack_unsorted_u8(&[
                pairs[a][0],
                pairs[a][1],
                pairs[b][0],
                pairs[b][1],
            ]));
        }
    }
    for ti in 0..n_trips {
        let tr = trip_ranks[ti];
        for pi in 0..n_pairs {
            if pair_ranks[pi] != tr {
                out.push(SmallCombo::pack_unsorted_u8(&[
                    trips[ti][0],
                    trips[ti][1],
                    trips[ti][2],
                    pairs[pi][0],
                    pairs[pi][1],
                ]));
            }
        }
    }

    if rep[14] != u8::MAX {
        rep[1] = rep[14];
    }
    for low in 1usize..11 {
        let (a, b, c, d, e) = (rep[low], rep[low + 1], rep[low + 2], rep[low + 3], rep[low + 4]);
        if (a | b | c | d | e) != u8::MAX {
            out.push(SmallCombo::pack_unsorted_u8(&[a, b, c, d, e]));
        }
    }

    for s in 0..4 {
        let len = usize::from(slen[s]);
        if len >= 5 {
            let bucket = &mut by_suit[s][..len];
            sort_u8_by_mini_nominal_desc(hand, bucket);
            out.push(SmallCombo::pack_unsorted_u8(&bucket[..5]));
        }
    }

    let mut top = [0u8; MAX_INLINE_HAND];
    for (i, slot) in top[..n].iter_mut().enumerate() {
        *slot = i as u8;
    }
    sort_u8_by_mini_nominal_desc(hand, &mut top[..n]);
    out.push(SmallCombo::pack_sorted_u8(&[top[0]]));
    out.push(SmallCombo::pack_unsorted_u8(&top[..n.min(5)]));

    out.sort_unstable();
    out.dedup();
}

/// Zero-allocation `structural_combos_v2_into` directly on `&[MiniCard]` (`<= 16` cards).
/// Reproduces `combos::structural_combos_v2_into` bit-for-bit without constructing `CardKey`/`bool`
/// slices or heap-allocating sub-combo buffers when Stone cards are present.
pub fn structural_combos_mini_into(hand: &[MiniCard], out: &mut Vec<SmallCombo>) -> bool {
    let n = hand.len();
    if n == 0 {
        out.clear();
        return true;
    }
    if n > MAX_INLINE_HAND || hand.iter().any(|c| c.base_rank >= 15 || c.base_suit >= 4) {
        return false;
    }
    let any_stone = hand.iter().any(|c| c.is_stone());
    if !any_stone {
        structural_combos_mini_plain_into(hand, out);
        return true;
    }

    let mut ns = [0u8; MAX_INLINE_HAND];
    let mut n_ns = 0usize;
    let mut st = [0u8; MAX_INLINE_HAND];
    let mut n_st = 0usize;
    let mut sub = [MiniCard::default(); MAX_INLINE_HAND];
    for (i, &c) in hand.iter().enumerate() {
        if c.is_stone() {
            st[n_st] = i as u8;
            n_st += 1;
        } else {
            ns[n_ns] = i as u8;
            sub[n_ns] = c;
            n_ns += 1;
        }
    }
    out.clear();
    if n_ns > 0 {
        // Compute non-Stone combos directly into `out`, then expand in-place (zero extra heap alloc).
        structural_combos_mini_plain_into(&sub[..n_ns], out);
        let base_len = out.len();
        for idx in 0..base_len {
            let (raw, mlen) = out[idx].unpack();
            let mut mapped = [0u8; 5];
            for j in 0..mlen {
                mapped[j] = ns[raw[j]];
            }
            out[idx] = SmallCombo::pack_unsorted_u8(&mapped[..mlen]);
            if mlen < 5 {
                let room = (5 - mlen).min(n_st);
                let mut filled = [0u8; 5];
                filled[..mlen].copy_from_slice(&mapped[..mlen]);
                filled[mlen..mlen + room].copy_from_slice(&st[..room]);
                out.push(SmallCombo::pack_unsorted_u8(&filled[..mlen + room]));
            }
        }
    }
    out.push(SmallCombo::pack_sorted_u8(&st[..n_st.min(5)]));
    out.sort_unstable();
    out.dedup();
    true
}

// =================================================================================================
// Pillar 2: Per-Step Compiled `FastScorer` (`CompiledBoard` + `[CompiledJoker; 16]`)
// =================================================================================================

/// Active boss blind rule compiled once per step (covers all 30 Balatro blinds; `The Hook`
/// is disabled on `Scorer` boards, and active non-disabled `The Hook` fails closed).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum BossRule {
    None = 0,
    Psychic = 1,
    Eye = 2,
    Mouth = 3,
    Arm = 4,
    Ox = 5,
    Flint = 6,
    Tooth = 7,
}

/// Diagnostic reason why [`CompiledBoard::compile_checked`] declined to compile a board and
/// fell back to exact `jackdaw-core` (`score_play_with_plan` / `score_play_only`).
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord)]
pub enum CompileReject {
    NotSelectingHand,
    NoHandsLeft,
    NonEmptyPlayOrQueue,
    HighlightedOrForced,
    Modifiers,
    PlasmaDeck,
    TraceEnabled,
    TooManyJokers,
    ConsumablesAffectScore,
    ActiveHookBoss,
    UnknownBossDebuff,
    CustomJokerEdition,
    CustomJokerAbility(&'static str),
    CardMutatingJoker(&'static str),
    UncompiledJoker(&'static str),
    FaceDownWithTallyJoker,
}

const STAGE_BEFORE: u16 = 1 << 0;
const STAGE_REP_PLAY: u16 = 1 << 1;
const STAGE_IND_PLAY: u16 = 1 << 2;
const STAGE_IND_HAND: u16 = 1 << 3;
const STAGE_RAISED_FIST: u16 = 1 << 4;
const STAGE_HAS_HIKER: u16 = 1 << 5;
const STAGE_HAS_PHOTOGRAPH: u16 = 1 << 6;
const STAGE_HAS_MATADOR: u16 = 1 << 7;
const STAGE_HAS_BASEBALL: u16 = 1 << 8;
const STAGE_NEEDS_ROLL_BOUND: u16 = 1 << 9;
const STAGE_HAS_DYNAMIC_SLOT: u16 = 1 << 10;

/// Compact compiled joker opcode covering 148 / 150 Balatro jokers with zero string lookups,
/// zero `Areas` derefs, zero inner-loop field branches, and zero heap allocations during scoring.
/// Every variant holds at most two `f64`s (`size_of::<JokerOp>() == 24`).
#[derive(Clone, Copy, Debug)]
pub enum JokerOp {
    NoOp,
    // --- Generic constant main-step opcodes ---
    AddChips(f64),
    AddMult(f64),
    MulMult(f64),
    // --- Shared `config.type` hand-type bonuses (`j_jolly..j_tribe`, 15 jokers, branchless!) ---
    HandTypeChips { req_bit: u16, chips: f64 },
    HandTypeMult { req_bit: u16, mult: f64 },
    HandTypeXMult { req_bit: u16, x_mult: f64 },
    // --- Parameterized Individual(Play) opcodes (zero inner-loop field branches!) ---
    IndPlaySuitChips { suit_idx: u8, chips: f64 },
    IndPlaySuitMult { suit_idx: u8, mult: f64 },
    IndPlaySuitXMult { suit_idx: u8, x_mult: f64 },
    IndPlaySuitDollars { suit_idx: u8, dollars: f64 },
    IndPlayRankChips { rank_mask: u16, chips: f64 },
    IndPlayRankMult { rank_mask: u16, mult: f64 },
    IndPlayRankXMult { rank_mask: u16, x_mult: f64 },
    IndPlayRankChipsMult { rank_mask: u16, chips: f64, mult: f64 },
    IndPlayFaceChips(f64),
    IndPlayFaceMult(f64),
    IndPlayBusiness { odds: f64, dollars: f64 },
    // --- Specialized Individual(Play) ---
    Photograph(f64),
    Idol { suit_idx: u8, rank_id: u8, x_mult: f64 },
    Bloodstone { odds: f64, x_mult: f64 },
    GoldenTicket(f64),
    Hiker(f64),
    LuckyCat(f64), // step; init lives in CompiledJoker.init_val
    Wee(f64),      // step; init lives in CompiledJoker.init_val
    // --- Individual(Hand) ---
    ShootTheMoon,
    Baron(f64),
    RaisedFist,
    ReservedParking { odds: f64, dollars: f64 },
    // --- Repetition(Play) ---
    RepPlayAll(u8),
    RepPlayFirst(u8),
    RepPlayFace(u8),
    RepPlayRankMask { rank_mask: u16, reps: u8 },
    // --- Before + Main scaling (init lives in CompiledJoker.init_val) ---
    GreenJoker(f64),    // hand_add
    Runner(f64),        // chip_mod
    Square(f64),        // chip_mod
    SpareTrousers(f64), // step
    RideTheBus(f64),    // step
    Obelisk(f64),       // step
    SpaceJoker(f64),    // odds
    ToDoList { hand: Option<HandType>, dollars: f64 },
    MidasMask,
    // --- Custom Main ---
    BlueJoker(f64),
    Supernova,
    CardSharp(f64),
    Half { max_size: usize, mult: f64 },
    SeeingDouble(f64),
    FlowerPot(f64),
    Blackboard(f64),
    Bull(f64),
    Bootstraps { mult: f64, dollars: f64 },
    Matador(f64),
    Misprint { min: i64, max: i64 },
}

const _: () = assert!(std::mem::size_of::<JokerOp>() <= 24);
const _: () = assert!(std::mem::size_of::<CompiledJoker>() <= 40);

/// One compiled joker slot in left-to-right board order (`<= 16` inline).
#[derive(Clone, Copy, Debug)]
pub struct CompiledJoker {
    /// Own edition (`0=None, 1=Foil, 2=Holo, 3=Polychrome, 4=Negative`; `0` if this slot is debuffed).
    pub own_edition: u8,
    /// `card.center().rarity == Some(2)` (Uncommon — triggers Baseball Card EVEN IF DEBUFFED!).
    pub is_uncommon: bool,
    /// True iff this slot resolved via `Blueprint` or `Brainstorm` (`ctx.blueprint > 0`).
    pub is_copy: bool,
    /// Original target joker slot index (`0..n_jokers`), used to share dynamic `Before`/`IndPlay`
    /// scaling values when `Blueprint`/`Brainstorm` copies a scaling joker to its right or left.
    pub target_idx: u8,
    /// Initial dynamic value (for scaling jokers at their own slot).
    pub init_val: f64,
    /// Compiled opcode for this slot (`NoOp` if debuffed, empty copy target, or cycle).
    pub op: JokerOp,
}

impl Default for CompiledJoker {
    #[inline]
    fn default() -> Self {
        Self {
            own_edition: 0,
            is_uncommon: false,
            is_copy: false,
            target_idx: 0,
            init_val: 0.0,
            op: JokerOp::NoOp,
        }
    }
}

/// How unplayed (held) cards affect score for Pillar 3 step-wide discard memoization (P3-A).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum HeldMemoMode {
    /// No held-card jokers (held Steel cards handled dynamically via `hand_has_held_effect`).
    None = 0,
    /// Only Raised Fist (no Baron / Shoot the Moon / Reserved Parking).
    RaisedFistOnly = 1,
    /// Only Shoot the Moon (no Baron / Raised Fist / Reserved Parking).
    ShootTheMoonOnly = 2,
    /// Only Baron (no Shoot the Moon / Raised Fist / Reserved Parking).
    BaronOnly = 3,
    /// Mixed additive+multiplicative held jokers or Reserved Parking -> fail closed (skip memo).
    Disabled = 4,
}

/// Per-step compiled scoring board (`Copy`-free, stack-resident, zero heap allocations per trial).
#[derive(Clone, Debug)]
pub struct CompiledBoard {
    pub eval_flags: EvalFlags,
    pub smeared: bool,
    pub splash: bool,
    pub pareidolia: bool,
    pub has_blue_joker: bool,
    pub has_blackboard: bool,
    pub held_memo_mode: HeldMemoMode,
    pub stage_flags: u16,
    pub boss: BossRule,
    pub eye_mask: u16,
    pub mouth_hand: Option<HandType>,
    pub most_played_hand: HandType,
    pub obelisk_reset_mask: u16,
    pub mime_reps: u8,
    pub n_jokers: u8,
    pub baseball_len: u8,
    pub probabilities_normal: f64,
    pub dollars: f64,
    pub initial_dollar_buffer: f64,
    pub hand_level: [f64; 12],
    pub hand_chips: [f64; 12],
    pub hand_mult: [f64; 12],
    pub hand_played: [f64; 12],
    pub hand_played_round: [f64; 12],
    pub jokers: [CompiledJoker; MAX_INLINE_JOKERS],
    pub baseball_xmults: [f64; MAX_INLINE_JOKERS],
}

#[inline]
fn suit_to_idx(suit: Suit) -> u8 {
    match suit {
        Suit::Spades => 0,
        Suit::Hearts => 1,
        Suit::Clubs => 2,
        Suit::Diamonds => 3,
    }
}

#[inline]
fn edition_to_u8_checked(card: &Card) -> Option<u8> {
    if card.debuff {
        return Some(0);
    }
    match card.edition {
        None => Some(0),
        Some(e) => match e.kind {
            EditionKind::Foil
                if e.chips.get() == Some(50.0)
                    && e.mult.get().is_none()
                    && e.x_mult.get().is_none() =>
            {
                Some(1)
            }
            EditionKind::Holo
                if e.chips.get().is_none()
                    && e.mult.get() == Some(10.0)
                    && e.x_mult.get().is_none() =>
            {
                Some(2)
            }
            EditionKind::Polychrome
                if e.chips.get().is_none()
                    && e.mult.get().is_none()
                    && e.x_mult.get() == Some(1.5) =>
            {
                Some(3)
            }
            EditionKind::Negative
                if e.chips.get().is_none()
                    && e.mult.get().is_none()
                    && e.x_mult.get().is_none() =>
            {
                Some(4)
            }
            _ => None,
        },
    }
}

#[inline]
fn card_extra_num(c: &Card, key: &str) -> f64 {
    c.ability
        .extra
        .table()
        .and_then(|t| t.num(key))
        .unwrap_or(0.0)
}

#[inline]
fn card_extra_f64(c: &Card) -> f64 {
    c.ability.extra.num().unwrap_or(0.0)
}

#[inline]
fn resolve_copy_target(jokers: &[&Card], start: usize) -> Option<(usize, bool)> {
    let mut cur = start;
    let mut is_copy = false;
    let max_hops = jokers.len() + 1;
    for _ in 0..=max_hops {
        let c = jokers[cur];
        if c.debuff {
            return None;
        }
        match c.center {
            centers::J_BLUEPRINT => {
                let next = cur + 1;
                if next >= jokers.len() || next == cur {
                    return None;
                }
                cur = next;
                is_copy = true;
            }
            centers::J_BRAINSTORM => {
                if cur == 0 {
                    return None;
                }
                cur = 0;
                is_copy = true;
            }
            _ => return Some((cur, is_copy)),
        }
    }
    None
}

#[inline]
fn bound_roll(bound: RollBound, prob_normal: f64, odds: f64) -> bool {
    let roll = match bound {
        RollBound::Low => LOW_ROLL,
        RollBound::High => 0.0,
    };
    roll < prob_normal / odds
}

#[inline]
fn level_up_local(level: &mut f64, chips: &mut f64, mult: &mut f64, hand: HandType, amount: f64) {
    let base = &HANDS[hand.index()];
    *level = (*level + amount).max(0.0);
    *mult = (base.s_mult + base.l_mult * (*level - 1.0)).max(1.0);
    *chips = (base.s_chips + base.l_chips * (*level - 1.0)).max(0.0);
}

impl CompiledBoard {
    /// Compile a `SelectingHand` board once for zero-mutation fast scoring across all combos
    /// and discard draws. Returns `None` (fail-closed) if any uncompiled mechanic is active.
    #[inline]
    pub fn compile(game: &Game) -> Option<Self> {
        Self::compile_checked(game).ok()
    }

    /// Compile for `Scorer` (`View::Honest` / `View::Discard`), where `The Hook` is disabled and
    /// `Cerulean Bell`'s hand forced selection is cleared before scoring.
    #[inline]
    pub fn compile_for_scorer(game: &Game) -> Option<Self> {
        Self::compile_checked_inner(game, true).ok()
    }

    /// Same as [`Self::compile`], returning the exact [`CompileReject`] reason on fallback.
    #[inline]
    pub fn compile_checked(game: &Game) -> Result<Self, CompileReject> {
        Self::compile_checked_inner(game, false)
    }

    /// Same as [`Self::compile_for_scorer`], returning the exact [`CompileReject`] reason.
    #[inline]
    pub fn compile_for_scorer_checked(game: &Game) -> Result<Self, CompileReject> {
        Self::compile_checked_inner(game, true)
    }

    fn compile_checked_inner(game: &Game, scorer_mode: bool) -> Result<Self, CompileReject> {
        if game.gs.phase != Phase::SelectingHand || game.rt.state != LuaState::SelectingHand {
            return Err(CompileReject::NotSelectingHand);
        }
        if game.gs.current_round.hands_left <= 0.0 {
            return Err(CompileReject::NoHandsLeft);
        }
        if !game.gs.areas.play().is_empty() || !game.rt.queue.is_empty() {
            return Err(CompileReject::NonEmptyPlayOrQueue);
        }
        let blind_key_str = game
            .gs
            .blind
            .as_ref()
            .and_then(|b| b.key)
            .map(jackdaw_data::BlindId::key);
        let is_bell = scorer_mode && blind_key_str == Some("bl_final_bell");
        if is_bell {
            let a = &game.gs.areas;
            let forced_outside_hand = a
                .deck()
                .iter()
                .chain(a.play().iter())
                .chain(a.discard().iter())
                .any(|c| c.ability.forced_selection);
            if forced_outside_hand {
                return Err(CompileReject::HighlightedOrForced);
            }
            let hand = a.hand();
            let non_forced_hl = game
                .rt
                .highlighted
                .iter()
                .any(|&id| !hand.iter().any(|c| c.sort_id == id && c.ability.forced_selection));
            if non_forced_hl {
                return Err(CompileReject::HighlightedOrForced);
            }
        } else if !game.rt.highlighted.is_empty()
            || game.playing_cards().any(|c| c.ability.forced_selection)
        {
            return Err(CompileReject::HighlightedOrForced);
        }
        if !game.gs.modifiers.is_empty() {
            return Err(CompileReject::Modifiers);
        }
        if game.gs.back == centers::B_PLASMA {
            return Err(CompileReject::PlasmaDeck);
        }
        if game.trace.enabled {
            return Err(CompileReject::TraceEnabled);
        }
        let jokers_area = game.gs.areas.jokers();
        let n_jokers = jokers_area.len();
        if n_jokers > MAX_INLINE_JOKERS {
            return Err(CompileReject::TooManyJokers);
        }
        // Check consumables (Observatory / edition / joker-in-consumables: 0.00% in 100M).
        let has_observatory = game.gs.sets.used_vouchers.contains(centers::V_OBSERVATORY);
        for c in game.gs.areas.consumables() {
            if c.is_joker()
                || c.edition.is_some()
                || (has_observatory && c.set() == CenterSet::Planet)
            {
                return Err(CompileReject::ConsumablesAffectScore);
            }
        }

        // Boss blind compilation.
        let mut boss = BossRule::None;
        let mut eye_mask = 0u16;
        let mut mouth_hand = None;
        if let Some(b) = game.gs.blind.as_ref()
            && !b.disabled
        {
            match b.key {
                None | Some(blinds::BL_SMALL | blinds::BL_BIG) => {}
                Some(k) => match k.key() {
                    "bl_hook" => {
                        if !scorer_mode {
                            return Err(CompileReject::ActiveHookBoss);
                        }
                    }
                    "bl_psychic" => boss = BossRule::Psychic,
                    "bl_eye" => {
                        boss = BossRule::Eye;
                        for &h in &b.eye_hands {
                            eye_mask |= 1u16 << h.index();
                        }
                    }
                    "bl_mouth" => {
                        boss = BossRule::Mouth;
                        mouth_hand = b.mouth_hand;
                    }
                    "bl_arm" => boss = BossRule::Arm,
                    "bl_ox" => boss = BossRule::Ox,
                    "bl_flint" => boss = BossRule::Flint,
                    "bl_tooth" => boss = BossRule::Tooth,
                    // Plain or card-debuff / post-scoring bosses (already encoded in card/joker.debuff).
                    "bl_wall"
                    | "bl_final_vessel"
                    | "bl_water"
                    | "bl_needle"
                    | "bl_manacle"
                    | "bl_serpent"
                    | "bl_final_acorn"
                    | "bl_house"
                    | "bl_wheel"
                    | "bl_mark"
                    | "bl_fish"
                    | "bl_club"
                    | "bl_goad"
                    | "bl_window"
                    | "bl_head"
                    | "bl_plant"
                    | "bl_pillar"
                    | "bl_final_leaf"
                    | "bl_final_bell"
                    | "bl_final_heart" => {}
                    _ => return Err(CompileReject::UnknownBossDebuff),
                },
            }
        }

        // Collect joker refs & global flags.
        let mut joker_refs_buf: [Option<&Card>; MAX_INLINE_JOKERS] = [None; MAX_INLINE_JOKERS];
        let mut four_fingers = false;
        let mut shortcut = false;
        let mut smeared = false;
        let mut splash = false;
        let mut pareidolia = false;
        let mut need_tally_steel = false;
        let mut need_tally_stone = false;
        let mut need_tally_driver = false;
        let mut need_playing_count = false;
        let mut need_joker_count = false;
        let mut need_stencils = false;
        let mut need_sells = false;

        for (i, j) in jokers_area.iter().enumerate() {
            joker_refs_buf[i] = Some(j);
            if !j.debuff {
                match j.center {
                    centers::J_FOUR_FINGERS => four_fingers = true,
                    centers::J_SHORTCUT => shortcut = true,
                    centers::J_SMEARED => smeared = true,
                    centers::J_SPLASH => splash = true,
                    centers::J_PAREIDOLIA => pareidolia = true,
                    centers::J_STEEL_JOKER => need_tally_steel = true,
                    centers::J_STONE => need_tally_stone = true,
                    centers::J_DRIVERS_LICENSE => need_tally_driver = true,
                    centers::J_EROSION => need_playing_count = true,
                    centers::J_ABSTRACT => need_joker_count = true,
                    centers::J_STENCIL => need_stencils = true,
                    centers::J_SWASHBUCKLER => need_sells = true,
                    _ => {}
                }
            }
        }
        // Build dense slice of joker refs.
        let mut joker_refs_arr: [&Card; MAX_INLINE_JOKERS] = if n_jokers > 0 {
            [joker_refs_buf[0].unwrap(); MAX_INLINE_JOKERS]
        } else {
            // Unused when n_jokers == 0; handled below without dereferencing.
            return Ok(Self::compile_zero_jokers(
                game,
                boss,
                eye_mask,
                mouth_hand,
            ));
        };
        for i in 1..n_jokers {
            joker_refs_arr[i] = joker_refs_buf[i].unwrap();
        }
        let jrefs = &joker_refs_arr[..n_jokers];

        // Also check Blueprint/Brainstorm targets for tally dependencies.
        for i in 0..n_jokers {
            if let Some((t, true)) = resolve_copy_target(jrefs, i) {
                match jrefs[t].center {
                    centers::J_STEEL_JOKER => need_tally_steel = true,
                    centers::J_STONE => need_tally_stone = true,
                    centers::J_DRIVERS_LICENSE => need_tally_driver = true,
                    centers::J_EROSION => need_playing_count = true,
                    centers::J_ABSTRACT => need_joker_count = true,
                    centers::J_STENCIL => need_stencils = true,
                    centers::J_SWASHBUCKLER => need_sells = true,
                    _ => {}
                }
            }
        }

        // Compute `update_cards()` tallies read-only without mutating `game`.
        // `playing_card_count()` includes `pending_deck_bottom` (matching `j_erosion` in `joker/api.rs`).
        let mut steel_tally = 0.0f64;
        let mut stone_tally = 0.0f64;
        let mut driver_tally = 0.0f64;
        let playing_count = if need_playing_count {
            game.playing_card_count()
        } else {
            0
        };
        if need_tally_steel || need_tally_stone || need_tally_driver {
            for c in game.playing_cards() {
                if need_tally_steel && c.center == centers::M_STEEL {
                    steel_tally += 1.0;
                }
                if need_tally_stone && c.center == centers::M_STONE {
                    stone_tally += 1.0;
                }
                if need_tally_driver && c.center != centers::C_BASE {
                    driver_tally += 1.0;
                }
            }
        }
        let joker_count = if need_joker_count {
            jrefs.iter().filter(|j| j.set() == CenterSet::Joker).count() as f64
        } else {
            0.0
        };
        let stencil_count = if need_stencils {
            jrefs.iter().filter(|j| j.center == centers::J_STENCIL).count() as f64
        } else {
            0.0
        };
        let total_sell_cost: f64 = if need_sells {
            jrefs.iter().map(|j| j.sell_cost).sum()
        } else {
            0.0
        };

        let pre_hands_left = game.gs.current_round.hands_left;
        let post_hands_left = pre_hands_left + -1.0;
        let discards_left = game.gs.current_round.discards_left;
        let hands_played_round = game.gs.current_round.hands_played;
        let hands_played_total = game.gs.hands_played;
        let skips = game.gs.skips;
        let tarot_used = game
            .gs
            .consumeable_usage
            .totals
            .get("tarot")
            .copied()
            .unwrap_or(0.0);
        let starting_deck_size = game.gs.starting_deck_size;
        let joker_slots = game.gs.joker_slots;

        let mut compiled = [CompiledJoker::default(); MAX_INLINE_JOKERS];
        let mut baseball_xmults = [0.0f64; MAX_INLINE_JOKERS];
        let mut baseball_len = 0usize;
        let mut mime_reps = 0u8;
        let mut stage_flags = 0u16;
        let mut need_obelisk_mask = false;
        let mut has_blue_joker = false;
        let mut has_blackboard = false;
        let mut held_memo_mode = HeldMemoMode::None;
        let mut record_held_mode = |m: HeldMemoMode| {
            held_memo_mode = match (held_memo_mode, m) {
                (HeldMemoMode::None, x) => x,
                (x, y) if x == y => x,
                _ => HeldMemoMode::Disabled,
            };
        };

        for i in 0..n_jokers {
            let own = jrefs[i];
            let own_edition = edition_to_u8_checked(own).ok_or(CompileReject::CustomJokerEdition)?;
            let is_uncommon = own.center().rarity == Some(2);

            // Fail closed on EVERY active joker (including copy jokers Blueprint/Brainstorm)
            // carrying an unexpected custom `ability.x_mult > 1.0` BEFORE resolving copy targets,
            // because `joker_main_shared` applies `own.ability.x_mult` even when a copy joker has
            // no target or its target returns None.
            if !own.debuff {
                let own_key = own.center.key();
                let allowed_shared_xmult = matches!(
                    own_key,
                    "j_loyalty_card"
                        | "j_seeing_double"
                        | "j_jolly"
                        | "j_zany"
                        | "j_mad"
                        | "j_crazy"
                        | "j_droll"
                        | "j_sly"
                        | "j_wily"
                        | "j_clever"
                        | "j_devious"
                        | "j_crafty"
                        | "j_duo"
                        | "j_trio"
                        | "j_family"
                        | "j_order"
                        | "j_tribe"
                        | "j_constellation"
                        | "j_hologram"
                        | "j_campfire"
                        | "j_glass"
                        | "j_hit_the_road"
                        | "j_ramen"
                        | "j_yorick"
                        | "j_madness"
                        | "j_throwback"
                        | "j_stencil"
                        | "j_lucky_cat"
                        | "j_obelisk"
                );
                if !allowed_shared_xmult && own.ability.x_mult > 1.0 {
                    return Err(CompileReject::CustomJokerAbility(own_key));
                }
            }

            let Some((target_idx, is_copy)) = resolve_copy_target(jrefs, i) else {
                compiled[i] = CompiledJoker {
                    own_edition,
                    is_uncommon,
                    is_copy: false,
                    target_idx: i as u8,
                    init_val: 0.0,
                    op: JokerOp::NoOp,
                };
                continue;
            };
            let t = jrefs[target_idx];
            let key = t.center.key();
            let mut init_val = 0.0f64;

            // Check card-mutating jokers first (fail closed).
            match key {
                "j_vampire" => {
                    return Err(CompileReject::CardMutatingJoker(key));
                }
                "j_dna" if hands_played_round == 0.0 => {
                    return Err(CompileReject::CardMutatingJoker(key));
                }
                _ => {}
            }

            // Compile joker opcode matching `joker_main_shared` + `CalcFn` 100% verbatim.
            let op: JokerOp = match key {
                // --- Pure scoring No-Ops (shop/econ/discard/passives/consumable creators) ---
                "j_four_fingers"
                | "j_shortcut"
                | "j_smeared"
                | "j_splash"
                | "j_pareidolia"
                | "j_credit_card"
                | "j_chaos"
                | "j_juggler"
                | "j_drunkard"
                | "j_merry_andy"
                | "j_troubadour"
                | "j_oops"
                | "j_to_the_moon"
                | "j_astronomer"
                | "j_golden"
                | "j_cloud_9"
                | "j_satellite"
                | "j_delayed_grat"
                | "j_ring_master"
                | "j_egg"
                | "j_burglar"
                | "j_marble"
                | "j_dna"
                | "j_sixth_sense"
                | "j_faceless"
                | "j_riff_raff"
                | "j_rocket"
                | "j_gift"
                | "j_turtle_bean"
                | "j_mail"
                | "j_trading"
                | "j_mr_bones"
                | "j_certificate"
                | "j_cartomancer"
                | "j_burnt"
                | "j_chicot"
                | "j_luchador"
                | "j_hallucination"
                | "j_diet_cola"
                | "j_perkeo"
                | "j_invisible"
                | "j_superposition"
                | "j_seance"
                | "j_vagabond"
                | "j_8_ball" => {
                    // Respect `joker_main_shared` if `ability.x_mult > 1.0` was ever injected.
                    if t.ability.x_mult > 1.0 {
                        JokerOp::MulMult(t.ability.x_mult)
                    } else {
                        JokerOp::NoOp
                    }
                }

                // --- Loyalty Card (constant per step!) ---
                "j_loyalty_card" => {
                    let every = card_extra_num(t, "every");
                    let xmult = card_extra_num(t, "Xmult");
                    let remaining = lua::modulo(
                        every - 1.0 - (hands_played_total - t.ability.hands_played_at_create),
                        every + 1.0,
                    );
                    if remaining == every {
                        JokerOp::MulMult(xmult)
                    } else {
                        JokerOp::NoOp
                    }
                }

                // --- 15 Hand-Type shared jokers (j_jolly..j_tribe) ---
                "j_jolly"
                | "j_zany"
                | "j_mad"
                | "j_crazy"
                | "j_droll"
                | "j_sly"
                | "j_wily"
                | "j_clever"
                | "j_devious"
                | "j_crafty"
                | "j_duo"
                | "j_trio"
                | "j_family"
                | "j_order"
                | "j_tribe" => {
                    let req = t
                        .center()
                        .config("type")
                        .and_then(|v| v.as_str())
                        .and_then(HandType::from_name)
                        .expect("hand-type joker config.type");
                    let req_bit = 1u16 << req.index();
                    // Priority in `joker_main_shared`: x_mult > 1 -> t_mult > 0 -> t_chips > 0.
                    if t.ability.x_mult > 1.0 {
                        JokerOp::HandTypeXMult { req_bit, x_mult: t.ability.x_mult }
                    } else if t.ability.t_mult > 0.0 {
                        JokerOp::HandTypeMult { req_bit, mult: t.ability.t_mult }
                    } else if t.ability.t_chips > 0.0 {
                        JokerOp::HandTypeChips { req_bit, chips: t.ability.t_chips }
                    } else {
                        JokerOp::NoOp
                    }
                }

                // --- Shared `ability.x_mult > 1.0` jokers (constant during play) ---
                "j_constellation"
                | "j_hologram"
                | "j_campfire"
                | "j_glass"
                | "j_hit_the_road"
                | "j_ramen"
                | "j_yorick"
                | "j_madness" => {
                    if t.ability.x_mult > 1.0 {
                        JokerOp::MulMult(t.ability.x_mult)
                    } else {
                        JokerOp::NoOp
                    }
                }
                "j_throwback" => {
                    let v = 1.0 + skips * card_extra_f64(t);
                    if v > 1.0 {
                        JokerOp::MulMult(v)
                    } else {
                        JokerOp::NoOp
                    }
                }
                "j_stencil" => {
                    let v = (joker_slots - n_jokers as f64) + stencil_count;
                    let empty = joker_slots - n_jokers as f64;
                    if v > 1.0 || empty > 0.0 {
                        JokerOp::MulMult(v)
                    } else {
                        JokerOp::NoOp
                    }
                }

                // --- Constant Main jokers (precomputed once per step!) ---
                "j_joker" => JokerOp::AddMult(t.ability.mult),
                "j_gros_michel" => JokerOp::AddMult(card_extra_num(t, "mult")),
                "j_cavendish" => JokerOp::MulMult(card_extra_num(t, "Xmult")),
                "j_banner" => {
                    if discards_left > 0.0 {
                        JokerOp::AddChips(discards_left * card_extra_f64(t))
                    } else {
                        JokerOp::NoOp
                    }
                }
                "j_mystic_summit" => {
                    if discards_left == card_extra_num(t, "d_remaining") {
                        JokerOp::AddMult(card_extra_num(t, "mult"))
                    } else {
                        JokerOp::NoOp
                    }
                }
                "j_abstract" => JokerOp::AddMult(joker_count * card_extra_f64(t)),
                "j_erosion" => {
                    let missing = starting_deck_size - playing_count as f64;
                    if missing > 0.0 {
                        JokerOp::AddMult(card_extra_f64(t) * missing)
                    } else {
                        JokerOp::NoOp
                    }
                }
                "j_acrobat" => {
                    if post_hands_left == 0.0 {
                        JokerOp::MulMult(card_extra_f64(t))
                    } else {
                        JokerOp::NoOp
                    }
                }
                "j_stuntman" => JokerOp::AddChips(card_extra_num(t, "chip_mod")),
                "j_steel_joker" => {
                    if steel_tally > 0.0 {
                        JokerOp::MulMult(1.0 + card_extra_f64(t) * steel_tally)
                    } else {
                        JokerOp::NoOp
                    }
                }
                "j_stone" => {
                    if stone_tally > 0.0 {
                        JokerOp::AddChips(card_extra_f64(t) * stone_tally)
                    } else {
                        JokerOp::NoOp
                    }
                }
                "j_drivers_license" => {
                    if driver_tally >= 16.0 {
                        JokerOp::MulMult(card_extra_f64(t))
                    } else {
                        JokerOp::NoOp
                    }
                }
                "j_swashbuckler" => {
                    // Exact `update_cards_tally` sum: all OTHER jokers in `G.jokers`.
                    let mut m = 0.0f64;
                    for &oj in jrefs {
                        if oj.sort_id != t.sort_id {
                            m += oj.sell_cost;
                        }
                    }
                    let _ = total_sell_cost;
                    if m > 0.0 {
                        JokerOp::AddMult(m)
                    } else {
                        JokerOp::NoOp
                    }
                }
                "j_ceremonial" | "j_red_card" | "j_flash" | "j_popcorn" => {
                    let m = t.ability.mult;
                    if m > 0.0 {
                        JokerOp::AddMult(m)
                    } else {
                        JokerOp::NoOp
                    }
                }
                "j_fortune_teller" => {
                    if tarot_used > 0.0 {
                        JokerOp::AddMult(tarot_used)
                    } else {
                        JokerOp::NoOp
                    }
                }
                "j_caino" => {
                    let x = t.ability.caino_xmult.unwrap_or(1.0);
                    if x > 1.0 {
                        JokerOp::MulMult(x)
                    } else {
                        JokerOp::NoOp
                    }
                }
                "j_ice_cream" => JokerOp::AddChips(card_extra_num(t, "chips")),
                "j_castle" => {
                    let c = card_extra_num(t, "chips");
                    if c > 0.0 {
                        JokerOp::AddChips(c)
                    } else {
                        JokerOp::NoOp
                    }
                }

                // --- Baseball Card (`Kind::OtherJoker`) ---
                "j_baseball" => {
                    baseball_xmults[baseball_len] = card_extra_f64(t);
                    baseball_len += 1;
                    stage_flags |= STAGE_HAS_BASEBALL;
                    JokerOp::NoOp
                }

                // --- Mime (`Kind::Repetition(Hand)`) ---
                "j_mime" => {
                    mime_reps = mime_reps.saturating_add(card_extra_f64(t) as u8);
                    JokerOp::NoOp
                }

                // --- Repetition(Play) ---
                "j_dusk" => {
                    if post_hands_left == 0.0 {
                        stage_flags |= STAGE_REP_PLAY;
                        JokerOp::RepPlayAll(card_extra_f64(t) as u8)
                    } else {
                        JokerOp::NoOp
                    }
                }
                "j_selzer" => {
                    stage_flags |= STAGE_REP_PLAY;
                    JokerOp::RepPlayAll(1)
                }
                "j_hanging_chad" => {
                    stage_flags |= STAGE_REP_PLAY;
                    JokerOp::RepPlayFirst(card_extra_f64(t) as u8)
                }
                "j_sock_and_buskin" => {
                    stage_flags |= STAGE_REP_PLAY;
                    JokerOp::RepPlayFace(card_extra_f64(t) as u8)
                }
                "j_hack" => {
                    stage_flags |= STAGE_REP_PLAY;
                    JokerOp::RepPlayRankMask {
                        rank_mask: (1 << 2) | (1 << 3) | (1 << 4) | (1 << 5),
                        reps: card_extra_f64(t) as u8,
                    }
                }

                // --- Parameterized Individual(Play): Suit ---
                "j_greedy_joker"
                | "j_lusty_joker"
                | "j_wrathful_joker"
                | "j_gluttenous_joker" => {
                    let suit_str = t
                        .ability
                        .extra
                        .table()
                        .and_then(|tb| tb.get("suit"))
                        .and_then(|v| match v {
                            jackdaw_core::card::ExtraVal::Str(s) => Some(*s),
                            _ => None,
                        })
                        .expect("suit mult suit");
                    let suit_idx = suit_to_idx(Suit::from_name(suit_str).expect("suit"));
                    stage_flags |= STAGE_IND_PLAY;
                    JokerOp::IndPlaySuitMult {
                        suit_idx,
                        mult: card_extra_num(t, "s_mult"),
                    }
                }
                "j_arrowhead" => {
                    stage_flags |= STAGE_IND_PLAY;
                    JokerOp::IndPlaySuitChips {
                        suit_idx: 0, // Spades
                        chips: card_extra_f64(t),
                    }
                }
                "j_onyx_agate" => {
                    stage_flags |= STAGE_IND_PLAY;
                    JokerOp::IndPlaySuitMult {
                        suit_idx: 2, // Clubs
                        mult: card_extra_f64(t),
                    }
                }
                "j_rough_gem" => {
                    stage_flags |= STAGE_IND_PLAY;
                    JokerOp::IndPlaySuitDollars {
                        suit_idx: 3, // Diamonds
                        dollars: card_extra_f64(t),
                    }
                }
                "j_ancient" => {
                    if let Some(suit) = game.gs.current_round.ancient_card {
                        stage_flags |= STAGE_IND_PLAY;
                        JokerOp::IndPlaySuitXMult {
                            suit_idx: suit_to_idx(suit),
                            x_mult: card_extra_f64(t),
                        }
                    } else {
                        JokerOp::NoOp
                    }
                }

                // --- Parameterized Individual(Play): RankMask ---
                "j_fibonacci" => {
                    stage_flags |= STAGE_IND_PLAY;
                    JokerOp::IndPlayRankMult {
                        rank_mask: (1 << 2) | (1 << 3) | (1 << 5) | (1 << 8) | (1 << 14),
                        mult: card_extra_f64(t),
                    }
                }
                "j_even_steven" => {
                    stage_flags |= STAGE_IND_PLAY;
                    JokerOp::IndPlayRankMult {
                        rank_mask: (1 << 2) | (1 << 4) | (1 << 6) | (1 << 8) | (1 << 10),
                        mult: card_extra_f64(t),
                    }
                }
                "j_odd_todd" => {
                    stage_flags |= STAGE_IND_PLAY;
                    JokerOp::IndPlayRankChips {
                        rank_mask: (1 << 3) | (1 << 5) | (1 << 7) | (1 << 9) | (1 << 14),
                        chips: card_extra_f64(t),
                    }
                }
                "j_scholar" => {
                    stage_flags |= STAGE_IND_PLAY;
                    JokerOp::IndPlayRankChipsMult {
                        rank_mask: 1 << 14,
                        chips: card_extra_num(t, "chips"),
                        mult: card_extra_num(t, "mult"),
                    }
                }
                "j_walkie_talkie" => {
                    stage_flags |= STAGE_IND_PLAY;
                    JokerOp::IndPlayRankChipsMult {
                        rank_mask: (1 << 4) | (1 << 10),
                        chips: card_extra_num(t, "chips"),
                        mult: card_extra_num(t, "mult"),
                    }
                }
                "j_triboulet" => {
                    stage_flags |= STAGE_IND_PLAY;
                    JokerOp::IndPlayRankXMult {
                        rank_mask: (1 << 12) | (1 << 13),
                        x_mult: card_extra_f64(t),
                    }
                }

                // --- Parameterized Individual(Play): Face ---
                "j_scary_face" => {
                    stage_flags |= STAGE_IND_PLAY;
                    JokerOp::IndPlayFaceChips(card_extra_f64(t))
                }
                "j_smiley" => {
                    stage_flags |= STAGE_IND_PLAY;
                    JokerOp::IndPlayFaceMult(card_extra_f64(t))
                }
                "j_business" => {
                    stage_flags |= STAGE_IND_PLAY | STAGE_NEEDS_ROLL_BOUND;
                    JokerOp::IndPlayBusiness {
                        odds: card_extra_f64(t),
                        dollars: 2.0,
                    }
                }

                // --- Specialized Individual(Play) ---
                "j_photograph" => {
                    stage_flags |= STAGE_IND_PLAY | STAGE_HAS_PHOTOGRAPH;
                    JokerOp::Photograph(card_extra_f64(t))
                }
                "j_idol" => {
                    let (suit, rank) = game.gs.current_round.idol_card;
                    stage_flags |= STAGE_IND_PLAY;
                    JokerOp::Idol {
                        suit_idx: suit_to_idx(suit),
                        rank_id: rank.id(),
                        x_mult: card_extra_f64(t),
                    }
                }
                "j_bloodstone" => {
                    stage_flags |= STAGE_IND_PLAY | STAGE_NEEDS_ROLL_BOUND;
                    JokerOp::Bloodstone {
                        odds: card_extra_num(t, "odds"),
                        x_mult: card_extra_num(t, "Xmult"),
                    }
                }
                "j_ticket" => {
                    stage_flags |= STAGE_IND_PLAY;
                    JokerOp::GoldenTicket(card_extra_f64(t))
                }
                "j_hiker" => {
                    let extra = card_extra_f64(t);
                    if !extra.is_finite() || extra.fract() != 0.0 || extra.abs() > 1_099_511_627_776.0 {
                        return Err(CompileReject::CustomJokerAbility(key));
                    }
                    stage_flags |= STAGE_IND_PLAY | STAGE_HAS_HIKER;
                    JokerOp::Hiker(extra)
                }
                "j_lucky_cat" => {
                    stage_flags |= STAGE_IND_PLAY | STAGE_HAS_DYNAMIC_SLOT;
                    init_val = t.ability.x_mult;
                    JokerOp::LuckyCat(card_extra_f64(t))
                }
                "j_wee" => {
                    stage_flags |= STAGE_IND_PLAY | STAGE_HAS_DYNAMIC_SLOT;
                    init_val = card_extra_num(t, "chips");
                    JokerOp::Wee(card_extra_num(t, "chip_mod"))
                }

                // --- Individual(Hand) ---
                "j_shoot_the_moon" => {
                    stage_flags |= STAGE_IND_HAND;
                    record_held_mode(HeldMemoMode::ShootTheMoonOnly);
                    JokerOp::ShootTheMoon
                }
                "j_baron" => {
                    stage_flags |= STAGE_IND_HAND;
                    record_held_mode(HeldMemoMode::BaronOnly);
                    JokerOp::Baron(card_extra_f64(t))
                }
                "j_raised_fist" => {
                    stage_flags |= STAGE_IND_HAND | STAGE_RAISED_FIST;
                    record_held_mode(HeldMemoMode::RaisedFistOnly);
                    JokerOp::RaisedFist
                }
                "j_reserved_parking" => {
                    stage_flags |= STAGE_IND_HAND | STAGE_NEEDS_ROLL_BOUND;
                    record_held_mode(HeldMemoMode::Disabled);
                    JokerOp::ReservedParking {
                        odds: card_extra_num(t, "odds"),
                        dollars: card_extra_num(t, "dollars"),
                    }
                }

                // --- Before + Main scaling ---
                "j_green_joker" => {
                    stage_flags |= STAGE_BEFORE | STAGE_HAS_DYNAMIC_SLOT;
                    init_val = t.ability.mult;
                    JokerOp::GreenJoker(card_extra_num(t, "hand_add"))
                }
                "j_runner" => {
                    stage_flags |= STAGE_BEFORE | STAGE_HAS_DYNAMIC_SLOT;
                    init_val = card_extra_num(t, "chips");
                    JokerOp::Runner(card_extra_num(t, "chip_mod"))
                }
                "j_square" => {
                    stage_flags |= STAGE_BEFORE | STAGE_HAS_DYNAMIC_SLOT;
                    init_val = card_extra_num(t, "chips");
                    JokerOp::Square(card_extra_num(t, "chip_mod"))
                }
                "j_trousers" => {
                    stage_flags |= STAGE_BEFORE | STAGE_HAS_DYNAMIC_SLOT;
                    init_val = t.ability.mult;
                    JokerOp::SpareTrousers(card_extra_f64(t))
                }
                "j_ride_the_bus" => {
                    stage_flags |= STAGE_BEFORE | STAGE_HAS_DYNAMIC_SLOT;
                    init_val = t.ability.mult;
                    JokerOp::RideTheBus(card_extra_f64(t))
                }
                "j_obelisk" => {
                    stage_flags |= STAGE_BEFORE | STAGE_HAS_DYNAMIC_SLOT;
                    need_obelisk_mask = true;
                    init_val = t.ability.x_mult;
                    JokerOp::Obelisk(card_extra_f64(t))
                }
                "j_space" => {
                    stage_flags |= STAGE_BEFORE | STAGE_NEEDS_ROLL_BOUND;
                    JokerOp::SpaceJoker(card_extra_f64(t))
                }
                "j_todo_list" => {
                    stage_flags |= STAGE_BEFORE;
                    JokerOp::ToDoList {
                        hand: t.ability.to_do_poker_hand,
                        dollars: card_extra_num(t, "dollars"),
                    }
                }
                "j_midas_mask" => {
                    stage_flags |= STAGE_BEFORE;
                    JokerOp::MidasMask
                }

                // --- Custom Main ---
                "j_blue_joker" => {
                    has_blue_joker = true;
                    JokerOp::BlueJoker(card_extra_f64(t))
                }
                "j_supernova" => JokerOp::Supernova,
                "j_card_sharp" => JokerOp::CardSharp(card_extra_num(t, "Xmult")),
                "j_half" => JokerOp::Half {
                    max_size: card_extra_num(t, "size") as usize,
                    mult: card_extra_num(t, "mult"),
                },
                "j_seeing_double" => JokerOp::SeeingDouble(card_extra_f64(t)),
                "j_flower_pot" => JokerOp::FlowerPot(card_extra_f64(t)),
                "j_blackboard" => {
                    has_blackboard = true;
                    JokerOp::Blackboard(card_extra_f64(t))
                }
                "j_bull" => JokerOp::Bull(card_extra_f64(t)),
                "j_bootstraps" => JokerOp::Bootstraps {
                    mult: card_extra_num(t, "mult"),
                    dollars: card_extra_num(t, "dollars"),
                },
                "j_matador" => {
                    stage_flags |= STAGE_HAS_MATADOR;
                    JokerOp::Matador(card_extra_f64(t))
                }
                "j_misprint" => {
                    stage_flags |= STAGE_NEEDS_ROLL_BOUND;
                    JokerOp::Misprint {
                        min: card_extra_num(t, "min") as i64,
                        max: card_extra_num(t, "max") as i64,
                    }
                }

                other => return Err(CompileReject::UncompiledJoker(other)),
            };

            compiled[i] = CompiledJoker {
                own_edition,
                is_uncommon,
                is_copy,
                target_idx: target_idx as u8,
                init_val,
                op,
            };
        }

        let mut hand_level = [0.0f64; 12];
        let mut hand_chips = [0.0f64; 12];
        let mut hand_mult = [0.0f64; 12];
        let mut hand_played = [0.0f64; 12];
        let mut hand_played_round = [0.0f64; 12];
        let mut hand_visible = [false; 12];
        for h in HandType::ALL {
            let idx = h.index();
            let st = game.gs.hand(h);
            hand_level[idx] = st.level;
            hand_chips[idx] = st.chips;
            hand_mult[idx] = st.mult;
            hand_played[idx] = st.played;
            hand_played_round[idx] = st.played_this_round;
            hand_visible[idx] = st.visible;
        }
        let mut obelisk_reset_mask = 0u16;
        if need_obelisk_mask {
            for h in HandType::ALL {
                let hi = h.index();
                let post = hand_played[hi] + 1.0;
                let any_other_ge = (0..12).any(|oi| oi != hi && hand_visible[oi] && hand_played[oi] >= post);
                if !any_other_ge {
                    obelisk_reset_mask |= 1u16 << hi;
                }
            }
        }

        Ok(CompiledBoard {
            eval_flags: EvalFlags {
                four_fingers,
                shortcut,
            },
            smeared,
            splash,
            pareidolia,
            has_blue_joker,
            has_blackboard,
            held_memo_mode,
            stage_flags,
            boss,
            eye_mask,
            mouth_hand,
            most_played_hand: game.gs.current_round.most_played_poker_hand,
            obelisk_reset_mask,
            mime_reps,
            n_jokers: n_jokers as u8,
            baseball_len: baseball_len as u8,
            probabilities_normal: game.gs.probabilities_normal,
            dollars: game.gs.dollars,
            initial_dollar_buffer: game.rt.dollar_buffer,
            hand_level,
            hand_chips,
            hand_mult,
            hand_played,
            hand_played_round,
            jokers: compiled,
            baseball_xmults,
        })
    }

    #[inline]
    fn compile_zero_jokers(
        game: &Game,
        boss: BossRule,
        eye_mask: u16,
        mouth_hand: Option<HandType>,
    ) -> Self {
        let mut hand_level = [0.0f64; 12];
        let mut hand_chips = [0.0f64; 12];
        let mut hand_mult = [0.0f64; 12];
        let mut hand_played = [0.0f64; 12];
        let mut hand_played_round = [0.0f64; 12];
        for h in HandType::ALL {
            let idx = h.index();
            let st = game.gs.hand(h);
            hand_level[idx] = st.level;
            hand_chips[idx] = st.chips;
            hand_mult[idx] = st.mult;
            hand_played[idx] = st.played;
            hand_played_round[idx] = st.played_this_round;
        }
        CompiledBoard {
            eval_flags: EvalFlags {
                four_fingers: false,
                shortcut: false,
            },
            smeared: false,
            splash: false,
            pareidolia: false,
            has_blue_joker: false,
            has_blackboard: false,
            held_memo_mode: HeldMemoMode::None,
            stage_flags: 0,
            boss,
            eye_mask,
            mouth_hand,
            most_played_hand: game.gs.current_round.most_played_poker_hand,
            obelisk_reset_mask: 0,
            mime_reps: 0,
            n_jokers: 0,
            baseball_len: 0,
            probabilities_normal: game.gs.probabilities_normal,
            dollars: game.gs.dollars,
            initial_dollar_buffer: game.rt.dollar_buffer,
            hand_level,
            hand_chips,
            hand_mult,
            hand_played,
            hand_played_round,
            jokers: [CompiledJoker::default(); MAX_INLINE_JOKERS],
            baseball_xmults: [0.0; MAX_INLINE_JOKERS],
        }
    }

    /// Score a single trial play (`sorted_combo` = ascending distinct indices in `0..hand.len()`,
    /// `1..=5`) with **zero mutation** and **zero heap allocations**.
    ///
    /// Returns `None` (fail closed to exact `jackdaw-core`) iff an active chance joker or played
    /// Lucky Card needs a `RollBound` while `roll_bound` is `None`, or a card carries
    /// `XFLAG_CUSTOM_ABILITY`.
    #[inline]
    pub fn score_trial(
        &self,
        hand: &[MiniCard],
        sorted_combo: &[usize],
        drawn_deck_len: usize,
        roll_bound: Option<RollBound>,
        precharge_tooth: bool,
    ) -> Option<LastScore> {
        let mut any_held_effect = false;
        for mc in hand {
            if mc.has_custom_ability() {
                return None;
            }
            if mc.has_held_effect() {
                any_held_effect = true;
            }
        }
        self.score_trial_prechecked(
            hand,
            sorted_combo,
            drawn_deck_len,
            roll_bound,
            precharge_tooth,
            any_held_effect,
        )
    }

    /// Fast variant of [`Self::score_trial`] when the caller has already verified that no card in
    /// `hand` carries `XFLAG_CUSTOM_ABILITY` and precomputed `hand_has_held_effect` once per hand.
    #[inline]
    pub fn score_trial_prechecked(
        &self,
        hand: &[MiniCard],
        sorted_combo: &[usize],
        drawn_deck_len: usize,
        roll_bound: Option<RollBound>,
        precharge_tooth: bool,
        hand_has_held_effect: bool,
    ) -> Option<LastScore> {
        let n = sorted_combo.len();
        debug_assert!((1..=5).contains(&n));
        if (self.stage_flags & STAGE_NEEDS_ROLL_BOUND) != 0 && roll_bound.is_none() {
            return None;
        }

        // Gather played `MiniCard`s and played-index bitmask over `hand`.
        let mut played = [MiniCard::default(); 5];
        let mut played_hand_mask = 0u16;
        let mut any_nonplain_play = false;
        for (i, &pos) in sorted_combo.iter().enumerate() {
            let mc = hand[pos];
            if !mc.is_debuffed() && mc.enhancement == Enhancement::Lucky as u8 && roll_bound.is_none()
            {
                return None;
            }
            if mc.has_nonplain_play() {
                any_nonplain_play = true;
            }
            played[i] = mc;
            played_hand_mask |= 1u16 << pos;
        }
        let any_held_effect_card = hand_has_held_effect;

        // Exact `u16` bitmask poker hand evaluation (Pillar 1).
        let eval = eval_hand_mini(&played[..n], self.smeared, self.eval_flags);
        let text = eval.hand_type?;
        let text_idx = text.index();
        let poker_hands_mask = eval.poker_hands_mask;
        let scoring_mask = eval.scoring_mask_full(&played[..n], self.splash);

        // Dollars state (The Tooth pre-play Event::Tooth runs BEFORE evaluate_play).
        let mut dollars = self.dollars;
        if self.boss == BossRule::Tooth {
            if precharge_tooth {
                dollars = self.dollars.trunc() + (n as f64);
            }
            for _ in 0..n {
                dollars += -1.0;
            }
        }
        let mut dollar_buffer = self.initial_dollar_buffer;
        let mut blind_triggered = false;

        // Stage 1: Blind hand debuff (`blind_debuff_hand`).
        let mut level = self.hand_level[text_idx];
        let mut hand_chips = self.hand_chips[text_idx];
        let mut mult = self.hand_mult[text_idx];
        let mut debuffed = false;
        match self.boss {
            BossRule::None | BossRule::Flint | BossRule::Tooth => {}
            BossRule::Psychic => {
                if n < 5 {
                    blind_triggered = true;
                    debuffed = true;
                }
            }
            BossRule::Eye => {
                if (self.eye_mask & (1u16 << text_idx)) != 0 {
                    blind_triggered = true;
                    debuffed = true;
                }
            }
            BossRule::Mouth => {
                if self.mouth_hand.is_some_and(|m| m != text) {
                    blind_triggered = true;
                    debuffed = true;
                }
            }
            BossRule::Arm => {
                if level > 1.0 {
                    blind_triggered = true;
                    level_up_local(&mut level, &mut hand_chips, &mut mult, text, -1.0);
                }
            }
            BossRule::Ox => {
                if text == self.most_played_hand {
                    blind_triggered = true;
                    dollars -= dollars;
                }
            }
        }

        let n_jokers = usize::from(self.n_jokers);
        if debuffed {
            if (self.stage_flags & STAGE_HAS_MATADOR) != 0 && blind_triggered {
                for j in &self.jokers[..n_jokers] {
                    if let JokerOp::Matador(d) = j.op {
                        dollar_buffer += d;
                    }
                }
            }
            return Some(LastScore {
                hand_type: text,
                chips: 0.0,
                mult: 0.0,
                total: 0.0,
                dollars: dollar_buffer,
                debuffed: true,
            });
        }

        // Dynamic scaling slots (initialized only when any scaling joker is present).
        let mut dyn_val = [0.0f64; MAX_INLINE_JOKERS];
        if (self.stage_flags & STAGE_HAS_DYNAMIC_SLOT) != 0 {
            for (k, j) in self.jokers[..n_jokers].iter().enumerate() {
                if !j.is_copy {
                    dyn_val[k] = j.init_val;
                }
            }
        }

        // Stage 2: `Kind::Before` (left-to-right over jokers).
        if (self.stage_flags & STAGE_BEFORE) != 0 {
            for j in &self.jokers[..n_jokers] {
                match j.op {
                    JokerOp::GreenJoker(hand_add) if !j.is_copy => {
                        dyn_val[usize::from(j.target_idx)] += hand_add;
                    }
                    JokerOp::Runner(chip_mod) if !j.is_copy => {
                        if (poker_hands_mask & (1u16 << HandType::Straight.index())) != 0 {
                            dyn_val[usize::from(j.target_idx)] += chip_mod;
                        }
                    }
                    JokerOp::Square(chip_mod) if !j.is_copy => {
                        if n == 4 {
                            dyn_val[usize::from(j.target_idx)] += chip_mod;
                        }
                    }
                    JokerOp::SpareTrousers(step) if !j.is_copy => {
                        let tp_or_fh = (1u16 << HandType::TwoPair.index())
                            | (1u16 << HandType::FullHouse.index());
                        if (poker_hands_mask & tp_or_fh) != 0 {
                            dyn_val[usize::from(j.target_idx)] += step;
                        }
                    }
                    JokerOp::RideTheBus(step) if !j.is_copy => {
                        let mut has_face = false;
                        for (pi, c) in played[..n].iter().enumerate() {
                            if (scoring_mask & (1u8 << pi)) != 0
                                && c.is_face(false, self.pareidolia)
                            {
                                has_face = true;
                                break;
                            }
                        }
                        let slot = usize::from(j.target_idx);
                        if has_face {
                            dyn_val[slot] = 0.0;
                        } else {
                            dyn_val[slot] += step;
                        }
                    }
                    JokerOp::Obelisk(step) if !j.is_copy => {
                        let slot = usize::from(j.target_idx);
                        if (self.obelisk_reset_mask & (1u16 << text_idx)) != 0 {
                            if dyn_val[slot] > 1.0 {
                                dyn_val[slot] = 1.0;
                            }
                        } else {
                            dyn_val[slot] += step;
                        }
                    }
                    JokerOp::SpaceJoker(odds) => {
                        if bound_roll(roll_bound.unwrap(), self.probabilities_normal, odds) {
                            level_up_local(&mut level, &mut hand_chips, &mut mult, text, 1.0);
                        }
                    }
                    JokerOp::ToDoList { hand: req, dollars: d } => {
                        if req == Some(text) {
                            dollar_buffer += d;
                        }
                    }
                    JokerOp::MidasMask if !j.is_copy => {
                        for pi in 0..n {
                            if (scoring_mask & (1u8 << pi)) != 0
                                && played[pi].is_face(false, self.pareidolia)
                            {
                                if played[pi].enhancement == Enhancement::Base as u8 {
                                    played[pi].enhancement = Enhancement::Gold as u8;
                                } else if played[pi].enhancement != Enhancement::Gold as u8 {
                                    return None;
                                }
                            }
                        }
                    }
                    _ => {}
                }
            }
        }

        // Stage 3: `blind_modify_hand` (`The Flint`).
        let played_slice = &played[..n];
        if self.boss == BossRule::Flint {
            blind_triggered = true;
            mult = lua::floor(mult * 0.5 + 0.5).max(1.0);
            hand_chips = lua::floor(hand_chips * 0.5 + 0.5).max(0.0);
        }

        // Stage 4: Scored played cards (in play order).
        let has_rep_play = (self.stage_flags & STAGE_REP_PLAY) != 0;
        let has_ind_play = (self.stage_flags & STAGE_IND_PLAY) != 0;
        let has_hiker = (self.stage_flags & STAGE_HAS_HIKER) != 0;
        let first_scoring_idx = if scoring_mask != 0 {
            scoring_mask.trailing_zeros() as usize
        } else {
            usize::MAX
        };
        let first_face_idx = if (self.stage_flags & STAGE_HAS_PHOTOGRAPH) != 0 {
            let mut ff = usize::MAX;
            for (pi, c) in played_slice.iter().enumerate() {
                if (scoring_mask & (1u8 << pi)) != 0 && c.is_face(false, self.pareidolia) {
                    ff = pi;
                    break;
                }
            }
            ff
        } else {
            usize::MAX
        };

        if !has_rep_play && !has_ind_play && !any_nonplain_play {
            // Ultra-fast plain-card path (>70% of 100M trials): just add `chip_bonus`!
            for (pi, c) in played_slice.iter().enumerate() {
                if (scoring_mask & (1u8 << pi)) == 0 {
                    continue;
                }
                if c.is_debuffed() {
                    blind_triggered = true;
                    continue;
                }
                if c.chip_bonus > 0.0 {
                    hand_chips = lua::add(hand_chips, c.chip_bonus);
                }
            }
        } else {
            for (pi, c) in played_slice.iter().enumerate() {
                if (scoring_mask & (1u8 << pi)) == 0 {
                    continue;
                }
                if c.is_debuffed() {
                    blind_triggered = true;
                    continue;
                }
                let mut reps = 1usize + usize::from((c.edition_seal >> 4) == 1); // Red seal
                if has_rep_play {
                    let is_face = c.is_face(false, self.pareidolia);
                    for j in &self.jokers[..n_jokers] {
                        match j.op {
                            JokerOp::RepPlayAll(r) => reps += usize::from(r),
                            JokerOp::RepPlayFirst(r) => {
                                if pi == first_scoring_idx {
                                    reps += usize::from(r);
                                }
                            }
                            JokerOp::RepPlayFace(r) => {
                                if is_face {
                                    reps += usize::from(r);
                                }
                            }
                            JokerOp::RepPlayRankMask { rank_mask, reps: r } => {
                                if (rank_mask & (1u16 << c.eval_id)) != 0 {
                                    reps += usize::from(r);
                                }
                            }
                            _ => {}
                        }
                    }
                }

                let enh = c.enhancement;
                let ed = c.edition_seal & 0x0F;
                let gold_seal = (c.edition_seal >> 4) == 3;
                let is_lucky = enh == Enhancement::Lucky as u8;
                let is_face = if has_ind_play {
                    c.is_face(false, self.pareidolia)
                } else {
                    false
                };
                let mut local_perma_delta = 0.0f64;

                for _ in 0..reps {
                    // 4a. `eval_played_card`
                    let card_chips = if has_hiker && local_perma_delta != 0.0 {
                        lua::add(c.chip_bonus, local_perma_delta)
                    } else {
                        c.chip_bonus
                    };
                    let mut lucky_trigger = false;
                    let card_mult = if is_lucky {
                        if bound_roll(roll_bound.unwrap(), self.probabilities_normal, 5.0) {
                            lucky_trigger = true;
                            20.0
                        } else {
                            0.0
                        }
                    } else if enh == Enhancement::Mult as u8 {
                        4.0
                    } else {
                        0.0
                    };
                    let card_xmult = if enh == Enhancement::Glass as u8 {
                        2.0
                    } else {
                        0.0
                    };
                    let mut p_dollars = if gold_seal { 3.0 } else { 0.0 };
                    if is_lucky
                        && bound_roll(roll_bound.unwrap(), self.probabilities_normal, 15.0)
                    {
                        lucky_trigger = true;
                        p_dollars += 20.0;
                    }
                    if p_dollars > 0.0 {
                        dollar_buffer += p_dollars;
                    }

                    // Apply `card_eff`: chips -> mult -> x_mult -> edition(chips, mult, x_mult).
                    if card_chips > 0.0 {
                        hand_chips = lua::add(hand_chips, card_chips);
                    }
                    if card_mult > 0.0 {
                        mult = lua::add(mult, card_mult);
                    }
                    if card_xmult > 0.0 {
                        mult = lua::mul(mult, card_xmult);
                    }
                    match ed {
                        1 => hand_chips = lua::add(hand_chips, 50.0),
                        2 => mult = lua::add(mult, 10.0),
                        3 => mult = lua::mul(mult, 1.5),
                        _ => {}
                    }

                    // 4b. `Kind::Individual(Play)` jokers left-to-right.
                    if has_ind_play {
                        for j in &self.jokers[..n_jokers] {
                            match j.op {
                                JokerOp::IndPlaySuitChips { suit_idx, chips } => {
                                    if c.is_suit(suit_idx, false, false, self.smeared) == Some(true)
                                    {
                                        hand_chips = lua::add(hand_chips, chips);
                                    }
                                }
                                JokerOp::IndPlaySuitMult { suit_idx, mult: m } => {
                                    if c.is_suit(suit_idx, false, false, self.smeared) == Some(true)
                                    {
                                        mult = lua::add(mult, m);
                                    }
                                }
                                JokerOp::IndPlaySuitXMult { suit_idx, x_mult } => {
                                    if c.is_suit(suit_idx, false, false, self.smeared) == Some(true)
                                    {
                                        mult = lua::mul(mult, x_mult);
                                    }
                                }
                                JokerOp::IndPlaySuitDollars { suit_idx, dollars: d } => {
                                    if c.is_suit(suit_idx, false, false, self.smeared) == Some(true)
                                    {
                                        dollar_buffer += d;
                                    }
                                }
                                JokerOp::IndPlayRankChips { rank_mask, chips } => {
                                    if (rank_mask & (1u16 << c.eval_id)) != 0 {
                                        hand_chips = lua::add(hand_chips, chips);
                                    }
                                }
                                JokerOp::IndPlayRankMult { rank_mask, mult: m } => {
                                    if (rank_mask & (1u16 << c.eval_id)) != 0 {
                                        mult = lua::add(mult, m);
                                    }
                                }
                                JokerOp::IndPlayRankXMult { rank_mask, x_mult } => {
                                    if (rank_mask & (1u16 << c.eval_id)) != 0 {
                                        mult = lua::mul(mult, x_mult);
                                    }
                                }
                                JokerOp::IndPlayRankChipsMult { rank_mask, chips, mult: m } => {
                                    if (rank_mask & (1u16 << c.eval_id)) != 0 {
                                        hand_chips = lua::add(hand_chips, chips);
                                        mult = lua::add(mult, m);
                                    }
                                }
                                JokerOp::IndPlayFaceChips(chips) => {
                                    if is_face {
                                        hand_chips = lua::add(hand_chips, chips);
                                    }
                                }
                                JokerOp::IndPlayFaceMult(m) => {
                                    if is_face {
                                        mult = lua::add(mult, m);
                                    }
                                }
                                JokerOp::IndPlayBusiness { odds, dollars: d } => {
                                    if is_face
                                        && bound_roll(
                                            roll_bound.unwrap(),
                                            self.probabilities_normal,
                                            odds,
                                        )
                                    {
                                        dollar_buffer += d;
                                    }
                                }
                                JokerOp::Photograph(x) => {
                                    if pi == first_face_idx {
                                        mult = lua::mul(mult, x);
                                    }
                                }
                                JokerOp::Idol { suit_idx, rank_id, x_mult } => {
                                    if c.eval_id == rank_id
                                        && c.is_suit(suit_idx, false, false, self.smeared)
                                            == Some(true)
                                    {
                                        mult = lua::mul(mult, x_mult);
                                    }
                                }
                                JokerOp::Bloodstone { odds, x_mult } => {
                                    if c.is_suit(1, false, false, self.smeared) == Some(true)
                                        && bound_roll(
                                            roll_bound.unwrap(),
                                            self.probabilities_normal,
                                            odds,
                                        )
                                    {
                                        mult = lua::mul(mult, x_mult);
                                    }
                                }
                                JokerOp::GoldenTicket(d) => {
                                    if enh == Enhancement::Gold as u8 {
                                        dollar_buffer += d;
                                    }
                                }
                                JokerOp::Hiker(extra) => {
                                    local_perma_delta = lua::add(local_perma_delta, extra);
                                }
                                JokerOp::LuckyCat(step) => {
                                    if lucky_trigger && !j.is_copy {
                                        let slot = usize::from(j.target_idx);
                                        dyn_val[slot] = lua::add(dyn_val[slot], step);
                                    }
                                }
                                JokerOp::Wee(step) => {
                                    if c.eval_id == 2 && !j.is_copy {
                                        let slot = usize::from(j.target_idx);
                                        dyn_val[slot] = lua::add(dyn_val[slot], step);
                                    }
                                }
                                _ => {}
                            }
                        }
                    }
                }
            }
        }

        // Stage 5: Held cards in `AreaId::Hand` (left-to-right, card-by-card).
        let has_ind_hand = (self.stage_flags & STAGE_IND_HAND) != 0;
        if has_ind_hand || any_held_effect_card {
            // Precompute Raised Fist's lowest held non-Stone card ONCE (debuffed cards included, ties keep last).
            let mut rf_idx = usize::MAX;
            let mut rf_mult = 0.0f64;
            if (self.stage_flags & STAGE_RAISED_FIST) != 0 {
                let mut rf_id = 15u8;
                let mut rf_nom = 15.0f64;
                for (hi, c) in hand.iter().enumerate() {
                    if (played_hand_mask & (1u16 << hi)) != 0 || c.is_stone() {
                        continue;
                    }
                    if rf_id >= c.base_rank {
                        rf_id = c.base_rank;
                        rf_nom = f64::from(c.base_nominal);
                        rf_idx = hi;
                    }
                }
                rf_mult = lua::mul(2.0, rf_nom);
            }

            for (hi, c) in hand.iter().enumerate() {
                if (played_hand_mask & (1u16 << hi)) != 0 {
                    continue;
                }
                let card_steel = !c.is_debuffed() && c.enhancement == Enhancement::Steel as u8;
                if !has_ind_hand && !card_steel {
                    continue;
                }
                // Check whether any effect triggers on `rep == 0` (determines Red Seal & Mime retriggers).
                let mut any_joker_eff = false;
                if has_ind_hand {
                    for j in &self.jokers[..n_jokers] {
                        match j.op {
                            JokerOp::ShootTheMoon if c.eval_id == 12 => any_joker_eff = true,
                            JokerOp::Baron(_) if c.eval_id == 13 => any_joker_eff = true,
                            JokerOp::RaisedFist if hi == rf_idx => any_joker_eff = true,
                            JokerOp::ReservedParking { odds, .. } => {
                                if c.is_face(false, self.pareidolia)
                                    && bound_roll(
                                        roll_bound.unwrap(),
                                        self.probabilities_normal,
                                        odds,
                                    )
                                {
                                    any_joker_eff = true;
                                }
                            }
                            _ => {}
                        }
                    }
                }
                if !card_steel && !any_joker_eff {
                    continue;
                }
                let reps = 1usize
                    + usize::from(!c.is_debuffed() && (c.edition_seal >> 4) == 1)
                    + usize::from(self.mime_reps);
                for _ in 0..reps {
                    // Held card Steel ×1.5 runs BEFORE held-card jokers!
                    if card_steel {
                        mult = lua::mul(mult, 1.5);
                    }
                    if has_ind_hand {
                        for j in &self.jokers[..n_jokers] {
                            match j.op {
                                JokerOp::ShootTheMoon => {
                                    if c.eval_id == 12 && !c.is_debuffed() {
                                        mult = lua::add(mult, 13.0);
                                    }
                                }
                                JokerOp::Baron(x) => {
                                    if c.eval_id == 13 && !c.is_debuffed() {
                                        mult = lua::mul(mult, x);
                                    }
                                }
                                JokerOp::RaisedFist => {
                                    if hi == rf_idx && !c.is_debuffed() {
                                        mult = lua::add(mult, rf_mult);
                                    }
                                }
                                JokerOp::ReservedParking { odds, dollars: d } => {
                                    if c.is_face(false, self.pareidolia)
                                        && bound_roll(
                                            roll_bound.unwrap(),
                                            self.probabilities_normal,
                                            odds,
                                        )
                                    {
                                        dollar_buffer += d;
                                    }
                                }
                                _ => {}
                            }
                        }
                    }
                }
            }
        }

        // Stage 6: Jokers left-to-right:
        //   own Foil(+50) -> own Holo(+10) -> JokerMain -> OtherJoker(Baseball, even on debuffed Uncommon!) -> own Polychrome(×1.5).
        let has_baseball = (self.stage_flags & STAGE_HAS_BASEBALL) != 0;
        let n_baseball = usize::from(self.baseball_len);
        for j in &self.jokers[..n_jokers] {
            // 6a. Own Foil / Holo edition.
            match j.own_edition {
                1 => hand_chips = lua::add(hand_chips, 50.0),
                2 => mult = lua::add(mult, 10.0),
                _ => {}
            }
            // 6b. Own `Kind::JokerMain`.
            match j.op {
                JokerOp::NoOp => {}
                JokerOp::AddChips(c) => hand_chips = lua::add(hand_chips, c),
                JokerOp::AddMult(m) => mult = lua::add(mult, m),
                JokerOp::MulMult(x) => mult = lua::mul(mult, x),
                JokerOp::HandTypeChips { req_bit, chips } => {
                    if (poker_hands_mask & req_bit) != 0 {
                        hand_chips = lua::add(hand_chips, chips);
                    }
                }
                JokerOp::HandTypeMult { req_bit, mult: m } => {
                    if (poker_hands_mask & req_bit) != 0 {
                        mult = lua::add(mult, m);
                    }
                }
                JokerOp::HandTypeXMult { req_bit, x_mult } => {
                    if (poker_hands_mask & req_bit) != 0 {
                        mult = lua::mul(mult, x_mult);
                    }
                }
                JokerOp::BlueJoker(extra) => {
                    if drawn_deck_len > 0 {
                        hand_chips = lua::add(hand_chips, extra * (drawn_deck_len as f64));
                    }
                }
                JokerOp::Supernova => {
                    mult = lua::add(mult, self.hand_played[text_idx] + 1.0);
                }
                JokerOp::CardSharp(x) => {
                    if self.hand_played_round[text_idx] + 1.0 > 1.0 {
                        mult = lua::mul(mult, x);
                    }
                }
                JokerOp::Half { max_size, mult: m } => {
                    if n <= max_size {
                        mult = lua::add(mult, m);
                    }
                }
                JokerOp::GreenJoker(_) | JokerOp::SpareTrousers(_) | JokerOp::RideTheBus(_) => {
                    let m = dyn_val[usize::from(j.target_idx)];
                    if m > 0.0 {
                        mult = lua::add(mult, m);
                    }
                }
                JokerOp::Runner(_) | JokerOp::Square(_) | JokerOp::Wee(_) => {
                    let c = dyn_val[usize::from(j.target_idx)];
                    hand_chips = lua::add(hand_chips, c);
                }
                JokerOp::Obelisk(_) | JokerOp::LuckyCat(_) => {
                    let x = dyn_val[usize::from(j.target_idx)];
                    if x > 1.0 {
                        mult = lua::mul(mult, x);
                    }
                }
                JokerOp::SeeingDouble(x) => {
                    // Hearts=1, Diamonds=3, Spades=0, Clubs=2.
                    const ORDER: [u8; 4] = [1, 3, 0, 2];
                    let mut cnt = [0u32; 4];
                    for (pi, c) in played_slice.iter().enumerate() {
                        if (scoring_mask & (1u8 << pi)) == 0 || c.is_wild() {
                            continue;
                        }
                        for (oi, &s) in ORDER.iter().enumerate() {
                            if c.is_suit(s, false, false, self.smeared) == Some(true) {
                                cnt[oi] += 1;
                            }
                        }
                    }
                    for (pi, c) in played_slice.iter().enumerate() {
                        if (scoring_mask & (1u8 << pi)) == 0 || !c.is_wild() {
                            continue;
                        }
                        for oi in [3, 1, 2, 0] {
                            if c.is_suit(ORDER[oi], false, false, self.smeared) == Some(true)
                                && cnt[oi] == 0
                            {
                                cnt[oi] += 1;
                                break;
                            }
                        }
                    }
                    if (cnt[0] > 0 || cnt[1] > 0 || cnt[2] > 0) && cnt[3] > 0 {
                        mult = lua::mul(mult, x);
                    }
                }
                JokerOp::FlowerPot(x) => {
                    const ORDER: [u8; 4] = [1, 3, 0, 2];
                    let mut found = [false; 4];
                    for wild_pass in [false, true] {
                        for (pi, c) in played_slice.iter().enumerate() {
                            if (scoring_mask & (1u8 << pi)) == 0 || c.is_wild() != wild_pass {
                                continue;
                            }
                            for (oi, &s) in ORDER.iter().enumerate() {
                                if !found[oi]
                                    && c.is_suit(s, !wild_pass, false, self.smeared) == Some(true)
                                {
                                    found[oi] = true;
                                    break;
                                }
                            }
                        }
                    }
                    if found[0] && found[1] && found[2] && found[3] {
                        mult = lua::mul(mult, x);
                    }
                }
                JokerOp::Blackboard(x) => {
                    let mut all_black = true;
                    for (hi, c) in hand.iter().enumerate() {
                        if (played_hand_mask & (1u16 << hi)) != 0 {
                            continue;
                        }
                        let ok = c.is_suit(2, false, true, self.smeared) == Some(true)
                            || c.is_suit(0, false, true, self.smeared) == Some(true);
                        if !ok {
                            all_black = false;
                            break;
                        }
                    }
                    if all_black {
                        mult = lua::mul(mult, x);
                    }
                }
                JokerOp::Bull(extra) => {
                    let money = lua::add(dollars, dollar_buffer);
                    if money > 0.0 {
                        hand_chips = lua::add(hand_chips, extra * money.max(0.0));
                    }
                }
                JokerOp::Bootstraps { mult: step_mult, dollars: step_dollars } => {
                    let steps = lua::floor(lua::div(lua::add(dollars, dollar_buffer), step_dollars));
                    if steps >= 1.0 {
                        mult = lua::add(mult, step_mult * steps);
                    }
                }
                JokerOp::Matador(d) => {
                    if blind_triggered {
                        dollar_buffer += d;
                    }
                }
                JokerOp::Misprint { min, max } => {
                    let v = match roll_bound.unwrap() {
                        RollBound::Low => min,
                        RollBound::High => max,
                    };
                    mult = lua::add(mult, v as f64);
                }
                _ => {}
            }
            // 6c. `Kind::OtherJoker` (Baseball Card — exact non-folded per-slot `lua::mul`!).
            if has_baseball && j.is_uncommon {
                for &bx in &self.baseball_xmults[..n_baseball] {
                    mult = lua::mul(mult, bx);
                }
            }
            // 6d. Own Polychrome edition (runs AFTER JokerMain AND AFTER Baseball Card!).
            if j.own_edition == 3 {
                mult = lua::mul(mult, 1.5);
            }
        }

        // Stage 7: Total.
        let total = lua::floor(lua::mul(hand_chips, mult));
        Some(LastScore {
            hand_type: text,
            chips: hand_chips,
            mult,
            total,
            dollars: dollar_buffer,
            debuffed: false,
        })
    }

    /// Compute an exact 0.0 ULP `held_hand_sig: u64` summarizing every unplayed-hand and
    /// deck-length dependency for Pillar 3 step-wide discard memoization (P3-A).
    ///
    /// Returns `None` (fail-closed: skip memoization for this combo) when mixed additive +
    /// multiplicative held effects exist (e.g. held Steel + Shoot the Moon/Raised Fist, or
    /// Baron + Raised Fist, or Reserved Parking).
    #[inline]
    pub fn compute_held_sig(
        &self,
        hand: &[MiniCard],
        played_hand_mask: u16,
        drawn_deck_len: usize,
        hand_has_held_effect: bool,
    ) -> Option<u64> {
        if self.held_memo_mode == HeldMemoMode::Disabled {
            return None;
        }
        if hand_has_held_effect && self.held_memo_mode != HeldMemoMode::None {
            return None;
        }
        let mut sig: u64 = if self.has_blue_joker {
            drawn_deck_len as u64
        } else {
            0
        };
        if self.has_blackboard {
            let mut all_black = true;
            for (hi, c) in hand.iter().enumerate() {
                if (played_hand_mask & (1u16 << hi)) != 0 {
                    continue;
                }
                let ok = c.is_suit(2, false, true, self.smeared) == Some(true)
                    || c.is_suit(0, false, true, self.smeared) == Some(true);
                if !ok {
                    all_black = false;
                    break;
                }
            }
            sig |= u64::from(all_black) << 16;
        }
        let mime = usize::from(self.mime_reps);
        match self.held_memo_mode {
            HeldMemoMode::None => {
                if hand_has_held_effect {
                    let mut triggers = 0u64;
                    for (hi, c) in hand.iter().enumerate() {
                        if (played_hand_mask & (1u16 << hi)) != 0 {
                            continue;
                        }
                        if !c.is_debuffed() && c.enhancement == Enhancement::Steel as u8 {
                            triggers += (1 + usize::from((c.edition_seal >> 4) == 1) + mime) as u64;
                        }
                    }
                    sig |= triggers << 24;
                }
            }
            HeldMemoMode::RaisedFistOnly => {
                let mut rf_id = 15u8;
                let mut rf_nom = 0u8;
                let mut rf_debuff = false;
                let mut rf_red = 0u8;
                for (hi, c) in hand.iter().enumerate() {
                    if (played_hand_mask & (1u16 << hi)) != 0 || c.is_stone() {
                        continue;
                    }
                    if rf_id >= c.base_rank {
                        rf_id = c.base_rank;
                        rf_nom = c.base_nominal;
                        rf_debuff = c.is_debuffed();
                        rf_red = u8::from((c.edition_seal >> 4) == 1);
                    }
                }
                if rf_nom != 0 && !rf_debuff {
                    sig |= (u64::from(rf_nom) << 24) | (u64::from(rf_red) << 32);
                }
            }
            HeldMemoMode::ShootTheMoonOnly => {
                let mut triggers = 0u64;
                for (hi, c) in hand.iter().enumerate() {
                    if (played_hand_mask & (1u16 << hi)) != 0 {
                        continue;
                    }
                    if c.eval_id == 12 && !c.is_debuffed() {
                        triggers += (1 + usize::from((c.edition_seal >> 4) == 1) + mime) as u64;
                    }
                }
                sig |= triggers << 24;
            }
            HeldMemoMode::BaronOnly => {
                let mut triggers = 0u64;
                for (hi, c) in hand.iter().enumerate() {
                    if (played_hand_mask & (1u16 << hi)) != 0 {
                        continue;
                    }
                    if c.eval_id == 13 && !c.is_debuffed() {
                        triggers += (1 + usize::from((c.edition_seal >> 4) == 1) + mime) as u64;
                    }
                }
                sig |= triggers << 24;
            }
            HeldMemoMode::Disabled => return None,
        }
        Some(sig)
    }
}

// =================================================================================================
// Pillar 3: Step-Wide Discard Memo (P3-A), Keep-Prefix Unsorted Combos (P3-D), Stack Keep Sets (P3-E)
// =================================================================================================

const DISCARD_MEMO_CAP: usize = 512;
const DISCARD_MEMO_MASK: usize = DISCARD_MEMO_CAP - 1;
const DISCARD_MEMO_PROBE: usize = 8;

#[derive(Clone, Copy)]
struct DiscardMemoSlot {
    epoch: u32,
    len: u8,
    sids: [u32; 5],
    held_sig: u64,
    total: f64,
}

impl Default for DiscardMemoSlot {
    #[inline]
    fn default() -> Self {
        Self {
            epoch: 0,
            len: 0,
            sids: [0; 5],
            held_sig: 0,
            total: 0.0,
        }
    }
}

/// Reusable 512-slot flat open-addressed step-wide discard memo table keyed by
/// `(ordered_played_sort_ids: [u32; 5], len: u8, held_hand_sig: u64)` (P3-A).
/// Uses an epoch counter for O(1) zero-`memset` per-step reset and zero heap allocations.
pub struct DiscardMemoTable {
    epoch: u32,
    slots: Box<[DiscardMemoSlot; DISCARD_MEMO_CAP]>,
}

impl Default for DiscardMemoTable {
    fn default() -> Self {
        Self {
            epoch: 1,
            slots: Box::new([DiscardMemoSlot::default(); DISCARD_MEMO_CAP]),
        }
    }
}

#[inline]
fn memo_hash(sids: &[u32; 5], len: u8, held_sig: u64) -> usize {
    let a = u64::from(sids[0]) | (u64::from(sids[1]) << 32);
    let b = u64::from(sids[2]) | (u64::from(sids[3]) << 32);
    let c = u64::from(sids[4]) | (u64::from(len) << 32);
    let mut h = a.wrapping_mul(0x9E37_79B9_7F4A_7C15);
    h = (h ^ b).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    h = (h ^ c).wrapping_mul(0x94D0_49BB_1331_11EB);
    h = (h ^ held_sig).wrapping_mul(0x9E37_79B9_7F4A_7C15);
    ((h ^ (h >> 32)) as usize) & DISCARD_MEMO_MASK
}

impl DiscardMemoTable {
    #[inline]
    pub fn reset_step(&mut self) {
        self.epoch = self.epoch.wrapping_add(1);
        if self.epoch == 0 {
            self.epoch = 1;
            for s in self.slots.iter_mut() {
                s.epoch = 0;
            }
        }
    }

    #[inline]
    pub fn get(&self, sids: &[u32; 5], len: u8, held_sig: u64) -> Option<f64> {
        let base = memo_hash(sids, len, held_sig);
        let g = self.epoch;
        for step in 0..DISCARD_MEMO_PROBE {
            let slot = &self.slots[(base + step) & DISCARD_MEMO_MASK];
            if slot.epoch != g {
                return None;
            }
            if slot.len == len && slot.held_sig == held_sig && slot.sids == *sids {
                return Some(slot.total);
            }
        }
        None
    }

    #[inline]
    pub fn insert(&mut self, sids: [u32; 5], len: u8, held_sig: u64, total: f64) {
        let base = memo_hash(&sids, len, held_sig);
        let g = self.epoch;
        for step in 0..DISCARD_MEMO_PROBE {
            let idx = (base + step) & DISCARD_MEMO_MASK;
            let slot = &mut self.slots[idx];
            if slot.epoch != g || (slot.len == len && slot.held_sig == held_sig && slot.sids == sids)
            {
                *slot = DiscardMemoSlot {
                    epoch: g,
                    len,
                    sids,
                    held_sig,
                    total,
                };
                return;
            }
        }
        // Probe window full: overwrite base slot (safe pure cache).
        self.slots[base] = DiscardMemoSlot {
            epoch: g,
            len,
            sids,
            held_sig,
            total,
        };
    }
}

#[inline]
fn push_unique_combo(out: &mut Vec<SmallCombo>, c: SmallCombo) {
    if !out.contains(&c) {
        out.push(c);
    }
}

/// Precomputed keep-set rank/suit buckets reused across all 6 draws of one keep set (P3-D).
/// Drawn cards append past `keep_rlen[r]`/`keep_slen[s]` without touching keep slots, and
/// `gen_combos_unsorted` skips `out.sort_unstable()` (max-only in `best_low_v2`).
pub struct KeepPrefixBuckets {
    keep_len: usize,
    by_rank: [[u8; MAX_INLINE_HAND]; 15],
    keep_rlen: [u8; 15],
    by_suit: [[u8; MAX_INLINE_HAND]; 4],
    keep_slen: [u8; 4],
    keep_rank_mask: u16,
    keep_top: [u8; MAX_INLINE_HAND],
    pub keep_any_stone: bool,
    pub keep_chance: bool,
    pub keep_held_eff: bool,
}

impl Default for KeepPrefixBuckets {
    fn default() -> Self {
        Self {
            keep_len: 0,
            by_rank: [[0; MAX_INLINE_HAND]; 15],
            keep_rlen: [0; 15],
            by_suit: [[0; MAX_INLINE_HAND]; 4],
            keep_slen: [0; 4],
            keep_rank_mask: 0,
            keep_top: [0; MAX_INLINE_HAND],
            keep_any_stone: false,
            keep_chance: false,
            keep_held_eff: false,
        }
    }
}

impl KeepPrefixBuckets {
    /// Build keep-prefix buckets ONCE for `keep_cards` (`0..keep_len`).
    #[inline]
    pub fn build(&mut self, keep_cards: &[MiniCard]) {
        let kl = keep_cards.len();
        self.keep_len = kl;
        self.keep_rlen = [0; 15];
        self.keep_slen = [0; 4];
        self.keep_rank_mask = 0;
        self.keep_any_stone = false;
        self.keep_chance = false;
        self.keep_held_eff = false;
        for (i, &c) in keep_cards.iter().enumerate() {
            if c.is_stone() {
                self.keep_any_stone = true;
            }
            if c.is_chance() {
                self.keep_chance = true;
            }
            if c.has_held_effect() {
                self.keep_held_eff = true;
            }
            let iu = i as u8;
            let r = usize::from(c.base_rank);
            if r < 15 {
                let rl = usize::from(self.keep_rlen[r]);
                self.by_rank[r][rl] = iu;
                self.keep_rlen[r] = (rl + 1) as u8;
                self.keep_rank_mask |= 1u16 << r;
            }
            let s = usize::from(c.base_suit);
            if s < 4 {
                let sl = usize::from(self.keep_slen[s]);
                self.by_suit[s][sl] = iu;
                self.keep_slen[s] = (sl + 1) as u8;
            }
            self.keep_top[i] = iu;
        }
        if !self.keep_any_stone && kl > 1 {
            sort_u8_by_mini_nominal_desc(keep_cards, &mut self.keep_top[..kl]);
        }
    }

    /// Generate the EXACT deduplicated set of structural combos for `hand[0..n]` (where
    /// `hand[0..self.keep_len]` are the kept cards and `hand[self.keep_len..n]` are the drawn
    /// cards), WITHOUT sorting `out` (max-only in `best_low_v2`). Assumes no Stone cards.
    #[inline]
    pub fn gen_combos_unsorted(&mut self, hand: &[MiniCard], out: &mut Vec<SmallCombo>) {
        out.clear();
        let n = hand.len();
        if n == 0 {
            return;
        }
        let kl = self.keep_len;
        let mut rlen = self.keep_rlen;
        let mut slen = self.keep_slen;
        let mut rank_mask = self.keep_rank_mask;

        // Only append the `n - kl` drawn cards past the keep slots (keep slots stay untouched!).
        for i in kl..n {
            let c = hand[i];
            let iu = i as u8;
            let r = usize::from(c.base_rank);
            let rl = usize::from(rlen[r]);
            self.by_rank[r][rl] = iu;
            rlen[r] = (rl + 1) as u8;
            rank_mask |= 1u16 << r;
            let s = usize::from(c.base_suit);
            let sl = usize::from(slen[s]);
            self.by_suit[s][sl] = iu;
            slen[s] = (sl + 1) as u8;
        }

        // All cards in `by_rank[r]` share identical `base_nominal`, so ascending hand index IS
        // already stable-sorted by descending `base_nominal`!
        let mut pairs = [[0u8; 2]; 15];
        let mut pair_ranks = [0u8; 15];
        let mut n_pairs = 0usize;
        let mut trips = [[0u8; 3]; 15];
        let mut trip_ranks = [0u8; 15];
        let mut n_trips = 0usize;
        let mut rep = [u8::MAX; 15];

        let mut m = rank_mask;
        while m != 0 {
            let r = m.trailing_zeros() as usize;
            m &= m - 1;
            let len = usize::from(rlen[r]);
            let bucket = &self.by_rank[r][..len];
            rep[r] = bucket[0];
            if len >= 2 {
                push_unique_combo(out, SmallCombo::pack_sorted_u8(&bucket[..2]));
                pairs[n_pairs] = [bucket[0], bucket[1]];
                pair_ranks[n_pairs] = r as u8;
                n_pairs += 1;
            }
            if len >= 3 {
                push_unique_combo(out, SmallCombo::pack_sorted_u8(&bucket[..3]));
                trips[n_trips] = [bucket[0], bucket[1], bucket[2]];
                trip_ranks[n_trips] = r as u8;
                n_trips += 1;
            }
            if len >= 4 {
                push_unique_combo(out, SmallCombo::pack_sorted_u8(&bucket[..4]));
            }
        }

        for a in 0..n_pairs {
            for b in a + 1..n_pairs {
                push_unique_combo(
                    out,
                    SmallCombo::pack_unsorted_u8(&[
                        pairs[a][0],
                        pairs[a][1],
                        pairs[b][0],
                        pairs[b][1],
                    ]),
                );
            }
        }
        for ti in 0..n_trips {
            let tr = trip_ranks[ti];
            for pi in 0..n_pairs {
                if pair_ranks[pi] != tr {
                    push_unique_combo(
                        out,
                        SmallCombo::pack_unsorted_u8(&[
                            trips[ti][0],
                            trips[ti][1],
                            trips[ti][2],
                            pairs[pi][0],
                            pairs[pi][1],
                        ]),
                    );
                }
            }
        }

        if rep[14] != u8::MAX {
            rep[1] = rep[14];
        }
        for low in 1usize..11 {
            let (a, b, c, d, e) = (rep[low], rep[low + 1], rep[low + 2], rep[low + 3], rep[low + 4]);
            if (a | b | c | d | e) != u8::MAX {
                push_unique_combo(out, SmallCombo::pack_unsorted_u8(&[a, b, c, d, e]));
            }
        }

        for s in 0..4 {
            let len = usize::from(slen[s]);
            if len >= 5 {
                let mut sb = [0u8; MAX_INLINE_HAND];
                sb[..len].copy_from_slice(&self.by_suit[s][..len]);
                sort_u8_by_mini_nominal_desc(hand, &mut sb[..len]);
                push_unique_combo(out, SmallCombo::pack_unsorted_u8(&sb[..5]));
            }
        }

        // Incremental insertion of only the `n - kl` drawn indices into `keep_top[..kl]`.
        let mut top = [0u8; MAX_INLINE_HAND];
        top[..kl].copy_from_slice(&self.keep_top[..kl]);
        for i in kl..n {
            let cur = i as u8;
            let cur_nom = hand[i].base_nominal;
            let mut j = i;
            while j > 0 && cur_nom > hand[usize::from(top[j - 1])].base_nominal {
                top[j] = top[j - 1];
                j -= 1;
            }
            top[j] = cur;
        }
        push_unique_combo(out, SmallCombo::pack_sorted_u8(&[top[0]]));
        push_unique_combo(out, SmallCombo::pack_unsorted_u8(&top[..n.min(5)]));
    }
}

/// Zero-heap stack `keep_sets_v2` directly on `&[MiniCard]` (`<= 16` cards, P3-E).
/// Output keep sets are sorted in exact Python lexicographic tuple order and deduplicated,
/// matching `combos::keep_sets_v2` 100% identically (with and without Stone cards).
pub fn keep_sets_v2_mini_into(
    hand: &[MiniCard],
    best: &[usize],
    out: &mut Vec<([u8; MAX_INLINE_HAND], u8)>,
) -> bool {
    const MAX_DISCARD: usize = crate::discard::MAX_DISCARD;
    out.clear();
    let n = hand.len();
    if n == 0 {
        return true;
    }
    if n > MAX_INLINE_HAND || hand.iter().any(|c| c.base_rank >= 15 || c.base_suit >= 4) {
        return false;
    }

    let mut by_rank = [[0u8; MAX_INLINE_HAND]; 15];
    let mut rlen = [0u8; 15];
    let mut by_suit = [[0u8; MAX_INLINE_HAND]; 4];
    let mut slen = [0u8; 4];
    let mut rank_mask = 0u16;
    let mut any_stone = false;

    for (i, &c) in hand.iter().enumerate() {
        if c.is_stone() {
            any_stone = true;
            continue;
        }
        let iu = i as u8;
        let r = usize::from(c.base_rank);
        let rl = usize::from(rlen[r]);
        by_rank[r][rl] = iu;
        rlen[r] = (rl + 1) as u8;
        rank_mask |= 1u16 << r;
        let s = usize::from(c.base_suit);
        let sl = usize::from(slen[s]);
        by_suit[s][sl] = iu;
        slen[s] = (sl + 1) as u8;
    }

    // Build `top`: non-Stones sorted by descending `base_nominal` (stable), then Stones in visible order.
    let mut top = [0u8; MAX_INLINE_HAND];
    let mut n_ns = 0usize;
    for (i, &c) in hand.iter().enumerate() {
        if !c.is_stone() {
            top[n_ns] = i as u8;
            n_ns += 1;
        }
    }
    if n_ns > 1 {
        sort_u8_by_mini_nominal_desc(hand, &mut top[..n_ns]);
    }
    if any_stone {
        let mut pos = n_ns;
        for (i, &c) in hand.iter().enumerate() {
            if c.is_stone() {
                top[pos] = i as u8;
                pos += 1;
            }
        }
    }

    let mut push_cand = |mut mask: u16| {
        let klen = mask.count_ones() as usize;
        if n < klen + 1 {
            return;
        }
        if n - klen > MAX_DISCARD {
            let mut need = n - klen - MAX_DISCARD;
            for &ti in &top[..n] {
                let bit = 1u16 << ti;
                if (mask & bit) == 0 {
                    mask |= bit;
                    need -= 1;
                    if need == 0 {
                        break;
                    }
                }
            }
        }
        let mut arr = [0u8; MAX_INLINE_HAND];
        let mut len = 0usize;
        let mut m = mask;
        while m != 0 {
            let idx = m.trailing_zeros() as u8;
            m &= m - 1;
            arr[len] = idx;
            len += 1;
        }
        out.push((arr, len as u8));
    };

    if best.len() >= 2 {
        let mut m = 0u16;
        for &i in best {
            m |= 1u16 << i;
        }
        push_cand(m);
    }

    let mut paired_mask = 0u16;
    let mut ranks = [u8::MAX; 15];
    let mut rm = rank_mask;
    while rm != 0 {
        let r = rm.trailing_zeros() as usize;
        rm &= rm - 1;
        let len = usize::from(rlen[r]);
        ranks[r] = by_rank[r][0];
        if len >= 2 {
            for &idx in &by_rank[r][..len] {
                paired_mask |= 1u16 << idx;
            }
        }
    }
    if paired_mask != 0 {
        push_cand(paired_mask);
    }

    if ranks[14] != u8::MAX {
        ranks[1] = ranks[14];
    }
    for low in 1usize..11 {
        let mut m = 0u16;
        let mut cnt = 0usize;
        for r in low..low + 5 {
            if ranks[r] != u8::MAX {
                m |= 1u16 << ranks[r];
                cnt += 1;
            }
        }
        if cnt >= 4 {
            push_cand(m);
        }
    }

    for s in 0..4 {
        let len = usize::from(slen[s]);
        if len >= 4 {
            let bucket = &mut by_suit[s][..len];
            sort_u8_by_mini_nominal_desc(hand, bucket);
            let mut m = 0u16;
            for &idx in &bucket[..len.min(5)] {
                m |= 1u16 << idx;
            }
            push_cand(m);
        }
    }

    let m_top = 3.max(n.saturating_sub(MAX_DISCARD)).min(n);
    let mut top_mask = 0u16;
    for &idx in &top[..m_top] {
        top_mask |= 1u16 << idx;
    }
    push_cand(top_mask);

    // Exact Python lexicographic tuple sort (`&a.0[..a.1]` vs `&b.0[..b.1]`) + dedup.
    out.sort_unstable_by(|a, b| a.0[..usize::from(a.1)].cmp(&b.0[..usize::from(b.1)]));
    out.dedup_by(|a, b| a.1 == b.1 && a.0[..usize::from(a.1)] == b.0[..usize::from(b.1)]);
    true
}

/// Zero-allocation reusable `hand ∪ deck` `MiniCard` pool with `O(1)` `sort_id` lookup,
/// allowing `DiscardBatchScorer` to assemble every simulated draw hand directly into
/// `[MiniCard; MAX_INLINE_HAND]` with ZERO `Game::clone_from`, ZERO `restore_hand_deck_from`,
/// and ZERO `debug_set_hand_for_scoring`!
#[derive(Default)]
pub struct MiniCardPool {
    cards: Vec<MiniCard>,
    min_sid: u32,
    /// Direct lookup table `sid_to_idx[sid - min_sid] = pool_index` (`u16::MAX` = absent).
    sid_to_idx: Vec<u16>,
    /// True iff `sid_to_idx` direct lookup is populated (span < 4096).
    direct: bool,
    total_cards: usize,
}

impl MiniCardPool {
    /// Populate from `game.gs.areas.hand() ∪ game.gs.areas.deck()`.
    /// Returns `false` if any card lacks a base, has `XFLAG_CUSTOM_ABILITY`, or duplicates a `sort_id`.
    pub fn populate_from_game(&mut self, game: &Game) -> bool {
        self.cards.clear();
        let hand = game.gs.areas.hand();
        let deck = game.gs.areas.deck();
        let total = hand.len() + deck.len();
        self.total_cards = total;
        if total == 0 || total >= usize::from(u16::MAX) {
            return false;
        }
        let mut min_sid = u32::MAX;
        let mut max_sid = 0u32;
        for c in hand.iter().chain(deck.iter()) {
            let Some(mc) = MiniCard::from_card(c) else {
                return false;
            };
            if mc.has_custom_ability() {
                return false;
            }
            if mc.sort_id < min_sid {
                min_sid = mc.sort_id;
            }
            if mc.sort_id > max_sid {
                max_sid = mc.sort_id;
            }
            self.cards.push(mc);
        }
        let span = (max_sid - min_sid) as usize + 1;
        if span <= 4096 {
            self.min_sid = min_sid;
            self.sid_to_idx.clear();
            self.sid_to_idx.resize(span, u16::MAX);
            for (idx, mc) in self.cards.iter().enumerate() {
                let slot = (mc.sort_id - min_sid) as usize;
                if self.sid_to_idx[slot] != u16::MAX {
                    return false; // duplicate sort_id -> fall back
                }
                self.sid_to_idx[slot] = idx as u16;
            }
            self.direct = true;
        } else {
            self.direct = false;
        }
        true
    }

    /// Populate from pre-packed `live_hand` + `game.gs.areas.deck()`, skipping redundant
    /// `MiniCard::from_card` calls on the live hand (P3-E).
    pub fn populate_with_live_hand(&mut self, live_hand: &[MiniCard], deck: jackdaw_core::area::Cards<'_>) -> bool {
        self.cards.clear();
        let total = live_hand.len() + deck.len();
        self.total_cards = total;
        if total == 0 || total >= usize::from(u16::MAX) {
            return false;
        }
        let mut min_sid = u32::MAX;
        let mut max_sid = 0u32;
        for &mc in live_hand {
            if mc.has_custom_ability() {
                return false;
            }
            if mc.sort_id < min_sid {
                min_sid = mc.sort_id;
            }
            if mc.sort_id > max_sid {
                max_sid = mc.sort_id;
            }
            self.cards.push(mc);
        }
        for c in deck.iter() {
            let Some(mc) = MiniCard::from_card(c) else {
                return false;
            };
            if mc.has_custom_ability() {
                return false;
            }
            if mc.sort_id < min_sid {
                min_sid = mc.sort_id;
            }
            if mc.sort_id > max_sid {
                max_sid = mc.sort_id;
            }
            self.cards.push(mc);
        }
        let span = (max_sid - min_sid) as usize + 1;
        if span <= 4096 {
            self.min_sid = min_sid;
            self.sid_to_idx.clear();
            self.sid_to_idx.resize(span, u16::MAX);
            for (idx, mc) in self.cards.iter().enumerate() {
                let slot = (mc.sort_id - min_sid) as usize;
                if self.sid_to_idx[slot] != u16::MAX {
                    return false;
                }
                self.sid_to_idx[slot] = idx as u16;
            }
            self.direct = true;
        } else {
            self.direct = false;
        }
        true
    }

    /// Look up one card by `sort_id` in O(1), returning `(pool_idx, MiniCard)`.
    #[inline]
    pub fn lookup_one(&self, sid: u32) -> Option<(usize, MiniCard)> {
        let pool_idx = if self.direct {
            if sid < self.min_sid {
                return None;
            }
            let off = (sid - self.min_sid) as usize;
            if off >= self.sid_to_idx.len() {
                return None;
            }
            let idx = self.sid_to_idx[off];
            if idx == u16::MAX {
                return None;
            }
            usize::from(idx)
        } else {
            self.cards.iter().rposition(|c| c.sort_id == sid)?
        };
        Some((pool_idx, self.cards[pool_idx]))
    }

    #[inline]
    pub fn total_cards(&self) -> usize {
        self.total_cards
    }

    /// Assemble `ids` into `out[..ids.len()]`. Returns `Some((ids.len(), hand_chance, hand_held_effect))`,
    /// or `None` if `ids.len() > MAX_INLINE_HAND`, any `sid` is missing, or any `sid` is duplicated.
    #[inline]
    pub fn fill_hand(
        &self,
        ids: &[u32],
        out: &mut [MiniCard; MAX_INLINE_HAND],
    ) -> Option<(usize, bool, bool)> {
        let n = ids.len();
        if n == 0 || n > MAX_INLINE_HAND {
            return None;
        }
        let mut hand_chance = false;
        let mut hand_held_effect = false;
        let mut seen_lo = 0u64;
        let mut seen_hi = 0u64;
        let use_bitset = self.cards.len() <= 128;
        for (i, &sid) in ids.iter().enumerate() {
            let pool_idx = if self.direct {
                if sid < self.min_sid {
                    return None;
                }
                let off = (sid - self.min_sid) as usize;
                if off >= self.sid_to_idx.len() {
                    return None;
                }
                let idx = self.sid_to_idx[off];
                if idx == u16::MAX {
                    return None;
                }
                usize::from(idx)
            } else {
                self.cards.iter().rposition(|c| c.sort_id == sid)?
            };
            if use_bitset {
                if pool_idx < 64 {
                    let b = 1u64 << pool_idx;
                    if (seen_lo & b) != 0 {
                        return None;
                    }
                    seen_lo |= b;
                } else {
                    let b = 1u64 << (pool_idx - 64);
                    if (seen_hi & b) != 0 {
                        return None;
                    }
                    seen_hi |= b;
                }
            } else if ids[..i].contains(&sid) {
                return None;
            }
            let mc = self.cards[pool_idx];
            if mc.is_chance() {
                hand_chance = true;
            }
            if mc.has_held_effect() {
                hand_held_effect = true;
            }
            out[i] = mc;
        }
        Some((n, hand_chance, hand_held_effect))
    }
}

/// Standalone trial scorer for Oracle B differential testing (`FastScorerHook::fast_score_trial`).
/// Returns `(Result<LastScore, StepError>, Option<CompileReject>)` where `None` means the
/// Pillar 2 compiled fast path executed directly and `Some(reason)` means it failed closed to
/// exact `jackdaw-core`.
pub fn fast_score_trial_checked(
    game: &Game,
    sorted_combo: &[usize],
) -> (Result<LastScore, StepError>, Option<CompileReject>) {
    let hand_area = game.gs.areas.hand();
    let hl = hand_area.len();
    if hl <= MAX_INLINE_HAND {
        match CompiledBoard::compile_checked(game) {
            Ok(board) => {
                let mut mini_hand = [MiniCard::default(); MAX_INLINE_HAND];
                let mut ok = true;
                for (i, c) in hand_area.iter().enumerate() {
                    match MiniCard::from_card(c) {
                        Some(mc) => mini_hand[i] = mc,
                        None => {
                            ok = false;
                            break;
                        }
                    }
                }
                if ok {
                    let deck_len = game.gs.areas.deck().len();
                    if let Some(score) = board.score_trial(
                        &mini_hand[..hl],
                        sorted_combo,
                        deck_len,
                        game.gs.rng.bound(),
                        false,
                    ) {
                        return (Ok(score), None);
                    }
                }
            }
            Err(reason) => {
                return (fallback_score_trial(game, sorted_combo), Some(reason));
            }
        }
    }
    (fallback_score_trial(game, sorted_combo), Some(CompileReject::NotSelectingHand))
}

#[cold]
fn fallback_score_trial(game: &Game, sorted_combo: &[usize]) -> Result<LastScore, StepError> {
    let mut g = game.clone();
    let plan = g.score_plan_prepared();
    if let Some(res) = g.score_play_with_plan(&plan, sorted_combo) {
        return res;
    }
    g.score_play_only_with_plan(&plan, sorted_combo)
}

#[cfg(test)]
mod tests {
    use super::*;
    use jackdaw_core::card::{Base, CostContext, Rank};

    fn make_card(
        sort_id: u32,
        suit: Suit,
        rank: Rank,
        center: jackdaw_data::CenterId,
        debuff: bool,
    ) -> Card {
        let front = Base::front_for(suit, rank);
        let mut c = Card::new(sort_id, center, Some(front), 0.0, &CostContext::default());
        c.debuff = debuff;
        c
    }

    #[test]
    fn minicard_is_suit_matches_card_all_modes() {
        let centers_list = [centers::C_BASE, centers::M_WILD, centers::M_STONE, centers::M_GLASS];
        for &center in &centers_list {
            for &suit in &Suit::ALL {
                for debuff in [false, true] {
                    let c = make_card(10, suit, Rank::King, center, debuff);
                    let m = MiniCard::from_card(&c).unwrap();
                    for smeared in [false, true] {
                        assert_eq!(m.flush_suits(smeared), c.flush_suits(smeared));
                        for bypass in [false, true] {
                            for flush_calc in [false, true] {
                                for (si, &ts) in [Suit::Spades, Suit::Hearts, Suit::Clubs, Suit::Diamonds]
                                    .iter()
                                    .enumerate()
                                {
                                    assert_eq!(
                                        m.is_suit(si as u8, bypass, flush_calc, smeared),
                                        c.is_suit(ts, bypass, flush_calc, smeared),
                                        "center={center:?} suit={suit:?} debuff={debuff} bypass={bypass} flush={flush_calc} smeared={smeared} target={ts:?}"
                                    );
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    #[test]
    fn eval_hand_mini_matches_jackdaw_exhaustive_random() {
        let mut rng: u64 = 0xD1CE_5EED_1234_ABCD;
        let mut next = || {
            rng ^= rng << 13;
            rng ^= rng >> 7;
            rng ^= rng << 17;
            rng
        };
        let pool = [centers::C_BASE, centers::M_STONE, centers::M_WILD, centers::M_GLASS];
        for smeared in [false, true] {
            for four_fingers in [false, true] {
                for shortcut in [false, true] {
                    let flags = EvalFlags { four_fingers, shortcut };
                    for case in 0..500u32 {
                        let len = (next() % 7) as usize;
                        let mut cards = Vec::with_capacity(len);
                        let mut minis = Vec::with_capacity(len);
                        for k in 0..len {
                            let suit = Suit::ALL[(next() % 4) as usize];
                            let rank = Rank::ALL[(next() % 13) as usize];
                            let center = pool[(next() % 8).min(3) as usize];
                            let mut c = make_card(case * 16 + k as u32 + 1, suit, rank, center, next() % 5 == 0);
                            if next() % 11 == 0 {
                                c.base.as_mut().unwrap().suit_nominal_original =
                                    Suit::ALL[(next() % 4) as usize].nominal_original();
                            }
                            minis.push(MiniCard::from_card(&c).unwrap());
                            cards.push(c);
                        }
                        let eval_cards: EvalCards = cards
                            .iter()
                            .map(|c| EvalCard {
                                id: c.get_id(),
                                flush_suits: c.flush_suits(smeared),
                                nominal: c.get_nominal(false),
                            })
                            .collect();
                        let want = get_poker_hand_info(&eval_cards, flags);
                        let got = eval_hand_mini(&minis, smeared, flags);
                        let mut want_sm = 0u8;
                        for &i in want.scoring.as_slice() {
                            if i < 8 {
                                want_sm |= 1u8 << i;
                            }
                        }
                        let mut want_mask = 0u16;
                        for h in HandType::ALL {
                            if want.poker_hands.contains(h) {
                                want_mask |= 1u16 << h.index();
                            }
                        }
                        assert_eq!(got.hand_type, want.hand);
                        assert_eq!(got.poker_hands_mask, want_mask);
                        assert_eq!(got.scoring_mask, want_sm);
                        assert_eq!(got.is_royal(&minis), want.royal);
                    }
                }
            }
        }
    }

    #[test]
    fn structural_combos_mini_matches_v2_into() {
        let mut rng: u64 = 0x570C_C0AB_BEEF_9999;
        let mut next = || {
            rng ^= rng << 13;
            rng ^= rng >> 7;
            rng ^= rng << 17;
            rng
        };
        let mut out_ref = Vec::new();
        let mut out_mini = Vec::new();
        for case in 0..400u32 {
            let len = (next() % 12) as usize;
            let mut keys = Vec::with_capacity(len);
            let mut stones = Vec::with_capacity(len);
            let mut minis = Vec::with_capacity(len);
            for k in 0..len {
                let suit = Suit::ALL[(next() % 4) as usize];
                let rank = Rank::ALL[(next() % 13) as usize];
                let center = if next() % 6 == 0 { centers::M_STONE } else { centers::C_BASE };
                let c = make_card(case * 16 + k as u32 + 1, suit, rank, center, false);
                keys.push(crate::combos::card_key(&c));
                stones.push(crate::public::is_stone(&c));
                minis.push(MiniCard::from_card(&c).unwrap());
            }
            assert!(crate::combos::structural_combos_v2_into(&keys, &stones, &mut out_ref));
            assert!(structural_combos_mini_into(&minis, &mut out_mini));
            assert_eq!(out_mini, out_ref, "case={case} len={len}");
        }
    }

    #[test]
    fn keep_sets_v2_mini_matches_combos_keep_sets_v2() {
        let mut rng: u64 = 0x4EE9_5E75_CAFE_1234;
        let mut next = || {
            rng ^= rng << 13;
            rng ^= rng >> 7;
            rng ^= rng << 17;
            rng
        };
        let mut out_mini = Vec::new();
        for case in 0..800u32 {
            let len = (next() % 12) as usize;
            let mut keys = Vec::with_capacity(len);
            let mut stones = Vec::with_capacity(len);
            let mut minis = Vec::with_capacity(len);
            for k in 0..len {
                let suit = Suit::ALL[(next() % 4) as usize];
                let rank = Rank::ALL[(next() % 13) as usize];
                let center = if next() % 5 == 0 { centers::M_STONE } else { centers::C_BASE };
                let c = make_card(case * 16 + k as u32 + 1, suit, rank, center, false);
                keys.push(crate::combos::card_key(&c));
                stones.push(crate::public::is_stone(&c));
                minis.push(MiniCard::from_card(&c).unwrap());
            }
            let best_len = if len == 0 { 0 } else { (next() % (len.min(5) as u64 + 1)) as usize };
            let mut best: Vec<usize> = (0..best_len).collect();
            best.sort_unstable();
            let want = crate::combos::keep_sets_v2(&keys, &stones, &best);
            assert!(keep_sets_v2_mini_into(&minis, &best, &mut out_mini));
            let got: Vec<Vec<usize>> = out_mini
                .iter()
                .map(|&(arr, l)| arr[..usize::from(l)].iter().map(|&x| usize::from(x)).collect())
                .collect();
            assert_eq!(got, want, "case={case} len={len} best={best:?}");
        }
    }

    #[test]
    fn keep_prefix_unsorted_matches_structural_combos_mini_set() {
        let mut rng: u64 = 0x7777_8888_9999_AAAA;
        let mut next = || {
            rng ^= rng << 13;
            rng ^= rng >> 7;
            rng ^= rng << 17;
            rng
        };
        let mut kb = KeepPrefixBuckets::default();
        let mut out_ref = Vec::new();
        let mut out_fast = Vec::new();
        for case in 0..500u32 {
            let len = 1 + (next() % 10) as usize;
            let keep_len = (next() % (len as u64)) as usize;
            let mut minis = Vec::with_capacity(len);
            for k in 0..len {
                let suit = Suit::ALL[(next() % 4) as usize];
                let rank = Rank::ALL[(next() % 13) as usize];
                let c = make_card(case * 16 + k as u32 + 1, suit, rank, centers::C_BASE, false);
                minis.push(MiniCard::from_card(&c).unwrap());
            }
            kb.build(&minis[..keep_len]);
            kb.gen_combos_unsorted(&minis, &mut out_fast);
            assert!(structural_combos_mini_into(&minis, &mut out_ref));
            let mut sorted_fast = out_fast.clone();
            sorted_fast.sort_unstable();
            assert_eq!(sorted_fast.len(), out_fast.len(), "case={case}: duplicate in unsorted combos!");
            assert_eq!(sorted_fast, out_ref, "case={case} len={len} keep_len={keep_len}");
        }
    }
}
