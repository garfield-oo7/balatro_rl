"""Round 34 stage readouts (scripts/round34_check.py; round34/prereg.md v4 sections 5-9 and 13 item 4): validity of a
stage output, the pilot gate and the fresh verdict on fixtures with hand-computed answers, and the secondary readouts.
The real games are unit 1's 12 committed parent replays (no game is played here)."""
from __future__ import annotations

import json
import math
import sys
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round34_check as c34  # noqa: E402

UNIT1 = ROOT / "notes/decisions/rust_port/round34/results/build_unit1_parent_replays_linux/ckpt.tar.gz"
PARENTS = {c34.agent("parent", k): [d for kk, d in c34.SMOKE_KEYS if kk == k] for k in c34.COPIES}
linux_only = pytest.mark.skipif(c34.host_platform() != "linux" or not c34.native_is_stage_c(),
                                reason="unit 1's replays carry the Linux wheel and Stage C's obs v2 digest")


@pytest.fixture
def replays(tmp_path) -> Path:
    """OUT/ckpt holding unit 1's 12 parent replays, one file per game as the dev replay wrote them."""
    with tarfile.open(UNIT1) as t:
        t.extractall(tmp_path, filter="data")
    return tmp_path


def lines_of(out: Path) -> dict[Path, list[dict]]:
    return {f: [json.loads(x) for x in f.read_text().splitlines()] for f in sorted((out / "ckpt").glob("*.jsonl"))}


def rewrite(f: Path, games: list[dict]) -> None:
    f.write_text("".join(json.dumps(g) + "\n" for g in games))


# ------------------------------------------------------------------------------------------------ validity
@linux_only
def test_unit1_replays_are_a_valid_complete_output(replays):
    got = c34.scan_output(replays, PARENTS, "linux")
    assert got["failures"] == [] and len(got["games"]) == 12
    assert sum(g["lhf_decisions"] for g in got["games"].values()) == 23        # facts 10
    assert sum(g["won"] for g in got["games"].values()) == 2


@linux_only
def test_identity_is_checked_against_the_launch_host_wheel(replays):
    assert any("mac wheel" in m for m in c34.scan_output(replays, PARENTS, "mac")["failures"])


@linux_only
@pytest.mark.parametrize("change,match", [
    (lambda g: g["row"].__setitem__("masked_taken", 1), "masked actions"),
    (lambda g: g["game_end"][0].__setitem__("outcome", "truncated"), "truncated"),
    (lambda g: g["row"].__setitem__("dead_end", 1), "dead end"),
    (lambda g: g["identity"].__setitem__("model_sha256", "0" * 64), "model sha256"),
    (lambda g: g.pop("game_end"), "game_end")])
def test_an_invalid_game_is_named(replays, change, match):
    f = next(iter(lines_of(replays)))
    g = lines_of(replays)[f][0]
    change(g)
    rewrite(f, [g])
    assert any(match in m for m in c34.scan_output(replays, PARENTS, "linux")["failures"])


@linux_only
def test_missing_doubled_and_unlisted_games_fail(replays):
    files = lines_of(replays)
    f0, f1 = list(files)[:2]
    rewrite(f0, files[f0] * 2)
    f1.unlink()
    lists = {**PARENTS, c34.agent("parent", 1): PARENTS[c34.agent("parent", 1)][:3]}
    bad = c34.scan_output(replays, lists, "linux")["failures"]
    assert any("played twice" in m for m in bad)
    assert any("missing" in m for m in bad)
    assert any("not on the stage's lists" in m for m in bad)


@linux_only
def test_replay_games_reads_any_chunk_naming(replays):
    for f in (replays / "ckpt").glob("*.jsonl"):
        f.rename(f.with_name(f.name.replace(f"_{f.stem.rsplit('_', 1)[1]}.jsonl", f"_part{f.stem[-1]}of4.jsonl")))
    assert len(c34.replay_games(replays, "smoke_parent")) == 12


# ------------------------------------------------------------------------------------------------ the pilot gate
def games(table: dict) -> dict:
    return {key: {"blinds": b, "won": w} for key, (b, w) in table.items()}


def test_pilot_gate_by_hand():
    """b: deal 1 (2, 1, 0), deal 2 (0, 0, 0), deal 3 (-1, 2, 2): S = 6, copy means (1, 0, 1), sample variance 1/3;
    one candidate win the world lost: N = 1. S < 90: KILL."""
    world = {(k, d): (10, 0) for k in (1, 2, 3) for d in (1, 2, 3)}
    b = {(1, 1): 2, (2, 1): 1, (3, 1): 0, (1, 3): -1, (2, 3): 2, (3, 3): 2}
    cand = {key: (10 + b.get(key, 0), int(key == (2, 3))) for key in world}
    got = c34.pilot_gate(games(cand), games(world))
    assert (got["S"], got["N"], got["status"], got["pass"]) == (6, 1, "KILL", False)
    assert math.isclose(got["spread_blinds"], math.sqrt(1 / 3))
    assert math.isclose(got["spread_wins"], math.sqrt(1 / 27))


