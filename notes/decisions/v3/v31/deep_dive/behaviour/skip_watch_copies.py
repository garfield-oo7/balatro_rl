"""Skip-watch row per copy for v3.1 (and A2 as the reference), with the three flag thresholds of
notes/decisions/v3/skip_watch.md (branch v3-skip-watch). Read-only.

    git show 2312ce1a:scripts/skip_watch.py > /tmp/skip_watch.py     # origin/v3-skip-watch at the time of writing
    cd notes/decisions/v3/v31/deep_dive/behaviour && python3 skip_watch_copies.py /tmp/skip_watch.py

The script's own report() prints pooled figures; the flag rule compares each copy with A2's worst copy, so this
calls its functions on one copy at a time. Flags: late (Antes 5-8) Small-blind skip rate > 52%; late edition tags
whose free joker was never taken > 30%; Ante 8 skips that cannot pay off > 25 per 1,000 games. Also prints the same
edition-tag outcome for Antes 1-4, which the watch does not cover.
"""
import importlib.util
import json
import sys
from collections import Counter

import games as G
from behaviour import write


def load_watch(path):
    spec = importlib.util.spec_from_file_location("skip_watch", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def row(sw, recipe, name, gs):
    late = range(5, 9)
    sk = sum(s["ante"] in late and s["slot"] == "Small" for g in gs for s in g["skips"])
    reach = sk + sum(b["ante"] in late and b["slot"] == "Small" for g in gs for b in g["blinds"])
    outs = [(s, o) for g in gs for s, o in sw.edition_tag_outcomes(g)]
    lo = [o for s, o in outs if s["ante"] in late]
    eo = [o for s, o in outs if s["ante"] < 5]
    a8 = [s for g in gs for s in g["skips"] if s["ante"] == 8]
    dead = [s for s in a8 if (s["slot"] == "Big" and s["tag"] in sw.SHOP_OR_MONEY_TAGS) or s["tag"] == "tag_investment"]
    nt = sum(o["shop"] == "free joker not taken" for o in lo)
    ent = sum(o["shop"] == "free joker not taken" for o in eo)
    r = {"recipe": recipe, "copy": name, "games": len(gs),
         "skips_per_game": round(sum(len(g["skips"]) for g in gs) / len(gs), 2),
         "late_small_skip_rate": round(sk / reach, 3) if reach else None,
         "late_edition_skips": len(lo),
         "late_board_full_share": round(sum(o["board"]["full"] for o in lo) / len(lo), 3) if lo else None,
         "late_edition_not_taken": round(nt / len(lo), 3) if lo else None,
         "ante8_unpayable_per_1000": round(1000 * len(dead) / len(gs), 1),
         "early_edition_skips": len(eo),
         "early_edition_not_taken": round(ent / len(eo), 3) if eo else None,
         "early_outcomes": " | ".join(f"{k}: {c}" for k, c in Counter(o["shop"] for o in eo).most_common())}
    r["flag"] = ",".join(f for f, hit in (
        ("late_small>52%", (r["late_small_skip_rate"] or 0) > 0.52),
        ("late_edition_unused>30%", (r["late_edition_not_taken"] or 0) > 0.30),
        ("ante8_unpayable>25/1000", r["ante8_unpayable_per_1000"] > 25))if hit) or "none"
    return r


def main():
    sw = load_watch(sys.argv[1])
    rows = []
    for recipe, folder in G.FINALS.items():
        res = json.loads((folder / "results.json").read_text())
        allg = []
        for c in res["results"]:
            gs = sw.games(c)
            allg += gs
            rows.append(row(sw, recipe, G.copy_of(c["agent"]), gs))
        rows.append(row(sw, recipe, "pooled", allg))
    write("q5_skip_watch_row", rows)


if __name__ == "__main__":
    main()
