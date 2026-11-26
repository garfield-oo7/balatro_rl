"""Round 33 Step 1 driver and cap watchdog (scripts/round33_run.py, scripts/round33_watchdog.py; round33/step1_prereg.md
sections 3, 7, 8; round33/build_design.md "Driver and watchdog"). Admission tests play no game; the play tests use the
fixture block 989000-989099 only, with the real slot-1 P copy."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round33_run as R  # noqa: E402
import round33_watchdog as W  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402

P1 = "shop26c2p1_s1+ov2"
MODEL = ROOT / "runs" / "jackdaw_0.2.3+scoreapi.597d581" / "shop26c2p1_s1" / "final.zip"
needs_model = pytest.mark.skipif(not MODEL.exists(), reason="needs shop26c2p1_s1's final.zip in runs/")
LINUX_RULE = pytest.mark.skipif(sys.platform != "linux", reason="the Linux host rule reads CLOCK_BOOTTIME and "
                                "/proc boot_id; it runs on Linux only (round33_watchdog.MAC follows the platform)")
FORK = pytest.mark.skipif(__import__("multiprocessing").get_context().get_start_method() != "fork",
                          reason="the synthetic run_job reaches the workers by fork only")


@pytest.fixture(autouse=True)
def fixture_deals_only(monkeypatch):
    """No test plays a deal outside 989000-989099 (939000-939999 is spent evidence) or on more than 2 processes."""
    real = R.play

    def guarded(out, doc):
        bad = [d for v in doc["deals"]["lists"].values() for d in v if d not in R.FIXTURE]
        assert not bad and doc["workers"] <= 2, f"a test tried to play {bad[:5]} on {doc['workers']} workers"
        return real(out, doc)
    monkeypatch.setattr(R, "play", guarded)


@pytest.fixture
def pins(monkeypatch):
    """Every pinned model reads as its pin (only slot 1 copy 1 is on this disk) and the Round 33 arms exist (the
    engine owner adds them; a stand-in here, for admission only)."""
    monkeypatch.setattr(R, "model_sha", lambda a: R.MODEL_PINS[a])
    monkeypatch.setattr(R, "tree_clean", lambda *a, **k: True, raising=False)   # the dev tree is dirty while editing
    import round33_i0                       # the synthetic I0 folders have no trace pass; the recheck has its own tests
    monkeypatch.setattr(round33_i0, "recheck", lambda folder, arms, report, **k: {
        a: {**report["arms"][a]["checks"], "coverage": report["arms"][a]["coverage"]} for a in arms})
    for arm in R.ALL_ARMS:
        if arm not in rss.ARMS:
            monkeypatch.setitem(rss.ARMS, arm, dict(rss.ARMS["AO1C"]))


def refused(doc: dict, match: str, i0: dict | None = None) -> None:
    with pytest.raises(SystemExit, match=match):
        R.check_manifest(doc, i0)


@pytest.fixture
def on_mac(monkeypatch):
    """This host reads as the Mac (the launch host), so one I0 report binds an evidence run."""
    monkeypatch.setattr(R, "host_id", lambda: R.HOST_PINS["mac"])


@pytest.fixture
def on_linux(monkeypatch):
    """This host reads as the Linux box, so a Linux I0 report binds a Linux evidence run (the tests run on either host)."""
    monkeypatch.setattr(R, "host_id", lambda: R.HOST_PINS["linux"])


@pytest.fixture
def mac_i0(pins, on_mac, tmp_path_factory) -> dict:
    """A passing Mac I0 report for this checkout and runtime: 15 workers, 7.0 worker-s and 200,000 bytes per game."""
    return {"report": i0_report(tmp_path_factory.mktemp("i0") / "mac.json", "mac", 15)}


def ev(kind: str, i0: dict, workers: int = 15) -> dict:
    """An evidence run's manifest, bound to the I0 report(s) `i0` names."""
    return R.build_manifest(kind, KIND_ARM[kind], workers, i0=i0)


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
def test_evidence_runs_admit_their_frozen_lists(mac_i0, kind, arm, n_agents, n_deals):
    doc = R.build_manifest(kind, arm, 15, i0=mac_i0)
    R.check_manifest(doc, mac_i0)
    assert len(doc["agents"]) == n_agents and all(len(v) == n_deals for v in doc["deals"]["lists"].values())
    assert doc["allocation_sha256"] == (R.ALLOCATION_SHA256 if kind == "a" else None)


@needs_model
def test_fixture_manifest_pins_and_readmits(tmp_path):
    doc = R.build_manifest("fixture", "AO1C", 2, 600, 10**8, {P1: [989000, 989001]}, chunk_games=1)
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
            "--time-cap", "600", "--disk-cap", "100000000", "--deal-list", str(lst), "--chunk-games", "1"])
    assert R.admit(tmp_path / "o")["deals"]["lists"] == {P1: [989003, 989001]}


# ------------------------------------------------------------------------------------------------ admission: refusals
@pytest.fixture
def b1(mac_i0):
    return ev("b1", mac_i0)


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


def test_refuses_agents(b1, mac_i0):
    lists = b1["deals"]["lists"]
    refused({**b1, "agents": b1["agents"][:-1]}, "plays copies")                       # (b1) needs all 15
    refused({**b1, "agents": [*b1["agents"][1:], b1["agents"][0]]}, "plays copies")     # in order
    refused({**b1, "agents": [*b1["agents"], b1["agents"][0]]}, "distinct")
    refused({**b1, "agents": [*b1["agents"], "shop26c2o1_s1+ov2"]}, "distinct pinned")
    a = ev("a", mac_i0)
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


def test_refuses_evidence_lists_other_than_the_frozen_ones(b1, mac_i0):
    lists = copy.deepcopy(b1["deals"]["lists"])
    lists[P1] = lists[P1][::-1]
    refused(with_lists(b1, lists), "frozen list in order")
    lists[P1] = list(range(939000, 939999))
    refused(with_lists(b1, lists), "frozen list in order")
    b2 = ev("b2", mac_i0)
    lists = copy.deepcopy(b2["deals"]["lists"])
    lists[P1] = list(range(939000, 940000))
    refused(with_lists(b2, lists), "frozen list in order")
    a = ev("a", mac_i0)
    lists = copy.deepcopy(a["deals"]["lists"])
    lists[P1] = sorted(lists[P1])
    refused(with_lists(a, lists), "frozen list in order")
    with pytest.raises(SystemExit, match="frozen rules"):
        R.build_manifest("b1", "RAO1C", 15, lists={P1: [939000]}, i0=mac_i0)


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
    R.check_manifest(R.build_manifest("I0", "RAO1C", 11, 900, 10**8, {P1: deals[:8], "shop26c2p2_s1+ov2": deals[192:200]},
                                      chunk_games=1))
    for bad in (deals[200], deals[299], 939000 if 939000 not in deals[:200] else 940000, 989000):
        refused(R.build_manifest("I0", "AO1C", 11, 900, 10**8, {P1: [deals[0], bad]}), "fit deals only")


def test_refuses_allocation_hash(mac_i0, b1, monkeypatch):
    a = ev("a", mac_i0)
    refused({**a, "allocation_sha256": "0" * 64}, "allocation must hash")
    refused({**b1, "allocation_sha256": R.ALLOCATION_SHA256}, "only run \\(a\\)")
    monkeypatch.setattr(R, "allocation_text", lambda: "rank\tdeal\tsplit\n")
    refused(a, "allocation must hash|frozen list")


def test_refuses_code_git_and_host(b1, mac_i0):
    refused({**b1, "code": {**b1["code"], "rust_scripted_shop.py": "0" * 64}}, r"code sha256 differs .*rust_scripted_shop")
    refused({**b1, "code": {k: v for k, v in b1["code"].items() if k != "round33_run.py"}}, "round33_run.py")
    refused({**b1, "trees": {**b1["trees"], "tests": "0" * 40}}, "git trees")
    R.check_manifest({**b1, "git": "0" * 40}, mac_i0)                  # the commit is recorded, never compared
    refused({**b1, "host": {**b1["host"], "id": "11111111-2222"}}, "not one of the pinned hosts")
    refused({**b1, "host": {"id": b1["host"]["id"]}}, "not one of the pinned hosts")
    other = R.HOST_PINS["mac"] if b1["host"]["id"] == R.HOST_PINS["linux"] else R.HOST_PINS["linux"]
    refused({**b1, "host": {**b1["host"], "id": other}}, "this host's id")
    R.check_manifest({**b1, "host": {**b1["host"], "name": "renamed"}}, mac_i0)        # the name is never compared


def test_a_log_row_commit_never_refuses_launch_or_resume_probe(pins, on_mac, tmp_path, monkeypatch):
    """Break-it probe HEAD_MOVE (fix4 property 7, A1.1 "a head whose scripts/, native/ and tests/ equal it"): the I0
    report and the manifest bind the git trees of scripts/, native/ and tests/; a commit that changes none of them (a
    log row) moves HEAD and still launches and resumes. A report from a commit whose scripts/ differ is refused."""
    rep = i0_report(tmp_path / "i0" / "mac.json", "mac", 15)
    doc = evidence(tmp_path / "b1" / "out", "b1", 15, rep)
    assert doc["trees"] == {d: subprocess.run(["git", "-C", str(ROOT), "rev-parse", f"HEAD:{d}"], capture_output=True,
                                              text=True).stdout.strip() for d in ("scripts", "native", "tests")}
    monkeypatch.setattr(R, "git_head", lambda: "f" * 40)               # a log-row commit: HEAD moved, trees equal
    R.check_manifest(doc, {"report": str(rep)})
    assert evidence(tmp_path / "b1x" / "out", "b1", 15, rep)["git"] == "f" * 40
    old = i0_report(tmp_path / "i0old" / "mac.json", "mac", 15, git_head="07ea191d0")   # the r3 review head
    with pytest.raises(SystemExit, match="trees"):
        evidence(tmp_path / "b1y" / "out", "b1", 15, old)
    with pytest.raises(SystemExit, match="trees"):
        R.check_manifest({**doc, "trees": {**doc["trees"], "scripts": "0" * 40}}, {"report": str(rep)})


def test_refuses_workers_chunks_and_caps(b1):
    refused({**b1, "workers": 0}, "workers")
    refused({**b1, "workers": 11.0}, "workers")
    refused({**b1, "chunk_games": "25"}, "chunk_games")
    refused({**b1, "caps": {"time_seconds": 0, "disk_bytes": 1}}, "caps")
    refused({**b1, "caps": {"time_seconds": 9000}}, "caps")
    refused({**b1, "caps": {"time_seconds": 9000, "disk_bytes": 1.5e9}}, "caps")


MALFORMED = [("tool", 1, "str"), ("kind", [], "str"), ("arm", [], "str"), ("arms", "AO1C", "list"),
             ("agents", P1, "list"), ("models", [], "dict"), ("deals", [], "dict"), ("allocation_sha256", 1, "str or null"),
             ("code", [], "dict"), ("git", 1, "str"), ("host", [], "dict"), ("workers", "2", "int"),
             ("workers", True, "int"), ("chunk_games", 1.5, "int"), ("caps", [], "dict"),
             ("host.id", 1, "str"), ("host.name", None, "str"), ("deals.lists", [], "dict"),
             ("deals.list_sha256", 1, "str"), ("caps.time_seconds", "600", "int"), ("caps.disk_bytes", 1.5e8, "int"),
             ("models.value", 1, "dict of str"), ("code.value", None, "dict of str"), ("agents.value", 1, "list of str")]


@pytest.mark.parametrize("field,value,want", MALFORMED)
def test_refuses_a_malformed_field_by_name_and_type(pins, field, value, want):
    """Sol r1 finding 10 (MALFORMED_MANIFEST): a field of the wrong JSON type is refused at admission, naming the field
    and its expected type; no TypeError or AttributeError escapes."""
    doc = copy.deepcopy(R.build_manifest("fixture", "AO1C", 2, 600, 10**8, {P1: [989000]}))
    top, _, sub = field.partition(".")
    if sub == "value":
        doc[top] = [value] if isinstance(doc[top], list) else {k: value for k in doc[top]}
    elif sub:
        doc[top][sub] = value
    else:
        doc[top] = value
    name = top if sub == "value" else field
    try:
        R.check_manifest(doc)
    except SystemExit as e:
        assert f"{name!r} must be {want}" in str(e), str(e)
    except Exception as e:                                               # noqa: BLE001 (the probe's failure mode)
        pytest.fail(f"{type(e).__name__} escaped admission: {e}")
    else:
        pytest.fail(f"{field}={value!r} admitted")


def test_agent_order_survives_the_pin(pins, tmp_path):
    """The pin sorts JSON keys: a list file with p2 before p1 still admits from disk, agents in their given order."""
    _, deals = R.allocation()
    lists = {"shop26c2p2_s1+ov2": deals[:2], P1: deals[2:4]}
    R.write_manifest(tmp_path, R.build_manifest("I0", "AO1C", 2, 600, 10**8, lists))
    assert R.admit(tmp_path)["agents"] == ["shop26c2p2_s1+ov2", P1]


def test_pin_and_admit_refusals(b1, mac_i0, tmp_path):
    out = tmp_path / "out"
    with pytest.raises(SystemExit, match="no manifest"):
        R.admit(out)
    sha = R.write_manifest(out, b1, mac_i0)
    with pytest.raises(SystemExit, match="different manifest is pinned"):
        R.write_manifest(out, {**b1, "chunk_games": 26}, mac_i0)
    with pytest.raises(SystemExit, match="not the logged"):
        R.admit(out, "0" * 64, mac_i0)
    assert R.admit(out, sha, mac_i0)["kind"] == "b1"
    with pytest.raises(SystemExit, match="git trees"):                   # never pinned when admission fails
        R.write_manifest(tmp_path / "x", {**b1, "trees": {**b1["trees"], "native": "0" * 40}})
    assert not (tmp_path / "x").exists()


# ------------------------------------------------------------------------------------------------ the I0 binding
GAMES = {"a": 900, "b1": 15000, "b2": 7500}
KIND_ARM = {"a": "SHAO1C", "b1": "RAO1C", "b2": "RR78AO1C"}


I0_LIST = ROOT / "notes" / "decisions" / "rust_port" / "round33" / "i0_list.tsv"
I0_LIST_SHA256 = "60364ca0d2e70ac20d0484620e92e46004be78e2be2f4434e3250b56b517816f"
ARM_CHECKS = {"AO1C": ("i", "passes_agree"), "SHAO1C": ("ii", "passes_agree"),
              "RAO1C": ("iii", "iv", "passes_agree"),
              "RR78AO1C": ("iii", "iv", "passes_agree")}


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def roster_sha(n: int) -> str:
    """Interface v2 D: sha256 of the `i0_text` of the first `n` rows of the frozen I0 list (24 base rows, then the
    extension in order)."""
    return sha("".join(I0_LIST.read_text().splitlines(keepends=True)[:1 + n]))


def i0_rows(n: int) -> dict[str, list[int]]:
    """The deal lists of the frozen I0 list's first `n` rows, by agent in list order (round33_i0.lists_of)."""
    lists: dict[str, list[int]] = {}
    for line in I0_LIST.read_text().splitlines()[1:1 + n]:
        _, agent, deal, _ = line.split("\t")
        lists.setdefault(agent, []).append(int(deal))
    return lists


def num(v, default, positive=True):
    ok = type(v) in (int, float) and (v > 0 if positive else v >= 0)
    return v if ok else default


