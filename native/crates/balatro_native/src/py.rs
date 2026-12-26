//! PyO3 bindings: the `balatro_native._native` extension (feature `python`, built by maturin).
//!
//! Arrays cross as a **fresh** `bytearray` per call (native-endian float32, or 0/1 bytes for masks); the Python
//! side wraps each with `np.frombuffer`, so every returned array owns new memory and no later call overwrites it
//! (Sol amendment 2). `scripts/native_env.py` is the gymnasium wrapper.

use pyo3::exceptions::{PyNotImplementedError, PyOverflowError, PyRuntimeError, PyValueError, PyZeroDivisionError};
use pyo3::prelude::*;
use pyo3::types::{PyByteArray, PyDict, PyList, PyTuple};

use crate::engine;
use crate::env::{BaseEnv, BaseObs};
use crate::native::{EnvConfig, NativeEnv, Obs, RewardMode};
use crate::nprng::{NpRng, NpRngState};
use crate::public::ObsVersion;
use crate::pyint::{PyInt, PyNumError};
use crate::state;
use crate::types::{ENTITY_KEYS, InfoValue, ObsError, TableEntry};

pyo3::create_exception!(
    _native,
    IllegalActionError,
    PyValueError,
    "The engine refused the action (jackdaw IllegalActionError); the game is unchanged."
);
pyo3::create_exception!(
    _native,
    NotPortedError,
    PyNotImplementedError,
    "A step jackdaw has not ported, raised where Python does not catch it."
);
pyo3::create_exception!(_native, UnsupportedError, PyRuntimeError, "A state the native port does not reproduce.");
pyo3::create_exception!(
    _native,
    FaceDownOutsideGate,
    UnsupportedError,
    "obs v2 fail-closed (public_view.FaceDownOutsideGate): a face-down hand card while gate F is off. The message \
     starts with 'FaceDownOutsideGate: ' followed by the Python route's message."
);

pub(crate) fn err(e: ObsError) -> PyErr {
    match e {
        ObsError::Illegal(m) => IllegalActionError::new_err(m),
        ObsError::NotPorted(m) => NotPortedError::new_err(m),
        ObsError::Value(m) => PyValueError::new_err(m),
        ObsError::Num(n) => num_err(&n),
        ObsError::Unsupported(m) if m.starts_with(crate::public::FACE_DOWN_GATE) => FaceDownOutsideGate::new_err(m),
        ObsError::Unsupported(m) => UnsupportedError::new_err(m),
        ObsError::State(m) => PyRuntimeError::new_err(m),
    }
}

/// A Python arithmetic exception with Python's type and message (`pyint::PyNumError`).
pub(crate) fn num_err(n: &PyNumError) -> PyErr {
    match n {
        PyNumError::NanToInt => PyValueError::new_err(n.message()),
        PyNumError::ZeroDivision => PyZeroDivisionError::new_err(n.message()),
        PyNumError::InfToInt | PyNumError::DivOverflow | PyNumError::IntToFloat => PyOverflowError::new_err(n.message()),
    }
}

/// A [`PyInt`] as a Python int (a `Big` through `int.from_bytes`, no digit limit).
pub(crate) fn py_int_obj<'py>(py: Python<'py>, v: &PyInt) -> PyResult<Bound<'py, PyAny>> {
    match v {
        PyInt::Small(i) => Ok(i.into_pyobject(py)?.into_any()),
        PyInt::Big(b) => {
            let bytes = pyo3::types::PyBytes::new(py, &b.to_signed_bytes_le());
            let kw = PyDict::new(py);
            kw.set_item("signed", true)?;
            py.get_type::<pyo3::types::PyInt>().getattr("from_bytes")?.call((bytes, "little"), Some(&kw))
        }
    }
}

/// View a native-endian `&[f32]` as `&[u8]` for bulk `memcpy` into a `PyByteArray`.
#[inline]
pub(crate) fn f32_as_ne_bytes(v: &[f32]) -> &[u8] {
    // SAFETY: `f32` has no padding or uninitialized bytes and `u8` has alignment 1.
    unsafe { std::slice::from_raw_parts(v.as_ptr().cast::<u8>(), std::mem::size_of_val(v)) }
}

fn f32_bytes<'py>(py: Python<'py>, v: &[f32]) -> Bound<'py, PyByteArray> {
    let src = f32_as_ne_bytes(v);
    PyByteArray::new_with(py, src.len(), |buf| {
        buf.copy_from_slice(src);
        Ok(())
    })
    .expect("bytearray")
}

