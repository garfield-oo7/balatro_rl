"""The scripted-shop panel driver on jackdaw 0.2.3: the "+ C" rows and arm A's own-shop events (first Rust campaign,
plan step 8). The port of 42404f6's `scripted_shop.py` command line (`run_job`, `--chunks`, the resumable `--out`
checkpoint, `summarize`, `--record`, the arm A check) over builder A's `rust_scripted_shop.play_seed`.

    rust_shop_panel.py --agents ft01_s1@1M shop03_s1 --arms A C [--seeds N] [--seed-offset O] [--workers W]
                       [--worker-threads 1] [--chunks K] [--out DIR] [--record --entry "entry 44"]

- Agents come from `reevaluate.ROWS` (greedy rows): the model path and the evaluate.make_env flags the plain rows use,
  so arm A is the same game as the plain row and can be checked against it.
- Arm A: the model plays its own shop; a harness check (it must reproduce the agent's recorded plain row in
  data/jackdaw_<version>/per_seed.csv when --record is given). Arm C: shop C plays the shop phases, the model the rest;
  recorded as `<agent>+shopC`.
- Hand-phase events (shop03 round 4 Q5, the Spectral guard): `HandEventWrapper` also logs SellJoker and UseConsumable
  taken during `selecting_hand` (key of the sold joker or the used consumable), which `play_seed` (shop phases only)
  does not. It reads the state and passes every call through unchanged.
- Crash capture (shop04 plan R5): `crash_capture.CrashCaptureWrapper` sits under `HandEventWrapper`; on a refused
  action it writes a capture file and the original exception continues (no behaviour change).
- The default seed range is the panel (100000-100299): run it only under a pre-registration. Tests use 796xxx.
- Not ported: `--pilot`, `--versus`, the stage-2 report; the shop recipes' verdicts use logs/shop01c_primary.py.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path

import gymnasium as gym
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

PANEL = dict(seeds=300, offset=100_000)
SELL_JOKER, USE_CONSUMABLE = 9, 11
HAND_PHASE_TYPES = {SELL_JOKER: "SellJoker", USE_CONSUMABLE: "UseConsumable"}


class HandEventWrapper(gym.Wrapper):
    """Logs SellJoker / UseConsumable taken in `selecting_hand` into `self.events` (a list the caller resets per game);
    every call passes through unchanged (the identity test plays arm A with and without it)."""

    def __init__(self, env: gym.Env) -> None:
        super().__init__(env)
        self.events: list[dict] = []
        self.seed = None

    def action_masks(self):
        return self.env.action_masks()

    def reset(self, **kw):
        self.seed = kw.get("seed")
        return self.env.reset(**kw)

    def step(self, action):
        from balatro_wrappers import run_wrapper_of
        rw = run_wrapper_of(self.env)
        if rw._phase() == "selecting_hand":  # noqa: SLF001
            table = rw.action_table
            fa = table[int(action)] if int(action) < len(table) else None
            t = int(fa.action_type) if fa is not None else -1
            if t in HAND_PHASE_TYPES:
                g = rw.cache.game
                pool = list(g.jokers) if t == SELL_JOKER else list(g.consumables)
                e = fa.entity_target
                card = pool[e] if e is not None and e < len(pool) else None
                self.events.append({"seed": self.seed, "ante": int(g.ante), "phase": "selecting_hand",
                                    "action": HAND_PHASE_TYPES[t], "key": getattr(card, "key", "") or getattr(card, "center_key", ""),
                                    "edition": str(getattr(card, "edition", "") or ""), "dollars": int(g.dollars),
                                    "boss": bool(g.blind.boss) if g.blind is not None else False})
        return self.env.step(action)


def agent_row(agent: str) -> tuple[str, dict]:
    """(model path, evaluate.make_env flags) of an agent's greedy row in reevaluate.ROWS."""
    import reevaluate
    for a, path, mode, flags in reevaluate.ROWS:
        if a == agent and mode == "greedy" and path is not None:
            return path, dict(flags)
    raise SystemExit(f"{agent}: no greedy row in reevaluate.ROWS")