def priced_output(out: Path, arm: str, x: dict, rep: dict, measured: dict) -> None:
    """A certifying I0 priced output (round33_i0.priced_pass's layout: kind I0, unwatched) of `arm` in the I0 folder:
    by default what report arm `x` claims (its roster, price, bytes, final write and coverage), each overridden by
    `measured` (n, price, bpg, finish, swaps, workers; per_game: done.json's per-game price; engine: the games' engine)."""
    n = x.get("priced_games")
    n = n if type(n) is int and 24 <= n <= 60 and x.get("roster_sha256") == roster_sha(n) else 24
    cov = x.get("coverage") if isinstance(x.get("coverage"), dict) else {}
    m = {"n": n, "price": num(x.get("price_worker_s"), 7.0), "bpg": num(x.get("bytes_per_game"), 200000),
         "finish": num(x.get("finish_seconds"), 0, positive=False),
         "swaps": cov.get("count", 2 if x.get("coverage_pass") else 1), "workers": rep["workers"], **measured}
    lists = i0_rows(m["n"])
    (out / "ckpt").mkdir(parents=True)
    man = {"tool": R.TOOL, "kind": "I0", "arm": arm, "arms": [arm], "agents": list(lists),
           "models": {a: R.MODEL_PINS[a] for a in lists}, "deals": {"lists": lists, "list_sha256": R.list_sha(lists)},
           "allocation_sha256": None, "code": rep["code_pins"], "git": rep["git_head"],
           "trees": R.git_trees(), "host": rep["host"],
           "workers": m["workers"], "chunk_games": 1, "caps": {"time_seconds": 3600, "disk_bytes": 2 * 10**9},
           "i0_report_sha256": None, "i0_mac_report_sha256": None}
    (out / "manifest.json").write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")
    ck, k, size = {}, 0, 0
    for a, deals in lists.items():
        lines = []
        for d in deals:
            ident = {"model_sha256": R.MODEL_PINS[a], "engine": m.get("engine", rep["engine"]),
                     "s26c": {"deps": rep["deps"]}}
            lines.append(json.dumps({"identity": ident, "seconds": 0.5,
                                     "row": {"seed": d, "rao_swaps": int(k < m["swaps"]),
                                             "rr_rerolls": int(k < m["swaps"])}}) + "\n")
            k += 1
        b = "".join(lines).encode()
        (out / "ckpt" / f"{a}_{arm}.jsonl").write_bytes(b)
        ck[f"{a}_{arm}.jsonl"], size = hashlib.sha256(b).hexdigest(), size + len(b)
    with open(out / "results.json", "wb") as f:                          # sparse: its apparent size makes the bytes
        f.write(b'{"results": []}')
        f.truncate(round(m["bpg"] * m["n"]) - size)
    done = {"manifest_sha256": R.manifest_sha(out), "kind": "I0", "arm": arm, "games": m["n"], "played": m["n"],
            "results_sha256": hashlib.sha256((out / "results.json").read_bytes()).hexdigest(), "validity": [],
            "ao_check": "pass", "ckpt_sha256": ck, "ckpt_set_sha256": R.ckpt_set_sha256(ck), "segment": None,
            "worker_seconds": m["price"] * m["n"], "worker_s_per_game": m.get("per_game", m["price"]),
            "finish_seconds": m["finish"],
            "workers": m["workers"]}
    (out / "done.json").write_text(json.dumps(done, indent=1, sort_keys=True) + "\n")


def i0_report(path: Path, where: str, w: int, price=7.0, bpg=200000, finish=0, arm: dict | None = None,
              outputs: dict | None = None, **top) -> Path:
    """An I0 folder as round33_i0.py lays it out, at `path`'s stem: i0_report.json (Interface v2 D) for this checkout
    and runtime on `where` ("mac" or "linux") at `w` workers, every arm passing every check on the 24 base games at
    `price` worker-s, `bpg` bytes and `finish` final-write seconds per game, with 2 trades and 2 rerolls, and beside it
    each arm's certifying priced output OUT/<arm> measuring what the report claims (an arm with an error has none).
    `arm` overrides fields of one arm ({arm: {field: value}}), `outputs` what one arm's priced output measured
    ({arm: {n, price, bpg, finish, swaps, workers}}), `top` top-level fields. Returns the report's path."""
    import shop26_stage_b as s26
    from balatro_wrappers import engine_provenance
    eng = engine_provenance()
    rule = {"RAO1C": "executed R trades", "RR78AO1C": "RR rerolls"}
    arms = {a: {"pass": True, "checks": {c: {"pass": True} for c in ARM_CHECKS[a]}, "games": 24,
                "price_worker_s": price, "bytes_per_game": bpg, "finish_seconds": finish, "priced_games": 24,
                "roster_sha256": roster_sha(24), "coverage_pass": True, "error": None, "price": {},
                "coverage": {"what": rule[a], "count": 2, "need": 2, "games": 24, "pass": True} if a in rule else {}}
            for a in R.ALL_ARMS}
    for a, fields in (arm or {}).items():
        arms[a] = {**arms[a], **fields}
    doc = {"tool": "round33 i0", "git_head": R.git_head(), "code_pins": R.code_pins(),
           "host": {"id": R.HOST_PINS[where], "name": where}, "machine": "test", "workers": w,
           "engine": {k: eng[k] for k in ("version", "wheel", "wheel_sha256")}, "deps": s26.dep_versions(),
           "i0_list_sha256": I0_LIST_SHA256, "tree_clean": True, "optimize": 0, "arms": arms, "pass": True, **top}
    folder = path.parent / path.stem
    folder.mkdir(parents=True)
    rep = {**doc, "workers": doc["workers"] if type(doc["workers"]) is int else w,
           "host": {"id": R.HOST_PINS[where], "name": where}}
    for a, x in arms.items():
        if isinstance(x, dict) and x.get("error") is None:
            priced_output(folder / a, a, x, rep, (outputs or {}).get(a, {}))
            if "results_sha256" not in (arm or {}).get(a, {}):    # the results hash its priced output measured
                x["results_sha256"] = json.loads((folder / a / "done.json").read_text())["results_sha256"]
            x["done_sha256"] = hashlib.sha256((folder / a / "done.json").read_bytes()).hexdigest()
    report = folder / "i0_report.json"
    report.write_text(json.dumps(doc, indent=1))
    return report


def evidence(out: Path, kind: str, workers: int, report: Path, mac: Path | None = None, caps=()) -> dict:
    """`round33_run.py manifest` for an evidence run bound to its I0 report(s); the admitted manifest."""
    argv = ["manifest", "--out", str(out), "--kind", kind, "--arm", KIND_ARM[kind], "--workers", str(workers),
            "--i0-report", str(report), *(["--mac-i0-report", str(mac)] if mac else []), *caps]
    R.main(argv)
    return json.loads((out / "manifest.json").read_text())


def test_frozen_inputs_probe_free_caps_are_refused(pins, tmp_path):
    """Sol r1 finding 6 (FROZEN_INPUTS): 999,999 s and 999,999,999,999 bytes for an evidence arm never admit; caps are
    derived from the frozen table and I0."""
    for kind in ("a", "b1", "b2"):
        with pytest.raises(SystemExit, match="derived|I0 report"):
            R.main(["manifest", "--out", str(tmp_path / kind), "--kind", kind, "--arm", KIND_ARM[kind], "--workers",
                    "11", "--time-cap", "999999", "--disk-cap", "999999999999"])
        assert not (tmp_path / kind / "manifest.json").exists()


@pytest.mark.parametrize("kind,time_cap", [("a", 1800), ("b1", 9000), ("b2", 5400)])
def test_mac_caps_are_the_frozen_table(pins, on_mac, tmp_path, kind, time_cap):
    rep = i0_report(tmp_path / "mac.json", "mac", 15, price=7.5, bpg=200001)
    doc = evidence(tmp_path / "o", kind, 15, rep)
    disk = 500_000_000 if kind == "a" else 200001 * GAMES[kind] * 5 // 4
    assert doc["caps"] == {"time_seconds": time_cap, "disk_bytes": disk}
    assert doc["i0_report_sha256"] == hashlib.sha256(rep.read_bytes()).hexdigest()
    assert doc["i0_mac_report_sha256"] is None
    assert R.admit(tmp_path / "o", i0={"report": rep})["caps"] == doc["caps"]


@pytest.mark.parametrize("workers,price,ok", [(12, 7.2, True), (13, 7.8, True), (12, 7.201, False), (11, 7.2, False)])
def test_mac_worker_count_must_fit_the_price_exactly(pins, on_mac, tmp_path, workers, price, ok):
    """Prereg 8: W >= games x price / cap seconds, decided exactly (12 workers at 7.2 worker-s is b1's boundary)."""
    rep = i0_report(tmp_path / "mac.json", "mac", workers, price=price)
    if ok:
        assert evidence(tmp_path / "o", "b1", workers, rep)["caps"]["time_seconds"] == 9000
    else:
        with pytest.raises(SystemExit, match="does not fit"):
            evidence(tmp_path / "o", "b1", workers, rep)


def test_mac_workers_must_be_the_priced_count(pins, on_mac, tmp_path):
    rep = i0_report(tmp_path / "mac.json", "mac", 15)
    with pytest.raises(SystemExit, match="worker count"):
        evidence(tmp_path / "o", "b1", 16, rep)


