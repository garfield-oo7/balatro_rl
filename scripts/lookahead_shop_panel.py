"""Step 0 of the run09 campaign (no training): a scripted hand player with scripted shop C on the
panel, paired against the recorded run07_sK+shopC and run08_sK+shopC rows.

The question (notebook entry 27, decision log run09_campaign.tsv): how far does the lookahead
player's hand play get with the same shop the networks are measured with? Its answer is the
ceiling a hand-play teacher could reach and the per-decision cost of labelling.

Players (scripts/baselines.py): lookahead (Monte-Carlo expectimax over play-or-discard, draws 8,
depth 2, its own random generator seeded by the panel seed), greedy, greedy-discard. Arms
(scripts/scripted_shop.py): A, the player alone (leaves every shop at once: the harness check,
greedy + A must equal data/jackdaw_<commit>/baseline_greedy.json of the installed jackdaw seed for seed), and C, shop C
making every shop and pack decision, as for run07 + C (entry 24). Each game goes through
scripted_shop.play_seed, the evaluation path, with the player standing in for the network.

Usage:
    .balatro/bin/python scripts/lookahead_shop_panel.py --pilot                          # timing only, blinds hidden
    .balatro/bin/python scripts/lookahead_shop_panel.py --players lookahead greedy --arms A C --out runs/step0_lookahead_shopC
Resumable: with --out, every finished game is appended to <out>/ckpt/<player>_<arm>.jsonl.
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

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scripted_shop as ss  # noqa: E402
from reevaluate import data_dir  # noqa: E402
from balatro_wrappers import run_wrapper_of  # noqa: E402
from baselines import ScriptedPlayer  # noqa: E402
from evaluate import make_env  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PLAYERS = ("lookahead", "greedy", "greedy-discard")
DRAWS, DEPTH = 8, 2                      # the recorded lookahead baseline (entry 15) and the failure analysis
PILOT = dict(seeds=5, offset=200_000)     # non-panel seeds, timing only


class ScriptedHandModel:
    """A scripted player behind the `predict` interface play_seed expects of a network."""

    def __init__(self, kind: str, draws: int = DRAWS, depth: int = DEPTH) -> None:
        self.kind = kind
        self.player = ScriptedPlayer(kind, draws, depth, seed=0)
        self.decisions, self.seconds = 0, 0.0

    def bind(self, env) -> None:
        self.player.env = run_wrapper_of(env)

    def start(self, seed: int) -> None:
        """Deterministic per panel seed, whatever the worker or the order of games."""
        if self.player.look is not None:
            self.player.look.rng = np.random.default_rng(seed)
        self.decisions, self.seconds = 0, 0.0

    def predict(self, obs, action_masks=None, deterministic: bool = True):
        t0 = time.perf_counter()
        a = self.player.act()
        self.seconds += time.perf_counter() - t0
        self.decisions += 1
        return a, None


def play_game(model: ScriptedHandModel, env, ctrl: ss.ShopController, seed: int) -> dict:
    model.start(seed)
    t0 = time.perf_counter()
    row = ss.play_seed(env, model, ctrl, seed)
    row["seconds"] = round(time.perf_counter() - t0, 3)
    row["player_decisions"], row["player_seconds"] = model.decisions, round(model.seconds, 3)
    return row


def run_job(args: tuple) -> dict:
    kind, arm, seeds, ckpt = args
    done: dict[int, dict] = {}
    path = None
    if ckpt:
        path = Path(ckpt) / f"{kind}_{arm}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            for line in open(path):
                if line.strip():
                    row = json.loads(line)
                    done[row["seed"]] = row
    env = make_env()                                    # RunWrapper only: the scripted players read the raw state
    model = ScriptedHandModel(kind)
    model.bind(env)
    ctrl = ss.ShopController(arm)                       # the arm's frozen thresholds (entry 26)
    rows = []
    for seed in seeds:
        if seed in done:
            rows.append(done[seed])
            continue
        rows.append(play_game(model, env, ctrl, seed))
        if path is not None:
            with open(path, "a") as f:
                f.write(json.dumps(rows[-1]) + "\n")
    return {"player": kind, "arm": arm, "rows": rows}


def harness_check(rows: list[dict]) -> tuple[int, int]:
    """greedy + A against the recorded greedy baseline on this simulator: (seeds compared, seeds that differ)."""
    rec = {r["seed"]: r for r in json.load(open(data_dir() / "baseline_greedy.json"))["per_seed"]}
    pairs = [(r, rec[r["seed"]]) for r in rows if r["seed"] in rec]
    return len(pairs), sum((a["blinds"], a["steps"]) != (b["blinds"], b["steps"]) for a, b in pairs)


def report(results: dict[tuple[str, str], list[dict]], n: int) -> list[str]:
    lines = []
    rec = ss.recorded_rows()
    for (kind, arm), rows in sorted(results.items()):
        b = np.array([r["blinds"] for r in rows])
        ci = 1.96 * float(b.std(ddof=1)) / np.sqrt(len(b)) if len(b) > 1 else 0.0
        ante5 = float(np.mean([r["ante"] >= 5 for r in rows]))
        wins = sum(r["won"] for r in rows)
        dec = sum(r["player_decisions"] for r in rows)
        spd = sum(r["player_seconds"] for r in rows) / max(dec, 1)
        lines.append(f"{kind}+{arm}: games {len(rows)}, blinds {b.mean():.2f} +/- {ci:.2f}, Ante 1 cleared {np.mean(b >= 3):.0%}, "
                     f"Ante 5+ {ante5:.1%}, wins {wins}, max {b.max()}, dead ends {sum(r['dead_end'] for r in rows)}, "
                     f"steps/game {np.mean([r['steps'] for r in rows]):.0f}, player s/decision {spd:.3f}, s/game {np.mean([r['seconds'] for r in rows]):.1f}")
    for (kind, arm), rows in sorted(results.items()):
        if arm != "C":
            continue
        got = [r["blinds"] for r in rows]
        verdict = []
        for base in ("run07", "run08"):
            for k in (1, 2, 3):
                other = rec.get(f"{base}_s{k}+shopC")
                if not other or len(other) < len(got):
                    lines.append(f"  {kind}+C minus {base}_s{k}+shopC: no recorded row to pair with")
                    continue
                m, c = ss.paired(other[:len(got)], got)
                lines.append(f"  {kind}+C minus {base}_s{k}+shopC: {m:+.2f} +/- {c:.2f} blinds per panel seed ({np.mean(got):.2f} vs {np.mean(other[:len(got)]):.2f})")
                if base == "run07":
                    verdict.append(m >= 1.0 and m - c > 0)
        if kind == "lookahead" and len(verdict) == 3 and len(got) == n:
            lines.append(f"  -> pre-registered rule (lookahead+C minus run07_sK+C >= +1.0 with the CI above zero on all three): "
                         f"{'MET: the lookahead is a teacher worth training on' if all(verdict) else 'NOT MET: the teacher gap is smaller than one blind per run'}")
        own = results.get((kind, "A"))
        if own:
            m, c = ss.paired([r["blinds"] for r in own][:len(got)], got)
            lines.append(f"  {kind}+C minus {kind}+A: {m:+.2f} +/- {c:.2f} (what shop C adds to this player)")
    return lines


AGENT_NAMES = {("lookahead", "C"): "lookahead+shopC scripted", ("greedy", "C"): "greedy+shopC scripted",
               ("lookahead", "A"): "lookahead scripted", ("greedy", "A"): "greedy scripted"}


def record(out: Path, results: dict[tuple[str, str], list[dict]], n: int) -> list[str]:
    """Rows for data/jackdaw_<commit>/ (eval_summary, eval_histogram, per_seed; same-agent rows replaced, as
    reevaluate.py merges) plus a copy of the summary and per-seed table under step0_lookahead_shopC/.
    greedy + A is the harness check and already recorded (baseline_greedy.json), so it is skipped."""
    import shutil
    from collections import Counter

    from reevaluate import jackdaw_commit
    data = ROOT / "data" / f"jackdaw_{jackdaw_commit()}"
    summary, hist, per_seed, names = [], [], [], []
    for (kind, arm), rows in sorted(results.items()):
        if (kind, arm) == ("greedy", "A") or len(rows) != n:
            continue
        agent = AGENT_NAMES[(kind, arm)]
        names.append(agent)
        b = [r["blinds"] for r in rows]
        ante = [r["ante"] for r in rows]
        note = (f"step 0 (campaign log run09_campaign.tsv): scripts/baselines.py {kind} hand play (draws {DRAWS}, depth {DEPTH}, rng seeded by the panel seed) "
                + ("with scripted shop C (stage 1 thresholds), through scripted_shop.play_seed" if arm == "C" else "alone (leaves every shop at once), on jackdaw ca0c061"))
        summary.append({"agent": agent, "mode": "scripted", "n_seeds": len(b), "mean_blinds": round(float(np.mean(b)), 2),
                        "blinds_ci95": round(1.96 * float(np.std(b, ddof=1)) / np.sqrt(len(b)), 2), "mean_ante": round(float(np.mean(ante)), 2),
                        "ante_ci95": round(1.96 * float(np.std(ante, ddof=1)) / np.sqrt(len(ante)), 2), "max_blinds": max(b), "max_ante": max(ante),
                        "win_rate": round(float(np.mean([r["won"] for r in rows])), 4), "mean_steps": round(float(np.mean([r["steps"] for r in rows]))),
                        "note": note})
        hist += [{"agent": f"{agent} scripted", "blinds_beaten": k, "seeds": c} for k, c in sorted(Counter(b).items())]
        per_seed += [{"agent": agent, "mode": "scripted", "seed": r["seed"], "blinds": r["blinds"]} for r in rows]
    for fname, new, key in (("eval_summary.csv", summary, lambda r: r["agent"]), ("eval_histogram.csv", hist, lambda r: r["agent"].rsplit(" ", 1)[0]),
                            ("per_seed.csv", per_seed, lambda r: r["agent"])):
        path = data / fname
        with open(path, newline="") as f:
            kept = [r for r in csv.DictReader(f) if key(r) not in names]
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(new[0]))
            w.writeheader()
            w.writerows(kept + new)
    dest = data / "step0_lookahead_shopC"
    dest.mkdir(exist_ok=True)
    for fname in ("summary.txt", "per_seed.csv"):
        shutil.copy(out / fname, dest / fname)
    return names


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--players", nargs="+", default=["lookahead", "greedy"], choices=PLAYERS)
    p.add_argument("--arms", nargs="+", default=["A", "C"], choices=["A", "C"])
    p.add_argument("--pilot", action="store_true", help=f"{PILOT['seeds']} non-panel seeds from {PILOT['offset']}: timing only, blinds hidden")
    p.add_argument("--seeds", type=int, default=None)
    p.add_argument("--workers", type=int, default=None)
    p.add_argument("--out", default=None, help="directory for ckpt/, results.json and summary.txt (resumable)")
    p.add_argument("--record", action="store_true", help="panel only: write the rows to data/jackdaw_<commit>/ (record())")
    p.add_argument("--record-from", default=None, help="record from an earlier --out directory's results.json, no games played")
    args = p.parse_args()
    if args.record_from:
        out = Path(args.record_from)
        saved = json.load(open(out / "results.json"))
        results = {(r["player"], r["arm"]): r["rows"] for r in saved["results"]}
        print("recorded:", ", ".join(record(out, results, saved["n"])))
        return
    from machine import resolve_workers
    workers = resolve_workers(args.workers)
    cfg = PILOT if args.pilot else ss.PANEL
    n = args.seeds or cfg["seeds"]
    seeds = list(range(cfg["offset"], cfg["offset"] + n))
    ckpt = str(Path(args.out) / "ckpt") if args.out and not args.pilot else None
    jobs = [(kind, arm, seeds[i::workers], ckpt) for kind in args.players for arm in args.arms for i in range(workers) if seeds[i::workers]]
    t0 = time.perf_counter()
    with ProcessPoolExecutor(workers) as pool:
        parts = list(pool.map(run_job, jobs))
    results: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for part in parts:
        results[(part["player"], part["arm"])] += part["rows"]
    for key in results:
        results[key].sort(key=lambda r: r["seed"])
    lines = [f"seeds {seeds[0]}..{seeds[-1]} ({n}), workers {workers}, draws {DRAWS}, depth {DEPTH}, wall {time.perf_counter() - t0:.0f} s"]
    if args.pilot:
        for (kind, arm), rows in sorted(results.items()):
            dec = sum(r["player_decisions"] for r in rows)
            lines.append(f"{kind}+{arm}: s/game {np.mean([r['seconds'] for r in rows]):.1f}, player decisions/game {dec / len(rows):.0f}, "
                         f"player s/decision {sum(r['player_seconds'] for r in rows) / max(dec, 1):.3f}, steps/game {np.mean([r['steps'] for r in rows]):.0f}")
        print("\n".join(lines))
        return
    if ("greedy", "A") in results:
        compared, differ = harness_check(results[("greedy", "A")])
        lines.append(f"harness check: greedy+A against the recorded greedy baseline: {compared} seeds compared, {differ} differ "
                     f"-> {'identical' if differ == 0 else 'DIFFERS: the driver changes something outside the shop'}")
        if differ:
            print("\n".join(lines))
            raise SystemExit(1)
    lines += report(results, n)
    print("\n".join(lines))
    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        json.dump({"seed_offset": cfg["offset"], "n": n, "draws": DRAWS, "depth": DEPTH,
                   "results": [{"player": k, "arm": a, "rows": rows} for (k, a), rows in results.items()]}, open(out / "results.json", "w"))
        (out / "summary.txt").write_text("\n".join(lines) + "\n")
        with open(out / "per_seed.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["player", "arm", "seed", "blinds", "ante", "won", "steps"])
            for (k, a), rows in sorted(results.items()):
                for r in rows:
                    w.writerow([k, a, r["seed"], r["blinds"], r["ante"], r["won"], r["steps"]])
        if args.record and not args.pilot:
            print("recorded:", ", ".join(record(out, results, n)))


if __name__ == "__main__":
    main()
