"""Run with PYTHONPATH=scripts and the project's Python. The fixtures play no games."""

import json
from dataclasses import asdict

import pytest

import round34_check as C
import round34_run as D
import rust_scripted_shop as S


def test_launched_pilot_refuses_alternate_output_parent(monkeypatch, tmp_path):
    first = tmp_path / "first_parent" / "pilot"
    second = tmp_path / "second_parent" / "pilot"
    for out in (first, second):
        out.mkdir(parents=True)
        (out / "manifest.json").write_text('{"stage":"pilot","host_key":"linux"}\n')
    monkeypatch.setattr(D, "check_manifest", lambda *_: None)
    D.R.register(first, "pilot", D.R.manifest_sha(first), launch=True, registry=D.REGISTRY)

    with pytest.raises(SystemExit):
        D.admit(second, D.R.manifest_sha(second))


def test_export_rejects_missing_bound_fresh_receipt(monkeypatch, tmp_path):
    hashes = {k: "b" * 64 for k in ("done_sha256", "ckpt_set_sha256", "results_sha256", "ledger_sha256")}
    cert = {
        **hashes,
        "manifest": {
            "stage": "panel",
            "deals": {"lists": D.stage_lists("panel")},
            "host_key": "mac",
            "receipts": {"fresh": "f" * 64, "pilot": "c" * 64},
        },
        "key": "panel",
        "manifest_sha256": "a" * 64,
    }
    own = {"manifest_sha256": cert["manifest_sha256"], "out": tmp_path.name, "certified": hashes}
    monkeypatch.setattr(D, "certify", lambda _: cert)
    monkeypatch.setattr(D, "present_receipts", lambda: {"panel": ("d" * 64, own)})
    monkeypatch.setattr(C, "scan_output", lambda *a: {"failures": []})

    with pytest.raises(SystemExit, match="fresh"):
        C.stage_evidence(tmp_path, "panel")


def test_resume_preflight_refuses_a_wrong_wheel(tmp_path):
    model = C.agent("parent", 1)
    deal = D.stage_lists("smoke")[model][0]
    doc = {
        "arm": C.ARM,
        "chunk_games": 1,
        "deals": {"lists": {model: [deal]}},
        "host_key": "linux",
        "models": {model: C.MODEL_PINS[model][0]},
    }
    ckpt = tmp_path / "ckpt"
    ckpt.mkdir()
    record = {
        "thresholds": asdict(S.THRESHOLDS),
        "identity": {
            **C.with_digest(C.want_gameplay(1, C.ARM), C.approved_v2()),
            "engine": C.r29.PLATFORM_ENGINES["mac"],
        },
        "row": {"seed": deal},
    }
    _, tag = D.R.chunks(doc)[0]
    (ckpt / f"{model}_{C.ARM}{tag}.jsonl").write_text(json.dumps(record) + "\n")

    assert D.resume_failures(tmp_path, doc)


def test_fresh_price_does_not_admit_a_fast_tail_as_the_full_smoke():
    # Only a fast last game was timed in the resumed smoke. The other eleven games
    # are present, but the calculation has no live end-to-end value for them.
    games = {
        f"{k}:{d}": {"e2e": "25" if i == 11 else None, "archived": "100", "ckpt": "25" if i == 11 else "150"}
        for i, (k, d) in enumerate(C.SMOKE_KEYS)
    }
    have = {
        "smoke_mac": ("a", {"outcome": {"games": {"parent": games}}}),
        "pilot": ("b", {"host": "mac", "outcome": {"mean_candidate_worker_s": "125"}}),
    }

    try:
        price = D.fresh_price(have, 12)
    except SystemExit:
        return
    assert price["status"] != "launch"
