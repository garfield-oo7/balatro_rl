//! Two-Oracle 0.0 ULP Differential Parity & Adversarial Fuzzing Harness
//! for the Deep Scoring/Discard Engine Redesign (`perf-jackdaw-fast-scorer`).
//!
//! # Plugging in Pillars 1, 2, 3 (`rust-builder`)
//!
//! 1. **Pillar 1 (`MiniCard` + bitmask hand eval) & Pillar 2 (`CompiledJoker` `FastScorer`):**
//!    Implement [`FastScorerHook`] on your fast scorer type and point [`active_hook`] at it (or add
//!    a test calling `run_oracle_b_all(&MyFastScorer)`). Every trial compares your implementation
//!    against unmodified `jackdaw-core` (`get_poker_hand_info`, `score_play_only`, and
//!    `score_play_with_plan`) asserting **0.0 ULP** (`f64::to_bits()`) identity across:
//!    - `oracle_b_all_150_jokers_individual` (all 150 joker centers individually + Blueprint/Brainstorm)
//!    - `oracle_b_curated_ulp_traps` (every subtle edge case in `/tmp/perf_jackdaw_diag/ulp_edge_cases.md`)
//!    - `oracle_b_fuzz_50000_multijoker` (50,000 deterministic randomized multi-joker/boss/modifier trials)
//!
//! 2. **Pillar 3 (`DiscardBatchScorer` / end-to-end `NativeEnv`):**
//!    Run `oracle_a_real_24576_replay`, which replays all 24,576 real Step-0, 100M, and Shop-Stress
//!    transitions from `/tmp/perf_detour_bench/inputs_{0,100m,stress}.json` through `NativeVecEnv`
//!    and verifies **100% bit-exact SHA-256** identity on all 18 observation & action-mask slabs
//!    (`menu_discard`, `menu_discard_ratio`, `menu`, `menu_high`, `menu_hidden`, `hand_summary`,
//!    `global`, `hand_card`, `joker`, `consumable`, `shop_item`, `pack_card`, `entity_counts`,
//!    `shop_base`, `shop_cards`, `shop_refs`, `v3`, `masks`) plus rewards/dones/info.
//!
//! # Running
//! ```bash
//! cd native/crates/balatro_native
//! CARGO_TARGET_DIR=/tmp/perf_jackdaw_target_oracle PATH="$HOME/.cargo/bin:$PATH" CARGO_BUILD_JOBS=4 \
//!   cargo test --test fast_scorer_parity -- --nocapture
//! ```

use std::collections::{BTreeMap, BTreeSet, HashSet};
use std::path::Path;
use std::time::Instant;

use balatro_native::bounds::{Scorer, score_bounds_v2};
use balatro_native::combos::{card_key, keep_sets_v2, structural_combos_v2};
use balatro_native::discard::{DiscardsLeftMemo, best_low_v2, compute_discard_menu_v2};
use balatro_native::native::{EnvConfig, NativeEnv, RewardMode};
use balatro_native::nprng::NpRng;
use balatro_native::public::{self, ObsVersion};
use balatro_native::pyint::PyInt;
use balatro_native::types::{ACTIONS_V3, SHOP_BASE_WIDTH_V3, SHOP_REF_WIDTH_V3, TableEntry, View};
use balatro_native::vector::NativeVecEnv;
use jackdaw_core::action::Action;
use jackdaw_core::area::AreaId;
use jackdaw_core::card::{Card, CostContext, EditionKind, Extra, ExtraVal, Facing, OptF64, Rank, Seal, Suit};
use jackdaw_core::debug::{AddKey, AddSpec, SetField};
use jackdaw_core::game::{Game, StepError};
use jackdaw_core::hand_eval::{EvalFlags, HandType, get_poker_hand_info};
use jackdaw_core::rng::RollBound;
use jackdaw_core::run::RunSpec;
use jackdaw_core::state::{LastScore, LuaValue};
use jackdaw_data::{BLINDS, BlindId, CENTERS, CenterId, CenterSet, blinds, center_by_key, centers};
use sha2::{Digest, Sha256};

// =================================================================================================
// API Contract / Hook Point for `rust-builder`
// =================================================================================================

/// Pillar 1 output contract: minimal poker-hand evaluation result matching `jackdaw-core`'s
/// `get_poker_hand_info` / `HandSummary`.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct FastHandEval {
    /// Best poker hand (`None` iff played slice is empty).
    pub hand_type: Option<HandType>,
    /// 12-bit containment mask (`1 << hand.index()`), including Lua downgrades.
    pub poker_hands_mask: u16,
    /// Bitmask over `0..played.len()` of cards in the primary scoring group
    /// (before adding Stone cards or Splash).
    pub scoring_mask: u8,
}

/// Differential parity hook for Pillars 1 & 2.
///
/// `rust-builder` plugs in Pillar 1 (`MiniCard` + bitmask hand eval) via `eval_hand_trial` and
/// Pillar 2 (`CompiledJoker` `FastScorer`) via `fast_score_trial`, leaving the ground-truth
/// `jackdaw-core` oracle untouched.
pub trait FastScorerHook {
    /// Pillar 1 hook: evaluate played cards at ascending hand positions `sorted_combo` (`1..=5`).
    fn eval_hand_trial(&self, game: &Game, sorted_combo: &[usize]) -> FastHandEval;

    /// Pillar 2 hook: score a single trial play (`sorted_combo` = ascending distinct hand indices
    /// `1..=5`), respecting `game.gs.rng.bound()` (`None` / `Some(RollBound::Low)` /
    /// `Some(RollBound::High)`). Must match unmodified `jackdaw-core` at 0.0 ULP.
    fn fast_score_trial(&self, game: &Game, sorted_combo: &[usize]) -> Result<LastScore, StepError>;
}

/// Baseline reference implementation using unmodified `jackdaw-core` (`get_poker_hand_info` +
/// `score_play_with_plan` / `score_play_only`). Verifies the harness itself compiles and passes
/// 0 / 50,000 diffs on the baseline checkout.
pub struct JackdawBaselineScorer;

impl FastScorerHook for JackdawBaselineScorer {
    fn eval_hand_trial(&self, game: &Game, sorted_combo: &[usize]) -> FastHandEval {
        let hand = game.gs.areas.hand();
        let eval_cards = game.eval_cards(sorted_combo.iter().map(|&i| &hand[i]));
        let info = get_poker_hand_info(&eval_cards, game.eval_flags());
        let mut scoring_mask = 0u8;
        for &idx in info.scoring.as_slice() {
            scoring_mask |= 1u8 << idx;
        }
        let mut poker_hands_mask = 0u16;
        for h in HandType::ALL {
            if info.poker_hands.contains(h) {
                poker_hands_mask |= 1u16 << h.index();
            }
        }
        FastHandEval { hand_type: info.hand, poker_hands_mask, scoring_mask }
    }

    fn fast_score_trial(&self, game: &Game, sorted_combo: &[usize]) -> Result<LastScore, StepError> {
        let mut g = game.clone();
        let plan = g.score_plan_prepared();
        if let Some(res) = g.score_play_with_plan(&plan, sorted_combo) {
            return res;
        }
        g.score_play_only_with_plan(&plan, sorted_combo)
    }
}

/// Pillar 2 hook: uses `balatro_native::fast_scorer::eval_hand_mini_from_game` for `eval_hand_trial`
/// and `balatro_native::fast_scorer::fast_score_trial_checked` (per-step `CompiledBoard` +
/// `[CompiledJoker; 16]` zero-mutation scorer with exact fail-closed fallback) for `fast_score_trial`.
pub struct Pillar2Scorer;

static P2_HITS: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);
static P2_FALLBACKS: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);

impl FastScorerHook for Pillar2Scorer {
    fn eval_hand_trial(&self, game: &Game, sorted_combo: &[usize]) -> FastHandEval {
        let e = balatro_native::fast_scorer::eval_hand_mini_from_game(game, sorted_combo);
        FastHandEval {
            hand_type: e.hand_type,
            poker_hands_mask: e.poker_hands_mask,
            scoring_mask: e.scoring_mask,
        }
    }

    fn fast_score_trial(&self, game: &Game, sorted_combo: &[usize]) -> Result<LastScore, StepError> {
        let (res, reject) = balatro_native::fast_scorer::fast_score_trial_checked(game, sorted_combo);
        if reject.is_none() {
            P2_HITS.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
        } else {
            P2_FALLBACKS.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
        }
        res
    }
}

/// Active hook tested by Oracle B.
fn active_hook() -> impl FastScorerHook {
    Pillar2Scorer
}

// =================================================================================================
// Ground-Truth Reference Oracle (Unmodified `jackdaw-core`)
// =================================================================================================

fn reference_eval_hand(game: &Game, sorted_combo: &[usize]) -> FastHandEval {
    let hand = game.gs.areas.hand();
    let eval_cards = game.eval_cards(sorted_combo.iter().map(|&i| &hand[i]));
    let flags: EvalFlags = game.eval_flags();
    let info = get_poker_hand_info(&eval_cards, flags);
    let mut scoring_mask = 0u8;
    for &idx in info.scoring.as_slice() {
        scoring_mask |= 1u8 << idx;
    }
    let mut poker_hands_mask = 0u16;
    for h in HandType::ALL {
        if info.poker_hands.contains(h) {
            poker_hands_mask |= 1u16 << h.index();
        }
    }
    FastHandEval { hand_type: info.hand, poker_hands_mask, scoring_mask }
}

/// Ground-truth scorer: runs `score_play_only` on a fresh clone (and cross-checks against
/// `score_play_with_plan` whenever eligible, plus optional full `step_in_place(&Action::PlayHand)`).
fn reference_score_trial(
    game: &Game,
    sorted_combo: &[usize],
    verify_full_step: bool,
) -> Result<LastScore, StepError> {
    let mut g_only = game.clone();
    let want = g_only.score_play_only(sorted_combo)?;

    // Cross-check `score_play_with_plan` (zero-clone undo path) + state preservation whenever eligible.
    let mut g_plan = game.clone();
    let plan = g_plan.score_plan_prepared();
    if let Some(plan_res) = g_plan.score_play_with_plan(&plan, sorted_combo) {
        let got_plan = plan_res?;
        assert_last_score_bit_exact(&got_plan, &want, "ref score_play_with_plan vs score_play_only");
    }

    if verify_full_step {
        let mut g_step = game.clone();
        g_step.step_in_place(&Action::PlayHand(sorted_combo.to_vec()))?;
        let step_score = g_step.gs.sim.last_score.expect("step_in_place recorded no last_score");
        assert_last_score_bit_exact(&want, &step_score, "ref score_play_only vs full step_in_place");
    }
    Ok(want)
}

fn assert_last_score_bit_exact(got: &LastScore, want: &LastScore, ctx: &str) {
    assert_eq!(got.hand_type, want.hand_type, "{ctx}: hand_type mismatch");
    assert_eq!(
        got.chips.to_bits(),
        want.chips.to_bits(),
        "{ctx}: chips bit mismatch: got={} ({:#018x}) want={} ({:#018x})",
        got.chips,
        got.chips.to_bits(),
        want.chips,
        want.chips.to_bits()
    );
    assert_eq!(
        got.mult.to_bits(),
        want.mult.to_bits(),
        "{ctx}: mult bit mismatch: got={} ({:#018x}) want={} ({:#018x})",
        got.mult,
        got.mult.to_bits(),
        want.mult,
        want.mult.to_bits()
    );
    assert_eq!(
        got.total.to_bits(),
        want.total.to_bits(),
        "{ctx}: total bit mismatch: got={} ({:#018x}) want={} ({:#018x})",
        got.total,
        got.total.to_bits(),
        want.total,
        want.total.to_bits()
    );
    assert_eq!(
        got.dollars.to_bits(),
        want.dollars.to_bits(),
        "{ctx}: dollars bit mismatch: got={} ({:#018x}) want={} ({:#018x})",
        got.dollars,
        got.dollars.to_bits(),
        want.dollars,
        want.dollars.to_bits()
    );
    assert_eq!(got.debuffed, want.debuffed, "{ctx}: debuffed mismatch");
}

fn describe_game(game: &Game, combo: &[usize]) -> String {
    let jokers: Vec<&str> = game.gs.areas.jokers().iter().map(|j| j.center.key()).collect();
    let blind = game.gs.blind.as_ref().map(|b| (b.key.map_or("none", |k| k.key()), b.disabled));
    format!(
        "back={} blind={blind:?} bound={:?} prob={} dollars={} hl={} dl={} hand_len={} combo={combo:?} jokers={jokers:?}",
        game.gs.back.key(),
        game.gs.rng.bound(),
        game.gs.probabilities_normal,
        game.gs.dollars,
        game.gs.current_round.hands_left,
        game.gs.current_round.discards_left,
        game.gs.areas.hand().len(),
    )
}

fn check_trial<H: FastScorerHook>(
    hook: &H,
    game: &Game,
    sorted_combo: &[usize],
    verify_full_step: bool,
    label: &str,
) {
    let want_eval = reference_eval_hand(game, sorted_combo);
    let got_eval = hook.eval_hand_trial(game, sorted_combo);
    if got_eval != want_eval {
        panic!(
            "[{label}] Pillar 1 eval_hand_trial DIFF!\n  got:  {got_eval:?}\n  want: {want_eval:?}\n  state: {}",
            describe_game(game, sorted_combo)
        );
    }

    let want_score = reference_score_trial(game, sorted_combo, verify_full_step);
    let got_score = hook.fast_score_trial(game, sorted_combo);
    match (got_score, want_score) {
        (Ok(g), Ok(w)) => {
            if g.hand_type != w.hand_type
                || g.chips.to_bits() != w.chips.to_bits()
                || g.mult.to_bits() != w.mult.to_bits()
                || g.total.to_bits() != w.total.to_bits()
                || g.dollars.to_bits() != w.dollars.to_bits()
                || g.debuffed != w.debuffed
            {
                panic!(
                    "[{label}] Pillar 2 fast_score_trial 0.0 ULP DIFF!\n  got:  {g:?}\n  want: {w:?}\n  state: {}",
                    describe_game(game, sorted_combo)
                );
            }
        }
        (Err(_), Err(_)) => {}
        (g, w) => {
            panic!(
                "[{label}] Pillar 2 Result mismatch!\n  got:  {g:?}\n  want: {w:?}\n  state: {}",
                describe_game(game, sorted_combo)
            );
        }
    }
}

// =================================================================================================
// Deterministic SplitMix64 PRNG & Synthetic Game Builder Helpers
// =================================================================================================

#[derive(Clone, Copy)]
struct SplitMix64(u64);

impl SplitMix64 {
    fn new(seed: u64) -> Self {
        Self(seed)
    }

    #[inline]
    fn next_u64(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }

    #[inline]
    fn range(&mut self, n: usize) -> usize {
        (self.next_u64() as usize) % n
    }

    #[inline]
    fn chance(&mut self, num: u64, den: u64) -> bool {
        (self.next_u64() % den) < num
    }

    fn pick<'a, T>(&mut self, slice: &'a [T]) -> &'a T {
        &slice[self.range(slice.len())]
    }
}

fn all_joker_centers() -> Vec<CenterId> {
    CENTERS
        .iter()
        .enumerate()
        .filter(|(_, c)| c.set == CenterSet::Joker)
        .map(|(i, _)| CenterId(i as u16))
        .collect()
}

fn all_blind_ids() -> Vec<BlindId> {
    (0..BLINDS.len()).map(|i| BlindId(i as u8)).collect()
}

