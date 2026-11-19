"""shop26 build facts: at every saved Round 24 shop exit (R arm, Antes 4-6), does snapshot game.round equal the
BlindRecorder's completed-blind count (blinds_done), and is run.seed the deal's decimal string? Records only.
    PYTHONDONTWRITEBYTECODE=1 python seed_fields.py > seed_fields.out"""
import collections, glob, gzip, json
c = collections.Counter(); bad = []
for f in sorted(glob.glob("/home/lostcase/personal_projects/balatro_rl/archive/round24/replay_c*/exits/*.json.gz")):
    o = json.loads(gzip.decompress(open(f, "rb").read()))
    for e in o["exits"]:
        d = e["snapshot"]
        c["exits"] += 1
        c["round==blinds_done"] += int(d["game"]["round"]) == int(e["blinds_done"])
        c["seed==str(deal)"] += d["run"]["seed"] == str(e["deal"])
        if int(d["game"]["round"]) != int(e["blinds_done"]) and len(bad) < 5:
            bad.append((f.split("/")[-3:], e["deal"], e["step"], d["game"]["round"], e["blinds_done"]))
print(dict(c)); print("first mismatches:", bad)