def test_linux_needs_the_mac_report_and_converts_the_cap(pins, on_linux, tmp_path):
    lin = i0_report(tmp_path / "linux.json", "linux", 7, price=15.0, bpg=210000)
    with pytest.raises(SystemExit, match="Mac I0 report"):
        evidence(tmp_path / "o1", "b1", 7, lin)
    small = i0_report(tmp_path / "mac11.json", "mac", 11, price=7.2)       # 11 x 9000 / 7.2 = 13,750 < 15,000
    with pytest.raises(SystemExit, match="does not fit"):
        evidence(tmp_path / "o2", "b1", 7, lin, small)
    mac = i0_report(tmp_path / "mac15.json", "mac", 15, price=7.8, bpg=200000)
    doc = evidence(tmp_path / "o3", "b1", 7, lin, mac)
    # Linux cap = Mac cap x (Mac games/s / Linux games/s) = 9000 x (15 / 7.8) / (7 / 15.0) = 37087.9, floored
    assert doc["caps"] == {"time_seconds": 37087, "disk_bytes": 200000 * 15000 * 5 // 4}
    assert doc["i0_mac_report_sha256"] == hashlib.sha256(mac.read_bytes()).hexdigest()
    for arm in ("AO1C", "SHAO1C", "RAO1C"):
        assert doc["i0_done_sha256"][arm] == hashlib.sha256((lin.parent / arm / "done.json").read_bytes()).hexdigest()
        assert doc["i0_done_sha256"][f"mac/{arm}"] == hashlib.sha256((mac.parent / arm / "done.json").read_bytes()).hexdigest()
    big = i0_report(tmp_path / "linuxbig.json", "linux", 7, price=15.0, bpg=260000)   # 260000 > 1.25 x 200000
    with pytest.raises(SystemExit, match="disk cap"):
        evidence(tmp_path / "o4", "b1", 7, big, mac)
    with pytest.raises(SystemExit, match="Mac I0 report.*host"):
        evidence(tmp_path / "o5", "b1", 7, lin, lin)


def test_untimed_finish_probe(pins, on_mac, tmp_path):
    """Sol r2 finding 7 (UNTIMED_FINISH), Interface v2 F: the fit counts the final write, games x finish_seconds /
    priced_games. 12 workers at 7.2 worker-s fill b1's 9000 s exactly, so any final write breaks the fit; at 13 workers
    (8307.7 s of play) 1.0 s per 24 priced games fits (+625 s) and 1.2 s does not (+750 s)."""
    assert evidence(tmp_path / "o1" / "out", "b1", 12, i0_report(tmp_path / "m1.json", "mac", 12, price=7.2))
    with pytest.raises(SystemExit, match="does not fit"):
        evidence(tmp_path / "o2" / "out", "b1", 12, i0_report(tmp_path / "m2.json", "mac", 12, price=7.2, finish=0.01))
    assert evidence(tmp_path / "o3" / "out", "b1", 13, i0_report(tmp_path / "m3.json", "mac", 13, price=7.2, finish=1.0))
    with pytest.raises(SystemExit, match="does not fit"):
        evidence(tmp_path / "o4" / "out", "b1", 13, i0_report(tmp_path / "m4.json", "mac", 13, price=7.2, finish=1.2))


def test_linux_exact_cap_probe(pins, on_linux, tmp_path):
    """Sol r3 finding 4 (LINUX_EXACT_CAP), A1 "Linux eligibility": b1 at Mac W=12, 7.2 worker-s fills 9000 s exactly, so
    the Mac's own final write (0.01 s per 24 games: +6.25 s) breaks the Mac fit and Linux never runs it. With no Mac
    final write, the Linux cap is floor(9000 x (12 / 7.2) / (7 / 6.0)) = floor(12,857.14) = 12,857 s, and Linux W=7 at
    6.0 worker-s needs 12,857.14 s: refused, never rounded up to fit."""
    lin = i0_report(tmp_path / "l1.json", "linux", 7, price=6.0)
    with pytest.raises(SystemExit, match="does not fit"):
        evidence(tmp_path / "o1", "b1", 7, lin, i0_report(tmp_path / "m1.json", "mac", 12, price=7.2, finish=0.01))
    with pytest.raises(SystemExit, match="does not fit"):
        evidence(tmp_path / "o2", "b1", 7, lin, i0_report(tmp_path / "m2.json", "mac", 12, price=7.2))
    doc = evidence(tmp_path / "o3", "b1", 7, lin, i0_report(tmp_path / "m3.json", "mac", 13, price=7.2))
    assert doc["caps"]["time_seconds"] == 13928       # floor(9000 x (13 / 7.2) / (7 / 6.0)) = floor(13,928.57) >= 12,857.14


def test_more_workers_than_games_probe(pins):
    """Sol r3 finding 4: W workers cannot all be priced or play on fewer than W games; W > games is refused."""
    refused(R.build_manifest("fixture", "AO1C", 2, 600, 10**8, {P1: [989000]}, chunk_games=1), "games")
    R.check_manifest(R.build_manifest("fixture", "AO1C", 2, 600, 10**8, {P1: [989000, 989001]}, chunk_games=1))


def test_chunk_concurrency_probe(pins):
    """Sol r2 finding 7 (CHUNK_CONCURRENCY), driver side: a chunk size that leaves fewer than min(W, games) chunks
    (W workers would not all play) is refused: 24 I0 games at W=15 in chunks of 25 (3 chunks) or 2 (12 chunks)."""
    _, deals = R.allocation()
    lists = {P1: deals[:8], "shop26c2p1_s2+ov2": deals[8:16], "shop26c2p1_s3+ov2": deals[16:24]}
    for cg in (25, 2):
        refused(R.build_manifest("I0", "RAO1C", 15, 900, 10**8, lists, chunk_games=cg), "chunk")
    R.check_manifest(R.build_manifest("I0", "RAO1C", 15, 900, 10**8, lists, chunk_games=1))
    refused(R.build_manifest("fixture", "AO1C", 2, 600, 10**8, {P1: [989000, 989001]}), "chunk")
    R.check_manifest(R.build_manifest("fixture", "AO1C", 1, 600, 10**8, {P1: [989000]}))     # 1 game: 1 chunk


def test_pinned_a_fallback_probe(pins, on_linux, tmp_path):
    """Sol r2 finding 8 (PINNED_A_FALLBACK), Interface v2 F: with no Mac I0 report, Linux (a) uses the pinned Mac
    reference 11/7.0 games/s (1800 s x 11/7 = 2,829 games >= 900) with its Linux I0 price, disk projection and fit;
    b1 and b2 never do. A Mac report, when given, decides instead."""
    lin = i0_report(tmp_path / "lin.json", "linux", 2, price=7.0, bpg=215479.5)
    doc = evidence(tmp_path / "o1" / "out", "a", 2, lin)
    # Linux cap = 1800 x (11 / 7) / (2 / 7.0) = 9900
    assert doc["caps"] == {"time_seconds": 9900, "disk_bytes": 500_000_000} and doc["i0_mac_report_sha256"] is None
    for kind in ("b1", "b2"):
        with pytest.raises(SystemExit, match="Mac I0 report"):
            evidence(tmp_path / f"o{kind}" / "out", kind, 2, lin)
    mac = i0_report(tmp_path / "mac.json", "mac", 15, price=7.5)          # 2 games/s: 1800 x 2 / (2 / 7.0) = 12600
    assert evidence(tmp_path / "o2" / "out", "a", 2, lin, mac)["caps"]["time_seconds"] == 12600


def test_a_disk_projection_must_fit_half_a_gigabyte(pins, on_mac, tmp_path):
    rep = i0_report(tmp_path / "mac.json", "mac", 15, bpg=555556)          # 555,556 x 900 > 5 x 10^8
    with pytest.raises(SystemExit, match="disk cap"):
        evidence(tmp_path / "o", "a", 15, rep)


def test_env_not_bound_probe(pins, on_mac, tmp_path, monkeypatch):
    """Sol r1 finding 6 (ENV_NOT_BOUND): an admitted manifest no longer admits once the runtime engine or deps differ
    from the I0 report's."""
    import balatro_wrappers as bw
    import shop26_stage_b as s26
    rep = i0_report(tmp_path / "mac.json", "mac", 15)
    evidence(tmp_path / "o", "b1", 15, rep)
    real_eng, real_deps = bw.engine_provenance, s26.dep_versions
    monkeypatch.setattr(bw, "engine_provenance", lambda: {**real_eng(), "wheel_sha256": "e" * 64})
    with pytest.raises(SystemExit, match="engine"):
        R.admit(tmp_path / "o", i0={"report": rep})
    monkeypatch.setattr(bw, "engine_provenance", real_eng)
    monkeypatch.setattr(s26, "dep_versions", lambda: {**real_deps(), "torch": "9.9.9"})
    with pytest.raises(SystemExit, match="deps"):
        R.admit(tmp_path / "o", i0={"report": rep})


@pytest.mark.parametrize("change,match", [
    ({"tool": "round33 step1"}, "tool"), ({"pass": False}, "pass"), ({"git_head": "0" * 40}, "git"),
    ({"workers": 14}, "worker count"), ({"host": {"id": "x", "name": "mac"}}, "host"),
    ({"code_pins": {"round33_run.py": "0" * 64}}, "code"), ({"workers": "15"}, "'workers' must be int"),
    ({"host": {"name": "mac"}}, "host"),
    ({"arms": {}}, "RAO1C"), ({"arms": {"RAO1C": {"pass": False, "price_worker_s": 7.0, "bytes_per_game": 1}}}, "pass"),
    ({"arms": {"RAO1C": {"pass": True, "price_worker_s": 0, "bytes_per_game": 1}}}, "price_worker_s"),
    ({"arms": {"RAO1C": {"pass": True, "price_worker_s": "NaN", "bytes_per_game": 1}}}, "price_worker_s"),
    ({"arms": {"RAO1C": {"pass": True, "price_worker_s": 7.0, "bytes_per_game": True}}}, "bytes_per_game")])
def test_an_i0_report_that_does_not_bind_is_refused(pins, on_mac, tmp_path, change, match):
    rep = i0_report(tmp_path / "mac.json", "mac", 15, **change)
    with pytest.raises(SystemExit, match=match):
        evidence(tmp_path / "o", "b1", 15, rep)


@pytest.mark.parametrize("claim,measured", [
    ({"price_worker_s": 0.01, "bytes_per_game": 1}, {"price": 7.0, "bpg": 200000}),     # the probe: a cheap claim
    ({}, {"price": 9.202}),                                              # the output measured another price
    ({}, {"bpg": 250000}),                                               # ... other bytes
    ({}, {"finish": 4.5}),                                               # ... another final write
    ({}, {"n": 36}),                                                     # ... another played roster
    ({}, {"swaps": 1}),                                                  # ... a coverage miss (1 of 2 trades)
    ({}, {"workers": 14}),                                               # ... at another W
    ({"results_sha256": "0" * 64}, {}),                                  # ... other results
    ({"price_worker_s": 0.01}, {"price": 7.0, "per_game": 0.01}),        # a per-game price its worker-s do not give
    ({}, {"engine": {"version": "0.0.0", "wheel": "x", "wheel_sha256": "0" * 64}})])   # games on another engine
def test_report_price_not_tied_probe(pins, on_mac, tmp_path, claim, measured):
    """Sol r3 finding 3 (REPORT_PRICE_NOT_TIED): admission trusts no summary number in the I0 report. It certifies the
    priced output of each arm it reads beside the report (OUT/<arm>) and derives the roster, price, bytes, final write,
    coverage and W from it; a report whose own fields differ from its outputs' is refused, even with a valid claimed
    prefix and every pass flag set."""
    rep = i0_report(tmp_path / "mac.json", "mac", 15, arm={"RAO1C": claim}, outputs={"RAO1C": measured})
    with pytest.raises(SystemExit, match="priced output|certif|done.json"):
        evidence(tmp_path / "o", "b1", 15, rep)
    assert not (tmp_path / "o" / "manifest.json").exists()


@pytest.mark.parametrize("arm", ["AO1C", "SHAO1C", "RAO1C"])
def test_each_read_arm_needs_its_certified_priced_output(pins, on_mac, tmp_path, arm):
    """The report is an index: an arm whose checks admission reads has its priced output in the report's folder, and
    that output certifies (here one checkpoint changed after its done.json)."""
    rep = i0_report(tmp_path / "mac.json", "mac", 15)
    ck = sorted((rep.parent / arm / "ckpt").iterdir())[0]
    ck.write_text(ck.read_text().replace('"seconds": 0.5', '"seconds": 0.6', 1))
    with pytest.raises(SystemExit, match="ckpt|certif"):
        evidence(tmp_path / "o", "b1", 15, rep)
    rep2 = i0_report(tmp_path / "mac2.json", "mac", 15)
    os.replace(rep2.parent / arm, tmp_path / "aside")
    with pytest.raises(SystemExit, match="priced output|done.json|manifest"):
        evidence(tmp_path / "o2", "b1", 15, rep2)


def test_the_manifest_pins_the_priced_outputs(pins, on_mac, tmp_path):
    """The evidence manifest pins the I0 report's sha256 and each read arm's priced-output ckpt_set_sha256; a priced
    output re-run after the manifest (other records, still certifying) no longer admits."""
    rep = i0_report(tmp_path / "mac.json", "mac", 15)
    doc = evidence(tmp_path / "o", "b1", 15, rep)
    sets = {a: json.loads((rep.parent / a / "done.json").read_text())["ckpt_set_sha256"]
            for a in ("AO1C", "SHAO1C", "RAO1C")}
    assert doc["i0_ckpt_set_sha256"] == sets and doc["i0_report_sha256"] == hashlib.sha256(rep.read_bytes()).hexdigest()
    assert doc["i0_done_sha256"] == {
        a: hashlib.sha256((rep.parent / a / "done.json").read_bytes()).hexdigest() for a in sets
    }
    # The manifest also refuses an incorrect receipt hash even when the report and OUT agree.
    refused({**doc, "i0_done_sha256": {**doc["i0_done_sha256"], "SHAO1C": "0" * 64}}, "i0_done_sha256",
            {"report": rep})
    import shutil
    shutil.rmtree(rep.parent / "SHAO1C")                                 # scratch only: the test's own tmp folder
    priced_output(rep.parent / "SHAO1C", "SHAO1C", {"priced_games": 24, "roster_sha256": roster_sha(24)},
                  {**json.loads(rep.read_text()), "workers": 15}, {"swaps": 3})
    with pytest.raises(SystemExit, match="done_sha256"):
        R.admit(tmp_path / "o", i0={"report": rep})


def test_report_sha_is_bound(pins, on_mac, tmp_path):
    rep = i0_report(tmp_path / "mac.json", "mac", 15)
    evidence(tmp_path / "o", "b1", 15, rep)
    rep.write_text(rep.read_text() + " ")                                 # the same report, other bytes
    with pytest.raises(SystemExit, match="i0_report_sha256"):
        R.admit(tmp_path / "o", i0={"report": rep})
    with pytest.raises(SystemExit, match="I0 report"):
        R.admit(tmp_path / "o")


def test_evidence_caps_given_by_hand_are_refused(pins, on_mac, tmp_path):
    rep = i0_report(tmp_path / "mac.json", "mac", 15)
    with pytest.raises(SystemExit, match="derived"):
        evidence(tmp_path / "o", "b1", 15, rep, caps=("--time-cap", "9000", "--disk-cap", "3750000000"))


def test_nonfrozen_report_probe(pins, on_mac, tmp_path):
    """Sol r2 finding 2 (NONFROZEN_REPORT): a passing "round33 i0" report for the Mac at W=15 whose list hash and RAO1C
    roster are a development list's, with 8 priced games and a one-trade coverage miss, never admits b1."""
    dev = "order\tagent\tdeal\tpart\n" + "".join(f"{i}\t{P1}\t{974000 + i}\tbase\n" for i in range(8))
    rep = i0_report(tmp_path / "mac.json", "mac", 15, i0_list_sha256=sha(dev),
                    arm={"RAO1C": {"roster_sha256": sha(dev), "priced_games": 8, "games": 8,
                                   "coverage": {"r_trades": 1}, "coverage_pass": False}})
    with pytest.raises(SystemExit, match="i0_list|roster|coverage"):
        evidence(tmp_path / "o", "b1", 15, rep)
    assert not (tmp_path / "o" / "manifest.json").exists()


@pytest.mark.parametrize("top,arm,match", [
    ({"i0_list_sha256": "1" * 64}, None, "i0_list_sha256"),
    ({"tree_clean": False}, None, "tree_clean"), ({"tree_clean": "yes"}, None, "tree_clean"),
    ({"optimize": 1}, None, "optimi"), ({"optimize": None}, None, "optimize"),
    ({}, {"RAO1C": {"roster_sha256": "2" * 64}}, "roster"),
    ({}, {"RAO1C": {"roster_sha256": roster_sha(23), "priced_games": 23}}, "roster"),       # short of the 24 base
    ({}, {"RAO1C": {"priced_games": 8}}, "priced_games"),
    ({}, {"RAO1C": {"roster_sha256": roster_sha(30), "priced_games": 24}}, "roster|priced_games"),
    ({}, {"RAO1C": {"priced_games": 24.0}}, "priced_games"),
    ({}, {"RAO1C": {"coverage_pass": False}}, "coverage"),
    ({}, {"RAO1C": {"error": "AssertionError: mask"}}, "error"),
    ({}, {"AO1C": {"checks": {"i": {"pass": False}}}}, r"AO1C.*\bi\b"),
    ({}, {"SHAO1C": {"checks": {}}}, r"SHAO1C.*\bii\b"),
    ({}, {"RAO1C": {"checks": {"iii": {"pass": True}, "iv": {"pass": True}}}}, "passes_agree"),
    ({}, {"RAO1C": {"checks": {"iii": {"pass": True}, "iv": {"pass": 1}, "passes_agree": {"pass": True}}}}, "iv"),
    ({}, {"RAO1C": {"checks": {"iii": True, "iv": {"pass": True}, "passes_agree": {"pass": True}}}}, "iii"),
    ({}, {"RAO1C": {"finish_seconds": -1}}, "finish_seconds"), ({}, {"RAO1C": {"finish_seconds": None}}, "finish")])
def test_an_i0_report_must_be_the_frozen_complete_batch(pins, on_mac, tmp_path, top, arm, match):
    """Interface v2 D and E: the frozen list, a clean tree and plain Python at I0; the arm's roster a prefix of the
    frozen list (24 base rows, then extension rows) of `priced_games` rows; every blocking check and the arm's own
    passing."""
    rep = i0_report(tmp_path / "mac.json", "mac", 15, arm=arm, **top)
    with pytest.raises(SystemExit, match=match):
        evidence(tmp_path / "o", "b1", 15, rep)


@pytest.mark.parametrize("kind,arm,ok", [
    ("a", {"RAO1C": {"coverage_pass": False, "coverage": {"count": 1}}}, True),      # b1's coverage miss: b1 only
    ("b1", {"RAO1C": {"coverage_pass": False}}, False),
    ("a", {"RAO1C": {"checks": {"iii": {"pass": True}, "iv": {"pass": False}, "passes_agree": {"pass": True}}}},
     False),                                                                            # RAO1C's checks block every run
    ("b2", {"AO1C": {"checks": {"i": {"pass": False}}}}, False),
    ("a", {"RR78AO1C": {"pass": False, "error": "RR only", "coverage_pass": False,
                        "checks": {"iii": {"pass": False}}}}, True),                   # a b2-only failure: b2 only
    ("b1", {"RR78AO1C": {"pass": False, "error": "RR only", "coverage_pass": False,
                         "checks": {"iii": {"pass": False}}}}, True),
    ("b2", {"RR78AO1C": {"error": "RR only"}}, False),
    ("b2", {"RR78AO1C": {"coverage_pass": False}}, False),
    ("b2", {"RR78AO1C": {"checks": {"iii": {"pass": True}, "iv": {"pass": False}, "passes_agree": {"pass": True}}}},
     False),
    ("b2", {"RR78AO1C": {"checks": {"iii": {"pass": True}, "iv": {"pass": True}}}}, False),
    ("b1", {"RAO1C": {"roster_sha256": roster_sha(36), "priced_games": 36, "games": 36}}, True),   # extended, priced
    ("b2", {"RR78AO1C": {"roster_sha256": roster_sha(60), "priced_games": 60, "games": 60}}, True)])
def test_each_run_reads_the_blocking_checks_and_its_own(pins, on_mac, tmp_path, kind, arm, ok):
    rep = i0_report(tmp_path / "mac.json", "mac", 15, arm=arm)
    if ok:
        assert evidence(tmp_path / "o", kind, 15, rep)["kind"] == kind
    else:
        with pytest.raises(SystemExit):
            evidence(tmp_path / "o", kind, 15, rep)


def test_the_committed_i0_list_must_hash_to_the_pin(pins, on_mac, tmp_path, monkeypatch):
    rep = i0_report(tmp_path / "mac.json", "mac", 15)
    bad = tmp_path / "i0_list.tsv"
    bad.write_text(I0_LIST.read_text().replace("939207", "939208", 1))
    monkeypatch.setattr(R, "I0_LIST", bad, raising=False)
    with pytest.raises(SystemExit, match="i0_list.tsv"):
        evidence(tmp_path / "o", "b1", 15, rep)


def test_an_evidence_launch_needs_a_clean_tree(pins, on_mac, tmp_path, monkeypatch):
    """Interface v2 E: the launch tree is clean (tracked files, and every pinned code file tracked), so the code pins
    are the commit's. Development kinds do not need it."""
    rep = i0_report(tmp_path / "mac.json", "mac", 15)
    monkeypatch.setattr(R, "tree_clean", lambda *a, **k: False, raising=False)
    with pytest.raises(SystemExit, match="clean"):
        evidence(tmp_path / "o", "b1", 15, rep)
    R.check_manifest(R.build_manifest("fixture", "AO1C", 1, 600, 10**8, {P1: [989000]}))


def test_tree_clean_reads_git(tmp_path):
    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True,
                       capture_output=True)
    git("init", "-q")
    (tmp_path / "a.py").write_text("x = 1\n")
    git("add", "a.py")
    git("commit", "-q", "-m", "a")
    assert R.tree_clean(tmp_path, ["a.py"])
    (tmp_path / "a.py").write_text("x = 2\n")
    assert not R.tree_clean(tmp_path, ["a.py"])                          # a tracked file changed
    (tmp_path / "a.py").write_text("x = 1\n")
    (tmp_path / "b.py").write_text("y = 1\n")
    assert R.tree_clean(tmp_path, ["a.py"])                              # untracked files elsewhere are not code
    assert not R.tree_clean(tmp_path, ["a.py", "b.py"])                  # a pinned code file is untracked


def optimized(code: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-O", "-c", f"import sys; sys.path.insert(0, {str(ROOT / 'scripts')!r});"
                           f"import round33_run as R; assert not __debug__; {code}"], capture_output=True, text=True)


@pytest.mark.parametrize("call", ["R.check_manifest({})", "R.pool_init(None)",
                                  f"R.build_manifest('fixture', 'AO1C', 1, 600, 10**8, {{{P1!r}: [989000]}})"])
def test_optimized_launch_admitted_probe(call):
    """Sol r2 finding 3 (OPTIMIZED_LAUNCH_ADMITTED): under `python -O` (assertions stripped) admission and every pool
    worker refuse before anything else."""
    got = optimized(call)
    assert got.returncode != 0 and "optimiz" in got.stderr, got.stderr[-800:]


@FORK
def test_a_worker_that_refuses_to_start_stops_the_run(tmp_path, monkeypatch):
    """A pool initializer that refuses (an optimized worker) breaks the pool: the run stops non-zero with invalid.json,
    it never hangs."""
    def refuse(stop):
        raise SystemExit("round33: a pool worker runs optimized")
    monkeypatch.setattr(R, "pool_init", refuse)
    monkeypatch.setattr(R, "chunks", lambda doc: [((P1, "AO1C", 1, (d,), {}), f"_part{i}of2")
                                                  for i, d in enumerate([989000, 989001])])
    out = tmp_path / "out"
    out.mkdir()
    t0 = time.time()
    with pytest.raises(SystemExit):
        R.play(out, {"deals": {"lists": {P1: [989000, 989001]}}, "workers": 2, "arm": "AO1C", "chunk_games": 1})
    assert time.time() - t0 < 20 and (out / "invalid.json").exists()


# ------------------------------------------------------------------------------------------------ the run
def test_evidence_runs_start_only_under_their_watchdog(b1, mac_i0, tmp_path, monkeypatch):
    out = tmp_path / "out" / "out"
    R.write_manifest(out, b1, mac_i0)
    monkeypatch.delenv(W.ENV, raising=False)
    with pytest.raises(SystemExit, match="only under round33_watchdog"):
        R.run(out, i0=mac_i0)
    caps = {"out": str(out.resolve()), "time_seconds": 9000, "disk_bytes": 3_750_000_000}
    assert b1["caps"] == {k: caps[k] for k in ("time_seconds", "disk_bytes")}
    for wrong in ({"time_seconds": 9001}, {"disk_bytes": 3_750_000_001}, {"out": str(out / "other")}):
        monkeypatch.setenv(W.ENV, json.dumps({**caps, **wrong}))
        with pytest.raises(SystemExit, match="the watchdog enforces"):
            R.run(out, i0=mac_i0)


def test_a_capped_or_done_out_is_never_played(b1, mac_i0, tmp_path):
    out = tmp_path / "capped" / "out"
    R.write_manifest(out, b1, mac_i0)
    (out / W.CAPPED).write_text("{}")
    with pytest.raises(SystemExit, match="capped run never starts again"):
        R.run(out)
    with pytest.raises(SystemExit, match="is not written"):
        R.write_atomic(out, "results.json", "{}")
    assert not (out / "results.json").exists() and not (out / "results.json.tmp").exists()
    done = tmp_path / "done" / "out"
    R.write_manifest(done, b1, mac_i0)
    (done / "done.json").write_text('{"games": 15000}')
    with pytest.raises(SystemExit, match="never run again"):
        R.run(done)


def test_chunks_are_contiguous_and_cover_each_list_in_order(mac_i0):
    doc = ev("b2", mac_i0)
    got = R.chunks(doc)
    assert len(got) == 15 * 20 and all(len(job[3]) == 25 for job, _ in got)
    p1 = [d for job, _ in got if job[0] == P1 for d in job[3]]
    assert p1 == list(range(939000, 939500)) and got[0][1] == "_part0of20"


