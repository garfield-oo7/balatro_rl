import json, collections, sys
d = json.load(open(sys.argv[1]))
allh = collections.Counter(); late = collections.Counter(); top = collections.Counter(); topw = collections.Counter(); g = 0
for j in d["results"]:
    if j["arm"] != "AO" or "shop10v" not in j["agent"]:
        continue
    hs = collections.defaultdict(list)
    for h in j["hands"]:
        if not h["null"]:
            hs[h["seed"]].append(h)
    for r in j["rows"]:
        s = r["seed"]; g += 1
        c = collections.Counter(h["hand_type"] for h in hs[s])
        allh.update(c)
        late.update(h["hand_type"] for h in hs[s] if h["ante"] >= 5)
        if c:
            top[c.most_common(1)[0][0]] += 1
            if r["blinds"] >= 18:
                topw[c.most_common(1)[0][0]] += 1
def pct(c):
    n = sum(c.values()); return {k: f"{v} ({100*v/n:.0f}%)" for k, v in c.most_common(6)}
print("games", g)
print("all hands played", pct(allh))
print("hands in Ante 5+", pct(late))
print("most-played hand per game", pct(top))
print("most-played hand, games reaching 18+ blinds", pct(topw))
