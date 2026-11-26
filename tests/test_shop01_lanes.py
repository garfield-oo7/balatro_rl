"""shop01 P6 (advisor/shop01_plan.md section B): scripts/shop01_lanes.sh runs the pipeline in order, skips finished
steps, and stops itself at a fired gate (G0 clone quality, G1 seed-1 own shop, G2 hand-play identity), computed by
scripts/shop01_gates.py. Dry runs (DRY=1) on a temporary runs folder print the next step."""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import raw_files as rf  # noqa: E402
REC = ROOT / "data/jackdaw_42404f6/shop_baseline"


def _next(runs: Path) -> str:
    env = {**os.environ, "RUNS_DIR": str(runs), "DRY": "1"}
    r = subprocess.run(["bash", str(ROOT / "scripts/shop01_lanes.sh")], capture_output=True, text=True, cwd=ROOT, env=env)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip().splitlines()[-1]


def _bc(runs: Path, name: str, hard: float = 0.6) -> None:
    (runs / name).mkdir(parents=True, exist_ok=True)
    (runs / name / "final.zip").write_text("")
    (runs / name / "bc_log.json").write_text(json.dumps({"final_heldout": {"hard": {"accuracy": hard, "n": 500}}}))


def _panel(runs: Path, k: int, own: float = 9.0, change_seed: int | None = None) -> None:
    """A fake scripted_shop results.json: arm C copies the recorded ft01_sK@1M + C rows, arm A has mean `own`."""
    rows_c = [{"seed": int(r["seed"]), "blinds": int(r["blinds"]), "steps": int(r["steps"]), "jokers_at_end": r["jokers_at_end"]}
              for r in csv.DictReader(rf.open_text(REC / f"ft01_s{k}@1M+shopC" / "runs.csv"))]
    if change_seed is not None:
        rows_c[change_seed - 100000]["steps"] += 1
    rows_a = [{"seed": r["seed"], "blinds": own} for r in rows_c]
    d = runs / f"shop01_s{k}_panel"
    d.mkdir(parents=True, exist_ok=True)
    (runs / f"shop01_s{k}_plain.done").write_text("")
    (runs / f"shop01_s{k}_panel.done").write_text("")
    (d / "results.json").write_text(json.dumps({"results": [{"agent": f"shop01_s{k}", "arm": "A", "rows": rows_a},
                                                            {"agent": f"shop01_s{k}", "arm": "C", "rows": rows_c}]}))


def test_the_pipeline_runs_in_order_and_resumes(tmp_path):
    runs = tmp_path / "runs"
    runs.mkdir()
    out = _next(runs)
    assert out.startswith("next labels_r0:") and f"--student {runs}/ft01_s1/ckpt/ppo_1000000_steps.zip --beta 1 --round 0 --games 3000 --first-seed 0" in out
    (runs / "shop01_labels_r0").mkdir()
    (runs / "shop01_labels_r0/.done").write_text("")
    out = _next(runs)
    assert out.startswith("next bc_shop01_r0_s1:") and f"--data {runs}/shop01_labels_r0 --policy shop --init {runs}/ft01_s1/" in out
    assert "--seed 1 " in out and "--epochs 60 --lr 3e-3 --batch 256 --val-frac 0.1 " in out
    _bc(runs, "shop01_r0_s1", hard=0.39)
    assert _next(runs).startswith("GATE G0 FIRES: G0 held-out hard-set agreement 0.39")
    _bc(runs, "shop01_r0_s1", hard=0.40)
    out = _next(runs)
    assert out.startswith("next labels_r1:") and f"--student {runs}/shop01_r0_s1/final.zip --beta 0.5 --round 1 --games 1500 --first-seed 3000" in out
    (runs / "shop01_labels_r1").mkdir()
    (runs / "shop01_labels_r1/.done").write_text("")
    assert f"--data {runs}/shop01_labels_r0 {runs}/shop01_labels_r1 " in _next(runs)
    _bc(runs, "shop01_r1_s1")
    assert f"--student {runs}/shop01_r1_s1/final.zip --beta 0 --round 2 --games 1500 --first-seed 4500" in _next(runs)
    (runs / "shop01_labels_r2").mkdir()
    (runs / "shop01_labels_r2/.done").write_text("")
    out = _next(runs)
    assert out.startswith("next bc_shop01_s1:") and f"{runs}/shop01_labels_r2 --policy shop" in out and f"--out {runs}/shop01_s1" in out
    _bc(runs, "shop01_s1")
    assert _next(runs).startswith("next plain_s1:") and "reevaluate.py --agents shop01_s1" in _next(runs)
    (runs / "shop01_s1_plain.done").write_text("")
    out = _next(runs)
    assert out.startswith("next panel_s1:") and "--models shop01_s1 --arms A C --record --chunks 6" in out
    (runs / "shop01_s1_panel").mkdir()                                     # results.json is written before scripted_shop's
    (runs / "shop01_s1_panel/results.json").write_text("{}")                # arm-A check: alone it must not skip the panel
    assert _next(runs).startswith("next panel_s1:")


def test_gates_g2_and_g1_stop_before_seeds_2_and_3(tmp_path):
    runs = tmp_path / "runs"
    for d in ("shop01_labels_r0", "shop01_labels_r1", "shop01_labels_r2"):
        (runs / d).mkdir(parents=True)
        (runs / d / ".done").write_text("")
    for name in ("shop01_r0_s1", "shop01_r1_s1", "shop01_s1"):
        _bc(runs, name)
    _panel(runs, 1, own=9.0, change_seed=100123)
    out = _next(runs)
    assert out.startswith("GATE G2 FIRES") and "299 of 300 games identical; differ [100123]" in out
    _panel(runs, 1, own=7.99)
    assert _next(runs).startswith("GATE G1 FIRES: G1 shop01_s1 own-shop mean blinds 7.990")
    _panel(runs, 1, own=8.0)
    out = _next(runs)
    assert out.startswith("next bc_shop01_s2:") and f"--init {runs}/ft01_s2/ckpt/ppo_1000000_steps.zip --seed 2 " in out
    (runs / "shop01_gate_G1.fired").write_text("G1 test")
    assert "present: stop (G1 test)" in _next(runs)
    (runs / "shop01_gate_G1.fired").unlink()
    _bc(runs, "shop01_s2")
    _panel(runs, 2)
    _bc(runs, "shop01_s3")
    _panel(runs, 3, change_seed=100000)
    assert _next(runs).startswith("GATE G2s3 FIRES")
    _panel(runs, 3)
    # the primary's marker is data/shop01/primary.txt in the repo, not under RUNS_DIR: once the real pipeline has written
    # it (1 Nov 2026) the dry run goes past it
    assert _next(runs).startswith("next primary:" if not (ROOT / "data/shop01/primary.txt").exists() else "shop01 pipeline finished")
    assert not any(runs.glob("*.lock"))                                     # a dry run takes no lock


def test_a_waived_gate_is_skipped(tmp_path):
    runs = tmp_path / "runs"
    (runs / "shop01_labels_r0").mkdir(parents=True)
    (runs / "shop01_labels_r0/.done").write_text("")
    _bc(runs, "shop01_r0_s1", hard=0.1)
    (runs / "shop01_gate_G0.waived").write_text("amendment N")
    assert _next(runs).startswith("next labels_r1:")
