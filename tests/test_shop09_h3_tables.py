"""shop09 H3 for tables S9 changes (plan section 4 H3): on an oversized table the v1 generator (the deal's) and the v2
generator (S9_SEED) sample different action sets, so slot-indexed channels are compared by semantic action (action
type, entity target, ordered card targets): common actions after slot remapping must carry identical values; an action
on one side only must be consistent with that side's own scoring (a PlayHand slot carries its combo's bounds or 0; any
other slot 0 in the play menus; its shop row as `describe` writes it for that entry). No whole tensor is exempted;
identical sampled sets are not required. Every other key must be equal (outside gates, no Stone; the declared column
map: discard channels and column 11)."""
from __future__ import annotations

import json
from collections import Counter

import numpy as np
import pytest

pytest.importorskip("jackdaw._core")

import shop09_support as S  # noqa: E402
from shop09_support import CASH, OPEN, PLAY, SELECT, Fixture, area  # noqa: E402

SLOTTED = ("menu", "menu_high", "menu_hidden")
EXEMPT = ("menu_discard", "menu_discard_ratio")


def _install(version: str, deal: int, prefix: list, edit, table_seed=None) -> tuple[S.PyRoute, dict]:
    r = S.PyRoute(version)
    S.run_prefix(r, Fixture("p", deal, prefix))
    d = edit(r.snap())
    obs = r.inject(json.dumps(d), table_seed=table_seed)  # None: the generator the version's reset left (deal vs S9)
    return r, obs


def _semantic(r: S.PyRoute, obs: dict) -> dict:
    out = {}
    for i, e in enumerate(r.table()):
        key = (e[0], e[1], tuple(e[2] or ()))
        out[key] = {"slot": i, **{k: float(obs[k][i]) for k in SLOTTED if i < len(obs[k])},
                    "shop_row": obs["shop_actions"][i].tobytes() if i < obs["shop_actions"].shape[0] else None}
    return out


def _check(r1, o1, r2, o2):
    for k in o1:
        if k in SLOTTED or k in EXEMPT or k == "shop_actions":
            continue
        a, b = np.asarray(o1[k]).copy(), np.asarray(o2[k]).copy()
        if k in ("hand_card", "pack_card"):
            a[:, 11] = b[:, 11] = 0
        assert a.tobytes() == b.tobytes(), k
    s1, s2 = _semantic(r1, o1), _semantic(r2, o2)
    common = set(s1) & set(s2)
    assert common, "no common action"
    for key in common:
        for k in SLOTTED:
            assert s1[key].get(k) == s2[key].get(k), (key, k)
        if s1[key]["shop_row"] is not None and s2[key]["shop_row"] is not None:
            a = np.frombuffer(s1[key]["shop_row"], dtype=np.float32).copy()
            b = np.frombuffer(s2[key]["shop_row"], dtype=np.float32).copy()
            a[54] = b[54] = 0
            assert a.tobytes() == b.tobytes(), key
    for r, o, s in ((r1, o1, s1), (r2, o2, s2)):           # one-sided actions: consistent with that side's scoring
        scored = r.hs._scored  # noqa: SLF001
        need = None
        hidden = _hidden_idx(r)
        expect_row = _shop_row_fn(r)
        for key, v in s.items():
            if key in common:
                continue
            t, _e, cards = key
            if t == PLAY and cards in scored and v.get("menu") is not None:
                lo, hi = scored[cards]
                need = need or max(1, int(r.game.blind.chips) - int(r.game.chips))
                assert v["menu"] == np.float32(min(3.0, lo / need)) and v["menu_high"] == np.float32(min(3.0, hi / need))
                ONE_SIDED["menu_scored"] += 1
            elif v.get("menu") is not None:
                assert v["menu"] == 0.0 and v["menu_high"] == 0.0
                ONE_SIDED["menu_zero"] += 1
            if v.get("menu_hidden") is not None:            # honest_view.compute_honest_menus: a PlayHand slot touching
                want = float(hidden is not None and t == PLAY and bool(hidden & set(cards)))   # a face-down card
                assert v["menu_hidden"] == np.float32(want), (key, v["menu_hidden"], want)
                ONE_SIDED[f"menu_hidden_{int(want)}"] += 1
            if v["shop_row"] is not None:                   # rust_shop_view.describe for that entry on that side
                got = np.frombuffer(v["shop_row"], dtype=np.float32)
                want_row = expect_row(v["slot"])
                assert got.tobytes() == want_row.tobytes(), (key, np.flatnonzero(got != want_row))
                ONE_SIDED["shop_row_nonzero" if want_row.any() else "shop_row_zero"] += 1
    return len(common), len(set(s1) - common), len(set(s2) - common)


