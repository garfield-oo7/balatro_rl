"""Round 34 build fix round 2 (round34/fix_brief_r2.md; Sol r2 findings 1-11): one test per property, red before its
fix. Sol's twelve r2 probes (advisor/round34_r2_tests/test_review.py) are mirrored here unchanged in substance. No game
is played; the git tests use scratch repositories with a scratch remote."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import reevaluate  # noqa: E402
import round33_run as R  # noqa: E402
import round34_check as C  # noqa: E402
import round34_run as D  # noqa: E402
import rust_scripted_shop as S  # noqa: E402
from test_round34_run import (clean, finished, inputs, receipt_doc, receipts, smoke_doc,  # noqa: E402,F401
                              write_real_chunks)

on_linux = pytest.mark.skipif(sys.platform != "linux" or R.host_id() != R.HOST_PINS["linux"],
                              reason="the pinned Linux host (its wheel, /proc)")
needs_models = pytest.mark.skipif(any(C.model_failures(a) for a in C.MODEL_PINS),
                                  reason="needs the six final.zip and manifest.json files in runs/")


# ------------------------------------------------------------------------------------------------ rule 3
def test_every_stage_plays_one_game_per_chunk():
    """The game boundary is the chunk boundary on every stage, so a chunk's check and its timing are one game's."""
    assert {s: st.chunk_games for s, st in D.STAGES.items()} == {s: 1 for s in D.STAGES}


# ------------------------------------------------------------------------------------------------ finding 4
def test_r2_probe_live_watch_rejects_a_valid_game_in_the_wrong_chunk(tmp_path):                  # Sol r2, mirrored
    doc = smoke_doc()
    path, = write_real_chunks(tmp_path, doc, 1)
    record = path.read_text()
    path.unlink()
    watch = D.LineWatch(tmp_path, doc)
    second_job, tag = D.R.chunks(doc)[1]
    wrong_path = path.with_name(f"{second_job[0]}_{second_job[1]}{tag}.jsonl")
    assert second_job[3][0] != json.loads(record)["row"]["seed"]
    wrong_path.write_text(record)
    assert watch()


POOL = r"""
import json, sys
from pathlib import Path
sys.path[:0] = [SCRIPTS, TESTS]
import round33_run as R, round34_run as D, round34_pool_fake
R.play_chunk = round34_pool_fake.play_chunk_real        # the real chunk wrapper; only run_job is a stand-in
doc, out = json.loads(DOC), Path(OUT)
(out / "ckpt").mkdir(parents=True, exist_ok=True)
err = None
try:
    R.play(out, doc, [], context="spawn", check=D.game_check(doc))
except SystemExit as e:
    err = str(e)
