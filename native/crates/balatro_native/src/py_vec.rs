//! Piece F's PyO3 class `balatro_native._native.NativeVecEnv`: [`crate::vector::NativeVecEnv`] for
//! `scripts/native_vec_env.py`. The vector step and reset run with the GIL released.
//!
//! Observations cross as one **fresh** `bytearray` per key holding all envs' rows (`n x len` float32,
//! native-endian, env-major), the terminal observations and per-index results as `py.rs`'s fresh per-env
//! bytearrays: nothing returned is ever written again (plan amendment 1).

use std::sync::atomic::{AtomicBool, AtomicU8, AtomicU16, AtomicUsize, Ordering};
use std::sync::{Arc, Mutex, PoisonError};

use pyo3::buffer::{PyBuffer, PyUntypedBuffer};
use pyo3::exceptions::{PyIndexError, PyRuntimeError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::{PyByteArray, PyDict, PyList};

use crate::native::{EnvConfig, NativeEnv, Obs, RewardMode};
use crate::py::{RngTuple, bool_bytes, err, f32_as_ne_bytes, info_dict, make_base, obs_dict, rng_from_tuple, rng_tuple, table_list};
use crate::public::ObsVersion;
use crate::types::{
    D_GLOBAL, D_V3, ENTITY_KEYS, HAND_PENDING_DIM, HMOVE_REF_ROWS, HMOVE_REF_WIDTH, MOVE_JOKER_ROWS, MOVE_REF_ROWS,
    MOVE_REF_WIDTH, N_HONEST, ObsError, PENDING_DIM, SHOP_BASE_ROWS_V3, SHOP_BASE_WIDTH_V3, SHOP_CARD_ROWS_V3,
    SHOP_REF_WIDTH_V3, TAROT_PENDING_DIM,
};
use crate::vector::NativeVecEnv;

/// All envs' rows of one key as one fresh bytearray (bulk native-endian memcpy).
fn stacked<'py>(py: Python<'py>, rows: &[&Obs], key: impl Fn(&Obs) -> &[f32]) -> Bound<'py, PyByteArray> {
    let len = rows.first().map_or(0, |o| key(o).len());
    let row_bytes = len * 4;
    PyByteArray::new_with(py, rows.len() * row_bytes, |buf| {
        if row_bytes > 0 {
            for (chunk, o) in buf.chunks_exact_mut(row_bytes).zip(rows) {
                chunk.copy_from_slice(f32_as_ne_bytes(key(o)));
            }
        }
        Ok(())
    })
    .expect("bytearray")
}

/// All envs' rows of one key, sliced to `..prefix_len`, as one fresh bytearray.
fn stacked_prefix<'py>(py: Python<'py>, rows: &[&Obs], prefix_len: usize, key: impl Fn(&Obs) -> &[f32]) -> Bound<'py, PyByteArray> {
    let len = rows.first().map_or(0, |o| key(o).len().min(prefix_len));
    let row_bytes = len * 4;
    PyByteArray::new_with(py, rows.len() * row_bytes, |buf| {
        if row_bytes > 0 {
            for (chunk, o) in buf.chunks_exact_mut(row_bytes).zip(rows) {
                chunk.copy_from_slice(f32_as_ne_bytes(&key(o)[..len]));
            }
        }
        Ok(())
    })
    .expect("bytearray")
}

/// All envs' `shop_refs` packed as `uint8` (`n * actions * 4` bytes; values are 0..=64, saving 75% bandwidth).
fn stacked_u8<'py>(py: Python<'py>, rows: &[&Obs], key: impl Fn(&Obs) -> &[f32]) -> Bound<'py, PyByteArray> {
    let len = rows.first().map_or(0, |o| key(o).len());
    PyByteArray::new_with(py, rows.len() * len, |buf| {
        if len > 0 {
            for (chunk, o) in buf.chunks_exact_mut(len).zip(rows) {
                for (dst, &x) in chunk.iter_mut().zip(key(o)) {
                    *dst = x as u8;
                }
            }
        }
        Ok(())
    })
    .expect("bytearray")
}

/// The compact stacked observation dict: `menu*` truncated to `menu_len` floats (e.g. 436) and `shop_refs` as `uint8`.
fn stacked_obs_compact<'py>(py: Python<'py>, rows: &[&Obs], menu_len: usize) -> PyResult<Bound<'py, PyDict>> {
    let d = PyDict::new(py);
    d.set_item("global", stacked(py, rows, |o| &o.base.global))?;
    for (k, name) in ENTITY_KEYS.iter().enumerate() {
        d.set_item(*name, stacked(py, rows, |o| o.base.entity(k)))?;
    }
    d.set_item("entity_counts", stacked(py, rows, |o| &o.base.entity_counts))?;
    d.set_item("hand_summary", stacked(py, rows, |o| &o.hand_summary))?;
    d.set_item("menu", stacked_prefix(py, rows, menu_len, |o| &o.menu))?;
    d.set_item("menu_high", stacked_prefix(py, rows, menu_len, |o| &o.menu_high))?;
    d.set_item("menu_hidden", stacked_prefix(py, rows, menu_len, |o| &o.menu_hidden))?;
    if rows.first().is_some_and(|o| o.menu_discard.is_some()) {
        d.set_item("menu_discard", stacked_prefix(py, rows, menu_len, |o| o.menu_discard.as_deref().expect("discard menu")))?;
        d.set_item("menu_discard_ratio", stacked_prefix(py, rows, menu_len, |o| o.menu_discard_ratio.as_deref().expect("discard menu")))?;
    }
    if rows.first().is_some_and(|o| o.shop_actions.is_some()) {
        d.set_item("shop_actions", stacked(py, rows, |o| o.shop_actions.as_deref().expect("shop rows")))?;
    }
    if rows.first().is_some_and(|o| o.shop_refs.is_some()) {
        d.set_item("shop_base", stacked(py, rows, |o| &o.shop_refs.as_ref().expect("v3 shop keys").base))?;
        d.set_item("shop_cards", stacked(py, rows, |o| &o.shop_refs.as_ref().expect("v3 shop keys").cards))?;
        d.set_item("shop_refs", stacked_u8(py, rows, |o| &o.shop_refs.as_ref().expect("v3 shop keys").refs))?;
    }
    if rows.first().is_some_and(|o| o.v3.is_some()) {
        d.set_item("v3", stacked(py, rows, |o| o.v3.as_deref().expect("v3 key")))?;
    }
    if rows.first().is_some_and(|o| o.hand_refs.is_some()) {
        d.set_item("hand_refs", stacked(py, rows, |o| o.hand_refs.as_deref().expect("hand_refs key")))?;
    }
    if rows.first().is_some_and(|o| o.pending.is_some()) {
        d.set_item("pending", stacked(py, rows, |o| o.pending.as_ref().expect("pending key")))?;
    }
    if rows.first().is_some_and(|o| o.move_jokers.is_some()) {
        d.set_item("move_jokers", stacked(py, rows, |o| o.move_jokers.as_deref().expect("move_jokers key")))?;
    }
    if rows.first().is_some_and(|o| o.move_refs.is_some()) {
        d.set_item("move_refs", stacked(py, rows, |o| o.move_refs.as_deref().expect("move_refs key")))?;
    }
    if rows.first().is_some_and(|o| o.tarot_pending.is_some()) {
        d.set_item("tarot_pending", stacked(py, rows, |o| o.tarot_pending.as_ref().expect("tarot_pending key")))?;
    }
    if rows.first().is_some_and(|o| o.hand_pending.is_some()) {
        d.set_item("hand_pending", stacked(py, rows, |o| o.hand_pending.as_ref().expect("hand_pending key")))?;
    }
    if rows.first().is_some_and(|o| o.hmove_refs.is_some()) {
        d.set_item("hmove_refs", stacked(py, rows, |o| o.hmove_refs.as_deref().expect("hmove_refs key")))?;
    }
    Ok(d)
}

/// Pack all envs' action masks directly into one fresh `PyByteArray` (`n * actions` 0/1 bytes).
fn masks_all_bytes<'py>(py: Python<'py>, masks: &[Vec<bool>]) -> Bound<'py, PyByteArray> {
    let a = masks.first().map_or(0, Vec::len);
    PyByteArray::new_with(py, masks.len() * a, |buf| {
        if a > 0 {
            for (chunk, m) in buf.chunks_exact_mut(a).zip(masks) {
                for (dst, &x) in chunk.iter_mut().zip(m) {
                    *dst = u8::from(x);
                }
            }
        }
        Ok(())
    })
    .expect("bytearray")
}

