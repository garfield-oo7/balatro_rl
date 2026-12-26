//! Shared types every piece builds against (piece A owns this file; other pieces do not edit it, they ask
//! the coordinator for a change). Frozen interface, Sol amendment 3.

use jackdaw_core::state::Phase;
use jackdaw_env::action::{ActionType, FactoredAction, Selection};

use crate::pyint::{PyInt, PyNumError};

/// Action-space sizes in use: run07 (500) and run10 (640).
pub const ACTIONS_RUN07: usize = 500;
pub const ACTIONS_RUN10: usize = 640;
/// `max_steps` of `make_base_env` (`scripts/balatro_wrappers.py:92`).
pub const DEFAULT_MAX_STEPS: u64 = 600;
/// Entity rows kept per array (`jd:env/balatro_spec.py:33-67`; `jackdaw_env::env::MAX_COUNTS`).
pub const MAX_COUNTS: [usize; 5] = [8, 5, 2, 10, 5];
// ------------------------------------------------------------------------------------------------ obs v3 shapes
// The one place the native route names the v3 shapes (`notes/decisions/v3/build_plan.md` section 2); the Python twin is
// `scripts/v3_shapes.py`, and `py.rs` exports these as `balatro_native._native.v3_shapes()` so the Python package
// follows them. The P0 probe (`notes/decisions/v3/p0/report.md`) found worst cases above 192 rows and 640 actions; the
// owner chose 2,304 actions and reference-stored shop rows (D-caps, 13 Dec).
/// Entity rows kept per array under v3: jokers 5 -> 8, consumables 2 -> 4. The base arrays are sized to these maxima;
/// v1/v2 use the first `MAX_COUNTS` rows.
pub const MAX_COUNTS_V3: [usize; 5] = [8, 8, 4, 10, 5];
/// The `v3` observation key's length (build plan 2.1): the last slot is the actual hand length / 16 (fix round 1, B1).
pub const D_V3: usize = 185;
/// Obs v3's shop keys (build plan 2.2, owner decision D-caps: reference storage replaces `shop_actions`):
/// `shop_base` rows (distinct shop entries) and width (v2's 62 columns plus BUYUSE),
pub const SHOP_BASE_ROWS_V3: usize = 64;
pub const SHOP_BASE_WIDTH_V3: usize = 63;
/// `shop_cards` rows (hand cards by position; each row 15 wide, the CARD block),
pub const SHOP_CARD_ROWS_V3: usize = 32;
/// and `shop_refs` width per action index: `[base, t1, t2, t3]`.
pub const SHOP_REF_WIDTH_V3: usize = 4;
/// The action-table size of every v3 env (`actions`): owner decision D-caps (build plan 2.2), so the P0 worst cases fit
/// without moving PlayHand/Discard.
pub const ACTIONS_V3: usize = 2304;
/// v3.1 (`notes/decisions/v3/v31/build_plan.md` section 2): the `hand_cap` values (8 is v3.0) and the hand rows
/// `hand_cap=32` keeps; the base arrays are sized to the larger.
pub const HAND_CAPS: [usize; 2] = [8, 32];
pub const HAND_ROWS_V31: usize = 32;
/// `hand_refs` (`hand_cap=32` only): one row per action index below 436 (every play/discard entry sits there by the
/// table rule), `[kind, c1..c5]`; a selected card past the 32 rows is written as `HAND_REF_SENTINEL` (selected, no
/// visible row).
pub const HAND_REF_ROWS_V31: usize = 436;
pub const HAND_REF_WIDTH_V31: usize = 6;
pub const HAND_REF_SENTINEL: f32 = 33.0;
/// `--joker-moves` (arm J) observation shapes: `pending` (16 floats), `move_jokers` (16 x 15 joker rows),
/// `move_refs` (32 x 5 packed `[kind, action_idx, from_1based, to_1based, is_undo]`, kind 0 terminates).
pub const PENDING_DIM: usize = 16;
pub const MOVE_JOKER_ROWS: usize = 16;
pub const MOVE_REF_ROWS: usize = 32;
pub const MOVE_REF_WIDTH: usize = 5;
pub const MOVE_SLOT_SENTINEL: f32 = 17.0;
pub const MOVE_BEGIN_TYPE: u8 = 15;
pub const MOVE_FROM_TYPE: u8 = 15;
pub const MOVE_TO_TYPE: u8 = 16;
/// `--tarot-steps` (arm T) observation shape and sub-step action types (`Target(c)` = 17, `Done` = 18).
pub const TAROT_PENDING_DIM: usize = 8;
pub const TAROT_TARGET_TYPE: u8 = 17;
pub const TAROT_DONE_TYPE: u8 = 18;
/// `--hand-moves` (`MoveCard`) observation shapes: `hand_pending` (16 floats), `hmove_refs` (32 x 5 packed
/// `[kind, action_idx, from_1based, to_1based, is_undo]`, reusing `shop_cards` 32 x 15 for scrubbed hand cards).
pub const HAND_PENDING_DIM: usize = 16;
pub const HAND_MOVE_SLOTS: usize = SHOP_CARD_ROWS_V3;
pub const HMOVE_REF_ROWS: usize = 32;
pub const HMOVE_REF_WIDTH: usize = 5;
pub const HMOVE_SLOT_SENTINEL: f32 = 33.0;
pub const HMOVE_BEGIN_TYPE: u8 = 17;
pub const HMOVE_FROM_TYPE: u8 = 17;
pub const HMOVE_TO_TYPE: u8 = 18;
/// Rollout buffer sub-step classification (`0 = commit, 1 = joker_move substep, 2 = tarot_target substep, 3 = hand_move substep`).
pub const SUBSTEP_NONE: u8 = 0;
pub const SUBSTEP_MOVE: u8 = 1;
pub const SUBSTEP_TAROT: u8 = 2;
pub const SUBSTEP_HAND_MOVE: u8 = 3;
/// Entity keys in `_ENTITY_INFO` order (hand, jokers, consumables, shop, pack).
pub const ENTITY_KEYS: [&str; 5] = ["hand_card", "joker", "consumable", "shop_item", "pack_card"];
/// Entity row widths (`jackdaw_env::observation::ENTITY_WIDTHS`).
pub const ENTITY_WIDTHS: [usize; 5] = jackdaw_env::observation::ENTITY_WIDTHS;
/// `global` length.
pub const D_GLOBAL: usize = jackdaw_env::observation::D_GLOBAL;
/// `hand_summary` length (`honest_view.N_HONEST`).
pub const N_HONEST: usize = 61;


