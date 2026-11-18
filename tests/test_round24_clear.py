"""Round 24 facts pass 2: minimum checks of the engine clear-rate core (facts2_plan.md section 8)."""
import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
pytest.importorskip("jackdaw.core")
import round24_clear as rc  # noqa: E402
from jackdaw.core import Game  # noqa: E402



def _shop_from(seed):
    """A made-up deal stepped to its second shop with a dumb policy, then Misprint, Joker and Greedy Joker added."""
    g = Game.new(seed=seed)
    shops = 0
    from jackdaw.engine.actions import PlayHand
    for _ in range(3000):
        d = g.to_dict()
        if d["phase"] == "game_over":
            return None
        names = [type(a).__name__ for a in g.legal_actions()]
        if d["phase"] == "shop":
            shops += 1
            if shops == 2:
                break
            g.step(g.legal_actions()[names.index("NextRound")])
        elif "SelectBlind" in names:
            g.step(g.legal_actions()[names.index("SelectBlind")])
        elif "PlayHand" in names:
            n = len(d["areas"]["hand"])
            cs = rc.COMBOS[n]
            g.step(PlayHand(card_indices=max(cs, key=lambda c: int(g.preview_play(c).total))))
        elif "CashOut" in names:
            g.step(g.legal_actions()[names.index("CashOut")])
        else:
            xs = g.legal_actions()
            g.step(xs[names.index("SkipPack")] if "SkipPack" in names else xs[0])
    if g.to_dict()["phase"] != "shop":
        return None
    for key in ("j_misprint", "j_joker", "j_greedy_joker"):
        g.debug_add(key)
    d = g.to_dict()
    return d


@pytest.fixture(scope="module")
def shop():
    for seed in ("PROBE1", "PROBE2", "PROBE3", "PROBE4", "PROBE5"):
        d = _shop_from(seed)
        if d is not None:
            return d
    pytest.fail("no made-up deal reached a second shop")


def test_dealt_hand_ignores_raw_deck_order(shop):
    a = rc.enter(rc.reseed(rc.sanitize(shop), "S1"), "S1").to_dict()["areas"]["hand"]
    rev = copy.deepcopy(shop)
    rev["areas"]["deck"] = rev["areas"]["deck"][::-1]
    b = rc.enter(rc.reseed(rc.sanitize(rev), "S1"), "S1").to_dict()["areas"]["hand"]
    assert [c["sort_id"] for c in a] == [c["sort_id"] for c in b]


def test_policy_ignores_the_round_rng(shop):
    """Same visible state, different round RNG, same preview seed: same action (Misprint on the board)."""
    s = rc.sanitize(shop)
    assert any(j.get("center") == "j_misprint" for j in s["areas"]["jokers"])
    e = rc.enter(rc.reseed(s, "S2"), "S2").to_dict()
    acts = {rc.policy_step(rc.rs.game_from_dict(rc.reseed(e, r)), rc.reseed(e, r), "PV") for r in ("A", "B", "C", "D")}
    assert len(acts) == 1


def test_easy_and_impossible_targets(shop):
    s = rc.sanitize(shop)
    easy = copy.deepcopy(s)
    easy["starting_params"] = dict(easy.get("starting_params") or {}, ante_scaling=1e-6)
    p, recs = rc.clear_rate(easy, None, [f"E{k}" for k in range(4)])
    assert p.sum() == 4 and len(recs) == 4
    hard = copy.deepcopy(s)
    hard["starting_params"] = dict(hard.get("starting_params") or {}, ante_scaling=1e9)
    hard["round_resets"]["blind_choices"]["Boss"] = "bl_wall"
    p, _ = rc.clear_rate(hard, None, [f"H{k}" for k in range(4)])
    assert p.sum() == 0


def test_allowlist():
    import round24_replay as rr
    rr.check_deal(952000)
    rr.check_deal(952449)
    with pytest.raises(SystemExit):
        rr.check_deal(952450)