/// The stacked observation dict (keys as `obs_dict`).
fn stacked_obs<'py>(py: Python<'py>, rows: &[&Obs]) -> PyResult<Bound<'py, PyDict>> {
    let d = PyDict::new(py);
    d.set_item("global", stacked(py, rows, |o| &o.base.global))?;
    for (k, name) in ENTITY_KEYS.iter().enumerate() {
        d.set_item(*name, stacked(py, rows, |o| o.base.entity(k)))?;
    }
    d.set_item("entity_counts", stacked(py, rows, |o| &o.base.entity_counts))?;
    d.set_item("hand_summary", stacked(py, rows, |o| &o.hand_summary))?;
    d.set_item("menu", stacked(py, rows, |o| &o.menu))?;
    d.set_item("menu_high", stacked(py, rows, |o| &o.menu_high))?;
    d.set_item("menu_hidden", stacked(py, rows, |o| &o.menu_hidden))?;
    if rows.first().is_some_and(|o| o.menu_discard.is_some()) {
        d.set_item("menu_discard", stacked(py, rows, |o| o.menu_discard.as_deref().expect("discard menu")))?;
        d.set_item("menu_discard_ratio", stacked(py, rows, |o| o.menu_discard_ratio.as_deref().expect("discard menu")))?;
    }
    if rows.first().is_some_and(|o| o.shop_actions.is_some()) {
        d.set_item("shop_actions", stacked(py, rows, |o| o.shop_actions.as_deref().expect("shop rows")))?;
    }
    if rows.first().is_some_and(|o| o.shop_refs.is_some()) {
        d.set_item("shop_base", stacked(py, rows, |o| &o.shop_refs.as_ref().expect("v3 shop keys").base))?;
        d.set_item("shop_cards", stacked(py, rows, |o| &o.shop_refs.as_ref().expect("v3 shop keys").cards))?;
        d.set_item("shop_refs", stacked(py, rows, |o| &o.shop_refs.as_ref().expect("v3 shop keys").refs))?;
    }
    if rows.first().is_some_and(|o| o.v3.is_some()) {
        d.set_item("v3", stacked(py, rows, |o| o.v3.as_deref().expect("v3 key")))?;
    }
    if rows.first().is_some_and(|o| o.hand_refs.is_some()) {
        d.set_item("hand_refs", stacked(py, rows, |o| o.hand_refs.as_deref().expect("hand_refs key")))?;
    }
    if rows.first().is_some_and(|o| o.pending.is_some()) {
        d.set_item("pending", stacked(py, rows, |o| o.pending.as_ref().expect("pending key")))?;
    }
    if rows.first().is_some_and(|o| o.move_jokers.is_some()) {
        d.set_item("move_jokers", stacked(py, rows, |o| o.move_jokers.as_deref().expect("move_jokers key")))?;
    }
    if rows.first().is_some_and(|o| o.move_refs.is_some()) {
        d.set_item("move_refs", stacked(py, rows, |o| o.move_refs.as_deref().expect("move_refs key")))?;
    }
    if rows.first().is_some_and(|o| o.tarot_pending.is_some()) {
        d.set_item("tarot_pending", stacked(py, rows, |o| o.tarot_pending.as_ref().expect("tarot_pending key")))?;
    }
    if rows.first().is_some_and(|o| o.hand_pending.is_some()) {
        d.set_item("hand_pending", stacked(py, rows, |o| o.hand_pending.as_ref().expect("hand_pending key")))?;
    }
    if rows.first().is_some_and(|o| o.hmove_refs.is_some()) {
        d.set_item("hmove_refs", stacked(py, rows, |o| o.hmove_refs.as_deref().expect("hmove_refs key")))?;
    }
    Ok(d)
}

/// The lowest index's error, if any env failed.
fn first_err<T>(results: Vec<Result<T, ObsError>>) -> PyResult<Vec<T>> {
    results.into_iter().collect::<Result<Vec<T>, ObsError>>().map_err(err)
}

#[derive(Clone, Copy)]
struct SlabPtr {
    addr: usize,
    row_bytes: usize,
}

impl SlabPtr {
    #[inline]
    unsafe fn env_slice_mut(&self, pos: usize, env_i: usize, n_envs: usize) -> &mut [u8] {
        let offset = (pos * n_envs + env_i) * self.row_bytes;
        unsafe { std::slice::from_raw_parts_mut((self.addr + offset) as *mut u8, self.row_bytes) }
    }
}

struct V3Slabs {
    global: SlabPtr,
    hand_card: SlabPtr,
    joker: SlabPtr,
    consumable: SlabPtr,
    shop_item: SlabPtr,
    pack_card: SlabPtr,
    entity_counts: SlabPtr,
    hand_summary: SlabPtr,
    menu: SlabPtr,
    menu_high: SlabPtr,
    menu_hidden: SlabPtr,
    menu_discard: SlabPtr,
    menu_discard_ratio: SlabPtr,
    shop_base: SlabPtr,
    shop_cards: SlabPtr,
    shop_refs: SlabPtr,
    v3: SlabPtr,
    pending: Option<SlabPtr>,
    move_jokers: Option<SlabPtr>,
    move_refs: Option<SlabPtr>,
    tarot_pending: Option<SlabPtr>,
    hand_pending: Option<SlabPtr>,
    hmove_refs: Option<SlabPtr>,
    action_masks: SlabPtr,
    rewards_addr: usize,
    dones_addr: usize,
    substeps_addr: usize,
}

struct BindingInner {
    buffer_size: usize,
    n_envs: usize,
    actions: usize,
    menu_len: usize,
    slabs: V3Slabs,
    /// Per `(pos * n_envs + i)` flag: 1 means the buffer slot may hold non-zero shop arrays and must be cleared
    /// when a non-shop step writes to it; 0 means all three shop arrays (`shop_base`, `shop_cards`, `shop_refs`)
    /// are already identically zero in that slot.
    shop_slot_dirty: Vec<AtomicU8>,
    /// Per `(pos * n_envs + i)` previous active dirty prefix (`0..=menu_len`, or `u16::MAX` for full `menu_len`)
    /// for `menu`/`menu_high`/`menu_hidden` (P3-C).
    menu_slot_dirty: Vec<AtomicU16>,
    /// Per `(pos * n_envs + i)` previous active dirty prefix (`0..=menu_len`, or `u16::MAX` for full `menu_len`)
    /// for `menu_discard`/`menu_discard_ratio` (P3-C).
    discard_slot_dirty: Vec<AtomicU16>,
    /// Exclusive writer lock across `copy_current_into`, `step_compact_into`, and
    /// `start_step_compact_range`..`finish_step_compact_range` so two vectors cannot write concurrently.
    writer_active: AtomicBool,
}

/// RAII exclusive writer guard for [`BindingInner::writer_active`] (releases on normal exit or unwind).
struct BindingWriteGuard {
    inner: Arc<BindingInner>,
}

impl BindingWriteGuard {
    fn acquire(inner: &Arc<BindingInner>) -> PyResult<Self> {
        if inner
            .writer_active
            .compare_exchange(false, true, Ordering::Acquire, Ordering::Relaxed)
            .is_err()
        {
            return Err(PyRuntimeError::new_err(
                "RolloutBufferBinding is already in use by an active copy/step",
            ));
        }
        Ok(Self { inner: Arc::clone(inner) })
    }
}

impl Drop for BindingWriteGuard {
    fn drop(&mut self) {
        self.inner.writer_active.store(false, Ordering::Release);
    }
}

/// Keeps each validated Python buffer export (`Py_buffer`) pinned so resizable buffers (e.g. `bytearray`,
/// `ndarray.resize`) cannot reallocate while bound.
#[allow(dead_code)]
enum HeldBuffer {
    F32(PyBuffer<f32>),
    U8(PyBuffer<u8>),
    Untyped(PyUntypedBuffer),
}

/// Validated zero-copy binding to a `V3RolloutBuffer`'s pre-allocated NumPy slabs.
/// Keeps every Python buffer export pinned for the lifetime of the binding so pointers cannot dangle.
#[pyclass(name = "RolloutBufferBinding", module = "balatro_native._native")]
pub struct PyRolloutBinding {
    _held_buffers: Vec<HeldBuffer>,
    inner: Arc<BindingInner>,
}

#[pymethods]
impl PyRolloutBinding {
    /// Mark all `(pos, env)` shop, menu, and discard slots dirty so the next write zeroes them unconditionally.
    fn mark_all_dirty(&self) {
        let full_menu = self.inner.menu_len.min(usize::from(u16::MAX)) as u16;
        for flag in &self.inner.shop_slot_dirty {
            flag.store(1, Ordering::Relaxed);
        }
        for flag in &self.inner.menu_slot_dirty {
            flag.store(full_menu, Ordering::Relaxed);
        }
        for flag in &self.inner.discard_slot_dirty {
            flag.store(full_menu, Ordering::Relaxed);
        }
    }

    #[getter]
    fn buffer_size(&self) -> usize {
        self.inner.buffer_size
    }

    #[getter]
    fn n_envs(&self) -> usize {
        self.inner.n_envs
    }

    #[getter]
    fn menu_len(&self) -> usize {
        self.inner.menu_len
    }
}

struct FastDoneEvent {
    env_idx: usize,
    terminated: bool,
    truncated: bool,
    info: crate::types::Info,
    terminal_obs: Option<Obs>,
    new_game_seed: String,
    new_episode_count: u64,
}

#[derive(Clone, Copy)]
struct PreStepMeta {
    env_idx: usize,
    action: usize,
    episode_count: u64,
    step_count: u64,
    phase: Option<&'static str>,
}

struct LastStepPreEntry {
    env_idx: usize,
    action: usize,
    episode_count: u64,
    step_count: u64,
    phase: Option<&'static str>,
    game_seed: String,
    wrapper_state: String,
}

struct PendingRangeState {
    results: Vec<Mutex<Option<(PreStepMeta, Result<Option<Box<FastDoneEvent>>, ObsError>)>>>,
    all_tail_zero: AtomicBool,
    all_refs_exact: AtomicBool,
}

struct PendingRangeStep {
    _write_guard: BindingWriteGuard,
    _binding_keepalive: Py<PyRolloutBinding>,
    state: Arc<PendingRangeState>,
}