/// Compact inline card-index list for [`TableEntry::cards`]: up to 5 cards stored inline (zero heap
/// allocations for 100% of Balatro PlayHand/Discard/Consumable/Pack actions), spilling to `Vec<u32>` only
/// if a synthetic test passes >5 cards.
#[derive(Clone, Debug)]
pub enum TableCards {
    Inline([u32; 5], u8),
    Heap(Vec<u32>),
}

impl TableCards {
    #[inline]
    pub fn from_slice(s: &[u32]) -> TableCards {
        if s.len() <= 5 {
            let mut buf = [0u32; 5];
            buf[..s.len()].copy_from_slice(s);
            TableCards::Inline(buf, s.len() as u8)
        } else {
            TableCards::Heap(s.to_vec())
        }
    }

    #[inline]
    pub fn from_vec(v: Vec<u32>) -> TableCards {
        if v.len() <= 5 {
            TableCards::from_slice(&v)
        } else {
            TableCards::Heap(v)
        }
    }

    #[inline]
    pub fn as_slice(&self) -> &[u32] {
        match self {
            TableCards::Inline(buf, len) => &buf[..usize::from(*len)],
            TableCards::Heap(v) => v.as_slice(),
        }
    }

    #[inline]
    pub fn len(&self) -> usize {
        self.as_slice().len()
    }

    #[inline]
    pub fn is_empty(&self) -> bool {
        self.len() == 0
    }
}

