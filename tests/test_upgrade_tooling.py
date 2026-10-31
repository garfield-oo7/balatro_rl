"""Tooling for the move to jackdaw 42404f6 (advisor plan notes/decisions/advisor/jackdaw_upgrade_plan.md, decision C):
reevaluate.py skips rows whose model was never produced, compares with the previous simulator version instead of
e66de78, and every script that compares live play with recorded play reads the installed version's data folder."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import reevaluate as rv  # noqa: E402


def test_rows_without_a_model_file_are_set_aside_and_random_is_kept(tmp_path):
    (tmp_path / "runs" / "a").mkdir(parents=True)
    (tmp_path / "runs" / "a" / "final.zip").write_bytes(b"")
    rows = [("random", None, "n/a", {}), ("a", "runs/a/final.zip", "greedy", {}), ("b", "runs/b/final.zip", "greedy", {})]
    kept, skipped = rv.split_missing(rows, tmp_path)
    assert [r[0] for r in kept] == ["random", "a"]
    assert [r[0] for r in skipped] == ["b"]


def test_versions_are_ordered_and_the_installed_one_compares_with_its_predecessors():
    assert rv.VERSIONS[:3] == ["e66de78", "ca0c061", "42404f6"]
    assert rv.previous_versions("42404f6") == ["ca0c061", "e66de78"]
    assert rv.previous_versions("ca0c061") == ["e66de78"]


def _write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def test_previous_rows_prefer_the_nearest_older_version(tmp_path):
    _write(tmp_path / "data" / "eval_summary.csv", [{"agent": "x", "mode": "greedy", "mean_blinds": "1.0"},
                                                    {"agent": "y", "mode": "greedy", "mean_blinds": "2.0"}])
    _write(tmp_path / "data" / "jackdaw_ca0c061" / "eval_summary.csv", [{"agent": "x", "mode": "greedy", "mean_blinds": "1.5"}])
    prev = rv.previous_rows("42404f6", tmp_path)
    assert prev[("x", "greedy")] == ("ca0c061", "1.5")
    assert prev[("y", "greedy")] == ("e66de78", "2.0")       # no ca0c061 row: fall back to e66de78
    assert ("z", "greedy") not in prev


def test_data_dir_is_the_installed_versions_folder():
    assert rv.data_dir() == ROOT / "data" / f"jackdaw_{rv.jackdaw_commit()}"
    assert rv.data_dir("ca0c061") == ROOT / "data" / "jackdaw_ca0c061"


def test_scripts_that_compare_live_play_with_recorded_play_read_the_installed_version():
    """The arm-A harness checks and recorded-row readers must not compare a 42404f6 game with a ca0c061 record."""
    for name in ("scripted_shop.py", "lookahead_shop_panel.py", "board_matched.py", "shop_sample_size.py"):
        src = (ROOT / "scripts" / name).read_text()
        assert '"jackdaw_ca0c061"' not in src and "'jackdaw_ca0c061'" not in src, name
    fa = (ROOT / "scripts" / "failure_analysis.py").read_text()
    assert fa.count("jackdaw_ca0c061") == 1                     # only STEP0: the lookahead's games exist on ca0c061 alone


def test_results_page_renders_one_upgrade_table_per_version_pair(tmp_path, monkeypatch):
    """The upgrade card becomes a list of version pairs; the cards with entry 27/31/32 pairings keep ca0c061's rows."""
    import build_results_page as page
    assert page.RECORD == "ca0c061"
    assert ("e66de78", "ca0c061") in page.UPGRADES and ("ca0c061", "42404f6") in page.UPGRADES
    for old, new in page.UPGRADES:
        assert f"__UPGRADE_ROWS_{old}_{new}__" in page.TEMPLATE
    row = {"n_seeds": "300", "blinds_ci95": "0.40", "max_blinds": "24"}
    _write(tmp_path / "eval_summary.csv", [{"agent": "run07_s1", "mode": "greedy", "mean_blinds": "7.00", **row}])
    _write(tmp_path / "jackdaw_ca0c061" / "eval_summary.csv", [{"agent": "run07_s1", "mode": "greedy", "mean_blinds": "7.87", **row}])
    monkeypatch.setattr(page, "DATA", tmp_path)
    assert "not re-evaluated yet" in page.upgrade_table("ca0c061", "42404f6")
    _write(tmp_path / "jackdaw_42404f6" / "eval_summary.csv", [{"agent": "run07_s1", "mode": "greedy", "mean_blinds": "7.80", **row}])
    html = page.upgrade_table("ca0c061", "42404f6")
    assert "7.87" in html and "7.80" in html and "-0.07" in html
    assert "7.00" in page.upgrade_table("e66de78", "ca0c061")
