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


# ------------------------------------------------------------------------------------------------ the run
def test_evidence_runs_start_only_under_their_watchdog(b1, tmp_path, monkeypatch):
    R.write_manifest(tmp_path, b1)
    monkeypatch.delenv(W.ENV, raising=False)
    with pytest.raises(SystemExit, match="only under round33_watchdog"):
        R.run(tmp_path)
    caps = {"out": str(tmp_path.resolve()), "time_seconds": 9000, "disk_bytes": 10**9}
    for wrong in ({"time_seconds": 9001}, {"disk_bytes": 10**9 + 1}, {"out": str(tmp_path / "other")}):
        monkeypatch.setenv(W.ENV, json.dumps({**caps, **wrong}))
        with pytest.raises(SystemExit, match="the watchdog enforces"):
            R.run(tmp_path)


def test_a_capped_or_done_out_is_never_played(b1, tmp_path):
    R.write_manifest(tmp_path, b1)
    (tmp_path / W.CAPPED).write_text("{}")
    with pytest.raises(SystemExit, match="capped run never starts again"):
        R.run(tmp_path)
    with pytest.raises(SystemExit, match="is not written"):
        R.write_atomic(tmp_path, "results.json", "{}")
    assert not (tmp_path / "results.json").exists() and not (tmp_path / "results.json.tmp").exists()
    (tmp_path / "done.json").write_text('{"games": 15000}')
    assert R.run(tmp_path) == {"games": 15000}


def test_chunks_are_contiguous_and_cover_each_list_in_order(pins):
    doc = R.build_manifest("b2", "RR78AO1C", 11, 5400, 10**9)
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
    assert [x["seed"] for x in data["results"][0]["rows"]] == [989000, 989001]
    ckpt = sorted(p.name for p in (out / "ckpt").iterdir())
    assert ckpt == [f"{P1}_AO1C_part0of2.jsonl", f"{P1}_AO1C_part1of2.jsonl"]
    ao_check.refuse(data, "fixture")
    fin = tmp_path / "fin"
    shutil.copytree(out, fin)
    finalize_panel.finalize(fin)
    assert (fin / "results.json.gz").exists()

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


# ------------------------------------------------------------------------------------------------ the cap watchdog
WATCHDOG =ROOT / "scripts" / "round33_watchdog.py"
TICK = "0.1"                                   # gap rule: an increment over 0.3 s counts 0


def watchdog(out: Path, child: str, time_cap="60", disk_cap="100000000", grace="1", wait=True):
    cmd = [sys.executable, str(WATCHDOG), "--out", str(out), "--time-cap", time_cap, "--disk-cap", disk_cap,
           "--tick", TICK, "--grace", grace, "--", sys.executable, "-c", child]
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


def test_watchdog_passes_a_finished_child_and_its_exit_code(tmp_path):
    out = tmp_path / "out"
    proc = watchdog(out, "import time, sys; time.sleep(0.6); sys.exit(5)")
    assert proc.returncode == 5 and exit_code(out) == "5" and not (out / W.CAPPED).exists()
    rows = ledger(out)
    assert rows[0]["event"] == "start" and rows[-1]["event"] == "exit" and len(rows) >= 5
    assert 0.5 < float(rows[-1]["active"]) < 1.5
    assert sum(float(r["counted"]) for r in rows) == pytest.approx(float(rows[-1]["active"]), abs=0.01)


def test_watchdog_tells_the_child_its_caps(tmp_path):
    out = tmp_path / "out"
    child = f"import os; open({str(tmp_path / 'env.json')!r}, 'w').write(os.environ['{W.ENV}'])"
    assert watchdog(out, child, time_cap="77", disk_cap="1234").returncode == 0
    assert json.loads((tmp_path / "env.json").read_text()) == {"out": str(out.resolve()), "time_seconds": 77.0,
                                                                "disk_bytes": 1234}


def test_watchdog_stops_the_child_group_at_the_time_cap(tmp_path):
    out = tmp_path / "out"
    t0 = time.time()
    proc = watchdog(out, "import time; time.sleep(30)", time_cap="1.0")
    assert proc.returncode == W.CAPPED_EXIT and time.time() - t0 < 5
    cap = json.loads((out / W.CAPPED).read_text())
    assert cap["reason"] == "time" and 1.0 <= cap["active_seconds"] < 1.3
    assert exit_code(out) == str(-signal.SIGTERM)