def test_a_stream_the_merge_drops_is_refused():
    """merge_chunks extends only rust_shop_panel.STREAMS; a chunk stream outside them must not shrink silently."""
    from rust_shop_panel import merge_chunks

    def part(seed):
        return {"agent": P1, "arm": "AO1C", "identity": {}, "rows": [{"seed": seed}], "events": [{"seed": seed}],
                "x_log": [{"seed": seed}], "seconds": 1.0}
    parts = [part(989000), part(989001)]
    with pytest.raises(SystemExit, match="merged x_log has 1 rows, its chunks 2"):
        R.check_merged(parts, merge_chunks(copy.deepcopy(parts)))
    whole = [{k: v for k, v in p.items() if k != "x_log"} for p in parts]
    R.check_merged(whole, merge_chunks(copy.deepcopy(whole)))


@needs_model
def test_fixture_run_resumes_and_finalizes(tmp_path, monkeypatch):
    """Two fixture games on 2 workers, one per chunk: results.json in the list form finalize_panel and ao_check accept;
    a restart replays no game; a failed check writes invalid.json and no results."""
    import shutil

    import ao_check
    import finalize_panel
    monkeypatch.delenv(W.ENV, raising=False)
    out = tmp_path / "out"
    R.write_manifest(out, R.build_manifest("fixture", "AO1C", 2, 600, 10**8, {P1: [989001, 989000]}, chunk_games=1))
    done = R.run(out)
    assert (done["games"], done["played"], done["cached"], done["workers"], done["chunks"]) == (2, 2, 0, 2, 2)
    assert done["worker_s_per_game"] > 0 and done["bytes"] == W.tree_bytes(out) - (out / "done.json").stat().st_size
    data = json.loads((out / "results.json").read_text())
    assert data["seed_offset"] is None and data["round33"]["manifest_sha256"] == R.manifest_sha(out)
    # Sol r1 finding 4, driver side: done.json binds the results bytes and states the checks it passed
    assert done["results_sha256"] == hashlib.sha256((out / "results.json").read_bytes()).hexdigest()
    assert (done["validity"], done["ao_check"], done["kind"], done["arm"]) == ([], "pass", "fixture", "AO1C")
    assert json.loads((out / "done.json").read_text()) == done
    assert [x["seed"] for x in data["results"][0]["rows"]] == [989000, 989001]
    ckpt = sorted(p.name for p in (out / "ckpt").iterdir())
    assert ckpt == [f"{P1}_AO1C_part0of2.jsonl", f"{P1}_AO1C_part1of2.jsonl"]
    ao_check.refuse(data, "fixture")
    fin = tmp_path / "fin"
    shutil.copytree(out, fin)
    assert sorted(done["ckpt_sha256"]) == ckpt and R.certify(out) == done
    finalize_panel.finalize(fin)
    assert (fin / "results.json.gz").exists()
    assert R.certify(fin) == done                                          # the .gz forms bind the same bytes

    (out / "results.json").unlink()                                       # a run stopped before its final write
    (out / "done.json").unlink()
    again = R.run(out)
    assert (again["played"], again["cached"]) == (0, 2)
    assert json.loads((out / "results.json").read_text())["results"][0]["rows"] == data["results"][0]["rows"]
    assert [R.ckpt_lines(out / "ckpt" / n) for n in ckpt] == [1, 1]

    (out / "results.json").unlink()
    (out / "done.json").unlink()
    monkeypatch.setattr(R, "validity", lambda r, arm: ["steps not reconciled on 1 game"])
    with pytest.raises(SystemExit, match="fails its checks"):
        R.run(out)
    assert not (out / "results.json").exists() and not (out / "done.json").exists()
    assert "steps not reconciled" in (out / "invalid.json").read_text()




@FORK
@pytest.mark.parametrize("workers", [1, 2])
def test_pool_assertion_probe_stops_every_later_chunk(tmp_path, monkeypatch, workers):
    """Sol r1 finding 7 (POOL_ASSERTION): four synthetic chunks, the first raises a mask assertion. No later chunk
    starts on the failing worker, an in-flight chunk on another worker is killed, OUT/invalid.json holds the error, no
    results.json, and the driver exits non-zero within seconds (each other chunk would sleep 20 s)."""
    import rust_shop_panel as rsp
    started = tmp_path / "started.txt"

    def fake_run_job(job, ckpt, tag, offer_log):
        with open(started, "a") as f:
            f.write(tag + "\n")
        if tag == "_part0of4":
            raise AssertionError("shadow: the policy mask rejects the chosen sale")
        time.sleep(20)
        return {"agent": job[0], "arm": job[1], "identity": {}, "rows": [], "seconds": 0.0}
    monkeypatch.setattr(rsp, "run_job", fake_run_job)
    deals = [989000, 989001, 989002, 989003]
    monkeypatch.setattr(R, "chunks", lambda doc: [((P1, "AO1C", 1, (d,), {}), f"_part{i}of4")
                                                  for i, d in enumerate(deals)])
    doc = {"deals": {"lists": {P1: deals}}, "workers": workers, "arm": "AO1C", "chunk_games": 1}
    out = tmp_path / "out"
    out.mkdir()
    t0 = time.time()
    with pytest.raises(SystemExit) as e:
        R.play(out, doc)
    took = time.time() - t0
    assert e.value.code not in (0, None)
    tags = started.read_text().split()
    assert "_part0of4" in tags and set(tags) <= ({"_part0of4"} if workers == 1 else {"_part0of4", "_part1of4"})
    assert took < 10, f"play returned after {took:.1f} s: later or in-flight chunks kept playing"
    assert "policy mask rejects" in json.loads((out / "invalid.json").read_text())["error"]
    assert not (out / "results.json").exists()


@FORK
def test_the_driver_stops_when_its_watchdog_dies(tmp_path, monkeypatch):
    """Under a watchdog, the driver whose parent (the watchdog) has gone stops its pool and exits non-zero within a
    second or two, so no game plays unwatched (a relaunched watchdog counts one tick for the gap). The OUT stays
    resumable: no invalid.json."""
    import rust_shop_panel as rsp
    started = tmp_path / "started.txt"

    def fake_run_job(job, ckpt, tag, offer_log):
        with open(started, "a") as f:
            f.write(tag + "\n")
        time.sleep(5)
        return {"agent": job[0], "arm": job[1], "identity": {}, "rows": [], "seconds": 0.0}
    monkeypatch.setattr(rsp, "run_job", fake_run_job)
    deals = [989000, 989001, 989002, 989003]
    monkeypatch.setattr(R, "chunks", lambda doc: [((P1, "AO1C", 1, (d,), {}), f"_part{i}of4")
                                                  for i, d in enumerate(deals)])
    monkeypatch.setenv(W.ENV, json.dumps({"out": str(tmp_path / "out"), "pid": os.getppid()}))
    real, calls = os.getppid(), []

    def getppid():
        calls.append(1)
        return real if len(calls) == 1 else 1                            # the watchdog is gone after the first look
    monkeypatch.setattr(os, "getppid", getppid)
    out = tmp_path / "out"
    out.mkdir()
    t0 = time.time()
    with pytest.raises(SystemExit, match="watchdog"):
        R.play(out, {"deals": {"lists": {P1: deals}}, "workers": 2, "arm": "AO1C", "chunk_games": 1})
    assert time.time() - t0 < 4
    assert set(started.read_text().split()) <= {"_part0of4", "_part1of4"}
    assert not (out / "invalid.json").exists() and not (out / "results.json").exists()


def test_an_invalid_out_never_starts_again(b1, mac_i0, tmp_path):
    """An unresolved run (OUT/invalid.json) stays unresolved: a second run never reaches done.json."""
    out = tmp_path / "out" / "out"
    R.write_manifest(out, b1, mac_i0)
    (out / "invalid.json").write_text('{"error": "AssertionError: mask"}')
    with pytest.raises(SystemExit, match="invalid.json"):
        R.run(out, i0=mac_i0)
    assert not (out / "done.json").exists()


# ------------------------------------------------------------------------------------------------ the cap watchdog
WATCHDOG =ROOT / "scripts" / "round33_watchdog.py"
TICK = "0.1"


def watchdog(out: Path, child: str, time_cap="60", disk_cap="100000000", grace="1", wait=True, mac=None,
             tick=TICK):
    """The watchdog on `child`; `mac` True or False runs it under the Mac or the Linux host rule
    (round33_watchdog.MAC) on any host; None, this host's rule."""
    args = ["--out", str(out), "--time-cap", time_cap, "--disk-cap", disk_cap, "--tick", tick, "--grace", grace, "--",
            sys.executable, "-c", child]
    cmd = [sys.executable, str(WATCHDOG), *args]
    if mac is not None:
        cmd = [sys.executable, "-c", f"import sys; sys.path.insert(0, {str(ROOT / 'scripts')!r})\n"
               f"import round33_watchdog as W; W.MAC = {mac!r}; sys.exit(W.main({args!r}))"]
    proc = subprocess.Popen(cmd)
    if wait:
        proc.wait(timeout=60)
    return proc


def ledger(out: Path) -> list[dict]:
    lines = (out / W.LEDGER).read_text().splitlines()
    assert lines[0].split("\t") == list(W.COLUMNS)
    return [dict(zip(W.COLUMNS, x.split("\t"))) for x in lines[1:]]


def exit_code(out: Path) -> str:
    return W.exit_path(out).read_text().strip()


def started_child(out: Path) -> int:
    """The child pid of the running segment's `start` row, once the watchdog has logged it (never 0: a signal to
    process group 0 would hit the test itself)."""
    for _ in range(500):
        rows = ledger(out) if (out / W.LEDGER).exists() else []
        if rows and rows[-1]["event"] != "spawn" and any(r["event"] == "start" for r in rows):
            child = int([r for r in rows if r["event"] == "start"][-1]["child"])
            assert child > 0
            return child
        time.sleep(0.01)
    raise AssertionError("the watchdog never logged its start row")


def test_watchdog_passes_a_finished_child_and_its_exit_code(tmp_path):
    out = tmp_path / "out"
    proc = watchdog(out, "import time, sys; time.sleep(0.6); sys.exit(5)")
    assert proc.returncode == 5 and exit_code(out) == "5" and not (out / W.CAPPED).exists()
    rows = ledger(out)
    assert [r["event"] for r in rows[:2]] == ["spawn", "start"] and rows[-1]["event"] == "exit" and len(rows) >= 6
    assert 0.5 < float(rows[-1]["active"]) < 1.5
    assert sum(float(r["counted"]) for r in rows) == pytest.approx(float(rows[-1]["active"]), abs=0.01)


def test_watchdog_tells_the_child_its_caps(tmp_path):
    out = tmp_path / "out"
    child = f"import os; open({str(tmp_path / 'env.json')!r}, 'w').write(os.environ['{W.ENV}'])"
    proc = watchdog(out, child, time_cap="77", disk_cap="1234")
    assert proc.returncode == 0
    assert json.loads((tmp_path / "env.json").read_text()) == {"out": str(out.resolve()), "time_seconds": 77.0,
                                                             "disk_bytes": 1234, "segment": 1, "pid": proc.pid}


def test_watchdog_stops_the_child_group_at_the_time_cap(tmp_path):
    out = tmp_path / "out"
    t0 = time.time()
    proc = watchdog(out, "import time; time.sleep(30)", time_cap="1.0")
    assert proc.returncode == W.CAPPED_EXIT and time.time() - t0 < 5
    cap = json.loads((out / W.CAPPED).read_text())
    assert cap["reason"] == "time" and 1.0 <= cap["active_seconds"] < 1.3
    assert exit_code(out) == str(W.CAPPED_EXIT)            # the cap verdict, not the child's -SIGTERM


def test_watchdog_kills_a_child_that_ignores_term(tmp_path):
    out = tmp_path / "out"
    child = "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(30)"
    proc = watchdog(out, child, time_cap="0.5", grace="0.5")
    assert proc.returncode == W.CAPPED_EXIT and exit_code(out) == str(W.CAPPED_EXIT)


def test_watchdog_stops_the_child_at_the_disk_cap(tmp_path):
    out = tmp_path / "out"
    child = f"import time; open({str(out / 'big.bin')!r}, 'wb').write(b'x' * 2_000_000); time.sleep(30)"
    proc = watchdog(out, child, disk_cap="1000000")
    cap = json.loads((out / W.CAPPED).read_text())
    assert proc.returncode == W.CAPPED_EXIT and cap["reason"] == "disk" and cap["bytes"] >= 2_000_000


def test_watchdog_covers_the_final_write_and_kills_orphans(tmp_path):
    """A child that leaves a grandchild in its group and exits right after writing over the disk cap: capped, and
    the grandchild is killed."""
    out = tmp_path / "out"
    pidf = tmp_path / "grandchild.pid"
    child = (f"import subprocess, sys, time; p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']);"
             f"open({str(pidf)!r}, 'w').write(str(p.pid)); time.sleep(0.3);"
             f"open({str(out / 'results.json')!r}, 'wb').write(b'x' * 2_000_000)")
    proc = watchdog(out, child, disk_cap="1000000")
    assert proc.returncode == W.CAPPED_EXIT and exit_code(out) == str(W.CAPPED_EXIT)
    assert json.loads((out / W.CAPPED).read_text())["reason"] == "disk"
    pid = int(pidf.read_text())
    time.sleep(0.2)
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


def test_watchdog_resumes_the_sum_across_segments_and_caps_the_total(tmp_path):
    """Mac rule (a clean stop's gap is not charged): the active total sums the segments and the cap holds on it."""
    out, unfinished = tmp_path / "out", "import sys, time; time.sleep(0.6); sys.exit(1)"   # exit 0 finishes an OUT
    assert watchdog(out, unfinished, mac=True).returncode == 1
    first = float(ledger(out)[-1]["active"])
    assert watchdog(out, unfinished, mac=True).returncode == 1
    rows = ledger(out)
    assert {r["segment"] for r in rows} == {"1", "2"}
    assert float(rows[-1]["active"]) == pytest.approx(first + 0.6, abs=0.35)
    assert all(float(r["counted"]) < 0.1 for r in rows if r["event"] == "start")       # spawn to start: counted
    assert len(list(tmp_path.glob("out.exit.*"))) == 1 and exit_code(out) == "1"      # the stale exit file kept aside
    total = float(rows[-1]["active"])
    t0 = time.time()
    assert watchdog(out, "import time; time.sleep(30)", time_cap=str(total + 0.5), mac=True).returncode == W.CAPPED_EXIT
    assert time.time() - t0 < 3
    assert json.loads((out / W.CAPPED).read_text())["active_seconds"] == pytest.approx(total + 0.5, abs=0.2)


def test_watchdog_never_restarts_a_capped_run(tmp_path):
    out = tmp_path / "out"
    watchdog(out, "import time; time.sleep(30)", time_cap="0.3")
    marker = tmp_path / "started"
    proc = watchdog(out, f"open({str(marker)!r}, 'w')")
    assert proc.returncode == W.CAPPED_EXIT and not marker.exists() and exit_code(out) == str(W.CAPPED_EXIT)
    out2 = tmp_path / "out2"                                            # a ledger already at the cap: capped at start
    write_ledger(out2, [{"segment": 1, "event": "exit", "counted": "5", "active": "5.000", "tick": "0.1", "code": "1",
                         "boot": W.boot_id(), "clock": f"{W.recovery_clock():.3f}"}])
    assert watchdog(out2, f"open({str(marker)!r}, 'w')", time_cap="5").returncode == W.CAPPED_EXIT
    assert not marker.exists() and json.loads((out2 / W.CAPPED).read_text())["reason"] == "time"


def test_watchdog_counts_a_pause_made_by_hand(tmp_path):
    """The watchdog and the child's group stopped by hand together for 1.5 s: counted (no interval is ever excluded),
    so the ledger never under-counts."""
    out = tmp_path / "out"
    proc = watchdog(out, "import time; [time.sleep(0.05) for _ in range(30)]", wait=False)
    time.sleep(0.5)
    child = started_child(out)
    os.kill(proc.pid, signal.SIGSTOP)
    os.killpg(child, signal.SIGSTOP)
    time.sleep(1.5)
    os.killpg(child, signal.SIGCONT)
    os.kill(proc.pid, signal.SIGCONT)
    assert proc.wait(timeout=30) == 0
    rows = ledger(out)
    assert float(rows[-1]["active"]) > 2.5                               # about 1.5 s of play plus the 1.5 s stop


def test_watchdog_under_nohup_ignores_a_hangup(tmp_path):
    """Launched with SIGHUP ignored (nohup), the watchdog keeps it ignored: a hangup leaves the run going."""
    out = tmp_path / "out"
    cmd = [sys.executable, str(WATCHDOG), "--out", str(out), "--time-cap", "60", "--disk-cap", "100000000", "--tick",
           TICK, "--", sys.executable, "-c", "import time; time.sleep(1.0)"]
    proc = subprocess.Popen(cmd, preexec_fn=lambda: signal.signal(signal.SIGHUP, signal.SIG_IGN))
    time.sleep(0.4)
    os.kill(proc.pid, signal.SIGHUP)
    os.killpg(started_child(out), signal.SIGHUP)
    assert proc.wait(timeout=30) == 0 and exit_code(out) == "0"


