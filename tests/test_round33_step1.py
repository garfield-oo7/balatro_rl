"""Round 33 Step 1 pure functions (scripts/round33_step1.py). Archive-backed tests skip when the C2-O archive is absent."""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import subprocess
import sys
from fractions import Fraction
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


#: the Stage C inventory entries of the synthetic archive a test wrote (`register`); empty: the real, pinned inventory
SYNTH_INVENTORY: dict[str, str] = {}
REAL_INVENTORY = r33.c2o_inventory


@pytest.fixture(autouse=True)
def synthetic_inventory(monkeypatch):
    """A test that writes a synthetic archive authenticates its reads against that archive's own inventory
    (`register`), never merged with the real one (the keys collide); every other test reads the real inventory."""
    SYNTH_INVENTORY.clear()
    monkeypatch.setattr(r33, "c2o_inventory", lambda: dict(SYNTH_INVENTORY) if SYNTH_INVENTORY else REAL_INVENTORY())


def register(root: Path) -> Path:
    """Record the archive under `root` as the Stage C inventory would list it: `./out/c2o/<shard>/ckpt/<name>.jsonl`
    -> sha256 of the decompressed bytes."""
    SYNTH_INVENTORY.clear()
    for p in sorted(Path(root).glob("c2o_m*/ckpt/*.jsonl*")):
        data = gzip.decompress(p.read_bytes()) if p.name.endswith(".gz") else p.read_bytes()
        SYNTH_INVENTORY[f"./out/c2o/{p.relative_to(root)}".removesuffix(".gz")] = hashlib.sha256(data).hexdigest()
    return root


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
    return register(root)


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
    with pytest.raises(SystemExit, match=re.escape(f"{AGENT}_AO1C_part0of8.jsonl")):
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
    register(root)
    with pytest.raises(ValueError, match="pin"):
        r33.index_copy(AGENT, root)


def test_inventory_is_the_pinned_stage_c_list(monkeypatch):
    """Amendment A1: the C2-O records of the committed Stage C inventory, 30 copies x 8 parts over four shards, read
    only when the file hashes to its pin."""
    inv = REAL_INVENTORY()
    assert len(inv) == 240 and all(k.startswith("./out/c2o/c2o_m") and k.endswith(".jsonl") for k in inv)
    assert [sum(k.startswith(f"./out/c2o/c2o_m{m}/") for k in inv) for m in (1, 2, 3, 4)] == [64, 64, 56, 56]
    monkeypatch.setattr(r33, "INVENTORY_SHA256", "0" * 64)
    with pytest.raises(SystemExit, match="pinned Stage C inventory"):
        REAL_INVENTORY.__wrapped__()


def test_reader_reads_only_the_inventory_parts(tmp_path):
    """A copy's parts must be exactly the inventory's parts for that copy (amendment A1): a part the inventory does
    not list, or a part it lists that the read does not find, refuses; a changed part refuses, naming it."""
    root = write_archive(tmp_path, {0: [939000], 1: [939001]})
    key = f"./out/c2o/c2o_m1/ckpt/{AGENT}_AO1C_part1of8.jsonl"
    sha = SYNTH_INVENTORY.pop(key)
    with pytest.raises(SystemExit, match=r"not listed \['\./out/c2o/c2o_m1/ckpt/.*part1of8\.jsonl'\], listed but not "
                                         r"read \[\]"):
        r33.index_copy(AGENT, root)
    SYNTH_INVENTORY[key] = sha
    SYNTH_INVENTORY[key.replace("c2o_m1", "c2o_m2")] = sha
    with pytest.raises(SystemExit, match=r"not listed \[\], listed but not read \['\./out/c2o/c2o_m2/ckpt/.*part1of8"):
        r33.index_copy(AGENT, root)
    register(root)
    assert sorted(r33.index_copy(AGENT, root)) == [939000, 939001]
    (root / f"c2o_m1/ckpt/{AGENT}_AO1C_part1of8.jsonl").write_text(json.dumps(mini_game(939002)) + "\n")
    with pytest.raises(SystemExit, match=r"part1of8\.jsonl: sha256 .* not the Stage C inventory"):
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
    assert r33.compare(n, g) == []


def test_visit_timing_dropped_only_when_zero_on_both_sides():
    """Sol r1 finding 9: section 4 drops the zero-valued visits[].valuation_seconds and decision_seconds; a nonzero
    value on either side is compared, in the whole game and in the prefix."""
    g = toy_game()
    for field in r33.VISIT_TIMING:
        n = twin(g)
        n["row"]["visits"][0][field] = 1.0
        assert r33.compare(n, g) == ["row.visits[0] differs"], field
        assert r33.compare(n, g, r33.Cut(3, 2, 2)) == ["row.visits[0] differs"], field
        assert r33.compare(g, n) == ["row.visits[0] differs"], field
        assert r33.compare(n, twin(n)) == []
        del n["row"]["visits"][0][field]
        assert r33.compare(n, g) == ["row.visits[0] differs"], field


@needs_archive
def test_visit_timing_on_a_real_game():
    """Sol r1 probe NONZERO_VISIT_TIMING: archived 939207 with one zero decision_seconds changed to 1."""
    arch = dict(r33.iter_copy(AGENT, deals=[939207]))[939207]
    assert arch["row"]["visits"][0]["decision_seconds"] == 0
    n = twin(arch)
    n["row"]["visits"][0]["decision_seconds"] = 1
    assert r33.compare(n, arch) == ["row.visits[0] differs"]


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


def scripted_toy(arm: str, **row) -> dict:
    """toy_game with a first scripted firing in visit 2's shop (3 events before it, blinds 1-2 beaten)."""
    g = toy_game()
    if arm == "R":
        g["rao_log"] = [dict(rao_row("swap", 3, visit=2, bd=2), **row)]
        g["events"][3:3] = [ev("SellJoker", rule="RAO"), ev("BuyCard", rule="RAO")]
    else:
        g["rr_log"] = [dict({"kind": "reroll", "outcome": "", "events_before": 3, "visit": 2, "blinds_done": 2}, **row)]
        g["events"][3:3] = [ev("Reroll", rule="RR")]
    return g


def test_prefix_cut_is_bound_to_the_first_scripted_firing():
    """Sol r1 finding 5: the cut's action, visit and completed-blind count must be the firing's own, derived from the
    new game's events (visit = 1 + NextRound events before the cut) and blinds (blinds 1..visit beaten before shop
    `visit`); a wrong boundary fails identity instead of shrinking the compared prefix."""
    arch = toy_game()
    for arm in ("R", "RR"):
        assert r33.identity_check(scripted_toy(arm), arch, arm) == []
    early = scripted_toy("R", visit=1, blinds_done=1)       # visit logged too early: visit 1's rows would drop out
    early["ao_log"][0]["swaps"] = 7
    early["row"]["visits"][0]["joker_buys"] = 7
    assert r33.identity_check(early, arch, "R")
    shifted = scripted_toy("R", blinds_done=1, step=1)      # blinds_done (with its step) one short: blind 2 drops out
    shifted["blinds"][1]["outcome"] = "changed"
    shifted["hands"][2]["hand_no"] = 9
    assert r33.identity_check(shifted, arch, "R")
    wrong = scripted_toy("R")                               # the event at the offset is the buy, not the sale
    wrong["events"].pop(3)
    wrong["events"].insert(5, ev("SellJoker", rule="RAO"))
    assert r33.identity_check(wrong, arch, "R")
    kind = scripted_toy("RR")                               # an RR reroll row whose event is a scripted sale
    kind["events"][3] = ev("SellJoker", rule="RAO")
    assert r33.identity_check(kind, arch, "RR")
    unbeaten = scripted_toy("R")                            # blind 2 lost, yet a shop follows it
    unbeaten["blinds"][1]["outcome"] = "lost"
    arch_lost = twin(arch)
    arch_lost["blinds"][1]["outcome"] = "lost"
    assert r33.identity_check(unbeaten, arch_lost, "R")


