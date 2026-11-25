"""Round 33 Step 1 pure functions (scripts/round33_step1.py). Archive-backed tests skip when the C2-O archive is absent."""
from __future__ import annotations

import gzip
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round33_step1 as r33  # noqa: E402


def test_allocation_reproduces_the_frozen_list():
    rows = r33.allocation()
    assert len(rows) == 300
    assert hashlib.sha256(r33.allocation_text(rows).encode()).hexdigest() == r33.ALLOC_SHA256
    fit = [d for _, d, s in rows if s == "fit"]
    probe = [d for _, d, s in rows if s == "probe"]
    assert (len(fit), len(probe)) == (200, 100)
    assert fit[:5] == [939207, 939325, 939270, 939291, 939609]
    assert probe[:5] == [939463, 939736, 939026, 939540, 939199]
    assert r33.fit_deals() == fit


def test_allocation_refuses_a_changed_list(monkeypatch):
    monkeypatch.setattr(r33, "ALLOC_KEY", "round33-r-shadow-v2:{deal}")
    try:
        r33.checked_allocation()
    except SystemExit as e:
        assert "sha256" in str(e)
    else:
        raise AssertionError("a changed allocation was accepted")


def test_module_imports_no_engine():
    code = ("import sys; sys.path.insert(0, 'scripts'); import round33_step1; "
            "bad = [m for m in sys.modules if m.split('.')[0] in ('jackdaw', 'torch', 'sb3_contrib', "
            "'stable_baselines3', 'gymnasium', 'rust_scripted_shop', 'shop26_stage_c')]; print(bad); assert not bad")
    subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=True)


# ------------------------------------------------------------------------------------------------ archive reader
AGENT = "shop26c2p1_s1+ov2"
HAVE_ARCHIVE = (r33.ARCHIVE / "c2o_m1/ckpt").is_dir()
needs_archive = pytest.mark.skipif(not HAVE_ARCHIVE, reason=f"C2-O archive absent at {r33.ARCHIVE}")


def mini_game(deal: int, agent: str = AGENT) -> dict:
    return {"identity": {"model_sha256": r33.PINS[agent]}, "row": {"seed": deal, "blinds": deal % 7}}


def write_archive(root: Path, games_per_part: dict[int, list[int]], gz_parts=(), agent=AGENT, shard="c2o_m1"):
    d = root / shard / "ckpt"
    d.mkdir(parents=True, exist_ok=True)
    for k in range(8):
        text = "".join(json.dumps(mini_game(x, agent)) + "\n" for x in games_per_part.get(k, []))
        p = d / f"{agent}_AO1C_part{k}of8.jsonl"
        if k in gz_parts:
            with gzip.open(str(p) + ".gz", "wt") as f:
                f.write(text)
        else:
            p.write_text(text)
    return root


def test_reader_indexes_plain_and_gz_parts(tmp_path):
    root = write_archive(tmp_path, {0: [939000, 939001], 3: [939002], 7: [974000]}, gz_parts=(3, 7))
    idx = r33.index_copy(AGENT, root)
    assert sorted(idx) == [939000, 939001, 939002, 974000]
    assert json.loads(idx[939002])["row"]["blinds"] == 939002 % 7
    assert dict(r33.iter_copy(AGENT, root, deals=[939001])).keys() == {939001}


