"""Count, in A2's V3_DEV record (3 copies x 1,000 deals), the rounds against The Wheel, The House, The Mark or The Fish,
where jackdaw 1.3.0 blanks the discard-pile histogram for the whole round (observation.rs deals_face_down) while our v3
Open mode (public.rs hidden_mode) passes 0.2.3's histogram through. Read-only.
Steps inside a blind are entry_step+1 .. end_step; play steps come from `hands`; the other steps are discards or the
rare in-hand sell/use (hand_events). Usage: python3 -I count_facedown_bosses.py results.json"""
import collections as C, json, sys

BOSSES = ("bl_wheel", "bl_house", "bl_mark", "bl_fish")
d = json.load(open(sys.argv[1]))
tot = C.Counter()
per = {k: C.Counter() for k in BOSSES}
for res in d["results"]:
    plays = C.defaultdict(set)
    for h in res["hands"]:
        plays[(h["seed"], h["blind_no"])].add(h["step"])
    hev = C.Counter((e["seed"], e["ante"]) for e in res["hand_events"] if e.get("boss"))
    games = C.defaultdict(list)
    for b in res["blinds"]:
        games[b["seed"]].append(b)
    for seed, bl in games.items():
        tot["games"] += 1
        hit = {k: [False, False] for k in BOSSES}
        for b in bl:
            tot["blinds"] += 1
            k = b["blind_key"]
            steps = list(range(b["entry_step"] + 1, b["end_step"] + 1))
            ps = plays[(seed, b["blind_no"])]
            other = [s for s in steps if s not in ps]
            ok = (len(ps) == b["hands_played"] and all(s in steps for s in ps)
                  and len(other) >= b["discards_used"])
            tot["blinds consistent"] += ok
            if k not in BOSSES:
                continue
            c = per[k]
            c["blinds"] += 1
            hit[k][0] = True
            c["consistent"] += ok
            c["with a hand event"] += hev[(seed, b["ante"])] > 0
            entry = json.loads(b["entry_board"]) if b["entry_board"] else []
            if any(j["key"] == "j_chicot" for j in entry):
                c["Chicot at entry (boss disabled)"] += 1
            if not steps:
                c["no hand step"] += 1
                continue
            first_play_first = steps[0] in ps
            first_disc = next((s for s in steps if s not in ps), None)
            if first_play_first:
                c["first action a play"] += 1
                hit[k][1] = True
                # decisions taken after the first play and up to and including the first discard (or round end)
                after = [s for s in steps[1:] if first_disc is None or s <= first_disc]
                c["decisions after a play, before or at the first discard"] += len(after)
                if after:
                    c["first action a play, and the round went on"] += 1
                if b["discards_used"] == 0:
                    c["no discard in the round"] += 1
            if ps:
                c["at least one play"] += 1
        for k, (a, p) in hit.items():
            per[k]["game-copies facing it"] += a
            per[k]["game-copies with a play-first round"] += p
        tot["game-copies facing any of the four"] += any(a for a, _ in hit.values())
        tot["game-copies with a play-first round vs any"] += any(p for _, p in hit.values())
keys = sorted({x for c in per.values() for x in c})
print(f"{'':58s}" + "".join(f"{k[3:]:>8s}" for k in BOSSES) + f"{'total':>8s}")
for x in keys:
    v = [per[k][x] for k in BOSSES]
    print(f"{x:58s}" + "".join(f"{n:8d}" for n in v) + f"{sum(v):8d}")
for x, v in tot.items():
    print(f"{x:58s} {v}")