@needs_archive
def test_prefix_cut_blind_boundary_on_a_real_game():
    """Sol r1 probe BLIND_CUT: archived 939207 with a scripted sale at its first shop exit (visit 1, one blind done).
    With the firing's `blinds_done` set to 0, a changed blind 1 and one of its hands must still fail identity."""
    arch = dict(r33.iter_copy(AGENT, deals=[939207]))[939207]
    nr = next(i for i, e in enumerate(arch["events"]) if e["action"] == "NextRound")
    g = twin(arch)
    g["events"][nr:nr] = [ev("SellJoker", rule="RAO"), ev("BuyCard", rule="RAO")]
    g["rao_log"] = [rao_row("swap", nr, visit=1, bd=1, step=arch["ao_log"][0]["step"])]
    assert r33.identity_check(g, arch, "R") == []
    g["blinds"][0]["chips"] += 1
    g["hands"][0]["total"] += 1
    assert r33.identity_check(g, arch, "R")
    g["rao_log"][0]["blinds_done"] = 0
    assert r33.identity_check(g, arch, "R")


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
    if "current_mean" not in kw:      # the shadow's `current_mean`: R's current-board mean, "" when not scored
        scored_board = int(row["current_attempt"]) == 1 and int(row["current_fail"]) == 0
        row["current_mean"] = 0.75 if scored_board else ""
    return row


def test_i3_sides():
    g = toy_game()
    g["r33_log"] = [r33_row("swap", visit=9, r_guard=0, sell_sid=1, buy_sid=2),    # decision exit: not R guard
                    r33_row("swap", visit=10, qualifying=0, agent_joker_buys=1),   # no eligibility filter
                    r33_row("swap", visit=11)]
    assert r33.a_first_pass(g) == (10, 54, 99)
    g["rao_log"] = [rao_row("no_pass", 1), rao_row("swap", 3, visit=2, bd=2, sell_sid="54", buy_sid="99")]
    g["events"][3:3] = [ev("SellJoker", rule="RAO"), ev("BuyCard", rule="RAO")]
    assert r33.b1_first_trade(g) == (2, 54, 99)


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


# ------------------------------------------------------------------------------------------------ gates 1-2
def nonqual(**kw):
    return dict(qualifying=0, **kw)


def test_exit_predicates():
    assert r33.fully_scored_negative(r33_row())
    assert not r33.could_hide_positive(r33_row())
    for kw in [dict(current_attempt=0, eligible=0, scored=0, pairs_legal=0), dict(scored=2),
               dict(preflight_fail=1, scored=2), dict(degenerate=3, scored=0)]:
        assert not r33.fully_scored_negative(r33_row(**kw)), kw
    hide = [r33_row("current_fail", current_fail=1, eligible=3, scored=0), r33_row(preflight_fail=1, scored=2),
            r33_row(scorer_fail=1, scored=2)]
    assert all(r33.could_hide_positive(r) for r in hide)
    for outcome in ("free_slot", "no_offer", "hidden", "stone"):
        r = r33_row(outcome, current_attempt=0, eligible=0, scored=0, pairs_legal=0)
        assert not r33.could_hide_positive(r) and not r33.fully_scored_negative(r)
    assert not r33.could_hide_positive(r33_row(current_attempt=0, eligible=0, scored=0))
    assert not r33.could_hide_positive(r33_row("swap", preflight_fail=1, scored=2))


def test_check_r33_row_refuses_untrusted_rows():
    r33.check_r33_row(r33_row())
    r33.check_r33_row(r33_row("swap"))
    for bad in [r33_row(qualifying=0), r33_row(dollars=24), r33_row(fully_scored_negative=0),
                r33_row(scored=2), r33_row("swap", post_policy_ok=0), r33_row("swap", pre_mask_ok=""),
                r33_row("maybe"), r33_row(ante=7, qualifying=0, fully_scored_negative=1)]:
        with pytest.raises(ValueError):
            r33.check_r33_row(bad)


def test_classify():
    c = r33.classify([r33_row("swap", visit=8, **nonqual(agent_joker_buys=1)), r33_row(visit=9),
                      r33_row("swap", visit=10)])
    assert (c.status, c.exit["visit"], c.first_pass_qualifying) == ("positive", 10, False)
    c = r33.classify([r33_row(preflight_fail=1, scored=2, fully_scored_negative=0), r33_row("swap", visit=11)])
    assert c.status == "positive" and c.first_pass_qualifying is True
    c = r33.classify([r33_row(visit=9), r33_row(visit=10, scorer_fail=1, scored=2, fully_scored_negative=0)])
    assert (c.status, c.exit) == ("unresolved", None)
    c = r33.classify([r33_row(visit=9), r33_row(visit=10), r33_row(visit=11)])
    assert (c.status, c.exit["visit"]) == ("negative", 9)
    c = r33.classify([r33_row(visit=9, **nonqual(n_jokers=4)),
                      r33_row("swap", visit=20, ante=7, r_guard=0, **nonqual())])
    assert (c.status, c.first_pass_qualifying) == ("none", False)
    c = r33.classify([r33_row(visit=9), r33_row(visit=10, degenerate=3, scored=0, fully_scored_negative=0,
                                                current_mean=0.0)])
    assert c.status == "none"                       # degenerate: hides no pass, blocks the negative
    assert r33.classify([]).status == "none"
    with pytest.raises(ValueError):
        r33.classify([r33_row("swap", post_base_ok=0)])


REFUSED = [r33_row(outcome, current_attempt=0, eligible=0, scored=0, pairs_legal=0, fully_scored_negative=0)
           for outcome in ("free_slot", "no_offer", "hidden", "stone", "no_pass")]   # R answered before any scoring


def test_q2_any_unscored_qualifying_exit_blocks_the_negative():
    """Sol r1 probe ELIGIBLE / UNSCORED: frozen Q2, "a copy-deal with any unscored qualifying exit never counts". A
    qualifying R refusal before scoring hides no pass (not U) but still keeps the copy-deal from N, before or after the
    fully scored exit; with 14 other confirmed s1 probe negatives that copy-deal must not lift N[s1,probe] to 15."""
    for refused in REFUSED:
        for rows in ([dict(refused, visit=9), r33_row(visit=10)], [r33_row(visit=9), dict(refused, visit=10)]):
            assert r33.classify(rows).status == "none", (refused["outcome"], rows[0]["visit"])
    cells = {("s1", "probe"): {"negative": 14}}
    classes = fake_classes(cells)
    split = r33.checked_allocation()
    key = next(k for k, c in classes.items() if k[0] == AGENT and split[k[1]] == "probe" and c.status == "none")
    classes[key] = r33.classify([dict(REFUSED[1], visit=9), r33_row(visit=10)])
    assert ("N[s1,probe]", 14, 15, "stop") in r33.gates_12(classes, [])["gate1_negatives"]


#: the row replacement_rule.evaluate writes for one eligible pair on a finite all-zero current board (mean <= 0):
#: the pair is `degenerate`, never `scorer_fail` (tests/test_shop21.py, "finite mean(old) <= 0")
DEGENERATE = r33_row(eligible=1, scored=0, degenerate=1, fully_scored_negative=0, current_mean=0.0)


def test_degenerate_exit_hides_no_pass_but_blocks_the_negative():
    """Sol r1 probe DEGENERATE_RULE: a finite nonpositive current mean means no pair at that exit can pass R's
    relative-margin test, so the exit is not U (with P = 263 and no other U, gate 2 is a definite stop). It is not
    fully scored, so it still keeps the copy-deal out of N. The same holds for a pre-flight or scorer failure at that
    exit: had it scored, it would have been degenerate too."""
    mixed = r33_row(eligible=3, scored=0, degenerate=1, preflight_fail=1, scorer_fail=1, fully_scored_negative=0,
                    current_mean=0.0)
    for exit_ in (DEGENERATE, mixed):
        assert not r33.could_hide_positive(exit_)
        assert r33.classify([exit_]).status == "none"
        assert r33.classify([r33_row(visit=9), dict(exit_, visit=10)]).status == "none"
    assert r33.classify([DEGENERATE, r33_row("current_fail", visit=11, current_fail=1, scored=0, degenerate=0,
                                             fully_scored_negative=0)]).status == "unresolved"
    classes = fake_classes({("s1", "fit"): {"positive": 88}, ("s2", "fit"): {"positive": 88},
                            ("s3", "fit"): {"positive": 87}})
    key = next(k for k, c in classes.items() if c.status == "none")
    classes[key] = r33.classify([DEGENERATE])
    assert r33.gates_12(classes, [])["gate2"] == ("P", 263, 0, 264, "stop")