def test_watchdog_kills_a_child_that_ignores_term(tmp_path):
    out = tmp_path / "out"
    child = "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(30)"
    proc = watchdog(out, child, time_cap="0.5", grace="0.5")
    assert proc.returncode == W.CAPPED_EXIT and exit_code(out) == str(-signal.SIGKILL)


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
    assert proc.returncode == W.CAPPED_EXIT and exit_code(out) == "0"
    assert json.loads((out / W.CAPPED).read_text())["reason"] == "disk"
    pid = int(pidf.read_text())
    time.sleep(0.2)
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


def test_watchdog_resumes_the_sum_across_segments_and_caps_the_total(tmp_path):
    out = tmp_path / "out"
    assert watchdog(out, "import time; time.sleep(0.6)").returncode == 0
    first = float(ledger(out)[-1]["active"])
    assert watchdog(out, "import time; time.sleep(0.6)").returncode == 0
    rows = ledger(out)
    assert {r["segment"] for r in rows} == {"1", "2"}
    assert float(rows[-1]["active"]) == pytest.approx(first + 0.6, abs=0.35)
    assert [r["counted"] for r in rows if r["event"] == "start"] == ["0.000", "0.000"]
    assert len(list(tmp_path.glob("out.exit.*"))) == 1 and exit_code(out) == "0"      # the stale exit file kept aside
    total = float(rows[-1]["active"])
    t0 = time.time()
    assert watchdog(out, "import time; time.sleep(30)", time_cap=str(total + 0.5)).returncode == W.CAPPED_EXIT
    assert time.time() - t0 < 3
    assert json.loads((out / W.CAPPED).read_text())["active_seconds"] == pytest.approx(total + 0.5, abs=0.2)


def test_watchdog_never_restarts_a_capped_run(tmp_path):
    out = tmp_path / "out"
    watchdog(out, "import time; time.sleep(30)", time_cap="0.3")
    marker = tmp_path / "started"
    proc = watchdog(out, f"open({str(marker)!r}, 'w')")
    assert proc.returncode == W.CAPPED_EXIT and not marker.exists() and exit_code(out) == "refused: capped"
    out2 = tmp_path / "out2"                                            # a ledger already at the cap: capped at start
    out2.mkdir()
    (out2 / W.LEDGER).write_text("\t".join(W.COLUMNS) + "\nx\t0\t1\ttick\t5\t5.000\t0\t1\n")
    assert watchdog(out2, f"open({str(marker)!r}, 'w')", time_cap="5").returncode == W.CAPPED_EXIT
    assert not marker.exists() and json.loads((out2 / W.CAPPED).read_text())["reason"] == "time"


def test_watchdog_does_not_count_a_sigstop_pause(tmp_path):
    """The watchdog and the child's group stopped together for 1.5 s: the pause is one gap over 3 ticks, counted 0."""
    out = tmp_path / "out"
    proc = watchdog(out, "import time; [time.sleep(0.05) for _ in range(30)]", wait=False)
    time.sleep(0.5)
    child = int(ledger(out)[0]["child"])
    os.kill(proc.pid, signal.SIGSTOP)
    os.killpg(child, signal.SIGSTOP)
    time.sleep(1.5)
    os.killpg(child, signal.SIGCONT)
    os.kill(proc.pid, signal.SIGCONT)
    assert proc.wait(timeout=30) == 0
    rows = ledger(out)
    assert max(float(r["epoch"]) for r in rows) - min(float(r["epoch"]) for r in rows) > 2.5
    assert 1.2 < float(rows[-1]["active"]) < 2.2                         # about 1.5 s of play, the 1.5 s pause dropped
    assert any(r["counted"] == "0.000" and r["event"] != "start" for r in rows)


def test_watchdog_under_nohup_ignores_a_hangup(tmp_path):
    """Launched with SIGHUP ignored (nohup), the watchdog keeps it ignored: a hangup leaves the run going."""
    out = tmp_path / "out"
    cmd = [sys.executable, str(WATCHDOG), "--out", str(out), "--time-cap", "60", "--disk-cap", "100000000", "--tick",
           TICK, "--", sys.executable, "-c", "import time; time.sleep(1.0)"]
    proc = subprocess.Popen(cmd, preexec_fn=lambda: signal.signal(signal.SIGHUP, signal.SIG_IGN))
    time.sleep(0.4)
    os.kill(proc.pid, signal.SIGHUP)
    os.killpg(int(ledger(out)[0]["child"]), signal.SIGHUP)
    assert proc.wait(timeout=30) == 0 and exit_code(out) == "0"


def test_tree_bytes_is_the_apparent_size(tmp_path):
    (tmp_path / "a").write_bytes(b"x" * 10)
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / "b").write_bytes(b"y" * 5)
    (tmp_path / "link").symlink_to(tmp_path / "a")
    assert W.tree_bytes(tmp_path) == 15
