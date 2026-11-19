"""Between-copy spread of the probe readout: every shop19 F and R copy of lineage K reads lineage K's copy-joker exits
(the same states as buy_probability.py). Read-only, no games.
    taskset -c 0,1 PYTHONDONTWRITEBYTECODE=1 ~/.cache/jdvenvs/py-rust023/bin/python spread.py spread.jsonl
"""
import glob, gzip, json, sys
import buy_probability as bp
from sb3_contrib import MaskablePPO

def main(out):
    st = bp.Stack()
    fo = open(out, "w")
    for c, rp in bp.REPLAYS.items():
        models = {f"shop13c_s{c}": MaskablePPO.load(bp.M13.format(c), device="cpu")}
        for r in ("fa", "fb", "fc", "ra", "rb", "rc"):
            nm = f"shop19{r}_s{c}"
            models[nm] = MaskablePPO.load(bp.M19.format(nm), device="cpu")
        games = {}
        for f in glob.glob(f"{bp.R24}/{rp}/ckpt/*.jsonl.gz"):
            for line in gzip.open(f, "rt"):
                g = json.loads(line)
                games[int(g["row"]["seed"])] = g["blinds"]
        n = 0
        for f in sorted(glob.glob(f"{bp.R24}/{rp}/exits/*.json.gz")):
            for x in json.load(gzip.open(f, "rt"))["exits"]:
                s = x["snapshot"]
                d = int(s["game"]["dollars"])
                if not any(o["center"] in bp.COPY and int(o["costs"]["cost"]) <= d for o in s["areas"]["shop_jokers"]):
                    continue
                rec, chk = bp.last_round_record(s, games[int(x["deal"])], int(x["blinds_done"]))
                r = bp.probe(st, models, x, rec, sells=True)
                r.update(copy=c)
                fo.write(json.dumps(r) + "\n"); fo.flush(); n += 1
        print(f"lineage {c}: {n} exits x {len(models)} readers", flush=True)

if __name__ == "__main__":
    main(sys.argv[1])