def pilot(total_b: int, total_w: int, swing: int = 0) -> tuple[dict, dict]:
    """900 copy-deals; +1 blind on the first `total_b` copy-deals, one net candidate win per `total_w`, and a +-swing per
    deal (all copies) that cancels over the 300 deals."""
    world = {(k, d): (12, 0) for k in (1, 2, 3) for d in range(300)}
    cand = {}
    for i, (k, d) in enumerate(sorted(world, key=lambda x: (x[1], x[0]))):
        cand[(k, d)] = (12 + (i < total_b) + (swing if d % 2 else -swing), int(i < total_w))
    if total_w < 0:
        world = {key: (b, int(i < -total_w)) for i, (key, (b, _)) in enumerate(sorted(world.items()))}
    return games(cand), games(world)


@pytest.mark.parametrize("S,N,status", [(90, 0, "PASS"), (89, 0, "KILL"), (90, -1, "KILL"), (300, 5, "PASS")])
def test_pilot_kill_is_on_integer_sums(S, N, status):
    got = c34.pilot_gate(*pilot(S, N))
    assert (got["S"], got["N"], got["status"]) == (S, N, status)


def test_pilot_blinds_spread_stop_at_3_46():
    over = c34.pilot_gate(*pilot(90, 0, swing=4))         # copy means about +-4: SD about 4 > 3.46
    under = c34.pilot_gate(*pilot(90, 0, swing=3))
    assert (over["status"], over["spread_stop"], over["kill"]) == ("SPREAD_STOP", True, False)
    assert under["status"] == "PASS" and under["spread_blinds"] < 3.46


def test_kill_is_reported_before_the_spread_stop():
    got = c34.pilot_gate(*pilot(10, 0, swing=4))
    assert (got["status"], got["spread_stop"]) == ("KILL", True)


# ------------------------------------------------------------------------------------------------ the fresh verdict
def fresh(db: list[int], dw: dict[tuple[int, int], int] | None = None) -> tuple[dict, dict]:
    """Per deal d all three copies gain db[d] blinds; dw: per copy-deal candidate won minus parent won."""
    par = {(k, d): (10, 0) for k in (1, 2, 3) for d in range(len(db))}
    cand = {(k, d): (10 + db[d], 0) for k, d in par}
    for key, x in (dw or {}).items():
        if x > 0:
            cand[key] = (cand[key][0], 1)
        else:
            par[key] = (10, 1)
    return games(cand), games(par)


def test_fresh_verdict_by_hand():
    """Db = (1, 0, 2, 1): D = 1, sd = sqrt(2/3), SE = sd / 2, interval 1 +- 1.96 x 0.4082 = [0.1998, 1.8002]."""
    got = c34.fresh_verdict(*fresh([1, 0, 2, 1]))
    assert got["verdict"] == "HELPS"
    assert math.isclose(got["blinds"]["P"], 1.0)
    assert math.isclose(got["blinds"]["lower"], 1 - c34.r29.r28.Z95 * math.sqrt(2 / 3) / 2)
    assert f"{got['blinds']['lower']:.4f}" == "0.1998"


def test_fresh_helps_needs_a_nonnegative_win_sum():
    assert c34.fresh_verdict(*fresh([1, 0, 2, 1], {(1, 0): 1, (2, 1): -1}))["verdict"] == "HELPS"     # win sum 0
    got = c34.fresh_verdict(*fresh([1, 0, 2, 1], {(1, 0): -1}))
    assert (got["verdict"], got["win_sum"], got["win_interval_includes_loss"]) == ("UNRESOLVED", -1, True)


def test_fresh_hurts_and_unresolved():
    assert c34.fresh_verdict(*fresh([-1, 0, -2, -1]))["verdict"] == "HURTS"
    assert c34.fresh_verdict(*fresh([1, -1, 2, -1]))["verdict"] == "UNRESOLVED"


def test_fresh_verdict_refuses_unpaired_arms():
    cand, par = fresh([1, 0])
    cand.pop((1, 0))
    with pytest.raises(SystemExit):
        c34.fresh_verdict(cand, par)