EVENT_COLUMNS = ("seed", "ante", "phase", "action", "key", "set", "cost", "dollars", "rule")
HAND_EVENT_COLUMNS = ("seed", "ante", "phase", "action", "key", "edition", "dollars", "boss")


def identity(model_path: str, flags: dict, arm: str = "A") -> dict:
    """What a cached game depends on besides the seed and the thresholds: the model file's sha256, the engine (wheel
    and hash) and the evaluate.make_env flags; for an arm with pack rules (shop04's AS) also the rules' version and
    configuration (shop04 plan R4). A checkpoint line is reused only when it matches (Sol r2 finding 3)."""
    import hashlib

    import rust_scripted_shop as rss
    from balatro_wrappers import engine_provenance
    eng = engine_provenance()
    out = {"model_sha256": hashlib.sha256((ROOT / model_path).read_bytes()).hexdigest(),
           "engine": {k: eng[k] for k in ("version", "wheel", "wheel_sha256")}, "flags": dict(sorted(flags.items()))}
    if rss.ARMS[arm].get("pack_rules"):
        import spectral_layer as sl
        out["pack_rules"] = sl.RULES_CONFIG
    import balatro_wrappers as bw
    out["bell_guard"] = bw.BELL_GUARD_VERSION if bw.BELL_GUARD else 0     # shop05 crash guard, every arm
    if rss.ARMS[arm].get("search"):
        import shop_search_rule as sr
        out["search"] = {"form": rss.ARMS[arm]["search"], **sr.CONFIG}
    return out


def run_job(job: tuple, ckpt: str | None = None, tag: str = "", offer_log: bool = False) -> dict:
    """One (agent, arm) over a seed range, in order, on a fresh env. With `ckpt`, each finished game is appended to
    <ckpt>/<agent>_<arm><tag>.jsonl and a restarted job skips the seeds already there (each game is seeded by its own
    seed, so a resumed job gives the same rows)."""
    agent, arm, n_seeds, offset, th = job
    import rust_scripted_shop as rss
    from crash_capture import CrashCaptureWrapper
    from evaluate import make_env
    from sb3_contrib import MaskablePPO
    model_path, flags = agent_row(agent)
    ident = identity(model_path, flags, arm)
    done: dict[int, dict] = {}
    path = None
    if ckpt:
        path = Path(ckpt) / f"{agent}_{arm}{tag}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            for line in open(path):
                if line.strip():
                    d = json.loads(line)
                    if d.get("thresholds") == th and d.get("identity") == ident:
                        if offer_log and "offers" not in d:
                            raise SystemExit(f"{path}: cached games without the offer log; use a new --out")
                        done[d["row"]["seed"]] = d
                    elif d.get("thresholds") == th:
                        raise SystemExit(f"{path}: cached games from another model, engine or flags; use a new --out")
    model = MaskablePPO.load(str(ROOT / model_path), device="cpu")
    env = HandEventWrapper(CrashCaptureWrapper(make_env(**flags), source=f"rust_shop_panel {agent} {arm}"))
    ctrl = rss.ShopController(arm, rss.Thresholds(**th))
    rows, events, hand_events, offers = [], [], [], []
    t0 = time.perf_counter()
    seconds = sum(d.get("seconds", 0.0) for d in done.values())
    for k in range(n_seeds):
        seed = offset + k
        if seed in done:
            rows.append(done[seed]["row"])
            events += done[seed]["events"]
            hand_events += done[seed].get("hand_events", [])
            offers += done[seed].get("offers", [])
            continue
        t1, ev = time.perf_counter(), []
        of = [] if offer_log else None
        env.events = []
        rows.append(rss.play_seed(env, model, ctrl, seed, ev, offer_log=of))
        events += ev
        hand_events += env.events
        offers += of or []
        if path is not None:
            with open(path, "a") as f:
                f.write(json.dumps({"thresholds": th, "identity": ident, "row": rows[-1], "events": ev, "hand_events": env.events,
                                    **({"offers": of} if offer_log else {}), "seconds": time.perf_counter() - t1}) + "\n")
    return {"agent": agent, "arm": arm, "model": model_path, "identity": ident, "rows": rows, "events": events, "hand_events": hand_events,
            "offers": offers, "offer_log": offer_log, "seconds": seconds + time.perf_counter() - t0}