pub(crate) fn bool_bytes<'py>(py: Python<'py>, v: &[bool]) -> Bound<'py, PyByteArray> {
    PyByteArray::new_with(py, v.len(), |buf| {
        for (dst, &x) in buf.iter_mut().zip(v) {
            *dst = u8::from(x);
        }
        Ok(())
    })
    .expect("bytearray")
}

fn base_obs_dict<'py>(py: Python<'py>, o: &BaseObs, d: &Bound<'py, PyDict>) -> PyResult<()> {
    d.set_item("global", f32_bytes(py, &o.global))?;
    for (k, key) in ENTITY_KEYS.iter().enumerate() {
        d.set_item(*key, f32_bytes(py, o.entity(k)))?;
    }
    d.set_item("entity_counts", f32_bytes(py, &o.entity_counts))?;
    Ok(())
}

pub(crate) fn obs_dict<'py>(py: Python<'py>, o: &Obs) -> PyResult<Bound<'py, PyDict>> {
    let d = PyDict::new(py);
    base_obs_dict(py, &o.base, &d)?;
    d.set_item("hand_summary", f32_bytes(py, &o.hand_summary))?;
    d.set_item("menu", f32_bytes(py, &o.menu))?;
    d.set_item("menu_high", f32_bytes(py, &o.menu_high))?;
    d.set_item("menu_hidden", f32_bytes(py, &o.menu_hidden))?;
    if let Some(v) = &o.menu_discard {
        d.set_item("menu_discard", f32_bytes(py, v))?;
    }
    if let Some(v) = &o.menu_discard_ratio {
        d.set_item("menu_discard_ratio", f32_bytes(py, v))?;
    }
    if let Some(v) = &o.shop_actions {
        d.set_item("shop_actions", f32_bytes(py, v))?;
    }
    if let Some(r) = &o.shop_refs {
        d.set_item("shop_base", f32_bytes(py, &r.base))?;
        d.set_item("shop_cards", f32_bytes(py, &r.cards))?;
        d.set_item("shop_refs", f32_bytes(py, &r.refs))?;
    }
    if let Some(v) = &o.v3 {
        d.set_item("v3", f32_bytes(py, v))?;
    }
    if let Some(v) = &o.hand_refs {
        d.set_item("hand_refs", f32_bytes(py, v))?;
    }
    if let Some(v) = &o.pending {
        d.set_item("pending", f32_bytes(py, v))?;
    }
    if let Some(v) = &o.move_jokers {
        d.set_item("move_jokers", f32_bytes(py, v))?;
    }
    if let Some(v) = &o.move_refs {
        d.set_item("move_refs", f32_bytes(py, v))?;
    }
    if let Some(v) = &o.tarot_pending {
        d.set_item("tarot_pending", f32_bytes(py, v))?;
    }
    if let Some(v) = &o.hand_pending {
        d.set_item("hand_pending", f32_bytes(py, v))?;
    }
    if let Some(v) = &o.hmove_refs {
        d.set_item("hmove_refs", f32_bytes(py, v))?;
    }
    Ok(d)
}

/// An `InfoValue` as a Python object; a `BoolArray` crosses as a `bytearray` (the Python side makes it a numpy
/// bool array).
fn info_value<'py>(py: Python<'py>, v: &InfoValue) -> PyResult<Bound<'py, PyAny>> {
    Ok(match v {
        InfoValue::None => py.None().into_bound(py),
        InfoValue::Bool(b) => b.into_pyobject(py)?.to_owned().into_any(),
        InfoValue::Int(i) => py_int_obj(py, i)?,
        InfoValue::Float(f) => f.into_pyobject(py)?.into_any(),
        InfoValue::Str(s) => s.into_pyobject(py)?.into_any(),
        InfoValue::BoolArray(b) => bool_bytes(py, b).into_any(),
        InfoValue::List(l) => {
            let items: Vec<_> = l.iter().map(|x| info_value(py, x)).collect::<PyResult<_>>()?;
            PyList::new(py, items)?.into_any()
        }
        InfoValue::Tuple(l) => {
            let items: Vec<_> = l.iter().map(|x| info_value(py, x)).collect::<PyResult<_>>()?;
            PyTuple::new(py, items)?.into_any()
        }
        InfoValue::Map(m) => {
            let d = PyDict::new(py);
            for (k, x) in m {
                d.set_item(k, info_value(py, x)?)?;
            }
            d.into_any()
        }
    })
}

pub(crate) fn info_dict<'py>(py: Python<'py>, info: &[(String, InfoValue)]) -> PyResult<Bound<'py, PyDict>> {
    let d = PyDict::new(py);
    for (k, v) in info {
        d.set_item(k, info_value(py, v)?)?;
    }
    Ok(d)
}

