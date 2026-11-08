"""Stage 0 (iv) PROTOTYPE: how often the deck_value failing condition arises in real C3 play. Greedy hand player + shop
arm C3 through scripted_shop's evaluation path (as ix/visits_py.py) on non-panel walk seeds. Every DeckValuation.value
call is logged: Tarot, held jokers, and, per permutation, whether the after-Tarot hand holds more Steel (Stone) cards than
Python's frozen pre-Tarot pool (the case the pad route cannot make exact) while Steel Joker (Stone Joker) is held.
Usage: c3_visits.py OUT.json SEED [SEED ...]"""
import collections, json, os, sys
sys.path.insert(0, os.path.expanduser("~/.t3/worktrees/balatro_rl/pre-rust-port/scripts"))
import numpy as np
import scripted_shop as ss, deck_value as DV
from lookahead_shop_panel import ScriptedHandModel, play_game
from evaluate import make_env

out, seeds = sys.argv[1], [int(s) for s in sys.argv[2:]]
assert all(not (100000 <= s <= 100299 or 200000 <= s <= 200029) for s in seeds)
log = []; cur = {"tarot": None}
orig_apply = DV.apply_tarot
def apply_logged(tarot, pool, target_idx, raw):
    cur["tarot"] = tarot.center_key
    return orig_apply(tarot, pool, target_idx, raw)
DV.apply_tarot = apply_logged
orig_value = DV.DeckValuation.value
def value_logged(self, change, affected):
    cur["tarot"] = None
    out_pool = [None]
    def change_logged(pool):
        r = change(pool); out_pool[0] = r; return r
    v = orig_value(self, change_logged, affected)
    jok = [j.center_key for j in self.jokers]
    rec = {"seed": ctrl.episode_seed, "visit": len(ctrl.visits), "tarot": cur["tarot"], "jokers": jok, "valued": v is not None,
           "in_pack": bool(self.raw.get("pack_cards")), "deck": len(self.raw.get("deck", [])), "pool": self.n}
    if v is not None and out_pool[0] is not None:
        after, destroyed = out_pool[0]; destroyed = set(destroyed)
        for cat, center, reader in (("steel", "m_steel", "j_steel_joker"), ("stone", "m_stone", "j_stone")):
            pre = sum(c.center_key == center for c in self.base.cards)
            bad = 0
            for perm in self.draws(tuple(sorted(set(affected)))):
                idx = [i for i in perm if i not in destroyed][:self.size] if destroyed else perm[:self.size]
                bad += sum(after[i].center_key == center for i in idx) > pre
            rec[cat] = {"pre": pre, "perms_over": bad, "reader_held": reader in jok}
    log.append(rec)
    return v
DV.DeckValuation.value = value_logged

env = make_env(); model = ScriptedHandModel("greedy"); model.bind(env); ctrl = ss.ShopController("C3")
rows = []
for s in seeds:
    row = play_game(model, env, ctrl, s)
    rows.append({"seed": s, "visits": len(ctrl.visits), "blinds": row.get("blinds_beaten"), "ante": row.get("ante")})
    print("seed", s, "visits", len(ctrl.visits), "blinds", row.get("blinds_beaten"), flush=True)
summ = collections.Counter()
for r in log:
    summ["value_calls"] += 1; summ["valued"] += r["valued"]; summ[f"tarot:{r['tarot']}"] += 1
    summ["in_pack"] += r["in_pack"]
    held = set(r["jokers"])
    if r["tarot"] in ("c_chariot", "c_tower") and held & {"j_steel_joker", "j_stone"}: summ["chariot_or_tower_with_steel_or_stone_joker"] += 1
    for cat in ("steel", "stone"):
        if cat in r and r[cat]["reader_held"]:
            summ[f"{cat}_reader_held_valued"] += 1
            summ[f"{cat}_failing_perms"] += r[cat]["perms_over"]
            summ[f"{cat}_failing_calls"] += r[cat]["perms_over"] > 0
        if cat in r and r[cat]["perms_over"]: summ[f"{cat}_over_without_reader_check"] += 1
print(dict(summ))
json.dump({"seeds": rows, "summary": dict(summ), "log": log}, open(out, "w"))