def test_reader_refuses_bad_archives(tmp_path):
    root = write_archive(tmp_path / "dup", {0: [939000], 1: [939000]})
    with pytest.raises(ValueError, match="twice"):
        r33.index_copy(AGENT, root)
    root = write_archive(tmp_path / "both", {0: [939000]})
    with gzip.open(root / "c2o_m1/ckpt" / f"{AGENT}_AO1C_part0of8.jsonl.gz", "wt") as f:
        f.write("")
    with pytest.raises(FileNotFoundError, match="part 0"):
        r33.index_copy(AGENT, root)
    root = write_archive(tmp_path / "gap", {0: [939000]})
    (root / "c2o_m1/ckpt" / f"{AGENT}_AO1C_part5of8.jsonl").unlink()
    with pytest.raises(FileNotFoundError, match="part 5"):
        r33.index_copy(AGENT, root)
    root = write_archive(tmp_path / "missing", {0: [939000]})
    with pytest.raises(ValueError, match="missing"):
        r33.index_copy(AGENT, root, deals=[939000, 939001])
    root = write_archive(tmp_path / "pin", {0: [939000]})
    (root / "c2o_m1/ckpt" / f"{AGENT}_AO1C_part1of8.jsonl").write_text(
        json.dumps(mini_game(939001, "shop26c2p1_s2+ov2")) + "\n")
    with pytest.raises(ValueError, match="pin"):
        r33.index_copy(AGENT, root)


def test_iter_run_names_copies_by_model_pin(tmp_path):
    (tmp_path / "ckpt").mkdir()
    (tmp_path / "ckpt/any_name.jsonl").write_text(
        json.dumps(mini_game(939000)) + "\n" + json.dumps(mini_game(939000, "shop26c2p2_s3+ov2")) + "\n")
    assert [(a, d) for a, d, _ in r33.iter_run(tmp_path)] == [(AGENT, 939000), ("shop26c2p2_s3+ov2", 939000)]
    (tmp_path / "ckpt/more.jsonl").write_text(json.dumps(mini_game(939000)) + "\n")
    with pytest.raises(ValueError, match="twice"):
        list(r33.iter_run(tmp_path))


def test_lineage():
    assert [r33.lineage(a) for a in r33.SLOT1] == ["s1", "s2", "s3"]
    assert r33.lineage("shop26c2p4_s2+ov2+shopAO1C") == "s2"
    assert sorted(r33.lineage(a) for a in r33.PINS) == ["s1"] * 5 + ["s2"] * 5 + ["s3"] * 5


def ev(action, dollars=30, phase="shop", rule="", set_=""):
    return {"seed": 939000, "ante": 0, "phase": phase, "action": action, "key": "", "set": set_, "cost": "",
            "dollars": dollars, "rule": rule}


def exit_game(visits: list[dict], events: list[dict], n_jokers: list[int]) -> dict:
    return {"row": {"seed": 939000, "visits": visits},
            "ao_log": [{"visit": v + 1, "n_jokers": n} for v, n in enumerate(n_jokers)], "events": events}


def test_archive_qualifying_filter():
    visits = [{"ante": a, "joker_buys": b} for a, b in [(3, 0), (4, 0), (4, 1), (5, 0), (6, 0), (6, 0), (7, 0)]]
    events = [ev("NextRound"),                                   # 1: ante 3
              ev("Reroll"), ev("NextRound"),                     # 2: qualifies
              ev("BuyCard", set_="Joker"), ev("NextRound"),      # 3: joker_buys 1
              ev("SellJoker", phase="pack_opening"), ev("NextRound"),   # 4: agent sale in a pack
              ev("NextRound", dollars=24),                       # 5: $24
              ev("NextRound"),                                   # 6: 4 jokers
              ev("NextRound")]                                   # 7: ante 7
    g = exit_game(visits, events, [5, 5, 5, 5, 5, 4, 5])
    assert r33.archive_qualifying(g) == [(2, 4)]
    g["events"][5] = ev("SellJoker", phase="pack_opening", rule="RAO")    # a scripted sale is not the agent's
    assert r33.archive_qualifying(g) == [(2, 4), (4, 5)]
    g["events"].pop()
    with pytest.raises(ValueError, match="visits"):
        r33.archive_qualifying(g)


