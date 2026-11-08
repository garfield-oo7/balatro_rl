"""PROTOTYPE, Stage 0 item (ii): compare out/py_*.json with out/rs_*.json and print the tables for report.md.
    python3 notes/decisions/rust_port/stage0/ii/compare.py > notes/decisions/rust_port/stage0/ii/out/compare.txt"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

OUT = Path(__file__).resolve().parent / "out"
FIELDS = ("hand_type", "chips", "mult", "total", "dollars")


def main() -> None:
    names = [p.stem[3:] for p in sorted(OUT.glob("py_*.json")) if p.stem != "py_hash"]
    manifest = json.loads((OUT / "manifest.json").read_text())
    print("## T1: Scorer (independent) vs Rust NOPEEK board, every combo")
    print("| board | kind | normal | NOPEEK seeds | combos x seeds | fields equal | scoring-stream states equal | combos with rolls | rolls compared | Rust-only streams after the play |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    examples = []
    for name in names:
        py = json.loads((OUT / f"py_{name}.json").read_text())
        rs = json.loads((OUT / f"rs_{name}.json").read_text())
        n_rows = eq_fields = eq_streams = with_rolls = rolls = 0
        extra = Counter()
        mism = []
        for seed, prow in py["t1"]["by_seed"].items():
            rrows = rs["t1"][seed]["rows"]
            assert rs["t1"][seed]["board_rng_after_load"]["streams"] == {}
            for p, r in zip(prow, rrows):
                assert p["combo"] == r["combo"]
                n_rows += 1
                f_ok = all((p[f] == r[f]) for f in FIELDS)
                s_ok = all(r["streams"].get(k) == v for k, v in p["final_streams"].items())
                eq_fields += f_ok
                eq_streams += s_ok
                with_rolls += bool(p["rolls"])
                rolls += len(p["rolls"])
                for k in r["streams"]:
                    if k not in p["final_streams"]:
                        extra[k] += 1
                if not (f_ok and s_ok):
                    mism.append((seed, p["combo"], {f: (p[f], r[f]) for f in FIELDS if p[f] != r[f]},
                                 {k: (v, r["streams"].get(k)) for k, v in p["final_streams"].items() if r["streams"].get(k) != v}))
                if len(p["rolls"]) >= 8 and len(examples) < 40 and seed in ("0", "700001") and len(p["combo"]) == 5:
                    examples.append((name, seed, p, r))
        ex = ", ".join(f"{k} ({v})" for k, v in sorted(extra.items()))
        print(f"| {name} | {py['kind']} | {manifest[name]['normal']} | {len(py['t1']['by_seed'])} | {n_rows} | {eq_fields} | {eq_streams} | {with_rolls} | {rolls} | {ex or '-'} |")
        for m in mism[:5]:
            print("  MISMATCH", name, m)
    print()
    print("## T2: three successive real plays on one board (RNG carried), 42404f6 engine step vs Rust step")
    print("| board | NOPEEK seeds | plays | score fields equal | game dollars after play equal | hand after play equal | full rng.streams equal | rolls in the plays (Python log) |")
    print("|---|---|---|---|---|---|---|---|")
    for name in names:
        py = json.loads((OUT / f"py_{name}.json").read_text())
        rs = json.loads((OUT / f"rs_{name}.json").read_text())
        if not py["t2"]:
            continue
        plays = f_eq = d_eq = h_eq = s_eq = rolls = 0
        for seed, pp in py["t2"].items():
            for p, r in zip(pp, rs["t2"][seed]):
                plays += 1
                ls = p["last_score"]
                f_eq += all(ls[f] == r[f] for f in FIELDS)
                d_eq += p["dollars"] == r["game_dollars"]
                h_eq += p["hand_sort_ids"] == r["hand_sort_ids"]
                s_eq += p["rng"]["streams"] == r["streams"]
                rolls += len(p["rolls"])
                if p["rng"]["streams"] != r["streams"]:
                    ks = set(p["rng"]["streams"]) | set(r["streams"])
                    print("  STREAM DIFF", name, seed, {k: (p["rng"]["streams"].get(k), r["streams"].get(k)) for k in ks
                                                        if p["rng"]["streams"].get(k) != r["streams"].get(k)})
                if not all(ls[f] == r[f] for f in FIELDS):
                    print("  SCORE DIFF", name, seed, ls, {f: r[f] for f in FIELDS})
        print(f"| {name} | {len(py['t2'])} | {plays} | {f_eq} | {d_eq} | {h_eq} | {s_eq} | {rolls} |")
    print()
    print("## P: provenance (live streams and run seed mutated before the build)")
    print("| board | NOPEEK seed | rng section seed-only (dict, and after from_dict) | values copied from live | other sections equal | combos | board predictions changed | copy-mode predictions changed (control) |")
    print("|---|---|---|---|---|---|---|---|")
    for name in names:
        rs = json.loads((OUT / f"rs_{name}.json").read_text())
        for seed, v in rs["provenance"].items():
            print(f"| {name} | {seed} | {v['rng_section_seed_only']} | {len(v['values_copied_from_live'])} | {v['non_rng_sections_equal']} | "
                  f"{v['combos']} | {v['board_predictions_changed']} | {v['copy_mode_predictions_changed']} |")
    print()
    h = json.loads((OUT / "rs_hash.json").read_text())
    py_h = json.loads((OUT / "py_hash.json").read_text()) if (OUT / "py_hash.json").exists() else None
    print(f"## H: hashed_seed: copy == Rust for {h['equal']} of {h['n']} seed strings")
    if py_h:
        same = sum(py_h[r["seed"]] == r["rust_hex"] for r in h["rows"])
        print(f"   42404f6 pseudohash == Rust for {same} of {h['n']}")
    for r in h["rows"][:3] + h["rows"][1000:1003]:
        print(f"   {r['seed']}: Rust {r['rust_hex']}  copy {r['copy_hex']}")
    print()
    print("## Side by side: rolls of a few 5-card plays (Python log; Rust events and stream states)")
    shown = set()
    for name, seed, p, r in examples:
        if (name, seed) in shown:
            continue
        shown.add((name, seed))
        print(f"### {name}, NOPEEK{seed}, combo {p['combo']}: Python total {p['total']} dollars {p['dollars']}; Rust total {r['total']} dollars {r['dollars']}")
        thr = {"lucky_mult": 5, "lucky_money": 15, "bloodstone": 2, "space": 4, "business": 2, "parking": 2, "8ball": 4, "glass": 4}
        normal = manifest[name]["normal"]
        print("| # | key | Python roll | fires (roll < normal/odds) | stream state after (Python) |")
        print("|---|---|---|---|---|")
        for i, (k, v, s) in enumerate(p["rolls"]):
            fires = ("-" if k == "misprint" else str(v < normal / thr[k])) if k in thr or k == "misprint" else "?"
            print(f"| {i} | {k} | {v} | {fires} | {s} |")
        rs_ev = [e for e in r["events"] if e["kind"] in ("card", "joker", "held") and (e["mult"] or e["x_mult"] or e["dollars"])]
        print("Rust events (kind, card sort id, mult, x_mult, dollars): " + "; ".join(
            f"{e['kind']} {e['card']} m={e['mult']} x={e['x_mult']} $={e['dollars']}" for e in rs_ev))
        print("Rust stream states after the play, Python's keys: " + ", ".join(
            f"{k}={r['streams'].get(k)} ({'=' if r['streams'].get(k) == s else '!='})" for k, s in p["final_streams"].items()))
        print()


if __name__ == "__main__":
    main()
