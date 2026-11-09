//! PIECE O: ObsCompat, the [232] fix, RunWrapper's reward and `run/*` info, and HandSummaryWrapper's
//! score-check hooks. Every function names the Python it reproduces; the Python source is the authority.
//!
//! Replaces:
//! - `obs_compat.ObsCompat` (`scripts/obs_compat.py:167-277`: `new_episode` `:175`, `apply` `:199`,
//!   `_reroll_rule` `:238`, `_rebuild` `:256`), with `_Record` `:117-125`, `best_hand_base_score` `:107-114`,
//!   `base_score_at` `:101-104`, `_log_scale` `:78-82`, `_finite` `:85-86`; spec `scratch/wrappers.md` 2.2(a).
//!   `installed` / `record_from_fields` (`:144-197`) are not ported: the native env never installs a foreign
//!   state, so `_active` is only ever set by `new_episode` and the native round end.
//! - `honest_view.hide_in_base_obs` (`scripts/honest_view.py:82-96`), 2.2(b).
//! - `RunWrapper` reward and info (`scripts/balatro_wrappers.py:232-305`; constants `:170-181`), section 4.
//! - `HandSummaryWrapper._pending_check` / `_record_check` and the episode-end `score/*` copy
//!   (`scripts/hand_features.py:266-328`), `honest_view.honest_mismatch_reasons` (`scripts/honest_view.py:167-176`).
//!
//! Call order (Python's, implemented in `native.rs`): reset → `ObsCompat::new_episode`, base reset, table,
//! `ObsCompat::apply(None, None)`, `RunWrapperState::reset`, `ScoreCheck::default`, memo reset, augment
//! (`hide_in_base_obs` on a copy of `global`, bounds, summary, menus). Step → `pending_check` (before), memo,
//! dead end or (`RunWrapperState::before_step`, base step, table, `apply`, `RunWrapperState::after_step`),
//! `record_check` or the end-of-episode `score/*` copy, augment.
//!
//! Arithmetic: every value Python computes as a float is computed here in f64 and rounded once to f32 on the store
//! (numpy's float32 assignment); Python's `min`/`max` keep their first argument unless the second strictly wins
//! (`py_min`/`py_max`), which matters for NaN and -0.0; `int(x)` of a float goes through `pyint`. `math.log2` and
//! `math.log1p` only see positive finite arguments here, where CPython calls the platform's `log2`/`log1p`
//! directly; Rust's `f64::log2` and `f64::ln_1p` call the same libm functions.

use jackdaw_core::card::Facing;
use jackdaw_core::game::Game;
use jackdaw_core::hand_eval::HandType;
use jackdaw_core::state::{BlindSlot, Phase};
use jackdaw_env::reward::StateSummary;

use crate::pyint::{py_int_from_f64_i128, py_truediv_i128};
use crate::types::{D_GLOBAL, Info, InfoValue, ObsError, TableEntry, info_set};

// ---------------------------------------------------------------- constants (obs_compat.py:64-98)

/// `ActionType.RedeemVoucher`.
pub const REDEEM_VOUCHER: u8 = 12;
/// `ActionType.SelectBlind`.
pub const SELECT_BLIND: u8 = 2;
/// `ActionType.SellJoker`.
pub const SELL_JOKER: u8 = 9;
/// `ActionType.UseConsumable`.
pub const USE_CONSUMABLE: u8 = 11;
/// `ActionType.PlayHand` (`hand_features.PLAY_HAND_TYPE`).
pub const PLAY_HAND: u8 = 0;
/// `REROLL_COL`.
pub const REROLL_COL: usize = 21;
/// `BLIND_COLS`: copied from the last hand-play row.
pub const BLIND_COLS: [usize; 9] = [18, 122, 123, 124, 125, 126, 127, 128, 129];
/// `HAND_TYPE_COL`: the hand-type indicators `global[211:223]` in `HAND_ORDER`.
pub const HAND_TYPE_COL: usize = 211;
/// `honest_view.DEBUFFED_SHARE_COL`.
pub const DEBUFFED_SHARE_COL: usize = 232;
/// `HAND_BASE` in `HAND_ORDER` (42404f6 `hands.py:70-188`): `(s_chips, s_mult, l_chips, l_mult)`. The order is
/// `HandType::ALL`'s (Flush Five first, High Card last); the names are checked against `HandType::name` in a test.
pub const HAND_BASE: [(&str, [i128; 4]); 12] = [
    ("Flush Five", [160, 16, 50, 3]),
    ("Flush House", [140, 14, 40, 4]),
    ("Five of a Kind", [120, 12, 35, 3]),
    ("Straight Flush", [100, 8, 40, 4]),
    ("Four of a Kind", [60, 7, 30, 3]),
    ("Full House", [40, 4, 25, 2]),
    ("Flush", [35, 4, 15, 2]),
    ("Straight", [30, 4, 30, 3]),
    ("Three of a Kind", [30, 3, 20, 2]),
    ("Two Pair", [20, 2, 20, 1]),
    ("Pair", [10, 2, 15, 1]),
    ("High Card", [5, 1, 10, 1]),
];