FINISHED_CHILD = r"""
import hashlib, json, os, pathlib, sys
o = pathlib.Path(OUT)
(o / 'ckpt').mkdir(parents=True, exist_ok=True)
(o / 'manifest.json').write_text(json.dumps({'kind': KIND, 'arm': 'RAO1C',
                                             'caps': {'time_seconds': 60, 'disk_bytes': 100000000}}))
ck = {}
for n in ('a_RAO1C_part0of2.jsonl', 'a_RAO1C_part1of2.jsonl'):
    b = (json.dumps({'seed': n}) + '\n').encode()
    (o / 'ckpt' / n).write_bytes(b)
    ck[n] = hashlib.sha256(b).hexdigest()
r = json.dumps({'results': [], 'pad': 'x' * PAD})
(o / 'results.json').write_text(r)
d = {'kind': KIND, 'arm': 'RAO1C', 'validity': [], 'ao_check': 'pass',
     'manifest_sha256': hashlib.sha256((o / 'manifest.json').read_bytes()).hexdigest(),
     'results_sha256': hashlib.sha256(r.encode()).hexdigest(), 'ckpt_sha256': ck,
     'ckpt_set_sha256': hashlib.sha256(''.join(f'{k}\t{v}\n' for k, v in sorted(ck.items())).encode()).hexdigest(),
     'segment': json.loads(os.environ.get('ROUND33_WATCHDOG', '{}')).get('segment'), 'games': 2}
reg = o.resolve().parent / 'round33_launches.tsv'          # admission's launch row (round33_run.register)
if KIND in ('a', 'b1', 'b2') and not reg.exists():
    reg.write_text('kind\tout\tmanifest_sha256\tutc\n' + f"{KIND}\t{o.resolve().name}\t{d['manifest_sha256']}\tt\n")
(o / 'done.json').write_text(json.dumps(d))
sys.exit(CODE)
"""


def finished_child(out: Path, pad: int = 0, kind: str = "b1", code: int = 0) -> str:
    """A child that writes a finished b1-like OUT (a manifest with its kind and caps, two checkpoints, results, and a
    done.json bound to all three and to its watchdog segment, as the driver writes it) and exits `code`; `pad` bytes of
    results push OUT over a disk cap on the final write."""
    return f"OUT, PAD, KIND, CODE = {str(out)!r}, {pad}, {kind!r}, {code}\n" + FINISHED_CHILD


def driver_child(out: Path) -> str:
    """The real driver, `round33_run.py run --out OUT`, as a watchdog's child."""
    return (f"import sys; sys.path.insert(0, {str(ROOT / 'scripts')!r}); import round33_run as R; "
            f"R.main(['run', '--out', {str(out)!r}])")


FAKE_DRIVER = r"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, SCRIPTS)
import round33_run as R

def play(out, doc):                    # the games, as cached checkpoint lines (no engine)
    f, rows = out / 'ckpt' / 'p_AO1C.jsonl', [{'seed': d} for d in doc['deals']['lists'][AGENT]]
    played = 0 if f.exists() else len(rows)
    f.parent.mkdir(exist_ok=True)
    if played:
        f.write_text(''.join(json.dumps(r) + '\n' for r in rows))
    return [{'agent': AGENT, 'arm': 'AO1C', 'rows': rows}], 1.0, played

def verify(out, doc, data):            # the final checks take a while
    time.sleep(VERIFY)
    return []

R.play, R.verify = play, verify
try:
    R.main(['run', '--out', OUT])
finally:
    time.sleep(AFTER)                  # a driver still in its group after its final write
"""


def fake_driver(out: Path, verify: float = 0.0, after: float = 0.0, pin_model: bool = False) -> str:
    """The real `round33_run.py run` on a fixture OUT with play and verify faked (the games appear as checkpoint lines;
    verify takes `verify` seconds and passes); the process stays `after` seconds once run() returns or fails."""
    if not (out / "manifest.json").exists():
        R.write_manifest(out, R.build_manifest("fixture", "AO1C", 2, 600, 10**8, {P1: [989000, 989001]}, chunk_games=1))
    driver = FAKE_DRIVER
    if pin_model:
        driver = driver.replace("import round33_run as R", "import round33_run as R\nR.model_sha = R.MODEL_PINS.__getitem__")
    return (f"SCRIPTS, OUT, AGENT, VERIFY, AFTER = {str(ROOT / 'scripts')!r}, {str(out)!r}, {P1!r}, {verify}, {after}\n"
            + driver)


def kill_watchdog_when(proc: subprocess.Popen, out: Path, ready) -> None:
    """SIGKILL the watchdog once `ready()` holds, then wait for its child group to end."""
    group = started_child(out)
    for _ in range(3000):
        if ready():
            break
        time.sleep(0.01)
    else:
        raise AssertionError("never ready")
    proc.kill()
    proc.wait()
    group_gone(group, timeout=30)


@needs_model
def test_lost_watchdog_during_the_final_checks_probe(tmp_path):
    """Break-it probe LOST_AFTER_DONE, first half (fix4 property 4): the watchdog dies while the driver runs its final
    checks. The driver looks at its watchdog just before the done.json rename and exits non-zero without it. One resume
    (crash tail charged) finds every game cached, re-runs merge, verify and the final write under segment 2, and the OUT
    certifies."""
    out = tmp_path / "out"
    proc = watchdog(out, fake_driver(out, verify=3.0), time_cap="600", wait=False)
    kill_watchdog_when(proc, out, lambda: R.ckpt_lines(out / "ckpt" / "p_AO1C.jsonl") == 2)
    assert not (out / "done.json").exists()
    assert watchdog(out, fake_driver(out), time_cap="600").returncode == 0
    done = R.certify(out)
    assert (done["segment"], done["played"], done["cached"]) == (2, 0, 2)


@needs_model
def test_lost_watchdog_after_done_republishes_probe(tmp_path):
    """Break-it probe LOST_AFTER_DONE, second half (fix4 property 4): the watchdog dies after the driver renamed done.json
    into place and before its own exit row. The resumed driver re-verifies the output and republishes done.json under
    the new segment, and the OUT certifies. A done.json whose segment has its exit row still makes `run` exit non-zero."""
    out = tmp_path / "out"
    proc = watchdog(out, fake_driver(out, after=3.0), time_cap="600", wait=False)
    kill_watchdog_when(proc, out, lambda: (out / "done.json").exists())
    assert json.loads((out / "done.json").read_text())["segment"] == 1
    assert watchdog(out, fake_driver(out), time_cap="600").returncode == 0
    done = R.certify(out)
    assert done["segment"] == 2
    assert watchdog(out, fake_driver(out), time_cap="600").returncode not in (0, W.CAPPED_EXIT)
    assert R.certify(out) == done


def test_noop_recert_probe(tmp_path):
    """Sol r3 finding 1 (NOOP_RECERT): a child writes a finished receipt, then exits 17. A later watchdog segment that
    runs the real driver on the same OUT must not turn that into a success: the driver exits non-zero on a done OUT,
    and certify needs the producing segment's own successful exit, which no later segment can supply."""
    out = tmp_path / "out"
    assert watchdog(out, finished_child(out, code=17)).returncode == 17
    with pytest.raises(SystemExit):
        R.certify(out)
    second = watchdog(out, driver_child(out))
    assert second.returncode not in (0, W.CAPPED_EXIT)
    with pytest.raises(SystemExit):
        R.certify(out)


def test_a_done_out_is_never_rerun_and_certifies_by_its_own_segment(tmp_path):
    """The producing segment's exit decides certification: a later no-op segment (the driver exits non-zero on a done
    OUT) leaves a certified OUT certified; done.json names its segment, and an unwatched receipt never certifies once a
    ledger exists."""
    out = tmp_path / "out"
    assert watchdog(out, finished_child(out)).returncode == 0
    done = R.certify(out)
    assert done["segment"] == 1
    assert watchdog(out, driver_child(out)).returncode not in (0, W.CAPPED_EXIT)
    assert R.certify(out) == done
    (out / "done.json").write_text(json.dumps({**done, "segment": 2}))      # a segment that did not succeed
    with pytest.raises(SystemExit, match="segment"):
        R.certify(out)
    (out / "done.json").write_text(json.dumps({**done, "segment": None}))
    with pytest.raises(SystemExit, match="segment|watchdog"):
        R.certify(out)


@pytest.mark.parametrize("change", ["reboot", "late"])
def test_a_finished_out_is_never_started_again(tmp_path, change):
    """fix4 property 3's guard: a finished OUT (its last exit row has code 0) is never started again, so a stray
    watchdog start after a reboot (another boot id) or long after the cap (a Linux gap past it) cannot write an
    `unbounded` row or capped.json and un-certify it; it is refused and OUT, OUT.exit included, is left as it is."""
    out = tmp_path / "out"
    assert watchdog(out, finished_child(out)).returncode == 0
    done = R.certify(out)
    head, *rows = (out / W.LEDGER).read_text().splitlines()
    i = W.COLUMNS.index("boot" if change == "reboot" else "clock")
    for n, row in enumerate(rows):                       # the run as if it had finished on another boot, or 100 s ago
        x = row.split("\t")
        x[i] = "another-boot" if change == "reboot" else f"{float(x[i]) - 100:.3f}"
        rows[n] = "\t".join(x)
    (out / W.LEDGER).write_text("\n".join([head, *rows]) + "\n")
    before = (out / W.LEDGER).read_text()
    assert watchdog(out, driver_child(out)).returncode == W.REFUSED_EXIT
    assert (out / W.LEDGER).read_text() == before and not (out / W.CAPPED).exists() and exit_code(out) == "0"
    assert R.certify(out) == done


def test_cap_exit_disagrees_probe(tmp_path):
    """Sol r1 finding 8 (CAP_EXIT_DISAGREES): the child writes done.json, then exits 0 with OUT over the disk cap. OUT.exit
    carries the watchdog's capped code, never the child's 0, and the done.json is not certifiable."""
    out = tmp_path / "out"
    proc = watchdog(out, finished_child(out, pad=2_000_000), disk_cap="1000000")
    assert proc.returncode == W.CAPPED_EXIT and json.loads((out / W.CAPPED).read_text())["reason"] == "disk"
    assert exit_code(out) == str(W.CAPPED_EXIT)
    assert (out / "done.json").exists()
    with pytest.raises(SystemExit, match="capped"):
        R.certify(out)


def test_a_clean_finished_out_certifies_and_a_changed_one_does_not(tmp_path):
    out = tmp_path / "out"
    assert watchdog(out, finished_child(out)).returncode == 0 and exit_code(out) == "0"
    assert R.certify(out)["results_sha256"] == hashlib.sha256((out / "results.json").read_bytes()).hexdigest()
    import gzip                                                          # finalize_panel.py's form certifies too
    (out / "results.json.gz").write_bytes(gzip.compress((out / "results.json").read_bytes()))
    os.replace(out / "results.json", tmp_path / "results.json.aside")
    assert R.certify(out)["kind"] == "b1"
    os.replace(tmp_path / "results.json.aside", out / "results.json")
    (out / "results.json").write_text("{}")
    with pytest.raises(SystemExit, match="results_sha256"):
        R.certify(out)


def test_ckpt_swap_with_same_hash_probe_certify_side(tmp_path):
    """Sol r2 finding 1 (CKPT_SWAP_WITH_SAME_HASH), certify side (Interface v2 A): done.json binds every checkpoint's
    bytes and the exact set; a changed, added, missing or stray file under ckpt is refused while results, manifest and
    done.json stay fixed. finalize_panel's .jsonl.gz form certifies when its decompressed bytes are the bound ones."""
    import gzip
    out = tmp_path / "out"
    assert watchdog(out, finished_child(out)).returncode == 0
    assert R.certify(out)["ckpt_set_sha256"]
    ck = out / "ckpt" / "a_RAO1C_part0of2.jsonl"
    good = ck.read_bytes()
    ck.write_bytes(good.replace(b"part0", b"part9"))                      # one game's record changed
    with pytest.raises(SystemExit, match="ckpt"):
        R.certify(out)
    ck.write_bytes(good)
    for name in ("b_RAO1C.jsonl", "notes.txt"):                          # an added checkpoint, a stray file
        (out / "ckpt" / name).write_bytes(b"")
        with pytest.raises(SystemExit, match="ckpt"):
            R.certify(out)
        (out / "ckpt" / name).unlink()
    other = out / "ckpt" / "a_RAO1C_part1of2.jsonl"
    os.replace(other, tmp_path / "aside")                                 # a missing checkpoint
    with pytest.raises(SystemExit, match="ckpt"):
        R.certify(out)
    os.replace(tmp_path / "aside", other)
    for f in sorted((out / "ckpt").glob("*.jsonl")):                     # finalize_panel's form
        f.with_name(f.name + ".gz").write_bytes(gzip.compress(f.read_bytes()))
        f.unlink()
    assert R.certify(out)["kind"] == "b1"
    gz = out / "ckpt" / "a_RAO1C_part0of2.jsonl.gz"
    gz.write_bytes(gzip.compress(good.replace(b"part0", b"part9")))
    with pytest.raises(SystemExit, match="ckpt"):
        R.certify(out)
    gz.write_bytes(gzip.compress(good))
    done = json.loads((out / "done.json").read_text())
    (out / "done.json").write_text(json.dumps({**done, "ckpt_set_sha256": "0" * 64}))
    with pytest.raises(SystemExit, match="ckpt"):
        R.certify(out)


def test_a_ckpt_part_in_both_forms_is_refused(tmp_path):
    """Break-it probe (fix4 property 6): one checkpoint present as both `.jsonl` and `.jsonl.gz`, even with the same
    bytes, is refused by certify, as the readers refuse it (round33_step1.iter_certified)."""
    import gzip
    out = tmp_path / "out"
    assert watchdog(out, finished_child(out)).returncode == 0
    R.certify(out)
    ck = out / "ckpt" / "a_RAO1C_part0of2.jsonl"
    ck.with_name(ck.name + ".gz").write_bytes(gzip.compress(ck.read_bytes()))
    with pytest.raises(SystemExit, match="both"):
        R.certify(out)


def test_gate_certifier_mismatch_probe_certify_side(tmp_path):
    """Sol r2 finding 1 (GATE_CERTIFIER_MISMATCH), certify side: a finished b1 OUT with no watchdog ledger is never
    certified, and neither is one whose done.json names another kind than its manifest (the manifest decides that
    the ledger is required)."""
    out = tmp_path / "out"
    assert subprocess.run([sys.executable, "-c", finished_child(out)]).returncode == 0
    with pytest.raises(SystemExit, match="ledger|exit row"):
        R.certify(out)
    done = json.loads((out / "done.json").read_text())
    (out / "done.json").write_text(json.dumps({**done, "kind": "fixture"}))
    with pytest.raises(SystemExit, match="kind|ledger|exit row"):
        R.certify(out)


def test_importing_the_driver_loads_no_engine():
    """Interface v2 A: `import round33_run` (round33_step1 imports it for certify) loads no engine module."""
    code = (f"import sys; sys.path.insert(0, {str(ROOT / 'scripts')!r}); import round33_run;"
            "bad = [m for m in ('jackdaw', 'torch', 'sb3_contrib', 'stable_baselines3', 'rust_scripted_shop',"
            " 'rust_shop_panel', 'shop26_stage_b', 'shop26_stage_c', 'balatro_wrappers') if m in sys.modules];"
            "print(bad); sys.exit(1 if bad else 0)")
    got = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert got.returncode == 0, got.stdout + got.stderr


def test_capped_beats_done_in_run(b1, mac_i0, tmp_path):
    """A done.json written before the final cap check never makes run() report the OUT as done."""
    out = tmp_path / "out" / "out"
    R.write_manifest(out, b1, mac_i0)
    (out / "done.json").write_text('{"games": 15000}')
    (out / W.CAPPED).write_text('{"reason": "disk"}')
    with pytest.raises(SystemExit, match="capped"):
        R.run(out, i0=mac_i0)


def test_active_gap_probe(tmp_path):
    """Sol r1 finding 8 (ACTIVE_GAP): the child finishes while the watchdog alone is held up for 1 s (cap 0.5 s, tick
    0.1 s). The delay is active time (monotonic deltas, no gap rule): the run is capped, never a success."""
    out = tmp_path / "out"
    proc = watchdog(out, "import time; time.sleep(0.8)", time_cap="0.5", wait=False)
    started_child(out)                                                   # the child has started
    os.kill(proc.pid, signal.SIGSTOP)
    time.sleep(1.0)
    os.kill(proc.pid, signal.SIGCONT)
    assert proc.wait(timeout=30) == W.CAPPED_EXIT
    cap = json.loads((out / W.CAPPED).read_text())
    assert cap["reason"] == "time" and cap["active_seconds"] >= 1.0
    assert exit_code(out) == str(W.CAPPED_EXIT)