fn entry(t: u8, e: Option<u32>, cards: Option<Vec<u32>>) -> TableEntry {
    TableEntry::new(t, e, cards)
}

pub(crate) fn table_list<'py>(py: Python<'py>, table: &[TableEntry]) -> PyResult<Bound<'py, PyList>> {
    let items: Vec<_> = table
        .iter()
        .map(|t| (t.action_type, t.entity, t.cards.as_deref().map(|s| s.to_vec())).into_pyobject(py).map(Bound::into_any))
        .collect::<PyResult<_>>()?;
    PyList::new(py, items)
}

pub(crate) type RngTuple = (u128, u128, bool, u32);

pub(crate) fn rng_tuple(s: NpRngState) -> RngTuple {
    (s.state, s.inc, s.has_uint32, s.uinteger)
}

pub(crate) fn rng_from_tuple(t: RngTuple) -> NpRngState {
    NpRngState { state: t.0, inc: t.1, has_uint32: t.2, uinteger: t.3 }
}

pub(crate) fn make_base(seed_prefix: &str, max_steps: u64, rng_seed: Option<u128>) -> BaseEnv {
    match rng_seed {
        Some(s) => BaseEnv::with_rng(seed_prefix, max_steps, NpRng::default_rng(s)),
        None => BaseEnv::new(seed_prefix, max_steps),
    }
}

/// The base layer alone (BalatroEnvironment + CompatGymEnv's base observation), stepped by table entries.
/// For tests and the oracle; `NativeEnv` is the full stack.
#[pyclass(name = "NativeBase", module = "balatro_native._native")]
pub struct PyNativeBase {
    inner: BaseEnv,
}

#[pymethods]
impl PyNativeBase {
    /// `rng_seed`: seed the table RNG (`default_rng(rng_seed)`) instead of OS entropy at construction.
    #[new]
    #[pyo3(signature = (seed_prefix="EVAL", max_steps=600, rng_seed=None))]
    fn new(seed_prefix: &str, max_steps: u64, rng_seed: Option<u128>) -> Self {
        PyNativeBase { inner: make_base(seed_prefix, max_steps, rng_seed) }
    }

    /// `reset(seed=None)`: seeded (`str(seed)`, `default_rng(seed)`) or unseeded (`f"{prefix}_{count}"`).
    #[pyo3(signature = (seed=None))]
    fn reset(&mut self, seed: Option<u128>) -> PyResult<()> {
        self.inner.reset(seed).map_err(err)
    }

    /// One base step by a table entry: `(terminated, truncated, not_ported)`. Raises IllegalActionError.
    #[pyo3(signature = (t, e=None, cards=None))]
    fn step_entry(&mut self, t: u8, e: Option<u32>, cards: Option<Vec<u32>>) -> PyResult<(bool, bool, Option<String>)> {
        let st = self.inner.step(&entry(t, e, cards)).map_err(err)?;
        Ok((st.terminated, st.truncated, st.not_ported))
    }

    /// The base observation keys (`_build_obs`), each a fresh bytearray of float32.
    fn obs<'py>(&mut self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let mut o = BaseObs::default();
        self.inner.encode(&mut o).map_err(err)?;
        let d = PyDict::new(py);
        base_obs_dict(py, &o, &d)?;
        Ok(d)
    }

    /// Replace the live game by a snapshot (tests).
    fn set_from_snapshot(&mut self, text: &str) -> PyResult<()> {
        let g = engine::from_snapshot_text(text).map_err(err)?;
        self.inner.set_game(g);
        Ok(())
    }

    fn snapshot(&self) -> PyResult<String> {
        Ok(engine::snapshot_text(self.inner.game().map_err(err)?))
    }

    fn state_hash(&self) -> PyResult<String> {
        Ok(engine::state_hash(self.inner.game().map_err(err)?))
    }

    #[getter]
    fn phase(&self) -> PyResult<&'static str> {
        Ok(self.inner.phase().map_err(err)?.name())
    }

    #[getter]
    fn game_seed(&self) -> String {
        self.inner.game_seed.clone()
    }

    #[getter]
    fn episode_count(&self) -> u64 {
        self.inner.episode_count
    }

    #[getter]
    fn step_count(&self) -> u64 {
        self.inner.step_count
    }

    /// The vanilla mask's Cerulean Bell card (`last_mask.forced_card`).
    #[getter]
    fn forced_card(&self) -> Option<usize> {
        self.inner.mask().forced_card
    }

    /// The table RNG's numpy state `(state, inc, has_uint32, uinteger)`.
    #[getter]
    fn np_rng_state(&self) -> RngTuple {
        rng_tuple(self.inner.np_rng.state())
    }

    #[setter]
    fn set_np_rng_state(&mut self, t: RngTuple) {
        self.inner.np_rng.set_state(rng_from_tuple(t));
    }
}

