"""Stage 1 r1 development probe (Round 24 states only): every legal engine action of a rebuilt development shop state,
turned into a first-action descriptor (captured ids), must import (M1 must not refuse a legal action; the r1 test asserts
imports only for SellCard, BuyCard, Reroll and NextRound). PlayHand, Discard and SortHand are skipped (no hand at a shop
exit); a Fool use must be "private history".

    python r1_m1_legal_import.py   (from the worktree root)
"""
import sys, copy, collections
sys.path[:0] = ["scripts", "tests"]
import test_round32_p2_stage1 as T, round32_capture as rc, round32_p2_map as pm
import test_round32_p2_stage1_r1 as R
c, bad = collections.Counter(), []
for deal, ex in T._dev_states(150):
    s = T._snap(ex, dollars=200)
    pub = rc.split(s)[0]
    if T._private(pub): continue
    try: b = pm.rebuild(copy.deepcopy(pub), T._desc(int(ex["visit"])), "round32-p2-A:0")
    except Exception as e: c["base refused"] += 1; continue
    inv = {v: k for k, v in b.ids.items()}
    d = rc.jsonable(b.game.to_dict())
    for a in b.game.legal_actions():
        t, e, tg = R._identity(a, d)
        first = {"type": t, "entity_sid": None if e is None else inv[e], "target_sids": [inv[x] for x in tg]}
        if t in ("PlayHand", "Discard", "SortHand"): continue
        center = next((x["center"] for k, v in pub.items() if k.startswith("areas/") for x in v if x["sort_id"] == first["entity_sid"]), None)
        try:
            pm.rebuild(copy.deepcopy(pub), T._desc(int(ex["visit"]), first=first), "round32-p2-A:0"); c[t + " ok"] += 1
        except pm.Unscorable as err:
            if center == "c_fool" and str(err) == "private history": c["fool"] += 1; continue
            bad.append((deal, t, center, tg, str(err)))
        except Exception as err: bad.append((deal, t, center, tg, repr(err)[:80]))
print(dict(c)); print(len(bad), bad[:8])