/// RunWrapper's defaults (`balatro_wrappers.py:174-179`; `evaluate.make_env` and training keep them).
pub const R_BLIND: f64 = 1.0;
pub const R_ANTE: f64 = 1.0;
pub const R_WIN: f64 = 10.0;
pub const R_LOSS: f64 = -1.0;
pub const R_STEP: f64 = -0.02;
pub const R_TRUNCATION: f64 = 0.0;

/// `HandSummaryWrapper.SCORE_KEYS`.
pub const SCORE_KEYS: [&str; 5] = ["checks", "matches", "mismatch_random", "mismatch_view", "mismatch_unexplained"];

// ---------------------------------------------------------------- Python helpers

/// Python's `min(a, b)`: `a` unless `b < a`.
#[inline]
fn py_min(a: f64, b: f64) -> f64 {
    if b < a { b } else { a }
}

/// Python's `max(a, b)`: `a` unless `b > a`.
#[inline]
fn py_max(a: f64, b: f64) -> f64 {
    if b > a { b } else { a }
}

/// `_finite(x)`.
#[inline]
fn finite(x: f64) -> f64 {
    if x.is_finite() { x } else { 0.0 }
}

/// `_log_scale(x)` (42404f6 observation.py:297-301): `math.log2(1 + x)`, or `-math.log2(1 - x)` for negative x.
#[inline]
pub fn log_scale(x: f64) -> f64 {
    if x >= 0.0 { (1.0 + x).log2() } else { -(1.0 - x).log2() }
}

/// `int(x)` of a Python float as i64 (hands, discards, ante: small numbers; Python raises on inf/nan).
fn py_int_i64(x: f64) -> Result<i64, ObsError> {
    let v = py_int_from_f64_i128(x)?;
    i64::try_from(v).map_err(|_| ObsError::Unsupported(format!("int({x}) does not fit 64 bits")))
}

/// The blind slot of `st.blind_on_deck`, as ObsCompat stores it.
#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub enum Slot {
    Small,
    Big,
    Boss,
}

impl Slot {
    pub fn of(b: BlindSlot) -> Slot {
        match b {
            BlindSlot::Small => Slot::Small,
            BlindSlot::Big => Slot::Big,
            BlindSlot::Boss => Slot::Boss,
        }
    }

    pub fn name(self) -> &'static str {
        match self {
            Slot::Small => "Small",
            Slot::Big => "Big",
            Slot::Boss => "Boss",
        }
    }

    /// `_NEXT_BLIND`.
    fn next(self) -> Slot {
        match self {
            Slot::Small => Slot::Big,
            Slot::Big => Slot::Boss,
            Slot::Boss => Slot::Small,
        }
    }

    /// `_BOD_INDEX` (None → 0 is never written: `_rebuild` only writes a set `next_on_deck`).
    fn bod_index(self) -> usize {
        match self {
            Slot::Small => 1,
            Slot::Big => 2,
            Slot::Boss => 3,
        }
    }
}

/// `OUT_OF_ROUND`.
fn out_of_round(p: Phase) -> bool {
    matches!(p, Phase::RoundEval | Phase::Shop | Phase::PackOpening | Phase::BlindSelect)
}

/// `POST_ROUND`.
fn post_round_phase(p: Phase) -> bool {
    matches!(p, Phase::RoundEval | Phase::Shop | Phase::PackOpening)
}

