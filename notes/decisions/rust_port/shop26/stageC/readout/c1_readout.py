"""shop26 Stage C C1 readouts (frozen prereg `notes/decisions/rust_port/shop26/stageC_prereg.md` 5.1, 5.3, 5.4; plan
`shop26_plan.md` section 4 "Readouts per copy" items 3, 5 and 6). Read-only: it reads panel results, training-layer
logs and probe outputs, and writes a JSON and a text table. It never plays a game and does not apply the route of 5.1;
the run thread applies it from these lines and the cohort receipt.

Data shape: `cells` = {(arm, lineage): cell}, arm in P / O / OT from the run prefix (`shop26_stage_c.C1_RUNS`), lineage
"s1".."s3"; a cell = {"agent", "rows": {deal: game row}, and the stream lists c_acq ... c_packs}, the union of every
shard of that copy (a (cell, deal) seen twice is refused). Every readout is a function of `cells`.

    python notes/decisions/rust_port/shop26/stageC/readout/c1_readout.py --results R1.json[.gz] [R2 ...] \\
        [--jl-root DIR] [--probes P.json ...] [--out OUT.json]
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import re
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[6] / "scripts"))
import shop26_stage_c as sc  # noqa: E402

BP, BS = "j_blueprint", "j_brainstorm"
ARMS = ("P", "O", "OT")
LINEAGES = ("s1", "s2", "s3")
STREAMS = ("c_acq", "c_sales", "c_removed", "c_entries", "c_opp", "c_visits", "c_packs")
FATES = ("bought", "lost_reroll", "lost_exit", "lost_other", "game_end")
TRACE = ("reached_live", "reached_not_live", "sold_first", "forced_first", "game_ended_first")
CONTRASTS = (("O", "P"), ("OT", "P"), ("OT", "O"))
BOOT_SEED, BOOT_N, BOOT_CHUNK = 20261125, 10_000, 500
Z95 = 1.959963984540054
HEADER = ("shop26 Stage C C1 readouts per frozen prereg 5.1 (mechanism), 5.3 (fixed sample, opportunity) and 5.4 "
          "(blinds). The ordered route of 5.1 is applied by the run thread from these lines and the cohort receipt; "
          "the authoritative (no collapse) line is the cohort receipt's.")
GAMES_RULE = ("(games) per lineage: Blueprint acquisitions (buy + pick) per 1,000 games > matched P's AND live Blueprint "
              "blind entries per 1,000 games > matched P's (both strict); the arm line passes only when all three "
              "lineages s1-s3 are present and each passes")


# ------------------------------------------------------------------------------------------------ loading
def arm_lineage(agent: str) -> tuple[str, str]:
    """`shop26cot_s2+ov2` -> ("OT", "s2"): the run is everything before `_s`, so `shop26co` never swallows `shop26cot`."""
    run, m = agent.split("_s")[0], re.search(r"_s(\d+)", agent)
    if run not in sc.C1_RUNS or m is None:
        raise SystemExit(f"c1_readout: {agent} is not a C1 copy (runs {sorted(sc.C1_RUNS)})")
    return sc.C1_RUNS[run][0], f"s{m.group(1)}"


ROW_FIELDS = ("seed", "blinds", "won", "c_blinds_end", "c_bp_acquired", "c_bp_entries", "c_bp_live_entries")


def add_shard(cells: dict[tuple[str, str], dict], path: str, doc: dict) -> None:
    """Add one results document's cells to `cells`, keeping only the row fields and streams the readouts use (the
    sale's `board` snapshot is dropped); refuses a (cell, deal) seen twice and any evaluation arm but AO1C."""
    for r in doc["results"]:
        if r["arm"] != "AO1C":
            raise SystemExit(f"c1_readout: {path} {r['agent']} is evaluated under {r['arm']}, not AO1C")
        key = arm_lineage(r["agent"])
        cell = cells.setdefault(key, {"agent": r["agent"], "rows": {}, **{s: [] for s in STREAMS}})
        if cell["agent"] != r["agent"]:
            raise SystemExit(f"c1_readout: {key} holds two agents, {cell['agent']} and {r['agent']}")
        for row in r["rows"]:
            d = int(row["seed"])
            if d in cell["rows"]:
                raise SystemExit(f"c1_readout: {r['agent']} plays deal {d} twice ({path})")
            cell["rows"][d] = {f: row[f] for f in ROW_FIELDS if f in row}
        for s in STREAMS:
            cell[s].extend({k: v for k, v in x.items() if k != "board"} for x in r.get(s) or [])


