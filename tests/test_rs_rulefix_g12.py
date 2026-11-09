"""Stage 2 step 9, rule-fix candidate G12 (rule part): the beaten boss is reset at its defeat, so selling Luchador in the
shop disables nothing (jackdaw 0.2.3, py-rust023). The observation part (G12-obs, [123]) was admitted at Stage 1
(tests/test_rs_g12_obs.py).

* Lua 1.0.1o: `Blind:defeat` gives The Manacle's hand size back (`G.hand:change_size(1)`, blind.lua:340-342) and queues
  `self:set_blind(nil, nil, true)` (blind.lua:331-336): the shop has no blind. Luchador disables only a current boss
  (card.lua:2355-2359). `Blind:disable` for The Manacle gives +1 hand size and draws (blind.lua:386-389).
* Rust 0.2.3: `blind.rs::blind_defeat` (`:544-555`: `Event::BlindReset`, The Manacle's +1).
* 42404f6: the defeated blind stays until the next SelectBlind (game.py:170-185 replaces it there), so selling Luchador
  in the shop runs `_disable_active_blind` (game.py:1380-1385, 1414-1432) and The Manacle's `restore_hand_size` gives a
  permanent +1. Upstream G12 (a704f30, not an ancestor of 42404f6).

Reproducer (rulefix_py.py `g12_manacle_luchador_shop`): The Manacle beaten with Luchador held, cashed out; Luchador
sold in the shop. 42404f6: hand size 9. Rust on the converted state (mapping B: the empty blind outside a round): 8.
Switched off: the same state converted with mapping B off (`pre_off_B`, 42404f6's stale Manacle kept): Rust's
Luchador disables it and gives 42404f6's 9 (and The Manacle's disable draws a card into the shop's hand)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_rulefix_support as RS  # noqa: E402


def test_selling_luchador_in_the_shop_after_the_manacle():
    r = RS.rec("g12_manacle_luchador_shop")
    pre = RS.plain(r["pre"])
    assert pre["phase"] == "shop" and pre["blind"]["key"] == "" and pre["game"]["hand_size"] == 8
    assert [j["center"] for j in pre["areas"]["jokers"]] == ["j_luchador"]
    assert r["stale_blind"] == {"key": "bl_manacle", "disabled": False}             # 42404f6 kept the beaten boss
    assert r["pre_py"]["hand_size"] == 8 and r["py"][0]["hand_size"] == 9         # +1 on 42404f6
    rs_after = RS.run(pre, r["actions"])[0]
    assert rs_after["game"]["hand_size"] == 8 and rs_after["phase"] == "shop"
    assert RS.diff_paths(rs_after, r["after"][0]) == ["$.game.hand_size"]
    # switched off: the stale Manacle kept (mapping B off)
    off_pre = RS.plain(r["pre_off_B"])
    assert off_pre["blind"]["key"] == "bl_manacle" and not off_pre["blind"]["disabled"]
    off = RS.run(off_pre, r["actions"])[0]
    assert off["game"]["hand_size"] == 9 and off["blind"]["disabled"] is True
    assert len(off["areas"]["hand"]) == 1 and len(rs_after["areas"]["hand"]) == 0   # Manacle's disable draws one
