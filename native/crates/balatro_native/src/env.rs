//! The base layer (piece A): `BalatroEnvironment` (`jd env/balatro_env.py:50-270`) with `PyAdapter` on the
//! Python-table path, and the base part of `CompatGymEnv` (`scripts/compat_env.py:185-333`): the seed strings and
//! episode counter, the table RNG's seeding, the transactional live step, the 600-step cap, NotPorted →
//! truncated, refusal → error, end on win, `_build_obs` (`jd env/gymnasium_wrapper.py:494-510`), the episode
//! stats behind `balatro/*`, and the base `info`. Everything above (ObsCompat, the table, the summary, the
//! menus, RunWrapper) lives in the other pieces and in `native.rs`.

use jackdaw_core::game::Game;
use jackdaw_core::state::Phase;
use jackdaw_env::mask::{ActionMask, Legality};
use jackdaw_env::observation::Encoder;
use jackdaw_env::reward::StateSummary;

use crate::engine::{self, LiveStep};
use crate::nprng::NpRng;
use crate::types::{D_GLOBAL, ENTITY_WIDTHS, HAND_ROWS_V31, Info, InfoValue, MAX_COUNTS, MAX_COUNTS_V3, ObsError, TableEntry};

/// The base observation keys, padded and truncated exactly as `_build_obs`. The joker and consumable arrays are sized
/// to the v3 maxima (`MAX_COUNTS_V3`), the hand to v3.1's `hand_cap=32` (`HAND_ROWS_V31`); `caps` says how many rows
/// each key holds (`MAX_COUNTS` for v1/v2), and [`BaseObs::entity`] returns only those rows, so v1/v2/v3 bytes are
/// unchanged.
#[derive(Clone, Debug, PartialEq)]
pub struct BaseObs {
    pub global: [f32; D_GLOBAL],
    pub hand_card: [f32; HAND_ROWS_V31 * 15],
    pub joker: [f32; 8 * 15],
    pub consumable: [f32; 4 * 7],
    pub shop_item: [f32; 10 * 9],
    pub pack_card: [f32; 5 * 15],
    pub entity_counts: [f32; 5],
    /// Rows kept per entity array, in `ENTITY_KEYS` order (`ObsVersion::max_counts`).
    pub caps: [usize; 5],
}

impl Default for BaseObs {
    /// v1/v2 caps (`MAX_COUNTS`).
    fn default() -> BaseObs {
        BaseObs::with_caps(MAX_COUNTS)
    }
}

impl BaseObs {
    /// Zeros with `caps` rows per entity array; each cap at most `MAX_COUNTS_V3` (the hand at most `HAND_ROWS_V31`).
    pub fn with_caps(caps: [usize; 5]) -> BaseObs {
        let mut max = MAX_COUNTS_V3;
        max[0] = HAND_ROWS_V31;
        assert!(caps.iter().zip(max).all(|(c, m)| *c <= m), "caps {caps:?} above {max:?}");
        BaseObs {
            global: [0.0; D_GLOBAL],
            hand_card: [0.0; HAND_ROWS_V31 * 15],
            joker: [0.0; 120],
            consumable: [0.0; 28],
            shop_item: [0.0; 90],
            pack_card: [0.0; 75],
            entity_counts: [0.0; 5],
            caps,
        }
    }

    /// Entity array `k` in `ENTITY_KEYS` order, row-major `caps[k] x ENTITY_WIDTHS[k]`.
    pub fn entity(&self, k: usize) -> &[f32] {
        let n = self.caps[k] * ENTITY_WIDTHS[k];
        match k {
            0 => &self.hand_card[..n],
            1 => &self.joker[..n],
            2 => &self.consumable[..n],
            3 => &self.shop_item[..n],
            4 => &self.pack_card[..n],
            _ => panic!("entity {k}"),
        }
    }

