//! W2 (round-2 fix of Sol build review r1, finding 6): test entry points for the unbounded Python-int path.
//!
//! `tests/test_native_W2.py` calls these with the same Python ints and the same game snapshot it hands the Python
//! functions (`int`, `/`, `float`, `honest_view.compute_honest_features`/`compute_honest_menus`,
//! `discard_menu.compute_discard_menu`, `HandSummaryWrapper._record_check`, `ObsCompat._rebuild`), so results,
//! exception types and messages are compared in one interpreter. Diagnostics only; no env state is touched.

use pyo3::prelude::*;
use pyo3::types::PyDict;

use crate::discard::{DiscardsLeftMemo, compute_discard_menu_with};
use crate::engine;
use crate::honest::hand_summary;
use crate::menus::compute_honest_menus;
use crate::obscompat::{ObsCompat, PendingCheck, ScoreCheck, record_check};
use crate::py::{err, info_dict, num_err, py_int_obj};
use crate::pyint::PyInt;
use crate::types::{BoundEntry, Bounds, D_GLOBAL, Info, N_HONEST, TableEntry};

/// A Python int (any size) as a [`PyInt`], through `str()`.
fn to_pyint(o: &Bound<'_, PyAny>) -> PyResult<PyInt> {
    if !o.is_instance_of::<pyo3::types::PyInt>() {
        return Err(pyo3::exceptions::PyTypeError::new_err("an int is required"));
    }
    let s = o.str()?;
    s.to_str()?.parse::<PyInt>().map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))
}

type EntryIn<'py> = (Vec<u32>, Bound<'py, PyAny>, Bound<'py, PyAny>, String);

fn bounds_of(need: &Bound<'_, PyAny>, entries: &[EntryIn<'_>]) -> PyResult<Bounds> {
    let mut out = Vec::with_capacity(entries.len());
    for (combo, lo, hi, t) in entries {
        out.push(BoundEntry { combo: combo.clone(), low: to_pyint(lo)?, high: to_pyint(hi)?, low_type: t.clone() });
    }
    Ok(Bounds { need: to_pyint(need)?, entries: out })
}

fn table_of(table: Vec<(u8, Option<Vec<u32>>)>) -> Vec<TableEntry> {
    table.into_iter().map(|(t, cards)| TableEntry::new(t, None, cards)).collect()
}

/// `int(x)`.
#[pyfunction]
pub fn _w2_int(py: Python<'_>, x: f64) -> PyResult<Bound<'_, PyAny>> {
    let v = PyInt::from_f64(x).map_err(|e| num_err(&e))?;
    py_int_obj(py, &v)
}

/// `a / b` for ints.
#[pyfunction]
pub fn _w2_truediv(a: &Bound<'_, PyAny>, b: &Bound<'_, PyAny>) -> PyResult<f64> {
    to_pyint(a)?.truediv(&to_pyint(b)?).map_err(|e| num_err(&e))
}

/// `float(a)` for an int.
#[pyfunction]
pub fn _w2_to_float(a: &Bound<'_, PyAny>) -> PyResult<f64> {
    to_pyint(a)?.to_f64().map_err(|e| num_err(&e))
}

/// `(compute_honest_features(game, phase, bounds), *compute_honest_menus(table, bounds, hand, size))` on the game
/// of `snap`, with constructed bounds `(need, [(combo, low, high, type)])`.
#[pyfunction]
#[allow(clippy::type_complexity)]
pub fn _w2_honest(
    snap: &str,
    need: &Bound<'_, PyAny>,
    entries: Vec<EntryIn<'_>>,
    table: Vec<(u8, Option<Vec<u32>>)>,
    size: usize,
) -> PyResult<(Vec<f32>, Vec<f32>, Vec<f32>, Vec<f32>)> {
    let game = engine::from_snapshot_text(snap).map_err(err)?;
    let bounds = bounds_of(need, &entries)?;
    let table = table_of(table);
    let mut hs = [0f32; N_HONEST];
    hand_summary(&game, game.gs.phase, Some(&bounds), &mut hs).map_err(err)?;
    let (mut lo, mut hi, mut hid) = (vec![0f32; size], vec![0f32; size], vec![0f32; size]);
    compute_honest_menus(&table, Some(&bounds), &game, &mut lo, &mut hi, &mut hid).map_err(err)?;
    Ok((hs.to_vec(), lo, hi, hid))
}

/// `compute_discard_menu(game, phase, bounds, table, size, draws, memo=memo)` with `best_low` answered from
/// `scores` in call order (Python's test patches `discard_menu.best_low` the same way). Returns `(p, ratio, crc32
/// seed or None, scores used)`.
#[pyfunction]
#[allow(clippy::too_many_arguments, clippy::type_complexity)]
pub fn _w2_discard(
    snap: &str,
    need: &Bound<'_, PyAny>,
    entries: Vec<EntryIn<'_>>,
    table: Vec<(u8, Option<Vec<u32>>)>,
    size: usize,
    draws: usize,
    memo: Option<Bound<'_, PyAny>>,
    scores: Vec<Bound<'_, PyAny>>,
) -> PyResult<(Vec<f32>, Vec<f32>, Option<u32>, usize)> {
    let game = engine::from_snapshot_text(snap).map_err(err)?;
    let bounds = bounds_of(need, &entries)?;
    let table = table_of(table);
    let memo = DiscardsLeftMemo { value: memo.as_ref().map(to_pyint).transpose()? };
    let scores: Vec<PyInt> = scores.iter().map(to_pyint).collect::<PyResult<_>>()?;
    let mut used = 0usize;
    let mut next = |_: &jackdaw_core::game::Game, _: &[u32]| {
        let s = scores.get(used).cloned().ok_or_else(|| crate::types::ObsError::State("scores exhausted".into()));
        used += 1;
        s
    };
    let (mut p, mut r) = (vec![0f32; size], vec![0f32; size]);
    let (_, seed) =
        compute_discard_menu_with(&game, game.gs.phase, Some(&bounds), &table, draws, &memo, &mut p, &mut r, &mut next)
            .map_err(err)?;
    Ok((p, r, seed, used))
}

/// `_record_check(((low, high), reasons), info)` on the game of `snap` (its `sim.last_score`), from fresh counters:
/// the info dict it writes.
#[pyfunction]
pub fn _w2_record_check<'py>(
    py: Python<'py>,
    snap: &str,
    low: &Bound<'py, PyAny>,
    high: &Bound<'py, PyAny>,
    reasons: Vec<String>,
) -> PyResult<Bound<'py, PyDict>> {
    let game = engine::from_snapshot_text(snap).map_err(err)?;
    let pending = PendingCheck { predicted: (to_pyint(low)?, to_pyint(high)?), reasons };
    let mut sc = ScoreCheck::default();
    let mut info: Info = Vec::new();
    record_check(&pending, &game, &mut sc, &mut info).map_err(err)?;
    info_dict(py, &info)
}

