"""AO1-carry check 1 (Opus council r1, appendix A): is the bought copier live under AO1 on each Kk trade's post-trade board?
Read-only. Usage: python -I ao1_carry.py <repo>/scripts <stage B out>"""
import gzip, json, sys, glob, collections, os
sys.path.insert(0, sys.argv[1])
import joker_order_rule as jor
root = sys.argv[2]
cnt = collections.Counter()
for f in sorted(glob.glob(os.path.join(root, "KkAO2_*", "side", "*", "*.json.gz"))):
    x = json.load(gzip.open(f))
    lin = f.split("/")[-2].split("+")[0][-2:]
    deal = int(x["deal"]); split = "fit" if deal <= 925499 else "probe"
    sale = [l for l in x["labels"] if l["kind"] == "sale"]
    for l in x["labels"]:
        if l["kind"] != "buy":
            continue
        d = l["d"]; ante = int(d["round_resets"]["ante"])
        typ = "direct" if l["direct"] else ("sale_full" if sale and len(sale[0]["d"]["areas"]["jokers"]) >= 5 else "sale_free")
        jk = d["areas"]["jokers"]
        ctx = jor.board_ctx(d); ctx = ctx.__class__(**{**ctx.__dict__, "n_jokers": len(jk) + 1})
        board = [jor.classify(c, ctx) for c in jk] + [jor.Joker(sid=int(l["copier_sid"]), key=l["copier_key"], kind="copy")]
        order = board if jor.noop_reason(board) else [board[i] for i in jor.target(board).perm]
        keys = [j.key for j in order]; sids = [j.sid for j in order]
        t = jor.assignment(keys, sids)[int(l["copier_sid"])]
        live = t is not None and dict(zip(sids, keys))[t] in jor.COMPAT
        band = "A1-2" if ante <= 2 else "A3-8"
        for k in [(l["copier_key"], lin, split, typ), (l["copier_key"], "all", split, band)]:
            cnt[k + ("n",)] += 1; cnt[k + ("live",)] += live
for k in sorted({k[:4] for k in cnt}):
    print(k, cnt[k + ("live",)], "/", cnt[k + ("n",)])
