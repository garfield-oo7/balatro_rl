"""Round 33 Step 1 driver and cap watchdog (scripts/round33_run.py, scripts/round33_watchdog.py; round33/step1_prereg.md
sections 3, 7, 8; round33/build_design.md "Driver and watchdog"). Admission tests play no game; the play tests use the
fixture block 989000-989099 only, with the real slot-1 P copy."""
from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round33_run as R  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402

P1 = "shop26c2p1_s1+ov2"
MODEL = ROOT / "runs" / "jackdaw_0.2.3+scoreapi.597d581" / "shop26c2p1_s1" / "final.zip"
needs_model = pytest.mark.skipif(not MODEL.exists(), reason="needs shop26c2p1_s1's final.zip in runs/")


@pytest.fixture
def pins(monkeypatch):
    """Every pinned model reads as its pin (only slot 1 copy 1 is on this disk) and the Round 33 arms exist (the
    engine owner adds them; a stand-in here, for admission only)."""
    monkeypatch.setattr(R, "model_sha", lambda a: R.MODEL_PINS[a])
    for arm in R.ALL_ARMS:
        if arm not in rss.ARMS:
            monkeypatch.setitem(rss.ARMS, arm, dict(rss.ARMS["AO1C"]))


def refused(doc: dict, match: str) -> None:
    with pytest.raises(SystemExit, match=match):
        R.check_manifest(doc)


# ------------------------------------------------------------------------------------------------ the frozen inputs
def test_allocation_is_facts_7():
    sha, deals = R.allocation()
    assert sha == R.ALLOCATION_SHA256
    assert deals[:5] == [939207, 939325, 939270, 939291, 939609] and deals[200:205] == [939463, 939736, 939026, 939540,
                                                                                         939199]
    assert len(deals) == len(set(deals)) == 300 and all(d in R.SPENT for d in deals)


def test_this_host_is_pinned():
    assert R.host_id() in R.HOST_PINS.values()


# ------------------------------------------------------------------------------------------------ admission: accepted
@pytest.mark.parametrize("kind,arm,n_agents,n_deals", [("a", "SHAO1C", 3, 300), ("b1", "RAO1C", 15, 1000),
                                                        ("b2", "RR78AO1C", 15, 500)])
def test_evidence_runs_admit_their_frozen_lists(pins, kind, arm, n_agents, n_deals):
    doc = R.build_manifest(kind, arm, 11, 9000, 10**9)
    R.check_manifest(doc)
    assert len(doc["agents"]) == n_agents and all(len(v) == n_deals for v in doc["deals"]["lists"].values())
    assert doc["allocation_sha256"] == (R.ALLOCATION_SHA256 if kind == "a" else None)


@needs_model
def test_fixture_manifest_pins_and_readmits(tmp_path):
    doc = R.build_manifest("fixture", "AO1C", 2, 600, 10**8, {P1: [989000, 989001]})
    sha = R.write_manifest(tmp_path, doc)
    assert sha == hashlib.sha256((tmp_path / "manifest.json").read_bytes()).hexdigest()
    assert R.write_manifest(tmp_path, doc) == sha                         # the same pin again: unchanged
    assert R.admit(tmp_path, sha) == json.loads(json.dumps(doc))
    man = json.loads((tmp_path / "manifest.json").read_text())           # finalize_panel.list_pairs reads these
    assert man["arms"] == ["AO1C"] and man["deals"]["lists"] == {P1: [989000, 989001]}
    import rust_shop_panel as rsp
    assert man["deals"]["list_sha256"] == rsp.deal_list_sha(man["deals"]["lists"])
    assert "round29" not in man and "round30" not in man


@needs_model
def test_manifest_cli_reads_an_agent_deal_list(tmp_path):
    lst = tmp_path / "list.txt"
    lst.write_text(f"# fixture\n{P1} 989003\n{P1} 989001\n")
    R.main(["manifest", "--out", str(tmp_path / "o"), "--kind", "fixture", "--arm", "AO1C", "--workers", "2",
            "--time-cap", "600", "--disk-cap", "100000000", "--deal-list", str(lst)])
    assert R.admit(tmp_path / "o")["deals"]["lists"] == {P1: [989003, 989001]}