// ---------------------------------------------------------------- ObsCompat

/// `_Record` (`obs_compat.py:117-125`). The run-start record (`Default`): hands 0, discards 0, no blind, chips 0.
#[derive(Clone, Debug, Default, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct Record {
    /// `BLIND_COLS` values (f32 values of the base row, held as Python floats).
    pub blind_cols: [f64; 9],
    pub blind_chips: f64,
    pub chips: f64,
    /// Python ints.
    pub hands_left: i64,
    pub discards_left: i64,
    /// Rule D (None: no round ended yet).
    pub next_on_deck: Option<Slot>,
    /// Rule A.
    pub after_boss: bool,
}

/// `_last_hand`: `(blind columns, blind chips, blind_on_deck)` of the last hand-play row.
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct LastHand {
    pub cols: [f64; 9],
    pub blind_chips: f64,
    pub on_deck: Option<Slot>,
}

/// `_prev`: `(phase, hands_left, discards_left)` of the previous out-of-round step.
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct Prev {
    pub phase: String,
    pub hands: i64,
    pub discards: i64,
}

/// `ObsCompat`'s fields (`obs_compat.py:175-182`). `enabled` is always True in the envs ported.
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ObsCompat {
    pub rec: Record,
    pub active: bool,
    pub post_round: bool,
    pub last_hand: Option<LastHand>,
    pub prev: Option<Prev>,
    pub rr: Option<f64>,
    pub rr_read: bool,
}

impl Default for ObsCompat {
    /// `ObsCompat()` calls `new_episode()` in its constructor.
    fn default() -> ObsCompat {
        let mut o = ObsCompat {
            rec: Record::default(),
            active: true,
            post_round: false,
            last_hand: None,
            prev: None,
            rr: None,
            rr_read: false,
        };
        o.new_episode();
        o
    }
}

impl ObsCompat {
    /// `new_episode()` (`obs_compat.py:175-182`).
    pub fn new_episode(&mut self) {
        self.rec = Record::default();
        self.active = true;
        self.post_round = false;
        self.last_hand = None;
        self.prev = None;
        self.rr = None;
        self.rr_read = false;
    }

    /// `apply(glob, game, prev_state, action_type)` (`obs_compat.py:199-236`), in place on the base `global`
    /// (reset: both None). `prev_state` is accepted for the frozen signature; the Python never reads it.
    pub fn apply(
        &mut self,
        glob: &mut [f32; D_GLOBAL],
        game: &Game,
        prev_state: Option<&StateSummary>,
        action_type: Option<u8>,
    ) -> Result<(), ObsError> {
        let _ = prev_state;
        let st = StateSummary::of(game); // game_state(game)
        let phase = st.phase;
        self.reroll_rule(glob, game, phase, action_type);
        if phase == Phase::SelectingHand {
            self.last_hand = Some(LastHand {
                cols: BLIND_COLS.map(|c| f64::from(glob[c])),
                blind_chips: st.blind_chips,
                on_deck: st.blind_on_deck.map(Slot::of),
            });
            self.post_round = false;
            self.prev = None;
            return Ok(());
        }
        if !out_of_round(phase) {
            self.prev = None;
            return Ok(());
        }
        let hands = py_int_i64(st.hands_left)?;
        let discards = py_int_i64(st.discards_left)?;
        if self.last_hand.is_none()
            && let Some(p) = &self.prev
            && action_type != Some(REDEEM_VOUCHER)
            && !(p.phase == "round_eval" && phase == Phase::Shop)
        {
            // H outside the refill (obs_compat.py:214-222).
            self.rec.hands_left += hands - p.hands;
            self.rec.discards_left += discards - p.discards;
        }
        self.prev = Some(Prev { phase: phase.name().to_owned(), hands, discards });
        if let Some(lh) = self.last_hand.take() {
            // The first out-of-round step after hand play: the round ended.
            self.rec = Record {
                blind_cols: lh.cols,
                blind_chips: lh.blind_chips,
                chips: finite(st.chips),
                hands_left: hands,
                discards_left: discards,
                next_on_deck: lh.on_deck.map(Slot::next),
                after_boss: lh.on_deck == Some(Slot::Boss),
            };
            self.active = true;
            self.post_round = true;
        }
        if phase == Phase::BlindSelect {
            self.post_round = false;
        }
        if !self.active {
            return Ok(());
        }
        self.rebuild(glob, phase, game)
    }