def test_degenerate_rule_reads_the_current_mean():
    """Sol r2 probe DEGENERATE_RULE (finding 9; Interface v2 C): on a finite current board with mean 0, R's relative
    margin cannot pass, so the exit hides no positive whatever its candidates did. With all five pre-flights forced to
    fail there is no degenerate pair, yet the exit must stay out of U (and out of N): at P = 263 and no other U, gate 2
    is a stop, not unresolved. The same failures on a positive current board are real unresolved scoring."""
    forced = r33_row(eligible=5, pairs_legal=5, scored=0, preflight_fail=5, degenerate=0, fully_scored_negative=0,
                     current_mean=0.0)
    scorer = dict(forced, preflight_fail=0, scorer_fail=5)
    for exit_ in (forced, scorer, r33_row(eligible=5, pairs_legal=5, scored=0, degenerate=5, fully_scored_negative=0,
                                          current_mean=-0.5)):
        assert not r33.could_hide_positive(exit_)
        assert r33.classify([exit_]).status == "none"
        assert r33.classify([r33_row(visit=9), dict(exit_, visit=10)]).status == "none"
    classes = fake_classes({("s1", "fit"): {"positive": 88}, ("s2", "fit"): {"positive": 88},
                            ("s3", "fit"): {"positive": 87}})
    key = next(k for k, c in classes.items() if c.status == "none")
    classes[key] = r33.classify([forced])
    assert r33.gates_12(classes, [])["gate2"] == ("P", 263, 0, 264, "stop")
    for hides in (dict(forced, current_mean=0.5), dict(scorer, current_mean=1e-9)):
        assert r33.could_hide_positive(hides) and r33.classify([hides]).status == "unresolved"
    classes[key] = r33.classify([dict(forced, current_mean=0.5)])
    assert r33.gates_12(classes, [])["gate2"] == ("P", 263, 1, 264, "unresolved")


def test_r33_row_needs_its_current_mean():
    """Interface v2 C: a row without `current_mean`, or one whose `current_mean` disagrees with its own fields, is
    refused; so is a scored board whose eligible pairs are not all accounted for (the rule "U only when ..." has no
    defensive clause for them)."""
    no_key = r33_row()
    del no_key["current_mean"]
    unscored = r33_row(current_attempt=0, eligible=0, scored=0, pairs_legal=0, fully_scored_negative=0)
    cfail = r33_row("current_fail", current_fail=1, scored=0, fully_scored_negative=0)
    for ok in (r33_row(), r33_row("swap"), unscored, cfail, r33_row(current_mean=3),
               r33_row(eligible=2, scored=0, degenerate=2, fully_scored_negative=0, current_mean=0.0)):
        r33.check_r33_row(ok)
    for bad in [no_key, r33_row(current_mean=""), dict(unscored, current_mean=0.0), dict(cfail, current_mean=1.0),
                r33_row(current_mean=True), r33_row(current_mean="0.75"), r33_row(current_mean=float("nan")),
                r33_row(current_mean=float("inf")), r33_row("swap", current_mean=0.0),
                r33_row("swap", current_mean=-1.0), r33_row(scored=2, fully_scored_negative=0),
                r33_row(eligible=3, scored=0, degenerate=3, fully_scored_negative=0),
                r33_row(eligible=3, scored=3, current_mean=0.0, fully_scored_negative=0),
                r33_row(current_attempt=0, current_mean=""), dict(cfail, current_fail=2),
                r33_row(current_attempt=2, current_mean=""), dict(unscored, current_fail=1, outcome="current_fail")]:
        with pytest.raises(ValueError):
            r33.check_r33_row(bad)


def test_floor_table():
    assert r33.floor(264, 0, 264) == "pass"
    assert r33.floor(263, 0, 264) == "stop"
    assert r33.floor(200, 63, 264) == "stop"
    assert r33.floor(200, 64, 264) == "unresolved"
    assert r33.floor(263, 500, 264) == "unresolved"
    assert r33.worst(["pass", "unresolved", "pass"]) == "unresolved"
    assert r33.worst(["unresolved", "stop"]) == "stop"


def fake_classes(per_cell: dict[tuple[str, str], dict[str, int]]) -> dict:
    """900 copy-deals with the given status counts per (lineage, split); the rest 'none'."""
    split = r33.checked_allocation()
    out = {}
    for agent in r33.SLOT1:
        for s in ("fit", "probe"):
            deals = [d for d in split if split[d] == s]
            statuses = [st for st, k in per_cell.get((r33.lineage(agent), s), {}).items() for _ in range(k)]
            statuses += ["none"] * (len(deals) - len(statuses))
            for d, st in zip(deals, statuses):
                out[(agent, d)] = r33.CopyDeal(st, None, None)
    return out


def test_gates_12():
    cell = {"fit": {"positive": 70, "unresolved": 2}, "probe": {"positive": 20, "negative": 15, "unresolved": 1}}
    g = r33.gates_12(fake_classes({(lin, s): v for lin in r33.LINEAGES for s, v in cell.items()}), [])
    assert (g["P"], g["U"]) == (270, 9)
    assert g["gate1"] == "pass" and g["gate2"] == ("P", 270, 9, 264, "pass")
    cell["fit"]["positive"] = 66                    # P 258, U 9: 258 + 9 >= 264, unresolved
    g = r33.gates_12(fake_classes({(lin, s): v for lin in r33.LINEAGES for s, v in cell.items()}), [])
    assert g["gate2"][-1] == "unresolved" and g["gate1"] == "pass"
    cells = {(lin, s): dict(v) for lin in r33.LINEAGES for s, v in cell.items()}
    cells[("s2", "probe")]["negative"] = 14        # N compared with 15 directly, U never borrowed
    cells[("s2", "probe")]["unresolved"] = 50
    g = r33.gates_12(fake_classes(cells), [])
    assert g["gate1"] == "stop" and ("N[s2,probe]", 14, 15, "stop") in g["gate1_negatives"]
    cells = {(lin, s): dict(v) for lin in r33.LINEAGES for s, v in cell.items()}
    cells[("s3", "fit")] = {"positive": 29, "unresolved": 1}
    g = r33.gates_12(fake_classes(cells), [])
    assert ("P[s3,fit]", 29, 1, 30, "unresolved") in g["gate1_floors"] and g["gate1"] == "unresolved"
    cells[("s3", "fit")] = {"positive": 28, "unresolved": 1}
    assert r33.gates_12(fake_classes(cells), [])["gate1"] == "stop"
    partial = fake_classes(cells)
    partial.pop(next(iter(partial)))
    with pytest.raises(ValueError, match="900"):
        r33.gates_12(partial, [])


def test_qualifying_cross_check():
    key = (AGENT, 939207)
    rows = [r33_row(visit=10, ante=4), r33_row(visit=11, ante=5, **nonqual(dollars=3))]
    assert r33.qualifying_cross_check({key: rows}, {key: [(10, 4)]}) == []
    assert r33.qualifying_cross_check({key: rows}, {key: [(10, 4), (11, 5)]})
    assert r33.qualifying_cross_check({key: rows}, {})


# ------------------------------------------------------------------------------------------------ gate 3
def test_t12_quantile():
    import math
    nu = 12
    c = math.gamma((nu + 1) / 2) / (math.sqrt(nu * math.pi) * math.gamma(nu / 2))
    pdf = lambda x: c * (1 + x * x / nu) ** (-(nu + 1) / 2)  # noqa: E731
    n, b = 20000, r33.T12_975
    h = b / n
    area = h / 3 * (pdf(0) + pdf(b) + sum((4 if i % 2 else 2) * pdf(i * h) for i in range(1, n)))
    assert abs(0.5 + area - 0.975) < 2e-6


def test_within_lineage_reproduces_c2o_spread():
    import csv
    sums: dict[str, list[int]] = {}
    with open(ROOT / "data/jackdaw_0.2.3/shop26c/C2O/per_seed.csv") as f:
        for row in csv.DictReader(f):
            if row["agent"].startswith("shop26c2p") and 939000 <= int(row["seed"]) <= 939999:
                sums.setdefault(row["agent"], []).append(int(row["blinds"]))
    assert len(sums) == 15 and all(len(v) == 1000 for v in sums.values())
    means, pooled, sd, df = r33.within_lineage({a: sum(v) / len(v) for a, v in sums.items()})
    assert (round(pooled, 4), round(sd, 4), df) == (14.7228, 0.2283, 12)