/// The full run07/run10 stack (pieces B-E and O are stubs until they land: see `native_env.py`).
#[pyclass(name = "NativeEnv", module = "balatro_native._native")]
pub struct PyNativeEnv {
    inner: NativeEnv,
}

#[pymethods]
impl PyNativeEnv {
    #[new]
    #[pyo3(signature = (seed_prefix="EVAL", actions=500, max_steps=600, honest_menu=true, discard_menu=false, discard_draws=6, rng_seed=None, shop_actions=false, shop_cap=None, shop_swaps=false, obs_version="v1", reward_mode="legacy", shop_visit_cap=None, hand_cap=8, joker_moves=false, tarot_steps=false, hand_moves=false))]
    #[allow(clippy::too_many_arguments)]
    fn new(
        seed_prefix: &str,
        actions: usize,
        max_steps: u64,
        honest_menu: bool,
        discard_menu: bool,
        discard_draws: usize,
        rng_seed: Option<u128>,
        shop_actions: bool,
        shop_cap: Option<usize>,
        shop_swaps: bool,
        obs_version: &str,
        reward_mode: &str,
        shop_visit_cap: Option<u32>,
        hand_cap: usize,
        joker_moves: bool,
        tarot_steps: bool,
        hand_moves: bool,
    ) -> PyResult<Self> {
        if !honest_menu {
            return Err(PyValueError::new_err("only honest_menu=True (run07/run10) is ported"));
        }
        let obs_version = ObsVersion::parse(obs_version).map_err(PyValueError::new_err)?;
        let reward_mode = RewardMode::parse(reward_mode).map_err(PyValueError::new_err)?;
        let cfg = EnvConfig {
            seed_prefix: seed_prefix.into(),
            actions,
            max_steps,
            honest_menu,
            discard_menu,
            discard_draws,
            shop_actions,
            shop_cap,
            shop_swaps,
            obs_version,
            reward_mode,
            shop_visit_cap,
            hand_cap,
            joker_moves,
            tarot_steps,
            hand_moves,
        };
        cfg.check().map_err(PyValueError::new_err)?;
        let base = make_base(seed_prefix, max_steps, rng_seed);
        Ok(PyNativeEnv { inner: NativeEnv::with_base(cfg, base) })
    }

