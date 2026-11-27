"""Round 34 driver (scripts/round34_run.py; round34/prereg.md v4 sections 10 and 13 item 3): the prereg 10 arithmetic on
the prereg's own worked examples, admission, resume refusals, certification and receipt bindings. No game is played."""
from __future__ import annotations

import sys
from fractions import Fraction as F
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round34_run as D  # noqa: E402

REF = D.REF_WORKER_S


# ------------------------------------------------------------------------------------------------ prereg 10
@pytest.mark.parametrize("w,hours", [(12, "23.71"), (11, "25.86"), (10, "28.45")])
def test_price_at_the_archive_rate_is_the_prereg_table(w, hours):
    assert f"{float(D.fresh_price_h(REF, REF, w)):.2f}" == hours


@pytest.mark.parametrize("w,status,fit", [(12, "launch", 11), (11, "launch", 11), (10, "wait", 11)])
def test_price_route_launches_within_27_hours_and_waits_otherwise(w, status, fit):
    got = D.price_route(REF, REF, w)
    assert (got["status"], got["fit_workers"]) == (status, fit)


def test_price_route_closes_when_even_15_workers_miss_the_margin():
    c = F(27 * 3600 * 15) / (F("1.10") * 4500) - REF + 1      # just over 27 h at W=15
    assert D.price_route(c, REF, 15)["status"] == "close"
    assert D.price_route(c - 2, REF, 15)["status"] == "launch"


@pytest.mark.parametrize("w,pct", [(12, "27.8"), (11, "8.8"), (15, "84.7")])
def test_candidate_cost_limits_are_the_prereg_figures(w, pct):
    assert f"{100 * float(D.candidate_limit(REF, w)):.1f}" == pct


@pytest.mark.parametrize("w,available,limit", [(12, "8.5", "0.47"), (11, "8.5", "0.51"), (12, "9.6", "0.54")])
def test_per_worker_limits_are_the_prereg_figures(w, available, limit):
    assert f"{float(D.worker_limit_gb(w, F(available))):.2f}" == limit


@pytest.mark.parametrize("machine,available,m,covered,want", [
    (9, "8.5", "0.46", True, 12), (9, "8.5", "0.47", True, 11),     # 0.47 > 7/15: W=12 no longer fits
    (9, "8.5", "0.50", True, 11), (9, "8.5", "0.51", True, 10),
    (9, "8.5", "0.46", False, 9),                                     # incomplete RSS coverage: machine.py's count
    (15, "8.5", "0.46", True, 15),                                    # machine.py already beats 12
    (11, "4.0", "0.46", True, 11)])                                   # the rule never lowers machine.py's count
def test_mac_worker_rule(machine, available, m, covered, want):
    assert D.mac_workers(machine, F(available), F(m), covered) == want


def test_mac_worker_rule_uses_the_unrounded_m():
    assert D.mac_workers(9, F("8.5"), F(7, 15), True) == 12
    assert D.mac_workers(9, F("8.5"), F(7, 15) + F(1, 10**9), True) == 11


def test_linux_smoke_factor():
    assert D.linux_smoke_factor(8) == (F(12) / F("103.449")) / (F(8) / F("258.6"))
    assert f"{float(D.linux_smoke_factor(8)):.4f}" == "3.7497"


def test_linux_pilot_factor_uses_the_mac_smoke_rate_once_it_passed():
    assert D.linux_pilot_factor(8, F(250), None) == (F(12) / F("103.449")) / (F(8) / 250)
    assert D.linux_pilot_factor(8, F(250), (10, F(100))) == F(10, 100) / F(8, 250)


def test_shared_balance_charges_mac_at_face_value_and_linux_by_its_launch_factor():
    charges = [D.Charge("linux", F(1500), F(3)), D.Charge("mac", F("600.5"), None)]
    assert D.time_balance(charges) == 14400 - 500 - F("600.5")


def test_shared_caps_reserve_900_mac_seconds_until_a_mac_smoke_passes():
    assert D.shared_time_cap("linux", F(14400), F(3), False, False) == (14400 - 900) * 3
    assert D.shared_time_cap("linux", F(13000), F("2.5"), True, False) == 32500
    assert D.shared_time_cap("linux", F("100.9"), F(1), True, False) == 100            # floored
    assert D.shared_time_cap("mac", F("14000.7"), None, False, False) == 14000
    assert D.shared_time_cap("mac", F(5000), None, False, True) == 900                 # the later Mac smoke
    assert D.shared_time_cap("mac", F("640.2"), None, False, True) == 640


