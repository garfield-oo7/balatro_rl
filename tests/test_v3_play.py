"""The v3 evaluation's games (scripts/v3_play.py): no script acts, no rule module loads (AO cut, 18 Dec 2026).

The byte-for-byte equality with the old scripted-shop path (every rule off) was proved once, on 50 test deals, before
that path left the tree: notes/decisions/v3/ao_cut/proof/. These tests keep the properties that proof rests on.
Deal 1098540 (a test deal; never a v3 block)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import v3_play  # noqa: E402

DEAL = 1098540
# Rule and scripted-play modules: none may load while a game is evaluated.
RULES = ("rust_scripted_shop", "rust_shop_panel", "joker_order_rule", "joker_order_layer", "scripted_shop",
         "shop_in_loop", "spectral_layer", "lh_teacher", "shop_teacher", "shop26_stage_b", "shop26_stage_c",
         "rust_baselines", "lookahead_hand_rule", "replacement_rule", "owner_habits_rule", "copier_trade_rule")


def test_an_evaluation_game_loads_no_rule_module_and_only_the_policy_acts():
    """In a fresh interpreter: v3_play.run_job plays one driver game with the joker-order check on; every step is a
    policy prediction, the mechanics row counts each as an agent action, ao_check passes it as a no-reorder arm, and
    no module that held a scripted rule is loaded."""
    pytest.importorskip("balatro_native")
    import unit6_support
    unit6_support.driver()
    code = f"""
import json, sys
sys.path[:0] = ["scripts", "tests"]
import ao_check, v3_play, unit6_support as u
model = u.driver()
calls = []
predict = model.predict
model.predict = lambda *a, **k: calls.append(1) or predict(*a, **k)
from sb3_contrib import MaskablePPO
MaskablePPO.load = staticmethod(lambda *a, **k: model)
src = {{"model": str(u.DRIVER), "flags": u.scoring_flags(), "trained_obs_version": "v3"}}
r = v3_play.run_job(("drv_s1", 1, {DEAL}), None, "", src)
local = sorted(m for m, x in sys.modules.items() if (getattr(x, "__file__", "") or "").startswith("{ROOT}/scripts/"))
print(json.dumps({{"steps": r["rows"][0]["steps"], "calls": len(calls), "agent": r["mech"][0]["agent_steps"],
                  "acted": sum(r["mech"][0]["actions"].values()), "ao_check": ao_check.failures({{"results": [r]}}),
                  "arm": r["arm"], "local": local}}))
"""
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    got = json.loads(out.stdout.strip().splitlines()[-1])
    assert got["steps"] == got["calls"] == got["agent"] == got["acted"] > 0
    assert got["arm"] == "V3" and got["ao_check"] == []
    assert not set(RULES) & set(got["local"]), sorted(set(RULES) & set(got["local"]))


def _card(kind: str) -> SimpleNamespace:
    return SimpleNamespace(ability={"set": kind}, center_key="x", cost=4)


@pytest.mark.parametrize("t, area, kind, field", [(v3_play.BUY, "shop_cards", "Planet", "planet_buys"),
                                                    (v3_play.BUY, "shop_cards", "Joker", "joker_buys"),
                                                    (v3_play.PICK, "pack_cards", "Joker", "pack_picks")])
def test_shop_counters(t, area, kind, field):
    """The visit counters the 50-deal proof could not reach on the network's own play (it buys shop Planets with
    BuyAndUse, never BuyCard) count by the target's set, on the open visit."""
    visits, interest = [dict(v3_play.VISIT)], []
    raw = {area: [_card("Tarot"), _card(kind)]}
    v3_play.count_action(raw, "shop", SimpleNamespace(action_type=t, entity_target=1), visits, interest)
    v3_play.count_action(raw, "shop", SimpleNamespace(action_type=t, entity_target=0), visits, interest)
    assert visits[0][field] == 1 and sum(visits[0][k] for k in ("planet_buys", "joker_buys", "pack_picks")) == 1
    assert interest == []


def test_a_pack_opened_outside_a_shop_counts_on_the_last_visit_and_none_before_the_first():
    fa = SimpleNamespace(action_type=v3_play.PICK, entity_target=0)
    raw = {"pack_cards": [_card("Joker")]}
    visits: list[dict] = []
    v3_play.count_action(raw, "pack_opening", fa, visits, [])
    visits.append(dict(v3_play.VISIT))
    v3_play.count_action(raw, "pack_opening", fa, visits, [])
    assert visits[0]["pack_picks"] == 1


