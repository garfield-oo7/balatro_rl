"""Stage 2 decision 9, rule-fix candidate G27: Ectoplasm's hand-size penalty grows by one with each use (jackdaw 0.2.3,
py-rust023).

* Lua 1.0.1o: `G.GAME.ecto_minus = G.GAME.ecto_minus or 1; G.hand:change_size(-G.GAME.ecto_minus);
  G.GAME.ecto_minus = G.GAME.ecto_minus + 1` (card.lua:1494-1497).
* Rust 0.2.3: `consumables/run.rs:182-185` (`minus = ecto_minus`, hand size `-minus`, `ecto_minus = minus + 1`).
* 42404f6: Ectoplasm returns `hand_size_mod=-1` every time (consumables.py:1121-1138); `ecto_minus` is set to 1 at
  run start (run_init.py:94) and never changed. Upstream G27 (11580aa docs/parity/gaps.md:47).

Reproducer (rulefix_py.py `g27_two_ectoplasm`): two Ectoplasm uses on one converted state with two editionless jokers.
42404f6: hand size 8 -> 7 -> 6, `ecto_minus` 1 throughout. Rust: 8 -> 7 -> 5, `ecto_minus` 1 -> 2 -> 3. After the first
use the states differ only in `game.ecto_minus` and the target joker's repricing (G26). Switched off: the growth undone
on Rust's state before the second use (`ecto_minus` put back to 1) gives 42404f6's hand size 6."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_rulefix_support as RS  # noqa: E402
from jackdaw.core import Game  # noqa: E402


def test_ectoplasm_penalty_grows_on_rust_not_on_42404f6():
    r = RS.rec("g27_two_ectoplasm")
    pre = RS.plain(r["pre"])
    assert pre["game"]["hand_size"] == 8 and pre["game"]["ecto_minus"] == 1
    assert [c["center"] for c in pre["areas"]["consumables"]] == ["c_ectoplasm", "c_ectoplasm"]
    rs1, rs2 = RS.run(pre, r["actions"])
    assert [p["hand_size"] for p in r["py"]] == [7, 6]
    assert [RS.plain(s)["game"]["ecto_minus"] for s in r["after"]] == [1, 1]
    assert (rs1["game"]["hand_size"], rs2["game"]["hand_size"]) == (7, 5)
    assert (rs1["game"]["ecto_minus"], rs2["game"]["ecto_minus"]) == (2, 3)
    hit, rest = RS.matching(RS.diff_paths(rs1, r["after"][0]),
                            [r"\$\.game\.ecto_minus", r"\$\.areas\.jokers\[\d\]\.costs\.(cost|extra_cost|sell_cost)"])
    assert "$.game.ecto_minus" in hit and not rest, rest
    # switched off: the growth undone before the second use
    d = copy.deepcopy(rs1)
    d["game"]["ecto_minus"] = 1
    g = Game.from_dict(d)
    g.step(RS.act(r["actions"][1]))
    assert g.to_dict()["game"]["hand_size"] == 6 == r["py"][1]["hand_size"]