CTL = [sys.executable, str(WATCHDOG)]
BEATS = "import time\nfor i in range(30):\n    open({beat!r}, 'w').write(str(i)); time.sleep(0.05)"


@pytest.mark.parametrize("mac", [True, pytest.param(False, marks=LINUX_RULE)])
def test_pausing_is_not_supported_and_every_stop_is_charged(tmp_path, mac):
    """Break-it probe MAC_CONT_STOP (fix4 property 2): there is no pause command, so no interval is ever excluded. `pause
    OUT` is refused and leaves the run alone; a stop made by hand (STOP, then CONT, then STOP again, then CONT) is
    charged in full and logged as `oob_pause`, under both host rules."""
    out, beat = tmp_path / "out", tmp_path / "beat"
    proc = watchdog(out, BEATS.format(beat=str(beat)).replace("30", "40"), wait=False, mac=mac)
    pg = started_child(out)
    assert subprocess.run([*CTL, "pause", str(out)], capture_output=True, timeout=30).returncode != 0
    assert subprocess.run([*CTL, "resume", str(out)], capture_output=True, timeout=30).returncode != 0
    for sig in (signal.SIGSTOP, signal.SIGCONT, signal.SIGSTOP, signal.SIGCONT):
        os.killpg(pg, sig)
        time.sleep(0.5)
    assert proc.wait(timeout=30) == 0
    rows = ledger(out)
    assert not {r["event"] for r in rows} & {"pause", "resume", "paused", "pause_broken"}
    assert any(r["event"] == "oob_pause" for r in rows)
    assert float(rows[-1]["active"]) > float(rows[-1]["epoch"]) - float(rows[0]["epoch"]) - 0.3


def test_linux_wall_pause_probe(tmp_path):
    """Sol r3 finding 4 (LINUX_WALL_PAUSE): under the Linux rule the cap is in wall hours, stops included (A1). A 1.5 s
    cap, 0.3 s of play, then the group stopped by hand for 1.5 s: the run is capped during the stop, never a success."""
    out, beat = tmp_path / "out", tmp_path / "beat"
    proc = watchdog(out, BEATS.format(beat=str(beat)).replace("30", "20"), time_cap="1.5", wait=False)
    pg = started_child(out)
    time.sleep(0.3)
    os.killpg(pg, signal.SIGSTOP)
    time.sleep(1.5)
    W.kill_group(pg, signal.SIGCONT)                                     # the cap has killed it by now
    assert proc.wait(timeout=30) == W.CAPPED_EXIT
    assert json.loads((out / W.CAPPED).read_text())["reason"] == "time"


HOST_RULE = "mac" if W.MAC else "linux"                  # the rule this host's watchdog keeps (the tests run on both)


def write_ledger(out: Path, rows: list[dict]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    full = [{**{c: "0" for c in W.COLUMNS}, "note": "", "rule": HOST_RULE, **r} for r in rows]
    (out / W.LEDGER).write_text("\t".join(W.COLUMNS) + "\n" + "".join("\t".join(str(r[c]) for c in W.COLUMNS) + "\n"
                                                                     for r in full))


def crashed(out: Path, ago: float, tick: str = "2.0", boot: str | None = None, rule: str | None = None) -> float:
    """A ledger whose segment 1 watchdog (spawn, start and tick rows, as a real one writes them) died `ago` seconds (by
    the recovery clock) after its last tick (no exit row), its child group gone, on this boot unless `boot` is given, under host rule `rule`. Returns that tick's recovery
    clock as logged."""
    dead = subprocess.Popen([sys.executable, "-c", "pass"], start_new_session=True)
    dead.wait()
    c, t = W.recovery_clock() - ago, time.time() - ago
    boot = W.boot_id() if boot is None else boot
    rule = HOST_RULE if rule is None else rule
    write_ledger(out, [{"segment": 1, "event": "spawn", "epoch": f"{t - 2:.3f}", "clock": f"{c - 2:.3f}",
                        "boot": boot, "active": "0.000", "lines": 0, "child": 0, "tick": tick, "rule": rule},
                       {"segment": 1, "event": "start", "epoch": f"{t - 2:.3f}", "clock": f"{c - 2:.3f}",
                        "boot": boot, "active": "0.000", "child": dead.pid, "tick": tick, "rule": rule},
                       {"segment": 1, "event": "tick", "epoch": f"{t:.3f}", "clock": f"{c:.3f}", "boot": boot,
                        "counted": "2.000", "active": "2.000", "child": dead.pid, "tick": tick, "rule": rule}])
    return float(f"{c:.3f}")


def crash_tail(out: Path) -> dict:
    tail = [r for r in ledger(out) if r["event"] == "crash_tail"]
    assert len(tail) == 1 and tail[0]["segment"] == "2"
    return tail[0]


def test_a_crashed_tail_is_the_recovery_clock_rounded_up(tmp_path):
    """Sol r3 finding 2, A1 "Crash recovery": the previous watchdog died 30.5 s (recovery clock) after its last row and
    its group is gone; the tail is the recovery clock's advance since that row's own sample, rounded up to a whole
    second (31 s here), so a 20 s cap is reached at once and nothing starts. The OUT never certifies (capped)."""
    out = tmp_path / "out"
    c = crashed(out, 30.5)
    marker = tmp_path / "started"
    assert watchdog(out, f"open({str(marker)!r}, 'w')", time_cap="20").returncode == W.CAPPED_EXIT
    tail = crash_tail(out)
    assert float(tail["counted"]) == W.tail_seconds(f"{c:.3f}", tail["clock"]) >= 31 and not marker.exists()


@pytest.mark.parametrize("boot,ago,why", [("another-boot", 5, "boot id changed"), ("", 5, "boot id changed"),
                                          (None, -100, "went backwards")])
def test_a_tail_with_no_bound_never_runs_or_certifies(tmp_path, boot, ago, why):
    """A crashed segment from another boot (or with no boot id), or one whose recovery clock reads higher than the
    clock now, has no bound: an `unbounded` row with the reason, exit 4, no start, then or ever; audit refuses it."""
    out = tmp_path / "out"
    crashed(out, ago, boot=boot)
    marker = tmp_path / "started"
    for _ in range(2):
        assert watchdog(out, f"open({str(marker)!r}, 'w')").returncode == W.REFUSED_EXIT and not marker.exists()
    rows = ledger(out)
    assert [r["event"] for r in rows].count("unbounded") == 1 and why in rows[-1]["note"]
    with pytest.raises(SystemExit, match="bound"):
        W.audit(out)


LATE_CRASH = r"""
import os, sys, time
sys.path.insert(0, SCRIPTS)
import round33_watchdog as W
ledger = os.path.join(OUT, W.LEDGER)

def last_event():
    try:
        with open(ledger) as f:
            lines = f.read().splitlines()
        return lines[-1].split('\t')[3] if len(lines) > 1 else ''
    except OSError:
        return ''

real_bytes, real_json, real_fsync, slowed = W.tree_bytes, W.write_json, os.fsync, []

def slow_bytes(p):                     # the first disk walk after the child's start row is held up
    if TARGET == 'tick' and not slowed and os.path.exists(ledger) and '\tstart\t' in open(ledger).read():
        slowed.append(1)
        time.sleep(DELAY)
    return real_bytes(p)

def slow_json(p, d):                   # watchdog.json, written between the spawn and the start row
    if TARGET == 'start' and p.name == W.INFO:
        time.sleep(DELAY)
    real_json(p, d)

def crash_fsync(fd):                   # the watchdog dies as soon as the TARGET row is on disk
    real_fsync(fd)
    if last_event() == TARGET:
        os._exit(9)

W.tree_bytes, W.write_json, os.fsync = slow_bytes, slow_json, crash_fsync
sys.exit(W.main(['--out', OUT, '--time-cap', '60', '--disk-cap', '100000000', '--tick', '0.1', '--', sys.executable,
                 '-c', CHILD]))
"""


def group_gone(pgid: int, timeout: float = 10.0) -> None:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            os.killpg(pgid, 0)
        except ProcessLookupError:
            return
        except PermissionError:                   # macOS, briefly, while the group is reaped: still running (as
            pass                                  # round33_watchdog.group_alive reads it)
        time.sleep(0.02)
    raise AssertionError(f"process group {pgid} still runs")


@pytest.mark.parametrize("target", ["tick", "start"])
def test_late_crash_tick_probe(tmp_path, target):
    """Sol r3 finding 2 (LATE_CRASH_TICK), for every row type that carries a sample: the watchdog is held up 1.5 s
    between taking its sample and writing the row (the disk walk after a tick's sample; watchdog.json before the start
    row), then dies as soon as that row is on disk. The child works 2.0 s in all. The resumed watchdog, on a 1.8 s cap,
    must charge the whole time since the row's own sample, so the run is capped."""
    out, done = tmp_path / "out", tmp_path / "child_done"
    child = f"import time; time.sleep(2.0); open({str(done)!r}, 'w')"
    code = f"SCRIPTS, OUT, TARGET, DELAY, CHILD = {str(ROOT / 'scripts')!r}, {str(out)!r}, {target!r}, 1.5, {child!r}\n"
    assert subprocess.run([sys.executable, "-c", code + LATE_CRASH], timeout=60).returncode == 9
    assert ledger(out)[-1]["event"] == target
    for _ in range(500):
        if done.exists():
            break
        time.sleep(0.01)
    group_gone(int([r for r in ledger(out) if r["event"] == "start"][-1]["child"]))
    assert watchdog(out, "pass", time_cap="1.8").returncode == W.CAPPED_EXIT
    assert json.loads((out / W.CAPPED).read_text())["active_seconds"] >= 2.0


def test_watchdog_startup_gap_probe(tmp_path):
    """Sol r2 finding 10 (WATCHDOG_STARTUP_GAP): the watchdog is held up 0.5 s writing watchdog.json after the spawn;
    the child's 0.25 s of work against a 0.15 s cap is still counted from just before the spawn, so the run is
    capped."""
    out = tmp_path / "out"
    code = (f"import sys, time\nsys.path.insert(0, {str(ROOT / 'scripts')!r})\nimport round33_watchdog as W\n"
            "real = W.write_json\n"
            "def slow(p, d):\n    if p.name == W.INFO:\n        time.sleep(0.5)\n    real(p, d)\n"
            "W.write_json = slow\n"
            f"sys.exit(W.main(['--out', {str(out)!r}, '--time-cap', '0.15', '--disk-cap', '100000000', '--tick', "
            f"'0.1', '--', sys.executable, '-c', 'import time; time.sleep(0.25)']))\n")
    assert subprocess.run([sys.executable, "-c", code], timeout=60).returncode == W.CAPPED_EXIT
    cap = json.loads((out / W.CAPPED).read_text())
    assert cap["reason"] == "time" and cap["active_seconds"] >= 0.25 and exit_code(out) == str(W.CAPPED_EXIT)


def test_a_watchdog_lost_between_spawn_and_start_is_refused(tmp_path):
    """A ledger ending in a `spawn` row (the watchdog died after it and before the child's start row) names no child
    group to check: uncertain accounting, never resumed."""
    out = tmp_path / "out"
    write_ledger(out, [{"segment": 1, "event": "spawn", "epoch": f"{time.time():.3f}", "tick": "0.1"}])
    marker = tmp_path / "started"
    proc = watchdog(out, f"open({str(marker)!r}, 'w')")
    assert proc.returncode == W.REFUSED_EXIT and not marker.exists()


def certify_ledger(tmp_path: Path, rows: list[dict]) -> Path:
    """A finished b1 OUT (manifest cap 60 s, 2 games) with the given ledger rows (exit code 0 unless given; checkpoint
    lines 0 at segment 1's spawn and 2 at every later spawn and exit unless given), its done.json naming the last row's
    segment."""
    out = tmp_path / "out"
    assert subprocess.run([sys.executable, "-c", finished_child(out)]).returncode == 0
    lines = {"spawn": lambda r: "0" if int(r["segment"]) == 1 else "2", "exit": lambda r: "2"}
    write_ledger(out, [{"lines": lines[r["event"]](r), **r} if r["event"] in lines else r for r in rows])
    done = json.loads((out / "done.json").read_text())
    (out / "done.json").write_text(json.dumps({**done, "segment": int(rows[-1]["segment"])}))
    return out


SEG1_CRASHED = [{"segment": 1, "event": "spawn", "boot": "b", "clock": "100.000"},
                {"segment": 1, "event": "start", "boot": "b", "clock": "100.000"},
                {"segment": 1, "event": "tick", "counted": "5.000", "active": "5.000", "boot": "b", "clock": "105.000"}]
SEG2 = [{"segment": 2, "event": "start", "active": "20.000", "boot": "b", "clock": "121.000"},
        {"segment": 2, "event": "exit", "counted": "5.000", "active": "25.000", "boot": "b", "clock": "126.000"}]


def tail(counted="15.000", boot="b", clock="119.500", active="20.000") -> list[dict]:
    return [{"segment": 2, "event": "crash_tail", "counted": counted, "active": active, "boot": boot, "clock": clock},
            {"segment": 2, "event": "spawn", "active": active, "boot": "b", "clock": "120.000"}]


@pytest.mark.parametrize("rows,ok", [
    (SEG1_CRASHED + tail() + SEG2, True),
    (SEG1_CRASHED + [{"segment": 2, "event": "spawn", "active": "5.000"}] + SEG2, False),        # an unbounded tail
    (SEG1_CRASHED + tail(counted="14.000") + SEG2, False),                # less than the clock's 14.5 s, rounded up
    (SEG1_CRASHED + tail(boot="c") + SEG2, False),                        # a tail across a reboot
    (SEG1_CRASHED + tail(boot="") + SEG2, False),                         # no boot id
    (SEG1_CRASHED + tail(clock="104.000") + SEG2, False),                 # the recovery clock went backwards
    (SEG1_CRASHED + [{"segment": 2, "event": "unbounded", "boot": "b", "clock": "119.000", "note": "x"}] + SEG2,
     False),
    ([{"segment": 1, "event": "spawn"}, {"segment": 1, "event": "start", "clock": "5.000"},
      {"segment": 1, "event": "exit", "counted": "6.000", "active": "6.000", "clock": "4.000"}], False),  # backwards
    ([{"segment": 1, "event": "spawn"}, {"segment": 1, "event": "start"},
      {"segment": 1, "event": "exit", "counted": "61.000", "active": "61.000"}], False),          # over the 60 s cap
    ([{"segment": 1, "event": "spawn"}, {"segment": 1, "event": "start"},
      {"segment": 1, "event": "exit", "counted": "6.000", "active": "6.000"},
      {"segment": 3, "event": "spawn", "active": "6.000"}, {"segment": 3, "event": "start", "active": "6.000"},
      {"segment": 3, "event": "exit", "active": "6.000"}], False)])                               # a lost segment
def test_certify_needs_bounded_accounting(tmp_path, rows, ok):
    """Interface v2 G, A1 "Crash recovery": certify audits the ledger bytes; a crashed segment not followed by a
    bounded tail (a crash_tail row on the same boot whose charge covers the recovery clock's advance, rounded up), an
    unbounded row, a clock that went backwards, a missing segment or a total over the manifest's time cap is uncertain
    or capped, never certified."""
    out = certify_ledger(tmp_path, rows)
    if ok:
        assert R.certify(out)["kind"] == "b1"
    else:
        with pytest.raises(SystemExit):
            R.certify(out)


def stopped_cleanly(out: Path, mac: bool) -> None:
    """Segment 1 on `out` stopped by its operator (TERM): its exit row is written and its group is gone."""
    proc = watchdog(out, "import time; time.sleep(60)", wait=False, mac=mac)
    group = started_child(out)
    time.sleep(0.5)
    proc.send_signal(signal.SIGTERM)
    assert proc.wait(timeout=30) == 128 + signal.SIGTERM and ledger(out)[-1]["event"] == "exit"
    group_gone(group)


@LINUX_RULE
def test_linux_resume_charges_the_gap_since_the_last_row(tmp_path):
    """Break-it probe LINUX_GAP (fix4 property 3): under the Linux rule the cap is wall time from launch through the
    final write. A clean stop, 4 s stopped, then a resume on a 3 s cap: the gap since the last ledger row is charged
    (CLOCK_BOOTTIME, same boot, rounded up), so the resumed segment is capped at once and nothing certifies."""
    out = tmp_path / "out"
    stopped_cleanly(out, mac=False)
    time.sleep(4.0)
    marker = tmp_path / "started"
    assert watchdog(out, f"open({str(marker)!r}, 'w')", time_cap="3", mac=False).returncode == W.CAPPED_EXIT
    rows = ledger(out)
    assert not marker.exists() and float(rows[-1]["active"]) >= float(rows[-1]["epoch"]) - float(rows[0]["epoch"])


@LINUX_RULE
def test_linux_resume_after_a_clean_stop_with_no_bound_never_certifies(tmp_path):
    """fix4 property 3: a Linux resume whose gap has no bound (the boot id changed since the last row) is unbounded:
    refused, then and ever."""
    out = tmp_path / "out"
    stopped_cleanly(out, mac=False)
    text = (out / W.LEDGER).read_text()
    (out / W.LEDGER).write_text(text.replace(f"\t{W.boot_id()}\t", "\tanother-boot\t"))
    marker = tmp_path / "started"
    for _ in range(2):
        assert watchdog(out, f"open({str(marker)!r}, 'w')", mac=False).returncode == W.REFUSED_EXIT and not marker.exists()
    assert ledger(out)[-1]["event"] == "unbounded"
    with pytest.raises(SystemExit, match="bound|exit row"):
        W.audit(out)


def test_mac_a_clean_stop_is_not_charged_and_a_crash_is(tmp_path):
    """fix4 property 3, Mac rule: the gap after a clean stop (exit row written, group gone) is not charged; the gap
    after a crash is (crash_tail)."""
    out = tmp_path / "out"
    stopped_cleanly(out, mac=True)
    before = float(ledger(out)[-1]["active"])
    time.sleep(2.0)
    assert watchdog(out, "pass", mac=True).returncode == 0
    assert float(ledger(out)[-1]["active"]) < before + 1.0
    crashed_out = tmp_path / "crashed"
    crashed(crashed_out, 3.0, rule="mac")
    assert watchdog(crashed_out, "pass", mac=True).returncode == 0
    assert float(crash_tail(crashed_out)["counted"]) >= 3


@pytest.mark.parametrize("rule,charged,ok", [("linux", True, True), ("linux", False, False), ("mac", False, True)])
def test_certify_needs_every_linux_gap_charged(tmp_path, rule, charged, ok):
    """fix4 property 3, audit side: in a Linux-rule ledger every resume carries a `gap` row bounding the time since the
    previous segment's exit row; a Mac-rule ledger needs none after a clean stop."""
    seg1 = [{"segment": 1, "event": e, "boot": "b", "clock": c, "rule": rule, "counted": "5.000" if e == "exit" else "0",
             "active": "5.000" if e == "exit" else "0"} for e, c in (("spawn", "100.000"), ("start", "100.000"),
                                                                       ("exit", "105.000"))]
    gap = [{"segment": 2, "event": "gap", "counted": "16.000", "active": "21.000", "boot": "b", "clock": "120.000",
            "rule": rule}] if charged else []
    seg2 = [{"segment": 2, "event": e, "boot": "b", "clock": c, "rule": rule, "active": a, "counted": n}
            for e, c, a, n in (("spawn", "120.000", "21.000", "0"), ("start", "120.000", "21.000", "0"),
                               ("exit", "121.000", "22.000", "1.000"))]
    out = certify_ledger(tmp_path, seg1 + gap + seg2)
    if ok:
        assert R.certify(out)["kind"] == "b1"
    else:
        with pytest.raises(SystemExit, match="gap|bound"):
            R.certify(out)


def test_a_command_that_cannot_start_leaves_a_resumable_ledger(tmp_path):
    """A watchdog whose command cannot be spawned logs its exit row (the ledger never ends at `spawn`), writes OUT.exit
    and exits non-zero; the next segment starts normally."""
    out = tmp_path / "out"
    cmd = [sys.executable, str(WATCHDOG), "--out", str(out), "--time-cap", "60", "--disk-cap", "100000000", "--tick",
           TICK, "--"]
    got = subprocess.run([*cmd, str(tmp_path / "no-such-command")], timeout=30)
    assert got.returncode not in (0, W.CAPPED_EXIT) and exit_code(out) == str(got.returncode)
    assert ledger(out)[-1]["event"] == "exit"
    assert subprocess.run([*cmd, sys.executable, "-c", "pass"], timeout=30).returncode == 0


def test_a_copied_out_certifies_at_another_head_and_path(tmp_path):
    """Evidence runs on the Mac at the pinned head; certification runs later on Linux from a moved head, on OUT folders
    copied by rsync (OUT alone: its sibling OUT.exit does not travel). certify reads OUT alone: a watchdog-made OUT,
    copied to another folder, certifies from another checkout whose head moved by an unrelated commit."""
    import shutil

    def git(*args):
        subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True,
                       capture_output=True)
    out = tmp_path / "mac" / "out"
    assert watchdog(out, finished_child(out)).returncode == 0
    done = R.certify(out)
    repo = tmp_path / "linux_checkout"
    (repo / "scripts").mkdir(parents=True)
    for f in ("round33_run.py", "round33_watchdog.py"):
        shutil.copy2(ROOT / "scripts" / f, repo / "scripts" / f)
    git("init", "-q")
    git("add", "scripts")
    git("commit", "-q", "-m", "evidence head")
    copy = tmp_path / "linux" / "out"
    shutil.copytree(out, copy)                                           # OUT, as rsync of OUT/ carries it, and its
    shutil.copy(out.parent / R.REGISTRY, copy.parent / R.REGISTRY)      # launch registry
    assert not W.exit_path(copy).exists()
    (repo / "campaign_log.tsv").write_text("a log row\n")
    git("add", "campaign_log.tsv")
    git("commit", "-q", "-m", "an unrelated log row")
    got = subprocess.run([sys.executable, str(repo / "scripts" / "round33_run.py"), "certify", "--out", str(copy)],
                         capture_output=True, text=True, cwd=tmp_path)
    assert got.returncode == 0, got.stderr[-600:]
    assert json.loads(got.stdout) == done