# ------------------------------------------------------------------------------------------------ admission: refusals
@pytest.fixture
def b1(pins):
    return R.build_manifest("b1", "RAO1C", 11, 9000, 10**9)


def test_refuses_structure(b1):
    refused({**b1, "tool": "round32"}, "exactly")
    refused({**b1, "extra": 1}, "exactly")
    refused({k: v for k, v in b1.items() if k != "caps"}, "exactly")
    refused({**b1, "kind": "c"}, "kind 'c'")


def test_refuses_an_arm_outside_its_kind(b1):
    refused({**b1, "arm": "SHAO1C", "arms": ["SHAO1C"]}, "plays arm")
    refused({**b1, "arms": ["RAO1C", "AO1C"]}, "plays arm")
    refused({**b1, "arm": "AO1C", "arms": ["AO1C"]}, "plays arm")


def test_refuses_an_arm_missing_from_the_code(b1, monkeypatch):
    monkeypatch.delitem(rss.ARMS, "RAO1C")
    refused(b1, "not in rust_scripted_shop.ARMS")


def test_refuses_agents(b1, pins):
    lists = b1["deals"]["lists"]
    refused({**b1, "agents": b1["agents"][:-1]}, "plays copies")                       # (b1) needs all 15
    refused({**b1, "agents": [*b1["agents"][1:], b1["agents"][0]]}, "plays copies")     # in order
    refused({**b1, "agents": [*b1["agents"], b1["agents"][0]]}, "distinct")
    refused({**b1, "agents": [*b1["agents"], "shop26c2o1_s1+ov2"]}, "distinct pinned")
    a = R.build_manifest("a", "SHAO1C", 11, 1800, 5 * 10**8)
    refused({**a, "agents": ["shop26c2p2_s1+ov2", *a["agents"][1:]]}, "plays copies")
    fx = R.build_manifest("fixture", "AO1C", 2, 600, 10**8, {"shop26c2o1_s1+ov2": [989000]})
    refused(fx, "distinct pinned")
    assert lists                                                                         # (fixture: untouched)


def test_refuses_model_pins_and_model_files(b1, monkeypatch):
    refused({**b1, "models": {**b1["models"], P1: "0" * 64}}, "model sha256s are not the pinned")
    monkeypatch.setattr(R, "model_sha", lambda a: "f" * 64 if a == "shop26c2p3_s2+ov2" else R.MODEL_PINS[a])
    refused(b1, r"files on disk differ from the pins for \['shop26c2p3_s2\+ov2'\]")


def with_lists(doc: dict, lists: dict) -> dict:
    return {**doc, "agents": list(lists), "models": {a: R.MODEL_PINS[a] for a in lists},
            "deals": {"lists": lists, "list_sha256": R.list_sha(lists)}}


def test_refuses_evidence_lists_other_than_the_frozen_ones(b1, pins):
    lists = copy.deepcopy(b1["deals"]["lists"])
    lists[P1] = lists[P1][::-1]
    refused(with_lists(b1, lists), "frozen list in order")
    lists[P1] = list(range(939000, 939999))
    refused(with_lists(b1, lists), "frozen list in order")
    b2 = R.build_manifest("b2", "RR78AO1C", 11, 5400, 10**9)
    lists = copy.deepcopy(b2["deals"]["lists"])
    lists[P1] = list(range(939000, 940000))
    refused(with_lists(b2, lists), "frozen list in order")
    a = R.build_manifest("a", "SHAO1C", 11, 1800, 5 * 10**8)
    lists = copy.deepcopy(a["deals"]["lists"])
    lists[P1] = sorted(lists[P1])
    refused(with_lists(a, lists), "frozen list in order")
    with pytest.raises(SystemExit, match="frozen rules"):
        R.build_manifest("b1", "RAO1C", 11, 9000, 10**9, {P1: [939000]})


