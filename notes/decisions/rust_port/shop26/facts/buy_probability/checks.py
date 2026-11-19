"""Checks for buy_probability.py: (a) the BuyCard row's entity_target is the offer's position in shop_jokers (step the
row on a copied state after the most likely sale and read the new joker); (b) step() after a sale is neither terminated
nor truncated; (c) a reused Stack gives the same log-probabilities as a fresh one (no carried state).
Usage: taskset -c 0,1 ~/.cache/jdvenvs/py-rust023/bin/python checks.py"""
import glob, gzip, json, sys
import numpy as np
sys.path.insert(0, '.')
import buy_probability as bp
from sb3_contrib import MaskablePPO

st = bp.Stack()
ok = bad = term = 0
first = None
for c, rp in bp.REPLAYS.items():
    model = MaskablePPO.load(bp.M13.format(c), device="cpu")
    games = {}
    for f in glob.glob(f"{bp.R24}/{rp}/ckpt/*.jsonl.gz"):
        for line in gzip.open(f, "rt"):
            g = json.loads(line); games[int(g["row"]["seed"])] = g["blinds"]
    for f in sorted(glob.glob(f"{bp.R24}/{rp}/exits/*.json.gz")):
        for x in json.load(gzip.open(f, "rt"))["exits"]:
            s = x["snapshot"]; d = int(s["game"]["dollars"])
            offs = [k for k, o in enumerate(s["areas"]["shop_jokers"]) if o["center"].startswith("j_") and int(o["costs"]["cost"]) <= d]
            if not any(s["areas"]["shop_jokers"][k]["center"] in bp.COPY for k in offs):
                continue
            rec, _ = bp.last_round_record(s, games[int(x["deal"])], int(x["blinds_done"]))
            obs = st.inject(s, rec); m, t = st.mask(), st.table()
            p, lp = bp.dist(model, obs, m)
            if first is None:
                first = (s, rec, model, lp.copy())
            sells = [i for i, fa in enumerate(t) if int(fa.action_type) == bp.SELL and m[i]]
            full = len(s["areas"]["jokers"]) >= int(s["game"]["joker_slots"])
            i = max(sells, key=lambda i: p[i]) if (sells and full) else None
            for k in offs:
                st.inject(s, rec)
                if i is not None:
                    _, _, te, tr, _ = st.py.step(i); term += bool(te or tr)
                m2, t2 = st.mask(), st.table()
                r = bp.offer_rows(t2, m2).get(k)
                if r is None:
                    print("no BuyCard row", x["deal"], k); bad += 1; continue
                want = s["areas"]["shop_jokers"][k]["center"]
                before = [j.center_key if hasattr(j, "center_key") else None for j in []]
                _, _, te, tr, _ = st.py.step(r); term += bool(te or tr)
                held = [j["center"] for j in bp.rs.game_to_dict(st.base.live_game)["areas"]["jokers"]]
                if want in held: ok += 1
                else: bad += 1; print("MISMATCH", x["deal"], k, want, held)
s, rec, model, lp0 = first
st.inject(s, rec)
_, lp1 = bp.dist(model, st.inject(s, rec), st.mask())
fresh = bp.Stack(); _, lp2 = bp.dist(model, fresh.inject(s, rec), fresh.mask())
print(f"BuyCard row -> offer checks: {ok} ok, {bad} bad; terminated/truncated steps {term}")
print(f"re-probe first target on reused stack: max |dlogp| {np.abs(lp1 - lp0).max():.3g}; fresh stack {np.abs(lp2 - lp0).max():.3g}")
