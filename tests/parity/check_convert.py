"""42404f6-side checks of the Stage 2 converter (tests/parity/convert.py) and the tape-aware exporter.

Run with the 42404f6 venv, one core, explicitly (the name is not test_*.py, so `pytest -q` on main never collects it):
    taskset -c 6 env OMP_NUM_THREADS=1 ~/.cache/jdvenvs/py-42404f6/bin/python -m pytest -q tests/parity/check_convert.py
Inputs: the Stage 0 walk tapes (JRU_S0_TAPES, default /tmp/jru/wb, non-panel seeds 700101-700143), replayed with
42404f6's engine step from reset. The Rust side of every converter test is tests/test_rs_convert*.py."""
from __future__ import annotations

import copy
import json
import os
import pickle
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import convert as C  # noqa: E402
import exporter as X  # noqa: E402

S0_TAPES = os.environ.get("JRU_S0_TAPES", "/tmp/jru/wb")
SEEDS = range(700101, 700144)


def _walk(seed):
    path = os.path.join(S0_TAPES, f"w{seed}.jsonl")
    if not os.path.exists(path):
        pytest.skip(f"{path} missing (unzip stage0/walks/tapes)")
    return [json.loads(ln) for ln in open(path)]


def _replay(seed):
    """(gs, history, row) per tape row, the engine stepped by 42404f6 with the exporter's history hooks."""
    rows = _walk(seed)
    rp = X.Replay.stage0(seed)
    for r in rows:
        yield rp.gs, rp.hist, r
        if r["action"] is None:
            break
        rp.step(r["action"])


def _states(seeds):
    for seed in seeds:
        for gs, hist, r in _replay(seed):
            yield seed, gs, hist, r


def _fingerprint(gs):
    from jackdaw.engine import card as card_module
    return {k: pickle.dumps(v, protocol=pickle.HIGHEST_PROTOCOL) for k, v in gs.items()}, card_module._sort_id_counter  # noqa: SLF001


def test_field_audit_lists_every_key_on_the_43_walks():
    """Every 42404f6 state key, current_round / round_resets key, Blind attribute and card attribute seen on the 43 Stage
    0 walks is in convert.AUDIT (mapped, derived or no reader, each with a citation)."""
    seen = 0
    for seed, gs, hist, r in _states(SEEDS):
        assert C.unaudited(gs) == [], (seed, r["t"], C.unaudited(gs))
        seen += 1
    assert seen >= 700, seen


def test_an_unlisted_key_fails():
    """Control: a key the audit does not list makes convert() refuse the state (top level, current_round, blind,
    card)."""
    gs, hist, _ = next(_replay(700101))
    for edit in ("top", "current_round", "card", "blind"):
        g = copy.deepcopy(gs)
        if edit == "top":
            g["zz_unlisted"] = 1
        elif edit == "current_round":
            g["current_round"]["zz_unlisted"] = 1
        elif edit == "card":
            g["deck"][0].zz_unlisted = 1
        else:
            from jackdaw.engine.blind import Blind
            g["blind"] = Blind.create("bl_small", 1)
            g["blind"].zz_unlisted = 1
        with pytest.raises(C.UnauditedField):
            C.convert(g, hist)


def test_convert_never_changes_the_game():
    """convert() (including the T mapping's reset_round_targets on a copy) leaves the live state and the process-wide
    sort_id counter unchanged, on every state of 10 walks."""
    n = 0
    for seed, gs, hist, r in _states(range(700101, 700111)):
        before = _fingerprint(gs)
        C.convert(gs, hist)
        assert _fingerprint(gs) == before, (seed, r["t"])
        n += 1
    assert n > 100