    /// `(obs, info)`; obs values are fresh bytearrays.
    #[pyo3(signature = (seed=None))]
    fn reset<'py>(&mut self, py: Python<'py>, seed: Option<u128>) -> PyResult<(Bound<'py, PyDict>, Bound<'py, PyDict>)> {
        let (o, info) = self.inner.reset_ref(seed).map_err(err)?;
        Ok((obs_dict(py, o)?, info_dict(py, &info)?))
    }

    /// `(obs, reward, terminated, truncated, info)`.
    #[allow(clippy::type_complexity)]
    fn step<'py>(
        &mut self,
        py: Python<'py>,
        a: usize,
    ) -> PyResult<(Bound<'py, PyDict>, f64, bool, bool, Bound<'py, PyDict>)> {
        let (o, s) = self.inner.step_ref(a).map_err(err)?;
        Ok((obs_dict(py, o)?, s.reward, s.terminated, s.truncated, info_dict(py, &s.info)?))
    }

    /// G9 injection (W3, additive; `NativeEnv::inject_snapshot`): `replace_state(text)` on the live game, then the
    /// stack's refresh; returns the refreshed observation.
    fn inject_snapshot<'py>(&mut self, py: Python<'py>, text: &str) -> PyResult<Bound<'py, PyDict>> {
        let o = self.inner.inject_snapshot(text).map_err(err)?;
        obs_dict(py, &o)
    }

    /// `over_cap` counts `(shop, pack_opening)` of ShopActionsWrapper (piece S; not in `wrapper_state_json`).
    fn over_cap_counts(&self) -> (i64, i64) {
        (self.inner.over_cap.shop, self.inner.over_cap.pack_opening)
    }

    /// obs v3 (build plan 2.2): this episode's `(shop/ref_overflow, table/subsampled)` counts.
    fn v3_counts(&self) -> (i64, i64) {
        (self.inner.ref_overflow, self.inner.subsampled)
    }

    /// v3.1 `hand_cap=32`: this episode's `hand/ref_overflow` count.
    fn hand_ref_overflow(&self) -> i64 {
        self.inner.hand_ref_overflow
    }

    /// `--joker-moves`: this episode's `move/ref_overflow` count.
    fn move_ref_overflow(&self) -> i64 {
        self.inner.move_ref_overflow
    }

    /// `--joker-moves`: whether network-learned joker moves are enabled.
    #[getter]
    fn joker_moves(&self) -> bool {
        self.inner.cfg.joker_moves
    }

    /// `--tarot-steps`: whether two-step Tarot/Spectral targeting is enabled.
    #[getter]
    fn tarot_steps(&self) -> bool {
        self.inner.cfg.tarot_steps
    }

    #[getter]
    fn hand_moves(&self) -> bool {
        self.inner.cfg.hand_moves
    }

    /// Resolve action `a` before stepping into `Some((t, e, cards))` for committing actions or `None` for non-committing substeps.
    #[allow(clippy::type_complexity)]
    fn resolve_action(&self, a: usize) -> PyResult<Option<(u8, Option<u32>, Option<Vec<u32>>)>> {
        Ok(self
            .inner
            .resolve_action(a)
            .map_err(err)?
            .map(|t| (t.action_type, t.entity, t.cards.as_deref().map(|s| s.to_vec()))))
    }

    /// RunWrapper's `action_masks()`, a fresh bytearray of 0/1.
    fn action_masks<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyByteArray>> {
        Ok(bool_bytes(py, &self.inner.action_masks().map_err(err)?))
    }

    /// The action table as `[(t, e, cards), ...]`.
    fn table_tuples<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyList>> {
        table_list(py, self.inner.table_tuples())
    }

    /// Everything carried across steps, as JSON (base counters, table RNG, WrapperState).
    fn wrapper_state_json(&self) -> String {
        state::state_json(&self.inner.base, &self.inner.ws)
    }

    fn snapshot(&self) -> PyResult<String> {
        Ok(engine::snapshot_text(self.inner.base.game().map_err(err)?))
    }

    fn state_hash(&self) -> PyResult<String> {
        Ok(engine::state_hash(self.inner.base.game().map_err(err)?))
    }

    #[getter]
    fn phase(&self) -> PyResult<&'static str> {
        Ok(self.inner.base.phase().map_err(err)?.name())
    }

    #[getter]
    fn game_seed(&self) -> String {
        self.inner.base.game_seed.clone()
    }

    #[getter]
    fn episode_count(&self) -> u64 {
        self.inner.base.episode_count
    }

    /// v3 build plan 2.7 (exact resume): the next unseeded reset plays `f"{seed_prefix}_{n}"`.
    #[setter]
    fn set_episode_count(&mut self, n: u64) {
        self.inner.base.episode_count = n;
    }

    #[getter]
    fn step_count(&self) -> u64 {
        self.inner.base.step_count
    }

    #[getter]
    fn actions(&self) -> usize {
        self.inner.cfg.actions
    }

    /// shop09: the env's `obs_version` ("v1", "v2" or "v3").
    #[getter]
    fn obs_version(&self) -> &'static str {
        self.inner.cfg.obs_version.name()
    }

    /// v3 build plan 2.5: "legacy" or "v3".
    #[getter]
    fn reward_mode(&self) -> &'static str {
        self.inner.cfg.reward_mode.name()
    }

    /// v3 build plan 2.4: the per-visit action cap (None: no cap).
    #[getter]
    fn shop_visit_cap(&self) -> Option<u32> {
        self.inner.cfg.shop_visit_cap
    }

    /// v3.1: the hand rows kept (8 or 32).
    #[getter]
    fn hand_cap(&self) -> usize {
        self.inner.cfg.hand_cap
    }

    /// The discard menu's crc32 seed behind the current observation (None when it did not draw); tests and the oracle.
    #[getter]
    fn dseed(&self) -> Option<u32> {
        self.inner.dseed
    }

    #[getter]
    fn np_rng_state(&self) -> RngTuple {
        rng_tuple(self.inner.base.np_rng.state())
    }

    #[setter]
    fn set_np_rng_state(&mut self, t: RngTuple) {
        self.inner.base.np_rng.set_state(rng_from_tuple(t));
    }

    /// Read-out for the oracle (W1): `BalatroEnvironment.episode_ante` (not in `wrapper_state_json`).
    #[getter]
    fn episode_ante(&self) -> f64 {
        self.inner.base.episode_ante
    }

    /// Read-out for the oracle (W1): `ShopActionsWrapper.over_cap` as `(shop, pack_opening)` (per episode).
    #[getter]
    fn over_cap(&self) -> (i64, i64) {
        (self.inner.over_cap.shop, self.inner.over_cap.pack_opening)
    }

    /// Unit 6 joker-order check (`notes/decisions/upstream/jackdaw_130/adapter_design.md` section 2), evaluation only:
    /// what table entry `a`, a PlayHand, would score with the jokers in each of `orders`. Nothing live changes (`&self`):
    /// the live game, the table RNG and the wrapper state stay as they are.
    ///
    /// Each order is a permutation of the live joker positions (`order[i]` = the live position of the joker put at
    /// place `i`); `orders[0]` must be the agent's own order, the identity. One reorder base, a clone of the live game,
    /// is moved to each order in turn by in-place `SwapJokersLeft` steps (the bubble moves of
    /// `notes/decisions/v3/two_step_tarot/move_rule_sim/sim.py:81-89`, from the base's current order, so orders one
    /// adjacent swap apart cost one swap); a clone of the base then plays the entry as the live step does
    /// (`engine_action`, `engine_action_roundtrip`, the engine step).
    ///
    /// Returns `(outcomes, first_hash, first_play)`: per order `(total, phase after, error)`, with `total` the play's
    /// `sim.last_score.total` (a float, inf or nan included) and `error` the engine's message when the clone's step
    /// failed (then `total` and `phase` are None; the live step would have truncated or refused); `first_hash` the state
    /// hash after the agent's-order play (the self-check: it must equal the live post-step hash); `first_play`, with
    /// `record_first`, that play's scoring trace as jackdaw writes it (`PlayTrace::to_json` with the last score), as
    /// JSON text. Raises ValueError for a bad `a` or order, RuntimeError when a reorder swap fails.
    #[pyo3(signature = (a, orders, record_first=false))]
    #[allow(clippy::type_complexity)]
    fn replay_play_orders(
        &self,
        a: usize,
        orders: Vec<Vec<usize>>,
        record_first: bool,
    ) -> PyResult<(Vec<(Option<f64>, Option<&'static str>, Option<String>)>, Option<String>, Option<String>)> {
        use jackdaw_core::action::Action;
        use jackdaw_core::game::{Game, StepError};
        let live = self.inner.base.game().map_err(err)?;
        let entry = self
            .inner
            .table
            .get(a)
            .ok_or_else(|| PyValueError::new_err(format!("replay_play_orders: {a} is outside the table ({})", self.inner.table.len())))?;
        if entry.action_type != crate::obscompat::PLAY_HAND {
            return Err(PyValueError::new_err(format!("replay_play_orders: entry {a} is action type {}, not PlayHand", entry.action_type)));
        }
        let n = live.gs.areas.jokers().len();
        let identity: Vec<usize> = (0..n).collect();
        if orders.first() != Some(&identity) {
            return Err(PyValueError::new_err(format!("replay_play_orders: orders[0] must be the agent's order {identity:?}")));
        }
        for o in &orders {
            let mut seen = vec![false; n];
            if o.len() != n || o.iter().any(|&i| i >= n || std::mem::replace(&mut seen[i], true)) {
                return Err(PyValueError::new_err(format!("replay_play_orders: {o:?} is not a permutation of {n} jokers")));
            }
        }
        let step_msg = |e: StepError| match e {
            StepError::Illegal(m) | StepError::Unported(m) => m,
        };
        let mut base = live.clone();
        let mut cur = identity;
        let mut t: Game = live.clone();
        let mut out = Vec::with_capacity(orders.len());
        let (mut first_hash, mut first_play) = (None, None);
        for (k, order) in orders.iter().enumerate() {
            for (pos, &want) in order.iter().enumerate() {
                let mut i = cur.iter().position(|&x| x == want).expect("a permutation");
                while i > pos {
                    base.step_in_place(&Action::SwapJokersLeft(i))
                        .map_err(|e| PyRuntimeError::new_err(format!("replay_play_orders: reorder swap {i}: {}", step_msg(e))))?;
                    cur.swap(i - 1, i);
                    i -= 1;
                }
            }
            t.clone_from(&base);
            if k == 0 && record_first {
                t.set_record_scoring(true);
            }
            let action = engine::engine_action(entry, &t).and_then(|x| engine::engine_action_roundtrip(&x)).map_err(err)?;
            match t.step_in_place(&action) {
                Ok(()) => {
                    let s = t.gs.sim.last_score.as_ref().ok_or_else(|| PyRuntimeError::new_err("a play recorded no last_score"))?;
                    out.push((Some(s.total), Some(t.gs.phase.name()), None));
                    if k == 0 {
                        first_hash = Some(engine::state_hash(&t));
                        if record_first {
                            first_play = t.last_play().map(|p| p.to_json(t.gs.sim.last_score.as_ref()).to_string());
                        }
                    }
                }
                Err(e) => out.push((None, None, Some(step_msg(e)))),
            }
        }
        Ok((out, first_hash, first_play))
    }
}