def build_cells(docs: list[tuple[str, dict]]) -> dict[tuple[str, str], dict]:
    """The union of every shard's cells (`add_shard` on each)."""
    cells: dict[tuple[str, str], dict] = {}
    for path, doc in docs:
        add_shard(cells, path, doc)
    return cells


def read_json(path: str) -> dict:
    raw = Path(path).read_bytes()
    return json.loads(gzip.decompress(raw) if path.endswith(".gz") else raw)


# ------------------------------------------------------------------------------------------------ helpers
def per_k(count: int, games: int) -> float | None:
    return None if games == 0 else round(1000 * count / games, 3)


def share(num: int, den: int) -> float | None:
    return None if den == 0 else round(num / den, 6)


def wilson(k: int, n: int, z: float = Z95) -> list[float] | None:
    if n == 0:
        return None
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(max(0.0, centre - half), 6), round(min(1.0, centre + half), 6)]


def ids(v) -> list[str]:
    return str(v).split() if v not in (None, "") else []


def ordered(cells: dict) -> list[tuple[tuple[str, str], dict]]:
    return sorted(cells.items(), key=lambda kv: (ARMS.index(kv[0][0]), kv[0][1]))


def bp_acq(cell: dict) -> list[dict]:
    return [a for a in cell["c_acq"] if a["key"] == BP and a["how"] in ("buy", "pick")]


def coverage(cells: dict) -> dict:
    """Each copy's deals inside each fixed block (prereg 5.3) and outside them; `fixed_sample` when all nine copies
    hold exactly the 2,000 block deals."""
    want = set().union(*(range(lo, hi + 1) for lo, hi in sc.C1_BLOCKS))
    out, ok = {}, True
    for a in ARMS:
        for k in LINEAGES:
            got = set(cells.get((a, k), {}).get("rows", {}))
            out[f"{a}|{k}"] = {**{f"{lo}-{hi}": len(got & set(range(lo, hi + 1))) for lo, hi in sc.C1_BLOCKS},
                               "outside": len(got - want)}
            ok &= got == want
    return {"copies": out, "fixed_sample": ok}


# ------------------------------------------------------------------------------------------------ 1. per copy
def copy_readout(cell: dict) -> dict:
    rows = list(cell["rows"].values())
    g = len(rows)
    out = {"agent": cell["agent"], "games": g, "mean_blinds": share(sum(int(r["blinds"]) for r in rows), g),
           "wins": sum(int(r["won"]) for r in rows)}
    for key in (BP, BS):
        acq = [a for a in cell["c_acq"] if a["key"] == key and a["how"] in ("buy", "pick")]
        ent = [e for e in cell["c_entries"] if e["key"] == key]
        live = sum(int(e["live"]) for e in ent)
        out[key[2:]] = {"acq": len(acq), "buy": sum(a["how"] == "buy" for a in acq),
                        "pick": sum(a["how"] == "pick" for a in acq), "acq_per_1k": per_k(len(acq), g),
                        "entries": len(ent), "entries_per_1k": per_k(len(ent), g), "live_entries": live,
                        "live_per_1k": per_k(live, g)}
    b = out["blueprint"]
    sums = {f: sum(int(r.get(f, 0)) for r in rows) for f in ("c_bp_acquired", "c_bp_entries", "c_bp_live_entries")}
    out["reconcile_ok"] = (sums["c_bp_acquired"], sums["c_bp_entries"], sums["c_bp_live_entries"]) == \
        (b["acq"], b["entries"], b["live_entries"])
    return out