def test_secondary_readouts():
    keys = [(k, d) for k in (1, 2, 3) for d in (1, 2)]
    par = {key: {"blinds": 10, "won": 0, "end_ante": 4, "end_slot": "Boss"} for key in keys}
    cand = {key: {"blinds": 24 if key == (1, 1) else 10, "won": int(key == (1, 1)),
                  "end_ante": 8 if key == (1, 1) else 4, "end_slot": "Boss", "lh_changed": 1, "lhf_decisions": 0,
                  "rr_swaps": 2, "rr_rerolls": 0, "ao_changing_firings": 1, "seconds": 100.0, "bytes": 1000}
            for key in keys}
    got = c34.secondary(cand, par, par_is_world=True)
    assert (got["wins_gained"], got["wins_lost"]) == (1, 0)
    assert got["parent"]["boss_loss_share"]["4"] == 1.0 and got["candidate"]["boss_loss_share"]["4"] == 5 / 6
    assert got["candidate"]["activity"]["rr_swaps"] == 12 and "activity" not in got["parent"]
    assert got["lineages"]["1"]["blinds"]["P"] == 7.0


# ------------------------------------------------------------------------------------------------ receipts and exports
import subprocess  # noqa: E402

import round33_run as R  # noqa: E402
import round34_run as D  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402

needs_archive = pytest.mark.skipif(not c34.ARCHIVE.is_dir(), reason="the Round 29 archive is on the Linux box and Mac")
needs_models = pytest.mark.skipif(any(c34.model_failures(a) for a in c34.MODEL_PINS), reason="needs the six models")

STASH_RUN = r"""
import json, sys
from pathlib import Path
sys.path.insert(0, SCRIPTS)
import round33_run as R, round34_run as D, rust_shop_panel as rsp
D.RECEIPT_DIR = Path(RECEIPTS)
D.LEDGER = Path(RECEIPTS).parent / 'launches.tsv'
D.committed = lambda p, ref='HEAD': Path(p).read_bytes() if Path(p).exists() else None   # the scratch files as committed
D.fetch = lambda: None
R.tree_clean = lambda *a, **k: True
GAMES = json.loads(Path(STASH).read_text())             # 'agent deal' -> a checkpoint line

def play(out, doc, timings=None, started=None, poll=None, context=None, check=None):  # the games, copied from the stash (no engine)
    parts = []
    for job, tag in R.chunks(doc):
        f = out / 'ckpt' / f'{job[0]}_{job[1]}{tag}.jsonl'
        f.parent.mkdir(exist_ok=True)
        line = GAMES[f'{job[0]} {job[3][0]}']
        f.write_text(line)
        g = json.loads(line)
        timings.append((job[0], tag, 40.0 + job[3][0] % 7, 1))
        parts.append({'agent': job[0], 'arm': job[1], 'identity': g['identity'], 'rows': [g['row']], 'seconds': g['seconds'],
                      **{k: v for k, v in g.items() if isinstance(v, list)}})
    return rsp.merge_chunks(parts), 1.0, len(parts)

R.play = play
D.main(['run', '--out', OUT, '--manifest-sha256', SHA])
"""


@pytest.fixture
def smoke_out(replays, tmp_path, monkeypatch) -> Path:
    """A certified Linux smoke OUT made by the real driver under the real watchdog from unit 1's 12 parent replays; the
    12 candidate 'games' are the same lines under the candidate copies' model pins (not evidence: a plumbing check)."""
    rec = tmp_path / "receipts"
    rec.mkdir()
    monkeypatch.setattr(D, "RECEIPT_DIR", rec)
    monkeypatch.setattr(D, "LEDGER", tmp_path / "launches.tsv")
    monkeypatch.setattr(R, "tree_clean", lambda *a, **k: True)
    from test_round34_run import as_committed
    as_committed(monkeypatch)
    games = {}
    for f in (replays / "ckpt").glob("*.jsonl"):
        g = json.loads(f.read_text())
        k, d = c34.copy_of(f.name.split("_LHF")[0]), int(g["row"]["seed"])
        games[f"{c34.agent('parent', k)} {d}"] = json.dumps(g) + "\n"
        g["identity"]["model_sha256"] = c34.MODEL_PINS[c34.agent("candidate", k)][0]
        games[f"{c34.agent('candidate', k)} {d}"] = json.dumps(g) + "\n"
    stash = tmp_path / "stash.json"
    stash.write_text(json.dumps(games))
    out = tmp_path / "jobs" / "smoke_linux"
    doc = D.build_manifest("smoke", {"machine": "test", "machine_workers": 2, "available_gb": "8", "swap_used_gb": "0",
                                     "requested": None})
    sha = D.write_manifest(out, doc)
    child = (f"SCRIPTS, OUT, SHA, RECEIPTS, STASH = {str(ROOT / 'scripts')!r}, {str(out)!r}, {sha!r}, {str(rec)!r}, "
             f"{str(stash)!r}\n" + STASH_RUN)
    got = subprocess.run([sys.executable, str(ROOT / "scripts" / "round33_watchdog.py"), "--out", str(out),
                          "--time-cap", str(doc["caps"]["time_seconds"]), "--disk-cap", str(doc["caps"]["disk_bytes"]),
                          "--tick", "0.1", "--", sys.executable, "-c", child], timeout=300)
    assert got.returncode == 0
    return out