impl std::ops::Deref for TableCards {
    type Target = [u32];

    #[inline]
    fn deref(&self) -> &[u32] {
        self.as_slice()
    }
}

impl PartialEq for TableCards {
    #[inline]
    fn eq(&self, other: &Self) -> bool {
        self.as_slice() == other.as_slice()
    }
}

impl Eq for TableCards {}

impl std::hash::Hash for TableCards {
    #[inline]
    fn hash<H: std::hash::Hasher>(&self, state: &mut H) {
        self.as_slice().hash(state);
    }
}

impl serde::Serialize for TableCards {
    fn serialize<S: serde::Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        self.as_slice().serialize(serializer)
    }
}

impl<'de> serde::Deserialize<'de> for TableCards {
    fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        let v = Vec::<u32>::deserialize(deserializer)?;
        Ok(TableCards::from_vec(v))
    }
}

/// One entry of the project's action table: Python's `FactoredAction(action_type, entity_target,
/// card_target)` as `compat_env._enumerate_actions` builds it (`scripts/compat_env.py:263-325`). `cards` are
/// hand (or pack) indices in the order Python holds them.
#[derive(Clone, Debug, PartialEq, Eq, Hash, serde::Serialize, serde::Deserialize)]
pub struct TableEntry {
    pub action_type: u8,
    pub entity: Option<u32>,
    pub cards: Option<TableCards>,
}

impl TableEntry {
    pub fn new(action_type: u8, entity: Option<u32>, cards: Option<Vec<u32>>) -> TableEntry {
        TableEntry { action_type, entity, cards: cards.map(TableCards::from_vec) }
    }

    #[inline]
    pub fn with_cards_slice(action_type: u8, entity: Option<u32>, cards: &[u32]) -> TableEntry {
        TableEntry { action_type, entity, cards: Some(TableCards::from_slice(cards)) }
    }

    /// The jackdaw-env factored action (`jd crates/jackdaw-py/src/env.rs` `factored_from_py`): an unknown type
    /// or a selection that does not fit is a `ValueError` in Python.
    pub fn to_factored(&self) -> Result<FactoredAction, ObsError> {
        let t = ActionType::from_index(usize::from(self.action_type))
            .ok_or_else(|| ObsError::Value(format!("Unknown action type: {}", self.action_type)))?;
        let card_target = match &self.cards {
            None => None,
            Some(c) => {
                let idx: Vec<usize> = c.iter().map(|&i| i as usize).collect();
                Some(Selection::new(&idx).ok_or_else(|| ObsError::Value(format!("card_target {c:?}")))?)
            }
        };
        Ok(FactoredAction { action_type: t, entity_target: self.entity, card_target })
    }

    /// `ActionType(t).name` (RunWrapper's `run/action_counts` key).
    pub fn type_name(&self) -> &'static str {
        ActionType::from_index(usize::from(self.action_type)).map_or("?", ActionType::name)
    }
}

/// Every error a reset or step can raise. Python raises the matching exception and the env state is as
/// Python leaves it at that point; nothing is caught or patched around.
#[derive(Clone, Debug, PartialEq)]
pub enum ObsError {
    /// `jackdaw._core.IllegalActionError` from the live step (on_refusal="raise"): the game is unchanged.
    Illegal(String),
    /// `NotPortedError` raised where Python does not catch it (a trial board step inside a Scorer).
    NotPorted(String),
    /// A `ValueError` (bad factored action, `factored_to_engine` with no engine form, a bad seed).
    Value(String),
    /// Python int semantics (inf/nan to int, division by zero, overflow).
    Num(PyNumError),
    /// A state the port does not reproduce (reported, never approximated).
    Unsupported(String),
    /// Called out of order (step before reset, a step on an ended episode).
    State(String),
}

impl std::fmt::Display for ObsError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}

impl std::error::Error for ObsError {}

impl From<PyNumError> for ObsError {
    fn from(e: PyNumError) -> ObsError {
        ObsError::Num(e)
    }
}