def blinds_side(shift: dict[str, float]) -> dict[str, dict[int, int]]:
    """Per pinned copy: deal -> blinds, with copy a's blinds raised by 1 on the first round(1000 * shift[a]) deals."""
    out = {}
    for a in r33.PINS:
        k = round(1000 * shift.get(a, 0))
        out[a] = {d: 10 + (d % 3) + (1 if d - 939000 < k else 0) for d in r33.B1_DEALS}
    return out


def test_gate3():
    c2o = blinds_side({})
    effects = {a: 0.2 + 0.02 * i for i, a in enumerate(r33.PINS)}      # D_c from 0.20 to 0.48
    g = r33.gate3(blinds_side(effects), c2o, [])
    d_c = {a: round(1000 * v) / 1000 for a, v in effects.items()}
    assert g["D_c"] == pytest.approx(d_c)
    lm = {lin: sum(v for a, v in d_c.items() if r33.lineage(a) == lin) / 5 for lin in r33.LINEAGES}
    s_w = (sum((v - lm[r33.lineage(a)]) ** 2 for a, v in d_c.items()) / 12) ** 0.5
    assert g["D"] == pytest.approx(sum(d_c.values()) / 15) == pytest.approx(sum(lm.values()) / 3)
    assert (g["s_w"], g["SE"], g["df"]) == (pytest.approx(s_w), pytest.approx(s_w / 15 ** 0.5), 12)
    assert g["ci95"] == pytest.approx((g["D"] - 2.1788 * g["SE"], g["D"] + 2.1788 * g["SE"]))
    assert g["result"] == "pass"
    assert r33.gate3(blinds_side({a: 0.239 for a in r33.PINS}), c2o, [])["result"] == "stop"
    assert r33.gate3(blinds_side({a: 0.24 for a in r33.PINS}), c2o, [])["result"] == "pass"
    assert r33.gate3(blinds_side(effects), c2o, ["b1 not certified"])["result"] == "unresolved"
    short = blinds_side(effects)
    short[AGENT].pop(939999)
    assert r33.gate3(short, c2o, [])["result"] == "unresolved"
    short = blinds_side(effects)
    short.pop(AGENT)
    assert r33.gate3(short, c2o, [])["result"] == "unresolved"
    assert r33.conflict("stop", Fraction(317, 1000)) and r33.conflict("unresolved", Fraction(2, 5))
    assert not r33.conflict("stop", Fraction(316, 1000)) and not r33.conflict("pass", Fraction(1, 2))
    assert not r33.conflict("stop", None)


def counts_side(counts: list[int]) -> dict[str, dict[int, int]]:
    """Per pinned copy (PINS order): deal -> blinds, raised by 1 on the copy's first counts[i] deals."""
    return {a: {d: 10 + (d % 3) + (d - 939000 < k) for d in r33.B1_DEALS} for a, k in zip(r33.PINS, counts)}


def test_gate3_decides_on_the_exact_paired_effect():
    """Sol r1 probe EXACT_INTEGER_BOUNDARY: 3,600 paired blinds over 15,000 games is exactly +0.24 (pass), and 4,755
    is exactly +0.317 (the conflict line), although the float lineage means land just below both."""
    c2o = counts_side([0] * 15)
    g = r33.gate3(counts_side([156, 288, 295, 180, 332, 244, 199, 175, 314, 163, 241, 140, 335, 292, 246]), c2o, [])
    assert g["D"] == Fraction(6, 25) and g["result"] == "pass"
    g = r33.gate3(counts_side([305, 227, 386, 282, 398, 236, 389, 411, 173, 288, 411, 200, 366, 185, 498]), c2o, [])
    assert g["D"] == Fraction(317, 1000) and g["result"] == "pass"
    assert r33.conflict("stop", g["D"]) and r33.conflict("unresolved", g["D"])


# ------------------------------------------------------------------------------------------------ I0 game choice
def test_i0_features():
    g = toy_game()
    assert r33.i0_features(g) == {"agent_buy", "agent_reroll", "ao_swap"}
    g["events"].append(ev("SellJoker", phase="pack_opening"))
    g["events"][0]["rule"] = "RAO"
    g["ao_log"][1]["swaps"] = 0
    assert r33.i0_features(g) == {"agent_sale", "agent_reroll"}


def test_i0_games_rule():
    fit = r33.fit_deals()
    full = set(r33.I0_FEATURES)
    feats = {(a, d): set() for a in r33.SLOT1 for d in fit}
    for a in r33.SLOT1:
        feats[(a, fit[0])] = full                      # s1: first 8 cover everything
    feats[(r33.SLOT1[1], fit[0])] = {"agent_buy", "agent_reroll"}
    feats[(r33.SLOT1[1], fit[3])] = {"agent_buy"}
    feats[(r33.SLOT1[1], fit[12])] = {"agent_sale"}
    feats[(r33.SLOT1[1], fit[30])] = {"ao_swap", "agent_sale"}
    rows = r33.i0_games(feats, fit)
    assert len(rows) == 60 and [r[0] for r in rows] == list(range(60))
    base = {a: [d for _, x, d, p in rows if x == a and p == "base"] for a in r33.SLOT1}
    assert base[r33.SLOT1[0]] == base[r33.SLOT1[2]] == fit[:8]
    assert base[r33.SLOT1[1]] == [fit[i] for i in (0, 1, 2, 3, 4, 5, 12, 30)]
    ext = [(a, d) for _, a, d, p in rows if p == "ext"]
    assert ext[:4] == [(r33.SLOT1[1], fit[6]), (r33.SLOT1[1], fit[7]), (r33.SLOT1[0], fit[8]), (r33.SLOT1[1], fit[8])]
    assert len(set(ext)) == 36 and not set(ext) & {(a, d) for a in base for d in base[a]}
    feats[(r33.SLOT1[2], fit[0])] = {"agent_buy"}
    with pytest.raises(ValueError, match="cover only"):
        r33.i0_games(feats, fit)


@needs_archive
def test_i0_list_is_pinned():
    rows = r33.i0_from_archive()
    assert hashlib.sha256(r33.i0_text(rows).encode()).hexdigest() == r33.I0_SHA256
    assert sum(p == "base" for *_, p in rows) == 24 and len(rows) == 60


# ------------------------------------------------------------------------------------------------ CLI
def run_cli(*args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "scripts/round33_step1.py"), *args], cwd=ROOT,
                          capture_output=True, text=True)


def test_cli_allocation(tmp_path):
    p = run_cli("allocation", "--out", str(tmp_path / "a.tsv"))
    assert p.returncode == 0 and r33.ALLOC_SHA256 in p.stdout
    assert hashlib.sha256((tmp_path / "a.tsv").read_bytes()).hexdigest() == r33.ALLOC_SHA256


@needs_archive
def test_cli_archive_check_and_i0():
    p = run_cli("archive-check")
    assert p.returncode == 0 and "787" in p.stdout and "DIFFERS" not in p.stdout
    p = run_cli("i0-games")
    assert p.returncode == 0 and r33.I0_SHA256 in p.stdout


@needs_archive
def test_cli_compare(tmp_path):
    (tmp_path / "ckpt").mkdir()
    games = [g for _, g in r33.iter_copy(AGENT, deals=[939207, 939325, 939270])]
    games[2]["row"]["blinds"] += 1
    (tmp_path / "ckpt/x.jsonl").write_text("".join(json.dumps(g) + "\n" for g in games))
    other = next(iter(r33.iter_copy("shop26c2p1_s2+ov2", deals=[939207])))[1]
    (tmp_path / "ckpt/y.jsonl").write_text(json.dumps(other) + "\n")
    p = run_cli("compare", str(tmp_path), "--check", "I1", "--diagnostic")
    assert p.returncode == 1 and "row.blinds differs" in p.stdout, p.stdout + p.stderr
    assert f"{AGENT}: 2 of 3 games equal" in p.stdout and "shop26c2p1_s2+ov2: 1 of 1 games equal" in p.stdout
    assert "I1: 3 of 4 games equal" in p.stdout and p.stdout.count(r33.DIAGNOSTIC) == 2
    assert not r33.verdict_path(tmp_path, "I1").exists()