def _run_job_ckpt(args: tuple) -> dict:
    return run_job(*args)


def chunk_jobs(jobs: list[tuple], chunks: int) -> list[tuple[tuple, str]]:
    """(job, tag) pairs: each job split into `chunks` contiguous seed ranges (larger first); chunks=1 keeps it whole."""
    out = []
    for agent, arm, n, offset, th in jobs:
        k = max(1, min(chunks, n))
        if k == 1:
            out.append(((agent, arm, n, offset, th), ""))
            continue
        start = 0
        for c in range(k):
            size = n // k + (1 if c < n % k else 0)
            out.append(((agent, arm, size, offset + start, th), f"_part{c}of{k}"))
            start += size
    return out


def merge_chunks(results: list[dict]) -> list[dict]:
    merged: dict[tuple[str, str], dict] = {}
    for r in results:
        key = (r["agent"], r["arm"])
        if key not in merged:
            merged[key] = {**r, "rows": list(r["rows"]), "events": list(r["events"]), "hand_events": list(r["hand_events"]),
                           "offers": list(r.get("offers", []))}
        else:
            m = merged[key]
            if m.get("identity") != r.get("identity"):
                raise SystemExit(f"{key}: chunks played by different models, engines or flags")
            m["rows"] += r["rows"]
            m["events"] += r["events"]
            m["hand_events"] += r["hand_events"]
            m["offers"] += r.get("offers", [])
            m["seconds"] += r["seconds"]
    for m in merged.values():
        order = {x["seed"]: i for i, x in enumerate(sorted(m["rows"], key=lambda x: x["seed"]))}
        m["rows"].sort(key=lambda x: x["seed"])
        m["events"].sort(key=lambda e: order.get(e["seed"], 0))
        m["hand_events"].sort(key=lambda e: order.get(e["seed"], 0))
        m["offers"].sort(key=lambda e: order.get(e["seed"], 0))
    return list(merged.values())


def summarize(res: dict) -> dict:
    import rust_scripted_shop as rss
    rows = res["rows"]
    b = np.array([r["blinds"] for r in rows])
    visits = [v for r in rows for v in r["visits"]]
    nv = max(1, len(visits))
    tot = lambda k: sum(v[k] for v in visits)  # noqa: E731
    ante = Counter(r["ante"] for r in rows)
    hand = Counter((e["action"], e["key"]) for e in res.get("hand_events", []))
    return {
        "agent": res["agent"], "arm": res["arm"], "n": len(rows), "mean_blinds": float(b.mean()),
        "blinds_ci95": 1.96 * float(b.std(ddof=1)) / math.sqrt(len(b)) if len(b) > 1 else 0.0,
        "wins": int(sum(r["won"] for r in rows)), "mean_steps": float(np.mean([r["steps"] for r in rows])),
        "visits": len(visits), "joker_buys_per_visit": tot("joker_buys") / nv, "rerolls_per_visit": tot("rerolls") / nv,
        "dollars_at_entry": float(np.mean([v["dollars_in"] for v in visits])) if visits else 0.0,
        "interest_per_round": float(np.mean([int(x) for r in rows for x in r["interest"].split()] or [0])),
        "ante_hist": dict(sorted(ante.items())), "masked_taken": sum(r["masked_taken"] for r in rows),
        "dead_ends": sum(r["dead_end"] for r in rows),
        "hand_phase_events": {f"{a} {k}": c for (a, k), c in sorted(hand.items())},
        **{f"score_{k}": sum(r.get(f"score_{k}", 0) for r in rows) for k in rss.SCORE_CHECK},
    }