const ENHANCEMENTS: [CenterId; 9] = [
    centers::C_BASE,
    centers::M_BONUS,
    centers::M_MULT,
    centers::M_WILD,
    centers::M_GLASS,
    centers::M_STEEL,
    centers::M_STONE,
    centers::M_GOLD,
    centers::M_LUCKY,
];

const EDITIONS: [Option<EditionKind>; 5] = [
    None,
    Some(EditionKind::Foil),
    Some(EditionKind::Holo),
    Some(EditionKind::Polychrome),
    Some(EditionKind::Negative),
];

const SEALS: [Option<Seal>; 5] = [None, Some(Seal::Red), Some(Seal::Blue), Some(Seal::Gold), Some(Seal::Purple)];

const PLANETS: [CenterId; 12] = [
    centers::C_PLUTO,
    centers::C_MERCURY,
    centers::C_URANUS,
    centers::C_VENUS,
    centers::C_SATURN,
    centers::C_JUPITER,
    centers::C_EARTH,
    centers::C_MARS,
    centers::C_NEPTUNE,
    centers::C_PLANET_X,
    centers::C_CERES,
    centers::C_ERIS,
];

/// High-interaction jokers boosted during multi-joker fuzzing.
const PRIORITY_JOKERS: &[&str] = &[
    "j_blueprint",
    "j_brainstorm",
    "j_splash",
    "j_four_fingers",
    "j_shortcut",
    "j_smeared",
    "j_pareidolia",
    "j_raised_fist",
    "j_baron",
    "j_mime",
    "j_shoot_the_moon",
    "j_photograph",
    "j_hanging_chad",
    "j_dusk",
    "j_selzer",
    "j_hack",
    "j_sock_and_buskin",
    "j_baseball",
    "j_oops",
    "j_vampire",
    "j_midas_mask",
    "j_hiker",
    "j_lucky_cat",
    "j_bull",
    "j_bootstraps",
    "j_blackboard",
    "j_flower_pot",
    "j_seeing_double",
    "j_bloodstone",
    "j_space",
    "j_misprint",
    "j_8_ball",
    "j_business",
    "j_reserved_parking",
    "j_obelisk",
    "j_ride_the_bus",
    "j_green_joker",
    "j_square",
    "j_runner",
    "j_trousers",
    "j_wee",
    "j_dna",
    "j_matador",
    "j_loyalty_card",
    "j_supernova",
    "j_card_sharp",
    "j_acrobat",
    "j_steel_joker",
    "j_stone",
    "j_stencil",
    "j_swashbuckler",
    "j_drivers_license",
    "j_throwback",
    "j_fibonacci",
    "j_even_steven",
    "j_odd_todd",
    "j_scholar",
    "j_walkie_talkie",
    "j_ancient",
    "j_idol",
    "j_triboulet",
    "j_arrowhead",
    "j_onyx_agate",
    "j_rough_gem",
    "j_ticket",
    "j_scary_face",
    "j_smiley",
    "j_greedy_joker",
    "j_lusty_joker",
    "j_wrathful_joker",
    "j_gluttenous_joker",
    "j_half",
    "j_banner",
    "j_mystic_summit",
    "j_abstract",
    "j_blue_joker",
    "j_erosion",
    "j_stuntman",
    "j_fortune_teller",
    "j_constellation",
    "j_hologram",
    "j_campfire",
    "j_glass",
    "j_caino",
    "j_yorick",
    "j_hit_the_road",
    "j_ramen",
    "j_todo_list",
];

fn make_playing_card(
    sort_id: u32,
    suit: Suit,
    rank: Rank,
    enhancement: CenterId,
    edition: Option<EditionKind>,
    seal: Option<Seal>,
    perma_bonus: f64,
    debuff: bool,
    played_this_ante: bool,
) -> Card {
    let front = jackdaw_core::card::Base::front_for(suit, rank);
    let mut c = Card::new(sort_id, enhancement, Some(front), 0.0, &CostContext::default());
    if let Some(ed) = edition {
        c.set_edition(Some(ed), &CostContext::default());
    }
    c.seal = seal;
    c.ability.perma_bonus = perma_bonus;
    c.debuff = debuff;
    c.ability.played_this_ante = played_this_ante;
    c
}

/// Mutate dynamic scaling fields on a newly added joker so scaling jokers are actively non-zero.
fn randomize_joker_scaling(j: &mut Card, rng: &mut SplitMix64) {
    match j.center.key() {
        "j_ride_the_bus" | "j_green_joker" | "j_trousers" | "j_ceremonial" | "j_red_card" | "j_flash" => {
            j.ability.mult = (rng.range(25) as f64) * 2.0;
        }
        "j_popcorn" => {
            j.ability.mult = [4.0, 8.0, 12.0, 16.0, 20.0][rng.range(5)];
        }
        "j_obelisk" | "j_vampire" | "j_lucky_cat" | "j_constellation" | "j_hologram" | "j_campfire" | "j_glass"
        | "j_hit_the_road" | "j_yorick" => {
            j.ability.x_mult = 1.0 + (rng.range(16) as f64) * 0.25;
        }
        "j_ramen" => {
            j.ability.x_mult = 1.05 + (rng.range(20) as f64) * 0.05;
        }
        "j_caino" => {
            j.ability.caino_xmult = OptF64::some(1.0 + (rng.range(8) as f64));
        }
        "j_square" | "j_runner" | "j_wee" | "j_castle" => {
            let v = (rng.range(15) as f64) * 8.0;
            if let Some(t) = j.ability.extra.table_mut() {
                t.set("chips", ExtraVal::Num(v));
            }
        }
        "j_ice_cream" => {
            let v = [5.0, 20.0, 50.0, 85.0, 100.0][rng.range(5)];
            if let Some(t) = j.ability.extra.table_mut() {
                t.set("chips", ExtraVal::Num(v));
            }
        }
        "j_selzer" => {
            j.ability.extra = Extra::Num(1.0 + rng.range(10) as f64);
        }
        "j_todo_list" => {
            j.ability.to_do_poker_hand = Some(*rng.pick(&HandType::ALL));
        }
        "j_loyalty_card" => {
            j.ability.hands_played_at_create = rng.range(6) as f64;
        }
        _ => {}
    }
    j.sell_cost = 1.0 + rng.range(12) as f64;
}

/// Start a fresh `SelectingHand` run with `back` and `seed`.
fn fresh_selecting_hand(back: CenterId, seed: &str) -> Game {
    let spec = RunSpec { back, stake: 1, seed: seed.to_owned(), challenge: None };
    let mut g = Game::new_run(&spec).unwrap();
    g.step(&Action::SelectBlind).unwrap();
    g
}

/// Set the blind on a `SelectingHand` game cleanly (matching Scorer rules for Hook/Bell) and apply
/// card debuffs via snapshot or direct `BlindState` setup.
fn configure_blind(g: &mut Game, blind_id: BlindId, disabled: bool, rng: &mut SplitMix64) {
    let key = blind_id.key();
    let proto = blind_id.get();
    let is_boss = proto.boss.is_some();
    if let Some(b) = g.gs.blind.as_mut() {
        b.key = Some(blind_id);
        b.boss = is_boss;
        b.mult = proto.mult;
        b.dollars = proto.dollars;
        b.disabled = disabled || key == "bl_hook"; // Scorer disables The Hook on scoring boards
        b.triggered = false;
        b.eye_hands.clear();
        b.mouth_hand = None;
        if !b.disabled {
            if key == "bl_eye" && rng.chance(2, 3) {
                let n = 1 + rng.range(3);
                for _ in 0..n {
                    let h = *rng.pick(&HandType::ALL);
                    if !b.eye_hands.contains(&h) {
                        b.eye_hands.push(h);
                    }
                }
            }
            if key == "bl_mouth" && rng.chance(2, 3) {
                b.mouth_hand = Some(*rng.pick(&HandType::ALL));
            }
        }
    }
    // Re-apply boss card debuffs cleanly by round-tripping debuff rules if active.
    if !disabled {
        let pareidolia = g.has_joker_center(centers::J_PAREIDOLIA);
        let smeared = g.has_joker_center(centers::J_SMEARED);
        let debuff_suit = match key {
            "bl_club" => Some(Suit::Clubs),
            "bl_goad" => Some(Suit::Spades),
            "bl_window" => Some(Suit::Diamonds),
            "bl_head" => Some(Suit::Hearts),
            _ => None,
        };
        let debuff_face = key == "bl_plant";
        let debuff_pillar = key == "bl_pillar";
        let debuff_leaf = key == "bl_final_leaf";
        for area in [AreaId::Hand, AreaId::Deck] {
            g.gs.areas.get_mut(area).for_each(|c| {
                let mut hit = c.debuff;
                if let Some(s) = debuff_suit {
                    hit |= c.is_suit(s, true, false, smeared) == Some(true);
                }
                if debuff_face {
                    hit |= c.is_face(true, pareidolia);
                }
                if debuff_pillar && c.ability.played_this_ante {
                    hit = true;
                }
                if debuff_leaf {
                    hit = true;
                }
                c.debuff = hit;
            });
        }
        if key == "bl_final_heart" && !g.gs.areas.jokers().is_empty() {
            let pick = rng.range(g.gs.areas.jokers().len());
            g.gs.areas.jokers_mut()[pick].debuff = true;
        }
    }
    if key == "bl_final_bell" {
        g.debug_clear_forced_selection();
    }
}

/// Replace `AreaId::Hand` with `cards` (keeping valid `sort_id`s, advancing `next_sort_id`, and
/// zeroing stale highlights).
fn set_hand_cards(g: &mut Game, cards: Vec<Card>) {
    g.rt.highlighted.clear();
    while !g.gs.areas.hand().is_empty() {
        g.gs.areas.remove(AreaId::Hand, 0);
    }
    for c in cards {
        if c.sort_id >= g.gs.sim.next_sort_id {
            g.gs.sim.next_sort_id = c.sort_id + 1;
        }
        g.gs.areas.emplace(AreaId::Hand, c, false, false);
    }
}

/// Pick a valid sorted combo of `1..=min(5, hand_len)` distinct hand indices.
fn random_sorted_combo(rng: &mut SplitMix64, hand_len: usize) -> Vec<usize> {
    let max_k = hand_len.min(5);
    let k = 1 + rng.range(max_k);
    let mut pool: Vec<usize> = (0..hand_len).collect();
    let mut out = Vec::with_capacity(k);
    for _ in 0..k {
        let i = rng.range(pool.len());
        out.push(pool.swap_remove(i));
    }
    out.sort_unstable();
    out
}

/// Add a joker cleanly via `debug_add` and return its index in `areas.jokers()`.
fn add_joker_with_mods(
    g: &mut Game,
    center: CenterId,
    edition: Option<EditionKind>,
    debuff: bool,
    rng: &mut SplitMix64,
) -> usize {
    // Ensure enough joker slots for large combos (up to 8 jokers).
    if (g.gs.areas.jokers().len() as f64) >= g.gs.joker_slots {
        g.gs.joker_slots = (g.gs.areas.jokers().len() + 2) as f64;
    }
    let mut spec = AddSpec::new(AddKey::Joker(center));
    spec.edition = edition;
    g.debug_add(&spec).unwrap();
    let idx = g.gs.areas.jokers().len() - 1;
    let j = &mut g.gs.areas.jokers_mut()[idx];
    randomize_joker_scaling(j, rng);
    j.debuff = debuff;
    idx
}

// =================================================================================================
// ORACLE B1: Exhaustive Sweep Over ALL 150 Joker Centers Individually (+ Blueprint / Brainstorm)
// =================================================================================================