def test_shared_disk_balance():
    assert D.disk_available([8_000_000, 290_000_000]) == 202_000_000


def test_price_inputs():
    assert D.parent_rate(F(1200), F(1100)) == F("103.449") * 1200 / 1100
    assert D.transferred_c(F(250), F(1300), F(3100)) == F(250) * 1300 / 3100


def test_dec_is_exact_and_json_stable():
    assert [D.dec(F(x)) for x in ("14400", "1234.5", "-0.125")] == ["14400", "1234.5", "-0.125"]
    assert F(D.dec(F("23.7070625"))) == F("23.7070625")


# ------------------------------------------------------------------------------------------------ the stage table
import hashlib  # noqa: E402
import json  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402

import round33_run as R  # noqa: E402
import round33_watchdog as W  # noqa: E402
import round34_check as c34  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402

WATCHDOG = ROOT / "scripts" / "round33_watchdog.py"
on_linux = pytest.mark.skipif(sys.platform != "linux" or R.host_id() != R.HOST_PINS["linux"],
                              reason="launches as the pinned Linux host (its wheel, /proc, fork)")
needs_models = pytest.mark.skipif(any(c34.model_failures(a) for a in c34.MODEL_PINS),
                                  reason="needs the six final.zip and manifest.json files in runs/")


def test_stage_table_is_the_worker_admission_s():
    for stage, st in D.STAGES.items():
        assert st.lists == rss.ROUND34_STAGES[stage]["lists"]
    assert D.STAGES["smoke"].chunk_games == 1
    assert sum(len(v) for v in D.stage_lists("smoke").values()) == 24
    assert sum(len(v) for v in D.stage_lists("fresh").values()) == 9000


@pytest.mark.parametrize("stage,w", [("smoke", 15), ("pilot", 15), ("fresh", 15), ("panel", 15)])
def test_every_stage_has_a_chunk_for_each_of_15_workers(stage, w):
    doc = {"arm": D.ARM, "chunk_games": D.STAGES[stage].chunk_games, "deals": {"lists": D.stage_lists(stage)}}
    assert len(R.chunks(doc)) >= w


# ------------------------------------------------------------------------------------------------ receipts
def game_table(e2e=100.0, archived=100.0, bytes_=300_000) -> dict:
    return {f"{k}:{d}": {"e2e": None if e2e is None else str(e2e), "ckpt": "90.0", "archived": str(archived),
                         "bytes": bytes_} for k, d in c34.SMOKE_KEYS}


def receipt_doc(key: str, status: str = "PASS", passed: bool = True, active: str = "600", factor: str | None = None,
                workers: int = 12, peak: int = 9_000_000, **outcome) -> dict:
    stage, host = ("smoke", key.split("_")[1]) if key.startswith("smoke") else (key, outcome.pop("host", "mac"))
    base = {"smoke": {"games": {"parent": game_table(), "candidate": game_table()},
                      "bytes_per_game": {"all": "330000", "parent": "320000", "candidate": "340000"},
                      "rss": {"m_gb": "0.40", "covered": True}, "cross_host": None},
            "pilot": {"mean_candidate_worker_s": "103.449", "bytes_per_game": {"all": "330000"}},
            "fresh": {"bytes_per_game": {"all": "330000", "candidate": "330000"}}, "panel": {}}[stage]
    return {"schema": D.RECEIPT_SCHEMA, "stage": stage, "host": host, "key": key, "out": key,
            "manifest_sha256": "a" * 64, "lists": {n: rss.ROUND34_LIST_SHA256[n] for n in D.STAGES[stage].lists},
            "certified": {"done_sha256": "b" * 64, "ckpt_set_sha256": "c" * 64, "results_sha256": "d" * 64,
                          "ledger_sha256": "e" * 64},
            "watchdog": {"active": active, "peak_bytes": peak, "factor": factor,
                         "mac_equivalent": active if factor is None else D.dec(F(active) / F(factor))},
            "workers": workers, "status": status, "pass": passed, "outcome": {**base, **outcome}}


def as_committed(monkeypatch) -> None:
    """The scratch receipts and launch ledger read as committed and published (the git tests use real scratch
    repositories: test_round34_fix2.py)."""
    monkeypatch.setattr(D, "committed", lambda p, ref="HEAD": Path(p).read_bytes() if Path(p).exists() else None)
    monkeypatch.setattr(D, "fetch", lambda: None)


