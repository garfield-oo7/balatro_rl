"""Stage 3 step 2: counts against the step-2 targets, the seed check, and the manifest (sha256 per file).

Reads the step-2 output under ROOT (default /tmp/jru): stage3_visits/<tag>/s<seed>.jsonl.gz, stage3_teach/<name>/,
stage3_fixtures/*.jsonl.gz, stage3_tables/tables_py.json. Every record seed, every snapshot's `run.seed` and
`rng.seed`, and every teacher/label game seed must lie in the Stage 3 block (790001-799999, decision 9) and outside the
panel (100000-100299) and pilot (200000-200029). Writes MANIFEST.json (counts, seeds, sha256) to the given path.
Usage: manifest.py OUT.json [ROOT] [--control]   (--control: plants a panel seed in memory; the check must fail)"""
from __future__ import annotations

import gzip
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

BLOCK = (790001, 799999)
STEEL_STONE = {"j_steel_joker", "j_stone"}


def forbidden(s: int) -> bool:
    return 100000 <= s <= 100299 or 200000 <= s <= 200029


def seed_ok(s) -> bool:
    try:
        s = int(str(s))
    except ValueError:
        return False
    return BLOCK[0] <= s <= BLOCK[1] and not forbidden(s)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def lines(p):
    with gzip.open(p, "rt") as f:
        for ln in f:
            yield json.loads(ln)


def snap_seeds(snap) -> list:
    return [snap["run"]["seed"], snap["rng"]["seed"]]


def main():
    out = Path(sys.argv[1])
    root = Path(sys.argv[2]) if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else Path("/tmp/jru")
    control = "--control" in sys.argv
    bad_seeds: list = []
    files = {}
    counts: dict = {}
    # ---- 2.1 shop visits
    per = defaultdict(Counter)
    rules = defaultdict(Counter)
    tarot = Counter()
    seeds = defaultdict(list)
    for p in sorted((root / "stage3_visits").glob("*/s*.jsonl.gz")):
        tag = p.parent.name
        files[f"stage3_visits/{tag}/{p.name}"] = sha(p)
        c = per[tag]
        for r in lines(p):
            s = r.get("seed")
            if control and c["games"] == 0:
                s = 100001
            if not seed_ok(s):
                bad_seeds.append((tag, p.name, "record", s))
            for snap in [r.get("snap")] if r.get("snap") else []:
                for x in snap_seeds(snap):
                    if not seed_ok(x):
                        bad_seeds.append((tag, p.name, "snap", x))
            if r["kind"] == "end":
                c["games"] += 1
                c["visits"] += r["row"]["shop_visits"]
                c["blinds"] += r["row"]["blinds"]
                seeds[tag].append(r["seed"])
            elif r["kind"] == "cashout":
                c["cashouts"] += 1
            elif r["kind"] == "decision":
                c["decisions"] += 1
                rules[tag][r.get("rule") or r.get("via")] += 1
                c["passives_calls"] += len(r.get("passives") or [])
                c["boards"] += len(r.get("boards") or [])
                c["valuations"] += len(r.get("valuations") or [])
                c["seq_records"] += len(r.get("seq") or [])
                c["pack_estimates"] += len(r.get("pack_estimates") or [])
                c["swap_sell"] += r.get("rule") == "swap_sell"
                held = {j["center_key"] for j in r["pyview"]["areas"]["jokers"]}
                for e in r.get("deck") or []:
                    if e["op"] == "value":
                        c["deck_values"] += 1
                    elif e["op"] == "arcana_estimate":
                        c["arcana_estimates"] += 1
                    elif e["op"] == "apply_tarot":
                        c["tarot_applies"] += 1
                        tarot[e["key"]] += 1
                        if e["result"] is not None:
                            c["tarot_valuations"] += 1
                            if "j_fortune_teller" in held:
                                c["tarot_valuations_fortune_teller_held"] += 1
                            if e["key"] in ("c_chariot", "c_tower") and held & STEEL_STONE:
                                c["chariot_tower_with_steel_stone"] += 1
                if r.get("rule") == "tarot_pick":
                    c["tarot_picks"] += 1
    counts["visits"] = {t: dict(c) for t, c in sorted(per.items())}
    counts["rules"] = {t: dict(c) for t, c in sorted(rules.items())}
    counts["tarot_apply_keys"] = dict(tarot)
    counts["visit_seeds"] = {t: [min(s), max(s), len(s)] for t, s in sorted(seeds.items())}
    # ---- 2.3 teachers and labels
    teach = {}
    for d in sorted((root / "stage3_teach").glob("*")):
        gs = sorted(d.glob("game_*.npz"))
        ss = [int(g.stem.split("_")[1]) for g in gs]
        for s in ss:
            if not seed_ok(s):
                bad_seeds.append((d.name, "game", s))
        for f in sorted(d.iterdir()):
            files[f"stage3_teach/{d.name}/{f.name}"] = sha(f)
        teach[d.name] = {"games": len(gs), "seeds": [min(ss), max(ss)] if ss else None}
    counts["teach"] = teach
    # ---- 2.4 fixtures and the tables
    fx = {}
    for p in sorted((root / "stage3_fixtures").glob("*.jsonl.gz")):
        files[f"stage3_fixtures/{p.name}"] = sha(p)
        n = 0
        for r in lines(p):
            n += 1
            for k in ("base", "start", "final"):
                if k in r:
                    for x in snap_seeds(r[k]):
                        if not seed_ok(x):
                            bad_seeds.append((p.name, k, x))
        fx[p.name] = n
    counts["fixtures"] = fx
    t = root / "stage3_tables" / "tables_py.json"
    if t.exists():
        files["stage3_tables/tables_py.json"] = sha(t)
    man = {"block": BLOCK, "bad_seeds": bad_seeds[:50], "n_bad_seeds": len(bad_seeds), "counts": counts, "sha256": files}
    if not control:
        out.write_text(json.dumps(man, indent=1, sort_keys=True))
    tot = Counter()
    for c in per.values():
        tot.update(c)
    print(json.dumps({"bad_seeds": len(bad_seeds), "totals": dict(tot), "teach": teach, "fixtures": fx}, sort_keys=True))
    if bad_seeds:
        raise SystemExit(f"seed check failed: {bad_seeds[:5]}")


if __name__ == "__main__":
    main()