    pub fn entity_mut(&mut self, k: usize) -> &mut [f32] {
        let n = self.caps[k] * ENTITY_WIDTHS[k];
        match k {
            0 => &mut self.hand_card[..n],
            1 => &mut self.joker[..n],
            2 => &mut self.consumable[..n],
            3 => &mut self.shop_item[..n],
            4 => &mut self.pack_card[..n],
            _ => panic!("entity {k}"),
        }
    }
}

/// `_build_obs(game_obs)` of the encoder v1 observation of `game` (`Encoder::encode`, which `env_view` calls):
/// `global` as is, each entity array's first `out.caps[k]` rows (rows past the cap dropped, zeros after
/// the area's cards), `entity_counts[k] = min(rows, cap)`.
pub fn encode_base(encoder: &mut Encoder, game: &Game, out: &mut BaseObs) {
    encode_base_with_move_jokers(encoder, game, out, None);
}

/// Same as [`encode_base`], optionally copying up to `MOVE_JOKER_ROWS` joker rows into `move_jokers`.
pub fn encode_base_with_move_jokers(
    encoder: &mut Encoder,
    game: &Game,
    out: &mut BaseObs,
    move_jokers: Option<&mut [f32]>,
) {
    let obs = encoder.encode(&game.gs);
    out.global.copy_from_slice(obs.global());
    let rows = obs.rows();
    for k in 0..5 {
        let w = ENTITY_WIDTHS[k];
        let n = rows[k].min(out.caps[k]);
        let src = &obs.entity(k)[..n * w];
        let dst = out.entity_mut(k);
        dst[..n * w].copy_from_slice(src);
        dst[n * w..].fill(0.0);
        out.entity_counts[k] = n as f32;
    }
    if let Some(mj) = move_jokers {
        let w = ENTITY_WIDTHS[1];
        let cap = mj.len() / w;
        let n = rows[1].min(cap);
        mj[..n * w].copy_from_slice(&obs.entity(1)[..n * w]);
        mj[n * w..].fill(0.0);
    }
}

/// `jackdaw._core`'s `Num` (`jd crates/jackdaw-py/src/gym.rs:86-98`): a `GameState` number arrives in
/// Python as an int when it is a whole number below 9e15, else as a float.
pub fn num_info(x: f64) -> InfoValue {
    if x.is_finite() && x.fract() == 0.0 && x.abs() < 9.0e15 {
        InfoValue::int(x as i128)
    } else {
        InfoValue::Float(x)
    }
}

/// The outcome of one base step.
#[derive(Clone, Debug, PartialEq)]
pub struct BaseStep {
    pub terminated: bool,
    pub truncated: bool,
    /// `info["not_ported"]`: the NotPortedError message.
    pub not_ported: Option<String>,
}

/// BalatroEnvironment + CompatGymEnv's base state. One per env.
#[derive(Clone, Debug)]
pub struct BaseEnv {
    game: Option<Game>,
    encoder: Encoder,
    /// The vanilla mask of the current state (`env_view`'s mask; Python's `last_mask` and the table's input).
    mask: ActionMask,
    pub seed_prefix: String,
    pub max_steps: u64,
    pub end_on_win: bool,
    /// `BalatroEnvironment._episode_count`: resets so far (seeded ones included).
    pub episode_count: u64,
    /// `BalatroEnvironment._step_count`.
    pub step_count: u64,
    /// The game seed string of the current episode.
    pub game_seed: String,
    /// `CompatGymEnv._np_rng`: the table RNG (piece E draws from it).
    pub np_rng: NpRng,
    /// `BalatroEnvironment._state`: the summary of the current state (the next step's `prev_state`).
    state: Option<StateSummary>,
    /// `info["prev_state"]` of the last step.
    pub prev_state: Option<StateSummary>,
    /// `CompatGymEnv._episode_max_ante` (Python int when whole; kept as f64, see [`num_info`]).
    pub ep_max_ante: f64,
    /// `CompatGymEnv._episode_blinds_beaten` (`Transition.blind_beaten`: selecting_hand → round_eval).
    pub ep_blinds: u64,
    /// `BalatroEnvironment.episode_won` / `episode_ante`.
    pub episode_won: bool,
    pub episode_ante: f64,
    /// `int(factored.action_type)` of the last step (ObsCompat's `action_type`); None after a reset.
    pub last_action_type: Option<u8>,
    /// `CompatGymEnv.not_ported_count`.
    pub not_ported_count: u64,
}