# ------------------------------------------------------------------------------------------------ 2. (games)
def games_line(cells: dict) -> dict:
    out = {"rule": GAMES_RULE}
    for cand in ("O", "OT"):
        lin = {}
        for k in LINEAGES:
            if (cand, k) not in cells or ("P", k) not in cells:
                lin[k] = {"present": False, "pass": False}
                continue
            c, p = copy_readout(cells[(cand, k)]), copy_readout(cells[("P", k)])
            more = {f: Fraction(c["blueprint"][f], c["games"]) > Fraction(p["blueprint"][f], p["games"])
                    for f in ("acq", "live_entries")}
            lin[k] = {"present": True, "acq_per_1k": c["blueprint"]["acq_per_1k"],
                      "p_acq_per_1k": p["blueprint"]["acq_per_1k"], "live_per_1k": c["blueprint"]["live_per_1k"],
                      "p_live_per_1k": p["blueprint"]["live_per_1k"], "acq_more": more["acq"],
                      "live_more": more["live_entries"], "pass": more["acq"] and more["live_entries"]}
        complete = all(v["present"] for v in lin.values())
        out[cand] = {"lineages": lin, "arm": "INCOMPLETE" if not complete else
                     "PASS" if all(v["pass"] for v in lin.values()) else "FAIL"}
    return out


# ------------------------------------------------------------------------------------------------ 3. (kept)
def kept_line(cells: dict, arm: str) -> dict:
    """Prereg 5.1 (kept), Blueprint only, pooled over the arm's copies; classes from the frozen `classify_window`."""
    cls, ent, at_sale = [], [], []
    for (a, _), cell in ordered(cells):
        if a != arm:
            continue
        ends = {d: int(r["c_blinds_end"]) for d, r in cell["rows"].items()}
        mine = [c for c in sc.classify_window(cell["c_acq"], cell["c_removed"], ends) if c["key"] == BP]
        cls += mine
        # the sale snapshot of a sold_within copier, joined within this copy at its removal step (sort ids repeat
        # across games, and the same (deal, sort id) can occur in another copy of the arm)
        gone = {(int(r["seed"]), int(r["sid"])): int(r["step"]) for r in cell["c_removed"] if r["how"] == "sold"}
        sales = {(int(s["seed"]), int(s["sid"]), int(s["step"])): s for s in cell["c_sales"]}
        at_sale += [sales.get((int(c["seed"]), int(c["sid"]), gone.get((int(c["seed"]), int(c["sid"])), -1)))
                    for c in mine if c["class"] == "sold_within"]
        ent += [e for e in cell["c_entries"] if e["key"] == BP]
    n, count = len(cls), Counter(c["class"] for c in cls)
    sold = count["sold_within"]
    live = sum(int(e["live"]) for e in ent)
    found = [s for s in at_sale if s is not None]
    sold_ok, live_ok = 4 * sold <= n, len(ent) > 0 and 2 * live >= len(ent)
    return {"arm": arm, "copies": sum(a == arm for a, _ in cells), "acq": n,
            "classes": {k: count[k] for k in ("sold_within", "forced_within", "ended_within", "kept")},
            "observed": sum(c["observed"] for c in cls), "observed_share": share(sum(c["observed"] for c in cls), n),
            "sold_within_share": share(sold, n), "sold_line": sold_ok,
            "entries": len(ent), "live_entries": live, "live_share": share(live, len(ent)), "live_line": live_ok,
            "verdict": "HOLD: under 30" if n < 30 else "PASS" if sold_ok and live_ok else "FAIL",
            "sales": {"sold_within": sold, "with_sale_row": len(found),
                      "ao1_live": sum(int(s["ao1_live"]) for s in found), "live": sum(int(s["live"]) for s in found),
                      "ao1_live_share": share(sum(int(s["ao1_live"]) for s in found), len(found)),
                      "live_share": share(sum(int(s["live"]) for s in found), len(found)),
                      "target_keys": dict(Counter(str(s["target_key"]) for s in found).most_common()),
                      "ao1_target_keys": dict(Counter(str(s["ao1_target_key"]) for s in found).most_common())}}


