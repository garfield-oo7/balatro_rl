"""Stage 2 step 11: T for the four hand-feature stacks (legacy features, legacy scored menu, honest menu = run07's env,
discard menu = run10's env with 640 actions), fixed action tapes recorded on 42404f6 and replayed on Rust.

Data (42404f6 side, py-42404f6): `notes/decisions/rust_port/stage2/build/t11/t11_py.py OUTDIR 760001 760030`, in
JRU_T2_TAPES (default /tmp/jru/stage2_1113/t11). The replay is `t11/t11_rs.py` (module docstring: what is compared per
step and how a Stage 2 key difference is classified); the events are labelled by `t11/label_t2.py` (Stage 1's labeller
plus four Stage 2 rules) and must equal the hand-checked `t11/allowlist_t2.json` both ways.

Controls: a changed menu value, a changed discard-menu value and a changed face-down fraction on a gated step must be
unexplained; two deck cards swapped in a 42404f6 state must show as a deck-order difference.
"""
from __future__ import annotations

import functools
import glob
import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
T11 = ROOT / "notes" / "decisions" / "rust_port" / "stage2" / "build" / "t11"
sys.path.insert(0, str(T11))
sys.path.insert(0, str(ROOT / "tests"))

import t11_rs as R  # noqa: E402
import label_t2 as L  # noqa: E402

TAPES = os.environ.get("JRU_T2_TAPES", "/tmp/jru/stage2_1113/t11")
FILES = sorted(glob.glob(os.path.join(TAPES, "t2_*.jsonl.gz")))
HINT = ("make the tapes with `py-42404f6/bin/python -I notes/decisions/rust_port/stage2/build/t11/t11_py.py "
        f"{TAPES} 760001 760030` and point JRU_T2_TAPES at them")
needs_tapes = pytest.mark.skipif(not FILES, reason=f"no step 11 tapes in {TAPES}: {HINT}")


@functools.lru_cache(maxsize=None)
def results() -> tuple:
    R.rs.set_rng_mode("copy")
    return tuple(R.replay(p) for p in FILES)


def labelled(res) -> list[dict]:
    LE = L.LE
    rows = []
    for r in res:
        walk = LE.walk_of(TAPES, r["tape"]) if r["events"] else {}
        todo_before = None
        for ev in r["events"]:
            ctx = LE.context(walk.get(ev["t"] - 1))
            ctx["played"] = LE.played_hand(walk.get(ev["t"] - 1), walk.get(ev["t"]))
            ctx["todo_before"] = todo_before
            for k, v in ev["paths"].items():
                if k.endswith("to_do_poker_hand") and v:
                    todo_before = v[0].split(" != ")[-1].strip('"')
            rows.append({"tape": r["tape"], "t": ev["t"], "kind": ev["kind"], "sig": ev["sig"],
                         "label": L.fix(LE.label(ev, ctx, False), ev, ctx)})
    return rows


@needs_tapes
def test_t2_tapes_replay_gated_classified_and_deck_order_equal():
    res = results()
    agg = R.aggregate(list(res))
    assert agg["tapes"] == 120, agg["tapes"]
    assert agg["not_ported"] == 0
    assert not agg["mismatch"], agg["examples"]
    assert agg["obs_steps_differ"] == 0, agg["obs_cols"]
    assert not [d for d in agg["first_table_diffs"] if d["gated"]], agg["first_table_diffs"]
    assert agg["key_unexplained"] == [], agg["key_unexplained"][:5]
    # Stage 2 decision 18: the face-down fraction is counted in every phase, so the class that held 760014 is gone
    assert not [k for k, n in agg["key_classified"].items() if k.endswith("|K2_facedown_outside_hand_play") and n], \
        agg["key_classified"]
    assert agg["deck"]["gated_fronts_equal"] == agg["deck"]["gated_steps"] == agg["gated_steps"]
    assert agg["hand_play_gated"] >= 1000, agg["hand_play_gated"]
    # every Stage 2 key was compared on many gated steps
    for k in R.S2_KEYS:
        assert agg["key_equal"].get(k, 0) >= 500, (k, agg["key_equal"])


@needs_tapes
def test_t2_events_are_labelled_and_equal_the_allowlist():
    rows = labelled(results())
    assert not [x for x in rows if "UNEXPLAINED" in x["label"]], [x for x in rows if "UNEXPLAINED" in x["label"]]
    allow = json.loads((T11 / "allowlist_t2.json").read_text())["events"]
    seen = {}
    for x in rows:
        seen.setdefault(x["tape"], []).append({"t": x["t"], "kind": x["kind"], "sig": x["sig"], "label": x["label"]})
    assert seen == allow


def _first_gated(path, pred):
    """The first row t of the tape whose replay is gated and pred(row) holds."""
    res = R.replay(path)
    gated_until = res["first_state_divergence"]["t"] if res["first_state_divergence"] else 10 ** 9
    for r in R.lines(path):
        if "t" in r and r["t"] < gated_until and pred(r):
            return r["t"]
    return None


def _tape(stack, pred):
    for p in FILES:
        if f"_{stack}_" in Path(p).name:
            t = _first_gated(p, pred)
            if t is not None:
                return p, t
    pytest.fail(f"no gated row for the control on {stack}")


def _bump(key, t, at=None):
    def edit(rows):
        for r in rows:
            if r.get("t") == t:
                v = np.asarray(r["obs"][key], dtype=np.float32)
                i = int(np.argmax(v)) if at is None else at
                v[i] += np.float32(0.5)
                r["obs"][key] = v.tolist()
    return edit


@needs_tapes
def test_control_a_changed_menu_value_is_unexplained():
    p, t = _tape("lm", lambda r: r["phase"] == "selecting_hand" and max(r["obs"]["menu"]) > 0)
    out = R.replay(p, edit_rows=_bump("menu", t))
    assert [u for u in out["key_unexplained"] if u["t"] == t and u["key"] == "menu"], out["key_unexplained"]


@needs_tapes
def test_control_a_changed_discard_menu_value_is_unexplained():
    p, t = _tape("dm", lambda r: r["phase"] == "selecting_hand" and max(r["obs"]["menu_discard_ratio"]) > 0)
    out = R.replay(p, edit_rows=_bump("menu_discard_ratio", t))
    assert [u for u in out["key_unexplained"] if u["t"] == t and u["key"] == "menu_discard_ratio"], out["key_unexplained"]


@needs_tapes
def test_control_k2_class_takes_only_the_face_down_column():
    """The K2 class (notes_678 open issue 4) must not cover another column of the honest summary."""
    p, t = _tape("ho", lambda r: r["phase"] == "selecting_hand")
    out = R.replay(p, edit_rows=_bump("hand_summary", t, at=59))
    assert [u for u in out["key_unexplained"] if u["t"] == t and u["key"] == "hand_summary"], out["key_unexplained"]


@needs_tapes
def test_control_swapped_deck_cards_show_as_a_deck_order_difference():
    p, t = _tape("lf", lambda r: r["phase"] == "selecting_hand")

    def edit(walk):
        deck = walk[t]["snap"]["areas"]["deck"]
        deck[0], deck[-1] = deck[-1], deck[0]
    base = R.replay(p)
    out = R.replay(p, edit_walk=edit)
    ev = [e for e in out["events"] if e["t"] == t]
    assert ev and "ORDER:deck" in ev[0]["sig"], out["events"][:3]
    assert out["deck"]["fronts_equal"] == base["deck"]["fronts_equal"] - 1
    assert out["deck"]["gated_steps"] == base["deck"]["gated_steps"] - 1
