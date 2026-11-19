"""shop26 amendment M1: compare one Linux out with one Mac out of the same fixture arm (spent deals 972010-972029 only).

Usage: compare_platforms.py LINUX_OUT MAC_OUT [--rebuild]
Run from the repo root with PYTHONDONTWRITEBYTECODE=1 and the py-rust023 interpreter.

PASS needs, for every (agent, arm) cell:
- the same cell set on both sides;
- `identity` equal except exactly engine.wheel, engine.wheel_sha256, s26.deps.python, s26.deps.torch;
- every other cell key equal after removing keys named `seconds` or ending in `_seconds` at any depth (`model`, the
  model path, is provenance and only printed); every stream in REQUIRED present on both sides;
- the same checkpoint file names, each file's parsed lines equal after the same removal;
- the same side-file set, each decompressed record equal after the same removal.
It prints coverage counts of the scored paths (AO2 firings scoring at least two candidates, AO26 shadow rows with at
least two candidates, K trades by copier and path). Only fixture deals are allowed. With --rebuild, every valid
sale-funded label group in a Kk cell of MAC_OUT is rebuilt on this machine with shop26_stage_b.sale_reaches_buy.
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, "scripts")

ALLOWED = {("engine", "wheel"), ("engine", "wheel_sha256"), ("s26", "deps", "python"), ("s26", "deps", "torch")}
REQUIRED = ("rows", "events", "hand_events", "blinds", "hands", "game_end", "af_changes", "af_sales", "ao_log",
            "s26_exits", "ao2_log", "k_log", "offers", "lh_log", "offer_log")
FIXTURE = (972010, 972029)


def strip(x):
    if isinstance(x, dict):
        return {k: strip(v) for k, v in x.items() if not (k == "seconds" or k.endswith("_seconds"))}
    if isinstance(x, list):
        return [strip(v) for v in x]
    return x


def diff_paths(a, b, path=()):
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(path + (k,))
            else:
                out += diff_paths(a[k], b[k], path + (k,))
        return out
    return [] if a == b else [path]


def cells(out: Path) -> dict:
    d = json.loads((out / "results.json").read_text())
    res = {}
    for c in d["results"]:
        key = (c["agent"], c["arm"])
        if key in res:
            raise SystemExit(f"{out}: cell {key} twice")
        res[key] = c
    return res


def side_files(out: Path) -> dict:
    return {str(p.relative_to(out)): p for p in sorted((out / "side").rglob("*.json.gz"))}


def main() -> int:
    lin, mac = Path(sys.argv[1]), Path(sys.argv[2])
    fails: list[str] = []
    cl, cm = cells(lin), cells(mac)
    if set(cl) != set(cm):
        fails.append(f"cell sets differ: {sorted(set(cl) ^ set(cm))}")
    cov = {"ao2_scored_2plus": 0, "shadow_2plus": 0, "trades": {}}
    for key in sorted(set(cl) & set(cm)):
        a, b = cl[key], cm[key]
        deals = {int(x["seed"]) for x in a["rows"]} | {int(x["seed"]) for x in b["rows"]}
        if not all(FIXTURE[0] <= d <= FIXTURE[1] for d in deals):
            raise SystemExit(f"{key}: deals outside the fixture range {FIXTURE}")
        bad = [p for p in diff_paths(a["identity"], b["identity"]) if p not in ALLOWED]
        if bad:
            fails.append(f"{key}: identity differs outside the allowed fields: {bad[:5]}")
        for s in REQUIRED:
            if s not in a or s not in b:
                fails.append(f"{key}: stream {s} missing ({'linux' if s not in a else 'mac'})")
        for k in sorted((set(a) | set(b)) - {"identity", "model", "seconds"}):
            if strip(a.get(k)) != strip(b.get(k)):
                fails.append(f"{key}: {k} differs")
        print(f"INFO {key}: model linux {a.get('model')} mac {b.get('model')}; games {len(a['rows'])}")
        for r in a.get("ao2_log", []):
            cov["ao2_scored_2plus"] += int(r.get("kind") == "copier" and int(r.get("n_cands_protected") or 0) >= 2)
        for r in a.get("s26_exits", []):
            n = r.get("ao2_n_cands")
            cov["shadow_2plus"] += int(n not in (None, "") and int(n) >= 2)
        for r in a.get("k_log", []):
            if r.get("outcome") == "trade":
                t = f"{key[1]} {r['buy_key']} {r['path']}"
                cov["trades"][t] = cov["trades"].get(t, 0) + 1
    fl = sorted(p.name for p in (lin / "ckpt").glob("*.jsonl"))
    fm = sorted(p.name for p in (mac / "ckpt").glob("*.jsonl"))
    if fl != fm:
        fails.append(f"checkpoint file sets differ: {sorted(set(fl) ^ set(fm))}")
    for n in sorted(set(fl) & set(fm)):
        la = [strip(json.loads(x)) for x in (lin / "ckpt" / n).read_text().splitlines() if x.strip()]
        lb = [strip(json.loads(x)) for x in (mac / "ckpt" / n).read_text().splitlines() if x.strip()]
        if la != lb:
            fails.append(f"checkpoint {n} differs")
    sl, sm = side_files(lin), side_files(mac)
    if set(sl) != set(sm):
        fails.append(f"side-file sets differ: {sorted(set(sl) ^ set(sm))[:5]}")
    for n in sorted(set(sl) & set(sm)):
        if strip(json.loads(gzip.open(sl[n], "rt").read())) != strip(json.loads(gzip.open(sm[n], "rt").read())):
            fails.append(f"side file {n} differs")
    print(f"INFO checkpoint files {len(fl)}, side files {len(sl)}")
    print("COVERAGE " + json.dumps(cov, sort_keys=True))
    if "--rebuild" in sys.argv:
        import shop26_stage_b as s26
        tried = ok = 0
        for (agent, arm), c in sorted(cm.items()):
            if not arm.startswith("Kk"):
                continue
            flags = dict(c["identity"]["flags"])
            for x in c["k_log"]:
                if x.get("outcome") != "trade" or x.get("path") != "sale":
                    continue
                side = json.loads(gzip.open(mac / "side" / f"{agent}_{arm}" / f"{int(x['seed'])}.json.gz", "rt").read())
                labs = sorted((lab for lab in side["labels"] if int(lab.get("pair_valid", 0)) == 1), key=lambda lab: lab["k_step"])
                if [lab["kind"] for lab in labs] != ["sale", "buy"]:
                    continue
                tried += 1
                try:
                    good = s26.sale_reaches_buy(flags, *labs)
                except Exception as e:  # a rebuild that raises fails, named
                    good = False
                    print(f"REBUILD {agent} {arm} {x['seed']}: {type(e).__name__}: {str(e)[:120]}")
                ok += int(good)
                if not good:
                    fails.append(f"rebuild {agent} {arm} {x['seed']}: Mac labels do not rebuild on this machine")
        print(f"REBUILD tried {tried}, reproduced {ok}")
        if tried == 0:
            print("REBUILD NOT EXERCISED: no valid sale-funded label group in a Mac Kk cell")
    for f in fails:
        print("FAIL " + f)
    print("PASS" if not fails else f"FAILED ({len(fails)})")
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