def _write_csv(path: Path, rows: list[dict], columns: tuple = ()) -> None:
    """Always (re)writes the file: an empty stream gives a header-only file, so no earlier recording's rows survive
    (Sol r2 finding 4)."""
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys([*columns, *(k for r in rows for k in r)])) or ["seed"])
        w.writeheader()
        w.writerows(rows)


def record(results: list[dict], th: dict, entry: str, out: Path | None = None) -> Path:
    """Arms other than A as rows <agent>+shop<arm> in data/jackdaw_<version>/ (eval_summary, eval_histogram, per_seed,
    merged by agent as reevaluate.py merges); every arm's events (shop phases and hand phase) under shop_baseline/."""
    import reevaluate
    from balatro_wrappers import engine_label
    out = out or reevaluate.data_dir()
    out.mkdir(parents=True, exist_ok=True)
    summary, hist, per_seed = [], [], []
    for r in results:
        agent = r["agent"] if r["arm"] == "A" else f"{r['agent']}+shop{r['arm']}"
        d = out / "shop_baseline" / (agent if r["arm"] != "A" else f"{agent}+ownshop")
        d.mkdir(parents=True, exist_ok=True)
        runs = [{k: v for k, v in x.items() if k != "visits"} for x in r["rows"]]
        visits = [{"seed": x["seed"], **v} for x in r["rows"] for v in x["visits"]]
        for name, rows, cols in (("events.csv", r["events"], EVENT_COLUMNS), ("hand_events.csv", r["hand_events"], HAND_EVENT_COLUMNS),
                                 ("runs.csv", runs, ()), ("visits.csv", visits, ("seed",))):
            _write_csv(d / name, rows, cols)
        if r.get("offer_log"):                           # shop05 light offer log (--offer-log): always (re)written,
            import rust_scripted_shop as rss              # header-only when nothing was shown
            _write_csv(d / "offers.csv", r["offers"], rss.OFFER_COLUMNS)
        elif (d / "offers.csv").exists():                # no offer log in this recording: no stale file beside it
            (d / "offers.csv").unlink()
        (d / "identity.json").write_text(json.dumps({"model": r["model"], **r["identity"], "thresholds": th}, indent=1) + "\n")
        if r["arm"] == "A":
            continue
        s = summarize(r)
        b = [x["blinds"] for x in r["rows"]]
        ante = [x["ante"] for x in r["rows"]]
        summary.append({"agent": agent, "mode": "greedy", "n_seeds": len(b), "mean_blinds": round(s["mean_blinds"], 2),
                        "blinds_ci95": round(s["blinds_ci95"], 2), "mean_ante": round(float(np.mean(ante)), 2),
                        "ante_ci95": round(1.96 * float(np.std(ante, ddof=1)) / math.sqrt(len(ante)), 2) if len(ante) > 1 else 0.0,
                        "max_blinds": max(b), "max_ante": max(ante),
                        "win_rate": round(float(np.mean([x["won"] for x in r["rows"]])), 4), "mean_steps": round(s["mean_steps"]),
                        "note": f"scripted shop arm {r['arm']} ({entry}) with {r['model']} hand play, honest menu, "
                                f"{engine_label()}, model sha256 {r['identity']['model_sha256'][:12]}; thresholds {th}"})
        hist += [{"agent": f"{agent} greedy", "blinds_beaten": k, "seeds": c} for k, c in sorted(Counter(b).items())]
        per_seed += [{"agent": agent, "mode": "greedy", "seed": x["seed"], "blinds": x["blinds"]} for x in r["rows"]]
    if summary:
        names = {s["agent"] for s in summary}
        for name, new in (("eval_summary.csv", summary), ("eval_histogram.csv", hist), ("per_seed.csv", per_seed)):
            key = (lambda row: row["agent"].rsplit(" ", 1)[0]) if name == "eval_histogram.csv" else (lambda row: row["agent"])
            keep = [row for row in csv.DictReader(open(out / name)) if key(row) not in names] if (out / name).exists() else []
            with open(out / name, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(new[0]))
                w.writeheader()
                w.writerows(keep + new)
    return out