fn validate_f32_slab<'py>(
    obs_dict: &Bound<'py, PyDict>,
    key: &str,
    buffer_size: usize,
    n_envs: usize,
    row_elems: usize,
    held: &mut Vec<HeldBuffer>,
    ranges: &mut Vec<(usize, usize)>,
) -> PyResult<SlabPtr> {
    let obj = obs_dict
        .get_item(key)?
        .ok_or_else(|| PyValueError::new_err(format!("bind_rollout_buffer: missing obs key {key:?}")))?;
    let buf: PyBuffer<f32> = PyBuffer::get(&obj)?;
    if buf.readonly() {
        return Err(PyValueError::new_err(format!("bind_rollout_buffer: obs[{key:?}] is read-only")));
    }
    if !buf.is_c_contiguous() {
        return Err(PyValueError::new_err(format!("bind_rollout_buffer: obs[{key:?}] is not C-contiguous")));
    }
    let row_bytes = row_elems * 4;
    let expected_bytes = buffer_size * n_envs * row_bytes;
    if buf.len_bytes() != expected_bytes {
        return Err(PyValueError::new_err(format!(
            "bind_rollout_buffer: obs[{key:?}] nbytes {} != expected {expected_bytes}",
            buf.len_bytes()
        )));
    }
    let shape = buf.shape();
    if shape.len() < 2 || shape[0] as usize != buffer_size || shape[1] as usize != n_envs {
        return Err(PyValueError::new_err(format!(
            "bind_rollout_buffer: obs[{key:?}] shape {shape:?} does not start with ({buffer_size}, {n_envs})"
        )));
    }
    let addr = buf.buf_ptr() as usize;
    ranges.push((addr, addr.saturating_add(expected_bytes)));
    held.push(HeldBuffer::F32(buf));
    Ok(SlabPtr { addr, row_bytes })
}

fn validate_u8_slab<'py>(
    obs_dict: &Bound<'py, PyDict>,
    key: &str,
    buffer_size: usize,
    n_envs: usize,
    row_elems: usize,
    held: &mut Vec<HeldBuffer>,
    ranges: &mut Vec<(usize, usize)>,
) -> PyResult<SlabPtr> {
    let obj = obs_dict
        .get_item(key)?
        .ok_or_else(|| PyValueError::new_err(format!("bind_rollout_buffer: missing obs key {key:?}")))?;
    let buf: PyBuffer<u8> = PyBuffer::get(&obj)?;
    if buf.readonly() {
        return Err(PyValueError::new_err(format!("bind_rollout_buffer: obs[{key:?}] is read-only")));
    }
    if !buf.is_c_contiguous() {
        return Err(PyValueError::new_err(format!("bind_rollout_buffer: obs[{key:?}] is not C-contiguous")));
    }
    let expected_bytes = buffer_size * n_envs * row_elems;
    if buf.len_bytes() != expected_bytes {
        return Err(PyValueError::new_err(format!(
            "bind_rollout_buffer: obs[{key:?}] nbytes {} != expected {expected_bytes}",
            buf.len_bytes()
        )));
    }
    let shape = buf.shape();
    if shape.len() < 2 || shape[0] as usize != buffer_size || shape[1] as usize != n_envs {
        return Err(PyValueError::new_err(format!(
            "bind_rollout_buffer: obs[{key:?}] shape {shape:?} does not start with ({buffer_size}, {n_envs})"
        )));
    }
    let addr = buf.buf_ptr() as usize;
    ranges.push((addr, addr.saturating_add(expected_bytes)));
    held.push(HeldBuffer::U8(buf));
    Ok(SlabPtr { addr, row_bytes: row_elems })
}

fn validate_bool_or_u8_buf<'py>(
    obj: &Bound<'py, PyAny>,
    name: &str,
    expected_bytes: usize,
    held: &mut Vec<HeldBuffer>,
    ranges: &mut Vec<(usize, usize)>,
) -> PyResult<usize> {
    let buf = PyUntypedBuffer::get(obj)?;
    let fmt = buf.format().to_bytes();
    if buf.readonly()
        || !buf.is_c_contiguous()
        || buf.item_size() != 1
        || buf.len_bytes() != expected_bytes
        || (fmt != b"?" && fmt != b"B")
    {
        return Err(PyValueError::new_err(format!("bind_rollout_buffer: invalid {name} buffer")));
    }
    let addr = buf.buf_ptr() as usize;
    ranges.push((addr, addr.saturating_add(expected_bytes)));
    held.push(HeldBuffer::Untyped(buf));
    Ok(addr)
}

/// Write env `i`'s current `Obs` and `action_masks` directly into `binding` at row `pos`.
/// SAFETY: caller must guarantee `pos < binding.buffer_size`, `env_i < binding.n_envs`, and exclusive access to `(pos, env_i)`.
unsafe fn write_env_into_binding(
    env: &NativeEnv,
    binding: &BindingInner,
    pos: usize,
    env_i: usize,
) -> Result<(bool, bool), ObsError> {
    let n_envs = binding.n_envs;
    let menu_len = binding.menu_len;
    let obs = env.last_obs();
    let s = &binding.slabs;

    unsafe {
        s.global.env_slice_mut(pos, env_i, n_envs).copy_from_slice(f32_as_ne_bytes(&obs.base.global));
        s.hand_card.env_slice_mut(pos, env_i, n_envs).copy_from_slice(f32_as_ne_bytes(obs.base.entity(0)));
        s.joker.env_slice_mut(pos, env_i, n_envs).copy_from_slice(f32_as_ne_bytes(obs.base.entity(1)));
        s.consumable.env_slice_mut(pos, env_i, n_envs).copy_from_slice(f32_as_ne_bytes(obs.base.entity(2)));
        s.shop_item.env_slice_mut(pos, env_i, n_envs).copy_from_slice(f32_as_ne_bytes(obs.base.entity(3)));
        s.pack_card.env_slice_mut(pos, env_i, n_envs).copy_from_slice(f32_as_ne_bytes(obs.base.entity(4)));
        s.entity_counts.env_slice_mut(pos, env_i, n_envs).copy_from_slice(f32_as_ne_bytes(&obs.base.entity_counts));
        s.hand_summary.env_slice_mut(pos, env_i, n_envs).copy_from_slice(f32_as_ne_bytes(&obs.hand_summary));

        let slot_idx = pos * n_envs + env_i;
        let (menu_dirty_src, discard_dirty_src) = env.menu_dirty_counts();

        // Menu arrays (`menu`, `menu_high`, `menu_hidden`): skip copying/zeroing 5.2 KB/env when both
        // source and destination slot are known zero, and copy only the active prefix `0..cur_menu` (P3-C).
        let prev_menu = {
            let raw = usize::from(binding.menu_slot_dirty[slot_idx].load(Ordering::Relaxed));
            if raw == usize::from(u16::MAX) { menu_len } else { raw.min(menu_len) }
        };
        let cur_menu = menu_dirty_src.min(menu_len);
        if cur_menu == 0 {
            if prev_menu > 0 {
                let clr = prev_menu * 4;
                s.menu.env_slice_mut(pos, env_i, n_envs)[..clr].fill(0);
                s.menu_high.env_slice_mut(pos, env_i, n_envs)[..clr].fill(0);
                s.menu_hidden.env_slice_mut(pos, env_i, n_envs)[..clr].fill(0);
                binding.menu_slot_dirty[slot_idx].store(0, Ordering::Relaxed);
            }
        } else {
            let copy_bytes = cur_menu * 4;
            let dst_m = s.menu.env_slice_mut(pos, env_i, n_envs);
            dst_m[..copy_bytes].copy_from_slice(f32_as_ne_bytes(&obs.menu[..cur_menu]));
            if prev_menu > cur_menu {
                dst_m[copy_bytes..prev_menu * 4].fill(0);
            }
            let dst_mh = s.menu_high.env_slice_mut(pos, env_i, n_envs);
            dst_mh[..copy_bytes].copy_from_slice(f32_as_ne_bytes(&obs.menu_high[..cur_menu]));
            if prev_menu > cur_menu {
                dst_mh[copy_bytes..prev_menu * 4].fill(0);
            }
            let dst_hd = s.menu_hidden.env_slice_mut(pos, env_i, n_envs);
            dst_hd[..copy_bytes].copy_from_slice(f32_as_ne_bytes(&obs.menu_hidden[..cur_menu]));
            if prev_menu > cur_menu {
                dst_hd[copy_bytes..prev_menu * 4].fill(0);
            }
            let store_val = if cur_menu >= usize::from(u16::MAX) { u16::MAX } else { cur_menu as u16 };
            binding.menu_slot_dirty[slot_idx].store(store_val, Ordering::Relaxed);
        }

        // Discard menu arrays (`menu_discard`, `menu_discard_ratio`): skip copying/zeroing 3.5 KB/env on
        // the ~80% non-discard-drawn steps (P3-C).
        let prev_disc = {
            let raw = usize::from(binding.discard_slot_dirty[slot_idx].load(Ordering::Relaxed));
            if raw == usize::from(u16::MAX) { menu_len } else { raw.min(menu_len) }
        };
        let cur_disc = discard_dirty_src.min(menu_len);
        if cur_disc == 0 {
            if prev_disc > 0 {
                let clr = prev_disc * 4;
                s.menu_discard.env_slice_mut(pos, env_i, n_envs)[..clr].fill(0);
                s.menu_discard_ratio.env_slice_mut(pos, env_i, n_envs)[..clr].fill(0);
                binding.discard_slot_dirty[slot_idx].store(0, Ordering::Relaxed);
            }
        } else {
            let copy_bytes = cur_disc * 4;
            let md = obs.menu_discard.as_deref().expect("v3 discard menu");
            let mdr = obs.menu_discard_ratio.as_deref().expect("v3 discard menu");
            let dst_md = s.menu_discard.env_slice_mut(pos, env_i, n_envs);
            dst_md[..copy_bytes].copy_from_slice(f32_as_ne_bytes(&md[..cur_disc]));
            if prev_disc > cur_disc {
                dst_md[copy_bytes..prev_disc * 4].fill(0);
            }
            let dst_mdr = s.menu_discard_ratio.env_slice_mut(pos, env_i, n_envs);
            dst_mdr[..copy_bytes].copy_from_slice(f32_as_ne_bytes(&mdr[..cur_disc]));
            if prev_disc > cur_disc {
                dst_mdr[copy_bytes..prev_disc * 4].fill(0);
            }
            let store_val = if cur_disc >= usize::from(u16::MAX) { u16::MAX } else { cur_disc as u16 };
            binding.discard_slot_dirty[slot_idx].store(store_val, Ordering::Relaxed);
        }

        let v3 = obs.v3.as_deref().expect("v3 key");
        s.v3.env_slice_mut(pos, env_i, n_envs).copy_from_slice(f32_as_ne_bytes(v3));

        if let Some(ps) = s.pending {
            let p = obs.pending.as_ref().expect("pending key");
            ps.env_slice_mut(pos, env_i, n_envs).copy_from_slice(f32_as_ne_bytes(p));
        }
        if let Some(mjs) = s.move_jokers {
            let mj = obs.move_jokers.as_deref().expect("move_jokers key");
            mjs.env_slice_mut(pos, env_i, n_envs).copy_from_slice(f32_as_ne_bytes(mj));
        }
        if let Some(mrs) = s.move_refs {
            let mr = obs.move_refs.as_deref().expect("move_refs key");
            mrs.env_slice_mut(pos, env_i, n_envs).copy_from_slice(f32_as_ne_bytes(mr));
        }
        if let Some(tps) = s.tarot_pending {
            let tp = obs.tarot_pending.as_ref().expect("tarot_pending key");
            tps.env_slice_mut(pos, env_i, n_envs).copy_from_slice(f32_as_ne_bytes(tp));
        }
        if let Some(hps) = s.hand_pending {
            let hp = obs.hand_pending.as_ref().expect("hand_pending key");
            hps.env_slice_mut(pos, env_i, n_envs).copy_from_slice(f32_as_ne_bytes(hp));
        }
        if let Some(hmrs) = s.hmove_refs {
            let hmr = obs.hmove_refs.as_deref().expect("hmove_refs key");
            hmrs.env_slice_mut(pos, env_i, n_envs).copy_from_slice(f32_as_ne_bytes(hmr));
        }

        // Shop arrays: bit 1 tracks shop_base+shop_refs dirty, bit 2 tracks shop_cards dirty.
        // Splitting cards from base/refs avoids zeroing 25 KB of untouched base/refs on hand-play steps when hand_moves=True.
        let (db, dc, dr) = env.shop_dirty_counts();
        let mut refs_exact = true;
        let was_dirty = binding.shop_slot_dirty[slot_idx].load(Ordering::Relaxed);
        let sr = obs.shop_refs.as_ref().expect("v3 shop_refs");
        let mut new_dirty: u8 = 0;

        if db == 0 && dr == 0 {
            if (was_dirty & 1) != 0 {
                s.shop_base.env_slice_mut(pos, env_i, n_envs).fill(0);
                s.shop_refs.env_slice_mut(pos, env_i, n_envs).fill(0);
            }
        } else {
            let br_dirty = (was_dirty & 1) != 0;
            let dst_base = s.shop_base.env_slice_mut(pos, env_i, n_envs);
            let base_bytes = db * SHOP_BASE_WIDTH_V3 * 4;
            dst_base[..base_bytes].copy_from_slice(f32_as_ne_bytes(&sr.base[..db * SHOP_BASE_WIDTH_V3]));
            if br_dirty && base_bytes < dst_base.len() {
                dst_base[base_bytes..].fill(0);
            }
            let dst_refs = s.shop_refs.env_slice_mut(pos, env_i, n_envs);
            let refs_elems = dr * SHOP_REF_WIDTH_V3;
            for (d, &x) in dst_refs[..refs_elems].iter_mut().zip(&sr.refs[..refs_elems]) {
                if (0.0..=255.0).contains(&x) {
                    let u = x as u8;
                    if f32::from(u) == x {
                        *d = u;
                    } else {
                        refs_exact = false;
                        *d = u;
                    }
                } else {
                    refs_exact = false;
                    *d = 0;
                }
            }
            if br_dirty && refs_elems < dst_refs.len() {
                dst_refs[refs_elems..].fill(0);
            }
            new_dirty |= 1;
        }

        if dc == 0 {
            if (was_dirty & 2) != 0 {
                s.shop_cards.env_slice_mut(pos, env_i, n_envs).fill(0);
            }
        } else {
            let c_dirty = (was_dirty & 2) != 0;
            let dst_cards = s.shop_cards.env_slice_mut(pos, env_i, n_envs);
            let cards_bytes = dc * 15 * 4;
            dst_cards[..cards_bytes].copy_from_slice(f32_as_ne_bytes(&sr.cards[..dc * 15]));
            if c_dirty && cards_bytes < dst_cards.len() {
                dst_cards[cards_bytes..].fill(0);
            }
            new_dirty |= 2;
        }
        if new_dirty != was_dirty {
            binding.shop_slot_dirty[slot_idx].store(new_dirty, Ordering::Relaxed);
        }

        let dst_mask = s.action_masks.env_slice_mut(pos, env_i, n_envs);
        env.action_masks_u8_into(dst_mask)?;
        let tail_zero = env.menu_tail_all_zero(menu_len);
        Ok((tail_zero, refs_exact))
    }
}