    /// `_reroll_rule` (`obs_compat.py:238-254`). The three fields `game.to_dict()` gives are read from the state
    /// directly (`snapshot.rs` writes them with `num`, which round-trips the f64 exactly).
    fn reroll_rule(&mut self, glob: &mut [f32; D_GLOBAL], game: &Game, phase: Phase, action_type: Option<u8>) {
        if phase == Phase::SelectingHand {
            if action_type == Some(SELECT_BLIND)
                || (matches!(action_type, Some(SELL_JOKER | USE_CONSUMABLE)) && self.rr_read)
            {
                let rr = &game.gs.round_resets;
                let cr = &game.gs.current_round;
                self.rr_read = true;
                self.rr = None;
                if rr.temp_reroll_cost.is_some() {
                    let cost = if cr.free_rerolls > 0.0 { 0.0 } else { rr.reroll_cost + cr.reroll_cost_increase };
                    self.rr = Some(cost / 10.0);
                }
            }
        } else if phase != Phase::GameOver {
            self.rr = None;
            self.rr_read = false;
        }
        if let Some(v) = self.rr
            && matches!(phase, Phase::SelectingHand | Phase::GameOver)
        {
            glob[REROLL_COL] = v as f32;
        }
        if phase == Phase::GameOver {
            self.rr = None;
            self.rr_read = false;
        }
    }

    /// `_rebuild` (`obs_compat.py:256-277`).
    fn rebuild(&self, v: &mut [f32; D_GLOBAL], phase: Phase, game: &Game) -> Result<(), ObsError> {
        let r = &self.rec;
        let (bc, chips) = (r.blind_chips, r.chips);
        v[13] = (r.hands_left as f64 / 10.0) as f32; // H
        v[14] = (r.discards_left as f64 / 10.0) as f32;
        for (c, x) in BLIND_COLS.iter().zip(r.blind_cols) {
            v[*c] = x as f32; // B
        }
        v[19] = log_scale(chips) as f32; // C
        v[20] = (py_min(chips / py_max(bc, 1.0), 10.0) / 10.0) as f32; // B, C
        let base = best_hand_base_score(v, game)?;
        v[226] = 0.0;
        if base > 0 && bc > 0.0 {
            v[226] = (py_min((base as f64).ln_1p() / bc.ln_1p(), 2.0) / 2.0) as f32;
        }
        v[234] = 0.0;
        if base > 0 && r.hands_left > 0 {
            let num = bc - chips;
            let prod = base * i128::from(r.hands_left);
            // `max(bc - chips, 0)` is the int 0 when bc - chips < 0: int / int true division; else float / int.
            let q = if 0.0 > num { py_truediv_i128(0, prod)? } else { num / prod as f64 };
            v[234] = (py_min(q, 5.0) / 5.0) as f32;
        }
        if self.post_round
            && let Some(nd) = r.next_on_deck
            && post_round_phase(phase)
        {
            for i in 0..4 {
                v[6 + i] = 0.0; // D
            }
            v[6 + nd.bod_index()] = 1.0;
            if r.after_boss {
                v[130] = 1.0; // A
                v[131] = 0.0;
                v[132] = 0.0;
            }
        }
        Ok(())
    }
}

/// `base_score_at(name, level)` (`obs_compat.py:101-104`), exact integers.
pub fn base_score_at(j: usize, level: i128) -> i128 {
    let [s_chips, s_mult, l_chips, l_mult] = HAND_BASE[j].1;
    (s_chips + l_chips * (level - 1)).max(0) * (s_mult + l_mult * (level - 1)).max(1)
}