def arm_a_check(results: list[dict], per_seed: Path) -> list[str]:
    """Arm A must reproduce each agent's recorded plain greedy row seed for seed (the controller changes nothing
    outside the shop). Returns the failures; an agent with no recorded row is a failure."""
    bad = []
    recorded = list(csv.DictReader(open(per_seed))) if per_seed.exists() else []
    for res in results:
        if res["arm"] != "A":
            continue
        rec = {int(r["seed"]): int(r["blinds"]) for r in recorded if r["agent"] == res["agent"] and r["mode"] == "greedy"}
        got = {x["seed"]: x["blinds"] for x in res["rows"]}
        if not rec:
            bad.append(f"{res['agent']}: no recorded plain row (run reevaluate.py --agents {res['agent']} first)")
            continue
        diff = [s for s in got if rec.get(s) != got[s]]
        print(f"arm A check {res['agent']}: {'identical' if not diff else 'DIFFERS'} ({len(diff)} seeds differ)")
        if diff:
            bad.append(f"{res['agent']}: arm A differs from the plain row on {len(diff)} seeds")
    return bad


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--agents", nargs="+", required=True, help="reevaluate.ROWS agent names, e.g. ft01_s1@1M shop03_s1")
    p.add_argument("--arms", nargs="+", default=["A", "C"])
    p.add_argument("--seeds", type=int, default=PANEL["seeds"])
    p.add_argument("--seed-offset", type=int, default=PANEL["offset"])
    p.add_argument("--workers", type=int, default=None)
    p.add_argument("--worker-threads", type=int, default=1)
    p.add_argument("--chunks", type=int, default=1)
    p.add_argument("--out", default=None, help="directory for the resumable checkpoint and results.json")
    p.add_argument("--record", action="store_true", help="write the rows to data/jackdaw_<version>/ (after the arm A check)")
    p.add_argument("--entry", default="", help="notebook entry named in recorded rows' notes")
    p.add_argument("--fresh", action="store_true", help="refuse an --out that already exists (acceptance: no cached games)")
    p.add_argument("--offer-log", action="store_true", help="shop05: log every shop decision's offers (keys, costs, "
                   "sort_ids; no valuation) into results and offers.csv")
    args = p.parse_args()
    if args.fresh and (not args.out or Path(args.out).exists()):
        raise SystemExit(f"--fresh needs a new --out directory ({args.out} exists or is not given)")
    import rust_scripted_shop as rss
    from machine import cap_torch_threads, resolve_workers
    args.workers = resolve_workers(args.workers)
    frozen = {rss.ARM_THRESHOLDS[a] for a in args.arms if rss.ARMS[a]["scripted"]}
    if len(frozen) > 1:
        raise SystemExit("these scripted arms were frozen with different thresholds; run them separately")
    th = asdict(frozen.pop() if frozen else rss.THRESHOLDS)
    jobs = [(agent, arm, args.seeds, args.seed_offset, th) for agent in args.agents for arm in args.arms]
    ckpt = str(Path(args.out) / "ckpt") if args.out else None
    with ProcessPoolExecutor(args.workers, initializer=cap_torch_threads, initargs=(args.worker_threads,)) as pool:
        results = merge_chunks(list(pool.map(_run_job_ckpt, [(j, ckpt, t, args.offer_log) for j, t in chunk_jobs(jobs, args.chunks)])))
    if args.out:
        Path(args.out).mkdir(parents=True, exist_ok=True)
        json.dump({"thresholds": th, "seed_offset": args.seed_offset, "n": args.seeds, "results": results},
                  open(Path(args.out) / "results.json", "w"))
    print(f"thresholds {th}; seeds {args.seed_offset}..{args.seed_offset + args.seeds - 1}")
    for res in results:
        s = summarize(res)
        print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()}))
    if args.record:
        import reevaluate
        bad = arm_a_check(results, reevaluate.data_dir() / "per_seed.csv")
        if bad:
            raise SystemExit("nothing recorded: " + "; ".join(bad))
        print(f"wrote {record(results, th, args.entry)}")


if __name__ == "__main__":
    main()
