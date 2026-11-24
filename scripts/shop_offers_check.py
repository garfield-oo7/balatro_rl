"""Shop-offers check (shop04 plan section 4 step 2, R3, section 10 item 3; owner round 5 Q3r = A): does the agent leave
money unspent while shop C, valuing the same offers, would have bought a joker?

    shop_offers_check.py play   --agents shop03_s1 shop03_s2 shop03_s3 --workers 10 --out DIR [--trace-seeds 10]
    shop_offers_check.py report --out DIR [--agents ...]

`play`: each agent plays arm A (its own shop, greedy, official wheel, the panel deals 100000-100299) through
`rust_scripted_shop.play_seed(..., offers=...)`: a shadow shop C values every shop decision's offers and never acts
(`shadow_offers`; live game and every generator asserted unchanged around each valuation). Resumable per game
(`DIR/ckpt/<agent>_partK.jsonl`). Proofs, written to `DIR/proofs.json`:
  1. row identity: every game's blinds equal the agent's recorded plain greedy row (data/jackdaw_0.2.3/per_seed.csv),
     and the whole run row and every shop event equal shop03's recorded arm-A replay (shop_baseline/<agent>+ownshop);
  2. trace identity: the first --trace-seeds deals of each agent replayed with logging off and on give the same
     (step, action, state hash) trace;
  3. isolation: the assertions inside play_seed (any failure stops the job).
`report`: "missed opportunities according to shop C" (a heuristic, not proof the shop head is wrong). A visit is one
shop (deal, visit index; one per ante and blind). Denominator: visits at Antes 4-7 in which the player held more than
$25 at some shop decision. Numerator: those visits in which, at such a decision, some affordable joker offer was one C
would buy (direct) or swap in (replacement); and of those, the visits in which the player bought that same offer
(same sort_id) before leaving the shop.
Deals 100079 and 100279 are listed in full.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import raw_files as rf  # noqa: E402

PANEL = (100_000, 300)
SHOW = (100079, 100279)
MONEY = 25


def _job(job: tuple) -> dict:
    agent, offset, n, out, trace_seeds = job
    import rust_scripted_shop as rss
    from crash_capture import CrashCaptureWrapper
    from evaluate import make_env
    from rust_shop_panel import HandEventWrapper, agent_row, identity
    from sb3_contrib import MaskablePPO
    path, flags = agent_row(agent)
    ident = {**identity(path, flags), "offers_version": rss.OFFERS_VERSION}
    ck = Path(out) / "ckpt" / f"{agent}_{offset}.jsonl"
    ck.parent.mkdir(parents=True, exist_ok=True)
    done = {}
    if ck.exists():
        for line in open(ck):
            d = json.loads(line)
            if d["identity"] != ident:
                raise SystemExit(f"{ck}: cached games from another model, engine or offers version")
            done[d["row"]["seed"]] = d
    model = MaskablePPO.load(str(ROOT / path), device="cpu")
    env = HandEventWrapper(CrashCaptureWrapper(make_env(**flags), source=f"shop_offers_check {agent}"))
    traces = {}
    for seed in range(offset, offset + n):
        if seed in done:
            continue
        if seed < PANEL[0] + trace_seeds:            # proof 2: logging off, then on, same trace
            t_off, t_on = [], []
            rss.play_seed(env, model, rss.ShopController("A"), seed, trace=t_off)
            ev, offers = [], []
            row = rss.play_seed(env, model, rss.ShopController("A"), seed, ev, offers=offers, trace=t_on)
            traces[seed] = {"steps": len(t_on), "identical": t_off == t_on}
        else:
            ev, offers = [], []
            row = rss.play_seed(env, model, rss.ShopController("A"), seed, ev, offers=offers)
        with open(ck, "a") as f:
            f.write(json.dumps({"identity": ident, "row": {k: v for k, v in row.items() if k != "visits"},
                                "events": ev, "offers": offers, "trace": traces.get(seed)}) + "\n")
    return {"agent": agent, "ckpt": str(ck)}


def play(args) -> None:
    from machine import cap_torch_threads, resolve_workers
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    chunk = -(-PANEL[1] // args.chunks)
    jobs = [(a, PANEL[0] + s, min(chunk, PANEL[1] - s), str(out), args.trace_seeds)
            for a in args.agents for s in range(0, PANEL[1], chunk)]
    t0 = time.time()
    with ProcessPoolExecutor(resolve_workers(args.workers), initializer=cap_torch_threads, initargs=(1,)) as pool:
        list(pool.map(_job, jobs))
    print(f"played {len(args.agents)} agents in {(time.time() - t0) / 60:.1f} min")
    if not all(proof_passes(r, args.trace_seeds) for r in proofs(args).values()):
        raise SystemExit("a proof failed (proofs.json): the offers readout is not valid")


def proof_passes(r: dict, trace_seeds: int) -> bool:
    return bool(r["row_identity"] and r["full_row_identity"] and r["events_identity"] and r["trace_identity"]
                and r["trace_games"] == trace_seeds)


def load(out: Path, agent: str) -> list[dict]:
    games = {}
    for ck in sorted((out / "ckpt").glob(f"{agent}_*.jsonl")):
        for line in open(ck):
            d = json.loads(line)
            games[d["row"]["seed"]] = d
    return [games[s] for s in sorted(games)]


def proofs(args) -> dict:
    out = Path(args.out)
    per_seed = ROOT / "data" / "jackdaw_0.2.3" / "per_seed.csv"
    rec = defaultdict(dict)
    for r in csv.DictReader(open(per_seed)):
        if r["mode"] == "greedy":
            rec[r["agent"]][int(r["seed"])] = int(r["blinds"])
    res = {}
    for a in args.agents:
        games = load(out, a)
        diff = [g["row"]["seed"] for g in games if rec[a].get(g["row"]["seed"]) != g["row"]["blinds"]]
        tr = [g["trace"] for g in games if g.get("trace")]
        # the whole run row and every shop event against shop03's recorded arm-A replay (shop_baseline/<agent>+ownshop)
        rdir = ROOT / "data" / "jackdaw_0.2.3" / "shop_baseline" / f"{a}+ownshop"
        full_diff, ev_diff = None, None
        if rf.exists(rdir / "runs.csv"):
            recorded = {int(r["seed"]): r for r in csv.DictReader(rf.open_text(rdir / "runs.csv"))}
            full_diff = [g["row"]["seed"] for g in games
                         if {k: str(v) for k, v in g["row"].items() if k in recorded.get(g["row"]["seed"], {})}
                         != {k: v for k, v in recorded.get(g["row"]["seed"], {}).items()}]
            rec_ev = defaultdict(list)
            for e in csv.DictReader(rf.open_text(rdir / "events.csv")):
                rec_ev[int(e["seed"])].append(e)
            ev_diff = [g["row"]["seed"] for g in games
                       if [{k: str(v) for k, v in e.items()} for e in g["events"]] != rec_ev.get(g["row"]["seed"], [])]
        res[a] = {"games": len(games), "row_identity": len(games) == PANEL[1] and not diff and len(rec[a]) == PANEL[1],
                  "rows_differ": diff, "full_row_identity": full_diff == [] and len(games) == PANEL[1],
                  "full_rows_differ": full_diff, "events_identity": ev_diff == [] and len(games) == PANEL[1],
                  "events_differ": ev_diff, "trace_games": len(tr),
                  "trace_identity": bool(tr) and all(t["identical"] for t in tr), "trace_steps": sum(t["steps"] for t in tr)}
        print(f"{a}: {res[a]}")
    (out / "proofs.json").write_text(json.dumps(res, indent=1))
    return res


def visits_of(games: list[dict]) -> list[dict]:
    """One record per shop visit: (seed, visit) with its decisions' offers and the player's buys."""
    out = []
    for g in games:
        by = defaultdict(lambda: {"offers": [], "bought": set()})
        for o in g["offers"]:
            v = by[o["visit"]]
            if o["area"] == "bought":
                v["bought"].add(o["sort_id"])
            else:
                v["offers"].append(o)
        for k, v in sorted(by.items()):
            if not v["offers"]:
                continue
            ante = v["offers"][0]["ante"]
            rich = [o for o in v["offers"] if o["dollars"] > MONEY]
            missed = [o for o in rich if o.get("c_upgrade") and o["set"] == "Joker" and (o["affordable"] or o["route"] == "swap")]
            ids = {o["sort_id"] for o in missed}
            out.append({"seed": g["row"]["seed"], "visit": k, "ante": ante, "max_dollars": max(o["dollars"] for o in v["offers"]),
                        "rich": bool(rich), "c_upgrade_offers": sorted(ids),
                        "c_upgrade_keys": sorted({o["key"] for o in missed}),
                        "routes": sorted({o["route"] for o in missed}),
                        "bought_c_upgrade": sorted(ids & v["bought"]), "bought_any_joker": bool(v["bought"]),
                        "blinds": g["row"]["blinds"]})
    return out


def report(args) -> None:
    out = Path(args.out)
    pf = out / "proofs.json"
    res = json.loads(pf.read_text()) if pf.exists() else {}
    bad = [a for a in args.agents if a not in res or not proof_passes(res[a], args.trace_seeds)]
    if bad:
        raise SystemExit(f"no passing proofs for {bad} ({pf}): run `play` (or `proofs`) first; no report from unproven games")
    lines = ["Shop-offers check: missed opportunities according to shop C (shadow valuation; a heuristic, not proof the "
             "shop head is wrong). Arm A, greedy, official 0.2.3 wheel, panel deals 100000-100299.",
             f"A visit counts at Antes 4-7 when the player held more than ${MONEY} at some decision in it; 'C upgrade' = a joker "
             "offer C would buy (direct) or swap in (replacement), affordable (with the sale for a swap), at such a decision.", ""]
    lines.append(f"{'agent':12s} {'ante':>4s} {'visits>$25':>10s} {'with C upgrade':>15s} {'share':>6s} {'bought it':>9s} {'share':>6s}")
    allv = {}
    for a in args.agents:
        vs = visits_of(load(out, a))
        allv[a] = vs
        for ante in (4, 5, 6, 7, "4-7"):
            sel = [v for v in vs if v["rich"] and (v["ante"] == ante if ante != "4-7" else 4 <= v["ante"] <= 7)]
            up = [v for v in sel if v["c_upgrade_offers"]]
            got = [v for v in up if v["bought_c_upgrade"]]
            lines.append(f"{a:12s} {str(ante):>4s} {len(sel):10d} {len(up):15d} {len(up) / max(len(sel), 1):6.3f} {len(got):9d} "
                         f"{len(got) / max(len(up), 1):6.3f}")
    lines += ["", "Direct buys vs replacements among the C-upgrade visits (Antes 4-7, more than $25):"]
    for a, vs in allv.items():
        sel = [v for v in vs if v["rich"] and 4 <= v["ante"] <= 7 and v["c_upgrade_offers"]]
        lines.append(f"  {a}: direct only {sum(v['routes'] == ['direct'] for v in sel)}, swap only "
                     f"{sum(v['routes'] == ['swap'] for v in sel)}, both {sum(v['routes'] == ['direct', 'swap'] for v in sel)}")
    lines += ["", "Deals 100079 and 100279 (shop C wins them; the agent's own shop does not), every visit:"]
    for a, vs in allv.items():
        for v in vs:
            if v["seed"] in SHOW:
                lines.append(f"  {a} {v['seed']} visit {v['visit']:2d} ante {v['ante']} max ${v['max_dollars']:3d} "
                             f"C upgrades {v['c_upgrade_keys'] or '-'} ({','.join(v['routes']) or '-'}) bought {bool(v['bought_c_upgrade'])} "
                             f"(blinds {v['blinds']})")
    text = "\n".join(lines) + "\n"
    (out / "report.txt").write_text(text)
    print(text)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("cmd", choices=["play", "report", "proofs"])
    p.add_argument("--agents", nargs="+", default=["shop03_s1", "shop03_s2", "shop03_s3"])
    p.add_argument("--workers", type=int, default=None)
    p.add_argument("--chunks", type=int, default=4)
    p.add_argument("--trace-seeds", type=int, default=10)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    {"play": play, "report": report, "proofs": proofs}[args.cmd](args)


if __name__ == "__main__":
    main()
