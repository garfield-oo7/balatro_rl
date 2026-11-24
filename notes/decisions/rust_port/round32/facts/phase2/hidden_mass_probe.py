"""Phase 2 facts probe 8: pooled over every decision-state record of the accepted Phase 1 capture (all games, all
kinds; no rule, exposure or outcome), how often the fields a public-only rebuild cannot copy differ from a fresh Red
Deck run's default, and whether vouchers or tags are ever held. Counts of records only.

    python hidden_mass_probe.py WORKTREE PHASE1_OUT
"""
import glob, gzip, json, sys
from collections import Counter
sys.path.insert(0, sys.argv[1] + "/scripts")
import round32_capture as rc
from jackdaw.core.game import Game
F = rc.jsonable(Game.new("b_red", 1, "R32P2MASS").to_dict())
CHECK = [("game", k) for k in ("hand_size", "joker_slots", "consumable_slots", "interest_amount", "bankrupt_at",
                               "probabilities_normal", "discount_percent", "base_reroll_cost", "ecto_minus",
                               "starting_deck_size", "shop_joker_max")] + \
        [("round_resets", k) for k in ("hands", "discards", "reroll_cost")]
c = Counter()
games_with = Counter()
for f in sorted(glob.glob(f"{sys.argv[2]}/capture/public/*.json.gz")):
    pub = json.load(gzip.open(f))
    hid = json.load(gzip.open(f.replace("/public/", "/hidden/")))
    seen = set()
    for i in range(len(pub["records"])):
        p, h = rc.record_state(pub, hid, i)
        t = h["tree"]
        c["records"] += 1
        flags = []
        if p.get("sets/used_vouchers"):
            flags.append("vouchers_held")
        if p.get("tags"):
            flags.append("tags_held")
        if int(p.get("current_round/free_rerolls") or 0) > 0:
            flags.append("free_rerolls")
        for path in CHECK:
            if rc._get(t, path)[1] != rc._get(F, path)[1]:
                flags.append("/".join(path) + "!=default")
        cu = t.get("consumeable_usage") or {}
        if (cu.get("totals") or {}).get("tarot"):
            flags.append("tarots_used>0")
        if any(k.startswith("c_") for k in (cu.get("by_key") or {})):
            flags.append("consumables_used>0")
        if (t.get("game") or {}).get("last_tarot_planet") is not None:
            flags.append("last_tarot_planet_set")
        if any(j.get("center") in ("j_fortune_teller", "j_satellite") for j in p.get("areas/jokers") or []):
            flags.append("fortune_teller_or_satellite_held")
        for x in flags:
            c[x] += 1
            seen.add(x)
    for x in seen:
        games_with[x] += 1
    c["games"] += 1
print("records:", c["records"], "games:", c["games"])
for k in sorted(k for k in c if k not in ("records", "games")):
    print(f"  {k}: records {c[k]}, games {games_with[k]}")