@needs_archive
def test_cli_gates_end_to_end(tmp_path, monkeypatch, capsys):
    """(a): r33_log rows built from the archive's own exits (a pass at the first qualifying exit when deal % 4 == 0,
    else fully scored negatives); b1: C2-O blinds + 1 on deals with deal % 4 == 0 (D = +0.25 on every copy)."""
    import csv
    stub_certify(monkeypatch)
    split = r33.checked_allocation()
    a_games, expect_p = [], 0
    for agent in r33.SLOT1:
        for d, g in r33.iter_copy(agent, deals=split):
            rows, passed = [], False
            for x in r33.archive_exits(g):
                if x["ante"] < 4:
                    continue
                q = r33.is_qualifying(x)
                swap = q and d % 4 == 0 and not passed
                passed |= swap
                rows.append(r33_row("swap" if swap else "no_pass", **x, qualifying=int(q),
                                    r_guard=int(x["ante"] <= 6)))
            expect_p += passed
            a_games.append({"identity": {"model_sha256": r33.PINS[agent]}, "row": {"seed": d}, "r33_log": rows})
    blinds = {}
    with open(ROOT / "data/jackdaw_0.2.3/shop26c/C2O/per_seed.csv") as f:
        for row in csv.DictReader(f):
            if row["agent"].startswith("shop26c2p") and 939000 <= int(row["seed"]) <= 939999:
                blinds[(row["agent"].removesuffix("+shopAO1C"), int(row["seed"]))] = int(row["blinds"])
    a_out, b1_out = tmp_path / "a", tmp_path / "b1"
    finish(a_out, "a", a_games)
    finish(b1_out, "b1", [{"identity": {"model_sha256": r33.PINS[a]}, "row": {"seed": d, "blinds": b + (d % 4 == 0)}}
                          for (a, d), b in blinds.items()])
    for out in (a_out, b1_out):
        (out / "done.json").rename(out / "done.later")
    # Sol r1 probe NO_ADMISSION_ARTIFACTS: complete data without certification or identity verdicts never passes, and
    # uncertified records are not read
    code, out = gates_out(capsys, a_out, b1_out, r33.ARCHIVE)
    assert code == 1 and "gate 1: unresolved" in out and "gate 3: unresolved" in out, out
    assert "gate 2: P = - (U -) against 264: unresolved" in out and "not certified" in out, out
    # the same outputs read as a diagnostic: the arithmetic, labelled
    assert r33.main(["gates", str(a_out), str(b1_out), "--diagnostic"]) == 0
    out = capsys.readouterr().out
    assert out.count("DIAGNOSTIC, NOT A VERDICT") == 2 and f"gate 2: P = {expect_p} (U 0)" in out, out
    assert "gate 3: D = +0.2500 (exact 1/4) against +0.24: pass" in out
    # certified outputs with passing verdicts bound to those checkpoints and the archive files
    for o in (a_out, b1_out):
        (o / "done.later").rename(o / "done.json")
    bound_verdict(a_out, "I1", _archive_sha(r33.ARCHIVE, r33.SLOT1))
    bound_verdict(b1_out, "I2", _archive_sha(r33.ARCHIVE, r33.PINS))
    bound_verdict(b1_out, "I3", None, a_out)
    code, out = gates_out(capsys, a_out, b1_out, r33.ARCHIVE)
    assert code == 0, out
    assert "cross-check against the archive: equal" in out and "DIAGNOSTIC" not in out
    assert f"gate 2: P = {expect_p} (U 0)" in out and _archive_sha(r33.ARCHIVE, r33.PINS) in out
    assert "gate 3: D = +0.2500 (exact 1/4) against +0.24: pass" in out and "s_w 0.0000" in out


# ------------------------------------------------------------------------------------------------ evidence (r2 finding 1)
def patch_json(path: Path, **kw) -> None:
    d = json.loads(path.read_text())
    d.update(kw)
    path.write_text(json.dumps(d))


def _sha_map(files: dict[str, bytes]) -> dict[str, str]:
    return {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}


def _set_sha(m: dict[str, str]) -> str:
    """Interface v2 A/B: sha256 of the sorted "<name>\\t<sha256>\\n" lines."""
    return hashlib.sha256("".join(f"{k}\t{v}\n" for k, v in sorted(m.items())).encode()).hexdigest()


def _archive_sha(root: Path, agents) -> str:
    """Interface v2 B's archive_sha256 over the part files of `agents` (path relative to the archive root, without
    .gz: sha256 of the decompressed bytes)."""
    m = {}
    for p in sorted(root.rglob("*.jsonl*")):
        if any(p.name.startswith(f"{a}_AO1C_part") for a in agents):
            data = gzip.decompress(p.read_bytes()) if p.name.endswith(".gz") else p.read_bytes()
            m[str(p.relative_to(root)).removesuffix(".gz")] = hashlib.sha256(data).hexdigest()
    return _set_sha(m)


def finish(out: Path, kind: str, games: list[dict], parts: int = 2) -> dict:
    """OUT as the driver finishes it (Interface v2 A): checkpoint files, results.json, manifest.json, OUT.exit 0, and
    done.json binding the manifest, the results and every checkpoint file (`ckpt_sha256`, `ckpt_set_sha256`)."""
    (out / "ckpt").mkdir(parents=True, exist_ok=True)
    files = {f"{kind}_part{k}of{parts}.jsonl": "".join(json.dumps(g) + "\n" for g in games[k::parts]).encode()
             for k in range(parts)}
    for name, data in files.items():
        (out / "ckpt" / name).write_bytes(data)
    (out / "results.json").write_text(json.dumps({"kind": kind, "results": []}))
    arm = {"a": "SHAO1C", "b1": "RAO1C", "b2": "RR78AO1C", "I0": "AO1C"}[kind]
    (out / "manifest.json").write_text(json.dumps({"kind": kind, "arm": arm}))
    Path(f"{out}.exit").write_text("0\n")
    ck = _sha_map(files)
    done = {"kind": kind, "arm": arm, "validity": [], "ao_check": "pass",
            "results_sha256": hashlib.sha256((out / "results.json").read_bytes()).hexdigest(),
            "manifest_sha256": hashlib.sha256((out / "manifest.json").read_bytes()).hexdigest(),
            "ckpt_sha256": ck, "ckpt_set_sha256": _set_sha(ck)}
    (out / "done.json").write_text(json.dumps(done))
    return done


def bound_verdict(out: Path, check: str, archive: str | None, a_out: Path | None = None) -> None:
    """A passing verdict next to OUT bound to OUT's certified checkpoints and the archive digest (and the r1 fields)."""
    keys = r33.roster(check)
    done = json.loads((out / "done.json").read_text())
    v = {"check": check, "out": str(out), "pass": True, "roster_sha256": r33.roster_sha256(keys), "n": len(keys),
         "equal": len(keys), "failures": [], "ckpt_set_sha256": done["ckpt_set_sha256"],
         "results_sha256": hashlib.sha256((out / "results.json").read_bytes()).hexdigest()}
    if archive is not None:
        v["archive_sha256"] = archive
    if a_out is not None:
        v.update(a_out=str(a_out), a_ckpt_set_sha256=json.loads((a_out / "done.json").read_text())["ckpt_set_sha256"],
                 a_results_sha256=hashlib.sha256((a_out / "results.json").read_bytes()).hexdigest())
    r33.verdict_path(out, check).write_text(json.dumps(v))


B1_PLUS = 240     # b1 blinds exceed the archive's by 1 on this many deals of every copy: D = 240/1000 = 6/25


def r2_fixture(tmp_path: Path) -> tuple[Path, Path, Path]:
    """Sol r2 probes CKPT_SWAP_WITH_SAME_HASH and GATE_CERTIFIER_MISMATCH: a synthetic C2-O archive of the 15 copies on
    939000-939999; a complete (a) (900 games, no exits) and a complete b1 (15,000 games, D = 6/25 exactly), each
    finished by the driver, with passing I1, I2 and I3 verdicts bound to those checkpoints and archive files."""
    root = tmp_path / "arch"
    for agent in r33.PINS:
        d = root / "c2o_m1/ckpt"
        d.mkdir(parents=True, exist_ok=True)
        for k in range(8):
            (d / f"{agent}_AO1C_part{k}of8.jsonl").write_text("".join(
                json.dumps({"identity": {"model_sha256": r33.PINS[agent]},
                            "row": {"seed": x, "blinds": x % 7, "visits": []}, "events": [], "ao_log": []}) + "\n"
                for x in range(939000 + 125 * k, 939125 + 125 * k)))
    register(root)
    a_out, b1_out = tmp_path / "a", tmp_path / "b1"
    finish(a_out, "a", [{"identity": {"model_sha256": r33.PINS[a]}, "row": {"seed": d}, "r33_log": []}
                        for a, d in r33.roster("I1")])
    finish(b1_out, "b1", [{"identity": {"model_sha256": r33.PINS[a]},
                           "row": {"seed": d, "blinds": d % 7 + (d - 939000 < B1_PLUS)}} for a, d in r33.roster("I2")])
    bound_verdict(a_out, "I1", _archive_sha(root, r33.SLOT1))
    bound_verdict(b1_out, "I2", _archive_sha(root, r33.PINS))
    bound_verdict(b1_out, "I3", None, a_out)
    return root, a_out, b1_out


