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
use crate::native::{EnvConfig, NativeEnv, Obs};
use crate::nprng::{NpRng, NpRngState};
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

pub(crate) fn err(e: ObsError) -> PyErr {
    match e {
        ObsError::Illegal(m) => IllegalActionError::new_err(m),
        ObsError::NotPorted(m) => NotPortedError::new_err(m),
        ObsError::Value(m) => PyValueError::new_err(m),
        ObsError::Num(n) => num_err(&n),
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

fn f32_bytes<'py>(py: Python<'py>, v: &[f32]) -> Bound<'py, PyByteArray> {
    PyByteArray::new_with(py, v.len() * 4, |buf| {
        for (dst, x) in buf.chunks_exact_mut(4).zip(v) {
            dst.copy_from_slice(&x.to_ne_bytes());
        }
        Ok(())
    })
    .expect("bytearray")
}

pub(crate) fn bool_bytes<'py>(py: Python<'py>, v: &[bool]) -> Bound<'py, PyByteArray> {
    let b: Vec<u8> = v.iter().map(|&x| u8::from(x)).collect();
    PyByteArray::new(py, &b)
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
        .map(|t| (t.action_type, t.entity, t.cards.clone()).into_pyobject(py).map(Bound::into_any))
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
    #[pyo3(signature = (seed_prefix="EVAL", actions=500, max_steps=600, honest_menu=true, discard_menu=false, discard_draws=6, rng_seed=None, shop_actions=false, shop_cap=None, shop_swaps=false))]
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
    ) -> PyResult<Self> {
        if !honest_menu {
            return Err(PyValueError::new_err("only honest_menu=True (run07/run10) is ported"));
        }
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
        };
        let base = make_base(seed_prefix, max_steps, rng_seed);
        Ok(PyNativeEnv { inner: NativeEnv::with_base(cfg, base) })
    }

    /// `(obs, info)`; obs values are fresh bytearrays.
    #[pyo3(signature = (seed=None))]
    fn reset<'py>(&mut self, py: Python<'py>, seed: Option<u128>) -> PyResult<(Bound<'py, PyDict>, Bound<'py, PyDict>)> {
        let (o, info) = self.inner.reset(seed).map_err(err)?;
        Ok((obs_dict(py, &o)?, info_dict(py, &info)?))
    }

    /// `(obs, reward, terminated, truncated, info)`.
    #[allow(clippy::type_complexity)]
    fn step<'py>(
        &mut self,
        py: Python<'py>,
        a: usize,
    ) -> PyResult<(Bound<'py, PyDict>, f64, bool, bool, Bound<'py, PyDict>)> {
        let s = self.inner.step(a).map_err(err)?;
        Ok((obs_dict(py, &s.obs)?, s.reward, s.terminated, s.truncated, info_dict(py, &s.info)?))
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

    #[getter]
    fn step_count(&self) -> u64 {
        self.inner.base.step_count
    }

    #[getter]
    fn actions(&self) -> usize {
        self.inner.cfg.actions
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
}

/// numpy `default_rng(seed).choice(n, k, replace=False)` sequences (tests): returns the outputs and the state.
#[pyfunction]
fn _np_choices(seed: u128, calls: Vec<(usize, usize)>) -> (Vec<Vec<usize>>, RngTuple) {
    let mut r = NpRng::default_rng(seed);
    let out = calls.into_iter().map(|(n, k)| r.choice(n, k)).collect();
    (out, rng_tuple(r.state()))
}

/// The base layer's Rust extension.
#[pymodule]
mod _native {
    #[pymodule_export]
    use super::{IllegalActionError, NotPortedError, PyNativeBase, PyNativeEnv, UnsupportedError, _np_choices};
    #[pymodule_export]
    use crate::py_vec::PyNativeVecEnv;
    // W2: Python-int arithmetic and the score consumers on constructed values (tests/test_native_W2.py)
    #[pymodule_export]
    use crate::py_w2::{_w2_discard, _w2_honest, _w2_int, _w2_obscompat_rebuild, _w2_record_check, _w2_to_float, _w2_truediv};

    #[allow(non_upper_case_globals)]
    #[pymodule_export]
    const __version__: &str = env!("CARGO_PKG_VERSION");

    /// jackdaw revision the crate is built against.
    #[allow(non_upper_case_globals)]
    #[pymodule_export]
    const JACKDAW_SHA: &str = "cb107f4d17a10c8e098233678f9c6dae4c020a44";

    /// shop05 crash guard version applied by `action_masks` (`table::wrapper_mask`); 0 would mean no guard.
    #[pymodule_export]
    const BELL_GUARD_VERSION: u32 = crate::table::BELL_GUARD_VERSION;

    /// shop08 swap rule version of `action_masks` with `shop_swaps=True` (`table::swap_mask`; `shop_swap_rule.CONFIG`).
    #[pymodule_export]
    const SWAP_RULE_VERSION: u32 = crate::table::SWAP_RULE_VERSION;

    /// `table::SWAP_MAX_INDEX`: SwapJokersLeft entries at this index or later stay masked.
    #[pymodule_export]
    const SWAP_MAX_INDEX: usize = crate::table::SWAP_MAX_INDEX;
}
