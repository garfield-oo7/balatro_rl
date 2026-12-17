"""Skip-tag census: replay the first N V3_DEV deals of one v3.0 copy exactly as v3_eval plays them (greedy, arm V3AO1)
and record, at every SkipBlind the network chooses, the ante, the blind skipped and the tag it takes.
Usage (from the job copy, scripts on PYTHONPATH): python skip_tags.py COPY_ZIP N OUT.json"""
import json
import sys
from collections import Counter

import rust_shop_panel as rsp
import rust_shop_state as rs3
import v3_eval as ve

SKIPS = []
_orig = ve.MechanicsWrapper._count


def _count(self, rw, a):
    from jackdaw.env import ActionType
    table = rw.action_table
    name = ActionType(int(table[a].action_type)).name if a < len(table) else ""
    if name in ("SkipBlind", "SelectBlind"):
        d = rs3.snapshot_of(rw.cache).raw
        rr = d.get("round_resets") or {}
        states = rr.get("blind_states") or {}
        slot = "Small" if states.get("Small") in ("Select", "Upcoming") and states.get("Small") == "Select" else "Big"
        SKIPS.append({"choice": name, "ante": rr.get("ante"), "slot": slot, "tag": (rr.get("blind_tags") or {}).get(slot),
                      "dollars": d.get("dollars"), "states": states})
    return _orig(self, rw, a)


ve.MechanicsWrapper._count = _count
model, n, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
spec = ve.copy_spec(__import__("pathlib").Path(model))
src = {k: spec[k] for k in ("model", "flags", "trained_obs_version")}
import rust_scripted_shop as rss
from dataclasses import asdict
job = (spec["name"], ve.ARM, n, ve.BLOCKS["V3_DEV"], asdict(rss.THRESHOLDS))
res = rsp.run_job(job, None, "", False, False, None, src)
rows = res["rows"] if "rows" in res else []
wins = sum(int(bool(r.get("won"))) for r in rows)
json.dump({"copy": spec["name"], "n": n, "games": len(rows), "wins": wins, "skips": SKIPS,
           "by_tag": Counter(s["tag"] for s in SKIPS).most_common(),
           "by_ante_slot": Counter(f'{s["ante"]}{s["slot"][0]}' for s in SKIPS).most_common()}, open(out, "w"), indent=1)
print(spec["name"], len(rows), "games", len(SKIPS), "skips", wins, "wins")
