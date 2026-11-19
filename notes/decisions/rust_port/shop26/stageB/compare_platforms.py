"""shop26 amendment M1: qualify one fixture arm across machines (spent deals 972010-972029 only).

Usage (repo root, PYTHONDONTWRITEBYTECODE=1, the py-rust023 interpreter):
    compare_platforms.py ARM LINUX_OUT MAC_OUT

Order (Sol M1 r2):
1. Manifests only, before any result file is opened: both name exactly ARM, the three lineages, `--chunks 4`, no
   offer log, the pinned fixture list (file sha256 FIXTURE_SHA) with equal parsed-list digests, and identity digests
   equal to their own platform's committed expectation file (each file's sha256 pinned below).
2. Inventory, per side: results header (n 60, the manifest's list digest), the exact cell set, each cell's 20 deals
   once, the 12 checkpoint shards with 60 unique lines covering the list, and the exact side-file set implied by the
   rows (a side record for each game with recorder rows or labels, its snapshot and label counts equal to the row's).
3. Identity: every cell's and every checkpoint line's `identity` hashes to its own platform's expected digest; across
   machines the identities differ in exactly the four allowed paths, and each side holds its platform's pinned values.
4. Equality: the results header, every cell key (key sets explicit, a missing key differs from null) and every stream,
   each checkpoint line (minus `identity`) and each decompressed side record, after removing only the timer keys in
   TIMERS. `model` (path) is provenance and printed.
5. Coverage (Linux side, after equality): AO2 live firings scored on two or more candidates without a scorer failure,
   AO26 shadow rows likewise, executed K trades by copier and path, and ranked K trades with two or more scored trades.
6. Rebuild (Kk arms): every K trade's label group is checked by `shop26_readout.trade_labels`; every valid sale-funded
   group of the Mac out is rebuilt on this machine with `shop26_stage_b.sale_reaches_buy` and must reproduce the buy
   decision. A malformed group or a failed rebuild FAILs; zero rebuilt groups is reported as missing coverage.
Prints PASS or FAILED, then one `RESULT {json}` line with the coverage.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, "scripts")

LINEAGES = ("shop13c_s1+ov2", "shop13c_s2+ov2", "shop13c_s3+ov2")
DEALS = list(range(972010, 972030))
FIXTURE = Path("notes/decisions/rust_port/shop26/stageB/lists/fixture_972010_972029.txt")
FIXTURE_SHA = "6672b08ea565a7557588324e76d9e78d09315b6eded3d2ae938dfc23d29ea146"
EXPECT = {"linux": (Path("notes/decisions/rust_port/shop26/expected_identity.json"),
                    "28c8713d566e2826727fdcbc7d9f218a2f087a6809f0fd2aa163eac0e6d6e593"),
          "mac": (Path("notes/decisions/rust_port/shop26/expected_identity_mac.json"),
                  "1711e0a4baa47e348b233217095203ccb71f9ace0cf81da89175682c4b11f5b4")}
ALLOWED = {("engine", "wheel"): ("engine", "wheel"), ("engine", "wheel_sha256"): ("engine", "wheel_sha256"),
           ("s26", "deps", "python"): ("deps", "python"), ("s26", "deps", "torch"): ("deps", "torch")}
TIMERS = {"seconds", "decision_seconds", "valuation_seconds", "rao_seconds", "rb_seconds"}
REQUIRED = ("rows", "events", "hand_events", "blinds", "hands", "game_end", "af_changes", "af_sales", "ao_log",
            "s26_exits", "ao2_log", "k_log", "offers", "lh_log")
CHUNKS = 4
SCORED = {"changed", "margin_refused", "baseline_best"}
FAILS: list[str] = []


def fail(msg: str) -> None:
    FAILS.append(msg)


def strip(x):
    if isinstance(x, dict):
        return {k: strip(v) for k, v in x.items() if k not in TIMERS}
    if isinstance(x, list):
        return [strip(v) for v in x]
    return x


def diff_paths(a, b, path=()):
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            out += [path + (k,)] if (k in a) != (k in b) else diff_paths(a[k], b[k], path + (k,))
        return out
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [p for i, (x, y) in enumerate(zip(a, b)) for p in diff_paths(x, y, path + (i,))]
    if isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b):
        return []                                   # NaN in a record equals NaN in the other (json keeps NaN)
    return [] if (type(a) is type(b) and a == b) else [path]


def get(d, path):
    for k in path:
        d = d[k]
    return d


def ident_sha(ident: dict) -> str:
    return hashlib.sha256(json.dumps(ident, sort_keys=True).encode()).hexdigest()


def main() -> int:
    arm, outs = sys.argv[1], {"linux": Path(sys.argv[2]), "mac": Path(sys.argv[3])}
    fx = FIXTURE.read_bytes()
    if hashlib.sha256(fx).hexdigest() != FIXTURE_SHA:
        raise SystemExit("fixture list sha256 off its pin")
    want_keys = {f"{a}|{arm}" for a in LINEAGES}
    exp = {}
    for side, (p, sha) in EXPECT.items():
        if hashlib.sha256(p.read_bytes()).hexdigest() != sha:
            raise SystemExit(f"{p}: sha256 off its pin")
        exp[side] = json.loads(p.read_text())
    # 1. manifests only
    lists = {}
    for side, o in outs.items():
        m = json.loads((o / "manifest.json").read_text())
        print(f"MANIFEST {side} " + json.dumps(m, sort_keys=True))
        if m.get("arms") != [arm] or m.get("agents") != list(LINEAGES) or m.get("chunks") != CHUNKS \
                or m.get("offer_log") is not False or m["deals"].get("file_sha256") != FIXTURE_SHA:
            raise SystemExit(f"{side}: manifest off the fixture launch (arm, agents, chunks, offer log or list)")
        if set(m["identities"]) != want_keys or any(exp[side]["identities"].get(k) != v for k, v in m["identities"].items()):
            raise SystemExit(f"{side}: manifest identities differ from the {side} expectation")
        lists[side] = m["deals"]["list_sha256"]
    if lists["linux"] != lists["mac"]:
        raise SystemExit("the two manifests' parsed-list digests differ")
    # 2-3. inventory and identity, per side
    res, ck, sides = {}, {}, {}
    for side, o in outs.items():
        d = json.loads((o / "results.json").read_text())
        if d.get("n") != 60 or d.get("deal_list_sha256") != lists[side]:
            fail(f"{side}: results header n {d.get('n')} or list digest off the manifest")
        cells = {}
        for c in d["results"]:
            key = (c["agent"], c["arm"])
            if key in cells:
                fail(f"{side}: cell {key} twice")
            cells[key] = c
        if set(cells) != {(a, arm) for a in LINEAGES}:
            fail(f"{side}: cell set {sorted(cells)}")
        for (a, _), c in cells.items():
            seeds = [int(x["seed"]) for x in c["rows"]]
            if sorted(seeds) != DEALS:
                fail(f"{side} {a}: deals are not exactly 972010-972029 once each")
            if ident_sha(c["identity"]) != exp[side]["identities"][f"{a}|{arm}"]:
                fail(f"{side} {a}: cell identity does not hash to the {side} expectation")
            for s in REQUIRED:
                if not isinstance(c.get(s), list):
                    fail(f"{side} {a}: stream {s} missing or not a list")
            if c.get("offer_log") is not False:
                fail(f"{side} {a}: offer_log flag {c.get('offer_log')!r}")
        res[side] = (d, cells)
        names = {f"{a}_{arm}_part{k}of{CHUNKS}.jsonl" for a in LINEAGES for k in range(CHUNKS)}
        have = {p.name for p in (o / "ckpt").glob("*.jsonl")}
        if have != names:
            fail(f"{side}: checkpoint shards {sorted(have ^ names)}")
        lines = {}
        for n in sorted(have & names):
            for x in (o / "ckpt" / n).read_text().splitlines():
                if not x.strip():
                    continue
                r = json.loads(x)
                key = (n.split(f"_{arm}_")[0], int(r["row"]["seed"]))
                if key in lines:
                    fail(f"{side}: checkpoint line {key} twice")
                if ident_sha(r.get("identity", {})) != exp[side]["identities"][f"{key[0]}|{arm}"]:
                    fail(f"{side} {key}: checkpoint identity does not hash to the {side} expectation")
                lines[key] = (n, r)
        if set(lines) != {(a, x) for a in LINEAGES for x in DEALS}:
            fail(f"{side}: checkpoint lines do not cover the list exactly")
        ck[side] = lines
        want_side = {}
        for (a, _), c in cells.items():
            for x in c["rows"]:
                if int(x.get("s26_exits_n", 0)) or int(x.get("k_labels", 0)):
                    want_side[f"side/{a}_{arm}/{int(x['seed'])}.json.gz"] = (int(x["s26_exits_n"]), int(x.get("k_labels", 0)))
        got = {str(p.relative_to(o)): p for p in (o / "side").rglob("*.json.gz")} if (o / "side").exists() else {}
        if set(got) != set(want_side):
            fail(f"{side}: side files {sorted(set(got) ^ set(want_side))[:5]}")
        recs = {}
        for n in sorted(set(got) & set(want_side)):
            r = json.loads(gzip.open(got[n], "rt").read())
            if (len(r.get("snapshots", [])), len(r.get("labels", []))) != want_side[n]:
                fail(f"{side} {n}: snapshot or label count off the row")
            recs[n] = r
        sides[side] = recs
    if FAILS:
        return report({})
    (dl, cl), (dm, cm) = res["linux"], res["mac"]
    for p in diff_paths(strip({k: v for k, v in dl.items() if k != "results"}),
                        strip({k: v for k, v in dm.items() if k != "results"})):
        fail(f"results header differs at {p}")
    for key in sorted(cl):
        a, b = cl[key], cm[key]
        for p in diff_paths(a["identity"], b["identity"]):
            if p not in ALLOWED:
                fail(f"{key}: identity differs at {p} (not an allowed field)")
        for p, ep in ALLOWED.items():
            if get(a["identity"], p) != get(exp["linux"], ep) or get(b["identity"], p) != get(exp["mac"], ep):
                fail(f"{key}: identity {p} off its platform's pinned value")
        rest = lambda c: strip({k: v for k, v in c.items() if k not in ("identity", "model")})  # noqa: E731
        for p in diff_paths(rest(a), rest(b))[:5]:
            fail(f"{key}: differs at {p}")
        print(f"INFO {key}: model linux {a.get('model')} mac {b.get('model')}")
    for key in sorted(ck["linux"]):
        ra, rb = ck["linux"][key][1], ck["mac"][key][1]
        if diff_paths(strip({k: v for k, v in ra.items() if k != "identity"}),
                      strip({k: v for k, v in rb.items() if k != "identity"})):
            fail(f"checkpoint line {key} differs")
        if ck["linux"][key][0] != ck["mac"][key][0]:
            fail(f"checkpoint line {key} in another shard")
    for n in sorted(sides["linux"]):
        if diff_paths(strip(sides["linux"][n]), strip(sides["mac"][n])):
            fail(f"side record {n} differs")
    cov = {"arm": arm, "ao2_live_scored": 0, "shadow_scored": 0, "trades": {}, "ranked_scored_trades": 0,
           "rebuild_tried": 0, "rebuild_ok": 0}
    for key, c in sorted(cl.items()):
        for r in c["ao2_log"]:
            cov["ao2_live_scored"] += int(r.get("kind") == "copier" and int(r.get("n_cands_protected") or 0) >= 2
                                          and r.get("status") in SCORED and not r.get("unsupported"))
        for r in c["s26_exits"]:
            n = r.get("ao2_n_cands")
            cov["shadow_scored"] += int(n not in (None, "") and int(n) >= 2 and r.get("ao2_status") in SCORED
                                       and not r.get("ao2_unsupported"))
        for r in c["k_log"]:
            if r.get("outcome") == "trade":
                t = f"{r['buy_key']} {r['path']}"
                cov["trades"][t] = cov["trades"].get(t, 0) + 1
                nums = [s for s in str(r.get("scores", "")).split() if s != "-"]
                cov["ranked_scored_trades"] += int(int(r.get("n_trades", 0)) >= 2 and len(nums) >= 2)
    if arm.startswith("Kk"):
        import shop26_readout as ro
        import shop26_stage_b as s26
        mac = outs["mac"]
        for (a, _), c in sorted(cm.items()):
            rows = {int(x["seed"]): x for x in c["rows"]}
            flags = dict(c["identity"]["flags"])
            for x in c["k_log"]:
                deal = int(x["seed"])
                try:
                    labs = ro.trade_labels(str(mac), a, arm, deal, rows[deal], x)
                except SystemExit as e:
                    fail(f"mac {a} {deal}: label group malformed: {e}")
                    continue
                if x.get("outcome") != "trade" or x.get("path") != "sale" or not labs:
                    continue
                cov["rebuild_tried"] += 1
                try:
                    good = s26.sale_reaches_buy(flags, *labs)
                except Exception as e:  # noqa: BLE001 (a rebuild that raises fails, named)
                    good = False
                    print(f"REBUILD {a} {deal}: {type(e).__name__}: {str(e)[:120]}")
                cov["rebuild_ok"] += int(good)
                if not good:
                    fail(f"rebuild mac {a} {deal}: the Mac labels do not rebuild on this machine")
    return report(cov)


def report(cov: dict) -> int:
    for f in FAILS:
        print("FAIL " + f)
    print("PASS" if not FAILS else f"FAILED ({len(FAILS)})")
    print("RESULT " + json.dumps({"pass": not FAILS, "coverage": cov}, sort_keys=True))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    raise SystemExit(main())
