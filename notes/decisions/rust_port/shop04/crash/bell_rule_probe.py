"""Which UseConsumable target sets does the engine accept under The Cerulean Bell? (shop05 step 0, bug-draft correction)

    python bell_rule_probe.py crash_20261110T132657.814700Z_69321_0.json

Loads the shop04 crash snapshot (Ante 8, bl_final_bell, forced card at hand index 2, all hand cards editionless),
replaces consumable 0's center with each probe card, and steps each target set on a fresh Game.from_snapshot.
The center swap keeps the Tower's `ability` block, so only consumables that need no `ability.extra` are probed
(The Hermit and Temperance panic on the swapped block; not a jackdaw bug, an artefact of editing the snapshot).
"""
import json
import sys

from jackdaw._core import Game

base = json.load(open(sys.argv[1]))["detail"][0]["snapshot"]
PROBES = [("c_tower", [[1], [2], [2, 1]]), ("c_strength", [[1], [1, 3], [2, 1], [2]]), ("c_death", [[1, 3], [2, 1]]),
          ("c_aura", [[1], [2]]), ("c_mars", [None])]
for center, sets in PROBES:
    s = json.loads(json.dumps(base))
    s["areas"]["consumables"][0]["center"] = center
    print(center, "consumable_target_info", Game.from_snapshot(json.dumps(s)).consumable_target_info("consumables", 0))
    for t in sets:
        g = Game.from_snapshot(json.dumps(s))
        try:
            g.step(json.dumps(["UseConsumable", 0, t]))
            r = "ACCEPTED"
        except Exception as e:  # noqa: BLE001
            r = f"REFUSED {type(e).__name__}: {e}"
        print(f"  targets {t}: {r}")
