"""Stage 2 step 9, rule-fix candidate `crimson_stencil`: Joker Stencil and Swashbuckler count a debuffed joker
(jackdaw 0.2.3, py-rust023). Reachable only through Crimson Heart (Ante 8 showdown boss), which debuffs a joker.

* Lua 1.0.1o, `Card:update` (per frame): Joker Stencil `x_mult = (G.jokers.config.card_limit - #G.jokers.cards)` plus
  one for every Joker Stencil in G.jokers.cards (card.lua:4203-4207); Swashbuckler `mult` = the sum of `sell_cost` of
  every other card in G.jokers (card.lua:4240-4247). Neither tests `debuff`. Upstream: "Joker Stencil counts every
  Stencil in G.jokers, debuffed ones included ...; Swashbuckler sums the sell value of every other joker, debuffed ones
  included" (11580aa docs/parity/gaps.md:146-148, fixed by 3493613, not an ancestor of 42404f6).
* Rust 0.2.3: `cards.rs:304-310` (`stencils` counts every Stencil, `sells` every joker) and `:333-342`.
* 42404f6: `_stencil` counts only non-debuffed Stencils (jokers.py:1118-1123; `joker_count` = every joker, state.py:430),
  `_swashbuckler` sums only non-debuffed jokers (jokers.py:1990-1996).

Data: the 2.3 Crimson Heart fixtures (stage2/build/fixtures_py.py: `ch_stencil_swashbuckler`, `ch_after_play_prepped`,
`ch_stencil_debuffed`, each also as `+dm`): a real Ante 8 Crimson Heart state, the debuffed joker chosen by 42404f6's
engine at SelectBlind (or after a play), converted by the Stage 2 converter, with 42404f6's legacy scores and honest
bounds per combo. Reproducer: Rust's `rust_score.Scorer` on the converted state differs from 42404f6 on every combo (in
mult and total only); on the Rust board with the effect switched off (each debuffed joker's sell cost 0 for
Swashbuckler; a debuffed Stencil replaced by a debuffed plain Joker, so it is a joker but not a Stencil) every compared
field equals 42404f6's. Control: each switch alone leaves differences where both rules apply."""
from __future__ import annotations

import copy
import gzip
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_score_support as SS  # noqa: E402
import rust_score as rs  # noqa: E402
from jackdaw.core import Game  # noqa: E402

FIXTURES = SS.S2 / "fixtures" / "fixtures.jsonl.gz"
pytestmark = pytest.mark.skipif(not os.path.exists(FIXTURES), reason=f"{FIXTURES} missing (stage2/build/fixtures_py.py)")
IDS = ["ch_stencil_swashbuckler", "ch_after_play_prepped", "ch_stencil_debuffed"]


@pytest.fixture(scope="module")
def recs():
    with gzip.open(FIXTURES, "rt") as f:
        out = [r for r in map(json.loads, f) if r["id"].split("+")[0] in IDS]
    assert len(out) == 6
    return out


def switched_off(d: dict, swash=True, stencil=True) -> dict:
    d = copy.deepcopy(d)
    plain = next(j for j in d["areas"]["jokers"] if j["center"] == "j_joker")
    for i, j in enumerate(d["areas"]["jokers"]):
        if not j.get("debuff"):
            continue
        costs = dict(j["costs"], sell_cost=0) if swash else dict(j["costs"])
        if stencil and j["center"] == "j_stencil":
            j = dict(copy.deepcopy(plain), sort_id=j["sort_id"], debuff=True)
        d["areas"]["jokers"][i] = dict(j, costs=costs)
    return d


def passes(rec, d):
    """[(pass, combo, 42404f6's result, Rust's result, board dict)] for the legacy score and the honest bounds."""
    out = []
    g = Game.from_dict(d)
    sc = rs.Scorer(g, view="legacy")
    for cb in rec["legacy"]["combos"]:
        out.append(("legacy", cb["combo"], cb["score"], sc.score(cb["combo"], full=True), sc._d))  # noqa: SLF001
    sc = rs.Scorer(Game.from_dict(d), view="honest")
    for cb in rec["honest"]["combos"]:
        lo, hi = sc.bounds(cb["view_combo"], cb["tooth_patch"], full=True)
        out += [("low", cb["view_combo"], cb["low"], lo, sc._d), ("high", cb["view_combo"], cb["high"], hi, sc._d)]  # noqa: SLF001
    return out


def test_states_are_real_crimson_heart_with_an_engine_chosen_debuff(recs):
    for r in recs:
        d = SS.snap_of(r)
        assert d["blind"]["key"] == "bl_final_heart" and d["round_resets"]["ante"] == 8
        deb = [j["center"] for j in d["areas"]["jokers"] if j.get("debuff")]
        assert len(deb) == 1 and deb == r["debuffed_jokers"], (r["id"], deb)
        assert {"j_stencil", "j_swashbuckler"} <= {j["center"] for j in d["areas"]["jokers"]}
    assert {SS.snap_of(r)["areas"]["jokers"][[j.get("debuff") for j in SS.snap_of(r)["areas"]["jokers"]].index(True)]["center"]
            for r in recs} == {"j_joker", "j_stencil"}


def test_rust_counts_the_debuffed_joker_and_the_switched_off_board_gives_42404f6(recs):
    rs.set_rng_mode("copy")
    n = {"legacy": 0, "low": 0, "high": 0}
    for r in recs:
        d = SS.snap_of(r)
        for (p, combo, py, got, bd), (_, _, _, off, od) in zip(passes(r, d), passes(r, switched_off(d))):
            bad = SS.diff_fields(py, got, bd)
            assert bad and set(bad) <= {"total", "mult"}, (r["id"], p, combo, bad)
            assert not SS.diff_fields(py, off, od), (r["id"], p, combo, SS.diff_fields(py, off, od))
            n[p] += 1
    assert n == {"legacy": 25, "low": 25, "high": 25}, n        # notes_54: crimson_stencil 25 combos per pass


def test_control_each_switch_alone_leaves_a_difference(recs):
    rs.set_rng_mode("copy")
    left = {"swash": 0, "stencil": 0}
    for r in recs:
        d = SS.snap_of(r)
        for name, kw in (("swash", {"stencil": False}), ("stencil", {"swash": False})):
            for p, combo, py, got, bd in passes(r, switched_off(d, **kw)):
                left[name] += bool(SS.diff_fields(py, got, bd))
    assert left["swash"] > 0 and left["stencil"] > 0, left
