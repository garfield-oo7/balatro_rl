"""scripts/panel_compare.py (shop05 acceptance): a fresh arm A job equals its own recording; one changed field in any
compared file, a missing deal, a duplicate deal, or a changed identity is reported. Seeds 796981-796982, shop02_s1."""
from __future__ import annotations

import copy
import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")
MODEL = ROOT / "runs" / "shop02_s1" / "final.zip"
pytestmark = pytest.mark.skipif(not MODEL.exists(), reason="runs/shop02_s1/final.zip not in this checkout")

SEEDS = range(796981, 796983)


@pytest.fixture(scope="module")
def recorded(tmp_path_factory):
    from dataclasses import asdict

    import panel_compare as pc  # noqa: F401
    import rust_scripted_shop as rss
    import rust_shop_panel as panel
    th = asdict(rss.THRESHOLDS)
    job = panel.run_job(("shop02_s1", "A", len(SEEDS), SEEDS.start, th))
    out = tmp_path_factory.mktemp("rec")
    panel.record([job], th, "test", out=out)
    return job, out / "shop_baseline" / "shop02_s1+ownshop"


def test_identical_to_its_own_recording(recorded):
    import panel_compare as pc
    job, folder = recorded
    assert pc.compare_job(job, folder, SEEDS) == []


def _rewrite(folder: Path, name: str, row: int, col: str, value: str) -> None:
    rows = list(csv.DictReader(open(folder / name)))
    rows[row][col] = value
    with open(folder / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


@pytest.mark.parametrize("name,col", [("runs.csv", "blinds"), ("events.csv", "key"), ("visits.csv", "rerolls"),
                                      ("runs.csv", "dollars_at_shops")])
def test_one_changed_field_is_reported(recorded, tmp_path, name, col):
    import shutil

    import panel_compare as pc
    job, folder = recorded
    f2 = tmp_path / "b"
    shutil.copytree(folder, f2)
    _rewrite(f2, name, 0, col, "999")
    bad = pc.compare_job(job, f2, SEEDS)
    assert bad and col in bad[0], bad


def test_timing_fields_are_not_compared(recorded, tmp_path):
    import shutil

    import panel_compare as pc
    job, folder = recorded
    f2 = tmp_path / "b"
    shutil.copytree(folder, f2)
    _rewrite(f2, "visits.csv", 0, "decision_seconds", "123.0")
    assert pc.compare_job(job, f2, SEEDS) == []


def test_missing_duplicate_deal_and_identity(recorded):
    import panel_compare as pc
    job, folder = recorded
    j = copy.deepcopy(job)
    j["rows"] = j["rows"][:1]
    assert any("missing" in b for b in pc.compare_job(j, folder, SEEDS))
    j = copy.deepcopy(job)
    j["rows"].append(j["rows"][0])
    assert any("duplicate" in b for b in pc.compare_job(j, folder, SEEDS))
    j = copy.deepcopy(job)
    j["identity"]["model_sha256"] = "x"
    assert any("model_sha256" in b for b in pc.compare_job(j, folder, SEEDS))


def test_stray_event_or_visit_rows_outside_the_range_are_reported(recorded):
    import panel_compare as pc
    job, folder = recorded
    j = copy.deepcopy(job)
    j["events"].append({**j["events"][0], "seed": 999999})
    assert any("outside the range" in b for b in pc.compare_job(j, folder, SEEDS))
    j = copy.deepcopy(job)
    extra = copy.deepcopy(j["rows"][0])
    extra["seed"] = 999999
    j["rows"].append(extra)
    assert any("outside the range" in b or "extra" in b for b in pc.compare_job(j, folder, SEEDS))


def test_recording_without_the_offer_log_removes_a_stale_offers_file(recorded, tmp_path):
    from dataclasses import asdict

    import rust_scripted_shop as rss
    import rust_shop_panel as panel
    job, _ = recorded
    th = asdict(rss.THRESHOLDS)
    with_log = {**copy.deepcopy(job), "offer_log": True, "offers": []}
    panel.record([with_log], th, "test", out=tmp_path)
    f = tmp_path / "shop_baseline" / "shop02_s1+ownshop" / "offers.csv"
    assert f.exists() and f.read_text().startswith("seed,step,visit")      # header-only when nothing was logged
    panel.record([{**copy.deepcopy(job), "offer_log": False}], th, "test", out=tmp_path, overwrite=True)   # shop06: explicit
    assert not f.exists()


def test_record_pass_resumes_every_game_with_its_offers_and_plays_nothing(tmp_path, monkeypatch):
    """Step 1's two passes (pre-registration): pass 1 plays into a fresh --out with the offer log; pass 2 reuses that
    --out with --record. Pass 2 must take every game from the checkpoint lines (offers included) and play none."""
    from dataclasses import asdict

    import rust_scripted_shop as rss
    import rust_shop_panel as panel
    th = asdict(rss.THRESHOLDS)
    job = ("shop02_s1", "AM", len(SEEDS), SEEDS.start, th)
    first = panel.run_job(job, ckpt=str(tmp_path), offer_log=True)

    def boom(*a, **k):
        raise AssertionError("pass 2 played a game")
    monkeypatch.setattr(rss, "play_seed", boom)
    second = panel.run_job(job, ckpt=str(tmp_path), offer_log=True)
    import json
    for k in ("rows", "events", "hand_events", "offers", "identity"):   # via JSON: NaN fields (best_vpd) != themselves
        assert json.dumps(second[k], sort_keys=True) == json.dumps(first[k], sort_keys=True), k
    assert second["offers"] and second["offer_log"]
