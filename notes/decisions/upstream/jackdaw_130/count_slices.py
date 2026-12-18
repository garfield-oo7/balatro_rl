"""Count, in A2's V3_DEV record (3 copies x 1,000 games), the blinds where the 1.1.0 rule change (#84) can act:
Ceremonial Dagger or Madness slices a joker. Read-only. Usage: python3 -I count_slices.py results.json"""
import collections as C, json, sys

HSIZE = {"j_juggler", "j_troubadour", "j_turtle_bean", "j_merry_andy", "j_stuntman"}
d = json.load(open(sys.argv[1]))
tot = C.Counter()
examples = C.defaultdict(list)
for res in d["results"]:
    agent = res["agent"]
    games = C.defaultdict(list)
    for b in res["blinds"]:
        games[b["seed"]].append(b)
    ao = C.defaultdict(list)
    for a in res["ao_log"]:
        ao[a["seed"]].append(a)
    for seed, bl in games.items():
        bl.sort(key=lambda b: b["blind_no"])
        g_dagger = g_mad = g_hs_slice = False
        for i, b in enumerate(bl):
            tot["blinds"] += 1
            entry = json.loads(b["entry_board"]) if b["entry_board"] else []
            keys = [j["key"] for j in entry]
            byk = {j["key"]: j for j in entry}
            prev = json.loads(bl[i - 1]["end_board"]) if i > 0 and bl[i - 1]["end_board"] else []
            pk = {j["key"]: j for j in prev}
            if b["blind_key"] in ("bl_final_acorn", "bl_final_bell"):
                tot[b["blind_key"] + " entered"] += 1
                if "j_ceremonial" in keys:
                    tot[b["blind_key"] + " with Dagger"] += 1
            # a slice: Dagger's mult or Madness's x_mult grew between the last blind's end and this entry
            sliced = []
            if "j_ceremonial" in keys:
                tot["blinds with Dagger at entry"] += 1; g_dagger = True
                m0 = (pk.get("j_ceremonial") or {}).get("ability", {}).get("mult", 0)
                if byk["j_ceremonial"]["ability"]["mult"] > m0:
                    sliced.append("dagger")
            if "j_madness" in keys:
                tot["blinds with Madness at entry"] += 1; g_mad = True
                x0 = (pk.get("j_madness") or {}).get("ability", {}).get("x_mult", 1)
                if byk["j_madness"]["ability"]["x_mult"] > x0:
                    sliced.append("madness")
            if not sliced:
                continue
            tot["blinds with a slice"] += 1
            # board just before the blind: the last AO record at a shop visit before this blind (board_after)
            before = [a for a in ao[seed] if a["step"] < b["entry_step"]]
            pre = before[-1]["board_after"].split() if before else []
            pre_keys = [x.split("/")[0] for x in pre]
            gone = [k for k in pre_keys if k not in keys]
            if any(k in HSIZE for k in gone):
                tot["slices whose victim changes hand size"] += 1; g_hs_slice = True
                examples["hsize"].append((agent, seed, b["ante"], b["slot"], b["blind_key"], gone))
            if b["blind_key"] == "bl_final_acorn":
                tot["Amber Acorn with a slice"] += 1
                examples["acorn"].append((agent, seed, gone))
            if not before:
                tot["slice with no AO record before"] += 1
        tot["games"] += 1
        tot["games with Dagger"] += g_dagger
        tot["games with Madness"] += g_mad
        tot["games with a hand-size slice"] += g_hs_slice
for k, v in tot.items():
    print(f"{k:45s} {v}")
for k, v in examples.items():
    print(k, len(v))
    for x in v[:20]:
        print("  ", x)
