"""Leading plays (plays before the first discard) per round against Wheel, House, Mark, Fish in A2's V3_DEV record.
House: held first-hand cards stay face down, so a 2nd leading play is the earliest point the hand can be all face up.
Also counts Pareidolia at entry (Mark then flips every card). Read-only. Usage: python3 -I leading_plays.py results.json"""
import collections as C, json, sys
B = ("bl_wheel", "bl_house", "bl_mark", "bl_fish")
d = json.load(open(sys.argv[1]))
t = {k: C.Counter() for k in B}
for res in d["results"]:
    plays = C.defaultdict(set)
    for h in res["hands"]:
        plays[(h["seed"], h["blind_no"])].add(h["step"])
    for b in res["blinds"]:
        if b["blind_key"] not in B:
            continue
        ps = plays[(b["seed"], b["blind_no"])]
        lead = 0
        for s in range(b["entry_step"] + 1, b["end_step"] + 1):
            if s in ps:
                lead += 1
            else:
                break
        t[b["blind_key"]]["lead>=2"] += lead >= 2
        t[b["blind_key"]]["lead>=2 and a later step"] += lead >= 2 and b["end_step"] - b["entry_step"] > 2
        keys = [j["key"] for j in json.loads(b["entry_board"])] if b["entry_board"] else []
        t[b["blind_key"]]["pareidolia"] += "j_pareidolia" in keys
for k in B:
    print(k, dict(t[k]))