def test_sort_ids_are_ranks_and_chips_a_float():
    """sort_id renumbered to rank + 1 over every card (areas and pending_deck_bottom), order kept, next_sort_id = n + 1;
    game.chips written as a float. Control: the prototype keeps 42404f6's process-wide ids."""
    for seed, gs, hist, r in _states([700103]):
        s = C.convert(gs, hist)
        cards = [c for a in s["areas"].values() for c in a] + list(s["sim"]["pending_deck_bottom"])
        ids = [c["sort_id"] for c in cards]
        assert sorted(ids) == list(range(1, len(ids) + 1))
        assert s["sim"]["next_sort_id"] == len(ids) + 1
        proto = C.convert(gs, hist, off=C.ALL_MAPPINGS)
        pcards = [c for a in proto["areas"].values() for c in a] + list(proto["sim"]["pending_deck_bottom"])
        order = sorted(range(len(pcards)), key=lambda i: pcards[i]["sort_id"])
        assert [ids[i] for i in order] == list(range(1, len(ids) + 1))          # same order as 42404f6's ids
        assert isinstance(s["game"]["chips"], float)
    assert max(c["sort_id"] for a in proto["areas"].values() for c in a) > len(pcards)   # control: absolute ids


def test_all_mappings_off_is_the_pinned_prototype():
    """With every mapping off the converter is byte-for-byte the pinned Stage 0 prototype (sha256 9674e4de...)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("proto_convert", C.PROTOTYPE)
    proto = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(proto)
    import hashlib
    assert hashlib.sha256(open(C.PROTOTYPE, "rb").read()).hexdigest().startswith("9674e4de6e6c36e4")
    for seed, gs, hist, r in _states([700102, 700103]):
        assert C.convert(gs, hist, off=C.ALL_MAPPINGS) == proto.py_state_to_snapshot(gs)


def test_each_mapping_switch_changes_only_its_own_fields():
    """Turning one mapping off changes only that mapping's paths (convert.MAPPING_PATHS), on every state of 10 walks;
    and every mapping changes something on at least one state (no dead switch)."""
    import re
    sys.path.insert(0, str(C.S0 / "upstream_0ca1802"))
    import canon
    used = set()
    for seed, gs, hist, r in _states(range(700101, 700111)):
        full = C.convert(gs, hist)
        for m in C.ALL_MAPPINGS:
            if m in ("SORT", "CHIPS"):
                continue                                   # every card / a type only (canon compares numbers by value)
            d = canon.diff(C.convert(gs, hist, off={m}), full, limit=10000)
            for ln in d:
                p = re.sub(r"\[\d+\]", "[*]", ln.partition(": ")[0])
                assert re.fullmatch(C.MAPPING_PATHS[m], p), (m, seed, r["t"], p)
            if d:
                used.add(m)
    rare = {"I", "SF", "E"}                                 # not on these 10 walks (700113, Coupon Tag, Aura/Wheel)
    assert set(C.ALL_MAPPINGS) - {"SORT", "CHIPS"} - rare <= used, set(C.ALL_MAPPINGS) - used


def test_bare_edition_gets_its_type_and_keeps_no_value():
    """E: a 42404f6 bare edition dict (Wheel of Fortune / Aura / Ectoplasm, py:game.py:2707) gets the schema's `type`
    and no scoring value (42404f6 scores none for it); a set_edition table is left as it is. Control: with E off the
    prototype writes the bare dict, which Rust's import refuses (missing "type")."""
    gs, hist, _ = next(_replay(700101))
    g = copy.deepcopy(gs)
    g["deck"][0].edition = {"polychrome": True}
    g["deck"][1].set_edition({"holo": True})
    s = C.convert(g, hist)
    by_front = {c["front"]: c for c in s["areas"]["deck"]}
    assert by_front[g["deck"][0].card_key]["edition"] == {"polychrome": True, "type": "polychrome"}
    assert by_front[g["deck"][1].card_key]["edition"] == {"holo": True, "mult": 10, "type": "holo"}
    off = C.convert(g, hist, off={"E"})
    assert {"polychrome": True} in [c["edition"] for c in off["areas"]["deck"]]
