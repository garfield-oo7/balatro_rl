"""shop09 blast decisions 1 and 3 (notes/decisions/rust_port/shop09/blast/README.md), on both routes.

- Decision 1 positive control. The H1 pair `L5_stone_discarded_face_down_vampire` (test_shop09_h1: a Stone dealt face
  down under The House and discarded vs the same Stone still undrawn, Vampire on the board) is bit-identical on v2. This
  test shows why that is not a coincidence: on the same state without a Stone the score channels are on, and they go off
  when the only Stone the player owns lies in the discard pile (a hand-or-draw-pile predicate would keep them on).
- Decision 3, the Aura boundary. H1's face-down/undrawn exchanges keep edition presence equal. This pair breaks that on
  purpose: under The Wheel with Aura held, a face-down hand card is exchanged with an undrawn card whose edition presence
  differs. The difference is confined to Aura's target entries in the table, their mask bits and Aura's usable bit
  (consumable row column 3); every other observation value, every other table entry (in order) and its mask bit are
  equal. Slot-indexed channels are compared bit for bit, not remapped: Aura's USE entries come after every PlayHand and
  Discard entry, so a shifted nonzero value would be a real difference. Two cases: other editionless hand cards exist
  (the usable bit stays 1), and the exchanged card is the only editionless one (the usable bit flips).
Deal 909700 (prefix S9H, non-panel).
"""
from __future__ import annotations

import functools
from importlib.metadata import version

import numpy as np
import pytest

pytest.importorskip("jackdaw._core")

import shop09_support as S  # noqa: E402
import test_shop09_h1 as H1  # noqa: E402
from shop09_support import SELECT, Fixture, area, edition_present, swap_cards  # noqa: E402

USE = 11                 # jackdaw ActionType.UseConsumable
USABLE_COL = 3           # consumable row: usable (jackdaw-env observation.rs)
FOIL = {"foil": True, "chips": 50, "type": "foil"}
DEAL = 909700
JACKDAW_130 = tuple(int(x) for x in version("jackdaw").split("+")[0].split(".")[:2]) >= (1, 3)
#: on 1.3.0 the Python lane offers Aura on editioned hand cards too, so its Aura boundary no longer holds
PY_LANE_130 = ("jackdaw >= 1.3.0: the Python lane offers Aura on editioned cards (compat_env.py:347 has no Aura "
               "guard); Python lane retired (owner, 17 Dec 2026)")


@functools.lru_cache(maxsize=None)
def _py(version: str) -> S.PyRoute:
    return S.PyRoute(version)


@functools.lru_cache(maxsize=None)
def _nat(version: str):
    return S.NatRoute(version)


def _route(kind: str, version: str):
    if kind == "native":
        pytest.importorskip("balatro_native")
        return _nat(version)
    return _py(version)


# ------------------------------------------------------------------------------------------------ decision 1
@pytest.mark.parametrize("kind", ["python", "native"])
def test_decision1_discarded_stone_turns_scores_off(kind):
    r = _route(kind, "v2")
    fx = H1.fixtures()["L5_stone_discarded_face_down_vampire"]
    plain = S.member(r, Fixture("plain", fx.deal, fx.prefix), "a")
    assert plain["obs"]["menu"].any() and plain["obs"]["hand_summary"][0:26].any()
    a = S.member(r, fx, "a")
    d = r.snap()                                               # member A's state
    stones = {k: sum(c["center"] == "m_stone" for c in area(d, k)) for k in ("hand", "deck", "discard", "play")}
    assert stones == {"hand": 0, "deck": 0, "discard": 1, "play": 0}, stones
    assert r.snap()["blind"]["key"] == "bl_house"
    assert not a["obs"]["menu"].any() and not a["obs"]["menu_high"].any()
    assert not a["obs"]["hand_summary"][0:26].any() and not a["obs"]["hand_summary"][46:60].any()


# ------------------------------------------------------------------------------------------------ decision 3 (Aura)
def _down(d):
    return [i for i, c in enumerate(area(d, "hand")) if c.get("facing") == "back"]


def _partner(d):
    """The first face-down hand card (editionless) and an undrawn editionless plain card of another rank and suit."""
    h = area(d, "hand")[_down(d)[0]]
    assert not edition_present(h)
    c = next(c for c in area(d, "deck") if c["base"]["id"] != h["base"]["id"] and c["base"]["suit"] != h["base"]["suit"]
             and not edition_present(c) and c["center"] == "c_base")
    return h, c


def _aura_edits(only: bool):
    """A: the face-down card is editionless, the undrawn partner Foil. B: the two exchanged (facing stays by place).
    `only`: every other hand card is Foil in both members, so the exchanged card is Aura's only possible target."""
    def a(d):
        h, c = _partner(d)
        c["edition"] = dict(FOIL)
        if only:
            for x in area(d, "hand"):
                if x is not h:
                    x["edition"] = dict(FOIL)
        return d

    def b(d):
        d = a(d)
        h, c = _partner_after(d)
        swap_cards(h, c)
        return d
    return a, b