ONE_SIDED: Counter = Counter()          # how many one-sided slots reached each check (printed by the tests)


def _hidden_idx(r: S.PyRoute):
    """The face-down hand indices when hand_features fills menu_hidden (hand play with bounds), else None (all zero)."""
    from hand_features import PLAYING_PHASE, live_hand
    from honest_view import is_hidden
    g = r.game
    if str(g.phase) != PLAYING_PHASE or g.blind is None:
        return None
    hand = live_hand(r.hs.cache)
    if not hand:
        return None
    return {i for i, c in enumerate(hand) if is_hidden(c)}


def _shop_row_fn(r: S.PyRoute):
    """slot -> the row rust_shop_view.describe writes for that table entry on this side (the ShopActionsWrapper's own
    arguments; outside the shop phases describe writes zeros)."""
    from rust_shop_view import describe, snapshot_of
    sw = r.sw
    phase, table = sw._phase(), sw.action_table  # noqa: SLF001
    raw = snapshot_of(sw.cache).raw
    kw = {"public": True} if sw.public else {}

    def row(slot: int) -> np.ndarray:
        return describe(raw, phase, table[slot:slot + 1], 1, sw.swaps, **kw)[0]
    return row


def _grow_hand(n):
    def f(d):
        deck, hand = area(d, "deck"), area(d, "hand")
        hand.extend(deck[:n])
        del deck[:n]
        return d
    return f


def test_oversized_play_table_semantic_identity():
    deal = 909660
    r1, o1 = _install("v1", deal, [("step", SELECT)], _grow_hand(3))
    r2, o2 = _install("v2", deal, [("step", SELECT)], _grow_hand(3))
    assert r1.table() != r2.table()                        # the sampled sets differ (S9 vs the deal)
    ONE_SIDED.clear()
    common, only1, only2 = _check(r1, o1, r2, o2)
    print("one-sided checks", dict(ONE_SIDED), "common", common, "only", only1, only2)
    assert common > 50 and (only1 or only2)


def _to_arcana(r):
    g = r.game
    g._g.debug_set("chips", float(g.blind.chips) + 1)  # noqa: SLF001
    r.step_type(PLAY)
    r.step_type(CASH)
    g = r.game
    g._g.debug_add("p_arcana_normal_1", None, None, None)  # noqa: SLF001
    g._g.debug_set("money", 50.0)  # noqa: SLF001
    r.inject(json.dumps(r.snap()))                       # rebuild the table after the debug edits
    last = len(list(r.game.shop_boosters)) - 1           # the Arcana pack just added (debug_add appends)
    return r.step_type(OPEN, lambda e: e[1] == last)[0]


def _star_pack(d):
    pack = area(d, "pack_cards")
    for c in pack:
        c["center"] = "c_star"
    return d


@pytest.mark.parametrize("deal", [909670])
def test_oversized_targeted_pack_table_semantic_identity(deal):
    prefix = [("step", SELECT), ("call", _to_arcana)]
    import public_view as pv                               # the prefix refreshed the table at a frozen seed: install
    r1, o1 = _install("v1", deal, prefix, lambda d: _grow_hand(3)(_star_pack(d)), table_seed=deal)        # with each
    r2, o2 = _install("v2", deal, prefix, lambda d: _grow_hand(3)(_star_pack(d)), table_seed=pv.S9_SEED)  # reset's seed
    assert "pack" in str(r1.game.phase)
    ONE_SIDED.clear()
    common, only1, only2 = _check(r1, o1, r2, o2)
    print("one-sided checks", dict(ONE_SIDED), "common", common, "only", only1, only2)
    assert common > 0
    assert only1 or only2                                  # the sampled sets differ: the table is oversized