/// `best_hand_base_score(v, game)` (`obs_compat.py:107-114`): the first set indicator of `v[211:223]` in
/// `HAND_ORDER`, at `int(game.hand_levels[name].level)`; 0 when none is set.
pub fn best_hand_base_score(v: &[f32; D_GLOBAL], game: &Game) -> Result<i128, ObsError> {
    for (j, h) in HandType::ALL.iter().enumerate() {
        if v[HAND_TYPE_COL + j] != 0.0 {
            let level = py_int_from_f64_i128(game.gs.hand(*h).level)?;
            // Python's ints are unbounded; |level| < 2^30 keeps the i128 product exact (chips and mult terms
            // below 2^37 each). Real levels are tiny; a larger one is reported, not wrapped.
            if level.unsigned_abs() >= 1u128 << 30 {
                return Err(ObsError::Unsupported(format!("hand level {level} past the exact i128 product")));
            }
            return Ok(base_score_at(j, level));
        }
    }
    Ok(0)
}

// ---------------------------------------------------------------- the [232] fix

/// `hide_in_base_obs` (`honest_view.py:82-96`) on the copy of `global` the wrapper hands out, in **every** phase:
/// with a face-down card in hand (`facing == "back"`), `[232]` = face-up debuffed / face-up cards (0.0 when none is
/// face up), int/int true division stored to f32; otherwise unchanged.
pub fn hide_in_base_obs(glob: &mut [f32; D_GLOBAL], game: &Game) {
    let hand = game.gs.areas.hand();
    if !hand.iter().any(|c| c.facing == Facing::Back) {
        return;
    }
    let (mut up, mut debuffed) = (0i128, 0i128);
    for c in hand.iter() {
        if c.facing != Facing::Back {
            up += 1;
            if c.debuff {
                debuffed += 1;
            }
        }
    }
    let share = if up > 0 { py_truediv_i128(debuffed, up).expect("nonzero, small") } else { 0.0 };
    glob[DEBUFFED_SHARE_COL] = share as f32;
}

// ---------------------------------------------------------------- RunWrapper

/// RunWrapper's carried fields (`balatro_wrappers.py:189-195`, reset `:232-242`).
#[derive(Clone, Debug, Default, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RunWrapperState {
    pub blinds: i64,
    pub max_ante: i64,
    pub prev_phase: String,
    pub won: bool,
    pub agent_steps: i64,
    /// `Counter` in first-seen order: `ActionType(t).name` → count. `run/action_counts` is `dict(...)` of it.
    pub action_counts: Vec<(String, i64)>,
}

impl RunWrapperState {
    /// `RunWrapper.reset` after the base reset: `_blinds = 0`, `_max_ante = cache.ante`,
    /// `_prev_phase = cache.phase`, `_won = False`, `_agent_steps = 0`, `_action_counts = Counter()`.
    pub fn reset(&mut self, game: &Game) {
        let st = StateSummary::of(game);
        // int(state.ante): the engine's ante is a small whole number (an inf/nan would raise in Python).
        let ante = py_int_i64(st.ante).expect("ante is finite");
        *self = RunWrapperState {
            blinds: 0,
            max_ante: ante,
            prev_phase: st.phase.name().to_owned(),
            won: false,
            agent_steps: 0,
            action_counts: Vec::new(),
        };
    }

    /// Before the base step on a table entry (not a dead end; `scripted` is never set in the envs ported):
    /// `_agent_steps += 1`, `_action_counts[ActionType(t).name] += 1` (`balatro_wrappers.py:275-277`).
    pub fn before_step(&mut self, entry: &TableEntry) {
        self.agent_steps += 1;
        let name = entry.type_name();
        if let Some(slot) = self.action_counts.iter_mut().find(|(k, _)| k == name) {
            slot.1 += 1;
        } else {
            self.action_counts.push((name.to_owned(), 1));
        }
    }

    /// `_episode_end_info(info, won)` (`balatro_wrappers.py:244-250`).
    fn episode_end_info(&self, info: &mut Info, won: bool) {
        info_set(info, "run/blinds_beaten", InfoValue::Int(i128::from(self.blinds)));
        info_set(info, "run/ante", InfoValue::Int(i128::from(self.max_ante)));
        info_set(info, "run/won", InfoValue::Bool(won));
        info_set(info, "run/agent_steps", InfoValue::Int(i128::from(self.agent_steps)));
        let counts = self.action_counts.iter().map(|(k, v)| (k.clone(), InfoValue::Int(i128::from(*v)))).collect();
        info_set(info, "run/action_counts", InfoValue::Map(counts));
    }