# ------------------------------------------------------------------------------------------------ comparator
def toy_game() -> dict:
    """A small game line with the archive's shape: 3 blinds (2 beaten), 2 shop visits, NaN in a visit field."""
    nan = float("nan")
    visit = lambda a: {"ante": a, "joker_buys": 0, "valuation_seconds": 0.0, "decision_seconds": 0.0,  # noqa: E731
                       "best_vpd": nan}
    return {
        "thresholds": {"buy_bar": 0.01},
        "identity": {"model_sha256": r33.PINS[AGENT], "engine": {"wheel": "mac.whl"}, "flags": {"actions": 640},
                     "bell_guard": 1, "recorder": {"version": 1}, "ao": {"version": 1}, "obs": {"v": "v2"},
                     "s26c": {"config": {"mode": "rec"}, "thresholds": {"t": 1}, "code": {"a.py": "x"},
                              "deps": {"python": "3.13.1"}}},
        "row": {"seed": 939000, "blinds": 2, "steps": 20, "visits": [visit(1), visit(1)]},
        "events": [ev("BuyCard", set_="Joker"), ev("NextRound"), ev("Reroll"), ev("NextRound"), ev("BuyCard")],
        "blinds": [{"blind_no": b, "outcome": o} for b, o in [(1, "beaten"), (2, "beaten"), (3, "lost")]],
        "hands": [{"blind_no": b, "hand_no": h} for b, h in [(1, 1), (1, 2), (2, 1), (3, 1)]],
        "ao_log": [{"visit": 1, "n_jokers": 1, "swaps": 0}, {"visit": 2, "n_jokers": 2, "swaps": 1}],
        "c_acq": [{"seed": 939000, "key": "j_x"}],
        "seconds": 1.5,
    }


def twin(g: dict) -> dict:
    return json.loads(json.dumps(g))


def test_compare_equal_and_timing_only():
    g = toy_game()
    assert r33.compare(twin(g), g) == []                 # NaN survives the round trip
    n = twin(g)
    n["seconds"] = 9.0
    n["row"]["visits"][1]["decision_seconds"] = 3.0
    n["row"]["visits"][0]["valuation_seconds"] = 2.0
    assert r33.compare(n, g) == []


def test_compare_fails_on_archived_fields_and_streams():
    g = toy_game()
    for path, value in [(("row", "blinds"), 3), (("row", "steps"), 21), (("events", 2, "action"), "SellJoker"),
                        (("hands", 3, "hand_no"), 2), (("c_acq", 0, "key"), "j_y"),
                        (("row", "visits", 1, "joker_buys"), 1), (("ao_log", 0, "swaps"), 1)]:
        n = twin(g)
        x = n
        for p in path[:-1]:
            x = x[p]
        x[path[-1]] = value
        assert r33.compare(n, g), path
    n = twin(g)
    del n["c_acq"]
    assert r33.compare(n, g) == ["stream c_acq missing"]
    n = twin(g)
    del n["row"]["steps"]
    assert r33.compare(n, g) == ["row.steps differs"]
    n = twin(g)
    n["events"].append(ev("NextRound"))
    assert r33.compare(n, g)
    n = twin(g)
    n["row"]["visits"].pop()
    assert r33.compare(n, g)


def test_compare_ignores_new_streams_and_fields():
    g = toy_game()
    n = twin(g)
    n["rao_log"] = [{"outcome": "no_pass"}]
    n["r33_log"] = []
    n["row"]["rao_swaps"] = 0
    n["row"]["visits"][0]["new_field"] = 1
    n["identity"]["rao"] = {"version": 1}
    n["identity"]["s26c"]["r33"] = {"x": 1}
    assert r33.compare(n, g) == []


def test_compare_identity_keys():
    g = toy_game()
    for key in ("engine",):
        n = twin(g)
        n["identity"][key] = {"wheel": "linux.whl"}
        assert r33.compare(n, g) == []
    for key in ("code", "deps"):
        n = twin(g)
        n["identity"]["s26c"][key] = {"other": 1}
        assert r33.compare(n, g) == []
    for key in ("model_sha256", "flags", "bell_guard", "recorder", "ao", "obs"):
        n = twin(g)
        n["identity"][key] = "changed"
        assert r33.compare(n, g) == [f"identity.{key} differs"]
        assert r33.compare(n, g, r33.Cut(1, 1, 0)) == [f"identity.{key} differs"]
    for key in ("config", "thresholds"):
        n = twin(g)
        n["identity"]["s26c"][key] = "changed"
        assert r33.compare(n, g) == [f"identity.s26c.{key} differs"]
    n = twin(g)
    n["thresholds"]["buy_bar"] = 0.02
    assert r33.compare(n, g) == ["thresholds differs"]
    assert r33.compare(n, g, r33.Cut(1, 1, 0)) == ["thresholds differs"]