def stub_certify(monkeypatch) -> None:
    """round33_run.certify as it answers for an OUT it certified: its done.json (the driver's own checks are
    tests/test_round33_run.py's)."""
    import round33_run

    def certify(out):
        p = Path(out) / "done.json"
        if not p.exists():
            raise SystemExit(f"round33: {out} has no done.json; not finished")
        return json.loads(p.read_text())
    monkeypatch.setattr(round33_run, "certify", certify)


def gates_out(capsys, a_out: Path, b1_out: Path, root: Path) -> tuple[int, str]:
    code = r33.main(["gates", str(a_out), str(b1_out), "--archive", str(root)])
    return code, capsys.readouterr().out


GATE3_PASS = "gate 3: D = +0.2400 (exact 6/25) against +0.24: pass"


def test_frozen_rosters():
    alloc = list(r33.checked_allocation())
    assert r33.roster("I1") == r33.roster("I3") == [(a, d) for a in r33.SLOT1 for d in alloc]
    assert r33.roster("I2") == [(a, d) for a in r33.PINS for d in range(939000, 940000)]
    assert r33.roster("I4") == [(a, d) for a in r33.PINS for d in range(939000, 939500)]
    assert len(set(r33.roster("I2"))) == 15000 and len(set(r33.roster("I4"))) == 7500
    assert r33.verdict_path(Path("/x/runs/b1"), "I2") == Path("/x/runs/b1.I2.json")


def test_ckpt_swap_with_same_hash_probe(tmp_path, monkeypatch, capsys):
    """Sol r2 probe CKPT_SWAP_WITH_SAME_HASH (finding 1): gate 3 passes at exactly 6/25 on the certified b1. One
    checkpoint blind count changed after certification, with results, manifest, done.json and verdicts fixed, used to
    move gate 3 to a stop at 3599/15000; it must make gate 3 unresolved. The same holds for (a)'s rows and gates 1-2."""
    stub_certify(monkeypatch)
    root, a_out, b1_out = r2_fixture(tmp_path)
    code, out = gates_out(capsys, a_out, b1_out, root)
    assert GATE3_PASS in out and "evidence b1, gate 3: admitted" in out, out
    assert "evidence (a), gates 1-2: admitted" in out and "gate 1: stop" in out, out
    ck = b1_out / "ckpt/b1_part0of2.jsonl"
    good = ck.read_bytes()
    first = json.loads(good.splitlines()[0])
    assert first["row"]["seed"] == 939000 and first["row"]["blinds"] == 939000 % 7 + 1
    ck.write_bytes(good.replace(json.dumps(first).encode(), json.dumps({**first, "row": {
        "seed": 939000, "blinds": 939000 % 7}}).encode(), 1))
    code, out = gates_out(capsys, a_out, b1_out, root)
    assert code == 1 and "gate 3: unresolved" in out and "3599/15000" not in out, out
    ck.write_bytes(good)
    assert GATE3_PASS in gates_out(capsys, a_out, b1_out, root)[1]
    ca = a_out / "ckpt/a_part0of2.jsonl"
    rows = ca.read_text().splitlines()
    g = json.loads(rows[0])
    g["r33_log"] = [r33_row("swap", ante=7, r_guard=0, **nonqual())]    # an Ante 7 pass: no gate count moves
    ca.write_text("\n".join([json.dumps(g)] + rows[1:]) + "\n")
    code, out = gates_out(capsys, a_out, b1_out, root)
    assert code == 1 and "gate 1: unresolved" in out and "evidence (a), gates 1-2: NOT ADMITTED" in out, out


def test_gate_certifier_mismatch_probe(tmp_path, capsys):
    """Sol r2 probe GATE_CERTIFIER_MISMATCH (finding 1): with the real round33_run.certify, a finished b1 with no
    watchdog ledger is refused by the driver, so the gates must refuse it too: one certifier."""
    root, a_out, b1_out = r2_fixture(tmp_path)
    import round33_run
    with pytest.raises(SystemExit):
        round33_run.certify(b1_out)
    code, out = gates_out(capsys, a_out, b1_out, root)
    assert code == 1 and "gate 3: unresolved" in out and "evidence b1, gate 3: NOT ADMITTED" in out, out
    assert "gate 2: P" in out and "gate 1: unresolved" in out, out


def test_gates_need_verdicts_bound_to_the_certified_records(tmp_path, monkeypatch, capsys):
    """Interface v2 B: a verdict counts only when its ckpt_set_sha256 is the certified one of its output (both sides
    for I3), and the archive_sha256 of I1 and I2 are the gate's own reads of the same archive copies. A changed
    archive file, a stray checkpoint file, a wrong kind and an unbound done.json are refused."""
    stub_certify(monkeypatch)
    root, a_out, b1_out = r2_fixture(tmp_path)
    other = "0" * 64

    def blocked(edit, undo, which):
        edit()
        code, out = gates_out(capsys, a_out, b1_out, root)
        undo()
        assert code == 1 and all(f"evidence {w}: NOT ADMITTED" in out for w in which), (which, out)
        assert GATE3_PASS in gates_out(capsys, a_out, b1_out, root)[1]

    for path, field, which in ((r33.verdict_path(a_out, "I1"), "ckpt_set_sha256", ["(a), gates 1-2"]),
                               (r33.verdict_path(a_out, "I1"), "archive_sha256", ["(a), gates 1-2"]),
                               (r33.verdict_path(b1_out, "I2"), "ckpt_set_sha256", ["b1, gate 3"]),
                               (r33.verdict_path(b1_out, "I2"), "archive_sha256", ["b1, gate 3"]),
                               (r33.verdict_path(b1_out, "I3"), "ckpt_set_sha256", ["(a), gates 1-2", "b1, gate 3"]),
                               (r33.verdict_path(b1_out, "I3"), "a_ckpt_set_sha256",
                                ["(a), gates 1-2", "b1, gate 3"])):
        text = path.read_text()
        blocked(lambda: patch_json(path, **{field: other}), lambda: path.write_text(text), which)
    part = root / f"c2o_m1/ckpt/{r33.SLOT1[1]}_AO1C_part3of8.jsonl"         # read by I1, I2 and gate 3's control
    text = part.read_text()

    def rewrite(t: str) -> None:       # a changed file the inventory also lists: the archive_sha256 binding refuses it
        part.write_text(t)
        register(root)
    blocked(lambda: rewrite(text.replace('"blinds": ', '"blinds":  ', 1)), lambda: rewrite(text),
            ["(a), gates 1-2", "b1, gate 3"])
    stray = b1_out / "ckpt/notes.txt"
    blocked(lambda: stray.write_text(""), stray.unlink, ["b1, gate 3"])
    done = (b1_out / "done.json").read_text()
    for kw in (dict(kind="b2"), dict(ckpt_set_sha256=other), dict(ckpt_sha256={"b1_part0of2.jsonl": other})):
        blocked(lambda: patch_json(b1_out / "done.json", **kw), lambda: (b1_out / "done.json").write_text(done),
                ["b1, gate 3"])


def test_finalized_gz_records_keep_their_binding(tmp_path, monkeypatch, capsys):
    """finalize_panel can compress checkpoints and archive parts between the verdicts and the gates: the bindings are
    over decompressed bytes under the `.jsonl` name, so gate 3 still passes at 6/25 with the same verdicts. A changed
    `.gz` and both forms of one checkpoint side by side are refused."""
    stub_certify(monkeypatch)
    root, a_out, b1_out = r2_fixture(tmp_path)
    for f in sorted((b1_out / "ckpt").glob("*.jsonl")):
        f.with_name(f.name + ".gz").write_bytes(gzip.compress(f.read_bytes()))
        f.unlink()
    part = root / f"c2o_m1/ckpt/{r33.SLOT1[0]}_AO1C_part0of8.jsonl"
    part.with_name(part.name + ".gz").write_bytes(gzip.compress(part.read_bytes()))
    part.unlink()
    assert GATE3_PASS in gates_out(capsys, a_out, b1_out, root)[1]
    gz = b1_out / "ckpt/b1_part1of2.jsonl.gz"
    good = gz.read_bytes()
    gz.write_bytes(gzip.compress(gzip.decompress(good).replace(b'"blinds": ', b'"blinds":  ', 1)))
    code, out = gates_out(capsys, a_out, b1_out, root)
    assert code == 1 and "gate 3: unresolved" in out and "not done.json's certified" in out, out
    gz.write_bytes(good)
    (b1_out / "ckpt/b1_part1of2.jsonl").write_bytes(gzip.decompress(good))
    code, out = gates_out(capsys, a_out, b1_out, root)
    assert code == 1 and "gate 3: unresolved" in out and "not a single certified checkpoint file" in out, out