#[test]
fn oracle_b_all_150_jokers_individual() {
    let hook = active_hook();
    let jokers = all_joker_centers();
    assert_eq!(jokers.len(), 150, "expected all 150 joker centers");

    let mut rng = SplitMix64::new(0x150_0000_BA1A_7001);
    let t0 = Instant::now();
    let mut trials = 0usize;

    // 5 rich hand templates covering: Pair/2Pair/FullHouse/Straight/Flush/Face/2/4/6/8/10/Ace/Stone/Wild/Steel/Glass/Lucky
    let build_hand = |variant: usize, base_sid: u32| -> Vec<Card> {
        match variant {
            0 => vec![
                // Face + Ace + 2 + 8 + Stone + Steel King + Queen + low 3
                make_playing_card(base_sid + 1, Suit::Hearts, Rank::Ace, centers::M_LUCKY, Some(EditionKind::Foil), Some(Seal::Red), 10.0, false, false),
                make_playing_card(base_sid + 2, Suit::Spades, Rank::King, centers::M_GLASS, Some(EditionKind::Polychrome), Some(Seal::Gold), 0.0, false, false),
                make_playing_card(base_sid + 3, Suit::Diamonds, Rank::Queen, centers::M_GOLD, Some(EditionKind::Holo), None, 5.0, false, false),
                make_playing_card(base_sid + 4, Suit::Clubs, Rank::Two, centers::M_BONUS, None, Some(Seal::Red), 0.0, false, false),
                make_playing_card(base_sid + 5, Suit::Hearts, Rank::Eight, centers::M_MULT, None, None, 0.0, false, false),
                make_playing_card(base_sid + 6, Suit::Spades, Rank::King, centers::M_STEEL, None, Some(Seal::Red), 0.0, false, false),
                make_playing_card(base_sid + 7, Suit::Clubs, Rank::Queen, centers::M_STONE, None, None, 0.0, false, false),
                make_playing_card(base_sid + 8, Suit::Diamonds, Rank::Three, centers::C_BASE, None, None, 0.0, false, false),
            ],
            1 => vec![
                // Straight Flush + Wild + 4 + 5 + 6 + 7 + 8
                make_playing_card(base_sid + 1, Suit::Spades, Rank::Four, centers::M_WILD, None, None, 0.0, false, false),
                make_playing_card(base_sid + 2, Suit::Spades, Rank::Five, centers::C_BASE, Some(EditionKind::Holo), None, 0.0, false, false),
                make_playing_card(base_sid + 3, Suit::Spades, Rank::Six, centers::M_MULT, None, Some(Seal::Gold), 0.0, false, false),
                make_playing_card(base_sid + 4, Suit::Spades, Rank::Seven, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(base_sid + 5, Suit::Spades, Rank::Eight, centers::M_GLASS, None, None, 0.0, false, false),
                make_playing_card(base_sid + 6, Suit::Clubs, Rank::Ten, centers::M_STEEL, None, None, 0.0, false, false),
            ],
            _ => vec![
                // Full House (3 Jacks + 2 Tens) + Stone + debuffed face
                make_playing_card(base_sid + 1, Suit::Hearts, Rank::Jack, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(base_sid + 2, Suit::Diamonds, Rank::Jack, centers::M_BONUS, None, Some(Seal::Red), 0.0, false, false),
                make_playing_card(base_sid + 3, Suit::Clubs, Rank::Jack, centers::M_WILD, Some(EditionKind::Foil), None, 0.0, false, false),
                make_playing_card(base_sid + 4, Suit::Spades, Rank::Ten, centers::M_LUCKY, None, None, 0.0, false, false),
                make_playing_card(base_sid + 5, Suit::Hearts, Rank::Ten, centers::M_GOLD, None, None, 0.0, false, false),
                make_playing_card(base_sid + 6, Suit::Spades, Rank::King, centers::C_BASE, None, None, 0.0, true, false),
                make_playing_card(base_sid + 7, Suit::Clubs, Rank::Five, centers::M_STONE, None, None, 0.0, false, false),
            ],
        }
    };

    let base_template = fresh_selecting_hand(centers::B_RED, "ORACLE150");
    for (ji, &jcenter) in jokers.iter().enumerate() {
        let mut g = base_template.clone();
        g.debug_set(SetField::Money(35.0));
        g.gs.current_round.hands_left = if ji % 2 == 0 { 1.0 } else { 3.0 };
        g.gs.current_round.discards_left = if ji % 3 == 0 { 0.0 } else { 2.0 };
        g.gs.current_round.hands_played = if ji % 2 == 0 { 0.0 } else { 1.0 };
        g.gs.hands_played = (ji % 6) as f64;
        g.gs.skips = 3.0;
        g.gs.consumeable_usage.totals.insert("tarot".into(), 7.0);
        g.gs.current_round.ancient_card = Some(Suit::Hearts);
        g.gs.current_round.idol_card = (Suit::Spades, Rank::King);
        for h in HandType::ALL {
            let st = g.gs.hand_mut(h);
            st.played = ((h.index() + ji) % 7) as f64;
            st.played_this_round = if (h.index() + ji) % 2 == 0 { 1.0 } else { 0.0 };
            st.visible = true;
        }
        // Put Blueprint left of joker, joker itself (with edition), and Brainstorm right of joker.
        if ji % 2 == 0 {
            add_joker_with_mods(&mut g, centers::J_BLUEPRINT, Some(EditionKind::Holo), false, &mut rng);
        }
        let ed = EDITIONS[ji % EDITIONS.len()];
        add_joker_with_mods(&mut g, jcenter, ed, false, &mut rng);
        if ji % 3 == 0 {
            add_joker_with_mods(&mut g, centers::J_BRAINSTORM, Some(EditionKind::Polychrome), false, &mut rng);
        }
        set_hand_cards(&mut g, build_hand(ji % 3, 5000 + (ji as u32) * 16));

        let combos: &[&[usize]] = match ji % 3 {
            0 => &[&[0], &[0, 1, 2, 3], &[0, 1, 2, 3, 4], &[1, 3, 4, 6]],
            1 => &[&[0, 1, 2, 3, 4], &[0, 2, 4]],
            _ => &[&[0, 1, 2, 3, 4], &[0, 1, 2], &[0, 1, 2, 6]],
        };
        for bound in [Some(RollBound::Low), Some(RollBound::High)] {
            g.set_roll_bound(bound);
            for combo in combos {
                let verify_full = trials % 17 == 0;
                check_trial(
                    &hook,
                    &g,
                    combo,
                    verify_full,
                    &format!("j150/{}/{bound:?}", jcenter.key()),
                );
                trials += 1;
            }
        }
    }
    println!(
        "oracle_b_all_150_jokers_individual: PASS — {} jokers, {} trials, 0 diffs ({:.2}s)",
        jokers.len(),
        trials,
        t0.elapsed().as_secs_f64()
    );
}

// =================================================================================================
// ORACLE B2: Curated 0.0 ULP Edge-Case Traps (Every Entry in `ulp_edge_cases.md`)
// =================================================================================================

#[test]
fn oracle_b_curated_ulp_traps() {
    let hook = active_hook();
    let mut rng = SplitMix64::new(0xCAFE_BABE_0000_0001);
    let t0 = Instant::now();
    let mut trials = 0usize;

    let mut verify = |g: &Game, combo: &[usize], label: &str| {
        check_trial(&hook, g, combo, true, label);
        trials += 1;
    };

    // --- Trap 1: All-Stone HighCard tie-breaking (Diamonds > Clubs > Hearts > Spades because mult = -1000) ---
    {
        let mut g = fresh_selecting_hand(centers::B_RED, "TRAP_STONE_HC");
        set_hand_cards(
            &mut g,
            vec![
                make_playing_card(101, Suit::Spades, Rank::Ace, centers::M_STONE, Some(EditionKind::Polychrome), None, 0.0, false, false),
                make_playing_card(102, Suit::Hearts, Rank::King, centers::M_STONE, Some(EditionKind::Holo), None, 0.0, false, false),
                make_playing_card(103, Suit::Clubs, Rank::Five, centers::M_STONE, Some(EditionKind::Foil), None, 0.0, false, false),
                make_playing_card(104, Suit::Diamonds, Rank::Two, centers::M_STONE, None, Some(Seal::Red), 15.0, false, false),
            ],
        );
        verify(&g, &[0, 1, 2, 3], "stone_high_card_negative_suit_order");
        // Two Stone cards with identical rank+suit, broken ONLY by `sort_id` (lower sort_id -> higher unique_val!)
        set_hand_cards(
            &mut g,
            vec![
                make_playing_card(205, Suit::Spades, Rank::Ace, centers::M_STONE, Some(EditionKind::Polychrome), None, 0.0, false, false),
                make_playing_card(102, Suit::Spades, Rank::Ace, centers::M_STONE, Some(EditionKind::Foil), Some(Seal::Red), 20.0, false, false),
            ],
        );
        verify(&g, &[0, 1], "stone_dup_rank_suit_sort_id_tiebreak");
        // Two Stone cards with identical rank+suit, broken by `suit_nominal_original` (mult = -1000 flips sign: Diamonds > Spades!)
        let mut c_orig_spade = make_playing_card(300, Suit::Hearts, Rank::King, centers::M_STONE, None, None, 0.0, false, false);
        c_orig_spade.base.as_mut().unwrap().suit_nominal_original = Suit::Spades.nominal_original();
        let mut c_orig_diam = make_playing_card(301, Suit::Hearts, Rank::King, centers::M_STONE, None, None, 0.0, false, false);
        c_orig_diam.base.as_mut().unwrap().suit_nominal_original = Suit::Diamonds.nominal_original();
        set_hand_cards(&mut g, vec![c_orig_spade, c_orig_diam]);
        verify(&g, &[0, 1], "stone_suit_nominal_original_flipped_sign");
        // 10, J, Q, K all have base.nominal == 10.0; face_nominal breaks ties (K > Q > J > 10)
        set_hand_cards(
            &mut g,
            vec![
                make_playing_card(310, Suit::Spades, Rank::Ten, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(311, Suit::Diamonds, Rank::Jack, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(312, Suit::Clubs, Rank::Queen, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(313, Suit::Diamonds, Rank::King, centers::C_BASE, None, None, 0.0, false, false),
            ],
        );
        verify(&g, &[0, 1, 2, 3], "nominal_10_face_nominal_tiebreak");
    }

    // --- Trap 2: Four Fingers + Shortcut + Smeared + Wild + debuffed Wild + duplicate rank in straight ---
    {
        for (ff, sc, sm) in [
            (true, false, false),
            (false, true, false),
            (true, true, false),
            (true, true, true),
            (false, false, true),
        ] {
            let mut g = fresh_selecting_hand(centers::B_RED, "TRAP_FF_SC_SM");
            if ff {
                add_joker_with_mods(&mut g, centers::J_FOUR_FINGERS, None, false, &mut rng);
            }
            if sc {
                add_joker_with_mods(&mut g, centers::J_SHORTCUT, None, false, &mut rng);
            }
            if sm {
                add_joker_with_mods(&mut g, centers::J_SMEARED, None, false, &mut rng);
            }
            add_joker_with_mods(&mut g, centers::J_FLOWER_POT, None, false, &mut rng);
            add_joker_with_mods(&mut g, centers::J_SEEING_DOUBLE, None, false, &mut rng);
            add_joker_with_mods(&mut g, centers::J_BLACKBOARD, None, false, &mut rng);

            // Case A: non-overlapping 4-flush + 4-straight = StraightFlush; duplicate rank in 4-straight; debuffed Wild
            set_hand_cards(
                &mut g,
                vec![
                    make_playing_card(401, Suit::Spades, Rank::Two, centers::C_BASE, None, None, 0.0, false, false),
                    make_playing_card(402, Suit::Spades, Rank::Three, centers::C_BASE, None, None, 0.0, false, false),
                    make_playing_card(403, Suit::Spades, Rank::Four, centers::M_WILD, None, None, 0.0, true, false), // debuffed Wild Spade!
                    make_playing_card(404, Suit::Hearts, Rank::Five, centers::C_BASE, None, None, 0.0, false, false),
                    make_playing_card(405, Suit::Clubs, Rank::Nine, centers::C_BASE, None, None, 0.0, false, false),
                    make_playing_card(406, Suit::Hearts, Rank::King, centers::M_WILD, None, None, 0.0, true, false), // debuffed Wild Heart in hand -> Blackboard!
                ],
            );
            verify(&g, &[0, 1, 2, 3, 4], &format!("ff{ff}_sc{sc}_sm{sm}_debuffed_wild_sf"));

            // Case B: Ace-low + duplicate 2 + shortcut gaps (A, 2, 2, 4, 6) and (10, J, Q, A, 3)
            set_hand_cards(
                &mut g,
                vec![
                    make_playing_card(411, Suit::Hearts, Rank::Ace, centers::C_BASE, Some(EditionKind::Foil), None, 0.0, false, false),
                    make_playing_card(412, Suit::Diamonds, Rank::Two, centers::M_BONUS, None, None, 0.0, false, false),
                    make_playing_card(413, Suit::Clubs, Rank::Two, centers::M_GLASS, None, None, 0.0, false, false),
                    make_playing_card(414, Suit::Spades, Rank::Four, centers::C_BASE, None, None, 0.0, false, false),
                    make_playing_card(415, Suit::Hearts, Rank::Six, centers::C_BASE, None, None, 0.0, false, false),
                    make_playing_card(416, Suit::Spades, Rank::Ten, centers::C_BASE, None, None, 0.0, false, false),
                    make_playing_card(417, Suit::Clubs, Rank::Jack, centers::C_BASE, None, None, 0.0, false, false),
                    make_playing_card(418, Suit::Diamonds, Rank::Queen, centers::C_BASE, None, None, 0.0, false, false),
                ],
            );
            verify(&g, &[0, 1, 2, 3, 4], &format!("ff{ff}_sc{sc}_sm{sm}_dup2_ace_low"));
            verify(&g, &[0, 5, 6, 7], &format!("ff{ff}_sc{sc}_sm{sm}_10_j_q_a"));
            verify(&g, &[0, 1, 2, 3], &format!("ff{ff}_sc{sc}_sm{sm}_a_2_2_4"));
        }
    }

    // --- Trap 3: Pareidolia + Stone + Midas Mask <-> Vampire BOTH orders + Golden Ticket + Bull ---
    for midas_first in [true, false] {
        let mut g = fresh_selecting_hand(centers::B_RED, "TRAP_MIDAS_VAMP");
        g.debug_set(SetField::Money(12.0));
        add_joker_with_mods(&mut g, centers::J_PAREIDOLIA, None, false, &mut rng);
        if midas_first {
            add_joker_with_mods(&mut g, centers::J_MIDAS_MASK, None, false, &mut rng);
            add_joker_with_mods(&mut g, centers::J_VAMPIRE, None, false, &mut rng);
        } else {
            add_joker_with_mods(&mut g, centers::J_VAMPIRE, None, false, &mut rng);
            add_joker_with_mods(&mut g, centers::J_MIDAS_MASK, None, false, &mut rng);
        }
        add_joker_with_mods(&mut g, centers::J_TICKET, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_BULL, None, false, &mut rng);
        set_hand_cards(
            &mut g,
            vec![
                make_playing_card(501, Suit::Spades, Rank::King, centers::M_STONE, None, None, 0.0, false, false),
                make_playing_card(502, Suit::Hearts, Rank::Five, centers::M_BONUS, None, None, 0.0, false, false),
                make_playing_card(503, Suit::Diamonds, Rank::Five, centers::C_BASE, None, None, 0.0, false, false),
            ],
        );
        verify(&g, &[0, 1, 2], &format!("midas_first_{midas_first}_pareidolia_stone"));
    }

    // --- Trap 4: Hiker + Hanging Chad + Red Seal + Blueprint (mid-retrigger perma_bonus!) ---
    {
        let mut g = fresh_selecting_hand(centers::B_RED, "TRAP_HIKER_RETRIG");
        add_joker_with_mods(&mut g, centers::J_BLUEPRINT, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_HIKER, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_HANGING_CHAD, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_SOCK_AND_BUSKIN, None, false, &mut rng);
        set_hand_cards(
            &mut g,
            vec![
                make_playing_card(601, Suit::Hearts, Rank::King, centers::M_GLASS, Some(EditionKind::Polychrome), Some(Seal::Red), 10.0, false, false),
                make_playing_card(602, Suit::Spades, Rank::King, centers::C_BASE, None, None, 0.0, false, false),
            ],
        );
        verify(&g, &[0, 1], "hiker_blueprint_chad_sock_redseal");
    }

    // --- Trap 5: Oops! All 6s (1, 2, 3, 4 copies -> prob 2, 4, 8, 16) + RollBound::Low & High ---
    for prob in [1.0, 2.0, 4.0, 8.0, 16.0] {
        let mut g = fresh_selecting_hand(centers::B_RED, "TRAP_OOPS_PROB");
        g.gs.probabilities_normal = prob;
        g.debug_set(SetField::Money(10.0));
        add_joker_with_mods(&mut g, centers::J_SPACE, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_BLOODSTONE, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_LUCKY_CAT, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_BUSINESS, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_RESERVED_PARKING, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_BULL, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_BOOTSTRAPS, None, false, &mut rng);
        set_hand_cards(
            &mut g,
            vec![
                make_playing_card(701, Suit::Hearts, Rank::King, centers::M_LUCKY, None, Some(Seal::Red), 0.0, false, false),
                make_playing_card(702, Suit::Hearts, Rank::Queen, centers::M_GLASS, None, None, 0.0, false, false),
                make_playing_card(703, Suit::Spades, Rank::Jack, centers::M_STEEL, None, Some(Seal::Red), 0.0, false, false),
            ],
        );
        for bound in [Some(RollBound::Low), Some(RollBound::High)] {
            g.set_roll_bound(bound);
            verify(&g, &[0, 1], &format!("oops_prob{prob}_{bound:?}"));
        }
    }

    // --- Trap 6: Held-card Steel x1.5 vs Shoot the Moon +13 vs Baron x1.5 vs Raised Fist (debuffed lowest + Stone ignored) + Mime + Red Seal ---
    {
        let mut g = fresh_selecting_hand(centers::B_RED, "TRAP_HELD_ORDER");
        add_joker_with_mods(&mut g, centers::J_SHOOT_THE_MOON, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_BARON, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_RAISED_FIST, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_MIME, None, false, &mut rng);
        set_hand_cards(
            &mut g,
            vec![
                make_playing_card(801, Suit::Spades, Rank::Ace, centers::C_BASE, None, None, 0.0, false, false),
                // Held cards:
                make_playing_card(802, Suit::Hearts, Rank::Queen, centers::M_STEEL, None, Some(Seal::Red), 0.0, false, false),
                make_playing_card(803, Suit::Clubs, Rank::King, centers::M_STEEL, None, None, 0.0, false, false),
                make_playing_card(804, Suit::Diamonds, Rank::Two, centers::M_STONE, None, None, 0.0, false, false), // Stone ignored by Raised Fist!
                make_playing_card(805, Suit::Spades, Rank::Three, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(806, Suit::Hearts, Rank::Three, centers::C_BASE, None, None, 0.0, true, false), // Last rank-3 is debuffed -> blocks Raised Fist!
            ],
        );
        verify(&g, &[0], "held_steel_stm_baron_rf_debuffed_last_low");
        // Now make last rank-3 non-debuffed -> Raised Fist triggers on it!
        g.gs.areas.hand_mut()[5].debuff = false;
        verify(&g, &[0], "held_steel_stm_baron_rf_live_last_low");
    }

    // --- Trap 7: DNA on hands_played == 0 copying Steel King -> held-card Baron + Hologram + Erosion + Blackboard! ---
    {
        let mut g = fresh_selecting_hand(centers::B_RED, "TRAP_DNA_COMBO");
        g.gs.current_round.hands_played = 0.0;
        g.gs.starting_deck_size = 60.0;
        add_joker_with_mods(&mut g, centers::J_DNA, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_BARON, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_HOLOGRAM, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_EROSION, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_BLACKBOARD, None, false, &mut rng);
        set_hand_cards(
            &mut g,
            vec![
                make_playing_card(901, Suit::Hearts, Rank::King, centers::M_STEEL, None, Some(Seal::Red), 0.0, false, false),
                make_playing_card(902, Suit::Spades, Rank::Five, centers::C_BASE, None, None, 0.0, false, false),
            ],
        );
        verify(&g, &[0], "dna_copies_red_steel_king_breaks_blackboard_triggers_baron_hologram_erosion");
    }

    // --- Trap 8: Baseball Card + debuffed Uncommon + Polychrome/Holo/Foil order + Observatory + Plasma + chips_dollar_cap ---
    for back in [centers::B_RED, centers::B_PLASMA] {
        let mut g = fresh_selecting_hand(back, "TRAP_BASEBALL_OBS");
        g.gs.sets.used_vouchers.insert(centers::V_OBSERVATORY);
        g.debug_add(&AddSpec::new(AddKey::Consumable(centers::C_PLUTO))).unwrap(); // High Card planet
        g.debug_add(&AddSpec::new(AddKey::Consumable(centers::C_MERCURY))).unwrap(); // Pair planet
        add_joker_with_mods(&mut g, centers::J_BASEBALL, Some(EditionKind::Holo), false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_BLUEPRINT, Some(EditionKind::Polychrome), false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_LOYALTY_CARD, Some(EditionKind::Polychrome), true, &mut rng); // debuffed Uncommon!
        add_joker_with_mods(&mut g, centers::J_ACROBAT, Some(EditionKind::Foil), false, &mut rng);
        g.gs.current_round.hands_left = 1.0;
        verify(&g, &[0], &format!("baseball_debuffed_uncommon_obs_{}", back.key()));
        // Also test chips_dollar_cap modifier
        g.debug_set(SetField::Money(25.0));
        g.gs.modifiers.insert("chips_dollar_cap".into(), LuaValue::Bool(true));
        verify(&g, &[0], &format!("chips_dollar_cap_{}", back.key()));
    }

    // --- Trap 9: Deep Blueprint / Brainstorm chains + cycles + rightmost Blueprint + debuffed link ---
    {
        let mut g = fresh_selecting_hand(centers::B_RED, "TRAP_BP_CHAIN");
        // Cycle: Brainstorm -> Blueprint -> Brainstorm (must terminate cleanly without stack overflow!)
        add_joker_with_mods(&mut g, centers::J_BLUEPRINT, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_BRAINSTORM, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_JOKER, Some(EditionKind::Polychrome), false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_BLUEPRINT, None, false, &mut rng); // rightmost, no target
        verify(&g, &[0, 1], "bp_bs_cycle_and_rightmost");

        // Valid chain of length 4: Brainstorm -> BP -> BP -> Green Joker (left-of-scaling reads post-Before value!)
        let mut g2 = fresh_selecting_hand(centers::B_RED, "TRAP_BP_LEN4");
        add_joker_with_mods(&mut g2, centers::J_BLUEPRINT, Some(EditionKind::Foil), false, &mut rng);
        add_joker_with_mods(&mut g2, centers::J_BLUEPRINT, Some(EditionKind::Holo), false, &mut rng);
        add_joker_with_mods(&mut g2, centers::J_GREEN_JOKER, Some(EditionKind::Polychrome), false, &mut rng);
        add_joker_with_mods(&mut g2, centers::J_BRAINSTORM, None, false, &mut rng);
        verify(&g2, &[0, 1], "bp_chain4_green_joker_post_before");
    }

    // --- Trap 10: ALL 30 Blinds (with Matador + Bull + Bootstraps + Space Joker + Obelisk) ---
    for blind_id in all_blind_ids() {
        let mut g = fresh_selecting_hand(centers::B_RED, &format!("TRAP_BL_{}", blind_id.key()));
        g.debug_set(SetField::Money(20.0));
        g.gs.current_round.most_played_poker_hand = HandType::HighCard;
        g.gs.hand_mut(HandType::HighCard).level = 3.0;
        g.gs.hand_mut(HandType::HighCard).chips = 25.0;
        g.gs.hand_mut(HandType::HighCard).mult = 3.0;
        g.gs.hand_mut(HandType::HighCard).played = 5.0;
        g.gs.hand_mut(HandType::Pair).played = 5.0; // Obelisk tie test!
        add_joker_with_mods(&mut g, centers::J_MATADOR, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_BULL, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_BOOTSTRAPS, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_OBELISK, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_SPACE, None, false, &mut rng);
        g.gs.areas.hand_mut()[0].ability.played_this_ante = true;
        configure_blind(&mut g, blind_id, false, &mut rng);
        g.set_roll_bound(Some(RollBound::High));
        verify(&g, &[0], &format!("blind_{}_1card_high", blind_id.key()));
        g.set_roll_bound(Some(RollBound::Low));
        verify(&g, &[0, 1, 2, 3, 4], &format!("blind_{}_5card_low", blind_id.key()));
    }

    println!(
        "oracle_b_curated_ulp_traps: PASS — {} curated edge-case trials, 0 diffs ({:.2}s)",
        trials,
        t0.elapsed().as_secs_f64()
    );
}

// =================================================================================================
// ORACLE B3: Deterministic 50,000-Trial Multi-Joker Adversarial Differential Fuzzer
// =================================================================================================

#[test]
fn oracle_b_fuzz_50000_multijoker() {
    let hook = active_hook();
    const N_BOARDS: usize = 5_000;
    const TRIALS_PER_BOARD: usize = 10; // 5,000 boards × 10 combo/bound variants = 50,000 trials!
    const TOTAL_TRIALS: usize = N_BOARDS * TRIALS_PER_BOARD;

    let all_jokers = all_joker_centers();
    let priority_jokers: Vec<CenterId> = PRIORITY_JOKERS
        .iter()
        .map(|k| center_by_key(k).unwrap_or_else(|| panic!("missing priority joker {k}")))
        .collect();
    let all_blinds = all_blind_ids();
    assert_eq!(all_jokers.len(), 150);
    assert_eq!(all_blinds.len(), 30);

    let mut rng = SplitMix64::new(0xBA1A_7000_0005_0000);
    let base_red = fresh_selecting_hand(centers::B_RED, "FUZZ_RED");
    let base_plasma = fresh_selecting_hand(centers::B_PLASMA, "FUZZ_PLASMA");

    let mut seen_jokers: BTreeSet<CenterId> = BTreeSet::new();
    let mut seen_blinds: BTreeSet<BlindId> = BTreeSet::new();
    let mut seen_enh: BTreeSet<CenterId> = BTreeSet::new();
    let mut seen_ed: HashSet<EditionKind> = HashSet::new();
    let mut seen_seal: HashSet<Seal> = HashSet::new();
    let (mut n_low, mut n_high, mut n_none, mut n_debuffed_hands, mut n_full_step_checks) =
        (0usize, 0usize, 0usize, 0usize, 0usize);

    let t0 = Instant::now();
    let mut trial_idx = 0usize;

    for b_idx in 0..N_BOARDS {
        let mut g = if rng.chance(1, 10) {
            base_plasma.clone()
        } else {
            base_red.clone()
        };

        // Randomize global run & round state
        g.gs.dollars = (rng.range(161) as f64) - 10.0; // -10 ..= 150
        g.gs.round_resets.ante = 1.0 + rng.range(10) as f64;
        g.gs.current_round.hands_left = 1.0 + rng.range(5) as f64;
        g.gs.current_round.discards_left = rng.range(6) as f64;
        g.gs.current_round.hands_played = rng.range(5) as f64;
        g.gs.hands_played = rng.range(20) as f64;
        g.gs.skips = rng.range(9) as f64;
        g.gs.joker_slots = 5.0 + rng.range(4) as f64;
        g.gs.probabilities_normal = [1.0, 1.0, 1.0, 2.0, 4.0][rng.range(5)];
        g.gs.current_round.ancient_card = Some(Suit::ALL[rng.range(4)]);
        g.gs.current_round.idol_card = (Suit::ALL[rng.range(4)], Rank::ALL[rng.range(13)]);
        g.gs.current_round.most_played_poker_hand = HandType::ALL[rng.range(12)];
        if rng.chance(1, 2) {
            g.gs.consumeable_usage.totals.insert("tarot".into(), rng.range(16) as f64);
        }
        // Randomize poker hand levels, played, played_this_round
        for h in HandType::ALL {
            let base = &jackdaw_data::HANDS[h.index()];
            let lvl = 1.0 + rng.range(10) as f64;
            let st = g.gs.hand_mut(h);
            st.level = lvl;
            st.chips = (base.s_chips + base.l_chips * (lvl - 1.0)).max(0.0);
            st.mult = (base.s_mult + base.l_mult * (lvl - 1.0)).max(1.0);
            st.played = rng.range(25) as f64;
            st.played_this_round = rng.range(4) as f64;
            st.visible = h.index() >= 3 || rng.chance(1, 2);
        }

        // Deck tweaks (size & enhancements for Blue Joker, Erosion, Steel/Stone/Driver's License)
        if rng.chance(1, 3) {
            let drop_n = rng.range(g.gs.areas.deck().len().min(30));
            for _ in 0..drop_n {
                g.gs.areas.remove(AreaId::Deck, 0);
            }
            for i in 0..g.gs.areas.deck().len().min(18) {
                let enh = ENHANCEMENTS[rng.range(ENHANCEMENTS.len())];
                g.gs.areas.deck_mut()[i].set_ability(enh, 0.0);
            }
        }

        // Randomize 0..=6 jokers (guaranteeing every one of the 150 centers is hit early too!)
        let n_jokers = if b_idx < 150 { 1 + rng.range(5) } else { rng.range(7) };
        for slot in 0..n_jokers {
            let jc = if b_idx < 150 && slot == 0 {
                all_jokers[b_idx]
            } else if rng.chance(3, 4) {
                *rng.pick(&priority_jokers)
            } else {
                *rng.pick(&all_jokers)
            };
            seen_jokers.insert(jc);
            let ed = if rng.chance(1, 4) {
                let e = *rng.pick(&EDITIONS[1..]);
                if let Some(ek) = e {
                    seen_ed.insert(ek);
                }
                e
            } else {
                None
            };
            let debuff = rng.chance(1, 14);
            add_joker_with_mods(&mut g, jc, ed, debuff, &mut rng);
        }

        // Optional consumables + Observatory voucher
        if rng.chance(1, 5) {
            if rng.chance(1, 2) {
                g.gs.sets.used_vouchers.insert(centers::V_OBSERVATORY);
            }
            let n_cons = 1 + rng.range(3);
            for _ in 0..n_cons {
                let p = *rng.pick(&PLANETS);
                let mut spec = AddSpec::new(AddKey::Consumable(p));
                if rng.chance(1, 4) {
                    spec.edition = Some(EditionKind::Negative);
                }
                let _ = g.debug_add(&spec);
            }
        }

        // Randomize hand size 1..=10 with full enhancement/edition/seal/perma/debuff/facing variety
        let hand_len = 1 + rng.range(10);
        let mut cards = Vec::with_capacity(hand_len);
        // Bias some boards toward pairs/flushes/straights so every HandType fires frequently
        let suit_bias = if rng.chance(1, 3) { Some(Suit::ALL[rng.range(4)]) } else { None };
        let rank_base = if rng.chance(1, 3) { Some(rng.range(9)) } else { None };
        for i in 0..hand_len {
            let suit = match suit_bias {
                Some(s) if rng.chance(3, 4) => s,
                _ => Suit::ALL[rng.range(4)],
            };
            let rank = match rank_base {
                Some(r0) if rng.chance(3, 4) => Rank::ALL[(r0 + rng.range(5)) % 13],
                _ => Rank::ALL[rng.range(13)],
            };
            let enh = if rng.chance(1, 2) {
                centers::C_BASE
            } else {
                *rng.pick(&ENHANCEMENTS)
            };
            seen_enh.insert(enh);
            let ed = if rng.chance(1, 5) {
                let e = *rng.pick(&EDITIONS[1..4]); // Foil/Holo/Polychrome on playing cards
                if let Some(ek) = e {
                    seen_ed.insert(ek);
                }
                e
            } else {
                None
            };
            let seal = if rng.chance(1, 5) {
                let s = *rng.pick(&SEALS[1..]);
                if let Some(sk) = s {
                    seen_seal.insert(sk);
                }
                s
            } else {
                None
            };
            let perma = if rng.chance(1, 5) { (rng.range(10) as f64) * 5.0 } else { 0.0 };
            let debuff = rng.chance(1, 12);
            let played_ante = rng.chance(1, 4);
            let mut c = make_playing_card(
                20_000 + (b_idx as u32) * 16 + i as u32,
                suit,
                rank,
                enh,
                ed,
                seal,
                perma,
                debuff,
                played_ante,
            );
            // Exercise face-down drop (Scorer drops face-down cards before scoring) on ~5% of boards
            if hand_len > 2 && i == hand_len - 1 && rng.chance(1, 20) {
                c.facing = Facing::Back;
            }
            cards.push(c);
        }
        set_hand_cards(&mut g, cards);
        if g.gs.areas.hand().iter().any(|c| c.facing == Facing::Back) {
            g.debug_drop_face_down_hand();
        }
        let eff_hand_len = g.gs.areas.hand().len();
        assert!(eff_hand_len >= 1);

        // Pick blind (guaranteeing all 30 blinds are hit early)
        let blind_id = if b_idx < all_blinds.len() {
            all_blinds[b_idx]
        } else if rng.chance(1, 3) {
            blinds::BL_SMALL
        } else {
            *rng.pick(&all_blinds)
        };
        seen_blinds.insert(blind_id);
        let disabled = rng.chance(1, 10);
        configure_blind(&mut g, blind_id, disabled, &mut rng);

        // Run 10 combo × RollBound trials on this board
        for t in 0..TRIALS_PER_BOARD {
            let combo = random_sorted_combo(&mut rng, eff_hand_len);
            let bound = match t % 3 {
                0 => {
                    n_low += 1;
                    Some(RollBound::Low)
                }
                1 => {
                    n_high += 1;
                    Some(RollBound::High)
                }
                _ => {
                    // Use None only when no chance joker/card is present (matching Scorer::deterministic)
                    // or exercise RollBound::Low/High otherwise so RNG streams are deterministic & bounded.
                    let has_chance = g.gs.areas.jokers().iter().any(|j| {
                        matches!(
                            j.center.key(),
                            "j_misprint"
                                | "j_bloodstone"
                                | "j_space"
                                | "j_business"
                                | "j_reserved_parking"
                                | "j_8_ball"
                        )
                    }) || g
                        .gs
                        .areas
                        .hand()
                        .iter()
                        .any(|c| matches!(c.center.key(), "m_lucky" | "m_glass"));
                    if has_chance {
                        n_low += 1;
                        Some(RollBound::Low)
                    } else {
                        n_none += 1;
                        None
                    }
                }
            };
            g.set_roll_bound(bound);
            // Cross-check ~2% of trials against full `step_in_place(&Action::PlayHand)` too
            let verify_full = trial_idx % 50 == 0;
            if verify_full {
                n_full_step_checks += 1;
            }
            let want_eval = reference_eval_hand(&g, &combo);
            let got_eval = hook.eval_hand_trial(&g, &combo);
            if got_eval != want_eval {
                panic!(
                    "[fuzz b={b_idx} t={t}] Pillar 1 DIFF!\n  got:  {got_eval:?}\n  want: {want_eval:?}\n  state: {}",
                    describe_game(&g, &combo)
                );
            }
            let want_score = reference_score_trial(&g, &combo, verify_full).unwrap_or_else(|e| {
                panic!("[fuzz b={b_idx} t={t}] ref error: {e:?} state: {}", describe_game(&g, &combo))
            });
            if want_score.debuffed {
                n_debuffed_hands += 1;
            }
            let got_score = hook.fast_score_trial(&g, &combo).unwrap_or_else(|e| {
                panic!("[fuzz b={b_idx} t={t}] fast_score_trial error: {e:?} state: {}", describe_game(&g, &combo))
            });
            assert_last_score_bit_exact(&got_score, &want_score, &format!("fuzz b={b_idx} t={t} {}", describe_game(&g, &combo)));
            trial_idx += 1;
        }
    }

    assert_eq!(trial_idx, TOTAL_TRIALS);
    assert_eq!(seen_jokers.len(), 150, "all 150 jokers must be exercised");
    assert_eq!(seen_blinds.len(), 30, "all 30 blinds must be exercised");
    assert_eq!(seen_enh.len(), 9, "all 9 card centers (C_BASE + 8 enhancements) must be exercised");
    assert_eq!(seen_ed.len(), 4, "all 4 editions must be exercised");
    assert_eq!(seen_seal.len(), 4, "all 4 seals must be exercised");

    let p2_hits = P2_HITS.load(std::sync::atomic::Ordering::Relaxed);
    let p2_fb = P2_FALLBACKS.load(std::sync::atomic::Ordering::Relaxed);
    let p2_tot = (p2_hits + p2_fb).max(1);
    println!(
        "oracle_b_fuzz_50000_multijoker: PASS — {TOTAL_TRIALS} trials ({N_BOARDS} boards), 0 diffs in {:.2}s \
         [jokers={}/150 blinds={}/30 enh={}/9 ed={}/4 seal={}/4 low={n_low} high={n_high} det={n_none} debuffed={n_debuffed_hands} full_step_xcheck={n_full_step_checks} | p2_hits={p2_hits}/{p2_tot} ({:.2}%)]",
        t0.elapsed().as_secs_f64(),
        seen_jokers.len(),
        seen_blinds.len(),
        seen_enh.len(),
        seen_ed.len(),
        seen_seal.len(),
        100.0 * (p2_hits as f64) / (p2_tot as f64),
    );
}

// =================================================================================================
// ORACLE A: Real 24,576-Transition Replay Parity (Step-0, 100M, Shop-Stress)
// =================================================================================================

#[inline]
fn f32_as_le_bytes(xs: &[f32]) -> &[u8] {
    // On little-endian macOS ARM64/x86-64, native f32 memory layout == little-endian IEEE-754.
    const _: () = assert!(cfg!(target_endian = "little"));
    unsafe { std::slice::from_raw_parts(xs.as_ptr().cast::<u8>(), std::mem::size_of_val(xs)) }
}

/// Streaming per-slab SHA-256 over the exact `(1024, 8, ...)` `V3RolloutBuffer` layout from
/// `py_vec.rs::bind_rollout_buffer(..., buffer_size=1024, menu_len=436)`.
struct RolloutSlabHashers {
    global: Sha256,
    hand_card: Sha256,
    joker: Sha256,
    consumable: Sha256,
    shop_item: Sha256,
    pack_card: Sha256,
    entity_counts: Sha256,
    hand_summary: Sha256,
    menu: Sha256,
    menu_high: Sha256,
    menu_hidden: Sha256,
    menu_discard: Sha256,
    menu_discard_ratio: Sha256,
    shop_base: Sha256,
    shop_cards: Sha256,
    shop_refs: Sha256,
    v3: Sha256,
    masks: Sha256,
    rewards_dones_info: Sha256,
    mask_buf: Vec<u8>,
    shop_refs_u8_buf: Vec<u8>,
}

impl RolloutSlabHashers {
    fn new() -> Self {
        Self {
            global: Sha256::new(),
            hand_card: Sha256::new(),
            joker: Sha256::new(),
            consumable: Sha256::new(),
            shop_item: Sha256::new(),
            pack_card: Sha256::new(),
            entity_counts: Sha256::new(),
            hand_summary: Sha256::new(),
            menu: Sha256::new(),
            menu_high: Sha256::new(),
            menu_hidden: Sha256::new(),
            menu_discard: Sha256::new(),
            menu_discard_ratio: Sha256::new(),
            shop_base: Sha256::new(),
            shop_cards: Sha256::new(),
            shop_refs: Sha256::new(),
            v3: Sha256::new(),
            masks: Sha256::new(),
            rewards_dones_info: Sha256::new(),
            mask_buf: vec![0u8; ACTIONS_V3],
            shop_refs_u8_buf: vec![0u8; ACTIONS_V3 * SHOP_REF_WIDTH_V3],
        }
    }

    /// Feed one `(step, env_i)` slot in row-major `(t, env_i)` order matching `V3RolloutBuffer`.
    fn push_env(&mut self, env: &NativeEnv) {
        const MENU_LEN: usize = 436;
        assert!(env.menu_tail_all_zero(MENU_LEN), "menu tail beyond {MENU_LEN} was non-zero");
        let obs = env.last_obs();
        self.global.update(f32_as_le_bytes(&obs.base.global));
        self.hand_card.update(f32_as_le_bytes(&obs.base.hand_card[..8 * 15]));
        self.joker.update(f32_as_le_bytes(&obs.base.joker));
        self.consumable.update(f32_as_le_bytes(&obs.base.consumable));
        self.shop_item.update(f32_as_le_bytes(&obs.base.shop_item));
        self.pack_card.update(f32_as_le_bytes(&obs.base.pack_card));
        self.entity_counts.update(f32_as_le_bytes(&obs.base.entity_counts));
        self.hand_summary.update(f32_as_le_bytes(&obs.hand_summary));
        self.menu.update(f32_as_le_bytes(&obs.menu[..MENU_LEN]));
        self.menu_high.update(f32_as_le_bytes(&obs.menu_high[..MENU_LEN]));
        self.menu_hidden.update(f32_as_le_bytes(&obs.menu_hidden[..MENU_LEN]));
        self.menu_discard.update(f32_as_le_bytes(&obs.menu_discard.as_ref().unwrap()[..MENU_LEN]));
        self.menu_discard_ratio
            .update(f32_as_le_bytes(&obs.menu_discard_ratio.as_ref().unwrap()[..MENU_LEN]));
        let sr = obs.shop_refs.as_ref().expect("v3 shop_refs");
        debug_assert_eq!(sr.base.len(), 64 * SHOP_BASE_WIDTH_V3);
        self.shop_base.update(f32_as_le_bytes(&sr.base));
        self.shop_cards.update(f32_as_le_bytes(&sr.cards));
        for (dst, &x) in self.shop_refs_u8_buf.iter_mut().zip(&sr.refs) {
            assert!((0.0..=255.0).contains(&x), "shop_refs out of u8 range: {x}");
            let u = x as u8;
            assert_eq!(f32::from(u), x, "non-integer shop_ref {x}");
            *dst = u;
        }
        self.shop_refs.update(&self.shop_refs_u8_buf);
        self.v3.update(f32_as_le_bytes(obs.v3.as_ref().expect("v3 key")));
        env.action_masks_u8_into(&mut self.mask_buf).unwrap();
        self.masks.update(&self.mask_buf);
    }

    fn finish(self) -> BTreeMap<&'static str, String> {
        let hex = |h: Sha256| {
            let d = h.finalize();
            let mut s = String::with_capacity(64);
            for b in d {
                use std::fmt::Write as _;
                let _ = write!(s, "{b:02x}");
            }
            s
        };
        let mut m = BTreeMap::new();
        m.insert("global", hex(self.global));
        m.insert("hand_card", hex(self.hand_card));
        m.insert("joker", hex(self.joker));
        m.insert("consumable", hex(self.consumable));
        m.insert("shop_item", hex(self.shop_item));
        m.insert("pack_card", hex(self.pack_card));
        m.insert("entity_counts", hex(self.entity_counts));
        m.insert("hand_summary", hex(self.hand_summary));
        m.insert("menu", hex(self.menu));
        m.insert("menu_high", hex(self.menu_high));
        m.insert("menu_hidden", hex(self.menu_hidden));
        m.insert("menu_discard", hex(self.menu_discard));
        m.insert("menu_discard_ratio", hex(self.menu_discard_ratio));
        m.insert("shop_base", hex(self.shop_base));
        m.insert("shop_cards", hex(self.shop_cards));
        m.insert("shop_refs", hex(self.shop_refs));
        m.insert("v3", hex(self.v3));
        m.insert("masks", hex(self.masks));
        m.insert("rewards_dones_info", hex(self.rewards_dones_info));
        m
    }
}

fn make_v3_training_vec(threads: usize) -> NativeVecEnv {
    let envs: Vec<NativeEnv> = (0..8)
        .map(|i| {
            let cfg = EnvConfig {
                seed_prefix: format!("TRAIN1x{i}"),
                actions: ACTIONS_V3,
                max_steps: 1000,
                honest_menu: true,
                discard_menu: true,
                discard_draws: 6,
                shop_actions: true,
                shop_cap: None,
                shop_swaps: false,
                obs_version: ObsVersion::V3,
                reward_mode: RewardMode::V3,
                shop_visit_cap: Some(30),
                hand_cap: 8,
                joker_moves: false,
                tarot_steps: false,
                hand_moves: false,
            };
            cfg.check().unwrap();
            NativeEnv::new(cfg)
        })
        .collect();
    NativeVecEnv::new(envs, threads).unwrap()
}

/// Replay a captured 8×1024 workload (`0`, `100m`, or `stress`) and assert bit-exact SHA-256 match
/// on every single one of the 18 observation & action-mask slabs against the captured baseline.
fn run_oracle_a_workload(kind: &str, json_path: &Path) -> (usize, usize, f64) {
    let text = std::fs::read_to_string(json_path).unwrap_or_else(|e| panic!("read {}: {e}", json_path.display()));
    let val: serde_json::Value = serde_json::from_str(&text).unwrap();
    let ids: Vec<Vec<usize>> = val["ids"]
        .as_array()
        .unwrap()
        .iter()
        .map(|row| row.as_array().unwrap().iter().map(|x| x.as_u64().unwrap() as usize).collect())
        .collect();
    let expected_obs = val["obs"].as_object().unwrap();
    assert_eq!(ids.len(), 1024, "{kind}: expected 1024 steps");
    assert_eq!(ids[0].len(), 8, "{kind}: expected 8 envs");

    let mut vec = make_v3_training_vec(4);
    let mut hashers = RolloutSlabHashers::new();
    let t0 = Instant::now();

    // Reset all 8 envs with episode_count = 0 and unseeded TRAIN1x{i}_0 deals.
    vec.map(&|_i, env| {
        env.base.episode_count = 0;
        env.reset_ref_fast(None).unwrap();
    });
    for i in 0..8 {
        hashers.push_env(&vec.env(i));
    }

    let mut episodes_done = 0usize;
    for (t, acts) in ids.iter().enumerate() {
        let step_meta: Vec<(f32, bool, String)> = vec.map(&|i, env| {
            let (_obs, meta) = env.step_ref_fast(acts[i]).unwrap();
            let done = meta.terminated || meta.truncated;
            let info_tag = if done {
                env.reset_ref_fast(None).unwrap();
                format!("{:?}|{}|{}", meta.info, env.base.game_seed, env.base.episode_count)
            } else {
                String::new()
            };
            (meta.reward as f32, done, info_tag)
        });
        for (rw, done, tag) in &step_meta {
            hashers.rewards_dones_info.update(rw.to_le_bytes());
            hashers.rewards_dones_info.update([u8::from(*done)]);
            if *done {
                episodes_done += 1;
                hashers.rewards_dones_info.update(tag.as_bytes());
            }
        }
        if t + 1 < 1024 {
            for i in 0..8 {
                hashers.push_env(&vec.env(i));
            }
        }
    }

    let got = hashers.finish();
    let mut mismatched = Vec::new();
    for (k, exp_v) in expected_obs {
        let exp = exp_v.as_str().unwrap();
        let actual = got.get(k.as_str()).unwrap_or_else(|| panic!("missing slab {k}"));
        if actual != exp {
            mismatched.push(format!("{k}: got={actual} want={exp}"));
        }
    }
    assert!(
        mismatched.is_empty(),
        "Oracle A [{kind}] 0.0 ULP MISMATCH on {} slab(s):\n  {}",
        mismatched.len(),
        mismatched.join("\n  ")
    );
    (ids.len() * 8, episodes_done, t0.elapsed().as_secs_f64())
}

#[test]
fn oracle_a_real_24576_replay() {
    let dir = std::env::var("PERF_DETOUR_BENCH_DIR").unwrap_or_else(|_| "/tmp/perf_detour_bench".to_owned());
    let kinds = ["0", "100m", "stress"];
    let paths: Vec<(String, std::path::PathBuf)> = kinds
        .iter()
        .map(|k| ((*k).to_owned(), Path::new(&dir).join(format!("inputs_{k}.json"))))
        .collect();

    if paths.iter().all(|(_, p)| p.exists()) {
        let mut total_steps = 0usize;
        let mut total_eps = 0usize;
        let t_all = Instant::now();
        for (kind, path) in &paths {
            let (steps, eps, dt) = run_oracle_a_workload(kind, path);
            println!(
                "oracle_a_real_24576_replay [{kind:6}]: PASS — {steps} transitions, 18/18 slabs SHA-256 bit-exact, {eps} episodes done ({:.2}s)",
                dt
            );
            total_steps += steps;
            total_eps += eps;
        }
        assert_eq!(total_steps, 24_576);
        println!(
            "oracle_a_real_24576_replay: ALL 3 WORKLOADS PASS — {total_steps} transitions, {total_eps} episodes, 0 diffs ({:.2}s)",
            t_all.elapsed().as_secs_f64()
        );
        return;
    }

    // Self-contained fallback when `/tmp/perf_detour_bench/inputs_*.json` is absent:
    // Replay 24,576 deterministic transitions through two independent V3 NativeVecEnvs (1-thread
    // vs 4-thread) and verify every observation slab, action mask, reward, done, and info matches.
    println!(
        "oracle_a_real_24576_replay: {dir}/inputs_{{0,100m,stress}}.json not found; running self-contained 24,576-step fallback"
    );
    let mut vec_a = make_v3_training_vec(1);
    let mut vec_b = make_v3_training_vec(4);
    vec_a.map(&|_i, e| {
        e.reset_ref_fast(None).unwrap();
    });
    vec_b.map(&|_i, e| {
        e.reset_ref_fast(None).unwrap();
    });
    let mut rng = SplitMix64::new(0x0AAC_1EA0_0002_4576);
    let mut mask = vec![0u8; ACTIONS_V3];
    for t in 0..3_072usize {
        let mut acts = [0usize; 8];
        for i in 0..8 {
            vec_a.env(i).action_masks_u8_into(&mut mask).unwrap();
            let legal: Vec<usize> = mask.iter().enumerate().filter(|&(_, &m)| m != 0).map(|(a, _)| a).collect();
            acts[i] = legal[rng.range(legal.len())];
        }
        let ra = vec_a.map(&|i, e| {
            let (obs, m) = e.step_ref_fast(acts[i]).unwrap();
            let done = m.terminated || m.truncated;
            let o = obs.clone();
            if done {
                e.reset_ref_fast(None).unwrap();
            }
            (o, m.reward.to_bits(), done)
        });
        let rb = vec_b.map(&|i, e| {
            let (obs, m) = e.step_ref_fast(acts[i]).unwrap();
            let done = m.terminated || m.truncated;
            let o = obs.clone();
            if done {
                e.reset_ref_fast(None).unwrap();
            }
            (o, m.reward.to_bits(), done)
        });
        assert_eq!(ra, rb, "fallback replay mismatch at step {t}");
    }
    println!("oracle_a_real_24576_replay (fallback): PASS — 24,576 transitions bit-exact");
}

// =================================================================================================
// ORACLE B4: Pillar 3 Adversarial `score_bounds_v2` & `compute_discard_menu_v2` Differential Check
// =================================================================================================

#[test]
fn oracle_b_pillar3_bounds_and_discard_traps() {
    let mut rng = SplitMix64::new(0x0003_D15C_A2D0_0001);
    let t0 = Instant::now();
    let mut checked_boards = 0usize;

    let scenarios: &[(&str, BlindId, &[CenterId], bool)] = &[
        ("plain_small", blinds::BL_SMALL, &[], false),
        ("tooth_bull_boot_matador", blinds::BL_TOOTH, &[centers::J_BULL, centers::J_BOOTSTRAPS, centers::J_MATADOR], false),
        ("hook_baron_steel_rf", blinds::BL_HOOK, &[centers::J_BARON, centers::J_RAISED_FIST, centers::J_MIME], false),
        ("bell_blackboard_smeared", blinds::BL_FINAL_BELL, &[centers::J_BLACKBOARD, centers::J_SMEARED], false),
        ("flint_lucky_oops_cat", blinds::BL_FLINT, &[centers::J_OOPS, centers::J_LUCKY_CAT, centers::J_BLOODSTONE], false),
        ("arm_space_obelisk", blinds::BL_ARM, &[centers::J_SPACE, centers::J_OBELISK, centers::J_BLUEPRINT], false),
        ("ox_bull_runner", blinds::BL_OX, &[centers::J_BULL, centers::J_RUNNER, centers::J_SQUARE], false),
        ("psychic_splash_ff", blinds::BL_PSYCHIC, &[centers::J_SPLASH, centers::J_FOUR_FINGERS, centers::J_SHORTCUT], false),
        ("house_facedown", blinds::BL_HOUSE, &[centers::J_JOKER, centers::J_PHOTOGRAPH], true),
        ("stone_midas_vampire", blinds::BL_SMALL, &[centers::J_PAREIDOLIA, centers::J_MIDAS_MASK, centers::J_VAMPIRE], false),
    ];

    for &(name, blind_id, joker_ids, with_facedown) in scenarios {
        let mut g = fresh_selecting_hand(centers::B_RED, &format!("P3_{name}"));
        g.debug_set(SetField::Money(25.0));
        g.gs.current_round.discards_left = 3.0;
        g.gs.current_round.hands_left = 2.0;
        for &jc in joker_ids {
            add_joker_with_mods(&mut g, jc, Some(EditionKind::Holo), false, &mut rng);
        }
        // Give hand mixed enhancements (Stone, Lucky, Steel, Glass, Wild, Red Seal)
        {
            let mut h = g.gs.areas.hand_mut();
            if h.len() >= 6 {
                h[0].set_ability(centers::M_LUCKY, 0.0);
                h[1].set_ability(centers::M_STEEL, 0.0);
                h[2].set_ability(centers::M_STONE, 0.0);
                h[3].set_ability(centers::M_GLASS, 0.0);
                h[4].set_ability(centers::M_WILD, 0.0);
                h[5].seal = Some(Seal::Red);
                if with_facedown {
                    h[1].facing = Facing::Back;
                }
            }
        }
        configure_blind(&mut g, blind_id, false, &mut rng);
        // Set high blind target so the discard menu never short-circuits at `Gate::Clears`.
        if let Some(b) = g.gs.blind.as_mut() {
            b.chips = 1_000_000_000.0;
        }

        // 1. Verify `score_bounds_v2` against independent `Scorer(View::Honest)` + `structural_combos_v2`
        let got_bounds = score_bounds_v2(&g, g.gs.phase).unwrap().expect("SelectingHand bounds");
        let mut ref_scorer = Scorer::new(&g, View::Honest, None).unwrap();
        let ref_combos = structural_combos_v2(ref_scorer.hand(), &ref_scorer.hand_stones());
        assert_eq!(got_bounds.entries.len(), ref_combos.len(), "{name}: bounds len mismatch");
        for (entry, combo) in got_bounds.entries.iter().zip(&ref_combos) {
            let (lo, hi) = ref_scorer.bounds(combo).unwrap();
            assert_eq!(entry.low, PyInt::from_f64(lo.total).unwrap(), "{name}: low mismatch on {combo:?}");
            assert_eq!(entry.high, PyInt::from_f64(hi.total).unwrap(), "{name}: high mismatch on {combo:?}");
            assert_eq!(entry.low_type, lo.hand_type, "{name}: low_type mismatch on {combo:?}");
        }

        // 2. Verify `compute_discard_menu_v2` (uses `DiscardBatchScorer`) bit-exact against
        //    independent `Scorer(View::Discard)` (`best_low_v2`) across all keep sets × 6 draws.
        if !with_facedown {
            let hand_len = g.gs.areas.hand().len();
            let mut table = Vec::new();
            for mask in 1usize..(1usize << hand_len.min(8)) {
                if mask.count_ones() <= 5 {
                    let cards: Vec<u32> = (0..hand_len.min(8))
                        .filter(|&i| (mask & (1 << i)) != 0)
                        .map(|i| i as u32)
                        .collect();
                    table.push(TableEntry::new(balatro_native::discard::DISCARD_TYPE, None, Some(cards)));
                }
            }
            let memo = DiscardsLeftMemo { value: Some(PyInt::from(3i64)) };
            let mut p = vec![0.0f32; table.len()];
            let mut r = vec![0.0f32; table.len()];
            let seed = compute_discard_menu_v2(
                &g,
                g.gs.phase,
                Some(&got_bounds),
                &table,
                6,
                &memo,
                &mut p,
                &mut r,
            )
            .unwrap()
            .expect("discard menu should draw when blind.chips = 1e9");

            // Independent reference calculation using `best_low_v2` (unbatched `Scorer(View::Discard)`).
            let hand_cards: Vec<&Card> = g.gs.areas.hand().iter().collect();
            let keys: Vec<_> = hand_cards.iter().map(|c| card_key(c)).collect();
            let stones: Vec<bool> = hand_cards.iter().map(|c| public::is_stone(c)).collect();
            let pool: Vec<u32> = public::public_pool(g.gs.areas.deck().iter())
                .unwrap()
                .into_iter()
                .map(|c| c.sort_id)
                .collect();
            let mut best_e = &got_bounds.entries[0];
            for e in &got_bounds.entries[1..] {
                if e.low > best_e.low {
                    best_e = e;
                }
            }
            let best_idx: Vec<usize> = best_e.combo.iter().map(|&i| i as usize).collect();
            let hands_left = PyInt::ZERO.py_max(PyInt::from_f64(g.gs.current_round.hands_left).unwrap().sub(&PyInt::from(1i64)));
            let discards_left = PyInt::from_f64(g.gs.current_round.discards_left).unwrap();
            let ref_seed = public::state_seed_v2(&hand_cards, pool.len(), &got_bounds.need, &hands_left, &discards_left).unwrap();
            assert_eq!(seed, ref_seed, "{name}: discard seed mismatch");
            let mut nprng = NpRng::default_rng(u128::from(ref_seed));
            let mut p_ref = vec![0.0f32; table.len()];
            let mut r_ref = vec![0.0f32; table.len()];
            let draws_i = PyInt::from(6usize);
            for keep in keep_sets_v2(&keys, &stones, &best_idx) {
                let disc: Vec<u32> = (0..hand_len).filter(|i| !keep.contains(i)).map(|i| i as u32).collect();
                let Some(slot) = table.iter().position(|e| e.cards.as_deref() == Some(disc.as_slice())) else {
                    continue;
                };
                let k = disc.len().min(pool.len());
                let (mut hits, mut total) = (0usize, 0.0f64);
                for _ in 0..6 {
                    let idx = nprng.choice(pool.len(), k);
                    let mut ids: Vec<u32> = keep.iter().map(|&j| keys[j].sort_id).collect();
                    ids.extend(idx.iter().map(|&j| pool[j]));
                    let s = best_low_v2(&g, &ids).unwrap();
                    hits += usize::from(s >= got_bounds.need);
                    let ratio = s.truediv(&got_bounds.need).unwrap();
                    total += if ratio < 3.0 { ratio } else { 3.0 };
                }
                p_ref[slot] = PyInt::from(hits).truediv(&draws_i).unwrap() as f32;
                r_ref[slot] = (total / 6.0) as f32;
            }
            for i in 0..table.len() {
                assert_eq!(
                    p[i].to_bits(),
                    p_ref[i].to_bits(),
                    "{name}: menu_discard[{i}] bit diff: got={} want={}",
                    p[i],
                    p_ref[i]
                );
                assert_eq!(
                    r[i].to_bits(),
                    r_ref[i].to_bits(),
                    "{name}: menu_discard_ratio[{i}] bit diff: got={} want={}",
                    r[i],
                    r_ref[i]
                );
            }
        }
        checked_boards += 1;
    }

    println!(
        "oracle_b_pillar3_bounds_and_discard_traps: PASS — {checked_boards} adversarial boards verified ({:.2}s)",
        t0.elapsed().as_secs_f64()
    );
}

#[test]
fn oracle_b_pillar3_memo_traps() {
    use balatro_native::discard::{score_bounds_and_discard_menu_v2_paired, DiscardScratch};

    let mut rng = SplitMix64::new(0x0003_AE40_7AA9_0001);
    let t0 = Instant::now();

    // Helper: run atomic `score_bounds_and_discard_menu_v2_paired` (exercising BOTH Honest-seeded
    // memo AND cross-keep-set Discard memo via `StepCompiledCache`), and compare bit-exact against
    // independent `Scorer(View::Honest)` + unbatched `best_low_v2`.
    let verify_cached_pipeline = |name: &str, g: &mut Game| {
        if let Some(b) = g.gs.blind.as_mut() {
            b.chips = 1_000_000_000.0;
        }
        let hand_len = g.gs.areas.hand().len();
        let mut table = Vec::new();
        for mask in 1usize..(1usize << hand_len.min(8)) {
            if mask.count_ones() <= 5 {
                let cards: Vec<u32> = (0..hand_len.min(8))
                    .filter(|&i| (mask & (1 << i)) != 0)
                    .map(|i| i as u32)
                    .collect();
                table.push(TableEntry::new(balatro_native::discard::DISCARD_TYPE, None, Some(cards)));
            }
        }
        let memo = DiscardsLeftMemo {
            value: Some(PyInt::from_f64(g.gs.current_round.discards_left).unwrap()),
        };
        let mut scratch = DiscardScratch::default();
        let mut p = vec![0.0f32; table.len()];
        let mut r = vec![0.0f32; table.len()];
        let phase = g.gs.phase;
        let (bounds_opt, seed_opt, dirty) = score_bounds_and_discard_menu_v2_paired(
            g,
            phase,
            &table,
            6,
            &memo,
            &mut p,
            &mut r,
            &mut scratch,
        )
        .unwrap();
        let got_bounds = bounds_opt.expect("SelectingHand bounds");

        // Verify bounds vs independent Scorer(View::Honest)
        let mut ref_scorer = Scorer::new(g, View::Honest, None).unwrap();
        let ref_combos = structural_combos_v2(ref_scorer.hand(), &ref_scorer.hand_stones());
        assert_eq!(got_bounds.entries.len(), ref_combos.len(), "{name}: bounds len mismatch");
        for (entry, combo) in got_bounds.entries.iter().zip(&ref_combos) {
            let (lo, hi) = ref_scorer.bounds(combo).unwrap();
            assert_eq!(entry.low, PyInt::from_f64(lo.total).unwrap(), "{name}: low mismatch on {combo:?}");
            assert_eq!(entry.high, PyInt::from_f64(hi.total).unwrap(), "{name}: high mismatch on {combo:?}");
            assert_eq!(entry.low_type, lo.hand_type, "{name}: low_type mismatch on {combo:?}");
        }

        let seed = seed_opt.expect("{name}: discard menu should draw");
        // Verify dirty bound: every slot >= dirty must be strictly +0.0
        for i in dirty..table.len() {
            assert_eq!(p[i].to_bits(), 0, "{name}: p[{i}] >= dirty ({dirty}) non-zero");
            assert_eq!(r[i].to_bits(), 0, "{name}: r[{i}] >= dirty ({dirty}) non-zero");
        }

        // Reference via unbatched `best_low_v2`
        let hand_cards: Vec<&Card> = g.gs.areas.hand().iter().collect();
        let keys: Vec<_> = hand_cards.iter().map(|c| card_key(c)).collect();
        let stones: Vec<bool> = hand_cards.iter().map(|c| public::is_stone(c)).collect();
        let pool: Vec<u32> = public::public_pool(g.gs.areas.deck().iter())
            .unwrap()
            .into_iter()
            .map(|c| c.sort_id)
            .collect();
        let mut best_e = &got_bounds.entries[0];
        for e in &got_bounds.entries[1..] {
            if e.low > best_e.low {
                best_e = e;
            }
        }
        let best_idx: Vec<usize> = best_e.combo.iter().map(|&i| i as usize).collect();
        let hands_left = PyInt::ZERO
            .py_max(PyInt::from_f64(g.gs.current_round.hands_left).unwrap().sub(&PyInt::from(1i64)));
        let discards_left = PyInt::from_f64(g.gs.current_round.discards_left).unwrap();
        let ref_seed =
            public::state_seed_v2(&hand_cards, pool.len(), &got_bounds.need, &hands_left, &discards_left).unwrap();
        assert_eq!(seed, ref_seed, "{name}: discard seed mismatch");
        let mut nprng = NpRng::default_rng(u128::from(ref_seed));
        let mut p_ref = vec![0.0f32; table.len()];
        let mut r_ref = vec![0.0f32; table.len()];
        let draws_i = PyInt::from(6usize);
        for keep in keep_sets_v2(&keys, &stones, &best_idx) {
            let disc: Vec<u32> = (0..hand_len).filter(|i| !keep.contains(i)).map(|i| i as u32).collect();
            let Some(slot) = table.iter().position(|e| e.cards.as_deref() == Some(disc.as_slice())) else {
                continue;
            };
            let k = disc.len().min(pool.len());
            let (mut hits, mut total) = (0usize, 0.0f64);
            for _ in 0..6 {
                let idx = nprng.choice(pool.len(), k);
                let mut ids: Vec<u32> = keep.iter().map(|&j| keys[j].sort_id).collect();
                ids.extend(idx.iter().map(|&j| pool[j]));
                let s = best_low_v2(g, &ids).unwrap();
                hits += usize::from(s >= got_bounds.need);
                let ratio = s.truediv(&got_bounds.need).unwrap();
                total += if ratio < 3.0 { ratio } else { 3.0 };
            }
            p_ref[slot] = PyInt::from(hits).truediv(&draws_i).unwrap() as f32;
            r_ref[slot] = (total / 6.0) as f32;
        }
        for i in 0..table.len() {
            assert_eq!(
                p[i].to_bits(),
                p_ref[i].to_bits(),
                "{name}: cached menu_discard[{i}] bit diff: got={} want={}",
                p[i],
                p_ref[i]
            );
            assert_eq!(
                r[i].to_bits(),
                r_ref[i].to_bits(),
                "{name}: cached menu_discard_ratio[{i}] bit diff: got={} want={}",
                r[i],
                r_ref[i]
            );
        }
    };

    // 1. Blue Joker with short 2-card deck: different keep sets draw 1 vs 2 cards -> different drawn_deck_len!
    {
        let mut g = fresh_selecting_hand(centers::B_RED, "MEMO_BLUE_SHORT");
        g.gs.current_round.discards_left = 2.0;
        add_joker_with_mods(&mut g, centers::J_BLUE_JOKER, None, false, &mut rng);
        while g.gs.areas.deck().len() > 2 {
            g.gs.areas.remove(AreaId::Deck, 0);
        }
        verify_cached_pipeline("blue_joker_short_deck_2", &mut g);
    }

    // 2. Raised Fist + debuffed lowest card + rank ties + Red Seal + Mime
    {
        let mut g = fresh_selecting_hand(centers::B_RED, "MEMO_RF_MIME");
        g.gs.current_round.discards_left = 3.0;
        add_joker_with_mods(&mut g, centers::J_RAISED_FIST, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_MIME, None, false, &mut rng);
        set_hand_cards(
            &mut g,
            vec![
                make_playing_card(3001, Suit::Hearts, Rank::Ace, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3002, Suit::Spades, Rank::King, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3003, Suit::Clubs, Rank::Three, centers::C_BASE, None, Some(Seal::Red), 0.0, false, false),
                make_playing_card(3004, Suit::Diamonds, Rank::Three, centers::C_BASE, None, None, 0.0, true, false),
                make_playing_card(3005, Suit::Hearts, Rank::Two, centers::M_STONE, None, None, 0.0, false, false),
                make_playing_card(3006, Suit::Spades, Rank::Five, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3007, Suit::Clubs, Rank::Seven, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3008, Suit::Diamonds, Rank::Nine, centers::C_BASE, None, None, 0.0, false, false),
            ],
        );
        verify_cached_pipeline("raised_fist_debuffed_tie_red_mime", &mut g);
    }

    // 3. Baron + Mime + Red Seal Kings (1 Red-Seal King = 3 triggers vs 2 plain Kings = 4 triggers!)
    {
        let mut g = fresh_selecting_hand(centers::B_RED, "MEMO_BARON_MIME");
        g.gs.current_round.discards_left = 3.0;
        add_joker_with_mods(&mut g, centers::J_BARON, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_MIME, None, false, &mut rng);
        set_hand_cards(
            &mut g,
            vec![
                make_playing_card(3101, Suit::Hearts, Rank::King, centers::C_BASE, None, Some(Seal::Red), 0.0, false, false),
                make_playing_card(3102, Suit::Spades, Rank::King, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3103, Suit::Clubs, Rank::King, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3104, Suit::Diamonds, Rank::King, centers::C_BASE, None, Some(Seal::Red), 0.0, true, false),
                make_playing_card(3105, Suit::Hearts, Rank::Ace, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3106, Suit::Spades, Rank::Ace, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3107, Suit::Clubs, Rank::Five, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3108, Suit::Diamonds, Rank::Seven, centers::C_BASE, None, None, 0.0, false, false),
            ],
        );
        verify_cached_pipeline("baron_mime_red_seal_kings", &mut g);
    }

    // 4. Shoot the Moon + Mime + Red Seal Queens
    {
        let mut g = fresh_selecting_hand(centers::B_RED, "MEMO_STM_MIME");
        g.gs.current_round.discards_left = 3.0;
        add_joker_with_mods(&mut g, centers::J_SHOOT_THE_MOON, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_MIME, None, false, &mut rng);
        set_hand_cards(
            &mut g,
            vec![
                make_playing_card(3201, Suit::Hearts, Rank::Queen, centers::C_BASE, None, Some(Seal::Red), 0.0, false, false),
                make_playing_card(3202, Suit::Spades, Rank::Queen, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3203, Suit::Clubs, Rank::Queen, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3204, Suit::Diamonds, Rank::Queen, centers::C_BASE, None, None, 0.0, true, false),
                make_playing_card(3205, Suit::Hearts, Rank::Ace, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3206, Suit::Spades, Rank::Ten, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3207, Suit::Clubs, Rank::Four, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3208, Suit::Diamonds, Rank::Six, centers::C_BASE, None, None, 0.0, false, false),
            ],
        );
        verify_cached_pipeline("shoot_the_moon_mime_red_seal_queens", &mut g);
    }

    // 5. Blackboard + Smeared + debuffed Wild
    {
        let mut g = fresh_selecting_hand(centers::B_RED, "MEMO_BB_WILD");
        g.gs.current_round.discards_left = 3.0;
        add_joker_with_mods(&mut g, centers::J_BLACKBOARD, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_SMEARED, None, false, &mut rng);
        set_hand_cards(
            &mut g,
            vec![
                make_playing_card(3301, Suit::Spades, Rank::Ace, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3302, Suit::Clubs, Rank::King, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3303, Suit::Hearts, Rank::Queen, centers::M_WILD, None, None, 0.0, false, false),
                make_playing_card(3304, Suit::Diamonds, Rank::Jack, centers::M_WILD, None, None, 0.0, true, false),
                make_playing_card(3305, Suit::Spades, Rank::Ten, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3306, Suit::Clubs, Rank::Nine, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3307, Suit::Hearts, Rank::Two, centers::M_STONE, None, None, 0.0, false, false),
                make_playing_card(3308, Suit::Diamonds, Rank::Five, centers::C_BASE, None, None, 0.0, false, false),
            ],
        );
        verify_cached_pipeline("blackboard_smeared_debuffed_wild", &mut g);
    }

    // 6. Steel + Mime + Red Seal (pure multiplicative held mode)
    {
        let mut g = fresh_selecting_hand(centers::B_RED, "MEMO_STEEL_MIME");
        g.gs.current_round.discards_left = 3.0;
        add_joker_with_mods(&mut g, centers::J_MIME, None, false, &mut rng);
        set_hand_cards(
            &mut g,
            vec![
                make_playing_card(3401, Suit::Hearts, Rank::Ace, centers::M_STEEL, None, Some(Seal::Red), 0.0, false, false),
                make_playing_card(3402, Suit::Spades, Rank::King, centers::M_STEEL, None, None, 0.0, false, false),
                make_playing_card(3403, Suit::Clubs, Rank::Queen, centers::M_STEEL, None, None, 0.0, false, false),
                make_playing_card(3404, Suit::Diamonds, Rank::Jack, centers::M_STEEL, None, None, 0.0, true, false),
                make_playing_card(3405, Suit::Hearts, Rank::Ten, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3406, Suit::Spades, Rank::Ten, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3407, Suit::Clubs, Rank::Four, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3408, Suit::Diamonds, Rank::Six, centers::C_BASE, None, None, 0.0, false, false),
            ],
        );
        verify_cached_pipeline("steel_mime_red_seal", &mut g);
    }

    // 7. Mixed Steel + Shoot the Moon + Raised Fist (hand order matters -> must fail closed on memo!)
    {
        let mut g = fresh_selecting_hand(centers::B_RED, "MEMO_MIXED_HELD");
        g.gs.current_round.discards_left = 3.0;
        add_joker_with_mods(&mut g, centers::J_SHOOT_THE_MOON, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_RAISED_FIST, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_MIME, None, false, &mut rng);
        set_hand_cards(
            &mut g,
            vec![
                make_playing_card(3501, Suit::Hearts, Rank::Queen, centers::M_STEEL, None, Some(Seal::Red), 0.0, false, false),
                make_playing_card(3502, Suit::Spades, Rank::Two, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3503, Suit::Clubs, Rank::King, centers::M_STEEL, None, None, 0.0, false, false),
                make_playing_card(3504, Suit::Diamonds, Rank::Queen, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3505, Suit::Hearts, Rank::Ace, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3506, Suit::Spades, Rank::Ace, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3507, Suit::Clubs, Rank::Eight, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3508, Suit::Diamonds, Rank::Nine, centers::C_BASE, None, None, 0.0, false, false),
            ],
        );
        verify_cached_pipeline("mixed_steel_stm_rf_order_sensitive", &mut g);
    }

    // 8. Reserved Parking + Bull + Bootstraps (held face cards change dollars -> must fail closed!)
    {
        let mut g = fresh_selecting_hand(centers::B_RED, "MEMO_RESPARK_BULL");
        g.debug_set(SetField::Money(18.0));
        g.gs.current_round.discards_left = 3.0;
        g.gs.probabilities_normal = 2.0; // make Reserved Parking 100% deterministic in High, 0% in Low
        add_joker_with_mods(&mut g, centers::J_RESERVED_PARKING, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_BULL, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_BOOTSTRAPS, None, false, &mut rng);
        set_hand_cards(
            &mut g,
            vec![
                make_playing_card(3601, Suit::Hearts, Rank::King, centers::C_BASE, None, Some(Seal::Red), 0.0, false, false),
                make_playing_card(3602, Suit::Spades, Rank::Queen, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3603, Suit::Clubs, Rank::Jack, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3604, Suit::Diamonds, Rank::Ten, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3605, Suit::Hearts, Rank::Ace, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3606, Suit::Spades, Rank::Two, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3607, Suit::Clubs, Rank::Three, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(3608, Suit::Diamonds, Rank::Four, centers::C_BASE, None, None, 0.0, false, false),
            ],
        );
        verify_cached_pipeline("reserved_parking_bull_bootstraps", &mut g);
    }

    // 9. The Tooth + Bull + Bootstraps (Honest Tooth bounds must NOT poison Discard memo!)
    {
        let mut g = fresh_selecting_hand(centers::B_RED, "MEMO_TOOTH_BULL");
        g.debug_set(SetField::Money(24.0));
        g.gs.current_round.discards_left = 3.0;
        add_joker_with_mods(&mut g, centers::J_BULL, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_BOOTSTRAPS, None, false, &mut rng);
        configure_blind(&mut g, blinds::BL_TOOTH, false, &mut rng);
        verify_cached_pipeline("tooth_bull_no_honest_memo_poison", &mut g);
    }

    // 10. The Hook + Blue Joker (Hook discards 2 held cards)
    {
        let mut g = fresh_selecting_hand(centers::B_RED, "MEMO_HOOK_BLUE");
        g.gs.current_round.discards_left = 3.0;
        add_joker_with_mods(&mut g, centers::J_BLUE_JOKER, None, false, &mut rng);
        add_joker_with_mods(&mut g, centers::J_BARON, None, false, &mut rng);
        configure_blind(&mut g, blinds::BL_HOOK, false, &mut rng);
        verify_cached_pipeline("hook_blue_joker_baron", &mut g);
    }

    println!(
        "oracle_b_pillar3_memo_traps: PASS — 10 memoization trap boards verified ({:.2}s)",
        t0.elapsed().as_secs_f64()
    );
}

#[test]
fn oracle_b_pillar3_dirty_span_and_reset_invariants() {
    let cfg = EnvConfig {
        seed_prefix: "P3DIRTY".to_owned(),
        actions: ACTIONS_V3,
        max_steps: 1000,
        honest_menu: true,
        discard_menu: true,
        discard_draws: 6,
        shop_actions: true,
        shop_cap: None,
        shop_swaps: false,
        obs_version: ObsVersion::V3,
        reward_mode: RewardMode::V3,
        shop_visit_cap: Some(30),
        hand_cap: 8,
        joker_moves: false,
        tarot_steps: false,
        hand_moves: false,
    };
    cfg.check().unwrap();
    let mut env = NativeEnv::new(cfg);
    env.reset_ref_fast(None).unwrap();

    let mut rng = SplitMix64::new(0x0003_D1A7_7000_0001);
    let mut mask = vec![0u8; ACTIONS_V3];
    let mut seen_selecting = 0usize;
    let mut seen_non_selecting = 0usize;
    let mut seen_resets = 0usize;

    let check_dirty = |env: &NativeEnv, step: usize| {
        assert!(env.menu_tail_all_zero(436), "step {step}: menu tail beyond 436 non-zero");
        let (dm, dd) = env.menu_dirty_counts();
        assert!(dm <= 436, "step {step}: dirty_menu={dm} > 436");
        assert!(dd <= 436, "step {step}: dirty_discard={dd} > 436");
        let obs = env.last_obs();
        for i in dm..obs.menu.len() {
            assert_eq!(obs.menu[i].to_bits(), 0, "step {step}: menu[{i}] >= dm({dm}) non-zero");
            assert_eq!(obs.menu_high[i].to_bits(), 0, "step {step}: menu_high[{i}] >= dm({dm}) non-zero");
            assert_eq!(obs.menu_hidden[i].to_bits(), 0, "step {step}: menu_hidden[{i}] >= dm({dm}) non-zero");
        }
        let md = obs.menu_discard.as_ref().unwrap();
        let mr = obs.menu_discard_ratio.as_ref().unwrap();
        for i in dd..md.len() {
            assert_eq!(md[i].to_bits(), 0, "step {step}: menu_discard[{i}] >= dd({dd}) non-zero");
            assert_eq!(mr[i].to_bits(), 0, "step {step}: menu_discard_ratio[{i}] >= dd({dd}) non-zero");
        }
    };

    check_dirty(&env, 0);
    for step in 1..=2_000usize {
        if env.base.game().unwrap().gs.phase == jackdaw_core::state::Phase::SelectingHand {
            seen_selecting += 1;
        } else {
            seen_non_selecting += 1;
        }
        env.action_masks_u8_into(&mut mask).unwrap();
        let legal: Vec<usize> = mask.iter().enumerate().filter(|&(_, &m)| m != 0).map(|(a, _)| a).collect();
        let act = legal[rng.range(legal.len())];
        let (_obs, meta) = env.step_ref_fast(act).unwrap();
        check_dirty(&env, step);
        if meta.terminated || meta.truncated {
            seen_resets += 1;
            env.reset_ref_fast(None).unwrap();
            check_dirty(&env, step);
        }
    }
    assert!(seen_selecting > 100 && seen_non_selecting > 100 && seen_resets >= 3);
    println!(
        "oracle_b_pillar3_dirty_span_and_reset_invariants: PASS — 2000 steps (selecting={seen_selecting}, non_selecting={seen_non_selecting}, resets={seen_resets})"
    );
}

#[test]
fn oracle_a_100m_fast_path_hit_rate() {
    use balatro_native::fast_scorer::{CompiledBoard, CompileReject, MiniCardPool};

    let bench_dir = Path::new("/tmp/perf_detour_bench");
    let inp_path = bench_dir.join("inputs_100m.json");
    if !inp_path.exists() {
        println!("oracle_a_100m_fast_path_hit_rate: SKIP ({} absent)", inp_path.display());
        return;
    }
    let data = std::fs::read(&inp_path).unwrap();
    let v: serde_json::Value = serde_json::from_slice(&data).unwrap();
    let rows = v["ids"].as_array().unwrap();

    let mut envs: Vec<NativeEnv> = (0..8)
        .map(|i| {
            let cfg = EnvConfig {
                seed_prefix: format!("TRAIN1x{i}"),
                actions: ACTIONS_V3,
                max_steps: 1000,
                honest_menu: true,
                discard_menu: true,
                discard_draws: 6,
                shop_actions: true,
                shop_cap: None,
                shop_swaps: false,
                obs_version: ObsVersion::V3,
                reward_mode: RewardMode::V3,
                shop_visit_cap: Some(30),
                hand_cap: 8,
                joker_moves: false,
                tarot_steps: false,
                hand_moves: false,
            };
            cfg.check().unwrap();
            let mut env = NativeEnv::new(cfg);
            env.base.episode_count = 0;
            let _ = env.reset_ref_fast(None).unwrap();
            env
        })
        .collect();

    let mut sh_steps = 0usize;
    let mut sh_hits = 0usize;
    let mut rejects: BTreeMap<CompileReject, usize> = BTreeMap::new();
    let mut face_down_skips = 0usize;
    let mut pool = MiniCardPool::default();

    let mut check_game = |g: &Game| {
        if g.gs.phase != jackdaw_core::state::Phase::SelectingHand {
            return;
        }
        sh_steps += 1;
        let any_fd = g.gs.areas.hand().iter().any(|c| c.facing == Facing::Back);
        if any_fd {
            face_down_skips += 1;
            return;
        }
        match CompiledBoard::compile_for_scorer_checked(g) {
            Ok(_) => {
                if pool.populate_from_game(g) {
                    sh_hits += 1;
                } else {
                    *rejects.entry(CompileReject::NotSelectingHand).or_insert(0) += 1;
                }
            }
            Err(r) => {
                *rejects.entry(r).or_insert(0) += 1;
            }
        }
    };

    for env in &envs {
        check_game(env.base.game().unwrap());
    }
    for row in rows {
        let acts = row.as_array().unwrap();
        for (i, a) in acts.iter().enumerate() {
            let act = a.as_u64().unwrap() as usize;
            let (_obs, meta) = envs[i].step_ref_fast(act).unwrap();
            if meta.terminated || meta.truncated {
                let _ = envs[i].reset_ref_fast(None).unwrap();
            }
            check_game(envs[i].base.game().unwrap());
        }
    }

    let hit_pct = 100.0 * (sh_hits as f64) / (sh_steps.max(1) as f64);
    println!(
        "oracle_a_100m_fast_path_hit_rate: SelectingHand={sh_steps}, compiled_hits={sh_hits} ({hit_pct:.2}%), face_down_skips={face_down_skips}, rejects={rejects:?}"
    );
    assert!(
        hit_pct >= 95.0,
        "100M fast_path_hit_rate {hit_pct:.2}% is below required 95.0%! rejects={rejects:?}"
    );
}

// =================================================================================================
// ORACLE B5: GPT-6.3-Astra Blocker Regression Tests (5 Exact Adversarial Cases)
// =================================================================================================

#[test]
fn oracle_b_astra_blocker_regressions() {
    use balatro_native::discard::{
        compute_discard_menu_v2_cached, score_bounds_and_discard_menu_v2_paired, DiscardScratch,
    };

    let hook = active_hook();
    let mut rng = SplitMix64::new(0x00A5_7AA0_0001_0005);

    // Case 1: Midas Mask + Base King with custom `ability.bonus = 30.0` (expects 15, NOT 45!)
    {
        let mut g = fresh_selecting_hand(centers::B_RED, "ASTRA_MIDAS_BONUS");
        add_joker_with_mods(&mut g, centers::J_MIDAS_MASK, None, false, &mut rng);
        let mut king = make_playing_card(4001, Suit::Spades, Rank::King, centers::C_BASE, None, None, 0.0, false, false);
        king.ability.bonus = 30.0;
        set_hand_cards(&mut g, vec![king]);
        let want = reference_score_trial(&g, &[0], true).unwrap();
        let got = hook.fast_score_trial(&g, &[0]).unwrap();
        assert_eq!(want.total.to_bits(), 15.0f64.to_bits(), "Midas reference must be 15.0");
        assert_last_score_bit_exact(&got, &want, "astra_1_midas_base_bonus_30");
    }

    // Case 2: Hiker + Red-Seal Three with fractional `perma_bonus = 0.49999999999999883` (expects 17, NOT 16!)
    {
        let mut g = fresh_selecting_hand(centers::B_RED, "ASTRA_HIKER_FRACT");
        add_joker_with_mods(&mut g, centers::J_HIKER, None, false, &mut rng);
        let three = make_playing_card(
            4002,
            Suit::Hearts,
            Rank::Three,
            centers::C_BASE,
            None,
            Some(Seal::Red),
            0.49999999999999883,
            false,
            false,
        );
        set_hand_cards(&mut g, vec![three]);
        let want = reference_score_trial(&g, &[0], true).unwrap();
        let got = hook.fast_score_trial(&g, &[0]).unwrap();
        assert_eq!(want.total.to_bits(), 17.0f64.to_bits(), "Hiker reference must be 17.0");
        assert_last_score_bit_exact(&got, &want, "astra_2_hiker_red_seal_fract_perma");
    }

    // Case 3: Ordinary `j_joker` (+4 Mult) with custom `ability.x_mult = 2.0` (expects 2 Mult -> total = (5+2)*2 = 14, NOT 5 Mult -> 35!)
    {
        let mut g = fresh_selecting_hand(centers::B_RED, "ASTRA_JOKER_XMULT");
        add_joker_with_mods(&mut g, centers::J_JOKER, None, false, &mut rng);
        g.gs.areas.jokers_mut()[0].ability.x_mult = 2.0;
        let two = make_playing_card(4003, Suit::Clubs, Rank::Two, centers::C_BASE, None, None, 0.0, false, false);
        set_hand_cards(&mut g, vec![two]);
        let want = reference_score_trial(&g, &[0], true).unwrap();
        let got = hook.fast_score_trial(&g, &[0]).unwrap();
        assert_eq!(want.mult.to_bits(), 2.0f64.to_bits(), "j_joker custom x_mult reference must have mult=2.0");
        assert_last_score_bit_exact(&got, &want, "astra_3_joker_custom_x_mult_2");
    }

    // Case 3b: Lone `j_blueprint` (copy joker with no target!) carrying custom `ability.x_mult = 2.0` + base Two (expects 14.0, NOT 7.0!)
    {
        let mut g = fresh_selecting_hand(centers::B_RED, "ASTRA_BP_XMULT");
        add_joker_with_mods(&mut g, centers::J_BLUEPRINT, None, false, &mut rng);
        g.gs.areas.jokers_mut()[0].ability.x_mult = 2.0;
        let two = make_playing_card(4004, Suit::Spades, Rank::Two, centers::C_BASE, None, None, 0.0, false, false);
        set_hand_cards(&mut g, vec![two]);
        let want = reference_score_trial(&g, &[0], true).unwrap();
        let got = hook.fast_score_trial(&g, &[0]).unwrap();
        assert_eq!(want.total.to_bits(), 14.0f64.to_bits(), "lone Blueprint custom x_mult reference must be 14.0");
        assert_last_score_bit_exact(&got, &want, "astra_3b_lone_blueprint_custom_x_mult_2");
    }

    // Case 4: `j_erosion` with 51 area cards + 1 `pending_deck_bottom` stone (starting 52 -> expects +0 Mult, NOT +4 Mult!)
    {
        let mut g = fresh_selecting_hand(centers::B_RED, "ASTRA_EROSION_PENDING");
        g.gs.starting_deck_size = 52.0;
        add_joker_with_mods(&mut g, centers::J_EROSION, None, false, &mut rng);
        // Move 1 card from deck into `pending_deck_bottom` so area cards == 51, playing_card_count() == 52!
        let mut pending_stone = g.gs.areas.remove(AreaId::Deck, 0);
        pending_stone.set_ability(centers::M_STONE, 0.0);
        g.gs.sim.pending_deck_bottom.push(pending_stone);
        assert_eq!(g.playing_cards().count(), 51);
        assert_eq!(g.playing_card_count(), 52);
        let want = reference_score_trial(&g, &[0], true).unwrap();
        let got = hook.fast_score_trial(&g, &[0]).unwrap();
        assert_eq!(want.mult.to_bits(), 1.0f64.to_bits(), "Erosion reference must add +0 Mult (total mult=1.0)");
        assert_last_score_bit_exact(&got, &want, "astra_4_erosion_pending_deck_bottom");
    }

    // Case 5: Public `DiscardScratch` reuse across direct `score_bounds_v2_direct_mut` + `compute_discard_menu_v2_cached`
    // on hand A (both normal draw AND early exit AND skipped discard), followed by standalone `score_bounds_v2`
    // + `compute_discard_menu_v2_cached` on equal-length hand B!
    {
        let mut ga = fresh_selecting_hand(centers::B_RED, "ASTRA_SCRATCH_A");
        ga.gs.current_round.discards_left = 3.0;
        add_joker_with_mods(&mut ga, centers::J_JOKER, None, false, &mut rng);
        if let Some(b) = ga.gs.blind.as_mut() {
            b.chips = 1_000_000_000.0;
        }
        let mut gb = fresh_selecting_hand(centers::B_RED, "ASTRA_SCRATCH_B");
        gb.gs.current_round.discards_left = 3.0;
        add_joker_with_mods(&mut gb, centers::J_BARON, None, false, &mut rng);
        set_hand_cards(
            &mut gb,
            vec![
                make_playing_card(5001, Suit::Spades, Rank::King, centers::M_STEEL, None, Some(Seal::Red), 0.0, false, false),
                make_playing_card(5002, Suit::Hearts, Rank::King, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(5003, Suit::Clubs, Rank::Ace, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(5004, Suit::Diamonds, Rank::Ace, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(5005, Suit::Spades, Rank::Queen, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(5006, Suit::Hearts, Rank::Ten, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(5007, Suit::Clubs, Rank::Five, centers::C_BASE, None, None, 0.0, false, false),
                make_playing_card(5008, Suit::Diamonds, Rank::Three, centers::C_BASE, None, None, 0.0, false, false),
            ],
        );
        if let Some(b) = gb.gs.blind.as_mut() {
            b.chips = 1_000_000_000.0;
        }
        assert_eq!(ga.gs.areas.hand().len(), 8);
        assert_eq!(gb.gs.areas.hand().len(), 8);

        let mut table = Vec::new();
        for mask in 1usize..(1usize << 8) {
            if mask.count_ones() <= 5 {
                let cards: Vec<u32> = (0..8).filter(|&i| (mask & (1 << i)) != 0).map(|i| i as u32).collect();
                table.push(TableEntry::new(balatro_native::discard::DISCARD_TYPE, None, Some(cards)));
            }
        }
        let memo = DiscardsLeftMemo { value: Some(PyInt::from(3i64)) };

        // Reference on hand B using fresh uncached `compute_discard_menu_v2`
        let bounds_b = score_bounds_v2(&gb, gb.gs.phase).unwrap().unwrap();
        let mut p_ref = vec![0.0f32; table.len()];
        let mut r_ref = vec![0.0f32; table.len()];
        let seed_ref = compute_discard_menu_v2(&gb, gb.gs.phase, Some(&bounds_b), &table, 6, &memo, &mut p_ref, &mut r_ref)
            .unwrap()
            .expect("ref seed B");

        // Sub-case 5a: paired A -> standalone B + cached discard B with SAME scratch
        let phase_a = ga.gs.phase;
        {
            let mut scratch = DiscardScratch::default();
            let mut pa = vec![0.0f32; table.len()];
            let mut ra = vec![0.0f32; table.len()];
            let _ = score_bounds_and_discard_menu_v2_paired(&mut ga, phase_a, &table, 6, &memo, &mut pa, &mut ra, &mut scratch)
                .unwrap();
            let mut pb = vec![0.0f32; table.len()];
            let mut rb = vec![0.0f32; table.len()];
            let (seed_b, _) = compute_discard_menu_v2_cached(&gb, gb.gs.phase, Some(&bounds_b), &table, 6, &memo, &mut pb, &mut rb, &mut scratch)
                .unwrap();
            assert_eq!(seed_b, Some(seed_ref));
            for i in 0..table.len() {
                assert_eq!(pb[i].to_bits(), p_ref[i].to_bits(), "5a p[{i}] stale hand A reused!");
                assert_eq!(rb[i].to_bits(), r_ref[i].to_bits(), "5a r[{i}] stale hand A reused!");
            }
        }

        // Sub-case 5b: paired A with early-exit (discards_left=0) -> standalone B + cached discard B
        {
            let mut scratch = DiscardScratch::default();
            let zero_memo = DiscardsLeftMemo { value: Some(PyInt::ZERO) };
            let mut pa = vec![0.0f32; table.len()];
            let mut ra = vec![0.0f32; table.len()];
            let (_, seed_a, _) = score_bounds_and_discard_menu_v2_paired(&mut ga, phase_a, &table, 6, &zero_memo, &mut pa, &mut ra, &mut scratch)
                .unwrap();
            assert_eq!(seed_a, None, "early exit expected on discards_left=0");
            let mut pb = vec![0.0f32; table.len()];
            let mut rb = vec![0.0f32; table.len()];
            let (seed_b, _) = compute_discard_menu_v2_cached(&gb, gb.gs.phase, Some(&bounds_b), &table, 6, &memo, &mut pb, &mut rb, &mut scratch)
                .unwrap();
            assert_eq!(seed_b, Some(seed_ref));
            for i in 0..table.len() {
                assert_eq!(pb[i].to_bits(), p_ref[i].to_bits(), "5b p[{i}] stale hand A after early exit!");
                assert_eq!(rb[i].to_bits(), r_ref[i].to_bits(), "5b r[{i}] stale hand A after early exit!");
            }
        }

        // Sub-case 5d (exact Astra re-check case): clone A as B, mutate ONLY `jokers[0].ability.mult`
        // from 4.0 to 9.0 (keeping ALL card & joker sort_ids identical!), then standalone `score_bounds_v2`
        // + public `compute_discard_menu_v2_cached` on B with the SAME `DiscardScratch`!
        {
            let mut gb_same_ids = ga.clone();
            gb_same_ids.gs.areas.jokers_mut()[0].ability.mult = 9.0;
            let bounds_b2 = score_bounds_v2(&gb_same_ids, gb_same_ids.gs.phase).unwrap().unwrap();
            let mut p_ref2 = vec![0.0f32; table.len()];
            let mut r_ref2 = vec![0.0f32; table.len()];
            let seed_ref2 = compute_discard_menu_v2(&gb_same_ids, gb_same_ids.gs.phase, Some(&bounds_b2), &table, 6, &memo, &mut p_ref2, &mut r_ref2)
                .unwrap()
                .expect("ref seed B2");

            let mut scratch = DiscardScratch::default();
            let mut pa = vec![0.0f32; table.len()];
            let mut ra = vec![0.0f32; table.len()];
            let _ = score_bounds_and_discard_menu_v2_paired(&mut ga, phase_a, &table, 6, &memo, &mut pa, &mut ra, &mut scratch)
                .unwrap();
            let mut pb = vec![0.0f32; table.len()];
            let mut rb = vec![0.0f32; table.len()];
            let (seed_b2, _) = compute_discard_menu_v2_cached(&gb_same_ids, gb_same_ids.gs.phase, Some(&bounds_b2), &table, 6, &memo, &mut pb, &mut rb, &mut scratch)
                .unwrap();
            assert_eq!(seed_b2, Some(seed_ref2));
            for i in 0..table.len() {
                assert_eq!(pb[i].to_bits(), p_ref2[i].to_bits(), "5d p[{i}] stale board A reused with same IDs!");
                assert_eq!(rb[i].to_bits(), r_ref2[i].to_bits(), "5d r[{i}] stale board A reused with same IDs!");
            }
            // Also verify that mutating `ability.mult` from 4 -> 9 actually changed ratios so test is non-vacuous!
            assert_ne!(
                r_ref2.iter().map(|x| x.to_bits()).collect::<Vec<_>>(),
                ra.iter().map(|x| x.to_bits()).collect::<Vec<_>>(),
                "5d non-vacuous check: mult 4 vs 9 must produce distinct discard ratios"
            );
        }
    }

    println!("oracle_b_astra_blocker_regressions: PASS — all Astra blocker cases (1, 2, 3, 3b, 4, 5a, 5b, 5d) verified at 0.0 ULP");
}
