"""Stage 2 step 9, rule-fix candidate G26: The Wheel of Fortune, Aura, Ectoplasm and Hex give the edition's values and
reprice the card (jackdaw 0.2.3, py-rust023).

* Lua 1.0.1o: Aura `aura_card:set_edition(edition, true)` (card.lua:1192-1199); the Wheel, Ectoplasm and Hex event
  `eligible_card:set_edition(edition, true)` (card.lua:1470-1486); `Card:set_edition` writes the values (chips 50,
  mult 10, x_mult 1.5) and ends with `self:set_cost()` (card.lua:387-462, :461).
* Rust 0.2.3: `consumables/hand.rs::aura` and `consumables/run.rs::edition_joker` call `set_card_edition`
  (consumables.rs:343-361), which runs `Card::set_edition` = the values, then `set_cost` (card.rs:876-886).
* 42404f6: the handlers return `add_edition` with a bare dict (consumables.py:725-755, 1105-1160) and
  `_apply_consumable_result` writes `target.edition = edition` (game.py:2700-2714): no values (get_edition reads chips /
  mult / x_mult only, card.py:684-701) and no `set_cost`. Upstream G26 (ca547e2, not an ancestor of 42404f6).

Reproducer per consumable (rulefix_py.py, family g26): the converted state before the use, the use and one play,
natively on Rust. After the use the two states differ exactly in the target's edition values, its three costs and, for
a joker, Swashbuckler's per-frame mult (it sums the other jokers' sell costs); Ectoplasm also in `game.ecto_minus` (G27,
recorded apart). The play scores more on Rust. With the effect switched off on Rust's own state (the edition values
removed, the pre-use costs put back) the play gives 42404f6's total, chips and mult; each half alone does not (Wheel
control). Also here: G23, found in this step (the Wheel ignores Oops on 42404f6), and the seed-block check."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_rulefix_support as RS  # noqa: E402

CASES = ["g26_aura", "g26_wheel", "g26_ectoplasm", "g26_hex"]
VALUE_KEYS = ("chips", "mult", "x_mult")
COSTS = ("cost", "extra_cost", "sell_cost")


def target_of(pre: dict, after: dict) -> tuple[str, int]:
    """(area, index) of the card whose edition the use set (same sort id in `pre` and `after`)."""
    for area in ("hand", "jokers"):
        before = {c["sort_id"]: c for c in pre["areas"][area]}
        for i, c in enumerate(after["areas"][area]):
            b = before.get(c["sort_id"])
            if b is not None and b.get("edition") is None and c.get("edition"):
                return area, i
    raise AssertionError("no card gained an edition")


def switched_off(rs_after: dict, pre: dict, area: str, i: int, values=True, costs=True) -> dict:
    """Rust's after-use state with G26 switched off: the target's edition values removed (42404f6's bare dict, mapping
    E's form) and / or its pre-use costs put back (no set_cost)."""
    d = copy.deepcopy(rs_after)
    c = d["areas"][area][i]
    if values:
        c["edition"] = {k: v for k, v in c["edition"].items() if k not in VALUE_KEYS}
    if costs:
        old = next(x for x in pre["areas"][area] if x["sort_id"] == c["sort_id"])
        c["costs"] = {**c["costs"], **{k: old["costs"][k] for k in COSTS}}
    return d


@pytest.mark.parametrize("fid", CASES)
def test_g26_rust_gives_the_values_and_reprices_42404f6_does_not(fid):
    r = RS.rec(fid)
    pre = RS.plain(r["pre"])
    rs_after, rs_play = RS.run(pre, r["actions"])
    area, i = target_of(pre, rs_after)
    py_ed = r["py"][0][area][i]["edition"] if area == "jokers" else r["py"][0]["hand"][i]["edition"]
    rs_ed = rs_after["areas"][area][i]["edition"]
    # 42404f6: the bare flag only; Rust: set_edition's table (the same edition: both roll the same stream)
    assert set(py_ed) == {rs_ed["type"]} and py_ed[rs_ed["type"]] is True
    assert rs_ed["type"] == "negative" or any(k in rs_ed for k in VALUE_KEYS)
    # the after-use states differ in the target's values and costs, Swashbuckler's mult, and (Ectoplasm) ecto_minus
    paths = RS.diff_paths(rs_after, r["after"][0])
    t = rf"\$\.areas\.{area}\[{i}\]"
    expected = [rf"{t}\.edition(\.(chips|mult|x_mult))?", rf"{t}\.costs\.(cost|extra_cost|sell_cost)"]
    if area == "jokers":
        expected.append(r"\$\.areas\.jokers\[0\]\.ability\.mult")            # Swashbuckler reads the sell costs
    g27 = [r"\$\.game\.ecto_minus"] if fid == "g26_ectoplasm" else []
    hit, rest = RS.matching(paths, expected + g27)
    assert hit and not rest, rest
    assert any(p.endswith("sell_cost") for p in hit), "the repricing"
    # the play: Rust scores more; 42404f6's own state on Rust (mapping E) gives 42404f6's score
    py = RS.py_score(r["py"][1])
    assert RS.score(rs_play)[:3] != py[:3]
    assert RS.score(RS.run(RS.plain(r["after"][0]), r["actions"][1:])[0])[:3] == py[:3]
    # switched off on Rust's own state: 42404f6's score
    off = RS.run(switched_off(rs_after, pre, area, i), r["actions"][1:])[0]
    assert RS.score(off)[:3] == py[:3], (RS.score(off), py)


def test_g26_wheel_control_each_half_alone_is_not_enough():
    """The Wheel on a joker with Swashbuckler: the edition values alone or the repricing alone leave a difference."""
    r = RS.rec("g26_wheel")
    pre = RS.plain(r["pre"])
    rs_after = RS.run(pre, r["actions"][:1])[0]
    area, i = target_of(pre, rs_after)
    py = RS.py_score(r["py"][1])
    got = {}
    for name, kw in (("values", {"costs": False}), ("costs", {"values": False}), ("both", {})):
        got[name] = RS.score(RS.run(switched_off(rs_after, pre, area, i, **kw), r["actions"][1:])[0])[:3]
    assert got["both"] == py[:3] and got["values"] != py[:3] and got["costs"] != py[:3], (got, py)


def test_g23_found_the_wheel_ignores_oops_on_42404f6():
    """Found in step 9, not a step 9 candidate: 42404f6's Wheel compares its roll with gs["probabilities_normal"]
    (consumables.py:737), a key its state does not hold, so the default 1 is used; the live value is
    gs["probabilities"]["normal"] (the converter's source for game.probabilities_normal, convert.py:372). Lua: the roll
    is against G.GAME.probabilities.normal (card.lua:1470); Rust reads probabilities_normal. Upstream G23. With two Oops
    (normal 4) and a roll of 0.61, Rust's Wheel hits and 42404f6's misses; with normal 1 on the Rust board it misses
    too (42404f6's value)."""
    r = RS.rec("g23_wheel_two_oops")
    pre = RS.plain(r["pre"])
    assert pre["game"]["probabilities_normal"] == 4 and 0.25 <= r["wheel_roll"] < 1
    rs_after = RS.run(pre, r["actions"])[0]
    gained = [j["center"] for j in rs_after["areas"]["jokers"] if j.get("edition") and j["center"] == "j_joker"]
    assert gained == ["j_joker"]
    assert [j["edition"] for j in r["py"][0]["jokers"] if j["center"] == "j_joker"] == [None]
    off = copy.deepcopy(pre)
    off["game"]["probabilities_normal"] = 1
    off_after = RS.run(off, r["actions"])[0]
    assert [j.get("edition") for j in off_after["areas"]["jokers"] if j["center"] == "j_joker"] == [None]


def test_rulefix_records_use_the_step9_seed_block():
    """Every record's run seed, snapshot seeds and searched seeds lie in 759001-759999; no panel or pilot seed."""
    seen = set()
    for r in RS.records().values():
        s = RS.seeds_of(r)
        assert all(x in RS.SEEDS for x in s), (r["id"], s)
        seen |= s
    assert not any(x in RS.S.PANEL or x in RS.S.PILOT for x in seen)
    assert len(RS.records()) >= 11