def test_control_drift_is_refused(tmp_path, monkeypatch, capsys):
    """Sol r3 probe CONTROL_DRIFT: a non-slot-1 control shard altered before I2 (one `row.blinds` + 1; by arithmetic,
    gate 3 moves from pass at 6/25 to stop at 3599/15000), with an I2 verdict freshly bound to the altered archive.
    Every formal read of a C2-O file is authenticated against the Stage C inventory, so the identity checks' reader, the
    gates and a diagnostic all refuse, naming the file."""
    stub_certify(monkeypatch)
    root, a_out, b1_out = r2_fixture(tmp_path)
    assert GATE3_PASS in gates_out(capsys, a_out, b1_out, root)[1]
    part = root / "c2o_m1/ckpt/shop26c2p3_s2+ov2_AO1C_part0of8.jsonl"
    lines = part.read_text().splitlines()
    g = json.loads(lines[0])
    g["row"]["blinds"] += 1
    part.write_text("\n".join([json.dumps(g)] + lines[1:]) + "\n")
    bound_verdict(b1_out, "I2", _archive_sha(root, r33.PINS))
    with pytest.raises(SystemExit, match=r"shop26c2p3_s2\+ov2_AO1C_part0of8"):
        r33.index_copy("shop26c2p3_s2+ov2", root)                                 # I2's (and I0's, I4's) reader
    with pytest.raises(SystemExit, match=r"shop26c2p3_s2\+ov2_AO1C_part0of8"):
        gates_out(capsys, a_out, b1_out, root)
    with pytest.raises(SystemExit, match=r"shop26c2p3_s2\+ov2_AO1C_part0of8"):
        r33.main(["gates", str(a_out), str(b1_out), "--archive", str(root), "--diagnostic"])


def test_a_certifier_error_is_a_refusal(tmp_path, monkeypatch, capsys):
    """round33_run.certify raises plain errors too (a missing manifest or results file, unreadable JSON): each is a
    refusal that leaves the gates unresolved, never a traceback."""
    root, a_out, b1_out = r2_fixture(tmp_path)
    import round33_run
    for err in (FileNotFoundError("manifest.json"), ValueError("Expecting value"), None):
        def certify(out, err=err):
            if err is None:
                return ["not", "a", "dict"]
            raise err
        monkeypatch.setattr(round33_run, "certify", certify)
        code, out = gates_out(capsys, a_out, b1_out, root)
        assert code == 1 and "gate 1: unresolved" in out and "gate 3: unresolved" in out, out
        assert "evidence b1, gate 3: NOT ADMITTED" in out and "certify" in out, out


def test_verdicts_route_failures_to_their_gates(tmp_path, monkeypatch, capsys):
    """Prereg section 4: a failing or missing I1 leaves gates 1-2 unresolved, I2 gate 3, I3 both; a verdict for
    another roster never admits; an uncertified (a) also leaves gate 3 unresolved through I3."""
    stub_certify(monkeypatch)
    root, a_out, b1_out = r2_fixture(tmp_path)
    cases = [(r33.verdict_path(a_out, "I1"), {"pass": False}, ["(a), gates 1-2"], ["b1, gate 3"]),
             (r33.verdict_path(b1_out, "I2"), {"roster_sha256": r33.roster_sha256(r33.roster("I4"))},
              ["b1, gate 3"], ["(a), gates 1-2"]),
             (r33.verdict_path(b1_out, "I3"), {"pass": False}, ["(a), gates 1-2", "b1, gate 3"], []),
             (r33.verdict_path(b1_out, "I3"), {"check": "I2"}, ["(a), gates 1-2", "b1, gate 3"], [])]
    for path, kw, blocked, admitted in cases:
        text = path.read_text()
        patch_json(path, **kw)
        out = gates_out(capsys, a_out, b1_out, root)[1]
        path.write_text(text)
        assert all(f"evidence {w}: NOT ADMITTED" in out for w in blocked), (kw, out)
        assert all(f"evidence {w}: admitted" in out for w in admitted), (kw, out)
    r33.verdict_path(a_out, "I1").rename(tmp_path / "I1.aside")
    out = gates_out(capsys, a_out, b1_out, root)[1]
    assert "evidence (a), gates 1-2: NOT ADMITTED" in out and "evidence b1, gate 3: admitted" in out, out
    (tmp_path / "I1.aside").rename(r33.verdict_path(a_out, "I1"))
    (a_out / "done.json").rename(tmp_path / "done.aside")
    out = gates_out(capsys, a_out, b1_out, root)[1]
    assert "evidence (a), gates 1-2: NOT ADMITTED" in out and "evidence b1, gate 3: NOT ADMITTED" in out, out
    assert "gate 3: unresolved" in out and "gate 2: P = - (U -)" in out, out


def test_gates_take_their_blockers():
    cell = {"fit": {"positive": 70}, "probe": {"positive": 20, "negative": 15}}
    classes = fake_classes({(lin, s): v for lin in r33.LINEAGES for s, v in cell.items()})
    g = r33.gates_12(classes, [])
    assert g["gate1"] == "pass" and g["gate2"][-1] == "pass"
    g = r33.gates_12(classes, ["I1: no verdict"])
    assert g["gate1"] == "unresolved" and g["gate2"][-1] == "unresolved"
    c2o = counts_side([0] * 15)
    assert r33.gate3(counts_side([500] * 15), c2o, [])["result"] == "pass"
    assert r33.gate3(counts_side([500] * 15), c2o, ["b1 not certified"])["result"] == "unresolved"


def test_identity_verdict_needs_its_exact_roster_and_certified_records(tmp_path, monkeypatch):
    """A verdict reads only OUT's certified checkpoint bytes, needs exactly its roster, and records the certified
    ckpt_set_sha256 and the archive_sha256 of the part files it read (Interface v2 B)."""
    stub_certify(monkeypatch)
    root = write_archive(tmp_path / "arch", {0: [939000, 939001, 939002]})
    keys = [(AGENT, 939000), (AGENT, 939001)]

    def out_of(name, played):
        return tmp_path / name, finish(tmp_path / name, "a", [mini_game(d, a) for a, d in played])
    out, done = out_of("ok", keys)
    v = r33.identity_verdict(out, "I1", keys, root)
    assert (v["pass"], v["n"], v["equal"], v["failures"]) == (True, 2, 2, [])
    assert v["roster_sha256"] == r33.roster_sha256(keys) and v["ckpt_set_sha256"] == done["ckpt_set_sha256"]
    assert v["archive_sha256"] == _archive_sha(root, [AGENT])
    for name, played in (("missing", keys[:1]), ("extra", keys + [(AGENT, 939002)]), ("dup", keys + keys[:1])):
        v = r33.identity_verdict(out_of(name, played)[0], "I1", keys, root)
        assert not v["pass"] and v["failures"], name
    assert not r33.identity_verdict(out, "I1", keys + keys[:1], root)["pass"]          # a duplicate roster
    assert not r33.identity_verdict(out, "I2", keys, root)["pass"]                     # I2 reads a b1 output
    ck = out / "ckpt/a_part1of2.jsonl"
    good = ck.read_bytes()
    ck.write_bytes(good.replace(b'"blinds": ', b'"blinds":  '))                       # changed after certification
    v = r33.identity_verdict(out, "I1", keys, root)
    assert not v["pass"] and any("certified" in f for f in v["failures"]), v["failures"]
    ck.write_bytes(good)
    (out / "done.json").rename(tmp_path / "done.aside")
    v = r33.identity_verdict(out, "I1", keys, root)
    assert not v["pass"] and v["ckpt_set_sha256"] is None and any("not certified" in f for f in v["failures"])
    assert r33.identity_verdict(out, "I1", None, root)["pass"]                         # the diagnostic reads it all
    (tmp_path / "done.aside").rename(out / "done.json")
    part = root / "c2o_m1/ckpt" / f"{AGENT}_AO1C_part0of8.jsonl"
    with gzip.open(str(part) + ".gz", "wb") as f:                                      # a part as .jsonl and .jsonl.gz
        f.write(part.read_bytes())
    with pytest.raises(SystemExit, match=re.escape(part.name)):                       # a refusal, not an I1 failure
        r33.identity_verdict(out, "I1", keys, root)