/// numpy `default_rng(seed).choice(n, k, replace=False)` sequences (tests): returns the outputs and the state.
#[pyfunction]
fn _np_choices(seed: u128, calls: Vec<(usize, usize)>) -> (Vec<Vec<usize>>, RngTuple) {
    let mut r = NpRng::default_rng(seed);
    let out = calls.into_iter().map(|(n, k)| r.choice(n, k)).collect();
    (out, rng_tuple(r.state()))
}

/// The pieces of `_v2_pieces`: per hand card `repr(public_key(c))`, the `state_seed_v2` key and its crc32, the
/// public pool's sort ids, `structural_combos_v2(hand)`, `keep_sets_v2(hand, best)`, `keep_priority(hand)` and the
/// gates `(gate_f, gate_j, scores_allowed)`.
type V2Pieces = (Vec<String>, String, u32, Vec<u32>, Vec<Vec<usize>>, Vec<Vec<usize>>, Vec<usize>, (bool, bool, bool));

/// shop09 piece-level probe (tests): the obs v2 helpers of `public.rs`/`combos.rs` on the hand and draw pile of a
/// snapshot, for comparison with `scripts/public_view.py` on the same state (`need`, `hands_left`, `discards_left` as
/// the seed key's ints; `best` as `keep_sets_v2`'s best play).
#[pyfunction]
fn _v2_pieces(snapshot_text: &str, best: Vec<usize>, need: i64, hands_left: i64, discards_left: i64) -> PyResult<V2Pieces> {
    use crate::public;
    let g = engine::from_snapshot_text(snapshot_text).map_err(err)?;
    let hand: Vec<&jackdaw_core::card::Card> = g.gs.areas.hand().iter().collect();
    let mut keys = Vec::with_capacity(hand.len());
    for c in &hand {
        let mut s = String::new();
        public::PublicKey::of(c).and_then(|k| k.repr_into(&mut s)).map_err(err)?;
        keys.push(s);
    }
    let pool = public::public_pool(g.gs.areas.deck().iter()).map_err(err)?;
    let (need, hl, dl) = (PyInt::from(need), PyInt::from(hands_left), PyInt::from(discards_left));
    let seed_key = public::state_seed_v2_key(&hand, pool.len(), &need, &hl, &dl).map_err(err)?;
    let crc = crate::nprng::crc32(seed_key.as_bytes());
    let ck: Vec<crate::types::CardKey> = hand
        .iter()
        .map(|c| crate::combos::try_card_key(c).ok_or_else(|| PyValueError::new_err("hand card without a base")))
        .collect::<PyResult<_>>()?;
    let stones: Vec<bool> = hand.iter().map(|c| public::is_stone(c)).collect();
    let (f, j) = (public::gate_f(&g), public::gate_j(&g));
    Ok((
        keys,
        seed_key,
        crc,
        pool.iter().map(|c| c.sort_id).collect(),
        crate::combos::structural_combos_v2(&ck, &stones),
        crate::combos::keep_sets_v2(&ck, &stones, &best),
        crate::combos::keep_priority(&ck, &stones),
        (f, j, public::scores_allowed(&g, f, j)),
    ))
}