/// `ObsCompat._rebuild(v, phase, game)` with `_rec = _Record(blind_chips=, chips=, hands_left=, discards_left=)`
/// (the other fields at their defaults) and `_post_round = False`: the rebuilt `v`.
#[pyfunction]
pub fn _w2_obscompat_rebuild(
    snap: &str,
    glob: Vec<f32>,
    blind_chips: f64,
    chips: f64,
    hands_left: &Bound<'_, PyAny>,
    discards_left: &Bound<'_, PyAny>,
) -> PyResult<Vec<f32>> {
    let game = engine::from_snapshot_text(snap).map_err(err)?;
    let mut v: [f32; D_GLOBAL] =
        glob.try_into().map_err(|_| pyo3::exceptions::PyValueError::new_err("glob must have 235 values"))?;
    let mut oc = ObsCompat::default();
    oc.rec.blind_chips = blind_chips;
    oc.rec.chips = chips;
    oc.rec.hands_left = to_pyint(hands_left)?;
    oc.rec.discards_left = to_pyint(discards_left)?;
    oc.post_round = false;
    oc.rebuild(&mut v, game.gs.phase, &game).map_err(err)?;
    Ok(v.to_vec())
}

/// Unit 6 joker-order check (tests and the cost timing; `adapter_design.md` section 2): the game of `snap` with the
/// setup ops of `ops` (a JSON list) applied in order by `Game::apply_setup_op`, as snapshot text. Ops are jackdaw's
/// parity-spec ops: `{"op": "add", "key": "j_joker", "edition": "foil"}` (through `Game::debug_add`; edition one of
/// foil, holo, polychrome, negative), `{"op": "set", "dollars": 10}`, `{"op": "action", "action": [...]}`,
/// `{"op": "force_boss", "key": "bl_hook"}`. The text goes into a live env through `NativeEnv.inject_snapshot`.
#[pyfunction]
pub fn _jo_board(snap: &str, ops: &str) -> PyResult<String> {
    let mut g = engine::from_snapshot_text(snap).map_err(err)?;
    let ops: serde_json::Value =
        serde_json::from_str(ops).map_err(|e| pyo3::exceptions::PyValueError::new_err(format!("ops: bad JSON: {e}")))?;
    let list = ops.as_array().ok_or_else(|| pyo3::exceptions::PyValueError::new_err("ops must be a JSON list"))?;
    for (i, op) in list.iter().enumerate() {
        g.apply_setup_op(op).map_err(|e| pyo3::exceptions::PyValueError::new_err(format!("op {i} {op}: {e}")))?;
    }
    Ok(engine::snapshot_text(&g))
}
