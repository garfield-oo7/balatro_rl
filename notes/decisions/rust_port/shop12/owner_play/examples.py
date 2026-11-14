import json, collections, sys
d = json.load(open(sys.argv[1]))
XM = {"j_cavendish","j_photograph","j_baron","j_steel_joker","j_glass","j_hologram","j_constellation","j_campfire","j_madness",
      "j_vampire","j_obelisk","j_lucky_cat","j_throwback","j_ramen","j_card_sharp","j_acrobat","j_blackboard","j_flower_pot",
      "j_seeing_double","j_duo","j_trio","j_family","j_order","j_tribe","j_ancient","j_loyalty_card","j_idol","j_triboulet",
      "j_yorick","j_caino","j_drivers_license","j_stencil","j_bloodstone","j_hit_the_road","j_canio","j_joker_stencil","j_polychrome"}
PLAN = {"c_mercury":"Pair","c_uranus":"Two Pair","c_venus":"Three of a Kind","c_saturn":"Straight","c_jupiter":"Flush",
        "c_earth":"Full House","c_mars":"Four of a Kind","c_pluto":"High Card","c_neptune":"Straight Flush"}
agg = collections.Counter(); out = []
for j in d["results"]:
    if j["arm"] != "AO" or "shop10v" not in j["agent"]:
        continue
    bl = collections.defaultdict(list); hs = collections.defaultdict(list); ev = collections.defaultdict(list)
    for b in j["blinds"]: bl[b["seed"]].append(b)
    for h in j["hands"]: hs[h["seed"]].append(h)
    for e in j["events"]: ev[e["seed"]].append(e)
    for r in j["rows"]:
        s = r["seed"]
        if r["won"]: continue
        last = bl[s][-1]
        if last["outcome"] == "beaten": continue
        agg["lost"] += 1
        if last["ante"] not in (5, 6): continue
        agg["lost_a56"] += 1
        keys = r["jokers_at_end"].split()
        xm = [k for k in keys if k in XM]
        agg["lost_a56_with_xmult"] += bool(xm)
        types = collections.Counter(h["hand_type"] for h in hs[s] if not h["null"])
        fatal = [h for h in hs[s] if h["blind_no"] == last["blind_no"] and not h["null"]]
        planets = collections.Counter(PLAN[e["key"]] for e in ev[s] if e["key"] in PLAN and e["action"] in ("BuyCard","PickPackCard"))
        uses = collections.Counter(PLAN[e["key"]] for e in ev[s] if e["key"] in PLAN and e["action"] == "UseConsumable")
        top = types.most_common(1)[0][0] if types else ""
        agg["lost_a56_planet_for_top"] += planets.get(top, 0) + uses.get(top, 0) > 0
        ratio = last["chips"] / last["target"] if last["target"] else 0
        dol = r["dollars_at_shops"].split()
        out.append(dict(agent=j["agent"], seed=s, ante=last["ante"], slot=last["slot"], boss=last["blind_key"], target=last["target"],
                        chips=last["chips"], ratio=round(ratio, 2), n_jokers=r["n_jokers_at_end"], jokers=keys, xmult=xm,
                        top_hands=types.most_common(3), fatal_hands=[(h["hand_type"], h["total"]) for h in fatal],
                        planets_bought=dict(planets), planets_used=dict(uses), dollars_last_shops=dol[-4:],
                        discards_left=last["discards_left"], blinds=r["blinds"]))
print(json.dumps(dict(agg)))
cand = [o for o in out if o["n_jokers"] == 5 and 0.55 <= o["ratio"] <= 0.85 and o["slot"] == "Boss"]
print(len(out), len(cand))
seen = set()
for o in sorted(cand, key=lambda o: (o["agent"], o["seed"])):
    if o["agent"] in seen and len(seen) < 3: continue
    seen.add(o["agent"])
    print(json.dumps(o))