print("RESULT " + json.dumps({"err": err}))
"""


def run_real_chunks(tmp_path, change):
    """Copy 1's four smoke parent replays on a one-worker spawn pool with no pause between games, the first game's
    line changed by `change`; (process, result, OUT)."""
    from test_round34_run import unit1_lines
    agent = C.agent("parent", 1)
    deals = [d for k, d in C.SMOKE_KEYS if k == 1]
    lines = {f"{a} {d}": line for (a, d), line in unit1_lines().items() if a == agent}
    g = json.loads(lines[f"{agent} {deals[0]}"])
    change(g)
    lines[f"{agent} {deals[0]}"] = json.dumps(g) + "\n"
    (tmp_path / "stash.json").write_text(json.dumps(lines))
    doc = {"arm": C.ARM, "chunk_games": 1, "deals": {"lists": {agent: deals}}, "workers": 1, "host_key": "linux"}
    out = tmp_path / "out"
    code = (f"SCRIPTS, TESTS, DOC, OUT = {str(ROOT / 'scripts')!r}, {str(ROOT / 'tests')!r}, {json.dumps(doc)!r}, "
            f"{str(out)!r}\n" + POOL)
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300,
                       env={**os.environ, "R34_FAKE_STASH": str(tmp_path / "stash.json")})
    got = [json.loads(ln[7:]) for ln in p.stdout.splitlines() if ln.startswith("RESULT ")]
    return p, (got[0] if got else None), out


@on_linux
@needs_models
@pytest.mark.parametrize("change,match", [
    (lambda g: g["game_end"][0].__setitem__("outcome", "truncated"), "truncated"),
    (lambda g: g["row"].__setitem__("masked_taken", 1), "masked actions"),
    (lambda g: g["row"].__setitem__("seed", 980631), "dispatched deal"),          # a valid game, another chunk's deal
    (lambda g: g["row"].__setitem__("seed", str(g["row"]["seed"])), "dispatched deal")])
def test_a_recorded_invalid_game_stops_the_worker_before_its_next_game(tmp_path, change, match):
    p, got, out = run_real_chunks(tmp_path, change)
    assert p.returncode == 0 and got is not None, p.stderr[-2000:]
    assert got["err"] and "fails its checks" in got["err"] and match in got["err"], got
    assert match in json.loads((out / "invalid.json").read_text())["error"]
    assert len(list((out / "ckpt").glob("*.jsonl"))) == 1    # the worker started no other game


# ------------------------------------------------------------------------------------------------ findings 1, 2, 9
def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout


def commit(root, *paths, msg="r"):
    git(root, "add", *map(str, paths))
    git(root, "-c", "user.name=Review", "-c", "user.email=review@example.invalid", "commit", "-qm", msg)


def init(root):
    root.mkdir()
    git(root, "init", "-b", "round34-run")
    git(root, "-c", "user.name=Review", "-c", "user.email=review@example.invalid", "commit", "--allow-empty", "-qm",
        "base")


def two_checkouts(tmp_path):
    """A scratch remote and two clones of its round34-run branch (the Linux and the Mac coordinator)."""
    remote = tmp_path / "remote"
    init(remote)
    git(remote, "config", "receive.denyCurrentBranch", "ignore")
    for name in ("linux", "mac"):
        git(tmp_path, "clone", "-q", str(remote), str(tmp_path / name))
    return remote, tmp_path / "linux", tmp_path / "mac"


def on(monkeypatch, root):
    monkeypatch.setattr(D, "ROOT", root)
    monkeypatch.setattr(D, "LEDGER", root / "launches.tsv")


def test_r2_probe_local_commits_do_not_reserve_two_pilot_launches(monkeypatch, tmp_path):        # Sol r2, mirrored
    _, first, second = two_checkouts(tmp_path)
    monkeypatch.setattr(D, "check_manifest", lambda *_: None)
    launches = []
    for root in (first, second):
        on(monkeypatch, root)
        out = root / "pilot"
        sha = D.write_manifest(out, {"stage": "pilot", "host_key": root.name})
        commit(root, "launches.tsv", msg="reserve pilot")
        launches.append((root, out, sha))
    git(first, "push", "-q", "origin", "round34-run")
    with pytest.raises(subprocess.CalledProcessError):
        git(second, "push", "-q", "origin", "round34-run")
    admitted = []
    for root, out, sha in launches:
        on(monkeypatch, root)
        try:
            admitted.append(D.admit(out, sha)["host_key"])
        except SystemExit:
            pass
    assert len(admitted) <= 1, admitted


def reserved_pilot(monkeypatch, tmp_path):
    """The Linux coordinator's pilot reservation published; the Mac's committed locally, its push rejected."""
    remote, linux, mac = two_checkouts(tmp_path)
    monkeypatch.setattr(D, "check_manifest", lambda *_: None)
    sha = {}
    for root in (linux, mac):
        on(monkeypatch, root)
        sha[root.name] = D.write_manifest(root / "pilot", {"stage": "pilot", "host_key": root.name})
        commit(root, "launches.tsv", msg="reserve pilot")
    git(linux, "push", "-q", "origin", "round34-run")
    return remote, linux, mac, sha


def play_one(out):
    (out / "ckpt").mkdir(exist_ok=True)
    (out / "ckpt" / "x.jsonl").write_text("{}\n")      # OUT recorded a game: a resume from now on


def test_a_losing_reservation_pushed_anyway_never_launches_and_the_winner_keeps_its_pin(monkeypatch, tmp_path):
    remote, linux, mac, sha = reserved_pilot(monkeypatch, tmp_path)
    on(monkeypatch, linux)
    D.admit(linux / "pilot", sha["linux"])               # the winner's first launch
    play_one(linux / "pilot")
    on(monkeypatch, mac)                                 # the loser merges the published ledger, keeps both rows, pushes
    git(mac, "fetch", "-q", "origin")
    rows = (linux / "launches.tsv").read_text() + (mac / "launches.tsv").read_text().splitlines(True)[-1]
    git(mac, "reset", "-q", "--hard", "origin/round34-run")
    (mac / "launches.tsv").write_text(rows)
    commit(mac, "launches.tsv", msg="both rows")
    git(mac, "push", "-q", "origin", "round34-run")
    with pytest.raises(SystemExit, match="more than one host or OUT"):
        D.admit(mac / "pilot", sha["mac"])                # never a second pilot launch
    on(monkeypatch, linux)
    git(linux, "pull", "-q", "--ff-only", "origin", "round34-run")
    assert D.admit(linux / "pilot", sha["linux"])["host_key"] == "linux"      # the played OUT resumes
    assert D.published_row("pilot", "linux", "pilot", sha["linux"])             # and certification finds its row


def test_a_first_launch_needs_the_network_and_a_resume_does_not(monkeypatch, tmp_path):
    remote, linux, _, sha = reserved_pilot(monkeypatch, tmp_path)
    on(monkeypatch, linux)
    git(linux, "remote", "set-url", "origin", str(tmp_path / "unreachable"))
    with pytest.raises(SystemExit, match="fetch"):
        D.admit(linux / "pilot", sha["linux"])           # never played: the published row is required now
    play_one(linux / "pilot")
    assert D.admit(linux / "pilot", sha["linux"])["host_key"] == "linux"      # a reboot does not strand a run


def test_a_stale_checkout_cannot_reserve_over_the_published_ledger(monkeypatch, tmp_path):
    _, linux, mac, _ = reserved_pilot(monkeypatch, tmp_path)
    on(monkeypatch, mac)                                 # its own reservation was rejected and is still in HEAD
    with pytest.raises(SystemExit, match="pull first"):
        D.write_manifest(mac / "smoke", {"stage": "smoke", "host_key": "mac"})


def test_r2_probe_export_rejects_uncommitted_receipts(monkeypatch, tmp_path):                  # Sol r2, mirrored
    root = tmp_path / "checkout"
    init(root)
    receipt_dir = root / "notes/decisions/rust_port/round34/receipts"
    receipt_dir.mkdir(parents=True)
    monkeypatch.setattr(D, "ROOT", root)
    monkeypatch.setattr(D, "RECEIPT_DIR", receipt_dir)
    for key, status in (("smoke_mac", "PASS"), ("pilot", "PASS"), ("fresh", "HELPS")):
        (receipt_dir / f"{key}.json").write_text(json.dumps(receipt_doc(key, status=status)))
    have = D.present_receipts()
    out = tmp_path / "panel"
    hashes = {k: "b" * 64 for k in ("done_sha256", "ckpt_set_sha256", "results_sha256", "ledger_sha256")}
    manifest_sha = "a" * 64
    man = {"stage": "panel", "host_key": "mac", "deals": {"lists": D.stage_lists("panel")},
           **D.derive("panel", "mac", inputs(), have["fresh"][0], have)}
    panel = {**receipt_doc("panel", status="VALID"), "certified": hashes, "manifest_sha256": manifest_sha}
    (receipt_dir / "panel.json").write_text(json.dumps(panel))
    monkeypatch.setattr(D, "certify", lambda _: {"key": "panel", "manifest": man, "manifest_sha256": manifest_sha,
                                               **hashes})
    monkeypatch.setattr(C, "scan_output", lambda *a: {"failures": []})
    assert not D.R.tree_clean(root, ["notes/decisions/rust_port/round34/receipts/fresh.json"])
    with pytest.raises(SystemExit, match="commit"):
        C.stage_evidence(out, "panel")
    commit(root, receipt_dir / "smoke_mac.json", receipt_dir / "pilot.json", receipt_dir / "fresh.json")
    with pytest.raises(SystemExit, match="panel receipt .* is not committed"):     # the stage's own receipt too
        C.stage_evidence(out, "panel")
    commit(root, receipt_dir / "panel.json")
    assert C.stage_evidence(out, "panel")[1]["key"] == "panel"


@needs_models
@on_linux                                                # `finished` launches a Linux smoke as the live host
def test_r2_probe_certify_refuses_a_launch_ledger_that_differs_from_head(finished, monkeypatch):  # Sol r2, mirrored
    out, _ = finished
    monkeypatch.setattr(D, "ledger_committed", lambda: False)
    with pytest.raises(SystemExit, match="commit"):
        D.certify(out)


@needs_models
@on_linux
def test_certify_derives_the_caps_again_from_the_bound_receipts(clean, tmp_path):
    clean("smoke_mac", active="500")                     # the Linux smoke binds it: its caps and factor follow from it
    out = tmp_path / "jobs" / "smoke_linux"
    doc = D.build_manifest("smoke", inputs(machine_workers=2))
    assert doc["receipts"].keys() == {"smoke_mac"}
    sha = D.write_manifest(out, doc)
    from test_round34_run import watched
    assert watched(out, sha, str(doc["caps"]["time_seconds"]), str(doc["caps"]["disk_bytes"])) == 0
    assert D.certify(out)["key"] == "smoke_linux"
    clean("smoke_mac", active="501")                     # the bound receipt is not those bytes any more
    with pytest.raises(SystemExit, match="smoke_mac receipt the manifest bound"):
        D.certify(out)


def test_the_shared_reconciliation_refuses_an_uncommitted_shared_receipt(receipts, monkeypatch):
    from test_round34_fix1 import shared_cert
    cert = shared_cert("linux", active="100")
    receipts("smoke_mac")
    real = D.committed
    monkeypatch.setattr(D, "committed", lambda p, ref="HEAD": None if Path(p).name == "smoke_mac.json" else real(p, ref))
    monkeypatch.setattr(D, "certify", lambda out: cert)
    monkeypatch.setattr(C, "smoke_outcome", lambda *a, **k: {"status": "PASS", "pass": True})
    with pytest.raises(SystemExit, match="smoke_mac receipt .* is not committed"):
        C.write_receipt(Path("x"))


# ------------------------------------------------------------------------------------------------ finding 7
def test_r2_probe_timing_log_retry_cannot_fill_an_untimed_game_with_a_duplicate(monkeypatch, tmp_path):  # mirrored
    a = C.agent("candidate", 1)
    log = D.TimingLog(tmp_path, 1, [(a, "_part0of300", 65.0, 1)])
    real_fsync = os.fsync

    def failed_fsync(_):
        raise OSError("simulated fsync failure after flush")

    monkeypatch.setattr(os, "fsync", failed_fsync)
    with pytest.raises(OSError, match="after flush"):
        log()
    monkeypatch.setattr(os, "fsync", real_fsync)
    log()  # run() calls log() again in its finally block.
    mean, _ = C.mean_worker_s({"timings": D.all_timings(tmp_path)}, 2)
    assert mean is None


def pilot_doc() -> dict:
    return {"arm": C.ARM, "chunk_games": 1, "deals": {"lists": D.stage_lists("pilot")}}


def test_a_duplicate_timing_never_stands_in_for_an_untimed_game():
    man = pilot_doc()
    chunks = R.chunks(man)
    rows = [[job[0], tag, 100.0, 1] for job, tag in chunks]
    dup = [*rows[:-1], rows[0]]                          # the last game untimed, the first timed twice: still 900 rows
    assert C.mean_worker_s({"timings": rows}, 900)[0] == 100
    assert C.mean_worker_s({"timings": dup}, 900)[0] is None
    assert C.mean_worker_s({"timings": [*rows[:-1], [*rows[-1][:3], 2]]}, 900)[0] is None    # a row is one game
    e2e = C.per_game_e2e(man, {"timings": dup})
    first = (chunks[0][0][0], chunks[0][0][3][0])
    assert first not in e2e and len(e2e) == 898          # an ambiguous game is untimed, not timed twice


# ------------------------------------------------------------------------------------------------ finding 6 (coerced types)
@needs_models
@on_linux
def test_r2_probe_resume_requires_the_integer_deal_that_the_worker_uses(tmp_path):            # Sol r2, mirrored
    doc = smoke_doc()
    path, = write_real_chunks(tmp_path, doc, 1)
    assert D.resume_failures(tmp_path, doc) == []
    game = json.loads(path.read_text())
    game["row"]["seed"] = str(game["row"]["seed"])
    path.write_text(json.dumps(game) + "\n")
    assert D.resume_failures(tmp_path, doc)


@needs_models
@on_linux
@pytest.mark.parametrize("change", [
    lambda line: line.replace('"seed": 980562', '"seed": Infinity'),
    lambda line: line.replace('"seed": 980562', '"seed": 980562.0'),
    lambda line: line.replace('"seed": 980562', '"seed": true'),
    lambda line: json.dumps({**json.loads(line), "seconds": "12.5"}) + "\n",
    lambda line: json.dumps({**json.loads(line), "seconds": None}) + "\n",
    lambda line: json.dumps({k: v for k, v in json.loads(line).items() if k != "seconds"}) + "\n"])
def test_resume_refuses_every_value_run_job_would_read_otherwise(tmp_path, change):
    doc = smoke_doc()
    path, = write_real_chunks(tmp_path, doc, 1)
    assert '"seed": 980562' in path.read_text()
    path.write_text(change(path.read_text()))
    assert D.resume_failures(tmp_path, doc)              # a refusal before any worker, never a crash


def test_values_read_back_from_disk_are_typed_not_coerced(tmp_path):
    rows = [{"agent": C.agent("candidate", k), "arm": C.ARM, "rows": [{"seed": d} for d in C.PANEL_DEALS]}
            for k in C.COPIES]
    assert C.panel_keys_failures(rows) == []
    rows[0]["rows"][0]["seed"] = "100000"
    assert C.panel_keys_failures(rows)
    (tmp_path / "timings").mkdir()
    (tmp_path / "timings" / "1.jsonl").write_text('["a", "_part0of9", 1.0, "1"]\n["a", "_part1of9", Infinity, 1]\n'
                                                   '["a", "_part2of9", 2.5, 1]\n')
    assert D.all_timings(tmp_path) == [["a", "_part2of9", 2.5, 1]]
    for bad in ("Infinity", "NaN", float("inf"), "x"):
        with pytest.raises(SystemExit):
            D.frac(bad)


def test_the_completion_scan_refuses_a_string_deal(tmp_path):
    a = C.agent("parent", 1)
    (tmp_path / "ckpt").mkdir()
    (tmp_path / "ckpt" / f"{a}_{C.ARM}_part0of4.jsonl").write_text(json.dumps({"row": {"seed": "980562"}}) + "\n")
    scan = C.scan_output(tmp_path, {a: [980562]}, "linux")
    assert any("not an integer" in m for m in scan["failures"]) and not scan["games"]


# ------------------------------------------------------------------------------------------------ finding 5
def test_r2_probe_rss_coverage_cannot_forget_a_pool_that_played(tmp_path):                      # Sol r2, mirrored
    # Segment 1's measurement is missing after a copy. Segment 2's reading survives.
    rss = tmp_path / "rss"
    rss.mkdir()
    (rss / "2.json").write_text(json.dumps({"segment": 2, "peak_bytes": 450_000_000, "covered": True}))
    assert D.rss_over_segments(tmp_path, [1, 2])["covered"] is False


def test_coverage_needs_a_covered_typed_reading_for_every_segment(tmp_path):
    rss = tmp_path / "rss"
    rss.mkdir()
    for s in (1, 2):
        (rss / f"{s}.json").write_text(json.dumps({"segment": s, "peak_bytes": 400_000_000 + s, "covered": True}))
    assert D.rss_over_segments(tmp_path, [1, 2])["covered"] is True
    assert D.rss_over_segments(tmp_path, [])["covered"] is False
    (rss / "2.json").write_text(json.dumps({"segment": 2, "peak_bytes": "500000000", "covered": True}))
    got = D.rss_over_segments(tmp_path, [1, 2])
    assert (got["covered"], got["peak_bytes"]) == (False, 400_000_001)


# ------------------------------------------------------------------------------------------------ finding 10
@pytest.mark.parametrize("raw", ["", '{"stage":[],"lists":[]}', '{"stage":{},"lists":[]}', '{"stage":"smoke"}',
                                 '{"stage":"smoke","lists":[{"name":[],"sha256":"x"}]}',
                                 '{"stage":"smoke","lists":[{"name":"smoke_parent","sha256":Infinity}]}',
                                 '{"stage":"smoke","lists":["smoke_parent"]}'])
def test_r2_probe_malformed_set_admission_refuses_cleanly(monkeypatch, raw):          # Sol r2, mirrored and widened
    monkeypatch.setenv(S.ROUND34_ADMISSION_ENV, raw)
    with pytest.raises(S.Round34ReservedDeal):
        S.check_round34_deal(100000, C.ARM, C.agent("candidate", 1))
    assert not S.round34_admits(980562, C.ARM, C.agent("parent", 1))


# ------------------------------------------------------------------------------------------------ finding 11
def test_r2_probe_fill_activity_is_reported_with_its_stream_and_step():                        # Sol r2, mirrored
    original = {"identity": {"flags": {}}, "row": {"seed": 1}}
    replay = {**original, "lhf_exec": [{"step": 42}]}
    failures = C.r31.f_activity("copy 1 deal 1", replay, None)
    assert failures
    diff = C.first_difference(original, replay, True, failures)
    assert (diff["stream"], diff["step"]) == ("lhf_exec", 42)


def test_fill_summaries_and_rule_failures_name_their_field_or_stream():
    original = {"identity": {"flags": {}}, "row": {"seed": 1}}
    replay = {**original, "row": {"seed": 1, "lhf_decisions": 2}}
    failures = C.r31.end_to_end_failures("copy 1 deal 1", original, replay, True)
    assert failures
    diff = C.first_difference(original, replay, True, failures)
    assert (diff["stream"], diff["keys"]) == ("row", ["lhf_decisions"])
    assert C.first_difference(original, {**original, "lhf_exec": []}, True, ["x"])["stream"] != "lhf_exec"
    shop = {**original, "events": [{"phase": "shop", "action": "NextRound", "ante": 3}], "ao_log": []}
    bad = C.r31.ao_failures("copy 1 deal 1", shop)
    assert C.first_difference(shop, shop, False, bad)["stream"] == "ao_log"


def test_an_identity_only_difference_names_its_field(monkeypatch):
    monkeypatch.setattr(C, "archived_failures", lambda *a: [])
    monkeypatch.setattr(C, "live_identity_failures", lambda *a: ["copy 1 deal 2: live engine x is not the linux wheel"])
    monkeypatch.setattr(C, "play_failures", lambda *a: [])
    got = C.compare_one((1, 2), {"fill": "0"}, {}, {"row": {}}, "d")
    assert got["result"] == "identity"
    assert got["first"]["stream"] == "identity" and "live engine" in got["first"]["keys"][0]


# ------------------------------------------------------------------------------------------------ finding 3
def list_output(tmp_path, monkeypatch, stage, host="mac"):
    """A driver-built manifest of `stage` and matching synthetic results and checkpoints (no game)."""
    monkeypatch.setattr(D, "host_key", lambda: host)
    man = D.build_manifest(stage, inputs())
    out = tmp_path / stage
    ckpt = out / "ckpt"
    ckpt.mkdir(parents=True)
    (out / "manifest.json").write_text(json.dumps(man))
    results = []
    for agent, deals in man["deals"]["lists"].items():
        rows = [{"seed": d} for d in deals]
        results.append({"agent": agent, "arm": D.ARM, "rows": rows})
        (ckpt / f"{agent}_{D.ARM}.jsonl").write_text("".join(json.dumps({"row": r}) + "\n" for r in rows))
    return out, man, {"results": results, "n": sum(len(v) for v in man["deals"]["lists"].values()),
                      "deal_list_sha256": man["deals"]["list_sha256"]}


def test_r2_probe_pilot_finalizer_accepts_the_committed_list(monkeypatch, tmp_path, receipts):  # Sol r2, mirrored
    import finalize_panel
    receipts("smoke_mac")
    out, _, data = list_output(tmp_path, monkeypatch, "pilot")
    assert finalize_panel.list_pairs(out, data, S.round34_list_path("pilot"))["pairs"] == 900


def test_two_list_stages_finalize_with_both_committed_lists_only(monkeypatch, tmp_path, receipts):
    import finalize_panel
    out, man, data = list_output(tmp_path, monkeypatch, "smoke", host="linux")
    files = [S.round34_list_path(n) for n in D.STAGES["smoke"].lists]
    got = finalize_panel.list_pairs(out, data, files)
    assert got["pairs"] == 24 and got["files"] == man["deals"]["files"]
    with pytest.raises(SystemExit, match="committed list"):
        finalize_panel.list_pairs(out, data)             # a manifest that pins its list files needs them
    with pytest.raises(SystemExit, match="pinned list file"):
        finalize_panel.list_pairs(out, data, files[:1])
    with pytest.raises(SystemExit, match="pinned list file"):
        finalize_panel.list_pairs(out, data, [files[0], S.round34_list_path("pilot")])


# ------------------------------------------------------------------------------------------------ finding 8
def panel_data(tmp_path, monkeypatch):
    results = [{"agent": C.agent("candidate", k), "arm": C.ARM, "rows": [{"seed": d, "visits": []}
                for d in C.PANEL_DEALS], "events": []} for k in C.COPIES]
    for result in results:
        for stream in ("hand_events", "blinds", "hands", "game_end", "af_changes", "af_sales"):
            result[stream] = []
    data = tmp_path / "data"
    monkeypatch.setattr(reevaluate, "data_dir", lambda: data)
    monkeypatch.setattr(C, "stage_evidence", lambda *a: ({}, {"pass": True}))
    (tmp_path / "results.json").write_text(json.dumps({"results": results, "thresholds": {}}))
    return data


def test_r2_probe_interrupted_panel_export_can_finish_on_retry(monkeypatch, tmp_path):          # Sol r2, mirrored
    import rust_shop_panel as rsp
    panel_data(tmp_path, monkeypatch)

    def interrupted(*args):
        raise OSError("simulated interrupted first CSV write")

    monkeypatch.setattr(rsp, "_write_csv", interrupted)
    with pytest.raises(OSError, match="interrupted"):
        C.export_panel(tmp_path, "review")

    def reached_write(*args):
        raise RuntimeError("retry reached first CSV write")

    monkeypatch.setattr(rsp, "_write_csv", reached_write)
    with pytest.raises(RuntimeError, match="retry reached"):
        C.export_panel(tmp_path, "review")


def test_an_interrupted_shared_csv_write_keeps_the_old_file_and_a_retry_completes(monkeypatch, tmp_path):
    import csv

    import rust_shop_panel as rsp
    data = panel_data(tmp_path, monkeypatch)
    rows = json.loads((tmp_path / "results.json").read_text())
    for r in rows["results"]:
        r["rows"] = [{**x, "blinds": 3, "ante": 2, "won": 0} for x in r["rows"]]
        r.update({k: [] for k in ("ao_log", "lh_log", "rr_log", "rr_track", "lhf_exec")},
                 identity={"flags": {}, "model_sha256": "0" * 64}, model="m")
    (tmp_path / "results.json").write_text(json.dumps(rows))
    monkeypatch.setattr(rsp, "summarize", lambda r: {"mean_blinds": 3.0, "blinds_ci95": 0.0, "mean_steps": 1})
    monkeypatch.setattr(rsp, "_write_csv", lambda *a: None)                 # the per-cell streams are not under test
    data.mkdir()
    (data / "per_seed.csv").write_text("agent,mode,seed,blinds\nother,greedy,1,4\n")
    real = csv.DictWriter.writerows

    def torn(self, rs):
        rs = list(rs)
        real(self, rs[:2])
        if any(r.get("agent") == "other" for r in rs):  # the shared per_seed.csv: stop in the middle
            raise KeyboardInterrupt
        real(self, rs[2:])
    monkeypatch.setattr(csv.DictWriter, "writerows", torn)
    with pytest.raises(KeyboardInterrupt):
        C.export_panel(tmp_path, "review")
    assert (data / "per_seed.csv").read_text() == "agent,mode,seed,blinds\nother,greedy,1,4\n"   # never torn
    monkeypatch.setattr(csv.DictWriter, "writerows", real)
    C.export_panel(tmp_path, "review")                   # the interrupted export finishes from the same OUT
    per_seed = list(csv.DictReader(open(data / "per_seed.csv")))
    assert len(per_seed) == 901 and per_seed[0]["agent"] == "other"
    with pytest.raises(SystemExit, match="recorded already"):
        C.export_panel(tmp_path, "review again")         # a complete export is never replaced
    assert len(list(csv.DictReader(open(data / "per_seed.csv")))) == 901


def test_a_rejected_reservation_never_resumes_even_with_a_line_under_its_out(monkeypatch, tmp_path):
    _, linux, mac, sha = reserved_pilot(monkeypatch, tmp_path)
    on(monkeypatch, mac)
    play_one(mac / "pilot")                              # one stray line makes it look played
    with pytest.raises(SystemExit, match="launch ledger"):
        D.admit(mac / "pilot", sha["mac"])               # its row was never published at origin/round34-run


def test_certification_matches_its_own_out_path_when_two_outs_share_a_basename(monkeypatch, tmp_path):
    monkeypatch.setattr(D, "LEDGER", tmp_path / "launches.tsv")
    from test_round34_run import as_committed
    as_committed(monkeypatch)
    rows = [("pilot", "linux", "/a/pilot", "1" * 64), ("pilot", "linux", "/b/pilot", "2" * 64)]
    D.LEDGER.write_text("\t".join(D.LEDGER_COLUMNS) + "\n" + "".join("\t".join(r) + "\tT\n" for r in rows))
    assert D.published_row("pilot", "linux", "pilot", "1" * 64)["out"] == "/a/pilot"       # the winner certifies
    assert D.published_row("pilot", "linux", "pilot", "3" * 64) is None
    D.LEDGER.write_text(D.LEDGER.read_text() + "pilot\tlinux\t/a/pilot\t" + "4" * 64 + "\tT\n")
    assert D.published_row("pilot", "linux", "pilot", "1" * 64) is None                     # a replaced pin is not it