impl BaseEnv {
    /// `CompatGymEnv(back_keys=["b_red"], stakes=[1], max_steps, seed_prefix, end_on_win=True,
    /// max_free_moves=None, on_refusal="raise")`: the table RNG from OS entropy (`np.random.default_rng()`).
    pub fn new(seed_prefix: &str, max_steps: u64) -> BaseEnv {
        BaseEnv::with_rng(seed_prefix, max_steps, NpRng::from_os_entropy())
    }

    pub fn with_rng(seed_prefix: &str, max_steps: u64, np_rng: NpRng) -> BaseEnv {
        BaseEnv {
            game: None,
            encoder: Encoder::new(),
            mask: ActionMask::new(),
            seed_prefix: seed_prefix.to_owned(),
            max_steps,
            end_on_win: true,
            episode_count: 0,
            step_count: 0,
            game_seed: String::new(),
            np_rng,
            state: None,
            prev_state: None,
            ep_max_ante: 1.0,
            ep_blinds: 0,
            episode_won: false,
            episode_ante: 1.0,
            last_action_type: None,
            not_ported_count: 0,
        }
    }

    /// The live game (`CompatGymEnv.live_game`).
    pub fn game(&self) -> Result<&Game, ObsError> {
        self.game.as_ref().ok_or_else(|| ObsError::State("BalatroEnvironment: call reset() first".into()))
    }

    /// Mutable borrow of the live game (only for bit-exact read-only/undo scoring fast paths).
    pub fn game_mut(&mut self) -> Result<&mut Game, ObsError> {
        self.game.as_mut().ok_or_else(|| ObsError::State("BalatroEnvironment: call reset() first".into()))
    }

    /// The game, its mask and the table RNG at once (the table builder's inputs).
    pub fn table_inputs(&mut self) -> Result<(&Game, &ActionMask, &mut NpRng), ObsError> {
        let game = self.game.as_ref().ok_or_else(|| ObsError::State("call reset() first".into()))?;
        Ok((game, &self.mask, &mut self.np_rng))
    }

    /// The current state's vanilla action mask (`last_mask`).
    pub fn mask(&self) -> &ActionMask {
        &self.mask
    }

    /// `BalatroEnvironment._state`.
    pub fn state(&self) -> Option<&StateSummary> {
        self.state.as_ref()
    }

    pub fn phase(&self) -> Result<Phase, ObsError> {
        Ok(self.game()?.gs.phase)
    }

    /// `CompatGymEnv.reset(seed)` down to BalatroEnvironment (`compat_env.py:216-223`,
    /// `jd env/gymnasium_wrapper.py:333-358`, `jd env/balatro_env.py:151-188`): a seeded reset reseeds the
    /// table RNG with `default_rng(seed)` and plays the game seed `str(seed)`; an unseeded one keeps the RNG and
    /// plays `f"{seed_prefix}_{episode_count}"`. The counter counts every reset.
    pub fn reset(&mut self, seed: Option<u128>) -> Result<(), ObsError> {
        if let Some(s) = seed {
            self.np_rng = NpRng::default_rng(s);
        }
        let game_seed = match seed {
            Some(s) => s.to_string(),
            None => format!("{}_{}", self.seed_prefix, self.episode_count),
        };
        self.episode_count += 1;
        self.step_count = 0;
        self.episode_won = false;
        self.episode_ante = 1.0;
        let game = engine::new_run("b_red", 1, &game_seed)?;
        self.mask.compute(&game, Legality::Vanilla);
        self.state = Some(StateSummary::of(&game));
        self.prev_state = None;
        self.game = Some(game);
        self.game_seed = game_seed;
        self.ep_max_ante = self.episode_ante;
        self.ep_blinds = 0;
        self.last_action_type = None;
        Ok(())
    }