fn step_one_compact_into(
    env: &mut NativeEnv,
    env_i: usize,
    action: usize,
    bi: &BindingInner,
    dst_pos: Option<usize>,
    all_tail_zero: &AtomicBool,
    all_refs_exact: &AtomicBool,
) -> (PreStepMeta, Result<Option<Box<FastDoneEvent>>, ObsError>) {
    let mut pre = PreStepMeta {
        env_idx: env_i,
        action,
        episode_count: env.base.episode_count,
        step_count: env.base.step_count,
        phase: env.base.phase().ok().map(|p| p.name()),
    };
    let (obs_ref, meta) = match env.step_ref_fast(action) {
        Ok(v) => v,
        Err(e) => return (pre, Err(e)),
    };
    let done = meta.terminated || meta.truncated;
    unsafe {
        *((bi.slabs.rewards_addr as *mut f32).add(env_i)) = meta.reward as f32;
        *((bi.slabs.dones_addr as *mut u8).add(env_i)) = u8::from(done);
        if bi.slabs.substeps_addr != 0 {
            *((bi.slabs.substeps_addr as *mut u8).add(env_i)) = meta.substep_kind;
        }
    }
    let ev = if done {
        let term_obs = if meta.truncated && !meta.terminated {
            Some(obs_ref.clone())
        } else {
            None
        };
        if let Err(e) = env.reset_ref_fast(None) {
            pre.episode_count = env.base.episode_count;
            pre.step_count = env.base.step_count;
            pre.phase = env.base.phase().ok().map(|p| p.name());
            return (pre, Err(e));
        }
        Some(Box::new(FastDoneEvent {
            env_idx: env_i,
            terminated: meta.terminated,
            truncated: meta.truncated,
            info: meta.info,
            terminal_obs: term_obs,
            new_game_seed: env.base.game_seed.clone(),
            new_episode_count: env.base.episode_count,
        }))
    } else if !meta.info.is_empty() {
        Some(Box::new(FastDoneEvent {
            env_idx: env_i,
            terminated: false,
            truncated: false,
            info: meta.info,
            terminal_obs: None,
            new_game_seed: String::new(),
            new_episode_count: 0,
        }))
    } else {
        None
    };
    if let Some(pos) = dst_pos {
        match unsafe { write_env_into_binding(env, bi, pos, env_i) } {
            Ok((tz, re)) => {
                if !tz {
                    all_tail_zero.store(false, Ordering::Relaxed);
                }
                if !re {
                    all_refs_exact.store(false, Ordering::Relaxed);
                }
            }
            Err(e) => {
                pre.episode_count = env.base.episode_count;
                pre.step_count = env.base.step_count;
                pre.phase = env.base.phase().ok().map(|p| p.name());
                return (pre, Err(e));
            }
        }
    }
    (pre, Ok(ev))
}

fn snapshot_last_step_pre(v: &NativeVecEnv, metas: &[PreStepMeta]) -> Vec<LastStepPreEntry> {
    metas
        .iter()
        .map(|m| {
            let e = v.env(m.env_idx);
            LastStepPreEntry {
                env_idx: m.env_idx,
                action: m.action,
                episode_count: m.episode_count,
                step_count: m.step_count,
                phase: m.phase,
                game_seed: e.base.game_seed.clone(),
                wrapper_state: crate::state::state_json(&e.base, &e.ws),
            }
        })
        .collect()
}

fn events_to_py_list<'py>(py: Python<'py>, events_raw: Vec<Option<Box<FastDoneEvent>>>) -> PyResult<Bound<'py, PyList>> {
    let mut py_events = Vec::new();
    for ev_opt in events_raw {
        if let Some(ev) = ev_opt {
            let info_d = info_dict(py, &ev.info)?;
            let tobs_py = match &ev.terminal_obs {
                Some(tobs) => obs_dict(py, tobs)?.into_any(),
                None => py.None().into_bound(py),
            };
            py_events.push(
                (
                    ev.env_idx,
                    ev.terminated,
                    ev.truncated,
                    info_d,
                    tobs_py,
                    ev.new_game_seed,
                    ev.new_episode_count,
                )
                    .into_pyobject(py)?
                    .into_any(),
            );
        }
    }
    PyList::new(py, py_events)
}

/// N native envs stepped in parallel (`scripts/native_vec_env.py` is the SB3 `VecEnv`).
#[pyclass(name = "NativeVecEnv", module = "balatro_native._native")]
pub struct PyNativeVecEnv {
    inner: Option<NativeVecEnv>,
    pending: Option<PendingRangeStep>,
    last_step_pre: Vec<LastStepPreEntry>,
}