def test_chunks_cover_the_range_larger_first_and_merge_back_in_deal_order():
    jobs = v3_play.chunk_jobs([("a_s1", 5, 100)], 2)
    assert jobs == [(("a_s1", 3, 100), "_part0of2"), (("a_s1", 2, 103), "_part1of2")]
    assert v3_play.chunk_jobs([("a_s1", 1, 100)], 3) == [(("a_s1", 1, 100), "")]

    def part(seeds):
        return {"agent": "a_s1", "arm": "V3", "identity": {"x": 1}, "rows": [{"seed": s} for s in seeds],
                **{k: [{"seed": s} for s in seeds] for k in v3_play.STREAMS if k != "ld_log"}, "seconds": 1.0}
    (m,) = v3_play.merge_chunks([part([103, 104]), part([100, 101, 102])])
    assert [r["seed"] for r in m["rows"]] == [100, 101, 102, 103, 104] and m["seconds"] == 2.0
    assert all([e["seed"] for e in m[k]] == [100, 101, 102, 103, 104] for k in v3_play.STREAMS if k != "ld_log")
    assert list(m)[-1] == "ld_log" and m["ld_log"] == []
    with pytest.raises(SystemExit, match="different models"):
        v3_play.merge_chunks([part([100]), {**part([101]), "identity": {"x": 2}}])


CHAMPION = Path.home() / "personal_projects/balatro_rl/archive/v3_synergy_compact/models/v3_synergy_compact_s1/final.zip"


@pytest.mark.skipif(not CHAMPION.parents[3].exists(), reason="the trained copy lives on the project's own machine only")
def test_the_offer_log_changes_no_game_and_holds_what_the_agent_took():
    """With --offer-log on, the same deals give the same rows, events and recorder streams, one env at a time and
    batched; and the cards marked taken are the bought and picked cards of the event log, in order per game."""
    import v3_eval as ve
    spec = ve.copy_specs([CHAMPION])[0]
    src = {"model": spec["model"], "flags": spec["flags"], "trained_obs_version": spec["trained_obs_version"]}
    job = ("champion_s1", 6, DEAL)
    off = v3_play.run_job(job, None, "", src)
    for batch in (1, 4):
        on = v3_play.run_job(job, None, "", {**src, "offer_log": True, "batch_size": batch})
        assert off["offers"] == [] and off["offer_log"] is False and on["offer_log"] is True
        for k in ("rows", "events", "hand_events", *v3_play.GAME_STREAMS):
            assert json.dumps(on[k]) == json.dumps(off[k]), k
        assert "offer_log" not in off["identity"] and on["identity"]["offer_log"] is True
        for s in range(DEAL, DEAL + 6):
            took = sorted((e["key"], e["ante"]) for e in on["events"]
                          if e["seed"] == s and e["action"] in ("BuyCard", "PickPackCard"))
            used = sum(e["seed"] == s and e["action"] == "BuyAndUse" for e in on["events"])
            marked = [(c["key"], o["ante"]) for o in on["offers"] if o["seed"] == s for c in o["cards"] if c["taken"]]
            assert len(marked) == len(took) + used and not set(took) - set(marked)
            assert all(c["affordable"] for o in on["offers"] if o["seed"] == s for c in o["cards"] if c["taken"])
            shelves = [o for o in on["offers"] if o["seed"] == s and o["phase"] == "shop"]
            visits = next(r for r in on["rows"] if r["seed"] == s)["visits"]
            assert len(shelves) >= len(visits) + sum(v["rerolls"] for v in visits)


def test_the_offer_log_lists_each_card_once_and_prices_it_by_the_games_own_rule(monkeypatch):
    """The review's three cases (1 Jan 2027): a voucher adds a shop slot beside a card already shown (one entry, and the
    later purchase marks it); a debt limit makes a card affordable with no cash; a pick from an open pack is free."""
    import rust_shop_state as rs3

    def card(i, key, cost):
        return {"sort_id": i, "center": key, "costs": {"cost": cost}, "edition": None}

    def state(shop, pack, dollars, bankrupt_at=0):
        return SimpleNamespace(d={"areas": {"shop_jokers": shop, "pack_cards": pack, "jokers": []},
                                  "round_resets": {"ante": 5},
                                  "game": {"dollars": dollars, "bankrupt_at": bankrupt_at, "joker_slots": 5}})
    acts = {0: SimpleNamespace(action_type=12, entity_target=0), 1: SimpleNamespace(action_type=v3_play.BUY, entity_target=0),
            2: SimpleNamespace(action_type=v3_play.PICK, entity_target=0)}
    rw = SimpleNamespace(cache=None, committed_action=acts.get)
    env = object.__new__(v3_play.HandEventWrapper)               # no game behind it: `_offer` reads only the snapshot
    env.seed, env.offers, env._shown = 7, [], {}
    seen = []
    monkeypatch.setattr(rs3, "snapshot_of", lambda _cache: seen[-1])
    a, b = card(1, "j_ancient", 8), card(2, "j_popcorn", 5)
    for shop, pack, money, limit, phase, act in (([a], [], 6, 0, "shop", 0), ([a, b], [], -5, -20, "shop", 1),
                                                 ([], [card(3, "j_brainstorm", 10)], 0, 0, "pack_opening", 2)):
        seen.append(state(shop, pack, money, limit))
        env._offer(rw, phase, act)
    assert [[(c["key"], c["affordable"], c["taken"]) for c in o["cards"]] for o in env.offers] == [
        [("j_ancient", True, True)], [("j_popcorn", True, False)], [("j_brainstorm", True, True)]]
    env.offers, env._shown = [], {}
    seen.append(state([a], [], 6))
    env._offer(rw, "shop", 0)
    assert env.offers[0]["cards"][0]["affordable"] is False
