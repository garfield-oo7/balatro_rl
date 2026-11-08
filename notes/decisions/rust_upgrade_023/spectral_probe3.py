"""Probe 3 (seed SPECPROBE1): consumable target info for every Spectral on 0.2.3 (held, in a round, 8 hand cards)."""
import json, importlib.resources as r
from jackdaw.core import GameBuilder
from jackdaw.env.action_space import get_consumable_target_info
centers = json.loads((r.files("jackdaw.engine.data") / "centers.json").read_text())
keys = [k for k, v in centers.items() if isinstance(v, dict) and v.get("set") == "Spectral"]
for k in keys:
    try:
        h = GameBuilder(seed="SPECPROBE1").select_blind().consumable(k).build()
        print(k, get_consumable_target_info(h, "consumables", 0), centers[k].get("config"))
    except Exception as ex: print(k, "ERR", ex)