@pytest.fixture
def receipts(tmp_path, monkeypatch):
    """RECEIPT_DIR in tmp_path; returns a writer that commits (here: writes) a receipt and gives its sha256."""
    d = tmp_path / "receipts"
    d.mkdir()
    monkeypatch.setattr(D, "RECEIPT_DIR", d)
    monkeypatch.setattr(D, "LEDGER", tmp_path / "launches.tsv")      # never the committed ledger
    as_committed(monkeypatch)

    def write(key: str, **kw) -> str:
        raw = (json.dumps(receipt_doc(key, **kw), indent=1) + "\n").encode()
        (d / f"{key}.json").write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()
    return write


def inputs(machine_workers=8, available="8.5", requested=None) -> dict:
    return {"machine": "test", "machine_workers": machine_workers, "available_gb": available, "swap_used_gb": "0",
            "requested": requested}


def derive(stage, host, receipts_=None, fresh_sha=None, **kw):
    return D.derive(stage, host, inputs(**kw), fresh_sha, D.present_receipts())


def test_a_linux_smoke_first_reserves_the_mac_smoke_and_converts(receipts):
    got = derive("smoke", "linux")
    f = D.linux_smoke_factor(8)
    assert got["caps"]["time_seconds"] == int((14400 - 900) * f) and got["balance"]["reserve_s"] == 900
    assert got["caps"]["disk_bytes"] == 500_000_000 and got["receipts"] == {}


def test_a_mac_smoke_first_takes_the_whole_balance_at_the_reference_m(receipts):
    got = derive("smoke", "mac", machine_workers=9, available="8.5")
    assert got["caps"]["time_seconds"] == 14400 and got["workers"] == 12        # 1.5 + 12 x 1.25 x 0.37 = 7.05 <= 8.5
    assert got["workers_rule"]["m_gb"] == "0.37"


def test_the_pilot_needs_its_hosts_smoke_and_binds_every_shared_receipt(receipts):
    with pytest.raises(SystemExit, match="needs that host's passed smoke"):
        derive("pilot", "mac")
    a = receipts("smoke_linux", active="3000", factor="3")
    b = receipts("smoke_mac", active="500", cross_host={"pass": True})
    got = derive("pilot", "mac", machine_workers=9, available="7.4")
    assert got["receipts"] == {"smoke_linux": a, "smoke_mac": b}
    assert got["caps"]["time_seconds"] == 14400 - 1000 - 500
    assert got["caps"]["disk_bytes"] == 500_000_000 - 2 * 9_000_000
    assert got["workers"] == 11                    # m = 0.40 from the Mac smoke: 1.5 + 12 x 0.5 = 7.5 > 7.4 >= 7.0


def test_a_failed_or_tampered_receipt_stops_the_next_stage(receipts):
    receipts("smoke_mac", status="FAIL", passed=False)
    with pytest.raises(SystemExit, match="did not pass"):
        derive("pilot", "mac")
    (D.RECEIPT_DIR / "smoke_mac.json").write_text('{"schema": "round34-receipt-v1"}')
    with pytest.raises(SystemExit, match="needs exactly"):
        derive("pilot", "mac")
    (D.RECEIPT_DIR / "smoke_mac.json").unlink()
    (D.RECEIPT_DIR / "stray.json").write_text("{}")
    with pytest.raises(SystemExit, match="no receipt"):
        D.present_receipts()


def test_a_stage_with_its_own_receipt_never_launches_again(receipts):
    receipts("smoke_mac")
    with pytest.raises(SystemExit, match="certified already"):
        derive("smoke", "mac")


def test_a_linux_smoke_runs_before_the_pilot_only(receipts):
    receipts("smoke_mac")
    receipts("pilot", host="mac")
    with pytest.raises(SystemExit, match="before the pilot"):
        derive("smoke", "linux")


def test_the_later_mac_smoke_takes_at_most_900_s_and_waits_below_8_workers(receipts):
    receipts("smoke_linux", active="3000", factor="3")
    receipts("pilot", host="linux", active="30000", factor="3")
    got = derive("smoke", "mac", machine_workers=9)
    assert got["caps"]["time_seconds"] == 900 and got["balance"]["later_mac_smoke"]
    with pytest.raises(SystemExit, match="W >= 8"):
        derive("smoke", "mac", machine_workers=7, available="4")