    /// `CompatGymEnv.step` → `BalatroEnvironment.step` for one table entry, base part
    /// (`compat_env.py:225-260`, `jd env/balatro_env.py:190-261`). An `Err` leaves everything unchanged
    /// (Illegal: the engine refused; Value: no engine form).
    pub fn step(&mut self, entry: &TableEntry) -> Result<BaseStep, ObsError> {
        self.step_impl(entry, false)
    }

    /// Training fast path: [`BaseEnv::step`] using [`engine::step_live_in_place`] (zero `Game::clone()`).
    pub fn step_in_place(&mut self, entry: &TableEntry) -> Result<BaseStep, ObsError> {
        self.step_impl(entry, true)
    }

    fn step_impl(&mut self, entry: &TableEntry, in_place: bool) -> Result<BaseStep, ObsError> {
        let game = self.game.as_mut().ok_or_else(|| ObsError::State("BalatroEnvironment: call reset() first".into()))?;
        let action = engine::engine_action(entry, game)?;
        let action = engine::engine_action_roundtrip(&action)?;
        let live_res = if in_place {
            engine::step_live_in_place(game, &action)?
        } else {
            engine::step_live(game, &action)?
        };
        let not_ported = match live_res {
            LiveStep::Done => None,
            LiveStep::NotPorted(m) => Some(m),
        };
        self.mask.compute(game, Legality::Vanilla);
        let curr = StateSummary::of(game);
        let prev = self.state.replace(curr);
        self.prev_state = prev;
        self.step_count += 1;
        let terminated = curr.done || (self.end_on_win && curr.won);
        let truncated = self.step_count >= self.max_steps || not_ported.is_some();
        self.episode_ante = curr.ante;
        self.episode_won = curr.won;
        // CompatGymEnv's episode stats (Transition.from_step).
        if curr.ante > self.ep_max_ante {
            self.ep_max_ante = curr.ante;
        }
        if prev.is_some_and(|p| p.phase == Phase::SelectingHand) && curr.phase == Phase::RoundEval {
            self.ep_blinds += 1;
        }
        self.last_action_type = Some(entry.action_type);
        if not_ported.is_some() {
            self.not_ported_count += 1;
        }
        Ok(BaseStep { terminated, truncated, not_ported })
    }

    /// The base observation of the current state.
    pub fn encode(&mut self, out: &mut BaseObs) -> Result<(), ObsError> {
        let game = self.game.as_ref().ok_or_else(|| ObsError::State("call reset() first".into()))?;
        encode_base(&mut self.encoder, game, out);
        Ok(())
    }

    /// Encode base observation plus optional `move_jokers` (up to `MOVE_JOKER_ROWS` joker rows).
    pub fn encode_with_move_jokers(&mut self, out: &mut BaseObs, move_jokers: Option<&mut [f32]>) -> Result<(), ObsError> {
        let game = self.game.as_ref().ok_or_else(|| ObsError::State("call reset() first".into()))?;
        encode_base_with_move_jokers(&mut self.encoder, game, out, move_jokers);
        Ok(())
    }

    /// Execute `|to - from|` adjacent `SwapJokersLeft/Right` swaps through `Game::step` without incrementing
    /// `step_count` (sub-steps do not consume `max_steps`, owner 17 Dec 2026). Recomputes `mask` and `state`.
    pub fn swap_jokers(&mut self, from: usize, to: usize, in_place: bool) -> Result<(), ObsError> {
        use jackdaw_core::action::Action;
        let game = self.game.as_mut().ok_or_else(|| ObsError::State("BalatroEnvironment: call reset() first".into()))?;
        if to > from {
            for i in from..to {
                let act = Action::SwapJokersRight(i);
                if in_place {
                    engine::step_live_in_place(game, &act)?;
                } else {
                    engine::step_live(game, &act)?;
                }
            }
        } else if to < from {
            for i in (to + 1..=from).rev() {
                let act = Action::SwapJokersLeft(i);
                if in_place {
                    engine::step_live_in_place(game, &act)?;
                } else {
                    engine::step_live(game, &act)?;
                }
            }
        }
        self.mask.compute(game, Legality::Vanilla);
        self.state = Some(StateSummary::of(game));
        Ok(())
    }

