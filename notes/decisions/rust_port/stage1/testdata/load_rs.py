"""Stage 1 step 1 acceptance, Rust side (py-rust023): every transferred state and fixture loads with Game.from_dict.

Loads canon.from_json_compatible(snap) for every case with a snap, every walk case (its snap from the walk-format tape
at row t), every fixture, and every row of the given walk tapes; counts failures by family; also counts, by family,
the states whose Rust re-export (to_dict) differs from the loaded snapshot (informational, the Stage 0 load_check.py
measure: fields Rust rewrites on import).
Usage: load_rs.py OUT.json --cases F.jsonl.gz ... --fixtures F.jsonl.gz ... --tapes DIR_OR_FILE ..."""
import gzip, json, os, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__))
S0 = os.path.join(os.path.dirname(os.path.dirname(HERE)), "stage0")
sys.path.insert(0, os.path.join(S0, "upstream_0ca1802"))
import canon
from jackdaw.core import Game

args = sys.argv[2:]; groups = {"--cases": [], "--fixtures": [], "--tapes": []}; cur = None
for a in args:
    if a in groups: cur = a
    else: groups[cur].append(a)


def lines(p):
    with (gzip.open(p, "rt") if p.endswith(".gz") else open(p)) as f:
        for l in f: yield json.loads(l)


res = {"loaded": collections.Counter(), "failed": collections.Counter(), "reexport_differs": collections.Counter(),
       "fail_examples": [], "reexport_paths": collections.Counter()}


def check(fam, snap, ref):
    try:
        conv = canon.from_json_compatible(snap); g = Game.from_dict(conv)
    except Exception as e:
        res["failed"][fam] += 1
        if len(res["fail_examples"]) < 20: res["fail_examples"].append([ref, fam, f"{type(e).__name__}: {str(e)[:200]}"])
        return
    res["loaded"][fam] += 1
    d = canon.diff(conv, g.to_dict(), limit=200)
    if d:
        res["reexport_differs"][fam] += 1
        for ln in d:
            import re
            res["reexport_paths"][re.sub(r"\[\d+\]", "[*]", ln.split(": ")[0])] += 1


tape_cache = {}


def tape_snap(dirs, name, t):
    if name not in tape_cache:
        for d in dirs:
            p = os.path.join(d, name)
            if os.path.exists(p):
                tape_cache.clear(); tape_cache[name] = {r["t"]: r["snap"] for r in lines(p)}; break
    return tape_cache[name][t]


tapedirs = [p if os.path.isdir(p) else os.path.dirname(p) for p in groups["--tapes"]] or ["/tmp/jru/stage1_testdata/tapes"]
for p in groups["--cases"]:
    for r in lines(p):
        fam = r["variant"].split(":")[0]
        if "snap" in r: check(fam, r["snap"], r["id"])
        elif "snap_error" in r: res["failed"]["CONVERT:" + fam] += 1
        elif fam == "walk": check("walk", tape_snap(tapedirs, r["tape"], r["t"]), r["id"])
for p in groups["--fixtures"]:
    for r in lines(p): check("fixture:" + r["family"], r["snap"], r["id"])
for p in groups["--tapes"]:
    files = sorted(os.path.join(p, f) for f in os.listdir(p) if f.startswith("w")) if os.path.isdir(p) else [p]
    for f in files:
        for r in lines(f): check("tape_row", r["snap"], f"{os.path.basename(f)}:{r['t']}")
out = {k: (dict(sorted(v.items())) if isinstance(v, collections.Counter) else v) for k, v in res.items()}
out["total_loaded"] = sum(res["loaded"].values()); out["total_failed"] = sum(res["failed"].values())
json.dump(out, open(sys.argv[1], "w"), indent=1, sort_keys=True)
print("loaded", out["total_loaded"], "failed", out["total_failed"], "reexport_differs", sum(res["reexport_differs"].values()))