@linux_only
@needs_archive
@needs_models
def test_a_smoke_receipt_binds_the_certified_output_and_its_measurements(smoke_out):
    p, sha = c34.write_receipt(smoke_out)
    doc = json.loads(p.read_text())
    assert (doc["key"], doc["status"], doc["pass"]) == ("smoke_linux", "PASS", True)
    o = doc["outcome"]
    assert o["comparator"]["pass"] and o["validity"] == [] and o["cross_host"] is None
    assert (o["coverage"]["lhf_decisions"], o["coverage"]["rr_swaps"], o["coverage"]["ao_changing_firings"]) == \
        (46, 20, 22)                                     # facts 10's 23 / 10 / 11, twice (the candidates copy them)
    par = o["games"]["parent"]
    assert len(par) == 12 and all(F_(v["archived"]) > 0 and v["e2e"] is not None for v in par.values())
    assert doc["watchdog"]["factor"] == D.dec(D.linux_smoke_factor(2))
    assert D.present_receipts()["smoke_linux"][0] == sha
    assert c34.write_receipt(smoke_out) == (p, sha)     # written once: a retry keeps the complete receipt
    # the receipt now binds the next launch: the Linux pilot reads its candidate rate and charges its time
    nxt = D.derive("pilot", "linux", {"machine": "t", "machine_workers": 2, "available_gb": "8", "swap_used_gb": "0",
                                      "requested": None}, None, D.present_receipts())
    assert nxt["receipts"] == {"smoke_linux": sha}
    assert nxt["balance"]["charges"]["smoke_linux"]["mac_equivalent"] == \
        D.dec(F_(doc["watchdog"]["active"]) / F_(D.dec(D.linux_smoke_factor(2))))


def F_(x):
    from fractions import Fraction
    return Fraction(x)


@linux_only
@needs_archive
@needs_models
def test_a_changed_smoke_output_gets_no_receipt(smoke_out):
    f = next(f for f in (smoke_out / "ckpt").glob("shop13c_s2+ov2_*.jsonl")
             if json.loads(f.read_text())["row"]["seed"] == 980055)
    g = json.loads(f.read_text())
    g["hands"][5]["total"] = 99999
    f.write_text(json.dumps(g) + "\n")
    with pytest.raises(SystemExit, match="checkpoints"):
        c34.write_receipt(smoke_out)                     # the certified bytes changed: no receipt at all


@linux_only
@needs_archive
def test_the_comparator_fails_a_parent_replay_that_differs_from_the_archive(replays):
    f = next(f for f in (replays / "ckpt").glob("shop13c_s2+ov2_*980055.jsonl"))
    g = json.loads(f.read_text())
    g["hands"][5]["total"] = 99999
    f.write_text(json.dumps(g) + "\n")
    rep = c34.smoke_report(replays, host="linux")
    bad = [r for r in rep["results"] if r["result"] != "pass"]
    assert not rep["pass"] and [r["key"] for r in bad] == [[2, 980055]]
    assert (bad[0]["result"], bad[0]["first"]["stream"], bad[0]["first"]["keys"]) == ("play", "hands", ["total"])


@linux_only
def test_cross_host_comparison_names_the_first_differing_stream(replays, tmp_path):
    mine = {}
    for f in (replays / "ckpt").glob("*.jsonl"):
        g = json.loads(f.read_text())
        k = c34.copy_of(f.name.split("_LHF")[0])
        mine[(c34.agent("candidate", k), int(g["row"]["seed"]))] = g
    other = tmp_path / "other"
    (other / "ckpt").mkdir(parents=True)
    for (a, d), g in mine.items():
        (other / "ckpt" / f"{a}_{c34.ARM}_{d}.jsonl").write_text(json.dumps(g) + "\n")
    receipt = ("r" * 64, {"key": "smoke_mac", "manifest_sha256": "m" * 64,
                          "certified": {"ckpt_set_sha256": R.ckpt_set_sha256(R.ckpt_sha256(other))}})
    assert c34.cross_host(mine, other, receipt)["pass"] is True
    key = (c34.agent("candidate", 2), 980055)
    changed = json.loads(json.dumps(mine[key]))
    changed["hands"][5]["total"] = 1
    got = c34.cross_host({**mine, key: changed}, other, receipt)
    assert got["pass"] is False and got["differences"][0]["first"]["stream"] == "hands"
    assert got["differences"][0]["first"]["keys"] == ["total"]
    with pytest.raises(SystemExit, match="certified"):
        c34.cross_host(mine, other, ("r" * 64, {**receipt[1], "certified": {"ckpt_set_sha256": "0" * 64}}))