/// The v3 shapes (`types.rs`, the native route's one place): `(max_counts, d_v3, (shop_base rows, width),
/// (shop_cards rows, width), shop_refs width, actions)`. `balatro_native.shapes` and `tests/test_v3_parity.py` read them.
#[pyfunction]
#[allow(clippy::type_complexity)]
fn v3_shapes() -> (Vec<usize>, usize, (usize, usize), (usize, usize), usize, usize) {
    use crate::types::{ACTIONS_V3, D_V3, MAX_COUNTS_V3, SHOP_BASE_ROWS_V3, SHOP_BASE_WIDTH_V3, SHOP_CARD_ROWS_V3, SHOP_REF_WIDTH_V3};
    let card_width = jackdaw_env::observation::ENTITY_WIDTHS[0];
    (MAX_COUNTS_V3.to_vec(), D_V3, (SHOP_BASE_ROWS_V3, SHOP_BASE_WIDTH_V3), (SHOP_CARD_ROWS_V3, card_width), SHOP_REF_WIDTH_V3,
     ACTIONS_V3)
}

/// v3.1 `hand_cap=32` (`types.rs`): `(hand rows, (hand_refs rows, width))`. `balatro_native.shapes` and
/// `tests/test_v31_hand_cap.py` read them.
#[pyfunction]
fn v31_hand_shapes() -> (usize, (usize, usize)) {
    use crate::types::{HAND_REF_ROWS_V31, HAND_REF_WIDTH_V31, HAND_ROWS_V31};
    (HAND_ROWS_V31, (HAND_REF_ROWS_V31, HAND_REF_WIDTH_V31))
}