impl Drop for PyNativeVecEnv {
    fn drop(&mut self) {
        if let Some(v) = &mut self.inner
            && v.has_bg()
        {
            v.finish_bg();
        }
        self.pending = None;
    }
}

impl PyNativeVecEnv {
    fn vec(&self) -> PyResult<&NativeVecEnv> {
        if self.pending.is_some() {
            return Err(PyRuntimeError::new_err(
                "NativeVecEnv: async step in flight; call finish_step_compact_range() first",
            ));
        }
        self.inner.as_ref().ok_or_else(|| PyRuntimeError::new_err("NativeVecEnv is closed"))
    }

    fn vec_mut(&mut self) -> PyResult<&mut NativeVecEnv> {
        if self.pending.is_some() {
            return Err(PyRuntimeError::new_err(
                "NativeVecEnv: async step in flight; call finish_step_compact_range() first",
            ));
        }
        self.inner.as_mut().ok_or_else(|| PyRuntimeError::new_err("NativeVecEnv is closed"))
    }

    fn index(&self, i: usize) -> PyResult<usize> {
        let n = self.vec()?.len();
        if i < n { Ok(i) } else { Err(PyIndexError::new_err(format!("env index {i} out of range (num_envs {n})"))) }
    }
}

#[pymethods]
impl PyNativeVecEnv {
    /// Env i is `NativeEnv(seed_prefixes[i], actions, max_steps, honest_menu, discard_menu, discard_draws,
    /// rng_seeds[i])`; `threads` threads step them (1: all on the calling thread).
    #[new]
    #[pyo3(signature = (seed_prefixes, actions=500, max_steps=600, honest_menu=true, discard_menu=false, discard_draws=6, threads=1, rng_seeds=None, shop_actions=false, shop_cap=None, shop_swaps=false, obs_version="v1", reward_mode="legacy", shop_visit_cap=None, hand_cap=8, joker_moves=false, tarot_steps=false, hand_moves=false))]
    #[allow(clippy::too_many_arguments)]
    fn new(
        seed_prefixes: Vec<String>,
        actions: usize,
        max_steps: u64,
        honest_menu: bool,
        discard_menu: bool,
        discard_draws: usize,
        threads: usize,
        rng_seeds: Option<Vec<Option<u128>>>,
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
        if seed_prefixes.is_empty() {
            return Err(PyValueError::new_err("at least one env"));
        }
        let rng_seeds = rng_seeds.unwrap_or_else(|| vec![None; seed_prefixes.len()]);
        if rng_seeds.len() != seed_prefixes.len() {
            return Err(PyValueError::new_err("one rng seed (or None) per env"));
        }
        let envs = seed_prefixes
            .iter()
            .zip(&rng_seeds)
            .map(|(p, &s)| {
                let cfg = EnvConfig {
                    seed_prefix: p.clone(),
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
                Ok(NativeEnv::with_base(cfg, make_base(p, max_steps, s)))
            })
            .collect::<PyResult<Vec<_>>>()?;
        let inner = NativeVecEnv::new(envs, threads).map_err(|e| PyRuntimeError::new_err(e.to_string()))?;
        Ok(PyNativeVecEnv { inner: Some(inner), pending: None, last_step_pre: Vec::new() })
    }

    #[getter]
    fn num_envs(&self) -> PyResult<usize> {
        Ok(self.vec()?.len())
    }

    #[getter]
    fn threads(&self) -> PyResult<usize> {
        Ok(self.vec()?.threads())
    }

    #[getter]
    fn closed(&self) -> bool {
        self.inner.is_none()
    }

    /// `(obs, infos)`: obs a dict of stacked bytearrays, infos a list of dicts. `seeds[i]` None: unseeded.
    fn reset<'py>(&mut self, py: Python<'py>, seeds: Vec<Option<u128>>) -> PyResult<(Bound<'py, PyDict>, Bound<'py, PyList>)> {
        let v = self.vec_mut()?;
        if seeds.len() != v.len() {
            return Err(PyValueError::new_err("one seed (or None) per env"));
        }
        let infos_raw = first_err(py.detach(|| v.reset_in_place(&seeds)))?;
        let guards: Vec<_> = (0..v.len()).map(|i| v.env(i)).collect();
        let rows: Vec<&Obs> = guards.iter().map(|g| g.last_obs()).collect();
        let obs = stacked_obs(py, &rows)?;
        drop(guards);
        let infos: Vec<_> = infos_raw.iter().map(|i| info_dict(py, i)).collect::<PyResult<_>>()?;
        Ok((obs, PyList::new(py, infos)?))
    }

