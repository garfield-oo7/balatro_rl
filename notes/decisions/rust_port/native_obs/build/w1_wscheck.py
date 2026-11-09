import gzip, json, sys
for path in sys.argv[1:]:
    n = e = ep = 0
    keys = set()
    c = dict(scored=0, last_hand=0, rr=0, prev=0, memo=0, overcap=0, not_active=0, post_round=0)
    for l in gzip.open(path, "rt"):
        r = json.loads(l)
        if "ws" not in r:
            continue
        n += 1
        if "__err__" in r["ws"]:
            e += 1
            continue
        if "__err__" in (r.get("ws_pre") or {}):
            ep += 1
        w = r["ws"]
        keys |= set(w)
        c["scored"] += bool(w["scored"])
        c["last_hand"] += w["oc"]["last_hand"] is not None
        c["rr"] += w["oc"]["rr"] is not None
        c["prev"] += w["oc"]["prev"] is not None
        c["memo"] += w["memo"] is not None
        c["post_round"] += w["oc"]["post_round"] == {"__bool__": True}
        c["overcap"] += bool(w.get("over_cap") and (w["over_cap"][0] or w["over_cap"][1]))
    print(path.split("/")[-1], n, "ws_err", e, "pre_err", ep, sorted(keys), c)