# ------------------------------------------------------------------------------------------------ 4. Blueprint trace
def trace(cell: dict) -> dict:
    """Plan readout 6: each Blueprint acquisition followed by (deal, sort id) to its next blind entry after the buy or
    pick. An entry row lists the copiers on the board after the select, so a removal never shares an entry's step."""
    ent, rem = {}, {}
    for e in cell["c_entries"]:
        ent.setdefault((int(e["seed"]), int(e["sid"])), []).append(e)
    for r in cell["c_removed"]:
        rem.setdefault((int(r["seed"]), int(r["sid"])), []).append(r)
    out = Counter({k: 0 for k in TRACE})
    for a in bp_acq(cell):
        key, step = (int(a["seed"]), int(a["sid"])), int(a["step"])
        e = min((x for x in ent.get(key, []) if int(x["step"]) > step), key=lambda x: int(x["step"]), default=None)
        r = min((x for x in rem.get(key, []) if int(x["step"]) > step), key=lambda x: int(x["step"]), default=None)
        if e is not None and (r is None or int(e["step"]) < int(r["step"])):
            out["reached_live" if int(e["live"]) else "reached_not_live"] += 1
        elif r is not None:
            out["sold_first" if r["how"] == "sold" else "forced_first"] += 1
        else:
            out["game_ended_first"] += 1
    return dict(out)


# ------------------------------------------------------------------------------------------------ 5. opportunity
def opportunity_copy(cell: dict) -> dict:
    opp = cell["c_opp"]
    fates = Counter(str(o["fate"]) for o in opp)
    v = cell["c_visits"]
    return {"opportunities": len(opp), "deals_with_two": sum(n > 1 for n in Counter(int(o["seed"]) for o in opp).values()),
            "fates": {f: fates[f] for f in FATES} | {f: n for f, n in fates.items() if f not in FATES},
            "bought": fates["bought"], "buy_share": share(fates["bought"], len(opp)),
            "wilson95": wilson(fates["bought"], len(opp)),
            "visits_seen": len(v), "visits_eligible": sum(bool(ids(x["eligible_sids"])) for x in v),
            "visits_bought": sum(bool(ids(x["bought_sids"])) for x in v),
            "pack_shown": len(cell["c_packs"]), "pack_picked": sum(int(p["picked"]) for p in cell["c_packs"])}


def opportunity(cells: dict) -> dict:
    copies = {f"{a}|{k}": opportunity_copy(c) for (a, k), c in ordered(cells)}
    arms = {}
    for a in ARMS:
        mine = {k.split("|")[1]: v for k, v in copies.items() if k.startswith(f"{a}|")}
        if not mine:
            continue
        tot = {f: sum(v[f] for v in mine.values()) for f in ("opportunities", "bought", "visits_seen",
                                                            "visits_eligible", "visits_bought", "pack_shown",
                                                            "pack_picked")}
        fates = Counter()
        for v in mine.values():
            fates.update(v["fates"])
        n = tot["opportunities"]
        arms[a] = {**tot, "fates": dict(fates), "buy_share": share(tot["bought"], n), "wilson95": wilson(tot["bought"], n),
                   "status": "adequate" if n >= 100 else "sparse",
                   "by_lineage": {k: v["opportunities"] for k, v in sorted(mine.items())}}
    return {"copies": copies, "arms": arms}


# ------------------------------------------------------------------------------------------------ 6. blinds
def bootstrap(per_deal: np.ndarray, n_boot: int = BOOT_N, seed: int = BOOT_SEED) -> list[float]:
    """Percentile 95% interval of the mean of `per_deal` (one value per deal: the lineage-mean difference), whole deals
    drawn with replacement; one index draw serves all lineages because they are already averaged per deal."""
    rng = np.random.default_rng(seed)
    n, means = len(per_deal), []
    for start in range(0, n_boot, BOOT_CHUNK):
        idx = rng.integers(0, n, size=(min(BOOT_CHUNK, n_boot - start), n))
        means.append(per_deal[idx].mean(axis=1))
    lo, hi = np.percentile(np.concatenate(means), [2.5, 97.5])
    return [round(float(lo), 6), round(float(hi), 6)]