    /// Compact reset: `(obs, masks, infos)` where `menu*` is sliced to `..menu_len` and `shop_refs` is `uint8`.
    #[pyo3(signature = (seeds, menu_len=436))]
    #[allow(clippy::type_complexity)]
    fn reset_compact<'py>(
        &mut self,
        py: Python<'py>,
        seeds: Vec<Option<u128>>,
        menu_len: usize,
    ) -> PyResult<(Bound<'py, PyDict>, Bound<'py, PyByteArray>, Bound<'py, PyList>)> {
        let v = self.vec_mut()?;
        if seeds.len() != v.len() {
            return Err(PyValueError::new_err("one seed (or None) per env"));
        }
        let n = v.len();
        let (infos_raw, masks) = py.detach(|| -> Result<(Vec<crate::types::Info>, Vec<Vec<bool>>), ObsError> {
            let infos = v.reset_in_place(&seeds).into_iter().collect::<Result<Vec<_>, _>>()?;
            let idx: Vec<usize> = (0..n).collect();
            let masks = v.action_masks(&idx)?;
            Ok((infos, masks))
        }).map_err(err)?;
        let guards: Vec<_> = (0..n).map(|i| v.env(i)).collect();
        let rows: Vec<&Obs> = guards.iter().map(|g| g.last_obs()).collect();
        let obs = stacked_obs_compact(py, &rows, menu_len)?;
        drop(guards);
        let mask_ba = masks_all_bytes(py, &masks);
        let infos: Vec<_> = infos_raw.iter().map(|i| info_dict(py, i)).collect::<PyResult<_>>()?;
        Ok((obs, mask_ba, PyList::new(py, infos)?))
    }

    /// One vector step with autoreset: `(obs, rewards, terminated, truncated, infos, terminal_obs, reset_infos)`.
    /// `obs` is stacked (the reset observation for envs that ended); `terminal_obs[i]` / `reset_infos[i]` are the
    /// step's own observation dict and the reset's info for an env that ended, else None.
    #[allow(clippy::type_complexity)]
    fn step<'py>(
        &mut self,
        py: Python<'py>,
        actions: Vec<usize>,
    ) -> PyResult<(
        Bound<'py, PyDict>,
        Vec<f64>,
        Vec<bool>,
        Vec<bool>,
        Bound<'py, PyList>,
        Bound<'py, PyList>,
        Bound<'py, PyList>,
    )> {
        let v = self.vec_mut()?;
        if actions.len() != v.len() {
            return Err(PyValueError::new_err("one action per env"));
        }
        let out = first_err(py.detach(|| v.step_in_place(&actions)))?;
        let guards: Vec<_> = (0..v.len()).map(|i| v.env(i)).collect();
        let rows: Vec<&Obs> = guards.iter().map(|g| g.last_obs()).collect();
        let obs = stacked_obs(py, &rows)?;
        drop(guards);
        let rewards = out.iter().map(|s| s.reward).collect();
        let term = out.iter().map(|s| s.terminated).collect();
        let trunc = out.iter().map(|s| s.truncated).collect();
        let infos: Vec<_> = out.iter().map(|s| info_dict(py, &s.info)).collect::<PyResult<_>>()?;
        let mut terminal = Vec::with_capacity(out.len());
        let mut reset_infos = Vec::with_capacity(out.len());
        for s in &out {
            match (&s.terminal_obs, &s.reset_info) {
                (Some(tobs), Some(ri)) => {
                    terminal.push(obs_dict(py, tobs)?.into_any());
                    reset_infos.push(info_dict(py, ri)?.into_any());
                }
                _ => {
                    terminal.push(py.None().into_bound(py));
                    reset_infos.push(py.None().into_bound(py));
                }
            }
        }
        Ok((obs, rewards, term, trunc, PyList::new(py, infos)?, PyList::new(py, terminal)?, PyList::new(py, reset_infos)?))
    }

    /// Compact vector step with autoreset and bundled `action_masks`:
    /// `(obs, masks, rewards, terminated, truncated, infos, terminal_obs, reset_infos)`.
    /// `menu*` is sliced to `..menu_len` floats (default 436) and `shop_refs` is `uint8` (1 byte/ref instead of 4).
    #[pyo3(signature = (actions, menu_len=436))]
    #[allow(clippy::type_complexity)]
    fn step_compact<'py>(
        &mut self,
        py: Python<'py>,
        actions: Vec<usize>,
        menu_len: usize,
    ) -> PyResult<(
        Bound<'py, PyDict>,
        Bound<'py, PyByteArray>,
        Vec<f64>,
        Vec<bool>,
        Vec<bool>,
        Bound<'py, PyList>,
        Bound<'py, PyList>,
        Bound<'py, PyList>,
    )> {
        let v = self.vec_mut()?;
        if actions.len() != v.len() {
            return Err(PyValueError::new_err("one action per env"));
        }
        let n = v.len();
        let (out, masks) = py.detach(|| -> Result<(Vec<crate::vector::VecStepMeta>, Vec<Vec<bool>>), ObsError> {
            let out = v.step_in_place(&actions).into_iter().collect::<Result<Vec<_>, _>>()?;
            let idx: Vec<usize> = (0..n).collect();
            let masks = v.action_masks(&idx)?;
            Ok((out, masks))
        }).map_err(err)?;
        let guards: Vec<_> = (0..n).map(|i| v.env(i)).collect();
        let rows: Vec<&Obs> = guards.iter().map(|g| g.last_obs()).collect();
        let obs = stacked_obs_compact(py, &rows, menu_len)?;
        drop(guards);
        let mask_ba = masks_all_bytes(py, &masks);
        let rewards = out.iter().map(|s| s.reward).collect();
        let term = out.iter().map(|s| s.terminated).collect();
        let trunc = out.iter().map(|s| s.truncated).collect();
        let infos: Vec<_> = out.iter().map(|s| info_dict(py, &s.info)).collect::<PyResult<_>>()?;
        let mut terminal = Vec::with_capacity(out.len());
        let mut reset_infos = Vec::with_capacity(out.len());
        for s in &out {
            match (&s.terminal_obs, &s.reset_info) {
                (Some(tobs), Some(ri)) => {
                    terminal.push(obs_dict(py, tobs)?.into_any());
                    reset_infos.push(info_dict(py, ri)?.into_any());
                }
                _ => {
                    terminal.push(py.None().into_bound(py));
                    reset_infos.push(py.None().into_bound(py));
                }
            }
        }
        Ok((obs, mask_ba, rewards, term, trunc, PyList::new(py, infos)?, PyList::new(py, terminal)?, PyList::new(py, reset_infos)?))
    }

    /// The masks of the envs in `indices`, one fresh bytearray of `len(indices) x actions` 0/1 bytes.
    fn action_masks_all<'py>(&self, py: Python<'py>, indices: Vec<usize>) -> PyResult<Bound<'py, PyByteArray>> {
        for &i in &indices {
            self.index(i)?;
        }
        let masks = self.vec()?.action_masks(&indices).map_err(err)?;
        Ok(masks_all_bytes(py, &masks))
    }

    /// Validate and bind a `V3RolloutBuffer`'s pre-allocated NumPy slabs for zero-copy `step_compact_into`.
    #[pyo3(signature = (obs_dict, action_masks, rewards_out, dones_out, buffer_size, menu_len=436, substeps_out=None))]
    #[allow(clippy::too_many_arguments)]
    fn bind_rollout_buffer<'py>(
        &self,
        obs_dict: &Bound<'py, PyDict>,
        action_masks: &Bound<'py, PyAny>,
        rewards_out: &Bound<'py, PyAny>,
        dones_out: &Bound<'py, PyAny>,
        buffer_size: usize,
        menu_len: usize,
        substeps_out: Option<&Bound<'py, PyAny>>,
    ) -> PyResult<PyRolloutBinding> {
        let v = self.vec()?;
        let n_envs = v.len();
        let e0 = v.env(0);
        if e0.cfg.obs_version != ObsVersion::V3
            || !e0.cfg.shop_actions
            || !e0.cfg.discard_menu
            || e0.cfg.hand_cap != 8
        {
            return Err(PyValueError::new_err(
                "bind_rollout_buffer requires obs_version='v3', shop_actions=True, discard_menu=True, hand_cap=8",
            ));
        }
        let actions = e0.cfg.actions;
        let has_jm = e0.cfg.joker_moves;
        let has_ts = e0.cfg.tarot_steps;
        let has_hm = e0.cfg.hand_moves;
        if menu_len == 0 || menu_len > actions {
            return Err(PyValueError::new_err(format!("bind_rollout_buffer: invalid menu_len {menu_len}")));
        }
        drop(e0);
        if buffer_size == 0 {
            return Err(PyValueError::new_err("bind_rollout_buffer: buffer_size must be > 0"));
        }

        let mut held = Vec::with_capacity(26);
        let mut ranges: Vec<(usize, usize)> = Vec::with_capacity(26);
        let global = validate_f32_slab(obs_dict, "global", buffer_size, n_envs, D_GLOBAL, &mut held, &mut ranges)?;
        let hand_card = validate_f32_slab(obs_dict, "hand_card", buffer_size, n_envs, 8 * 15, &mut held, &mut ranges)?;
        let joker = validate_f32_slab(obs_dict, "joker", buffer_size, n_envs, 8 * 15, &mut held, &mut ranges)?;
        let consumable = validate_f32_slab(obs_dict, "consumable", buffer_size, n_envs, 4 * 7, &mut held, &mut ranges)?;
        let shop_item = validate_f32_slab(obs_dict, "shop_item", buffer_size, n_envs, 10 * 9, &mut held, &mut ranges)?;
        let pack_card = validate_f32_slab(obs_dict, "pack_card", buffer_size, n_envs, 5 * 15, &mut held, &mut ranges)?;
        let entity_counts = validate_f32_slab(obs_dict, "entity_counts", buffer_size, n_envs, 5, &mut held, &mut ranges)?;
        let hand_summary = validate_f32_slab(obs_dict, "hand_summary", buffer_size, n_envs, N_HONEST, &mut held, &mut ranges)?;
        let menu = validate_f32_slab(obs_dict, "menu", buffer_size, n_envs, menu_len, &mut held, &mut ranges)?;
        let menu_high = validate_f32_slab(obs_dict, "menu_high", buffer_size, n_envs, menu_len, &mut held, &mut ranges)?;
        let menu_hidden = validate_f32_slab(obs_dict, "menu_hidden", buffer_size, n_envs, menu_len, &mut held, &mut ranges)?;
        let menu_discard = validate_f32_slab(obs_dict, "menu_discard", buffer_size, n_envs, menu_len, &mut held, &mut ranges)?;
        let menu_discard_ratio = validate_f32_slab(obs_dict, "menu_discard_ratio", buffer_size, n_envs, menu_len, &mut held, &mut ranges)?;
        let shop_base = validate_f32_slab(
            obs_dict, "shop_base", buffer_size, n_envs, SHOP_BASE_ROWS_V3 * SHOP_BASE_WIDTH_V3, &mut held, &mut ranges,
        )?;
        let shop_cards = validate_f32_slab(
            obs_dict, "shop_cards", buffer_size, n_envs, SHOP_CARD_ROWS_V3 * 15, &mut held, &mut ranges,
        )?;
        let shop_refs = validate_u8_slab(
            obs_dict, "shop_refs", buffer_size, n_envs, actions * SHOP_REF_WIDTH_V3, &mut held, &mut ranges,
        )?;
        let v3 = validate_f32_slab(obs_dict, "v3", buffer_size, n_envs, D_V3, &mut held, &mut ranges)?;
        let (pending, move_jokers, move_refs) = if has_jm {
            (
                Some(validate_f32_slab(obs_dict, "pending", buffer_size, n_envs, PENDING_DIM, &mut held, &mut ranges)?),
                Some(validate_f32_slab(obs_dict, "move_jokers", buffer_size, n_envs, MOVE_JOKER_ROWS * 15, &mut held, &mut ranges)?),
                Some(validate_f32_slab(obs_dict, "move_refs", buffer_size, n_envs, MOVE_REF_ROWS * MOVE_REF_WIDTH, &mut held, &mut ranges)?),
            )
        } else {
            (None, None, None)
        };
        let tarot_pending = if has_ts {
            Some(validate_f32_slab(obs_dict, "tarot_pending", buffer_size, n_envs, TAROT_PENDING_DIM, &mut held, &mut ranges)?)
        } else {
            None
        };
        let (hand_pending, hmove_refs) = if has_hm {
            (
                Some(validate_f32_slab(obs_dict, "hand_pending", buffer_size, n_envs, HAND_PENDING_DIM, &mut held, &mut ranges)?),
                Some(validate_f32_slab(obs_dict, "hmove_refs", buffer_size, n_envs, HMOVE_REF_ROWS * HMOVE_REF_WIDTH, &mut held, &mut ranges)?),
            )
        } else {
            (None, None)
        };

        let mk_addr = validate_bool_or_u8_buf(action_masks, "action_masks", buffer_size * n_envs * actions, &mut held, &mut ranges)?;
        let mk_slab = SlabPtr { addr: mk_addr, row_bytes: actions };

        let rew_buf: PyBuffer<f32> = PyBuffer::get(rewards_out)?;
        if rew_buf.readonly() || !rew_buf.is_c_contiguous() || rew_buf.len_bytes() != n_envs * 4 {
            return Err(PyValueError::new_err("bind_rollout_buffer: invalid rewards_out buffer"));
        }
        let rewards_addr = rew_buf.buf_ptr() as usize;
        ranges.push((rewards_addr, rewards_addr.saturating_add(n_envs * 4)));
        held.push(HeldBuffer::F32(rew_buf));

        let dones_addr = validate_bool_or_u8_buf(dones_out, "dones_out", n_envs, &mut held, &mut ranges)?;
        let substeps_addr = match substeps_out {
            Some(obj) => validate_bool_or_u8_buf(obj, "substeps_out", n_envs, &mut held, &mut ranges)?,
            None => 0,
        };

        // Reject any overlapping destination storage across all bound slabs.
        ranges.sort_unstable_by_key(|&(start, _)| start);
        for w in ranges.windows(2) {
            if w[0].1 > w[1].0 {
                return Err(PyValueError::new_err("bind_rollout_buffer: overlapping destination buffers"));
            }
        }

        let full_menu = menu_len.min(usize::from(u16::MAX)) as u16;
        let shop_slot_dirty = (0..buffer_size * n_envs).map(|_| AtomicU8::new(3)).collect();
        let menu_slot_dirty = (0..buffer_size * n_envs).map(|_| AtomicU16::new(full_menu)).collect();
        let discard_slot_dirty = (0..buffer_size * n_envs).map(|_| AtomicU16::new(full_menu)).collect();
        Ok(PyRolloutBinding {
            _held_buffers: held,
            inner: Arc::new(BindingInner {
                buffer_size,
                n_envs,
                actions,
                menu_len,
                slabs: V3Slabs {
                    global,
                    hand_card,
                    joker,
                    consumable,
                    shop_item,
                    pack_card,
                    entity_counts,
                    hand_summary,
                    menu,
                    menu_high,
                    menu_hidden,
                    menu_discard,
                    menu_discard_ratio,
                    shop_base,
                    shop_cards,
                    shop_refs,
                    v3,
                    pending,
                    move_jokers,
                    move_refs,
                    tarot_pending,
                    hand_pending,
                    hmove_refs,
                    action_masks: mk_slab,
                    rewards_addr,
                    dones_addr,
                    substeps_addr,
                },
                shop_slot_dirty,
                menu_slot_dirty,
                discard_slot_dirty,
                writer_active: AtomicBool::new(false),
            }),
        })
    }

    /// Return pre-step metadata captured for the attempted env range on the most recent failed compact step.
    fn last_step_pre<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let out = PyDict::new(py);
        for entry in &self.last_step_pre {
            let row = PyDict::new(py);
            row.set_item("action", entry.action)?;
            row.set_item("episode_count", entry.episode_count)?;
            row.set_item("step_count", entry.step_count)?;
            row.set_item("game_seed", &entry.game_seed)?;
            row.set_item("phase", entry.phase)?;
            row.set_item("wrapper_state", &entry.wrapper_state)?;
            out.set_item(entry.env_idx, row)?;
        }
        Ok(out)
    }

    /// Return all envs' current full-width `last_obs()` as a stacked dict of fresh bytearrays (used on fallback).
    fn current_obs<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let v = self.vec()?;
        let n = v.len();
        let guards: Vec<_> = (0..n).map(|i| v.env(i)).collect();
        let rows: Vec<&Obs> = guards.iter().map(|g| g.last_obs()).collect();
        stacked_obs(py, &rows)
    }

    /// Copy every env's current `last_obs()` and `action_masks()` directly into `binding` row `pos`.
    /// Returns `(menu_tail_zero, shop_refs_exact)`.
    fn copy_current_into(&self, py: Python<'_>, binding: &PyRolloutBinding, pos: usize) -> PyResult<(bool, bool)> {
        let v = self.vec()?;
        let n = v.len();
        let bi = &binding.inner;
        if n != bi.n_envs {
            return Err(PyValueError::new_err("copy_current_into: binding n_envs mismatch"));
        }
        if pos >= bi.buffer_size {
            return Err(PyIndexError::new_err("copy_current_into: pos out of range"));
        }
        let _write_guard = BindingWriteGuard::acquire(bi)?;
        let (tail_zero, refs_exact) = py.detach(|| -> Result<(bool, bool), ObsError> {
            let mut all_tail_zero = true;
            let mut all_refs_exact = true;
            for i in 0..n {
                let env = v.env(i);
                let (tz, re) = unsafe { write_env_into_binding(&env, bi, pos, i)? };
                all_tail_zero &= tz;
                all_refs_exact &= re;
            }
            Ok((all_tail_zero, all_refs_exact))
        }).map_err(err)?;
        Ok((tail_zero, refs_exact))
    }

    /// Zero-copy parallel vector step writing next-step compact obs + uint8 `shop_refs` + `action_masks`
    /// directly into `binding` at row `dst_pos` (or returning full-width `last_obs` when `dst_pos` is `None`).
    ///
    /// Writes `rewards` (`f32`) and `dones` (`u8`) directly into `binding`'s `rewards_out`/`dones_out`.
    /// Returns `(menu_tail_zero, shop_refs_exact, done_events, full_obs_opt)` where `done_events` only holds
    /// entries for envs that terminated, truncated, or hit `not_ported`:
    /// `(env_idx, terminated, truncated, info_dict, term_obs_dict_or_None, new_game_seed, new_episode_count)`.
    #[pyo3(signature = (actions, binding, dst_pos=None))]
    #[allow(clippy::type_complexity)]
    fn step_compact_into<'py>(
        &mut self,
        py: Python<'py>,
        actions: Vec<usize>,
        binding: &PyRolloutBinding,
        dst_pos: Option<usize>,
    ) -> PyResult<(bool, bool, Bound<'py, PyList>, Option<Bound<'py, PyDict>>)> {
        let v = self.vec_mut()?;
        let n = v.len();
        let bi = &binding.inner;
        if actions.len() != n {
            return Err(PyValueError::new_err("one action per env"));
        }
        if n != bi.n_envs {
            return Err(PyValueError::new_err("step_compact_into: binding n_envs mismatch"));
        }
        if bi.actions == 0 {
            return Err(PyValueError::new_err("step_compact_into: invalid binding actions"));
        }
        if let Some(pos) = dst_pos
            && pos >= bi.buffer_size
        {
            return Err(PyIndexError::new_err("step_compact_into: dst_pos out of range"));
        }
        let _write_guard = BindingWriteGuard::acquire(bi)?;

        let all_tail_zero = AtomicBool::new(true);
        let all_refs_exact = AtomicBool::new(true);

        let pairs = py.detach(|| {
            v.map(&|i, env| -> (PreStepMeta, Result<Option<Box<FastDoneEvent>>, ObsError>) {
                step_one_compact_into(env, i, actions[i], bi, dst_pos, &all_tail_zero, &all_refs_exact)
            })
        });
        let mut metas = Vec::with_capacity(n);
        let mut step_results = Vec::with_capacity(n);
        let mut had_err = false;
        for (m, r) in pairs {
            if r.is_err() {
                had_err = true;
            }
            metas.push(m);
            step_results.push(r);
        }
        if had_err {
            self.last_step_pre = snapshot_last_step_pre(self.inner.as_ref().unwrap(), &metas);
        } else {
            self.last_step_pre.clear();
        }
        let events_raw = first_err(step_results)?;
        let py_events = events_to_py_list(py, events_raw)?;

        let full_obs_opt = if dst_pos.is_none() {
            let v = self.inner.as_ref().unwrap();
            let guards: Vec<_> = (0..n).map(|i| v.env(i)).collect();
            let rows: Vec<&Obs> = guards.iter().map(|g| g.last_obs()).collect();
            let d = stacked_obs(py, &rows)?;
            drop(guards);
            Some(d)
        } else {
            None
        };

        Ok((
            all_tail_zero.load(Ordering::Relaxed),
            all_refs_exact.load(Ordering::Relaxed),
            py_events,
            full_obs_opt,
        ))
    }

    /// Launch an asynchronous half-batch step over envs `[env_start, env_end)` on the existing Rust worker
    /// threads, writing compact obs/masks into `binding` row `dst_pos` (if `Some`) and `rewards`/`dones`
    /// into slots `[env_start, env_end)`. Returns immediately so the main thread can run AMX inference on
    /// the disjoint half; call `finish_step_compact_range()` before touching the env or reading the outputs.
    #[pyo3(signature = (actions, binding, dst_pos, env_start, env_end))]
    fn start_step_compact_range(
        &mut self,
        py: Python<'_>,
        actions: Vec<usize>,
        binding: Py<PyRolloutBinding>,
        dst_pos: Option<usize>,
        env_start: usize,
        env_end: usize,
    ) -> PyResult<()> {
        let v = self.vec_mut()?;
        let n = v.len();
        if env_start >= env_end || env_end > n {
            return Err(PyValueError::new_err("start_step_compact_range: invalid [env_start, env_end) range"));
        }
        let count = env_end - env_start;
        if actions.len() != count {
            return Err(PyValueError::new_err("start_step_compact_range: actions.len() != env_end - env_start"));
        }
        let (bi, write_guard) = {
            let b_ref = binding.borrow(py);
            if n != b_ref.inner.n_envs {
                return Err(PyValueError::new_err("start_step_compact_range: binding n_envs mismatch"));
            }
            if b_ref.inner.actions == 0 {
                return Err(PyValueError::new_err("start_step_compact_range: invalid binding actions"));
            }
            if let Some(pos) = dst_pos
                && pos >= b_ref.inner.buffer_size
            {
                return Err(PyIndexError::new_err("start_step_compact_range: dst_pos out of range"));
            }
            let wg = BindingWriteGuard::acquire(&b_ref.inner)?;
            (Arc::clone(&b_ref.inner), wg)
        };

        let state = Arc::new(PendingRangeState {
            results: (0..count).map(|_| Mutex::new(None)).collect(),
            all_tail_zero: AtomicBool::new(true),
            all_refs_exact: AtomicBool::new(true),
        });
        let envs = v.envs_arc();
        let next = Arc::new(AtomicUsize::new(0));
        let st_bg = Arc::clone(&state);

        v.start_bg(Box::new(move |_k| {
            loop {
                let local_i = next.fetch_add(1, Ordering::Relaxed);
                if local_i >= count {
                    break;
                }
                let env_i = env_start + local_i;
                let mut env = envs[env_i].lock().unwrap_or_else(PoisonError::into_inner);
                let pair = step_one_compact_into(
                    &mut env,
                    env_i,
                    actions[local_i],
                    &bi,
                    dst_pos,
                    &st_bg.all_tail_zero,
                    &st_bg.all_refs_exact,
                );
                *st_bg.results[local_i].lock().unwrap_or_else(PoisonError::into_inner) = Some(pair);
            }
        }));
        self.pending = Some(PendingRangeStep {
            _write_guard: write_guard,
            _binding_keepalive: binding,
            state,
        });
        Ok(())
    }

    /// Synchronize and collect the result of the active `start_step_compact_range()` call.
    /// The calling thread helps drain any remaining envs in the range before waiting for workers.
    /// Returns `(menu_tail_zero, shop_refs_exact, done_events)`.
    #[allow(clippy::type_complexity)]
    fn finish_step_compact_range<'py>(&mut self, py: Python<'py>) -> PyResult<(bool, bool, Bound<'py, PyList>)> {
        let Some(pending) = self.pending.take() else {
            return Err(PyRuntimeError::new_err("finish_step_compact_range: no async step in flight"));
        };
        let Some(v) = self.inner.as_mut() else {
            return Err(PyRuntimeError::new_err("NativeVecEnv is closed"));
        };
        py.detach(|| {
            v.finish_bg();
        });
        let state = pending.state;
        // Release writer lock and binding keepalive only AFTER finish_bg() guarantees zero active workers.
        drop(pending._write_guard);
        drop(pending._binding_keepalive);

        let mut metas = Vec::with_capacity(state.results.len());
        let mut step_results = Vec::with_capacity(state.results.len());
        let mut had_err = false;
        for m in &state.results {
            let (meta, res) = m
                .lock()
                .unwrap_or_else(PoisonError::into_inner)
                .take()
                .expect("every env in range was visited");
            if res.is_err() {
                had_err = true;
            }
            metas.push(meta);
            step_results.push(res);
        }
        if had_err {
            self.last_step_pre = snapshot_last_step_pre(self.inner.as_ref().unwrap(), &metas);
        } else {
            self.last_step_pre.clear();
        }
        let events_raw = first_err(step_results)?;
        let py_events = events_to_py_list(py, events_raw)?;
        Ok((
            state.all_tail_zero.load(Ordering::Relaxed),
            state.all_refs_exact.load(Ordering::Relaxed),
            py_events,
        ))
    }

    /// Drop the envs and stop the pool's threads. Arrays returned earlier stay valid (they are Python-owned).
    fn close(&mut self) {
        if let Some(v) = &mut self.inner
            && v.has_bg()
        {
            v.finish_bg();
        }
        self.pending = None;
        self.inner = None;
    }

    // ---- env i alone, as `balatro_native.NativeEnv`'s methods (for `env_method`, `get_attr` and tests)

    #[pyo3(signature = (i, seed=None))]
    fn reset_one<'py>(&mut self, py: Python<'py>, i: usize, seed: Option<u128>) -> PyResult<(Bound<'py, PyDict>, Bound<'py, PyDict>)> {
        let i = self.index(i)?;
        let mut guard = self.vec()?.env(i);
        let (o, info) = guard.reset_ref(seed).map_err(err)?;
        Ok((obs_dict(py, o)?, info_dict(py, &info)?))
    }

    #[allow(clippy::type_complexity)]
    fn step_one<'py>(
        &mut self,
        py: Python<'py>,
        i: usize,
        a: usize,
    ) -> PyResult<(Bound<'py, PyDict>, f64, bool, bool, Bound<'py, PyDict>)> {
        let i = self.index(i)?;
        let mut guard = self.vec()?.env(i);
        let (o, s) = guard.step_ref(a).map_err(err)?;
        Ok((obs_dict(py, o)?, s.reward, s.terminated, s.truncated, info_dict(py, &s.info)?))
    }

    /// shop26 Stage C: env i alone, one scripted SwapJokersLeft at index `a` moving the joker `sort_id`
    /// (`NativeEnv::step_scripted`: no step cost, no agent step, the cap raised by one; fails closed). No autoreset.
    #[allow(clippy::type_complexity)]
    fn step_one_scripted<'py>(
        &mut self,
        py: Python<'py>,
        i: usize,
        a: usize,
        sort_id: u32,
    ) -> PyResult<(Bound<'py, PyDict>, f64, bool, bool, Bound<'py, PyDict>)> {
        let i = self.index(i)?;
        let s = self.vec()?.env(i).step_scripted(a, sort_id).map_err(err)?;
        Ok((obs_dict(py, &s.obs)?, s.reward, s.terminated, s.truncated, info_dict(py, &s.info)?))
    }

    /// shop26 Stage C: env i's current step cap (`BalatroEnvironment._max_steps`; scripted steps raise it).
    fn max_steps(&self, i: usize) -> PyResult<u64> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).base.max_steps)
    }

    /// Tests only, not a training path: `NativeEnv::inject_snapshot` on env i (G9 injection; same phase required).
    fn inject_snapshot_one<'py>(&mut self, py: Python<'py>, i: usize, snapshot_text: &str) -> PyResult<Bound<'py, PyDict>> {
        let i = self.index(i)?;
        let o = self.vec()?.env(i).inject_snapshot(snapshot_text).map_err(err)?;
        obs_dict(py, &o)
    }

    /// shop08: the action type of every table entry of env i, one byte each (a fresh bytearray; the shop swap layer's
    /// invariant check reads it every decision, `table_tuples_one` only when it needs entities).
    fn table_types_one<'py>(&self, py: Python<'py>, i: usize) -> PyResult<Bound<'py, PyByteArray>> {
        let i = self.index(i)?;
        let types: Vec<u8> = self.vec()?.env(i).table_tuples().iter().map(|e| e.action_type).collect();
        Ok(PyByteArray::new(py, &types))
    }

    fn action_masks_one<'py>(&self, py: Python<'py>, i: usize) -> PyResult<Bound<'py, PyByteArray>> {
        let i = self.index(i)?;
        Ok(bool_bytes(py, &self.vec()?.env(i).action_masks().map_err(err)?))
    }

    fn table_tuples_one<'py>(&self, py: Python<'py>, i: usize) -> PyResult<Bound<'py, PyList>> {
        let i = self.index(i)?;
        table_list(py, self.vec()?.env(i).table_tuples())
    }

    fn wrapper_state_json(&self, i: usize) -> PyResult<String> {
        let i = self.index(i)?;
        let e = self.vec()?.env(i);
        Ok(crate::state::state_json(&e.base, &e.ws))
    }

    fn snapshot(&self, i: usize) -> PyResult<String> {
        let i = self.index(i)?;
        Ok(crate::engine::snapshot_text(self.vec()?.env(i).base.game().map_err(err)?))
    }

    fn state_hash(&self, i: usize) -> PyResult<String> {
        let i = self.index(i)?;
        Ok(crate::engine::state_hash(self.vec()?.env(i).base.game().map_err(err)?))
    }

    fn phase(&self, i: usize) -> PyResult<&'static str> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).base.phase().map_err(err)?.name())
    }

    fn game_seed(&self, i: usize) -> PyResult<String> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).base.game_seed.clone())
    }

    fn episode_count(&self, i: usize) -> PyResult<u64> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).base.episode_count)
    }

    /// v3 build plan 2.7 (exact resume): env i's next unseeded reset (its own or the autoreset) plays
    /// `f"{seed_prefix}_{n}"`.
    fn set_episode_count(&mut self, i: usize, n: u64) -> PyResult<()> {
        let i = self.index(i)?;
        self.vec()?.env(i).base.episode_count = n;
        Ok(())
    }

    fn step_count(&self, i: usize) -> PyResult<u64> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).base.step_count)
    }

    fn actions(&self, i: usize) -> PyResult<usize> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).cfg.actions)
    }

    /// shop09: env i's `obs_version` ("v1", "v2" or "v3").
    fn obs_version(&self, i: usize) -> PyResult<&'static str> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).cfg.obs_version.name())
    }

    /// v3 build plan 2.5: env i's reward mode ("legacy" or "v3").
    fn reward_mode(&self, i: usize) -> PyResult<&'static str> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).cfg.reward_mode.name())
    }

    /// v3 build plan 2.4: env i's per-visit action cap (None: no cap).
    fn shop_visit_cap(&self, i: usize) -> PyResult<Option<u32>> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).cfg.shop_visit_cap)
    }

    /// v3.1: env i's hand rows kept (8 or 32).
    fn hand_cap(&self, i: usize) -> PyResult<usize> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).cfg.hand_cap)
    }

    /// v3.1 `hand_cap=32`: env i's `hand/ref_overflow` count this episode.
    fn hand_ref_overflow(&self, i: usize) -> PyResult<i64> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).hand_ref_overflow)
    }

    /// `--joker-moves`: whether env i has network-learned joker moves enabled.
    fn joker_moves(&self, i: usize) -> PyResult<bool> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).cfg.joker_moves)
    }

    /// `--joker-moves`: env i's `move/ref_overflow` count this episode.
    fn move_ref_overflow(&self, i: usize) -> PyResult<i64> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).move_ref_overflow)
    }

    /// `--tarot-steps`: whether env i has two-step Tarot/Spectral targeting enabled.
    fn tarot_steps(&self, i: usize) -> PyResult<bool> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).cfg.tarot_steps)
    }

    /// `--hand-moves`: whether env i has network-learned hand card moves enabled.
    fn hand_moves(&self, i: usize) -> PyResult<bool> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).cfg.hand_moves)
    }

    /// `--hand-moves`: env i's `hand_move/ref_overflow` count this episode.
    fn hand_move_ref_overflow(&self, i: usize) -> PyResult<i64> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).hand_move_ref_overflow)
    }

    /// v3 build plan 2.7: env i's configured step cap (`max_steps` as built; `max_steps(i)` is the live cap, which
    /// scripted steps raise until the next reset).
    fn configured_max_steps(&self, i: usize) -> PyResult<u64> {
        let i = self.index(i)?;
        Ok(self.vec()?.env(i).cfg.max_steps)
    }

    fn np_rng_state(&self, i: usize) -> PyResult<RngTuple> {
        let i = self.index(i)?;
        Ok(rng_tuple(self.vec()?.env(i).base.np_rng.state()))
    }

    fn set_np_rng_state(&mut self, i: usize, t: RngTuple) -> PyResult<()> {
        let i = self.index(i)?;
        self.vec()?.env(i).base.np_rng.set_state(rng_from_tuple(t));
        Ok(())
    }
}
