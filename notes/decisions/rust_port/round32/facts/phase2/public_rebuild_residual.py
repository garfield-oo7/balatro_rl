"""Phase 2 facts probe 7b: for the state(s) where probe 7's '+usage' rebuild still differs from raw in R's result, which
single further hidden path (two levels deep), copied back from raw, restores equality. Same 87 Round 24 states.

    python public_rebuild_residual.py WORKTREE
"""
import glob, gzip, json, sys
sys.path.insert(0, sys.argv[1] + "/notes/decisions/rust_port/round32/facts/phase2")
sys.argv = sys.argv[:2]
import importlib.util
spec = importlib.util.spec_from_file_location("p7", sys.argv[1] + "/notes/decisions/rust_port/round32/facts/phase2/public_rebuild_probe.py")
src = open(spec.origin).read().split("c = collections.Counter()")[0]
ns = {"__name__": "p7"}
exec(compile(src, spec.origin, "exec"), ns)
cap, run, rebuild, PARAMS, USAGE = ns["cap"], ns["run"], ns["rebuild"], ns["PARAMS"], ns["USAGE"]
for f in sorted(glob.glob('/home/lostcase/personal_projects/balatro_rl/archive/round24/replay_c2/exits/*.json.gz'))[:15]:
    D = json.load(gzip.open(f))
    for ex in D["exits"]:
        deal, visit = int(D["deal"]), int(ex["visit"])
        base, _ = run(ex["snapshot"], deal, visit)
        k, _ = run(rebuild(ex["snapshot"], PARAMS + USAGE), deal, visit)
        if k == base:
            continue
        rj = cap.jsonable(ex["snapshot"])
        _, hid = cap.split(rj)
        fixes = []
        for top, v in hid["tree"].items():
            subs = [(top, s) for s in v] if isinstance(v, dict) else [(top,)]
            for p in subs:
                if p[0] in ("rng", "run", "schema", "phase"):
                    continue
                k2, _ = run(rebuild(ex["snapshot"], PARAMS + USAGE + [p]), deal, visit)
                if k2 == base:
                    fixes.append("/".join(p))
        print("state", deal, visit, "outcome equal:", k[0] == base[0], "chosen pair equal:", k[1:3] == base[1:3],
              "single paths that restore equality:", fixes)
