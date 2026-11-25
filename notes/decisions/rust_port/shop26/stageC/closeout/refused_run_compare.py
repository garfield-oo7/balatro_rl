"""shop26 Stage C close-out: per-game comparison of the refused first C1 evaluation with the official one.

The first C1 evaluation (jobs/shop26c/out/c1/c1_s{1,2,3}) ran on the Stage C training build of jackdaw and the close
refused it (log 23:24:30Z 24 Nov); the rerun on the official wheel (out/c1/official/c1_s{1,2,3}) is the record. This
compares the two results.json files shard by shard: for every result (agent, arm) every stream (rows, events, the
recorder streams, ao_log, ...) as canonical JSON, and for `rows` each game by its deal seed. Only 'identity' (engine
build), 'model' (path) and 'seconds' (wall time) are expected to differ; they are reported, not compared.

    python3 refused_run_compare.py OUT_C1_DIR [--json OUT.json]      # OUT_C1_DIR holds c1_s* and official/c1_s*
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

SKIP = ("identity", "model", "seconds")


def canon(v) -> str:
    return hashlib.sha256(json.dumps(v, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def compare(refused: Path, official: Path) -> dict:
    a, b = json.loads(refused.read_text()), json.loads(official.read_text())
    out = {"refused": str(refused), "official": str(official),
           "sha256": {"refused": hashlib.sha256(refused.read_bytes()).hexdigest(),
                      "official": hashlib.sha256(official.read_bytes()).hexdigest()},
           "top_equal": {k: canon(a.get(k)) == canon(b.get(k)) for k in sorted(set(a) | set(b)) if k != "results"},
           "results": []}
    ra = {(r["agent"], r["arm"]): r for r in a["results"]}
    rb = {(r["agent"], r["arm"]): r for r in b["results"]}
    out["same_cells"] = sorted(ra) == sorted(rb)
    for key in sorted(ra):
        x, y = ra[key], rb[key]
        streams = sorted((set(x) | set(y)) - set(SKIP))
        unequal = [s for s in streams if canon(x.get(s)) != canon(y.get(s))]
        games = {str(g["seed"]): g for g in x["rows"]}
        games_b = {str(g["seed"]): g for g in y["rows"]}
        out["results"].append({
            "cell": "|".join(key), "streams": len(streams), "unequal_streams": unequal,
            "games": len(games), "same_deals": sorted(games) == sorted(games_b),
            "games_unequal": sum(canon(games[s]) != canon(games_b.get(s)) for s in games),
            "blinds_total": [sum(int(g["blinds"]) for g in games.values()), sum(int(g["blinds"]) for g in games_b.values())],
            "wins": [sum(int(g["won"]) for g in games.values()), sum(int(g["won"]) for g in games_b.values())],
            "engine": [x["identity"].get("engine"), y["identity"].get("engine")]})
    return out


def main() -> None:
    root = Path(sys.argv[1])
    report = [compare(root / f"c1_s{k}" / "results.json", root / "official" / f"c1_s{k}" / "results.json") for k in (1, 2, 3)]
    ok = all(r["same_cells"] and
             all(not c["unequal_streams"] and c["same_deals"] and c["games_unequal"] == 0 for c in r["results"])
             for r in report)
    for r in report:
        print(r["refused"], "vs", r["official"])
        print("  top-level fields equal:", r["top_equal"])
        for c in r["results"]:
            print(f"  {c['cell']}: {c['games']} games, streams {c['streams']}, unequal streams {c['unequal_streams']}, "
                  f"games unequal {c['games_unequal']}, blinds {c['blinds_total']}, wins {c['wins']}")
            print(f"    engines: refused {c['engine'][0]} | official {c['engine'][1]}")
    print("IDENTICAL GAMES:", ok)
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps({"identical_games": ok, "shards": report}, indent=1) + "\n")


if __name__ == "__main__":
    main()