def contrast(cells: dict, cand: str, ref: str, n_boot: int = BOOT_N) -> dict:
    lins = [k for k in LINEAGES if (cand, k) in cells and (ref, k) in cells]
    if not lins:
        return {"lineages": [], "note": "no matched lineage"}
    deals = sorted(set.intersection(*(set(cells[(a, k)]["rows"]) for k in lins for a in (cand, ref))))
    if not deals:
        return {"lineages": lins, "deals": 0, "note": "no deal common to every cell"}
    diff = np.array([[int(cells[(cand, k)]["rows"][d]["blinds"]) - int(cells[(ref, k)]["rows"][d]["blinds"])
                      for d in deals] for k in lins], dtype=float)
    paired = {k: len(set(cells[(cand, k)]["rows"]) & set(cells[(ref, k)]["rows"])) for k in lins}
    return {"lineages": lins, "deals": len(deals), "paired_deals": paired,
            "per_lineage": {k: round(float(diff[i].mean()), 6) for i, k in enumerate(lins)},
            "equal_lineage_mean": round(float(diff.mean()), 6),
            "ci95": bootstrap(diff.mean(axis=0), n_boot=n_boot),
            "method": f"paired deal-cluster bootstrap over the deals common to every cell of the contrast, percentile, "
                      f"{n_boot} resamples, numpy default_rng({BOOT_SEED}), chunks of {BOOT_CHUNK}"}


def no_collapse(cells: dict) -> dict:
    out = {}
    for cand in ("O", "OT"):
        pool = {a: (sum(int(r["blinds"]) for (x, _), c in cells.items() if x == a for r in c["rows"].values()),
                    sum(len(c["rows"]) for (x, _), c in cells.items() if x == a)) for a in ("P", cand)}
        if pool["P"][1] and pool[cand][1]:
            out[cand] = sc.no_collapse(pool["P"], pool[cand])
    return out


# ------------------------------------------------------------------------------------------------ 7. exposure
EXPO = ("buy_blueprint", "pick_blueprint", "sell_blueprint", "buy_brainstorm", "pick_brainstorm", "sell_brainstorm",
        "game_held_copier", "exits", "firings", "changing", "blinds", "truncated")


def exposure(root: str) -> dict:
    """Plan readout 5 from the lanes' training-layer logs `<run>_sK.jsonl`: totals and per 100k steps (each lane is
    C1_STEPS). `game_held_copier` counts games holding either copier; the logs do not split it by copier."""
    runs = {}
    for f in sorted(Path(root).glob("*.jsonl")):
        if not re.fullmatch(r"shop26c(p|o|ot)_s\d+", f.stem):
            continue
        arm, k = arm_lineage(f.stem)
        tot, n = Counter({c: 0 for c in EXPO}), 0
        for line in f.read_text().splitlines():
            e = json.loads(line)
            if e.get("event") == "episode_end":
                n += 1
                tot.update({c: int(e[c]) for c in EXPO})
        runs[f.stem] = {"arm": arm, "lineage": k, "episodes": n, "total": dict(tot),
                        "per_100k": {c: round(tot[c] * 100_000 / sc.C1_STEPS, 3) for c in EXPO[:7]}}
    arms = {}
    for a in ARMS:
        mine = [r for r in runs.values() if r["arm"] == a]
        if mine:
            tot = Counter()
            for r in mine:
                tot.update(r["total"])
            arms[a] = {"runs": len(mine), "episodes": sum(r["episodes"] for r in mine), "total": dict(tot),
                       "per_100k_per_lane": {c: round(tot[c] * 100_000 / (sc.C1_STEPS * len(mine)), 3)
                                             for c in EXPO[:7]}}
    return {"steps_per_lane": sc.C1_STEPS, "runs": runs, "arms": arms,
            "note": "game_held_copier = training games that held either copier (Blueprint or Brainstorm); the logs do "
                    "not give the Blueprint-holding count of plan readout 5's 100-game routing rule"}


# ------------------------------------------------------------------------------------------------ 8. probes
def probe(path: str) -> dict:
    d = read_json(path)
    r = d["readout"]
    out = {"path": path, "lineage": r.get("lineage"), "model": r.get("model"), "bound": r.get("bound"),
           "summary": r.get("summary")}
    for k in ("took", "stayed"):
        if k in d:
            out[k] = d[k]
    if "p_readout" in d:
        out["p_model"], out["p_summary"] = d["p_readout"].get("model"), d["p_readout"].get("summary")
    return out


