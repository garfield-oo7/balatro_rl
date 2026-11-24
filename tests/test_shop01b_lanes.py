"""shop01b: scripts/shop01b_lanes.sh trains on shop01's recorded labels with --offers, stops at a fired gate (G0b offline
gate, G2 hand-play identity, G1 seed-1 own shop) computed by scripts/shop01_gates.py, and resumes. Dry runs (DRY=1) on
a temporary runs folder print the next step."""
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
    env = {**os.environ, "RUNS_DIR": str(runs), "DATA_DIR": str(runs.parent / "data"), "DRY": "1"}
    r = subprocess.run(["bash", str(ROOT / "scripts/shop01b_lanes.sh")], capture_output=True, text=True, cwd=ROOT, env=env)
    return r.stdout.strip().splitlines()[-1] if r.returncode == 0 else f"exit {r.returncode}"


def _bc(runs: Path, k: int, hard=0.7, sell=0.4, auc=0.9) -> None:
    d = runs / f"shop01b_s{k}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "final.zip").write_text("")
    (d / "bc_log.json").write_text(json.dumps({"final_heldout": {
        "hard": {"accuracy": hard, "n": 500}, "by_type": {"SellJoker": {"accuracy": sell, "n": 480}},
        "full_slot": {"auc": auc, "n": 7000, "swap_sell": 480}}}))


def _panel(runs: Path, k: int, own: float = 9.0, change_seed: int | None = None) -> None:
    rows_c = [{"seed": int(r["seed"]), "blinds": int(r["blinds"]), "steps": int(r["steps"]), "jokers_at_end": r["jokers_at_end"]}
              for r in csv.DictReader(rf.open_text(REC / f"ft01_s{k}@1M+shopC" / "runs.csv"))]
    if change_seed is not None:
        rows_c[change_seed - 100000]["steps"] += 1
    d = runs / f"shop01b_s{k}_panel"
    d.mkdir(parents=True, exist_ok=True)
    (runs / f"shop01b_s{k}_plain.done").write_text("")
    (runs / f"shop01b_s{k}_panel.done").write_text("")
    (d / "results.json").write_text(json.dumps({"results": [
        {"agent": f"shop01b_s{k}", "arm": "A", "rows": [{"seed": r["seed"], "blinds": own} for r in rows_c]},
        {"agent": f"shop01b_s{k}", "arm": "C", "rows": rows_c}]}))


def test_the_pipeline_runs_in_order_gates_and_resumes(tmp_path):
    runs = tmp_path / "runs"
    for r in (0, 1, 2):
        (runs / f"shop01_labels_r{r}").mkdir(parents=True)
    assert _next(runs) == "exit 1"                                          # label folders must be finished
    for r in (0, 1, 2):
        (runs / f"shop01_labels_r{r}/.done").write_text("")
    out = _next(runs)
    assert out.startswith("next bc_s1:")
    assert (f"--data {runs}/shop01_labels_r0 {runs}/shop01_labels_r1 {runs}/shop01_labels_r2 --policy shop --offers "
            f"--init {runs}/ft01_s1/ckpt/ppo_1000000_steps.zip --seed 1 --holdout 0.1 --epochs 60 --lr 3e-3 --batch 256 --val-frac 0.1 ") in out
    for kw, msg in ((dict(auc=0.849), "full-slot sell AUC 0.849"), (dict(sell=0.149), "SellJoker 0.149"), (dict(hard=0.39), "hard-set agreement 0.39")):
        _bc(runs, 1, **kw)
        out = _next(runs)
        assert out.startswith("GATE G0b FIRES") and msg in out, out
    _bc(runs, 1, hard=0.40, sell=0.15, auc=0.85)
    assert _next(runs).startswith("next plain_s1:") and "reevaluate.py --agents shop01b_s1" in _next(runs)
    (runs / "shop01b_s1_plain.done").write_text("")
    out = _next(runs)
    assert out.startswith("next panel_s1:") and "--run shop01b --models shop01b_s1 --arms A C --record --chunks 6" in out
    _panel(runs, 1, change_seed=100123)
    assert _next(runs).startswith("GATE G2 FIRES")
    _panel(runs, 1, own=7.99)
    assert _next(runs).startswith("GATE G1 FIRES")
    _panel(runs, 1, own=8.0)
    out = _next(runs)
    assert out.startswith("next bc_s2:") and "--offers" in out and f"--init {runs}/ft01_s2/ckpt/ppo_1000000_steps.zip --seed 2 " in out
    (runs / "shop01b_gate_G1.fired").write_text("G1 test")
    assert "present: stop (G1 test)" in _next(runs)
    (runs / "shop01b_gate_G1.fired").unlink()
    _bc(runs, 2, sell=0.0, auc=0.5)                                         # G0b is a seed-1 gate only
    _panel(runs, 2)
    _bc(runs, 3)
    _panel(runs, 3, change_seed=100000)
    assert _next(runs).startswith("GATE G2s3 FIRES")
    _panel(runs, 3)
    out = _next(runs)
    assert out.startswith("next primary:") and f"--run shop01b --out {tmp_path}/data/shop01b/primary.txt" in out
    assert not any(runs.glob("*.lock"))


def test_registration():
    import reevaluate
    import scripted_shop
    assert scripted_shop.recipe_flags("shop01b_s2") == dict(discard_menu=True, actions=640, shop_actions=True)
    assert [r[1] for r in reevaluate.select_rows(["shop01b_s3"], None)] == ["runs/shop01b_s3/final.zip"]
