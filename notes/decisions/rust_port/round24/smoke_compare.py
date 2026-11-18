"""Round 24 smoke / identity: compare non-timing records of replay outputs with each other and with the Mac's committed
shop21 records. Usage: python smoke_compare.py OUT_A [OUT_B] [--mac]
Streams: rows (non-timing), blinds, hands, events, rao_log, ao_log, lh_decisions, game_end, rao_track."""
import csv, gzip, json, sys
from pathlib import Path
sys.path.insert(0, "scripts")
csv.field_size_limit(sys.maxsize)
from raw_files import read_bytes
COPY = next((int(a.split("=")[1]) for a in sys.argv if a.startswith("--copy=")), 1)
MAC = Path(f"data/shop21_rao_952000/shop_baseline/shop13c_s{COPY}+ov2+shopLH2RAOa4")
STREAMS = ("blinds", "hands", "events", "rao_log", "ao_log", "lh_log", "game_end", "rao_track")
MAC_FILES = {"blinds": "blinds.csv.gz", "hands": "hands.csv", "events": "events.csv", "rao_log": "rao_log.csv",
             "ao_log": "ao_firings.csv", "lh_log": "lh_decisions.csv", "game_end": "game_end.csv",
             "rao_track": "rao_track.csv", "rows": "runs.csv"}

def nt(r):
    return {k: v for k, v in r.items() if "second" not in k}

def norm(v):
    """One canonical string for a value from JSON results or from a CSV cell."""
    if v is None:
        return ""
    if isinstance(v, (list, dict)):
        return json.dumps(v, sort_keys=True, separators=(",", ":"))
    if isinstance(v, bool):
        return str(int(v))
    s = str(v)
    if s in ("True", "False"):
        return str(int(s == "True"))
    try:
        f = float(s)
        return "nan" if f != f else (str(int(f)) if f == int(f) else repr(round(f, 6)))
    except (ValueError, OverflowError):
        pass
    try:
        return json.dumps(json.loads(s), sort_keys=True, separators=(",", ":"))
    except Exception:
        return s


def load_out(out):
    p = Path(out) / "results.json"
    d = json.loads(read_bytes(str(p if p.exists() else Path(out) / "results.json.gz")))
    res = d["results"][0]
    return {"rows": res["rows"], **{k: res.get(k, []) for k in STREAMS}}

def load_mac(deals):
    out = {}
    for k, f in MAC_FILES.items():
        op = gzip.open if f.endswith(".gz") else open
        out[k] = [r for r in csv.DictReader(op(MAC / f, "rt")) if int(r["seed"]) in deals]
    return out

def compare(a, b, deals, label):
    bad = 0
    for k in ("rows", *STREAMS):
        for s in sorted(deals):
            ra = [nt(r) for r in a.get(k, []) if int(r["seed"]) == s]
            rb = [nt(r) for r in b.get(k, []) if int(r["seed"]) == s]
            if len(ra) != len(rb):
                print(f"{label} deal {s} {k}: {len(ra)} vs {len(rb)} rows"); bad += 1; continue
            for i, (x, y) in enumerate(zip(ra, rb)):
                keys = sorted(set(x) & set(y))
                d = [c for c in keys if norm(x[c]) != norm(y[c])]
                if d:
                    print(f"{label} deal {s} {k} row {i}: first differing field {d[0]}: {str(x[d[0]])[:80]} | {str(y[d[0]])[:80]} ({len(d)} fields)")
                    bad += 1; break
    print(f"{label}: {'IDENTICAL' if not bad else f'{bad} differences'} on deals {sorted(deals)}")
    return bad

if __name__ == "__main__":
    outs = [a for a in sys.argv[1:] if not a.startswith("--")]
    A = [load_out(o) for o in outs]
    deals = {int(r["seed"]) for r in A[0]["rows"]}
    if len(A) == 2:
        compare(A[0], A[1], deals, f"{outs[0]} vs {outs[1]}")
    if "--mac" in sys.argv:
        compare(A[0], load_mac(deals), deals, f"{outs[0]} vs Mac record")
