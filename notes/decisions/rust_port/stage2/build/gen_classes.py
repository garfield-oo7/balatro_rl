"""Stage 2 step 1 data for the converter class tests (py-42404f6, one core): re-export recorded tapes with the Stage 2
converter (tests/parity/convert.py) and its history (tests/parity/exporter.py).

For every row t of each tape, replayed from reset with 42404f6's engine step:
  snap     convert(S_t) with every mapping and the history;
  off      {mapping: convert(S_t) with that one mapping off}, only where it differs from `snap`;
  nohist   convert(S_t) with an empty history (A, M, F, shop_free unfed), only where it differs;
  action   the tape's engine action (null on the last row).
No-drift check on every row: the converter with every mapping off (= the pinned prototype) equals the tape's stored
snapshot, sort ids compared by rank (the Stage 0 tapes carry absolute ids from a process with trial steps).
Usage:
  gen_classes.py OUTDIR stage0 [SEED_LO SEED_HI]      Stage 0 walk tapes /tmp/jru/wb/w<seed>.jsonl (700101-700143)
  gen_classes.py OUTDIR p1 TAPEDIR NAME...             Stage 1 sidecars TAPEDIR/w<seed>_<cfg>.jsonl.gz (p1_<..> header)
  gen_classes.py OUTDIR p1plain TAPEDIR [NAME...]      the same without the off / nohist variants (every sidecar in
                                                       TAPEDIR when no NAME is given): the convert-and-load batch"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "tests" / "parity"))
import exporter as X  # noqa: E402
import convert as C  # noqa: E402
import canon  # noqa: E402

VARIANTS = sorted(C.ALL_MAPPINGS - {"SORT", "CHIPS"})


def norm(d):
    d = json.loads(json.dumps(d))
    cards = [c for a in d["areas"].values() for c in a] + list(d["sim"].get("pending_deck_bottom", []))
    rank = {s: i for i, s in enumerate(sorted({c["sort_id"] for c in cards}))}
    for c in cards:
        c["sort_id"] = rank[c["sort_id"]]
    if d.get("pack"):
        d["pack"]["dealt"] = sorted(rank.get(x, -1) for x in d["pack"]["dealt"])
    d["sim"].pop("next_sort_id", None)
    return d


PLAIN = False


def export(rows, rp, out_path, meta):
    n = drift = 0
    with X.gz_writer(out_path) as f:
        f.write(json.dumps({"kind": "header", **meta}) + "\n")
        for r in rows:
            gs, hist = rp.gs, rp.hist
            full = X.snap(gs, hist)
            rec = {"t": r["t"], "action": r["action"], "phase": X.phase(gs), "snap": full, "off": {}}
            for m in ([] if PLAIN else VARIANTS):
                v = X.snap(gs, hist, off={m})
                if canon.diff(v, full, limit=1):
                    rec["off"][m] = v
            nh = full if PLAIN else X.snap(gs, None)
            if canon.diff(nh, full, limit=1):
                rec["nohist"] = nh
            proto = X.snap(gs, hist, off=C.ALL_MAPPINGS)
            if norm(proto) != norm(r["snap"]):
                drift += 1
            rec["drift"] = norm(proto) != norm(r["snap"])
            f.write(json.dumps(rec) + "\n")
            n += 1
            if r["action"] is None:
                break
            rp.step(r["action"])
    return n, drift


def main():
    out, kind = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    if kind == "stage0":
        lo, hi = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (700101, 700143)
        for seed in range(lo, hi + 1):
            rows = [json.loads(ln) for ln in open(f"/tmp/jru/wb/w{seed}.jsonl")]
            n, drift = export(rows, X.Replay.stage0(seed), os.path.join(out, f"w{seed}.jsonl.gz"),
                              {"seed": seed, "source": f"/tmp/jru/wb/w{seed}.jsonl", "start": "stage0"})
            print(json.dumps({"seed": seed, "rows": n, "drift": drift}), flush=True)
    else:
        global PLAIN
        PLAIN = kind == "p1plain"
        tapedir = sys.argv[3]
        names = sys.argv[4:] or sorted(f[1:-9] for f in os.listdir(tapedir) if f.startswith("w") and f.endswith(".jsonl.gz"))
        for name in names:
            head = next(X.lines(os.path.join(tapedir, f"p1_{name}.jsonl.gz")))
            rows = list(X.lines(os.path.join(tapedir, f"w{name}.jsonl.gz")))
            n, drift = export(rows, X.Replay.p1(head), os.path.join(out, f"w{name}.jsonl.gz"),
                              {"seed": head["seed"], "cfg": head["cfg"], "source": os.path.join(tapedir, f"w{name}.jsonl.gz"),
                               "start": "p1", "full_combos": head["full_combos"], "actions": head["actions"]})
            print(json.dumps({"name": name, "rows": n, "drift": drift}), flush=True)


if __name__ == "__main__":
    main()