def test_prefix_keeps_exactly_the_cut():
    """Cut at the second shop (visit 2), with 3 events before the rule's events and blinds 1-2 done."""
    g = toy_game()
    cut = r33.Cut(events_before=3, visit=2, blinds_done=2)
    after = [("events", 3, "action"), ("ao_log", 1, "swaps"), ("row", "visits", 1, "joker_buys"),
             ("blinds", 2, "outcome"), ("hands", 3, "hand_no"), ("row", "blinds"), ("c_acq", 0, "key")]
    before = [("events", 2, "action"), ("ao_log", 0, "swaps"), ("row", "visits", 0, "joker_buys"),
              ("blinds", 1, "outcome"), ("hands", 2, "hand_no")]
    for path in after + before:
        n = twin(g)
        x = n
        for p in path[:-1]:
            x = x[p]
        x[path[-1]] = "changed"
        assert bool(r33.compare(n, g, cut)) == (path in before), path
    n = twin(g)
    n["events"] = n["events"][:3] + [ev("SellJoker", rule="RAO"), ev("BuyCard", rule="RAO")] + n["events"][3:]
    n["ao_log"].append({"visit": 3, "n_jokers": 5, "swaps": 0})
    n["blinds"].append({"blind_no": 4, "outcome": "beaten"})
    n["row"]["visits"].append({"ante": 2})
    del n["c_acq"]
    assert r33.compare(n, g, cut) == []
    with pytest.raises(ValueError):
        r33.compare(n, g, r33.Cut(-1, 2, 2))


def rao_row(outcome, eb=-1, visit=1, bd=0, **kw):
    return {"outcome": outcome, "events_before": eb, "visit": visit, "blinds_done": bd, **kw}


def test_first_scripted_event_b1():
    g = toy_game()
    g["rao_log"] = [rao_row("no_pass", 1), rao_row("free_slot", 3)]
    assert r33.first_scripted(g, "R") is None
    assert r33.identity_check(twin(g), toy_game(), "R") == []
    g["rao_log"].append(rao_row("swap", 3, visit=2, bd=2))
    g["events"][3:3] = [ev("SellJoker", rule="RAO"), ev("BuyCard", rule="RAO")]
    assert r33.first_scripted(g, "R") == r33.Cut(3, 2, 2)
    assert r33.identity_check(g, toy_game(), "R") == []
    assert r33.identity_check(g, toy_game(), "plain")      # the whole game differs
    bad = twin(g)
    bad["rao_log"][2]["events_before"] = 4
    with pytest.raises(ValueError, match="events_before"):
        r33.first_scripted(bad, "R")
    assert r33.identity_check(bad, toy_game(), "R")
    bad = twin(g)
    bad["rao_log"][2]["outcome"] = "no_pass"
    with pytest.raises(ValueError, match="no scripted row"):
        r33.first_scripted(bad, "R")


def test_first_scripted_event_b2():
    g = toy_game()
    rr = lambda kind, outcome, eb: {"kind": kind, "outcome": outcome, "events_before": eb, "visit": 2,  # noqa: E731
                                    "blinds_done": 2}
    g["rr_log"] = [rr("eval", "no_pass", 3)]
    assert r33.first_scripted(g, "RR") is None
    g["rr_log"] += [rr("reroll", "", 3), rr("eval", "swap", 3)]
    g["events"][3:3] = [ev("Reroll", rule="RR"), ev("SellJoker", rule="RAO"), ev("BuyCard", rule="RAO")]
    assert r33.first_scripted(g, "RR") == r33.Cut(3, 2, 2)
    g["rr_log"] = [rr("eval", "swap", 3)]
    g["events"].pop(3)
    assert r33.first_scripted(g, "RR") == r33.Cut(3, 2, 2)


