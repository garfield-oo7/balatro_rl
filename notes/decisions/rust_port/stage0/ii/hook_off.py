"""PROTOTYPE, Stage 0 item (ii): HP5d = HP5 with the plan's compatibility edit for The Hook (`blind.disabled = True`,
plan section 3 layer) on the Rust board; Python reference unchanged (pure_score never runs the Hook). T1 only.
    python3 notes/decisions/rust_port/stage0/ii/hook_off.py   (then rerun rs_side.py and compare.py)"""
import json
from pathlib import Path
OUT = Path(__file__).resolve().parent / "out"
live = json.loads((OUT / "live_HP5.json").read_text())
assert live["blind"]["key"] == "bl_hook"
live["blind"]["disabled"] = True
(OUT / "live_HP5d.json").write_text(json.dumps(live))
py = json.loads((OUT / "py_HP5.json").read_text())
py["t2"] = {}
(OUT / "py_HP5d.json").write_text(json.dumps(py))
m = json.loads((OUT / "manifest.json").read_text())
m["HP5d"] = {**m["HP5"], "edit": "blind.disabled = True"}
(OUT / "manifest.json").write_text(json.dumps(m, indent=1))
