"""Stage 2 decision 9, rule-fix candidate: The Wheel of Fortune, Ectoplasm and Hex take a debuffed joker as a target
(jackdaw 0.2.3, py-rust023).

* Lua 1.0.1o: `Card:update` builds the pools from every editionless joker in G.jokers, no debuff test
  (card.lua:4209-4224); `can_use_consumeable` needs a non-empty pool (card.lua:1533-1534 Wheel, 1547-1548 Ectoplasm and
  Hex); the use draws its target from that pool (card.lua:1467-1474).
* Rust 0.2.3: `editionless_jokers` (consumables.rs:309-320: every editionless Joker, no debuff test), read by the
  use gate (consumables.rs:228, 251) and the pick (`consumables/run.rs:160`).
* 42404f6: the gate needs a joker that is editionless AND not debuffed (consumables.py:456-457); the handlers' pools
  skip debuffed jokers (consumables.py:745, 1131, 1148). Upstream: gaps.md:142-144 ("the oracle skipped debuffed
  jokers in both the use gate and the pick").

Reproducer (rulefix_py.py `dbt_*`): a real Crimson Heart state (Ante 8, three editionless jokers before SelectBlind,
the engine debuffs one; the two it spared then get a Foil edition), so the debuffed joker is the only editionless
one; Ectoplasm, Hex or the Wheel (a seed whose roll hits) held. 42404f6 refuses the use (IllegalActionError, "cannot be
used at this time"). Rust offers the use and the debuffed joker gets the edition (Ectoplasm: Negative, Hex:
Polychrome and the other jokers destroyed, Wheel: a guaranteed edition). Switched off: the Rust board without the
debuffed joker in the pool (removed) has an empty pool, and Rust refuses the use as 42404f6 does."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_rulefix_support as RS  # noqa: E402
import jackdaw.engine.actions as A  # noqa: E402
from jackdaw.core import Game  # noqa: E402
from jackdaw.core.game import IllegalActionError  # noqa: E402

CASES = ["dbt_ectoplasm", "dbt_hex", "dbt_wheel_of_fortune"]


def offered(d, k):
    return any(isinstance(a, A.UseConsumable) and a.card_index == k for a in Game.from_dict(d).legal_actions())


@pytest.mark.parametrize("fid", CASES)
def test_debuffed_joker_is_a_target_on_rust_not_on_42404f6(fid):
    r = RS.rec(fid)
    pre = RS.plain(r["pre"])
    assert pre["blind"]["key"] == "bl_final_heart" and pre["round_resets"]["ante"] == 8
    deb = [j for j in pre["areas"]["jokers"] if j.get("debuff")]
    assert [j["center"] for j in deb] == [r["debuffed"]]
    assert [j["center"] for j in pre["areas"]["jokers"] if not j.get("edition")] == [r["debuffed"]]
    if fid == "dbt_wheel_of_fortune":
        assert r["wheel_roll"] < 0.25
    assert r["py"] == [] and r["py_error"].startswith("IllegalActionError")              # 42404f6 refuses the use
    k = r["actions"][0][1]
    assert offered(pre, k)                                                               # Rust offers it
    after = RS.run(pre, r["actions"])[0]
    target = [j for j in after["areas"]["jokers"] if j["sort_id"] == deb[0]["sort_id"]]
    assert len(target) == 1 and target[0].get("debuff") and target[0].get("edition")
    want = {"dbt_ectoplasm": "negative", "dbt_hex": "polychrome"}.get(fid)
    if want:
        assert target[0]["edition"]["type"] == want
    if fid == "dbt_hex":
        assert [j["sort_id"] for j in after["areas"]["jokers"]] == [deb[0]["sort_id"]]  # the others destroyed
    # switched off: the debuffed joker out of the pool -> Rust refuses as 42404f6 does
    off = copy.deepcopy(pre)
    off["areas"]["jokers"] = [j for j in off["areas"]["jokers"] if not j.get("debuff")]
    assert not offered(off, k)
    with pytest.raises(IllegalActionError):
        RS.run(off, r["actions"])


def test_control_an_undebuffed_editionless_joker_is_a_target_on_rust():
    """The gate is the debuff: the same Ectoplasm board with the victim's debuff cleared is offered on Rust too, and
    the joker gets Negative (42404f6's gate accepts such a joker: consumables.py:456-457)."""
    r = RS.rec("dbt_ectoplasm")
    d = RS.plain(r["pre"])
    for j in d["areas"]["jokers"]:
        j["debuff"] = False
    k = r["actions"][0][1]
    assert offered(d, k)
    after = RS.run(d, r["actions"])[0]
    assert [j["edition"]["type"] for j in after["areas"]["jokers"] if j["center"] == r["debuffed"]] == ["negative"]