def test_the_linux_pilot_factor_uses_the_linux_smoke_candidates(receipts):
    receipts("smoke_linux", active="3000", factor="3", **{"games": {"parent": game_table(), "candidate":
                                                                    game_table(e2e=250.0)}})
    got = derive("pilot", "linux")
    f = D.linux_pilot_factor(8, F(250), None)
    assert got["balance"]["factor"] == D.dec(f)
    assert got["caps"]["time_seconds"] == int((14400 - 1000 - 900) * f)


def test_an_exhausted_balance_or_an_oversized_projection_is_unresolved(receipts):
    receipts("smoke_mac", active="14400")
    with pytest.raises(SystemExit, match="exhausted"):
        derive("pilot", "mac")
    (D.RECEIPT_DIR / "smoke_mac.json").unlink()
    receipts("smoke_mac", **{"bytes_per_game": {"all": "600000", "parent": "1", "candidate": "1"}})
    with pytest.raises(SystemExit, match="projects"):
        derive("pilot", "mac")                                     # 900 x 600,000 > 491,000,000


def fresh_ready(receipts, pilot_host="mac", cross=True, **pilot):
    receipts("smoke_mac", **({"cross_host": {"pass": True}} if cross else {}))
    if pilot_host == "linux":
        receipts("smoke_linux", active="3000", factor="3")
    return receipts("pilot", host=pilot_host, **pilot)


def test_fresh_launches_at_the_price_rule(receipts):
    fresh_ready(receipts)
    got = derive("fresh", "mac", machine_workers=12)
    assert got["price"]["status"] == "launch" and got["price"]["P_h"] == "23.7070625"
    assert got["caps"] == {"time_seconds": 108_000, "disk_bytes": 4_000_000_000}
    with pytest.raises(SystemExit, match="Mac window with W >= 11"):
        derive("fresh", "mac", machine_workers=10, available="4")


def test_fresh_price_inputs_are_the_smoke_ratio_and_the_pilot_mean(receipts):
    receipts("smoke_mac", **{"games": {"parent": game_table(e2e=120.0, archived=100.0), "candidate": game_table()}})
    receipts("pilot", **{"mean_candidate_worker_s": "110"})
    got = D.fresh_price(D.present_receipts(), 12)
    assert F(got["p"]) == F("103.449") * F("1.2") and F(got["c"]) == 110


def test_after_two_smokes_the_pilot_and_fresh_need_the_cross_host_comparison(receipts):
    receipts("smoke_linux", active="3000", factor="3")
    receipts("smoke_mac")                                         # its receipt recorded no comparison
    with pytest.raises(SystemExit, match="agree across hosts"):
        derive("pilot", "mac", machine_workers=9)
    (D.RECEIPT_DIR / "smoke_mac.json").unlink()
    receipts("smoke_mac", cross_host={"pass": True})
    assert derive("pilot", "mac", machine_workers=9)["receipts"].keys() == {"smoke_linux", "smoke_mac"}


def test_a_dotfile_in_the_receipts_folder_is_ignored(receipts):
    (D.RECEIPT_DIR / ".DS_Store").write_bytes(b"x")
    assert D.present_receipts() == {}


def test_fresh_after_a_linux_pilot_needs_the_cross_host_comparison_and_transfers_c(receipts):
    fresh_ready(receipts, pilot_host="linux", cross=False, active="30000", factor="3")
    with pytest.raises(SystemExit, match="agree across hosts"):
        derive("fresh", "mac", machine_workers=12)
    (D.RECEIPT_DIR / "smoke_mac.json").unlink()
    receipts("smoke_mac", cross_host={"pass": True}, games={"parent": game_table(), "candidate": game_table(e2e=100.0)})
    (D.RECEIPT_DIR / "smoke_linux.json").unlink()
    receipts("smoke_linux", active="3000", factor="3", games={"parent": game_table(),
                                                             "candidate": game_table(e2e=250.0)})
    got = derive("fresh", "mac", machine_workers=12)
    assert F(got["price"]["c"]) == F("103.449") * 100 / 250


def test_fresh_closes_when_even_15_workers_miss_27_hours(receipts):
    fresh_ready(receipts, **{"mean_candidate_worker_s": "300"})
    with pytest.raises(SystemExit, match="closes unresolved"):
        derive("fresh", "mac", machine_workers=12)


def test_fresh_disk_projection(receipts):
    fresh_ready(receipts, **{"bytes_per_game": {"all": "600000"}})
    with pytest.raises(SystemExit, match="projects"):
        derive("fresh", "mac", machine_workers=12)                # 4,500 x (600,000 + 320,000) > 4e9