def r33_row(outcome="no_pass", **kw) -> dict:
    """An r33_log row in the design's shape, defaulting to a qualifying, fully scored negative Ante 4 exit."""
    row = {"seed": 939000, "visit": 10, "ante": 4, "step": 50, "events_before": 20, "r_guard": 1, "dollars": 30,
           "n_jokers": 5, "agent_joker_sales": 0, "agent_joker_buys": 0, "qualifying": 1, "outcome": outcome,
           "current_attempt": 1, "current_fail": 0, "pairs_legal": 4, "eligible": 3, "preflight_fail": 0,
           "scorer_fail": 0, "degenerate": 0, "passing": 0, "scored": 3, "sell_sid": "", "sell_key": "",
           "buy_sid": "", "buy_key": "", "buy_slot": "", "pre_mask_ok": "", "post_policy_ok": "",
           "post_base_ok": "", "sale_action": "", "buy_action": "", "fully_scored_negative": 1, "receipt": "",
           "seconds": 0.1}
    if outcome == "swap":
        row.update(passing=1, sell_sid=54, sell_key="j_a", buy_sid=99, buy_key="j_b", buy_slot=0, pre_mask_ok=1,
                   post_policy_ok=1, post_base_ok=1, sale_action=300, buy_action=200, fully_scored_negative=0)
    row.update(kw)
    return row


def test_i3_sides():
    g = toy_game()
    g["r33_log"] = [r33_row("swap", visit=9, r_guard=0, sell_sid=1, buy_sid=2),    # decision exit: not R guard
                    r33_row("swap", visit=10, qualifying=0, agent_joker_buys=1),   # no eligibility filter
                    r33_row("swap", visit=11)]
    assert r33.a_first_pass(g) == (10, 54, 99)
    g["rao_log"] = [rao_row("no_pass", 1), rao_row("swap", 3, visit=10, bd=2, sell_sid="54", buy_sid="99")]
    g["events"][3:3] = [ev("SellJoker", rule="RAO"), ev("BuyCard", rule="RAO")]
    assert r33.b1_first_trade(g) == (10, 54, 99)


def test_i3_both_or_neither():
    keys = [(a, d) for a in r33.SLOT1 for d in r33.checked_allocation()]
    a_side = {k: None for k in keys}
    a_side[keys[5]] = (10, 54, 99)
    b1_side = dict(a_side)
    assert r33.i3(a_side, b1_side) == []
    b1_side[keys[5]] = (10, 54, 98)
    assert r33.i3(a_side, b1_side)
    b1_side[keys[5]] = None
    assert r33.i3(a_side, b1_side)
    b1_side = dict(a_side)
    b1_side[keys[7]] = (11, 1, 2)
    assert r33.i3(a_side, b1_side)
    b1_side = dict(a_side)
    del b1_side[keys[0]]
    assert "missing" in r33.i3(a_side, b1_side)[0]