def test_pilot_outcome_reads_the_gate_cost_and_bytes(monkeypatch):
    world = c34.world_outcomes([(k, d) for k in c34.COPIES for d in c34.hash_order()[:300]])
    games = {(c34.agent("candidate", k), d): {**w, "blinds": w["blinds"] + (1 if d % 3 == 0 else 0), "seconds": 100.0,
                                              "bytes": 150_000, **{f: 1 for f in c34.ACTIVITY}}
             for (k, d), w in world.items()}
    monkeypatch.setattr(c34, "scan_output", lambda out, lists, host, keep=frozenset(): {"games": games, "full": {},
                                                                                         "failures": []})
    import round33_run as R
    import round34_run as D
    man = {"arm": c34.ARM, "chunk_games": 1, "deals": {"lists": D.stage_lists("pilot")}, "host_key": "mac"}
    timings = [[job[0], tag, 100.0 if i % 2 else 104.0, 1] for i, (job, tag) in enumerate(R.chunks(man))]  # all 900
    cert = {"manifest": man, "done": {"bytes": 270_000_000, "timings": timings}}
    got = c34.pilot_outcome(Path("."), cert)
    plus = sum(1 for (_, d) in world if d % 3 == 0)
    assert got["S"] == plus and got["N"] == 0 and got["status"] == ("PASS" if plus >= 90 else "KILL")
    assert got["mean_candidate_worker_s"] == "102" and got["bytes_per_game"]["all"] == "300000"
    assert got["timing"] == {"games": 900, "timed": 900, "complete": True}
    monkeypatch.setattr(c34, "scan_output", lambda *a, **k: {"games": games, "full": {}, "failures": ["x missing"]})
    with pytest.raises(SystemExit, match="unresolved"):
        c34.pilot_outcome(Path("."), cert)


def panel_results(drop=None, extra=None, agents=None) -> list[dict]:
    agents = agents or [c34.agent("candidate", k) for k in c34.COPIES]
    out = []
    for a in agents:
        deals = [d for d in c34.PANEL_DEALS if (a, d) != drop] + ([extra[1]] if extra and extra[0] == a else [])
        out.append({"agent": a, "arm": c34.ARM, "rows": [{"seed": d} for d in deals]})
    return out


@pytest.mark.parametrize("results,ok", [
    (panel_results(), True), (panel_results(drop=("shop26c2p1_s2+ov2", 100007)), False),
    (panel_results(extra=("shop26c2p1_s1+ov2", 100000)), False),
    (panel_results(agents=["shop26c2p1_s1+ov2", "shop26c2p1_s2+ov2"]), False),
    (panel_results(agents=["shop26c2p1_s1+ov2", "shop26c2p1_s2+ov2", "shop13c_s3+ov2"]), False)])
def test_the_panel_exporter_records_only_the_exact_3_x_300_keys(monkeypatch, tmp_path, results, ok):
    called = []
    monkeypatch.setattr(c34, "stage_evidence", lambda out, stage: ({}, {"pass": True, "status": "VALID"}))
    import rust_shop_panel as rsp
    monkeypatch.setattr(rsp, "record_results", lambda args, res, th: called.append((args, len(res))))
    (tmp_path / "results.json").write_text(json.dumps({"thresholds": {}, "results": results}))
    if ok:
        c34.export_panel(tmp_path, "entry 99")
        assert called and called[0][0].export_arm_a is False and called[0][1] == 3
    else:
        with pytest.raises(SystemExit, match="nothing recorded"):
            c34.export_panel(tmp_path, "entry 99")
        assert not called


def test_every_export_runs_the_evidence_checks_first(monkeypatch, tmp_path):
    def uncertified(out):
        raise SystemExit("not certified")
    monkeypatch.setattr(D, "certify", uncertified)
    (tmp_path / "manifest.json").write_text(json.dumps({"stage": "pilot"}))
    for call in (lambda: c34.export_pairs(tmp_path), lambda: c34.export_panel(tmp_path, "e")):
        with pytest.raises(SystemExit, match="not certified"):
            call()