    /// Execute `|to - from|` adjacent `SwapHandLeft/Right` swaps through `Game::step` without incrementing
    /// `step_count`. Recomputes `mask` (updating Cerulean Bell `forced_card`) and `state`.
    pub fn swap_hand(&mut self, from: usize, to: usize, in_place: bool) -> Result<(), ObsError> {
        use jackdaw_core::action::Action;
        let game = self.game.as_mut().ok_or_else(|| ObsError::State("BalatroEnvironment: call reset() first".into()))?;
        if to > from {
            for i in from..to {
                let act = Action::SwapHandRight(i);
                if in_place {
                    engine::step_live_in_place(game, &act)?;
                } else {
                    engine::step_live(game, &act)?;
                }
            }
        } else if to < from {
            for i in (to + 1..=from).rev() {
                let act = Action::SwapHandLeft(i);
                if in_place {
                    engine::step_live_in_place(game, &act)?;
                } else {
                    engine::step_live(game, &act)?;
                }
            }
        }
        self.mask.compute(game, Legality::Vanilla);
        self.state = Some(StateSummary::of(game));
        Ok(())
    }

    /// Execute Death (`UseConsumable` / `PickPackCard`) so `dst_pos` is converted into a copy of `src_pos`.
    /// When `src_pos < dst_pos`, temporarily moves `dst_pos` left to `src_pos` via `SwapHandLeft` (which
    /// puts `src` right of `dst` while preserving Cerulean Bell's first-forced-card invariant even when
    /// multiple cards carry `forced_selection`), executes Death, and restores hand order afterwards iff
    /// the episode is live and the hand remained open (`SelectingHand` or `PackOpening`).
    /// Temporary swaps do not increment `step_count`. Returns `(BaseStep, did_reorder)`.
    pub fn step_death_ordered(
        &mut self,
        entry: &TableEntry,
        dst_pos: usize,
        src_pos: usize,
        in_place: bool,
    ) -> Result<(BaseStep, bool), ObsError> {
        use jackdaw_core::action::Action;
        if src_pos > dst_pos {
            return Ok((self.step_impl(entry, in_place)?, false));
        }
        if src_pos == dst_pos {
            return Err(ObsError::Illegal("tarot_steps: Death dst and src must be distinct".into()));
        }
        let backup = (!in_place).then(|| self.game.clone());
        let (id_dst, id_src) = {
            let game = self.game.as_ref().ok_or_else(|| ObsError::State("BalatroEnvironment: call reset() first".into()))?;
            let hand = game.gs.areas.hand();
            let cd = hand.get(dst_pos).ok_or_else(|| ObsError::Illegal(format!("Death dst {dst_pos} out of range")))?;
            let cs = hand.get(src_pos).ok_or_else(|| ObsError::Illegal(format!("Death src {src_pos} out of range")))?;
            (cd.sort_id, cs.sort_id)
        };
        let swap_res: Result<(usize, usize), ObsError> = (|| {
            let game = self.game.as_mut().ok_or_else(|| ObsError::State("BalatroEnvironment: call reset() first".into()))?;
            for i in (src_pos + 1..=dst_pos).rev() {
                let act = Action::SwapHandLeft(i);
                if in_place {
                    engine::step_live_in_place(game, &act)?;
                } else {
                    engine::step_live(game, &act)?;
                }
            }
            let hand = game.gs.areas.hand();
            let new_dst = hand
                .iter()
                .position(|c| c.sort_id == id_dst)
                .ok_or_else(|| ObsError::State("tarot_steps: Death dst lost after pre-swap".into()))?;
            let new_src = hand
                .iter()
                .position(|c| c.sort_id == id_src)
                .ok_or_else(|| ObsError::State("tarot_steps: Death src lost after pre-swap".into()))?;
            if new_src <= new_dst {
                return Err(ObsError::State(format!(
                    "tarot_steps: Death pre-swap failed to place src ({new_src}) right of dst ({new_dst})"
                )));
            }
            Ok((new_dst, new_src))
        })();
        let (new_dst, new_src) = match swap_res {
            Ok(v) => v,
            Err(e) => {
                if let Some(prev_game) = backup {
                    self.game = prev_game;
                }
                return Err(e);
            }
        };
        let adj_entry = TableEntry::with_cards_slice(entry.action_type, entry.entity, &[new_dst as u32, new_src as u32]);
        let st = match self.step_impl(&adj_entry, in_place) {
            Ok(st) => st,
            Err(e) => {
                if let Some(prev_game) = backup {
                    self.game = prev_game;
                }
                return Err(e);
            }
        };
        // Restore hand order only when Death did not close the pack / end the episode and the hand is still live.
        if !st.terminated && !st.truncated {
            let game = self.game.as_mut().expect("live game after step");
            if matches!(game.gs.phase, Phase::SelectingHand | Phase::PackOpening) {
                let hand_len = game.gs.areas.hand().len();
                if dst_pos < hand_len
                    && let Some(cur_dst) = game.gs.areas.hand().iter().position(|c| c.sort_id == id_dst)
                    && cur_dst < dst_pos
                {
                    for i in cur_dst..dst_pos {
                        let act = Action::SwapHandRight(i);
                        if in_place {
                            engine::step_live_in_place(game, &act)?;
                        } else {
                            engine::step_live(game, &act)?;
                        }
                    }
                    self.mask.compute(game, Legality::Vanilla);
                    self.state = Some(StateSummary::of(game));
                }
            }
        }
        Ok((st, true))
    }

