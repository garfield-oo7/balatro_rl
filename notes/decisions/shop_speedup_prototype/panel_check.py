"""Replay panel seeds with the prototype and compare with the recorded run07_s1+shopC rows, events and visits."""
import csv, math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
ROOT = Path("/Users/garfield007/personal_projects/balatro_rl")
if __name__ == "__main__":
    import capture, fastval
    seeds = [int(s) for s in sys.argv[1].split(",")]; cfg = sys.argv[2]
    pf = cfg.endswith("pf"); h = int(cfg.rstrip("pf")[4:]) if cfg.startswith("pool") else 0
    fastval.FastValuation.pool = fastval.HandPool(h) if h else None
    out = capture.play(seeds, fastval.FastValuation if cfg != "orig" else None, fastval.PrefetchController if pf else None)
    base = ROOT / "data/jackdaw_ca0c061/shop_baseline/run07_s1+shopC"
    def norm(v):
        if isinstance(v, float) and math.isnan(v): return "nan"
        if isinstance(v, bool): return int(v)
        return v
    def conv(s):
        try: return int(s)
        except ValueError:
            try:
                f = float(s); return "nan" if math.isnan(f) else f
            except ValueError: return s
    rec_rows = {int(r["seed"]): {k: conv(v) for k, v in r.items()} for r in csv.DictReader(open(base / "runs.csv")) if int(r["seed"]) in seeds}
    rec_events = [{k: conv(v) for k, v in r.items()} for r in csv.DictReader(open(base / "events.csv")) if int(r["seed"]) in seeds]
    rec_visits = [{k: conv(v) for k, v in r.items()} for r in csv.DictReader(open(base / "visits.csv")) if int(r["seed"]) in seeds]
    ok = True
    for row in out["rows"]:
        rec = rec_rows[row["seed"]]
        mine = {k: str(norm(v)) for k, v in row.items() if k in rec}
        rec = {k: str(v) for k, v in rec.items()}
        if mine != {k: rec[k] for k in mine}:
            ok = False; print("ROW DIFF", row["seed"], {k: (mine[k], rec[k]) for k in mine if mine[k] != rec[k]})
    ev = [{k: norm(v) for k, v in e.items()} for e in out["events"]]
    ev_rec = [{k: v for k, v in e.items()} for e in rec_events]
    if ev != ev_rec:
        ok = False; print("EVENTS DIFF", len(ev), len(ev_rec), next(((a, b) for a, b in zip(ev, ev_rec) if a != b), None))
    # visits: recorded csv has a seed column and no econ_buys; align by order
    vis = out["visits"]; keys = [k for k in rec_visits[0] if k not in ("seed",) + capture.TIMING] if rec_visits else []
    mine_v = [{k: norm(v[k]) for k in keys} for v in vis]; rec_v = [{k: r[k] for k in keys} for r in rec_visits]
    if mine_v != rec_v:
        ok = False; print("VISITS DIFF", len(mine_v), len(rec_v), next(((a, b) for a, b in zip(mine_v, rec_v) if a != b), None))
    print(f"{cfg} panel seeds {seeds}: rows {len(out['rows'])}, events {len(ev)}, visits {len(vis)}, blinds {[r['blinds'] for r in out['rows']]} ->", "IDENTICAL to recorded CSVs" if ok else "DIFFERS")
