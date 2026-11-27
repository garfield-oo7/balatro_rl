"""Round 34 round 2 probes. All writes target pytest scratch directories. No engine games run."""

import json
import os
import subprocess

import pytest

import reevaluate
import round34_check as C
import round34_run as D
import rust_scripted_shop as S
from test_round34_run import clean, finished, inputs, receipt_doc, receipts, smoke_doc, write_real_chunks


def git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def init(root):
    root.mkdir()
    git(root, "init", "-b", "round34-run")
    git(root, "-c", "user.name=Review", "-c", "user.email=review@example.invalid",
        "commit", "--allow-empty", "-qm", "base")


def test_local_commits_do_not_reserve_two_pilot_launches(monkeypatch, tmp_path):
    remote = tmp_path / "remote"
    first = tmp_path / "linux"
    second = tmp_path / "mac"
    init(remote)
    git(remote, "config", "receive.denyCurrentBranch", "ignore")
    git(tmp_path, "clone", str(remote), str(first))
    git(tmp_path, "clone", str(remote), str(second))
    monkeypatch.setattr(D, "check_manifest", lambda *_: None)
    launches = []
    for root in (first, second):
        monkeypatch.setattr(D, "ROOT", root)
        monkeypatch.setattr(D, "LEDGER", root / "launches.tsv")
        out = root / "pilot"
        host = root.name
        sha = D.write_manifest(out, {"stage": "pilot", "host_key": host})
        git(root, "add", "launches.tsv")
        git(root, "-c", "user.name=Review", "-c", "user.email=review@example.invalid",
            "commit", "-qm", "reserve pilot")
        launches.append((root, out, sha))
    git(first, "push", "origin", "round34-run")
    with pytest.raises(subprocess.CalledProcessError):
        git(second, "push", "origin", "round34-run")
    admitted = []
    for root, out, sha in launches:
        monkeypatch.setattr(D, "ROOT", root)
        monkeypatch.setattr(D, "LEDGER", root / "launches.tsv")
        try:
            admitted.append(D.admit(out, sha)["host_key"])
        except SystemExit:
            pass
    assert len(admitted) <= 1, admitted


def test_export_rejects_uncommitted_receipts(monkeypatch, tmp_path):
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


def test_resume_requires_the_integer_deal_that_the_worker_uses(tmp_path):
    doc = smoke_doc()
    path, = write_real_chunks(tmp_path, doc, 1)
    assert D.resume_failures(tmp_path, doc) == []
    game = json.loads(path.read_text())
    game["row"]["seed"] = str(game["row"]["seed"])
    path.write_text(json.dumps(game) + "\n")
    assert D.resume_failures(tmp_path, doc)


def test_live_watch_rejects_a_valid_game_in_the_wrong_chunk(tmp_path):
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


def test_rss_coverage_cannot_forget_a_pool_that_played(tmp_path):
    # Segment 1's measurement is missing after a copy. Segment 2's reading survives.
    rss = tmp_path / "rss"
    rss.mkdir()
    (rss / "2.json").write_text(json.dumps({"segment": 2, "peak_bytes": 450_000_000, "covered": True}))
    assert D.rss_over_segments(tmp_path, [1, 2])["covered"] is False


def test_timing_log_retry_cannot_fill_an_untimed_game_with_a_duplicate(monkeypatch, tmp_path):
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


def test_interrupted_panel_export_can_finish_on_retry(monkeypatch, tmp_path):
    # Stub only the certified input and the writes within a cell. Keep the real exporter and folder guard.
    import rust_shop_panel as rsp

    results = [{"agent": C.agent("candidate", k), "arm": C.ARM, "rows": [{"seed": d, "visits": []}
                for d in C.PANEL_DEALS], "events": []} for k in C.COPIES]
    data = tmp_path / "data"
    monkeypatch.setattr(reevaluate, "data_dir", lambda: data)
    monkeypatch.setattr(C, "stage_evidence", lambda *a: ({}, {"pass": True}))

    def interrupted(*args):
        raise OSError("simulated interrupted first CSV write")

    monkeypatch.setattr(rsp, "_write_csv", interrupted)
    # Supply the stream containers read before the first write.
    for result in results:
        for stream in ("hand_events", "blinds", "hands", "game_end", "af_changes", "af_sales"):
            result[stream] = []
    (tmp_path / "results.json").write_text(json.dumps({"results": results, "thresholds": {}}))
    with pytest.raises(OSError, match="interrupted"):
        C.export_panel(tmp_path, "review")

    def reached_write(*args):
        raise RuntimeError("retry reached first CSV write")

    monkeypatch.setattr(rsp, "_write_csv", reached_write)
    with pytest.raises(RuntimeError, match="retry reached"):
        C.export_panel(tmp_path, "review")


@pytest.mark.parametrize("raw", ["", '{"stage":[],"lists":[]}'])
def test_malformed_set_admission_refuses_cleanly(monkeypatch, raw):
    monkeypatch.setenv(S.ROUND34_ADMISSION_ENV, raw)
    with pytest.raises(S.Round34ReservedDeal):
        S.check_round34_deal(100000, C.ARM, C.agent("candidate", 1))


def test_fill_activity_is_reported_with_its_stream_and_step():
    original = {"identity": {"flags": {}}, "row": {"seed": 1}}
    replay = {**original, "lhf_exec": [{"step": 42}]}
    failures = C.r31.f_activity("copy 1 deal 1", replay, None)
    assert failures
    diff = C.first_difference(original, replay, True, failures)
    assert (diff["stream"], diff["step"]) == ("lhf_exec", 42)


def test_pilot_finalizer_accepts_the_committed_list(monkeypatch, tmp_path, receipts):
    import finalize_panel

    receipts("smoke_mac")
    monkeypatch.setattr(D, "host_key", lambda: "mac")
    man = D.build_manifest("pilot", inputs())
    out = tmp_path / "pilot"
    ckpt = out / "ckpt"
    ckpt.mkdir(parents=True)
    (out / "manifest.json").write_text(json.dumps(man))
    results = []
    for agent, deals in man["deals"]["lists"].items():
        rows = [{"seed": d} for d in deals]
        results.append({"agent": agent, "arm": D.ARM, "rows": rows})
        (ckpt / f"{agent}_{D.ARM}.jsonl").write_text(
            "".join(json.dumps({"row": r}) + "\n" for r in rows)
        )
    data = {"results": results, "n": 900, "deal_list_sha256": man["deals"]["list_sha256"]}
    assert finalize_panel.list_pairs(out, data, S.round34_list_path("pilot"))["pairs"] == 900


def test_certify_refuses_a_launch_ledger_that_differs_from_head(finished, monkeypatch):
    out, _ = finished
    monkeypatch.setattr(D, "ledger_committed", lambda: False)
    with pytest.raises(SystemExit, match="commit"):
        D.certify(out)