# ------------------------------------------------------------------------------------------------ assembly
def readout(cells: dict, stages: list[str], n_boot: int = BOOT_N) -> dict:
    cov = coverage(cells)
    return {"header": HEADER, "stages": stages, "coverage": cov,
            "gate_reading": "fixed sample (both blocks, all nine copies)" if cov["fixed_sample"] else
            "NOT the fixed sample of prereg 5.3: every line below is descriptive only",
            "per_copy": {f"{a}|{k}": copy_readout(c) for (a, k), c in ordered(cells)},
            "games": games_line(cells),
            "kept": {a: kept_line(cells, a) for a in ARMS if any(x == a for x, _ in cells)},
            "trace": {"copies": {f"{a}|{k}": trace(c) for (a, k), c in ordered(cells)},
                      "arms": {a: dict(sum((Counter(trace(c)) for (x, _), c in cells.items() if x == a), Counter()))
                               for a in ARMS if any(x == a for x, _ in cells)}},
            "opportunity": opportunity(cells),
            "blinds": {f"{c}-{r}": contrast(cells, c, r, n_boot) for c, r in CONTRASTS},
            "no_collapse": no_collapse(cells)}


def _f(x, nd: int = 3) -> str:
    return "-" if x is None else f"{x:.{nd}f}" if isinstance(x, float) else str(x)