/// `--joker-moves` shapes (`types.rs`): `(pending dim, (move_jokers rows, width), (move_refs rows, width))`.
#[pyfunction]
fn v3_move_shapes() -> (usize, (usize, usize), (usize, usize)) {
    use crate::types::{MOVE_JOKER_ROWS, MOVE_REF_ROWS, MOVE_REF_WIDTH, PENDING_DIM};
    let joker_width = jackdaw_env::observation::ENTITY_WIDTHS[1];
    (PENDING_DIM, (MOVE_JOKER_ROWS, joker_width), (MOVE_REF_ROWS, MOVE_REF_WIDTH))
}

/// `--tarot-steps` shapes (`types.rs`): `tarot_pending` dim (8).
#[pyfunction]
fn v3_tarot_shapes() -> usize {
    crate::types::TAROT_PENDING_DIM
}

/// `--hand-moves` shapes (`types.rs`): `(hand_pending_dim, hmove_refs_shape)`.
#[pyfunction]
fn v3_hand_move_shapes() -> (usize, (usize, usize)) {
    (crate::types::HAND_PENDING_DIM, (crate::types::HMOVE_REF_ROWS, crate::types::HMOVE_REF_WIDTH))
}

/// The base layer's Rust extension.
#[pymodule]
mod _native {
    #[pymodule_export]
    use super::{FaceDownOutsideGate, IllegalActionError, NotPortedError, PyNativeBase, PyNativeEnv, UnsupportedError, _np_choices, v3_hand_move_shapes, v3_move_shapes, v3_shapes, v3_tarot_shapes, v31_hand_shapes};
    // shop09: piece-level obs v2 probes (tests/test_shop09_native.py)
    #[pymodule_export]
    use super::_v2_pieces;
    #[pymodule_export]
    use crate::py_vec::{PyNativeVecEnv, PyRolloutBinding};
    // W2: Python-int arithmetic and the score consumers on constructed values (tests/test_native_W2.py)
    #[pymodule_export]
    use crate::py_w2::{_w2_discard, _w2_honest, _w2_int, _w2_obscompat_rebuild, _w2_record_check, _w2_to_float, _w2_truediv};
    // unit 6: joker-order check boards (tests and the cost timing)
    #[pymodule_export]
    use crate::py_w2::_jo_board;

    #[allow(non_upper_case_globals)]
    #[pymodule_export]
    const __version__: &str = env!("CARGO_PKG_VERSION");

    /// jackdaw revision the crate is built against (`garfield-oo7/jackdaw-balatro` `perf/v1.3.0-turbo`, v1.3.0 + P1–P11 + fast scorer core patch).
    #[allow(non_upper_case_globals)]
    #[pymodule_export]
    const JACKDAW_SHA: &str = "8eb474efd23f21eb12bc4f68648512a808fdfdcd";

    /// Whether the module was compiled with the `jackdaw_turbo` fork feature (P11 score-only fast paths; on by default).
    #[pymodule_export]
    const JACKDAW_TURBO: bool = cfg!(feature = "jackdaw_turbo");

    /// shop05 crash guard version applied by `action_masks` (`table::wrapper_mask`); 0 would mean no guard.
    #[pymodule_export]
    const BELL_GUARD_VERSION: u32 = crate::table::BELL_GUARD_VERSION;

    /// shop08 swap rule version of `action_masks` with `shop_swaps=True` (`table::swap_mask`; `shop_swap_rule.CONFIG`).
    #[pymodule_export]
    const SWAP_RULE_VERSION: u32 = crate::table::SWAP_RULE_VERSION;

    /// `table::SWAP_MAX_INDEX`: SwapJokersLeft entries at this index or later stay masked.
    #[pymodule_export]
    const SWAP_MAX_INDEX: usize = crate::table::SWAP_MAX_INDEX;

    /// shop09: the native obs v2 implementation's version (`public::OBS_V2_VERSION`, recorded in training manifests).
    #[pymodule_export]
    const OBS_V2_VERSION: u32 = crate::public::OBS_V2_VERSION;

    /// v3 build plan: the native obs v3 implementation's version (`public::OBS_V3_VERSION`).
    #[pymodule_export]
    const OBS_V3_VERSION: u32 = crate::public::OBS_V3_VERSION;

    /// shop09 S9: the table generator's seed at every obs v2 reset (`public_view.S9_SEED`).
    #[pymodule_export]
    const S9_SEED: u64 = crate::public::S9_SEED as u64;
}