/// A Python `info` value, kept typed so ints and floats stay apart (the recorder writes ints bare and
/// floats as `{"__f__": repr}`).
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum InfoValue {
    None,
    Bool(bool),
    /// A Python int of any size (`score/last` carries `int(total)` of any finite float).
    Int(PyInt),
    Float(f64),
    Str(String),
    /// A numpy bool array (`info["action_mask"]`).
    BoolArray(Vec<bool>),
    /// A Python list.
    List(Vec<InfoValue>),
    /// A Python tuple (`score/last`).
    Tuple(Vec<InfoValue>),
    /// A Python dict, in insertion order.
    Map(Vec<(String, InfoValue)>),
}

impl InfoValue {
    /// `InfoValue::Int` of any integer.
    pub fn int(v: impl Into<PyInt>) -> InfoValue {
        InfoValue::Int(v.into())
    }
}

/// A Python `info` dict in insertion order.
pub type Info = Vec<(String, InfoValue)>;

/// Set or replace `key` in an info dict, keeping Python's insertion order.
pub fn info_set(info: &mut Info, key: &str, v: InfoValue) {
    if let Some(slot) = info.iter_mut().find(|(k, _)| k == key) {
        slot.1 = v;
    } else {
        info.push((key.to_owned(), v));
    }
}

/// A hand card as `rust_view.adapt` gives `structural_combos`, `keep_sets` and `draw_gaps`
/// (`scripts/rust_view.py:103-117`): `base.id` (2..14, ace 14), `base.suit`, `base.nominal` (2-10, J/Q/K 10,
/// A 11). A Stone card keeps its rank and suit. Built by piece C (`combos::card_key`).
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, serde::Serialize, serde::Deserialize)]
pub struct CardKey {
    pub sort_id: u32,
    /// `base.id`.
    pub rank_id: u8,
    /// Index into `SUITS` = ["Spades", "Hearts", "Clubs", "Diamonds"] (`scripts/hand_features.py`).
    pub suit: u8,
    /// `base.nominal`.
    pub nominal: u8,
    /// `facing == "back"`.
    pub face_down: bool,
}

/// Python's suit order for the deck features and `_state_seed` (`scripts/hand_features.py`).
pub const SUITS: [&str; 4] = ["Spades", "Hearts", "Clubs", "Diamonds"];

/// `game.phase` as the wrappers read it (the snapshot name, e.g. "selecting_hand").
pub fn phase_name(p: Phase) -> &'static str {
    p.name()
}

// ---------------------------------------------------------------- what-if scores (piece C produces, B/C/D read)

/// Which board a `Scorer` builds (`scripts/rust_score.py:310-314`, `View`).
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum View {
    /// `View("honest", hands_left_extra=0, tooth_precharge=False, drop_face_down=True)`: summary and menus.
    Honest,
    /// `View("discard", hands_left_extra=0, tooth_precharge=True, drop_face_down=True)`: `best_low` of the
    /// discard menu.
    Discard,
}

/// One trial play's score, as `RsScore(last_score)` (`rust_score.py`): `total`, `chips`, `mult` (floats from the
/// engine) and the hand type name.
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct Score {
    pub total: f64,
    pub chips: f64,
    pub mult: f64,
    pub hand_type: String,
}

/// One entry of `score_bounds`' list: `(tuple(visible[i] for i in combo), int(low.total), int(high.total),
/// str(low.hand_type))` (`scripts/honest_view.py:99-123`). `combo` holds **live hand** indices.
#[derive(Clone, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub struct BoundEntry {
    pub combo: Vec<u32>,
    pub low: PyInt,
    pub high: PyInt,
    pub low_type: String,
}

/// `score_bounds(cache, phase)`: `(need, [entries])`; `need = max(1, int(blind.chips) - int(game.chips))`.
/// The recorder's `fx.bounds` is `[need, [[combo, low, high, type], ...]]`.
#[derive(Clone, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub struct Bounds {
    pub need: PyInt,
    pub entries: Vec<BoundEntry>,
}