def test_records_from_before_the_first_segment_never_certify(tmp_path):
    """Break-it probe CAPPED_RESCUE (fix4 property 1), synthetic: checkpoint lines present in OUT/ckpt before its first
    watched segment (copied from a capped OUT) are not this OUT's records; the OUT never certifies, though its segment
    exits 0 and done.json binds those bytes."""
    out = tmp_path / "out"
    (out / "ckpt").mkdir(parents=True)
    for n in ("a_RAO1C_part0of2.jsonl", "a_RAO1C_part1of2.jsonl"):
        (out / "ckpt" / n).write_text(json.dumps({"seed": n}) + "\n")
    assert watchdog(out, finished_child(out)).returncode == 0
    with pytest.raises(SystemExit, match="lines|records"):
        R.certify(out)


@pytest.mark.parametrize("spawn2,ok", [("1", True), ("2", False), ("0", False)])
def test_certify_needs_the_checkpoint_line_chain(tmp_path, spawn2, ok):
    """fix4 property 1: each segment's spawn row holds the complete checkpoint lines at its start and its exit row
    those at its end; segment 1 starts at 0, each later segment where the previous one ended, and the last exit holds
    the games in results (2 here). Lines added or removed between segments never certify."""
    rows = [{"segment": 1, "event": "spawn", "boot": "b", "clock": "100.000", "lines": "0"},
            {"segment": 1, "event": "start", "boot": "b", "clock": "100.000"},
            {"segment": 1, "event": "exit", "counted": "5.000", "active": "5.000", "boot": "b", "clock": "105.000",
             "lines": "1", "code": "1"},
            {"segment": 2, "event": "gap", "counted": "16.000", "active": "21.000", "boot": "b", "clock": "120.000"},
            {"segment": 2, "event": "spawn", "active": "21.000", "boot": "b", "clock": "120.000", "lines": spawn2},
            {"segment": 2, "event": "start", "active": "21.000", "boot": "b", "clock": "120.000"},
            {"segment": 2, "event": "exit", "counted": "1.000", "active": "22.000", "boot": "b", "clock": "121.000",
             "lines": "2"}]
    out = certify_ledger(tmp_path, rows)
    if ok:
        assert R.certify(out)["kind"] == "b1"
    else:
        with pytest.raises(SystemExit, match="lines"):
            R.certify(out)


def registry_rows(path: Path) -> list[list[str]]:
    return [line.split("\t") for line in path.read_text().splitlines()[1:]]


def test_one_launch_per_evidence_kind(pins, on_mac, tmp_path):
    """fix4 property 1: a watched launch of an evidence run (a, b1, b2) appends kind, OUT basename, manifest sha256 and
    UTC time to round33_launches.tsv beside OUT. A manifest alone registers nothing, so a manifest may be replaced in a
    new OUT before launch. After the launch row, a second OUT of the same kind beside it is refused, at `manifest` and
    at `run`'s admission alike; the launched OUT is admitted again."""
    import shutil
    rep = i0_report(tmp_path / "i0" / "mac.json", "mac", 15)
    runs = tmp_path / "runs"
    reg = runs / "round33_launches.tsv"
    evidence(runs / "b1_first", "b1", 15, rep)                           # manifested, never launched
    assert not reg.exists()
    doc = evidence(runs / "b1", "b1", 15, rep)                           # a replacement before launch is admitted
    R.register(runs / "b1", "b1", R.manifest_sha(runs / "b1"), launch=True)      # run's launch row (watched only)
    assert [r[:3] for r in registry_rows(reg)] == [["b1", "b1", R.manifest_sha(runs / "b1")]]
    assert R.admit(runs / "b1", i0={"report": str(rep)}) == doc
    R.register(runs / "b1", "b1", R.manifest_sha(runs / "b1"), launch=True)      # a resume adds no row
    assert len(registry_rows(reg)) == 1
    with pytest.raises(SystemExit, match="launch"):
        evidence(runs / "b1_rescue", "b1", 15, rep)
    assert not (runs / "b1_rescue" / "manifest.json").exists()
    with pytest.raises(SystemExit, match="launch"):
        R.admit(runs / "b1_first", i0={"report": str(rep)})              # the unlaunched first OUT is refused now
    (runs / "b1_copy").mkdir()
    shutil.copy(runs / "b1" / "manifest.json", runs / "b1_copy" / "manifest.json")
    with pytest.raises(SystemExit, match="launch"):
        R.admit(runs / "b1_copy", i0={"report": str(rep)})
    shutil.rmtree(runs / "b1")                                           # a removed OUT is never launched again
    with pytest.raises(SystemExit, match="launch"):
        evidence(runs / "b1", "b1", 15, rep)
    assert {r[0] for r in registry_rows(reg)} == {"b1"} and {r[1] for r in registry_rows(reg)} == {"b1"}


def test_the_watched_run_writes_the_launch_row_before_any_game(pins, on_mac, tmp_path, monkeypatch):
    """fix4 property 1: `run` appends the launch row after admission and the watchdog check, before it plays."""
    rep = i0_report(tmp_path / "i0" / "mac.json", "mac", 15)
    out = tmp_path / "runs" / "b1"
    evidence(out, "b1", 15, rep)
    seen = []
    monkeypatch.setattr(R, "check_watchdog", lambda o, d: None)
    monkeypatch.setattr(R, "watchdog_segment", lambda: 1)

    def stop(o, d):
        seen.append(registry_rows(o.parent / R.REGISTRY))
        raise SystemExit("stop before any game")
    monkeypatch.setattr(R, "play", stop)
    with pytest.raises(SystemExit, match="stop before any game"):
        R.run(out, i0={"report": str(rep)})
    assert [r[:3] for r in seen[0]] == [["b1", "b1", R.manifest_sha(out)]]


def test_certify_of_an_evidence_out_needs_its_launch_registry(tmp_path):
    """fix4 property 1: a formal certify of an evidence OUT needs round33_launches.tsv beside it listing exactly one OUT
    for its kind, this OUT's basename (with this manifest)."""
    out = tmp_path / "out"
    assert watchdog(out, finished_child(out)).returncode == 0
    reg = tmp_path / "round33_launches.tsv"
    msha = R.manifest_sha(out)
    head = "kind\tout\tmanifest_sha256\tutc\n"
    for text, ok in ((None, False), (head + f"b1\tother\t{msha}\tt\n", False),
                     (head + f"b1\tout\t{msha}\tt\nb1\tother\t{msha}\tt\n", False),
                     (head + f"b1\tout\t{'0' * 64}\tt\n", False), (head + f"b1\tout\t{msha}\tt\n", True)):
        reg.unlink(missing_ok=True)
        if text is not None:
            reg.write_text(text)
        if ok:
            assert R.certify(out)["kind"] == "b1"
        else:
            with pytest.raises(SystemExit, match="launch"):
                R.certify(out)


def test_certify_refuses_a_kindless_out(tmp_path):
    out = tmp_path / "out"
    assert subprocess.run([sys.executable, "-c", finished_child(out)]).returncode == 0
    for name in ("manifest.json", "done.json"):
        doc = json.loads((out / name).read_text())
        doc.pop("kind")
        (out / name).write_text(json.dumps(doc))
    done = json.loads((out / "done.json").read_text())
    (out / "done.json").write_text(json.dumps({**done, "manifest_sha256": R.manifest_sha(out)}))
    with pytest.raises(SystemExit, match="kind"):
        R.certify(out)


def test_a_crashed_segment_whose_child_still_runs_is_refused(tmp_path):
    out = tmp_path / "out"
    alive = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], start_new_session=True)
    try:
        write_ledger(out, [{"segment": 1, "event": "tick", "active": "2.000", "child": alive.pid, "tick": "2.0"}])
        marker = tmp_path / "started"
        proc = watchdog(out, f"open({str(marker)!r}, 'w')")
        assert proc.returncode == W.REFUSED_EXIT and not marker.exists()
        assert not W.exit_path(out).exists() and len(ledger(out)) == 1     # OUT left as it is
    finally:
        alive.kill()
        alive.wait()


def test_a_refused_second_watchdog_never_writes_the_exit_file(tmp_path):
    """Break-it probe SECOND_WD (fix4 property 5): a second watchdog on an OUT whose group still runs is refused and
    touches nothing: no OUT.exit while the first runs, no exit file set aside, no ledger row. The first's code stands."""
    out = tmp_path / "out"
    first = watchdog(out, "import time; time.sleep(2)", wait=False)
    started_child(out)
    rows = (out / W.LEDGER).read_text().count("\n")
    second = watchdog(out, "pass")
    assert second.returncode == W.REFUSED_EXIT
    assert first.poll() is None and not W.exit_path(out).exists() and not list(tmp_path.glob("out.exit.*"))
    assert first.wait(timeout=30) == 0 and exit_code(out) == "0" and not list(tmp_path.glob("out.exit.*"))
    led = ledger(out)
    assert {r["segment"] for r in led} == {"1"} and rows <= len(led)


def test_a_torn_last_line_is_closed_and_the_ledger_stays_readable(tmp_path):
    """A crash mid-write leaves a torn last line: the next segment starts a fresh line, counts the tail from the last
    readable row (the torn row was later, so nothing is lost), and the ledger then reads (run, certify) as
    before."""
    out = tmp_path / "out"
    crashed(out, 5, tick="1.5")
    with open(out / W.LEDGER, "a") as f:
        f.write("2026-11-26T00:00:00Z\t17956\t1\tti")                  # torn
    assert watchdog(out, "import sys; sys.exit(1)").returncode == 1      # unfinished, so it can resume
    led = W.read_ledger(out)
    assert led.last["event"] == "exit" and led.last["segment"] == "2" and not led.torn
    tail = [r for r in ledger(out) if r.get("event") == "crash_tail"]
    assert len(tail) == 1 and float(tail[0]["counted"]) >= 5
    assert watchdog(out, "pass").returncode == 0                          # a third segment reads it too


def test_an_unreadable_ledger_refuses_to_run_and_to_certify(tmp_path):
    out = tmp_path / "out"
    assert watchdog(out, finished_child(out)).returncode == 0
    lines = (out / W.LEDGER).read_text().splitlines(keepends=True)
    (out / W.LEDGER).write_text("".join([lines[0], "garbage\n", *lines[1:]]))
    with pytest.raises(SystemExit, match="ledger"):
        R.certify(out)
    marker = tmp_path / "started"
    proc = watchdog(out, f"open({str(marker)!r}, 'w')")
    assert proc.returncode not in (0, W.CAPPED_EXIT) and not marker.exists()


def test_tree_bytes_is_the_apparent_size(tmp_path):
    (tmp_path / "a").write_bytes(b"x" * 10)
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / "b").write_bytes(b"y" * 5)
    (tmp_path / "link").symlink_to(tmp_path / "a")
    assert W.tree_bytes(tmp_path) == 15


def test_worker_s_per_game_is_derived_from_the_recorded_worker_seconds():
    """Merged-head dev I0 (26 Nov): the driver rounded worker_s / played from the unrounded seconds (106.37249.. / 8 ->
    13.297) while the I0 price check recomputes it from the recorded worker_seconds (106.372 / 8 -> 13.296), so a real
    I0 was refused at random. Both sides now use one rounding: the per-game value comes from the recorded seconds."""
    ws, per = R.worker_time(106.37249, 8)
    assert ws == 106.372 and per == round(ws / 8, 3)
    for raw in (106.37249, 7.0004999, 13.3335, 99.99951):
        for n in (1, 3, 8, 24):
            ws, per = R.worker_time(raw, n)
            assert per == round(ws / n, 3)
    assert R.worker_time(5.0, 0) == (5.0, None)


WATCHDOG_DIES_AFTER = r"""
import os, sys
sys.path.insert(0, SCRIPTS)
import round33_watchdog as W
real = W.Watchdog.write
def write(self, event, *a, **kw):
    real(self, event, *a, **kw)
    if event == EVENT:
        os._exit(9)
W.Watchdog.write = write
sys.exit(W.main(ARGS))
"""