    /// CompatGymEnv's step `info` (`compat_env.py:250-259`): `action_mask` (the base prefix mask, given by the
    /// caller from the table length), `not_ported`, and at the episode end `balatro/ante_reached`,
    /// `balatro/rounds_beaten`, `balatro/won` (`balatro/refused` cannot occur with on_refusal="raise"; there is
    /// no `vetoed` key: no LiveAdapter).
    pub fn step_info(&self, st: &BaseStep, base_mask: Vec<bool>) -> Info {
        let mut info: Info = vec![("action_mask".into(), InfoValue::BoolArray(base_mask))];
        if let Some(m) = &st.not_ported {
            info.push(("not_ported".into(), InfoValue::Str(m.clone())));
        }
        if st.terminated || st.truncated {
            info.push(("balatro/ante_reached".into(), num_info(self.ep_max_ante)));
            info.push(("balatro/rounds_beaten".into(), InfoValue::int(self.ep_blinds)));
            info.push(("balatro/won".into(), InfoValue::Bool(self.episode_won)));
        }
        info
    }

    /// Training fast path: `step_info` without allocating the unused `action_mask` bool vec.
    /// Returns an empty `Info` (zero allocations) on non-terminal, non-`not_ported` steps.
    pub fn step_info_fast(&self, st: &BaseStep) -> Info {
        let mut info: Info = Vec::new();
        if let Some(m) = &st.not_ported {
            info.push(("not_ported".into(), InfoValue::Str(m.clone())));
        }
        if st.terminated || st.truncated {
            info.push(("balatro/ante_reached".into(), num_info(self.ep_max_ante)));
            info.push(("balatro/rounds_beaten".into(), InfoValue::int(self.ep_blinds)));
            info.push(("balatro/won".into(), InfoValue::Bool(self.episode_won)));
        }
        info
    }

    /// Replace the live game (tests: start from a recorded snapshot). Recomputes the mask and the summary.
    pub fn set_game(&mut self, game: Game) {
        self.mask.compute(&game, Legality::Vanilla);
        self.state = Some(StateSummary::of(&game));
        self.game = Some(game);
    }
}

/// The prefix mask `_MASK_TABLE[min(n, A)]` (`jd env/gymnasium_wrapper.py:391-394`).
pub fn prefix_mask(n: usize, a: usize) -> Vec<bool> {
    (0..a).map(|i| i < n.min(a)).collect()
}