def render(out: dict) -> str:
    L = [HEADER, f"stages: {', '.join(out['stages'])}; reading: {out['gate_reading']}", "",
         "coverage (deals per block, outside the blocks):"]
    L += [f"  {k:6} " + "  ".join(f"{b} {n}" for b, n in v.items()) for k, v in out["coverage"]["copies"].items()]
    L += ["", "1. per copy (Blueprint | Brainstorm): games, mean blinds, wins; acq (buy/pick) per 1k; entries per 1k; "
          "live entries per 1k"]
    for k, c in out["per_copy"].items():
        b, s = c["blueprint"], c["brainstorm"]
        L.append(f"  {k:6} {c['games']:5} {_f(c['mean_blinds'])} w{c['wins']:<3} BP {b['acq']} ({b['buy']}/{b['pick']}) "
                 f"{_f(b['acq_per_1k'], 1)}/1k ent {_f(b['entries_per_1k'], 1)} live {_f(b['live_per_1k'], 1)} | BS "
                 f"{s['acq']} ({s['buy']}/{s['pick']}) {_f(s['acq_per_1k'], 1)}/1k ent {_f(s['entries_per_1k'], 1)} "
                 f"live {_f(s['live_per_1k'], 1)}{'' if c['reconcile_ok'] else '  ROW/STREAM MISMATCH'}")
    g = out["games"]
    L += ["", f"2. {g['rule']}"]
    for cand in ("O", "OT"):
        for k, v in g[cand]["lineages"].items():
            L.append(f"  {cand:2} {k}: " + ("missing" if not v["present"] else
                     f"acq {_f(v['acq_per_1k'], 1)} vs P {_f(v['p_acq_per_1k'], 1)}, live {_f(v['live_per_1k'], 1)} "
                     f"vs P {_f(v['p_live_per_1k'], 1)}: {'pass' if v['pass'] else 'fail'}"))
        L.append(f"  {cand:2} arm (games): {g[cand]['arm']}")
    L += ["", "3. (kept), Blueprint, pooled per arm: n >= 30; sold within one blind <= 25%; live entries >= 50% of "
          "Blueprint entries (P is the reference)"]
    for a, v in out["kept"].items():
        s = v["sales"]
        L.append(f"  {a:2} n {v['acq']} sold_within {v['classes']['sold_within']} ({_f(v['sold_within_share'])}) "
                 f"live {v['live_entries']}/{v['entries']} ({_f(v['live_share'])}): "
                 f"{'reference, not a gate' if a == 'P' else v['verdict']}")
        L.append(f"       forced_within {v['classes']['forced_within']} ended_within {v['classes']['ended_within']} "
                 f"kept {v['classes']['kept']} observed share {_f(v['observed_share'])}; at the sold_within sales "
                 f"({s['with_sale_row']} rows): AO1-live {_f(s['ao1_live_share'])} live {_f(s['live_share'])} "
                 f"targets {s['target_keys']} AO1 targets {s['ao1_target_keys']}")
    L += ["", "4. Blueprint trace (acquisition -> next blind entry): " + " / ".join(TRACE)]
    L += [f"  {a:6} " + " / ".join(str(v.get(t, 0)) for t in TRACE)
          for a, v in [*out["trace"]["arms"].items(), *out["trace"]["copies"].items()]]
    L += ["", "5. opportunity (prereg 5.3, descriptive): opportunities, bought, buy share [Wilson 95%], fates; visits "
          "seen/eligible/bought; pack shown/picked"]
    for a, v in out["opportunity"]["arms"].items():
        L.append(f"  {a:2} {v['opportunities']} ({v['status']}, by lineage {v['by_lineage']}) bought {v['bought']} "
                 f"{_f(v['buy_share'])} {v['wilson95']} {v['fates']}; visits {v['visits_seen']}/"
                 f"{v['visits_eligible']}/{v['visits_bought']}; packs {v['pack_shown']}/{v['pack_picked']}")
    for k, v in out["opportunity"]["copies"].items():
        L.append(f"  {k:6} {v['opportunities']} bought {v['bought']} {_f(v['buy_share'])} {v['wilson95']}"
                 + (f"  WARNING: {v['deals_with_two']} deals with two opportunity rows" if v["deals_with_two"] else ""))
    L += ["", "6. blinds (prereg 5.4, descriptive): per lineage, equal-lineage mean, paired deal-cluster 95% interval"]
    for name, v in out["blinds"].items():
        if "per_lineage" not in v:
            L.append(f"  {name}: {v['note']}")
            continue
        L.append(f"  {name}: {' '.join(f'{k} {_f(d)}' for k, d in v['per_lineage'].items())}; mean "
                 f"{_f(v['equal_lineage_mean'])} [{_f(v['ci95'][0])}, {_f(v['ci95'][1])}] over {v['deals']} deals"
                 f"{' (OT-O descriptive)' if name == 'OT-O' else ''}")
    for cand, v in out["no_collapse"].items():
        L.append(f"  (no collapse) {cand}: {_f(v['diff'])} >= -0.33: {'PASS' if v['pass'] else 'FAIL'} "
                 f"(authoritative: the cohort receipt)")
    if "exposure" in out:
        e = out["exposure"]
        L += ["", f"7. training exposure (per 100k steps, {e['steps_per_lane']:,} steps per lane): BP buy/pick/sell, "
              f"BS buy/pick/sell, games holding either copier"]
        for name, r in e["runs"].items():
            p = r["per_100k"]
            L.append(f"  {name:14} eps {r['episodes']} " + " ".join(f"{r['total'][c]}({_f(p[c], 1)})" for c in EXPO[:7]))
        for a, r in e["arms"].items():
            p = r["per_100k_per_lane"]
            L.append(f"  arm {a:10} eps {r['episodes']} " + " ".join(f"{r['total'][c]}({_f(p[c], 1)})"
                                                                     for c in EXPO[:7]))
        L.append(f"  {e['note']}")
    if out.get("probes"):
        L += ["", "8. probes (passed through from shop26_probe.py took / stayed; not computed here)"]
    for p in out.get("probes", []):
        s = p["summary"]["blueprint_sale_full"]
        extra = "".join(f" {k} {p[k]}" for k in ("took", "stayed") if k in p)
        ps = p.get("p_summary")
        L.append(f"  probe {p['lineage']} {(p['bound'] or {}).get('source')} updates "
                 f"{(p['bound'] or {}).get('completed_updates')}: blueprint_sale_full median {s['median']} "
                 f"(n {s['n']})" + (f"; P median {ps['blueprint_sale_full']['median']}" if ps else "") + extra)
    return "\n".join(L)


def main(argv: list[str] | None = None) -> dict:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", nargs="+", required=True)
    ap.add_argument("--jl-root", default=None)
    ap.add_argument("--probes", nargs="*", default=[])
    ap.add_argument("--out", default=None)
    ap.add_argument("--n-boot", type=int, default=BOOT_N, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    cells, stages = {}, []
    for p in a.results:                  # one document in memory at a time (a C1 shard is large)
        doc = read_json(p)
        stages.append(f"{p}: {doc.get('stage_c', {}).get('stage')}")
        add_shard(cells, p, doc)
        del doc
    out = readout(cells, stages, a.n_boot)
    out["inputs"] = {"results": a.results, "jl_root": a.jl_root, "probes": a.probes}
    if a.jl_root:
        out["exposure"] = exposure(a.jl_root)
    out["probes"] = [probe(p) for p in a.probes]
    print(render(out))
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=False))
    return out


if __name__ == "__main__":
    main()