    /// After the base step (`balatro_wrappers.py:278-305`): the reward (`-0.02`, blind `+1`, ante `+1 x`, win `+10`
    /// / loss `-1`, truncation 0), the win check (`cache.won` = `game_state().won`), the episode-end `run/*` keys
    /// into `info`, `_prev_phase`. Returns `(reward, terminated, truncated)`.
    pub fn after_step(&mut self, game: &Game, terminated: bool, truncated: bool, info: &mut Info) -> (f64, bool, bool) {
        let st = StateSummary::of(game);
        let phase = st.phase;
        let ante = py_int_i64(st.ante).expect("ante is finite");
        let mut terminated = terminated;
        let mut reward = R_STEP;
        if self.prev_phase == "selecting_hand" && !matches!(phase, Phase::SelectingHand | Phase::GameOver) {
            self.blinds += 1;
            reward += R_BLIND;
        }
        if ante > self.max_ante {
            reward += R_ANTE * (ante - self.max_ante) as f64;
            self.max_ante = ante;
        }
        let won_now = st.won;
        if won_now && !terminated {
            terminated = true;
            self.won = true;
        }
        let won = self.won || won_now;
        if terminated {
            reward += if won { R_WIN } else { R_LOSS };
            self.episode_end_info(info, won);
        } else if truncated {
            reward += R_TRUNCATION;
            self.episode_end_info(info, won);
        }
        self.prev_phase = phase.name().to_owned();
        (reward, terminated, truncated)
    }

    /// The dead end (`a >= len(table)`, `balatro_wrappers.py:270-274`): reward `r_step`, `(terminated, truncated)`
    /// = `(False, True)` (the caller sets them), and `info` = `{"run/dead_end": record}` plus the episode-end keys
    /// with `won = False`. No `action_mask` key; no counter changes. `base` supplies the counters the record reads.
    pub fn dead_end(&mut self, game: &Game, action: usize, table_len: usize, base: &crate::env::BaseEnv) -> (f64, Info) {
        let mut info: Info = vec![("run/dead_end".to_owned(), dead_end_record(game, action, table_len, base))];
        self.episode_end_info(&mut info, false);
        (R_STEP, info)
    }
}

/// `_dead_end_record(action)` (`balatro_wrappers.py:252-267`), keys in Python's order.
pub fn dead_end_record(game: &Game, action: usize, table_len: usize, base: &crate::env::BaseEnv) -> InfoValue {
    let st = StateSummary::of(game);
    let gs = &game.gs;
    let int = |x: f64| InfoValue::Int(py_int_from_f64_i128(x).expect("finite counter"));
    let blind = match &gs.blind {
        None => "None".to_owned(),
        Some(b) => b.key.map_or("", |k| k.key()).to_owned(),
    };
    let keys = |cards: jackdaw_core::area::Cards<'_>| {
        InfoValue::List(cards.iter().map(|c| InfoValue::Str(c.center.key().to_owned())).collect())
    };
    InfoValue::Map(vec![
        ("action".into(), InfoValue::Int(action as i128)),
        ("table_len".into(), InfoValue::Int(table_len as i128)),
        ("phase".into(), InfoValue::Str(st.phase.name().to_owned())),
        ("ante".into(), int(st.ante)),
        ("blind_on_deck".into(), InfoValue::Str(st.blind_on_deck.map_or("None", |b| b.name()).to_owned())),
        ("blind".into(), InfoValue::Str(blind)),
        ("dollars".into(), int(st.dollars)),
        ("hand".into(), InfoValue::Int(gs.areas.hand().len() as i128)),
        ("hand_size".into(), int(st.hand_size)),
        ("jokers".into(), keys(gs.areas.jokers())),
        ("consumables".into(), keys(gs.areas.consumables())),
        ("shop".into(), InfoValue::Int(gs.areas.shop_jokers().len() as i128)),
        ("seed_prefix".into(), InfoValue::Str(base.seed_prefix.clone())),
        ("episode_count".into(), InfoValue::Int(i128::from(base.episode_count))),
        ("step_count".into(), InfoValue::Int(i128::from(base.step_count))),
    ])
}

// ---------------------------------------------------------------- the score check

