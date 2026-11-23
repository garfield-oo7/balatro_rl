"""Round 30 control golden states (amendment A1.3 / A1.5, test D1): play the control LHF2RR78AOa4 on a fixed list of spent
deals with the panel's wrapper stack and record, at every network decision, sha256 digests of the network's input
(every observation array, key order), the flat mask and the action table, and the chosen action; plus the trace of
every step (action, state hash after it). A reference made at the unedited base and a run at the build head must be
equal, which shows the control's network inputs, observation schema, table and mask are unchanged on a Round 30 route.

    # at the base (a plain file copy of the base commit's scripts/ on the path; Round 29's admission admits the deals)
    python round30_golden.py --scripts BASE/scripts --root BASE --admission r29 --out ref.json
    # at the head (tests/test_round30.py does this and compares with the committed reference)
    python scripts/round30_golden.py --admission r30 --out head.json

Deals: spent 980000-980999 only (the fixture rule, A1.10).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

ARM = "LHF2RR78AOa4"
GAMES = ((1, 980066), (2, 980001))       # spent deals: a long game reaching Ante 8 and a different copy and deal


def admission(kind: str) -> tuple[str, str]:
    pairs = {ARM: {}}
    for k, d in GAMES:
        pairs[ARM].setdefault(f"shop13c_s{k}+ov2", []).append(d)
    if kind == "r29":
        return "ROUND29_ADMISSION", json.dumps({"route": "B", "pairs": pairs})
    return "ROUND30_ADMISSION", json.dumps({"route": "A", "pairs": pairs})


def digest(*parts: bytes) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p)
        h.update(b"\0")
    return h.hexdigest()


class Capture:
    """The model with every predict's input recorded (digests) and passed through unchanged."""

    def __init__(self, model, rw) -> None:
        self._model, self._rw, self.rows = model, rw, []

    def __getattr__(self, name):
        return getattr(self._model, name)

    def predict(self, obs, action_masks=None, deterministic=True, **kw):
        import numpy as np
        out = self._model.predict(obs, action_masks=action_masks, deterministic=deterministic, **kw)
        keys = sorted(obs)
        o = digest(*(k.encode() + str(np.asarray(obs[k]).dtype).encode() + str(np.asarray(obs[k]).shape).encode()
                     + np.ascontiguousarray(obs[k]).tobytes() for k in keys))
        m = digest(np.asarray(action_masks, dtype=bool).tobytes())
        t = digest(repr([(int(f.action_type), f.entity_target, None if f.card_target is None else tuple(f.card_target))
                         for f in self._rw.action_table]).encode())
        self.rows.append([o, m, t, int(out[0])])
        return out


def play(root: Path) -> dict:
    from dataclasses import asdict

    import rust_scripted_shop as rss
    import rust_shop_panel as p
    from balatro_wrappers import run_wrapper_of
    from blind_recorder import BlindRecorder
    from crash_capture import CrashCaptureWrapper
    from evaluate import make_env
    from obs_exposure import ExposureWrapper
    from sb3_contrib import MaskablePPO
    out = {}
    for k, d in GAMES:
        agent = f"shop13c_s{k}+ov2"
        path, flags = p.agent_row(agent)
        model = MaskablePPO.load(str(root / path), device="cpu")
        env = p.HandEventWrapper(BlindRecorder(CrashCaptureWrapper(ExposureWrapper(make_env(**flags)), source="golden")))
        if hasattr(env, "exec_log") and os.environ.get("ROUND30_ADMISSION"):
            env.exec_log = []                      # as run_job on a Round 30 route
        cap = Capture(model, run_wrapper_of(env))
        ctrl = rss.ShopController(ARM, rss.Thresholds(**asdict(rss.THRESHOLDS)), agent=agent)
        trace: list = []
        row = rss.play_seed(env, cap, ctrl, d, [], trace=trace)
        out[f"{k}:{d}"] = {"decisions": cap.rows, "trace": digest(repr(trace).encode()), "steps": row["steps"],
                           "blinds": row["blinds"], "won": row["won"]}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scripts", default=None, help="the scripts folder to import (default: this file's)")
    ap.add_argument("--root", default=None, help="the folder model paths resolve against (default: the repo)")
    ap.add_argument("--admission", choices=("r29", "r30"), required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    here = Path(__file__).resolve().parent
    sys.path.insert(0, a.scripts or str(here))
    env_key, val = admission(a.admission)
    os.environ[env_key] = val
    root = Path(a.root).resolve() if a.root else here.parent
    res = {"arm": ARM, "games": [list(g) for g in GAMES], "admission": a.admission, "states": play(root)}
    Path(a.out).write_text(json.dumps(res) + "\n")
    print(json.dumps({g: {k: v for k, v in s.items() if k != "decisions"} | {"decisions": len(s["decisions"])}
                      for g, s in res["states"].items()}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