def test_a_watchdog_lost_between_its_resume_row_and_its_spawn_still_certifies_after_the_next_resume(tmp_path):
    """r4 lead (attempt 1, DOUBLE_RESUME): segment 2's watchdog dies right after its resume-gap row, before its spawn
    row (the window holds the checkpoint-line walk). No child ran in segment 2. Segment 3 charges the gap since that row
    and finishes; the OUT certifies (a segment without a spawn row ran nothing, and the line check carries over)."""
    out = tmp_path / "out"
    assert watchdog(out, "raise SystemExit(6)").returncode == 6
    event = "gap" if not W.MAC else "crash_tail"
    if W.MAC:                                            # the Mac charges no gap after a clean exit: crash segment 1
        out = tmp_path / "mac"
        crashed(out, 0.5)
    args = ["--out", str(out), "--time-cap", "60", "--disk-cap", "100000000", "--tick", TICK, "--grace", "1", "--",
            sys.executable, "-c", "raise AssertionError('no child runs in this segment')"]
    code = f"SCRIPTS, EVENT, ARGS = {str(ROOT / 'scripts')!r}, {event!r}, {args!r}\n" + WATCHDOG_DIES_AFTER
    assert subprocess.run([sys.executable, "-c", code], timeout=60).returncode == 9
    seg2 = [r["event"] for r in ledger(out) if r["segment"] == "2"]
    assert seg2 == [event]
    assert watchdog(out, finished_child(out, kind="fixture")).returncode == 0
    assert [r["event"] for r in ledger(out) if r["segment"] == "3"][0] == "crash_tail"
    W.audit(out)
    assert R.certify(out)["segment"] == 3


def test_a_segment_without_a_spawn_row_but_with_a_child_row_is_refused(tmp_path):
    """The line check skips a segment without a spawn row only when no child ran in it (no start, tick or oob_pause
    row): a ledger whose segment has child rows but no spawn row is refused."""
    out = tmp_path / "out"
    assert watchdog(out, finished_child(out, kind="fixture")).returncode == 0
    text = (out / W.LEDGER).read_text().splitlines(True)
    (out / W.LEDGER).write_text("".join(x for x in text if "\tspawn\t" not in x))
    with pytest.raises(SystemExit, match="spawn"):
        W.audit(out)


def test_a_row_sample_reads_the_recovery_clock_before_the_active_clock(monkeypatch):
    """r4 lead (attempt 1, CLOCK_SAMPLE): a row's sample ends a counted interval, so it reads the recovery clock first
    and the active clock after it. A delay between the two reads is then counted as active and also lies after the
    row's recovery clock, so a crash tail from that row charges it again (never neither)."""
    calls = []
    monkeypatch.setattr(W, "recovery_clock", lambda: calls.append("recovery") or 100.0)
    monkeypatch.setattr(W, "active_clock", lambda: calls.append("active") or 50.0)
    wd = W.Watchdog.__new__(W.Watchdog)
    wd.last, wd.active = 40.0, 0.0
    wd.sample()
    assert calls.index("recovery") < calls.index("active")


def test_a_resume_reads_the_active_clock_before_the_recovery_clock(tmp_path, monkeypatch):
    """r4 lead: a resume starts a counted interval, so it reads the active clock first and the recovery clock after it
    (the tail is charged up to the later reading, active time counts from the earlier one)."""
    calls = []
    monkeypatch.setattr(W, "recovery_clock", lambda: calls.append("recovery") or 100.0)
    monkeypatch.setattr(W, "active_clock", lambda: calls.append("active") or 50.0)
    wd = W.Watchdog.__new__(W.Watchdog)
    wd.out, wd.active, wd.boot, wd.segment, wd.child, wd.tick, wd.rule = tmp_path, 0.0, "b", 2, "", "1", "linux"
    led = W.Ledger(1, 0.0, {"boot": "b", "clock": "90.000"}, False, [])
    assert wd.recover(led, "gap", 0) is None
    assert calls.index("active") < calls.index("recovery")


def test_two_launches_racing_on_one_registry_admit_one(tmp_path, monkeypatch):
    """r4 lead (attempt 1, REGISTRY_RACE): two launches of one kind in the same parent at the same moment. The
    registry's read and append hold one lock, so exactly one launch row is written and the other launch is refused."""
    import threading
    real = R.launches
    gate = threading.Barrier(2)

    def slow(out, *registry):
        got = real(out, *registry)
        try:
            gate.wait(timeout=1)
        except threading.BrokenBarrierError:
            pass
        return got
    monkeypatch.setattr(R, "launches", slow)
    errors = []

    def go(name):
        try:
            R.register(tmp_path / name, "b1", name * 64, launch=True)
        except SystemExit as e:
            errors.append(str(e))
    threads = [threading.Thread(target=go, args=(n,)) for n in ("a", "b")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    monkeypatch.setattr(R, "launches", real)
    assert len(R.launches(tmp_path / "a")) == 1 and len(errors) == 1


@pytest.mark.parametrize("kind", ["a", "b1", "b2"])
def test_notes_commit_during_i0_preserves_admission(tmp_path, pins, on_mac, monkeypatch, kind):
    before = R.git_head()
    report_path = i0_report(tmp_path / "mac.json", "mac", 15, git_head=before)
    report = json.loads(report_path.read_text())
    git_trees = R.git_trees
    trees = git_trees()
    after = "f" * 40                       # a later commit whose three code trees match
    monkeypatch.setattr(R, "git_trees", lambda head="HEAD": trees if head == after else git_trees(head))
    report["git_head"] = after
    report_path.write_text(json.dumps(report))
    assert evidence(tmp_path / kind, kind, 15, report_path)["kind"] == kind


@pytest.mark.parametrize("timing", ["finish", "worker"])
def test_i0_price_cannot_be_changed_by_editing_receipt(tmp_path, pins, on_mac, timing):
    rep = i0_report(tmp_path / "mac.json", "mac", 15, finish=4 if timing == "finish" else 0,
                    price=10.0 if timing == "worker" else 7.0)
    report = json.loads(rep.read_text())
    with pytest.raises(SystemExit, match="does not fit"):
        evidence(tmp_path / "before", "b1", 15, rep)
    receipt = rep.parent / "RAO1C" / "done.json"
    done = json.loads(receipt.read_text())
    if timing == "finish":
        done["finish_seconds"] = report["arms"]["RAO1C"]["finish_seconds"] = 0
    else:
        # Keep the final-write timing the same and lower the worker price.
        done["worker_seconds"] = 1.0 * done["games"]
        done["worker_s_per_game"] = report["arms"]["RAO1C"]["price_worker_s"] = 1.0
    receipt.write_text(json.dumps(done))
    rep.write_text(json.dumps(report))
    with pytest.raises(SystemExit, match="done_sha256"):
        evidence(tmp_path / "after", "b1", 15, rep)


def test_watchdog_lost_during_admission_prevents_play(tmp_path, monkeypatch):
    out = tmp_path / "out"
    out.mkdir()
    parent = 321
    monkeypatch.setattr(os, "getppid", lambda: parent)
    monkeypatch.setenv(W.ENV, json.dumps({"out": str(out), "time_seconds": 600, "disk_bytes": 10**8,
                                         "segment": 1, "pid": parent}))

    def admit(*args):
        nonlocal parent
        parent = 1
        return {"kind": "fixture", "arm": "AO1C", "caps": {"time_seconds": 600, "disk_bytes": 10**8},
                "workers": 1, "deals": {"lists": {P1: [989000]}}}

    (out / "manifest.json").write_text("{}")
    monkeypatch.setattr(R, "admit", admit)
    monkeypatch.setattr(R, "play", lambda *args: pytest.fail("play began after watchdog loss"))
    with pytest.raises(SystemExit, match="watchdog .* is gone"):
        R.run(out)


@pytest.mark.parametrize("start,end,charge", [("1023.100", "1024.100", 2), ("100.003", "160.003", 61)])
def test_rounded_recovery_tail_upper_bounds_true_elapsed(start, end, charge):
    assert W.tail_seconds(start, end) == charge


@pytest.mark.parametrize("breach", ["disk_while_running", "disk_at_exit", "time"])
def test_caps_still_apply_during_watchdog_stop(tmp_path, breach):
    out, ready = tmp_path / "out", tmp_path / "ready"
    child = f"""
import signal, time
from pathlib import Path
payload = Path({str(out / 'pending.tmp')!r})
def stop(signum, frame):
    if {breach!r} != 'time':
        payload.write_bytes(b'x' * 200_000)
    if {breach!r} != 'disk_at_exit':
        time.sleep(1.2)
    if {breach!r} == 'disk_while_running':
        payload.unlink()
    raise SystemExit(0)
signal.signal(signal.SIGTERM, stop)
Path({str(ready)!r}).touch()
while True:
    time.sleep(0.01)
"""
    expected = "time" if breach == "time" else "disk"
    proc = watchdog(out, child, time_cap="0.8" if expected == "time" else "60", disk_cap="100000",
                    grace="2", wait=False)
    try:
        for _ in range(500):
            if ready.exists():
                break
            time.sleep(0.01)
        assert ready.exists()
        proc.send_signal(signal.SIGTERM)
        assert proc.wait(timeout=10) == W.CAPPED_EXIT
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)
    assert json.loads((out / W.CAPPED).read_text())["reason"] == expected


@pytest.mark.parametrize("kind", ["a", "b1", "b2"])
@pytest.mark.parametrize("arm", ["AO1C", "SHAO1C"])
def test_admission_refuses_a_failed_passes_agree(tmp_path, pins, on_mac, monkeypatch, kind, arm):
    import round33_i0 as i0

    rep = i0_report(tmp_path / "mac.json", "mac", 15)
    recheck = i0.recheck

    def mismatch(folder, arms, report):
        verdicts = recheck(folder, arms, report)
        verdicts[arm]["passes_agree"] = {"pass": False, "failures": ["priced and trace records differ"]}
        return verdicts

    monkeypatch.setattr(i0, "recheck", mismatch)
    with pytest.raises(SystemExit, match="passes_agree"):
        evidence(tmp_path / kind, kind, 15, rep)


@pytest.mark.parametrize("size", ["100000001", "1.5", "-1"])
def test_certify_refuses_an_over_budget_or_invalid_disk_sample(tmp_path, size):
    rows = [{"segment": 1, "event": event, "boot": "b"} for event in ("spawn", "start", "tick", "exit")]
    rows[2]["bytes"] = size
    out = certify_ledger(tmp_path, rows)
    with pytest.raises(SystemExit, match="disk|unreadable"):
        R.certify(out)


def test_certify_requires_the_producing_exit_to_be_last(tmp_path):
    rows = [{"segment": 1, "event": event, "rule": "mac", "boot": "b"}
            for event in ("spawn", "start", "exit")]
    rows += [{"segment": 2, "event": event, "rule": "mac", "boot": "b"}
             for event in ("spawn", "start", "exit")]
    out = certify_ledger(tmp_path, rows)
    p = out / "done.json"
    p.write_text(json.dumps({**json.loads(p.read_text()), "segment": 1}))
    with pytest.raises(SystemExit, match="segment"):
        R.certify(out)


@pytest.fixture
def finalization_stub(tmp_path, monkeypatch):
    out = tmp_path / "out"
    out.mkdir()
    (out / "ckpt").mkdir()
    man = {"kind": "fixture", "arm": "AO1C", "workers": 1, "chunk_games": 1,
           "caps": {"time_seconds": 600, "disk_bytes": 10**8},
           "deals": {"lists": {P1: [989000]}, "list_sha256": "x"}}
    (out / "manifest.json").write_text(json.dumps(man))
    row = {"seed": 989000, "payload": "x" * 100_000}
    (out / "ckpt" / "part.jsonl").write_text(json.dumps(row) + "\n")
    result = {"agent": P1, "arm": "AO1C", "rows": [row], "seconds": 1.0}
    monkeypatch.setattr(R, "admit", lambda *a: man)
    monkeypatch.setattr(R, "play", lambda *a: ([result], 1.0, 0))
    monkeypatch.setattr(R, "verify", lambda *a: [])
    return out, result


def test_lost_watchdog_resume_after_results_write_fits_disk_cap(finalization_stub, monkeypatch):
    out, result = finalization_stub
    R.run(out)
    initial = (out / "results.json").read_bytes()
    (out / "done.json").unlink()                   # simulate watchdog loss before the receipt
    disk_cap = W.tree_bytes(out) * 5 // 4
    result["seconds"] = 2.0                       # cached chunks include this segment's own merge timing
    replace = os.replace

    def audit_replace(src, dst):
        if Path(dst).name == "results.json":
            assert not dst.exists()
            assert W.tree_bytes(out) <= disk_cap
        return replace(src, dst)

    monkeypatch.setattr(os, "replace", audit_replace)
    assert R.run(out)["cached"] == 1
    assert (out / "results.json").read_bytes() != initial
    assert R.certify(out)["games"] == 1


def test_mac_clean_stop_rounds_active_up(tmp_path, monkeypatch):
    monkeypatch.setattr(W, "MAC", True)
    w = W.Watchdog(tmp_path, time_cap=1800, disk_cap=10**8, tick=10, grace=20)
    w.segment, w.boot, w.child = 1, "boot1", 42
    w.write("exit", W.Sample(900.0004, 900.0004, 1900.0, 1000.0), 100, code=143, lines=0)
    assert W.read_ledger(tmp_path).active + 899.9999 > 1800.0


def test_finish_and_wall_seconds_ignore_backward_wall_clock_step(finalization_stub, monkeypatch):
    out, _ = finalization_stub
    wall = iter([1000.0, 1005.0, 1004.0, 1004.0])
    monotonic = iter([100.0, 105.0, 107.0, 107.0])
    monkeypatch.setattr(R.time, "time", lambda: next(wall))
    monkeypatch.setattr(R.time, "perf_counter", lambda: next(monotonic))
    done = R.run(out)
    assert (done["wall_seconds"], done["finish_seconds"]) == (7.0, 2.0)


def test_child_exit_zero_after_stop_and_done_certifies(tmp_path):
    out = tmp_path / "out"
    child = ("import signal, sys, time\nsignal.signal(signal.SIGTERM, lambda *_: sys.exit(0))\n"
             + finished_child(out, kind="fixture").replace("sys.exit(CODE)", "time.sleep(20)"))
    proc = watchdog(out, child, wait=False)
    try:
        for _ in range(500):
            if (out / "done.json").exists():
                break
            time.sleep(0.01)
        assert (out / "done.json").exists()
        proc.terminate()
        assert proc.wait(timeout=10) == 0
        assert R.certify(out)["segment"] == 1
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)


def test_sigterm_after_done_can_resume_and_republish(tmp_path, pins):
    out = tmp_path / "out"
    child = fake_driver(out, after=20, pin_model=True)
    caps = {"time_cap": "600", "disk_cap": str(10**8)}
    proc = watchdog(out, child, wait=False, **caps)
    try:
        for _ in range(2000):
            if (out / "done.json").exists() or proc.poll() is not None:
                break
            time.sleep(0.01)
        assert (out / "done.json").exists()
        proc.terminate()
        assert proc.wait(timeout=10) == 128 + signal.SIGTERM
        with pytest.raises(SystemExit, match="segment"):
            R.certify(out)
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)
    assert watchdog(out, fake_driver(out, pin_model=True), **caps).returncode == 0
    assert R.certify(out)["segment"] == 2


def test_group_stop_after_done_can_resume_and_republish(tmp_path, pins):
    """A systemd stop (KillMode=control-group) signals the watchdog and its child together; the child
    dies of the signal while the watchdog waits on it. Found by the Gemini fix5 review."""
    out = tmp_path / "out"
    caps = {"time_cap": "600", "disk_cap": str(10**8)}
    proc = watchdog(out, fake_driver(out, after=20, pin_model=True), wait=False, tick="10", **caps)
    try:
        for _ in range(2000):
            if (out / "done.json").exists() or proc.poll() is not None:
                break
            time.sleep(0.01)
        assert (out / "done.json").exists()
        child = json.loads((out / W.INFO).read_text())["child"]
        proc.terminate()
        time.sleep(0.05)                                  # the watchdog's handler runs before the child dies
        os.killpg(child, signal.SIGTERM)
        assert proc.wait(timeout=10) == 128 + signal.SIGTERM
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)
    assert [r["note"] for r in ledger(out) if r["event"] == "exit"] == ["signal"]
    assert watchdog(out, fake_driver(out, pin_model=True), **caps).returncode == 0
    assert R.certify(out)["segment"] == 2


def test_watchdog_refuses_a_torn_first_ledger_row(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    raw = "\t".join(W.COLUMNS) + "\n2026-11-26T00:00:00Z\t1.000\t1\tspawn"
    (out / W.LEDGER).write_text(raw)
    marker = tmp_path / "started"
    assert watchdog(out, f"open({str(marker)!r}, 'w').close()").returncode == W.REFUSED_EXIT
    assert not marker.exists() and not W.exit_path(out).exists()
    assert (out / W.LEDGER).read_text() == raw