def test_the_panel_needs_the_logged_fresh_helps_receipt(receipts):
    fresh_ready(receipts)
    sha = receipts("fresh", status="HELPS")
    with pytest.raises(SystemExit, match="logged sha256"):
        derive("panel", "mac", fresh_sha="0" * 64, machine_workers=12)
    got = derive("panel", "mac", fresh_sha=sha, machine_workers=12)
    assert got["caps"] == {"time_seconds": 14_400, "disk_bytes": 500_000_000} and got["receipts"]["fresh"] == sha
    (D.RECEIPT_DIR / "fresh.json").unlink()
    sha = receipts("fresh", status="UNRESOLVED", passed=False)
    with pytest.raises(SystemExit, match="opens on HELPS"):
        derive("panel", "mac", fresh_sha=sha, machine_workers=12)
    with pytest.raises(SystemExit, match="only the panel"):
        derive("smoke", "linux", fresh_sha=sha)


# ------------------------------------------------------------------------------------------------ manifest and admission
@pytest.fixture
def clean(monkeypatch, receipts):
    """A clean tree (the dev tree is dirty while editing), a committed launch ledger, and receipts in tmp_path."""
    monkeypatch.setattr(R, "tree_clean", lambda *a, **k: True)
    return receipts


@needs_models
@on_linux
def test_a_linux_smoke_manifest_pins_and_readmits(clean, tmp_path):
    doc = D.build_manifest("smoke", inputs(machine_workers=2))
    sha = D.write_manifest(tmp_path / "out", doc)
    assert D.admit(tmp_path / "out", sha) == doc
    assert doc["admission"] == {"stage": "smoke", "lists": [
        {"name": n, "sha256": rss.ROUND34_LIST_SHA256[n]} for n in ("smoke_parent", "smoke_candidate")]}
    assert set(doc["models"]) == set(c34.MODEL_PINS) and doc["engine"]["wheel"].endswith("x86_64.whl")
    with pytest.raises(SystemExit, match="logged"):
        D.admit(tmp_path / "out", "0" * 64)


@needs_models
@pytest.mark.parametrize("field,value,match", [
    ("models", {}, "model"), ("training_manifests", {}, "training-manifest"), ("agents", [], "deals or agents"),
    ("workers", 3, "the worker rule"), ("caps", {"time_seconds": 99999, "disk_bytes": 1},
                                                            "not the ones the committed receipts"),
    ("admission", {"stage": "smoke", "lists": []}, "worker admission"), ("chunk_games", 25, "chunk"),
    ("engine", {"wheel": "x"}, "wheel"), ("arm", "LH2RR78AOa4", "plays")])
@on_linux
def test_admission_refuses_a_changed_manifest(clean, field, value, match):
    doc = D.build_manifest("smoke", inputs(machine_workers=2))
    with pytest.raises(SystemExit, match=match):
        D.check_manifest({**doc, field: value})


@needs_models
@on_linux
def test_admission_refuses_receipts_that_changed_since_the_manifest(clean):
    clean("smoke_mac", active="500")
    doc = D.build_manifest("smoke", inputs(machine_workers=2))
    D.check_manifest(doc)
    clean("smoke_mac", active="501")
    with pytest.raises(SystemExit, match="receipts give now"):
        D.check_manifest(doc)


@needs_models
@on_linux
def test_admission_refuses_a_missing_training_manifest(clean, monkeypatch):
    monkeypatch.setattr(c34, "model_failures", lambda a: [f"{a}: manifest.json missing"] if a.startswith("shop13c_s2")
                        else [])
    doc = D.build_manifest("smoke", inputs(machine_workers=2))
    with pytest.raises(SystemExit, match="manifest.json missing"):
        D.check_manifest(doc)


@needs_models
@on_linux
def test_one_launch_per_stage_key(clean, tmp_path):
    doc = D.build_manifest("smoke", inputs(machine_workers=2))
    D.write_manifest(tmp_path / "a", doc)
    with pytest.raises(SystemExit, match="launched already"):
        D.write_manifest(tmp_path / "b", D.build_manifest("smoke", inputs(machine_workers=1)))


def test_run_refuses_an_unwatched_start(tmp_path, monkeypatch):
    monkeypatch.delenv(W.ENV, raising=False)
    with pytest.raises(SystemExit, match="only under round33_watchdog"):
        D.run(tmp_path / "out", "0" * 64)


# ------------------------------------------------------------------------------------------------ resume refusals
def smoke_doc() -> dict:
    return {"arm": D.ARM, "chunk_games": 1, "deals": {"lists": D.stage_lists("smoke")}, "host_key": "linux",
            "models": {a: v[0] for a, v in c34.MODEL_PINS.items()}}


