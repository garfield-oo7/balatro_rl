"""Phase 2 facts probe 4 (read-only; the fix C smoke capture of copy 1 of 980607, disclosed): can three hidden fields be
rebuilt exactly from the public part of the same record?
  - sets.used_jokers  vs the pool-read keys (Joker, Tarot, Planet, Spectral, Voucher sets) of every visible card;
  - current_round.voucher vs the shelf voucher (when one is on the shelf);
  - current_round.reroll_cost_increase vs current_round.reroll_cost - round_resets.reroll_cost (no free reroll).
Also prints the key names (never values) seen in sets.pool_flags. Counts only.

    python derive_probe.py WORKTREE SMOKE_CAPTURE_DIR
"""
import gzip, json, sys
from collections import Counter
sys.path.insert(0, sys.argv[1] + "/scripts")
import round32_capture as rc
import round32_rules as rr

cap = sys.argv[2]
name = "shop13c_s1+ov2_980607.json.gz"
pub = json.load(gzip.open(f"{cap}/public/{name}"))
hid = json.load(gzip.open(f"{cap}/hidden/{name}"))
POOL_SETS = {"Joker", "Tarot", "Planet", "Spectral", "Voucher"}
c = Counter()
flag_keys = set()
for i in range(len(pub["records"])):
    p, h = rc.record_state(pub, hid, i)
    t = h["tree"]
    vis = set()
    for k in ("areas/jokers", "areas/consumables", "areas/shop_jokers", "areas/shop_booster", "areas/shop_vouchers",
              "areas/pack_cards"):
        for card in p.get(k) or []:
            key = str(card.get("center") or "")
            if rr.card_set(key) in POOL_SETS:
                vis.add(key)
    used = set(t["sets"]["used_jokers"])
    c["records"] += 1
    c["used_eq_visible"] += used == vis
    c["visible_subset_used"] += vis <= used
    c["used_minus_visible_nonempty"] += bool(used - vis)
    flag_keys |= set(t["sets"]["pool_flags"])
    sv = p.get("areas/shop_vouchers") or []
    cr = t["current_round"]
    if sv:
        c["voucher_on_shelf"] += 1
        c["cr_voucher_eq_shelf"] += cr.get("voucher") == sv[0].get("center")
    else:
        c["no_voucher_on_shelf"] += 1
        c["cr_voucher_none_when_empty"] += cr.get("voucher") is None
    if int(p.get("current_round/free_rerolls") or 0) == 0:
        c["no_free_reroll"] += 1
        c["increase_derivable"] += int(p["current_round/reroll_cost"]) - int(t["round_resets"]["reroll_cost"]) == \
            int(cr["reroll_cost_increase"])
print(dict(c))
print("pool_flags keys seen:", sorted(flag_keys))