/// HandSummaryWrapper's `score_check` counters (`hand_features.py:195`, `SCORE_KEYS` order).
#[derive(Clone, Debug, Default, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub struct ScoreCheck {
    pub checks: i64,
    pub matches: i64,
    pub mismatch_random: i64,
    pub mismatch_view: i64,
    pub mismatch_unexplained: i64,
}

impl ScoreCheck {
    /// The counters in `SCORE_KEYS` order.
    pub fn values(&self) -> [i64; 5] {
        [self.checks, self.matches, self.mismatch_random, self.mismatch_view, self.mismatch_unexplained]
    }
}

/// `_scored`: live-hand combo → `(low, high)`, in the bounds' order (a dict in Python: a repeated combo keeps
/// its first position and its last value; lookups here search from the end).
pub type Scored = Vec<(Vec<u32>, (i128, i128))>;

/// `_pending_check(a)`'s result: the predicted `(low, high)` and `honest_mismatch_reasons(cache)` read before
/// the step.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct PendingCheck {
    pub predicted: (i128, i128),
    pub reasons: Vec<String>,
}

/// `honest_mismatch_reasons(cache)` (`honest_view.py:167-176`), before the step: `"the_hook"` when the blind is
/// The Hook (`blind_name(key) == "The Hook"`, i.e. key `bl_hook`, the only one so named in `blinds.json`) and
/// not disabled; `"hidden"` when a card of `StateCache.hand` is face down (that hand is `()` outside hand play).
pub fn honest_mismatch_reasons(game: &Game) -> Vec<String> {
    let gs = &game.gs;
    let mut reasons = Vec::new();
    if let Some(b) = &gs.blind
        && b.key.is_some_and(|k| k.key() == "bl_hook")
        && !b.disabled
    {
        reasons.push("the_hook".to_owned());
    }
    if gs.phase == Phase::SelectingHand && gs.areas.hand().iter().any(|c| c.facing == Facing::Back) {
        reasons.push("hidden".to_owned());
    }
    reasons
}

/// `_pending_check(action)` (`hand_features.py:266-283`), before the step: None unless `_scored` is non-empty,
/// `action < len(table)`, `table[action]` is a PlayHand and its combo is a key of `_scored`.
pub fn pending_check(scored: &Scored, table: &[TableEntry], action: usize, game: &Game) -> Option<PendingCheck> {
    if scored.is_empty() || action >= table.len() {
        return None;
    }
    let fa = &table[action];
    if fa.action_type != PLAY_HAND {
        return None;
    }
    let combo: &[u32] = fa.cards.as_deref().unwrap_or(&[]);
    let (_, predicted) = scored.iter().rev().find(|(k, _)| k.as_slice() == combo)?;
    Some(PendingCheck { predicted: *predicted, reasons: honest_mismatch_reasons(game) })
}

/// `_record_check(pending, info)` after the step (`hand_features.py:285-304`, honest branch): nothing when
/// `game.last_score` is None; else `checks += 1`, then `actual = int(last_score.total)` (which can raise after the
/// count), the match or mismatch counter, `info["score/last"] = ((low, high), actual, ",".join(reasons))` and the
/// five counters.
pub fn record_check(pending: &PendingCheck, game: &Game, sc: &mut ScoreCheck, info: &mut Info) -> Result<(), ObsError> {
    let Some(result) = &game.gs.sim.last_score else {
        return Ok(());
    };
    sc.checks += 1;
    let actual = py_int_from_f64_i128(result.total)?;
    let (low, high) = pending.predicted;
    if low <= actual && actual <= high {
        sc.matches += 1;
    } else if !pending.reasons.is_empty() {
        sc.mismatch_view += 1;
    } else {
        sc.mismatch_unexplained += 1;
    }
    let last = InfoValue::Tuple(vec![
        InfoValue::Tuple(vec![InfoValue::Int(low), InfoValue::Int(high)]),
        InfoValue::Int(actual),
        InfoValue::Str(pending.reasons.join(",")),
    ]);
    info_set(info, "score/last", last);
    score_counters_info(sc, info);
    Ok(())
}