UNIT1 = ROOT / "notes/decisions/rust_port/round34/results/build_unit1_parent_replays_linux/ckpt.tar.gz"


def unit1_lines() -> dict[tuple[str, int], str]:
    """Unit 1's 12 real Linux parent replays as checkpoint lines, by (agent, deal)."""
    import tarfile
    out = {}
    with tarfile.open(UNIT1) as t:
        for m in t.getmembers():
            if m.isfile() and m.name.endswith(".jsonl"):
                line = t.extractfile(m).read().decode()
                g = json.loads(line)
                out[(m.name.split("/")[-1].split("_LHF")[0], int(g["row"]["seed"]))] = line
    return out


def write_real_chunks(out: Path, doc: dict, n: int = 3) -> list[Path]:
    lines, files = unit1_lines(), []
    for job, tag in R.chunks(doc)[:n]:
        f = out / "ckpt" / f"{job[0]}_{job[1]}{tag}.jsonl"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(lines[(job[0], job[3][0])])
        files.append(f)
    return files


def ckpt_line(doc: dict, agent: str, deal: int, **kw) -> str:
    from dataclasses import asdict
    g = {"thresholds": asdict(rss.THRESHOLDS), "identity": {"model_sha256": doc["models"][agent]}, "row": {"seed": deal}}
    return json.dumps({**g, **kw}) + "\n"


def write_chunks(out: Path, doc: dict, n: int = 3) -> list[Path]:
    files = []
    for job, tag in R.chunks(doc)[:n]:
        f = out / "ckpt" / f"{job[0]}_{job[1]}{tag}.jsonl"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(ckpt_line(doc, job[0], job[3][0]))
        files.append(f)
    return files


@needs_models
@on_linux
def test_a_clean_partial_output_resumes(tmp_path):
    doc = smoke_doc()
    write_real_chunks(tmp_path, doc)
    assert D.resume_failures(tmp_path, doc) == []
    assert D.resume_failures(tmp_path / "none", doc) == []


@pytest.mark.parametrize("damage,match", [
    (lambda f, doc: f.write_text(f.read_text()[:-5]), "torn last line"),
    (lambda f, doc: f.write_text(f.read_text() + "{\n"), "torn or unreadable"),
    (lambda f, doc: f.write_text(f.read_text() * 2), "duplicate"),
    (lambda f, doc: f.with_name("stray.jsonl").write_text(""), "extra, not a checkpoint"),
    (lambda f, doc: f.write_text(f.read_text() + ckpt_line(doc, "shop13c_s1+ov2", 980426)), "extra or mismatched"),
    (lambda f, doc: f.write_text(ckpt_line(doc, "shop13c_s1+ov2", 980631)), "extra or mismatched"),
    (lambda f, doc: f.write_text(ckpt_line({"models": {"shop13c_s1+ov2": "0" * 64}}, "shop13c_s1+ov2", 980562)),
     "mismatched thresholds or model")])
def test_resume_refuses_a_damaged_checkpoint(tmp_path, damage, match):
    doc = smoke_doc()
    f = write_chunks(tmp_path, doc)[0]
    assert f.name == "shop13c_s1+ov2_LHF2RR78AOa4_part0of4.jsonl"
    damage(f, doc)
    assert any(match in m for m in D.resume_failures(tmp_path, doc))