# ------------------------------------------------------------------------------------------------ validity variant
def cell(rao_swaps=None, rr=None, agent_steps=90, rule_swaps=2) -> dict:
    """A one-game AO1C cell that passes shop26_stage_c.validity's other checks; R or RR fields on request."""
    import shop26_stage_c as s26c
    extra = 0
    row = {"seed": 939000, "won": 0, "masked_taken": 0, "dead_end": 0, "blinds": 2, "c_blinds_end": 2,
           "agent_steps": agent_steps, "rule_swaps": rule_swaps, "ao_firings": 1, "ao_changing_firings": 1,
           "ao_swaps": rule_swaps, "c_bp_acquired": 0, "c_bp_sold": 0, "c_bp_entries": 0, "c_bp_live_entries": 0,
           "c_opportunity": 0, "c_opportunity_fate": ""}
    if rao_swaps is not None:
        row["rao_swaps"] = rao_swaps
        extra = 2 * rao_swaps
    if rr is not None:
        row.update(rr_rerolls=rr[0], rr_swaps=rr[1], rr_steps=rr[0] + 2 * rr[1])
        extra = row["rr_steps"]
    steps = agent_steps + rule_swaps + extra
    row.update(steps=steps, engine_steps=steps)
    r = {"rows": [row], "game_end": [{"seed": 939000, "outcome": "lost", "steps": steps}],
         "blinds": [{"seed": 939000, "outcome": o} for o in ("beaten", "beaten", "lost")],
         "ao_log": [{"seed": 939000, "changed": 1, "swaps": rule_swaps}],
         "hands": [], "events": [], "hand_events": []}
    r.update({k: [] for k in s26c.COLUMNS})
    return r


def test_validity_variant():
    import shop26_stage_c as s26c
    plain = cell()
    assert s26c.validity(plain) == [] == r33.validity(plain, "plain")
    bad = cell()
    bad["rows"][0]["engine_steps"] += 1
    assert r33.validity(bad, "plain") == s26c.validity(bad) != []
    assert s26c.validity(bad)[0].startswith(r33.STAGE_C_STEPS + ":")      # the line the variant replaces
    r = cell(rao_swaps=1)
    assert s26c.validity(r) and r33.validity(r, "R") == []
    assert r33.validity(r, "RR")                                          # no rr_* fields
    del r["rows"][0]["rao_swaps"]
    assert r33.validity(r, "R")                                           # missing, not read as 0
    r = cell(rao_swaps=0)
    assert r33.validity(r, "R") == []
    r = cell(rr=(3, 1))
    assert s26c.validity(r) and r33.validity(r, "RR") == []
    r["rows"][0]["rr_steps"] += 1
    r["rows"][0]["steps"] = r["rows"][0]["engine_steps"] = r["game_end"][0]["steps"] = r["rows"][0]["steps"] + 1
    assert r33.validity(r, "RR")                                          # rr_steps != rr_rerolls + 2 rr_swaps
    r = cell(rao_swaps=1)
    r["game_end"][0]["steps"] -= 1
    assert r33.validity(r, "R")
    r = cell(rao_swaps=1)
    r["rows"][0]["masked_taken"] = 1
    assert [p for p in r33.validity(r, "R") if p.startswith("no masked action")]
    with pytest.raises(ValueError):
        r33.validity(r, "RAO")


@needs_archive
def test_compare_on_real_archive_games():
    split = r33.checked_allocation()
    games = dict(r33.iter_copy(AGENT, deals=list(split)[:5]))
    for d, g in games.items():
        assert r33.compare(twin(g), g) == [], d
        blinds = sum(b["outcome"] == "beaten" for b in g["blinds"])
        n = twin(g)
        n["row"]["blinds"] += 1
        assert r33.compare(n, g) == ["row.blinds differs"]
        assert r33.compare(n, g, r33.Cut(len(g["events"]) - 1, len(g["row"]["visits"]), blinds)) == []
    other = next(iter(r33.iter_copy("shop26c2p1_s2+ov2", deals=[d])))[1]
    assert r33.compare(other, g)


@needs_archive
def test_archive_reproduces_facts7_table():
    per = r33.archive_qualifying_all()
    assert len(per) == 900
    assert r33.qualifying_table(per, r33.checked_allocation()) == r33.FACTS7
    assert sum(bool(q) for q in per.values()) == r33.FACTS7_POOLED


@needs_archive
def test_reader_on_the_real_archive_slot1_copy():
    deals = [d for _, d, _ in r33.allocation()][:20]
    got = dict(r33.iter_copy(AGENT, deals=deals))
    assert sorted(got) == sorted(deals)
    assert all(g["identity"]["model_sha256"] == r33.PINS[AGENT] for g in got.values())