@needs_archive
def test_identity_verdict_file_admits_its_output(tmp_path, monkeypatch):
    """The verdict `compare` writes is the one `verdict_problems` reads: same names, same checkpoint set and roster."""
    stub_certify(monkeypatch)
    root = write_archive(tmp_path / "arch", {0: [939000, 939001]})
    keys = [(AGENT, 939000), (AGENT, 939001)]
    monkeypatch.setattr(r33, "roster", lambda check: keys)
    out = tmp_path / "a"
    done = finish(out, "a", [mini_game(d, a) for a, d in keys])
    r33._write_verdict(r33.identity_verdict(out, "I1", r33.roster("I1"), root))
    bound = {"ckpt_set_sha256": done["ckpt_set_sha256"], "archive_sha256": _archive_sha(root, [AGENT])}
    assert r33.verdict_problems(out, "I1", bound) == []
    for k in bound:
        assert r33.verdict_problems(out, "I1", {**bound, k: "0" * 64})
        assert r33.verdict_problems(out, "I1", {**bound, k: None})


def i3_game(agent: str, deal: int, **streams) -> dict:
    return {"identity": {"model_sha256": r33.PINS[agent]}, "row": {"seed": deal}, "r33_log": [], "rao_log": [],
            "events": [], "blinds": [], **streams}


def test_i3_verdict_round_trip(tmp_path, monkeypatch, capsys):
    """`i3` on certified (a) and b1 outputs: written next to b1 and bound to both certified checkpoint sets; a
    mis-bound b1 firing is a failure line, not a traceback; a missing copy-deal and an uncertified side fail."""
    stub_certify(monkeypatch)
    keys = r33.roster("I3")
    a_out, b1_out = tmp_path / "a", tmp_path / "b1"
    done_a = finish(a_out, "a", [i3_game(a, d) for a, d in keys])
    done_b = finish(b1_out, "b1", [i3_game(a, d) for a, d in keys])
    assert r33.main(["i3", str(a_out), str(b1_out)]) == 0
    v = json.loads(r33.verdict_path(b1_out, "I3").read_text())
    assert (v["pass"], v["n"], v["equal"]) == (True, 900, 900), v
    assert (v["ckpt_set_sha256"], v["a_ckpt_set_sha256"]) == (done_b["ckpt_set_sha256"], done_a["ckpt_set_sha256"])
    assert r33.verdict_problems(b1_out, "I3", {"ckpt_set_sha256": done_b["ckpt_set_sha256"],
                                               "a_ckpt_set_sha256": done_a["ckpt_set_sha256"]}) == []
    # b1's first trade logged at visit 3 while its sale sits in visit 1's shop: a failure
    (a, d) = keys[0]
    bad = i3_game(a, d, rao_log=[rao_row("swap", 0, visit=3, bd=3, sell_sid=1, buy_sid=2)],
                  events=[ev("SellJoker", rule="RAO"), ev("BuyCard", rule="RAO"), ev("NextRound")],
                  blinds=[{"blind_no": 1, "outcome": "beaten"}])
    finish(b1_out, "b1", [bad] + [i3_game(x, y) for x, y in keys[1:]])
    assert r33.main(["i3", str(a_out), str(b1_out)]) == 1
    v = json.loads(r33.verdict_path(b1_out, "I3").read_text())
    assert not v["pass"] and any("visit 3" in f for f in v["failures"]), v["failures"]
    finish(b1_out, "b1", [i3_game(x, y) for x, y in keys[1:]])
    assert not r33.i3_verdict(a_out, b1_out)["pass"]
    finish(b1_out, "b1", [i3_game(x, y) for x, y in keys])
    assert r33.i3_verdict(a_out, b1_out)["pass"]
    (a_out / "done.json").rename(tmp_path / "done.aside")                    # an uncertified (a): no verdict
    v = r33.i3_verdict(a_out, b1_out)
    assert not v["pass"] and v["a_ckpt_set_sha256"] is None
    capsys.readouterr()
    assert r33.main(["i3", str(a_out), str(b1_out), "--diagnostic"]) == 0     # a diagnostic needs no certification
    assert capsys.readouterr().out.count(r33.DIAGNOSTIC) == 2


@needs_archive
def test_cli_identity_subset_is_not_a_verdict(tmp_path, monkeypatch, capsys):
    """Sol r1 probe IDENTITY_SUBSET: one unchanged C2-O game for slot-1 s1, deal 939207, in a certified (a) output is
    not an I1 pass; 899 roster copy-deals are missing."""
    stub_certify(monkeypatch)
    out = tmp_path / "a"
    done = finish(out, "a", [dict(r33.iter_copy(AGENT, deals=[939207]))[939207]], parts=1)
    assert r33.main(["compare", str(out), "--check", "I1"]) == 1
    v = json.loads(r33.verdict_path(out, "I1").read_text())
    assert (v["check"], v["n"], v["equal"], v["pass"]) == ("I1", 900, 1, False), v
    assert any("899" in f for f in v["failures"]) and v["roster_sha256"] == r33.roster_sha256(r33.roster("I1"))
    assert v["ckpt_set_sha256"] == done["ckpt_set_sha256"]
    capsys.readouterr()
    r33.main(["compare", str(out), "--check", "I1", "--diagnostic"])
    out_text = capsys.readouterr().out
    assert "DIAGNOSTIC, NOT A VERDICT" in out_text and "1 of 1" in out_text, out_text


@needs_archive
def test_i0_roster_is_rows_of_the_frozen_list(tmp_path):
    rows = r33.i0_from_archive()
    tsv = tmp_path / "played.tsv"
    tsv.write_text(r33.i0_text(rows[:30]))
    assert r33.i0_roster(tsv) == [(a, d) for _, a, d, _ in rows[:30]]
    tsv.write_text(r33.i0_text(rows[:5] + rows[4:5]))
    with pytest.raises(ValueError, match="duplicate"):
        r33.i0_roster(tsv)
    tsv.write_text(r33.i0_text([(0, AGENT, 939999, "base")]))
    with pytest.raises(ValueError, match="frozen"):
        r33.i0_roster(tsv)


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


@pytest.mark.parametrize("real", [pytest.param(True, marks=needs_archive, id="real"),
                                  pytest.param(False, id="synthetic-gzip")])
def test_real_inventory_refuses_a_changed_or_moved_part(tmp_path, real):
    """The inventory refuses a truncated part or a copy moved to a shard absent from the inventory."""
    root = r33.ARCHIVE if real else write_archive(tmp_path / "archive", {0: [974001, 974002]}, gz_parts=(0,))
    src = r33.copy_files(AGENT, root)
    bad = tmp_path / "changed/c2o_m1/ckpt"
    bad.mkdir(parents=True)
    first = r33.read_bytes(src[0]).split(b"\n", 1)[0] + b"\n"
    (bad / src[0].name).write_bytes(gzip.compress(first) if src[0].suffix == ".gz" else first)
    for p in src[1:]:
        (bad / p.name).symlink_to(p)
    with pytest.raises(SystemExit, match=rf"{re.escape(src[0].name)}: sha256 .* not the Stage C inventory"):
        r33.index_copy(AGENT, tmp_path / "changed")
    moved = tmp_path / "moved/c2o_m4/ckpt"
    moved.mkdir(parents=True)
    for p in src:
        (moved / p.name).symlink_to(p)
    with pytest.raises(SystemExit, match="not the Stage C inventory"):
        r33.index_copy(AGENT, tmp_path / "moved")


@needs_archive
def test_reader_on_the_real_archive_slot1_copy():
    deals = [d for _, d, _ in r33.allocation()][:20]
    got = dict(r33.iter_copy(AGENT, deals=deals))
    assert sorted(got) == sorted(deals)
    assert all(g["identity"]["model_sha256"] == r33.PINS[AGENT] for g in got.values())