# ------------------------------------------------------------------------------------------------ a watched stage
FAKE_RUN = r"""
import json, sys
from dataclasses import asdict
from pathlib import Path
sys.path.insert(0, SCRIPTS)
import round33_run as R, round34_run as D, rust_scripted_shop as rss
D.RECEIPT_DIR = Path(RECEIPTS)
D.LEDGER = Path(RECEIPTS).parent / 'launches.tsv'
D.committed = lambda p, ref='HEAD': Path(p).read_bytes() if Path(p).exists() else None   # the scratch files as committed
D.fetch = lambda: None
D.resume_failures = lambda out, doc: []                  # the fake lines are no real games (F6 has its own tests)
R.tree_clean = lambda *a, **k: True
import os
STOP = int(os.environ.get('FAKE_STOP', '0'))             # stop the first segment after this many timed chunks

def play(out, doc, timings=None, started=None, poll=None, context=None, check=None):  # the games, as checkpoint lines (no engine); a resumed chunk keeps its lines
    rows, th = {}, asdict(rss.THRESHOLDS)
    first = not any((out / 'timings').glob('*.jsonl')) if (out / 'timings').is_dir() else True
    for job, tag in R.chunks(doc):
        f = out / 'ckpt' / f'{job[0]}_{job[1]}{tag}.jsonl'
        f.parent.mkdir(exist_ok=True)
        have = len(f.read_text().splitlines()) if f.exists() else 0
        with open(f, 'a') as fh:
            for d in job[3][have:]:
                fh.write(json.dumps({'thresholds': th, 'identity': {'model_sha256': doc['models'][job[0]]},
                                     'row': {'seed': d}, 'seconds': 1.0}) + '\n')
        timings.append((job[0], tag, 1.25, len(job[3]) - have))
        poll()
        if STOP and first and sum(t[3] > 0 for t in timings) == STOP:
            os._exit(9)                                  # the watchdog's stop: no done.json, the timings kept
        rows.setdefault(job[0], []).extend({'seed': d} for d in job[3])
    return [{'agent': a, 'arm': doc['arm'], 'rows': r} for a, r in rows.items()], 2.0, 24

R.play = play
D.verify = lambda out, doc, data: []
D.main(['run', '--out', OUT, '--manifest-sha256', SHA])
"""


def watched(out: Path, sha: str, time_cap="600", disk_cap="100000000", code_after: str = "", stop: int = 0) -> int:
    import os
    child = (f"SCRIPTS, OUT, SHA, RECEIPTS = {str(ROOT / 'scripts')!r}, {str(out)!r}, {sha!r}, "
             f"{str(D.RECEIPT_DIR)!r}\n" + FAKE_RUN + code_after)
    return subprocess.run([sys.executable, str(WATCHDOG), "--out", str(out), "--time-cap", time_cap, "--disk-cap",
                           disk_cap, "--tick", "0.1", "--grace", "1", "--", sys.executable, "-c", child],
                          timeout=300, env={**os.environ, "FAKE_STOP": str(stop)}).returncode


@pytest.fixture
def finished(clean, tmp_path) -> tuple[Path, str]:
    """A Linux smoke OUT run to the end by the real driver under the real watchdog, the games faked."""
    out = tmp_path / "jobs" / "smoke_linux"
    doc = D.build_manifest("smoke", inputs(machine_workers=2))
    sha = D.write_manifest(out, doc)
    assert watched(out, sha, str(doc["caps"]["time_seconds"]), str(doc["caps"]["disk_bytes"])) == 0
    return out, sha


@needs_models
@on_linux
def test_a_watched_stage_certifies_by_its_producing_segment(finished):
    out, sha = finished
    got = D.certify(out)
    done = got["done"]
    assert (got["key"], got["manifest_sha256"], done["games"], done["played"]) == ("smoke_linux", sha, 24, 24)
    assert got["segments"] == [1] and F(got["active"]) > 0 and got["peak_bytes"] > 0
    assert len(done["timings"]) == 24 and (out / "rss" / "1.json").exists()
    rss_ = D.rss_over_segments(out, got["segments"])
    assert rss_["covered"] is (done["rss"]["covered"] is True)


@needs_models
@pytest.mark.parametrize("damage,match", [
    (lambda out: (out / "results.json").write_text("{}"), "results_sha256"),
    (lambda out: (out / "capped.json").write_text("{}"), "capped"),
    (lambda out: (out / "invalid.json").write_text("{}"), "unresolved"),
    (lambda out: next((out / "ckpt").glob("*.jsonl")).write_text(""), "checkpoints"),
    (lambda out: D.LEDGER.write_text(D.LEDGER.read_text().replace(out.name, "another")), "launch ledger")])
@on_linux
def test_a_changed_finished_stage_does_not_certify(finished, damage, match):
    out, _ = finished
    damage(out)
    with pytest.raises(SystemExit, match=match):
        D.certify(out)


@needs_models
@on_linux
def test_a_finished_stage_is_never_run_again(finished):
    out, sha = finished
    assert watched(out, sha) != 0                            # the watchdog refuses: the last exit row has code 0
    assert D.certify(out)["key"] == "smoke_linux"


@needs_models
@on_linux
def test_a_capped_stage_never_certifies_or_resumes(clean, tmp_path):
    out = tmp_path / "jobs" / "smoke_linux"
    sha = D.write_manifest(out, D.build_manifest("smoke", inputs(machine_workers=2)))
    assert watched(out, sha, code_after="import time; time.sleep(30)", time_cap="1") == W.CAPPED_EXIT
    assert (out / W.CAPPED).exists()
    with pytest.raises(SystemExit, match="capped"):
        D.certify(out)
    assert watched(out, sha) != 0