/// The five `score/*` counters into `info` in `SCORE_KEYS` order (`hand_features.py:301-302`, `:325-327`).
pub fn score_counters_info(sc: &ScoreCheck, info: &mut Info) {
    for (k, v) in SCORE_KEYS.iter().zip(sc.values()) {
        info_set(info, &format!("score/{k}"), InfoValue::Int(i128::from(v)));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn hand_base_order_is_handtype_all() {
        for (j, h) in HandType::ALL.iter().enumerate() {
            assert_eq!(HAND_BASE[j].0, h.name());
        }
    }

    #[test]
    fn base_score_at_levels() {
        // Pair level 1: 10 * 2; level 3: (10 + 30) * (2 + 2).
        assert_eq!(base_score_at(10, 1), 20);
        assert_eq!(base_score_at(10, 3), 160);
        // Level 0 and below: chips floored at 0, mult at 1 (High Card level 0: max(0, 5-10) * max(1, 1-1) = 0;
        // Flush Five level 0: max(0, 160-50) * max(1, 16-3) = 1430; level -10: 0 * max(1, 16-33) = 0).
        assert_eq!(base_score_at(11, 0), 0);
        assert_eq!(base_score_at(0, 0), 1430);
        assert_eq!(base_score_at(0, -10), 0);
    }

    #[test]
    fn py_min_max_first_argument_semantics() {
        assert_eq!(py_max(f64::NAN, 1.0).is_nan(), true);
        assert_eq!(py_max(1.0, f64::NAN), 1.0);
        assert_eq!(py_min(-0.0, 0.0).to_bits(), (-0.0f64).to_bits());
        assert_eq!(py_max(-0.0, 0.0).to_bits(), (-0.0f64).to_bits());
        assert_eq!(py_min(12.0, 10.0), 10.0);
    }

    #[test]
    fn log_scale_branches() {
        assert_eq!(log_scale(0.0), 0.0);
        assert_eq!(log_scale(1.0), 1.0);
        assert_eq!(log_scale(-1.0), -1.0);
        assert_eq!(log_scale(3.0), 2.0);
    }

    #[test]
    fn action_counts_first_seen_order() {
        let mut r = RunWrapperState::default();
        for t in [2u8, 0, 1, 0, 2] {
            r.before_step(&TableEntry::new(t, None, None));
        }
        assert_eq!(
            r.action_counts,
            vec![("SelectBlind".into(), 2), ("PlayHand".into(), 2), ("Discard".into(), 1)]
        );
        assert_eq!(r.agent_steps, 5);
    }

    #[test]
    fn scored_lookup_keeps_the_last_value() {
        let game = crate::engine::new_run("b_red", 1, "785001").unwrap();
        let scored: Scored = vec![(vec![0, 1], (1, 2)), (vec![0, 1], (3, 4))];
        let table = vec![TableEntry::new(0, None, Some(vec![0, 1]))];
        let p = pending_check(&scored, &table, 0, &game).unwrap();
        assert_eq!(p.predicted, (3, 4));
        assert!(pending_check(&scored, &table, 1, &game).is_none());
        assert!(pending_check(&Vec::new(), &table, 0, &game).is_none());
        let discard = vec![TableEntry::new(1, None, Some(vec![0, 1]))];
        assert!(pending_check(&scored, &discard, 0, &game).is_none());
    }

    #[test]
    fn score_info_order_and_types() {
        let game = crate::engine::new_run("b_red", 1, "785001").unwrap();
        // No play yet: last_score is None, nothing is written or counted.
        let mut sc = ScoreCheck::default();
        let mut info = Info::new();
        record_check(&PendingCheck { predicted: (1, 2), reasons: vec![] }, &game, &mut sc, &mut info).unwrap();
        assert!(info.is_empty());
        assert_eq!(sc, ScoreCheck::default());
        score_counters_info(&sc, &mut info);
        let keys: Vec<&str> = info.iter().map(|(k, _)| k.as_str()).collect();
        assert_eq!(
            keys,
            ["score/checks", "score/matches", "score/mismatch_random", "score/mismatch_view", "score/mismatch_unexplained"]
        );
    }

    #[test]
    fn new_episode_is_the_run_start_record() {
        let o = ObsCompat::default();
        assert!(o.active && !o.post_round && o.last_hand.is_none() && o.prev.is_none() && o.rr.is_none() && !o.rr_read);
        assert_eq!(o.rec, Record::default());
    }
}
