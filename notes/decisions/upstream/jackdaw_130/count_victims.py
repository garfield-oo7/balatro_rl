"""Victims of Dagger/Madness slices in A2's V3_DEV record, plus consumable uses during Cerulean Bell. Read-only."""
import collections as C, json, sys
d = json.load(open(sys.argv[1]))
vict = C.Counter(); bell_uses = C.Counter(); bell_blinds = 0; acorn_dagger = 0; acorn = 0
for res in d["results"]:
    games = C.defaultdict(list)
    for b in res["blinds"]:
        games[b["seed"]].append(b)
    ao = C.defaultdict(list)
    for a in res["ao_log"]:
        ao[a["seed"]].append(a)
    he = C.defaultdict(list)
    for e in res["hand_events"]:
        he[e["seed"]].append(e)
    for seed, bl in games.items():
        bl.sort(key=lambda b: b["blind_no"])
        for i, b in enumerate(bl):
            entry = json.loads(b["entry_board"]) if b["entry_board"] else []
            keys = [j["key"] for j in entry]
            if b["blind_key"] == "bl_final_acorn":
                acorn += 1; acorn_dagger += "j_ceremonial" in keys
            if b["blind_key"] == "bl_final_bell":
                bell_blinds += 1
                for e in he[seed]:
                    if e["ante"] == b["ante"] and e.get("boss"):
                        bell_uses[(e["action"], e.get("key"))] += 1
            if "j_ceremonial" not in keys and "j_madness" not in keys:
                continue
            before = [a for a in ao[seed] if a["step"] < b["entry_step"]]
            pre = [x.split("/")[0] for x in before[-1]["board_after"].split()] if before else []
            for k in pre:
                if k not in keys:
                    vict[k] += 1
print("Amber Acorn entries", acorn, "with Dagger on the entry board", acorn_dagger)
print("Cerulean Bell entries", bell_blinds, "hand events in those blinds", dict(bell_uses))
print("jokers gone between the last shop exit and a blind entry with Dagger or Madness:", sum(vict.values()))
for k, v in vict.most_common():
    print(f"  {k:24s} {v}")
