"""Stage 2 decision 8 (G40), the 42404f6 side (py-42404f6, one core): the converter's refusal of a transferred Orbital
Tag skip, with its controls. Prints one JSON object; exits 1 if any check fails.

State: a fresh run of the run10 recipe env on seed 759101 (rulefix_py.Fx9), the Small blind's tag set to the Orbital
Tag at Ante 2 (as rulefix_py.g40). Checks:
  refused        convert(gs, hist, next_action=["SkipBlind"]) raises RefusedTransfer and logs one REFUSED entry;
  refused_object the same with the engine action object SkipBlind();
  control_select next_action ["SelectBlind"]: converts, nothing logged;
  control_none   no next_action: converts, nothing logged (the state itself is exact);
  control_tag    the Small blind's tag an Economy Tag, SkipBlind: converts, nothing logged;
  control_phase  after SelectBlind (hand play), next_action SkipBlind: converts (no blind-select skip).
Usage: orbital_refusal_py.py"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[4] / "tests" / "parity"), str(HERE)]
import exporter as X  # noqa: E402
import convert as C  # noqa: E402
import rulefix_py as RF  # noqa: E402
from jackdaw.engine import actions as A  # noqa: E402


def attempt(gs, hist, nxt):
    n = len(C.REFUSED)
    try:
        C.convert(gs, hist, next_action=nxt)
        return {"refused": False, "logged": len(C.REFUSED) - n}
    except C.RefusedTransfer as e:
        return {"refused": True, "logged": len(C.REFUSED) - n, "entry": C.REFUSED[-1], "message": str(e)}


def main():
    f = RF.Fx9(759101)
    rr = f.raw["round_resets"]
    rr["ante"] = 2
    rr["blind_ante"] = 2
    rr["blind_tags"]["Small"] = "tag_orbital"
    f.unhook()
    gs, hist = f.raw, f.tracker.hist
    out = {"seed": 759101, "slot": C.orbital_skip_tag(gs)}
    out["refused"] = attempt(gs, hist, ["SkipBlind"])
    out["refused_object"] = attempt(gs, hist, A.SkipBlind())
    out["control_select"] = attempt(gs, hist, ["SelectBlind"])
    out["control_none"] = attempt(gs, hist, None)
    g2 = copy.deepcopy(gs)
    g2["round_resets"]["blind_tags"]["Small"] = "tag_economy"
    out["control_tag"] = attempt(g2, hist, ["SkipBlind"])
    g3 = X.Tracker(hist.copy()).step(copy.deepcopy(gs), A.SelectBlind())
    out["control_phase"] = attempt(g3, hist, ["SkipBlind"])
    ok = (out["slot"] == "Small" and out["refused"]["refused"] and out["refused"]["logged"] == 1
          and out["refused_object"]["refused"] and out["refused_object"]["logged"] == 1
          and all(not out[k]["refused"] and out[k]["logged"] == 0
                  for k in ("control_select", "control_none", "control_tag", "control_phase")))
    out["ok"] = ok
    print(json.dumps(out, default=str))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