def _partner_after(d):
    """`_partner` after the Foil edits: the same two cards, found by the first face-down card and the first undrawn Foil
    plain card of another rank and suit."""
    h = area(d, "hand")[_down(d)[0]]
    c = next(c for c in area(d, "deck") if c["base"]["id"] != h["base"]["id"] and c["base"]["suit"] != h["base"]["suit"]
             and edition_present(c) and c["center"] == "c_base")
    return h, c


def _aura_fixture(only: bool) -> Fixture:
    a, b = _aura_edits(only)
    return Fixture(f"aura_edition_presence_{'only' if only else 'other'}", DEAL,
                   [("boss", "bl_wheel"), ("add", "c_aura"), ("step", SELECT)], a, b)


def _is_aura(e, aura_idx) -> bool:
    return e[0] == USE and e[1] == aura_idx


def aura_boundary(ma: dict, mb: dict, aura_idx: int, down_idx: int, only: bool) -> dict:
    """Assert decision 3's boundary on a member pair; returns what differed."""
    ta, tb = ma["table"], mb["table"]
    rest_a = [(i, e) for i, e in enumerate(ta) if not _is_aura(e, aura_idx)]
    rest_b = [(i, e) for i, e in enumerate(tb) if not _is_aura(e, aura_idx)]
    assert [e for _, e in rest_a] == [e for _, e in rest_b], "a non-Aura table entry differs"
    assert [bool(ma["mask"][i]) for i, _ in rest_a] == [bool(mb["mask"][i]) for i, _ in rest_b], "a non-Aura mask bit"
    n = max(len(ta), len(tb))
    assert not ma["mask"][n:].any() and not mb["mask"][n:].any()
    aura_a = [e[2] for e in ta if _is_aura(e, aura_idx)]
    aura_b = [e[2] for e in tb if _is_aura(e, aura_idx)]
    assert [down_idx] in aura_a and [down_idx] not in aura_b      # the exchanged card's Aura entry (the boundary)
    assert [x for x in aura_a if x != [down_idx]] == aura_b      # every other Aura entry equal
    if only:
        assert aura_a == [[down_idx]] and aura_b == []
    out = {}
    for k in sorted(ma["obs"]):
        x, y = ma["obs"][k], mb["obs"][k]
        assert x.dtype == y.dtype and x.shape == y.shape, k
        if k == "consumable":
            x, y = x.copy(), y.copy()
            ua, ub = float(x[aura_idx, USABLE_COL]), float(y[aura_idx, USABLE_COL])
            out["usable"] = (ua, ub)
            x[aura_idx, USABLE_COL] = y[aura_idx, USABLE_COL] = 0
        assert x.tobytes() == y.tobytes(), f"{k} differs outside the Aura boundary: {np.flatnonzero(x.ravel() != y.ravel())[:20]}"
    if only:
        assert out["usable"] == (1.0, 0.0), out
    else:
        assert out["usable"] == (1.0, 1.0), out
    out["aura_entries"] = (len(aura_a), len(aura_b))
    return out


@pytest.mark.parametrize("kind", ["python", "native"])
@pytest.mark.parametrize("only", [False, True], ids=["other_editionless", "only_editionless"])
def test_decision3_aura_pair_differs_only_inside_the_boundary(only, kind):
    if JACKDAW_130 and kind == "python":
        pytest.skip(PY_LANE_130)
    r = _route(kind, "v2")
    fx = _aura_fixture(only)
    ma, mb = S.pair(r, fx)
    d = r.snap()                                               # member B's state
    assert d["blind"]["key"] == "bl_wheel"
    aura_idx = next(i for i, c in enumerate(area(d, "consumables")) if c["center"] == "c_aura")
    down_idx = _down(d)[0]
    out = aura_boundary(ma, mb, aura_idx, down_idx, only)
    print(f"{kind} v2 {fx.name}: {out}; diff {S.diff(ma, mb)}")


@pytest.mark.parametrize("only", [False, True], ids=["other_editionless", "only_editionless"])
def test_decision3_aura_pair_v1_record(only):
    """v1 on the same pair: the same Aura boundary plus the v1 leaks (gate F tallies, draws), recorded."""
    if JACKDAW_130 and not only:
        pytest.skip(PY_LANE_130)               # Python route only; with other editionless cards the tables now match
    fx = _aura_fixture(only)
    d = S.diff(*S.pair(_py("v1"), fx))
    print(f"v1 {fx.name}: diff {d}")
    assert "table" in d
    assert set(d) - {"table", "mask", "consumable"}, "v1 shows no leak beyond the Aura boundary"