# ------------------------------------------------------------------------------------------------ measurement
def test_peak_rss_units_per_platform():
    assert D.peak_bytes(400_000, 450_000 * 1024, "darwin") == 450_000 * 1024        # ru_maxrss in bytes on macOS
    assert D.peak_bytes(400_000, 380_000, "linux") == 400_000 * 1024                  # KB on Linux
    assert F(D.dec(F(D.peak_bytes(0, 2**20, "darwin"), 2**30))) == F(1, 1024)


def test_pool_rss_reads_the_pool_workers_only():
    # 52 is the resource tracker and 53 the sampler's own ps, both children of the driver 4242 too
    ps = "  1     0  100\n 50  4242  300000\n 51  4242  410000\n 52  4242  12000\n 53  4242  2000\n 60    50  999999\n"
    assert D.pool_rss_kb(ps, {50, 51}) == [300000, 410000]


def test_swap_readings():
    assert D.swap_used_gb("darwin", "total = 2048.00M  used = 1536.00M  free = 512.00M  (encrypted)") == F("1.5")
    assert D.swap_used_gb("linux", "SwapTotal:  2097152 kB\nSwapFree:  1048576 kB\n") == 1


def test_a_failing_rss_reading_never_stops_the_run(monkeypatch):
    def broken(*a, **k):
        raise OSError("no ps")
    monkeypatch.setattr(D.subprocess, "run", broken)          # macOS reads ps
    monkeypatch.setattr(D, "proc_table", broken)              # Linux reads /proc
    got = D.RssSampler(interval=0.01).start([]).stop(joined=True)
    assert got["covered"] is False and got["errors"]


@on_linux
def test_a_sampler_covers_a_joined_pool_with_workers_seen_only():
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(1.0)"])
    s = D.RssSampler(interval=0.05).start([])
    time.sleep(0.2)
    assert s.stop(joined=True)["covered"] is False               # a child of the driver, but no pool worker
    s = D.RssSampler(interval=0.05).start([child.pid])
    time.sleep(0.2)
    assert s.stop(joined=True)["covered"] is False               # the worker is still alive at the stop
    s = D.RssSampler(interval=0.05).start([child.pid])
    child.wait()                                                 # the pool joined: its workers reaped
    got = s.stop(joined=True)
    assert got["covered"] is True and got["worker_samples"] >= 1 and got["ps_max_kb"] > 0 and got["alive_at_stop"] == 0
    s = D.RssSampler(interval=0.05).start([child.pid])
    time.sleep(0.1)
    assert s.stop(joined=False)["covered"] is False


def test_m_over_segments_is_the_largest_peak_and_covered_only_if_every_segment_is(tmp_path):
    (tmp_path / "rss").mkdir()
    (tmp_path / "rss" / "1.json").write_text(json.dumps({"peak_bytes": 400 * 2**20, "covered": True}))
    (tmp_path / "rss" / "3.json").write_text(json.dumps({"peak_bytes": 500 * 2**20, "covered": True}))
    got = D.rss_over_segments(tmp_path, [1, 3])
    assert (got["peak_bytes"], got["covered"]) == (500 * 2**20, True)
    got = D.rss_over_segments(tmp_path, [1, 2, 3])           # segment 2 was deferred before any pool: not a pool segment
    assert (got["peak_bytes"], got["covered"]) == (500 * 2**20, True)
    (tmp_path / "rss" / "2.json").write_text(json.dumps({"segment": 2, "pool": "started"}))
    got = D.rss_over_segments(tmp_path, [1, 2, 3])           # segment 2 was killed with its pool running
    assert (got["peak_bytes"], got["covered"]) == (500 * 2**20, False)


@on_linux
def test_a_stuck_sample_leaves_the_reading_uncovered(monkeypatch):
    s = D.RssSampler(interval=0.05)
    real, calls = D.proc_table, []

    def slow(*a, **k):                    # the first reading hangs for many intervals (a pipe held by a forked worker)
        calls.append(1)
        if len(calls) == 1:
            time.sleep(0.5)
        return real(*a, **k)
    monkeypatch.setattr(D, "proc_table", slow)
    monkeypatch.setattr(D.sys, "platform", "linux")
    s.start([])
    time.sleep(0.6)
    got = s.stop(joined=True)
    assert got["max_gap_s"] >= 0.4 and got["covered"] is False