def test_refuses_list_shape_and_hash(b1):
    lists = copy.deepcopy(b1["deals"]["lists"])
    refused({**b1, "deals": {**b1["deals"], "list_sha256": "0" * 64}}, "list_sha256")
    refused({**b1, "deals": {"lists": lists}}, "exactly lists and list_sha256")
    lists[P1] = [939000, 939000]
    refused(with_lists(b1, lists), "twice")
    lists[P1] = []
    refused(with_lists(b1, lists), "empty")
    lists[P1] = ["939000"]
    refused(with_lists(b1, lists), "not integers")
    refused({**b1, "deals": {"lists": {}, "list_sha256": R.list_sha({})}}, "are not the agents")


@pytest.mark.parametrize("deal", [939000, 988999, 989100, 100000])
def test_fixture_refuses_every_deal_outside_its_block(pins, deal):
    doc = R.build_manifest("fixture", "AO1C", 2, 600, 10**8, {P1: [989000, deal]})
    refused(doc, "989000-989099 only")


def test_i0_admits_fit_deals_only(pins):
    _, deals = R.allocation()
    R.check_manifest(R.build_manifest("I0", "RAO1C", 11, 900, 10**8, {P1: deals[:8], "shop26c2p2_s1+ov2": deals[192:200]}))
    for bad in (deals[200], deals[299], 939000 if 939000 not in deals[:200] else 940000, 989000):
        refused(R.build_manifest("I0", "AO1C", 11, 900, 10**8, {P1: [deals[0], bad]}), "fit deals only")


def test_refuses_allocation_hash(pins, b1, monkeypatch):
    a = R.build_manifest("a", "SHAO1C", 11, 1800, 5 * 10**8)
    refused({**a, "allocation_sha256": "0" * 64}, "allocation must hash")
    refused({**b1, "allocation_sha256": R.ALLOCATION_SHA256}, "only run \\(a\\)")
    monkeypatch.setattr(R, "allocation_text", lambda: "rank\tdeal\tsplit\n")
    refused(a, "allocation must hash|frozen list")


def test_refuses_code_git_and_host(b1, monkeypatch):
    refused({**b1, "code": {**b1["code"], "rust_scripted_shop.py": "0" * 64}}, r"code sha256 differs .*rust_scripted_shop")
    refused({**b1, "code": {k: v for k, v in b1["code"].items() if k != "round33_run.py"}}, "round33_run.py")
    refused({**b1, "git": "0" * 40}, "git HEAD")
    refused({**b1, "host": {**b1["host"], "id": "11111111-2222"}}, "not one of the pinned hosts")
    refused({**b1, "host": {"id": b1["host"]["id"]}}, "not one of the pinned hosts")
    other = R.HOST_PINS["mac"] if b1["host"]["id"] == R.HOST_PINS["linux"] else R.HOST_PINS["linux"]
    refused({**b1, "host": {**b1["host"], "id": other}}, "this host's id")
    R.check_manifest({**b1, "host": {**b1["host"], "name": "renamed"}})                # the name is never compared


def test_refuses_workers_chunks_and_caps(b1):
    refused({**b1, "workers": 0}, "workers")
    refused({**b1, "workers": 11.0}, "workers")
    refused({**b1, "chunk_games": "25"}, "chunk_games")
    refused({**b1, "caps": {"time_seconds": 0, "disk_bytes": 1}}, "caps")
    refused({**b1, "caps": {"time_seconds": 9000}}, "caps")
    refused({**b1, "caps": {"time_seconds": 9000, "disk_bytes": 1.5e9}}, "caps")


def test_pin_and_admit_refusals(b1, tmp_path):
    with pytest.raises(SystemExit, match="no manifest"):
        R.admit(tmp_path)
    sha = R.write_manifest(tmp_path, b1)
    with pytest.raises(SystemExit, match="different manifest is pinned"):
        R.write_manifest(tmp_path, {**b1, "workers": 12})
    with pytest.raises(SystemExit, match="not the logged"):
        R.admit(tmp_path, "0" * 64)
    assert R.admit(tmp_path, sha)["kind"] == "b1"
    with pytest.raises(SystemExit, match="git HEAD"):                    # never pinned when admission fails
        R.write_manifest(tmp_path / "x", {**b1, "git": "0" * 40})
    assert not (tmp_path / "x").exists()
