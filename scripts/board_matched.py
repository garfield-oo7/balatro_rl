"""Board-matched hand play: run08 pre-registration readout 2b (notes/decisions/run08_preregistration.md).

Which hand player clears the blinds a run died on, when every player gets the same board and the
same deck order? For each panel game of a "fatal" agent J with scripted shop C (recorded rows in
data/jackdaw_<installed commit>/shop_baseline/<J>+shopC/), the game is played again exactly (play_seed with
ShopController("C"); checked against the recorded blinds and steps), then from the first hand of
the blind it died on, other models play that blind until it resolves (failure_analysis.play_blind):

  players    every model of the --players sets whose training seed K differs from J's
             (forward pass: run08_sK and run07_sK on run07_sJ's fatal blinds; the reverse pass,
             the control, swaps the fatal agent: the same players on run08_sJ's fatal blinds)
  plays      greedy once, and sampled 8 times with torch.manual_seed(panel seed x 100 + t)
  self check J itself, greedy, from the same point: it must not clear (the recorded game did not)

Recipes (scripted_shop.recipe_flags): each model plays in its own recipe's env. A player of the fatal
agent's recipe gets the fatal game replayed by action index, as before; a player of another recipe
(run10: discard menu, 640 slots) gets it replayed by action (failure_analysis.replay with the recorded
FactoredActions), because jackdaw subsamples a table past 500 slots at random and an index can then name
another action. The subsampling rng is the env's own, not the game's, so the board, deck order and money
at the fatal blind are the same in both envs (tests/test_recipe_readouts.py); every such replay is
checked against the fatal agent's game state and counted in column x_<player> (the summary's gate line).

Readout per fatal blind and side (the two --players sets; run08, run07 by default): the share of that side's players that clear it
greedy, and the mean share of the 8 sampled plays that clear it; the paired per-blind difference
(run08 - run07) with a 95% CI (1.96 sd / sqrt n), pooled and per death-ante band. Also reported:
"cleared by the rule" (greedy, or >= 2 of 8 sampled, failure_analysis's in-reach rule for one model).

Usage:
    .balatro/bin/python scripts/board_matched.py --fatal run07 --seeds 4 --models run07_s1 --out /tmp/bm   # smoke
    .balatro/bin/python scripts/board_matched.py --fatal run07 --players run08 run07 --workers 12        # forward
    .balatro/bin/python scripts/board_matched.py --fatal run08 --players run08 run07 --workers 12        # reverse
    .balatro/bin/python scripts/board_matched.py --fatal run07 --players run10 run07 --workers 2 \
        --out data/jackdaw_ca0c061/board_matched_run10 --ckpt runs/board_matched_run10                   # run10 readout 2
    .balatro/bin/python scripts/board_matched.py --fatal run07 --summarize
Writes data/jackdaw_<installed commit>/board_matched/<fatal>_fatal.csv and summary_<fatal>_fatal.txt.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import raw_files as rf  # noqa: E402
import failure_analysis as fa  # noqa: E402
from reevaluate import data_dir  # noqa: E402
import scripted_shop as ss  # noqa: E402
from evaluate import make_env  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = data_dir() / "board_matched"
N_SAMPLED = 8


def fatal_game(model, ctrl: ss.ShopController, seed: int, flags: dict | None = None) -> tuple[dict, list[int] | None, list | None]:
    """Play the panel game of `model` (its recipe's env: `flags`) with shop C; (row, action indices and
    FactoredActions before the fatal blind's first hand), or (row, None, None) if the run was won or never
    reached a blind."""
    env = fa.Recorder(make_env(honest_menu=True, **(flags or {})))
    row = ss.play_seed(env, model, ctrl, seed)
    if row["won"] or not env.starts:
        return row, None, None
    start, name = env.starts[-1]
    row["blind_name"] = name
    return row, env.actions[:start], env.facts[:start]


def fatal_point(model, ctrl: ss.ShopController, seed: int, flags: dict | None = None) -> tuple[dict, list[int] | None]:
    row, prefix, _ = fatal_game(model, ctrl, seed, flags)
    return row, prefix


def clears(model, seed: int, prefix: list, deterministic: bool, torch_seed: int | None = None, flags: dict | None = None) -> int:
    """1 if `model` clears the blind that starts after `prefix` on this panel seed, in its recipe's env
    (`flags`; prefix: indices of that recipe's env, or FactoredActions)."""
    import torch
    if torch_seed is not None:
        torch.manual_seed(torch_seed)
    e, obs = fa.replay(seed, prefix, **(flags or {}))
    return int(fa.play_blind(e, obs, lambda ee, oo: model.predict(oo, action_masks=ee.action_masks(), deterministic=deterministic)[0])[0])


def players_for(fatal_agent: str, player_runs: list[str]) -> list[tuple[str, str]]:
    """Every model of the player sets whose training seed differs from the fatal agent's."""
    k = ss.seed_of(fatal_agent)
    return [(a, p) for run in player_runs for a, p in ss.model_set(run) if ss.seed_of(a) != k]


def run_chunk(job: tuple) -> list[dict]:
    fatal_agent, fatal_path, player_runs, seeds = job
    from sb3_contrib import MaskablePPO
    load = lambda p: MaskablePPO.load(str(ROOT / p), device="cpu")  # noqa: E731
    fatal = load(fatal_path)
    players = [(a, load(p)) for a, p in players_for(fatal_agent, player_runs)]
    recorded = {int(r["seed"]): r for r in csv.DictReader(rf.open_text(fa.RUNS / f"{fatal_agent}+shopC" / "runs.csv"))}
    ctrl = ss.ShopController("C")
    fflags = ss.recipe_flags(fatal_agent)
    out = []
    for seed in seeds:
        row, prefix, facts = fatal_game(fatal, ctrl, seed, fflags)
        rec = recorded.get(seed)
        r = {"fatal_agent": fatal_agent, "seed": seed, "blinds": row["blinds"], "ante": row["ante"], "won": row["won"],
             "replay_matches": int(rec is not None and int(rec["blinds"]) == row["blinds"] and int(rec["steps"]) == row["steps"])}
        if prefix is not None:
            e, _ = fa.replay(seed, prefix, **fflags)
            blind = e.raw_state.get("blind")
            r.update(blind_name=row["blind_name"], boss=int(bool(getattr(blind, "boss", False))),
                     death_ante=int(e.raw_state["round_resets"]["ante"]), self_greedy=clears(fatal, seed, prefix, True, flags=fflags))
            for a, m in players:
                fl = ss.recipe_flags(a)
                pre = prefix if fl == fflags else facts             # same recipe: by index (bit-identical to before); else by action
                if fl != fflags:                                    # gate: the by-action replay reaches the fatal agent's game, no forced step
                    ep, _ = fa.replay(seed, pre, **fl)
                    r[f"x_{a}"] = int(not fa.same_game(e, ep) and ep.forced_steps == 0)
                r[f"g_{a}"] = clears(m, seed, pre, True, flags=fl)
                r[f"s_{a}"] = sum(clears(m, seed, pre, False, seed * 100 + t, fl) for t in range(N_SAMPLED))
        out.append(r)
    return out


def _paired(a: np.ndarray, b: np.ndarray) -> str:
    d = b - a
    ci = 1.96 * float(d.std(ddof=1)) / math.sqrt(len(d)) if len(d) > 1 else float("nan")
    return f"{a.mean():.1%} -> {b.mean():.1%}, diff {d.mean():+.1%} +/- {ci:.1%}"


def summarize(rows: list[dict], sides: tuple[str, str] = ("run07", "run08")) -> list[str]:
    """Per fatal blind: each side's greedy share, sampled share and rule share over its players;
    paired difference (sides[1] - sides[0]) pooled, per band, and per player model."""
    deaths = [r for r in rows if r.get("blind_name")]
    lines = [f"games {len(rows)}, replay matches {sum(int(r['replay_matches']) for r in rows)}, wins {sum(int(r['won']) for r in rows)}, "
             f"fatal blinds {len(deaths)}; self check (the fatal agent greedy clears its own fatal blind; must be 0): "
             f"{sum(int(r['self_greedy']) for r in deaths)}"]
    if not deaths:
        return lines
    xs = [int(r[k]) for r in deaths for k in r if k.startswith("x_") and r[k] not in (None, "")]
    if xs:
        lines.append(f"cross-recipe replay check (a player of another recipe reaches the same game state with no forced step; "
                     f"must be all): {sum(xs)} of {len(xs)}")
    cols = [k[2:] for k in deaths[0] if k.startswith("g_")]
    side_cols = {s: [c for c in cols if c.split("_s")[0] == s] for s in sides}
    lines.append("players: " + "; ".join(f"{s}: {' '.join(side_cols[s])}" for s in sides))

    def per_blind(rs, side, kind):
        return np.array([one(r, side, kind) for r in rs])

    def one(r, side, kind):
        cs = [c for c in side_cols[side] if r.get(f"g_{c}") not in (None, "")]     # this row's players (K != J)
        if kind == "greedy":
            return np.mean([int(r[f"g_{c}"]) for c in cs])
        if kind == "sampled":
            return np.mean([int(r[f"s_{c}"]) / N_SAMPLED for c in cs])
        return np.mean([bool(int(r[f"g_{c}"]) or int(r[f"s_{c}"]) >= 2) for c in cs])

    for name, lo, hi in (("all", 1, 99),) + fa.BANDS:
        rs = [r for r in deaths if lo <= int(r["death_ante"]) <= hi]
        if not rs:
            continue
        lines.append(f"{name} ({len(rs)} fatal blinds), share cleared {sides[0]} -> {sides[1]}:")
        for kind in ("greedy", "sampled", "rule"):
            lines.append(f"  {kind:8s} {_paired(per_blind(rs, sides[0], kind), per_blind(rs, sides[1], kind))}")
    lines.append("per player model (the fatal blinds of the other two seeds): greedy share, sampled share")
    for c in cols:
        rs = [r for r in deaths if r.get(f"g_{c}") not in (None, "")]
        lines.append(f"  {c}: greedy {np.mean([int(r[f'g_{c}']) for r in rs]):.1%} of {len(rs)} fatal blinds, "
                     f"sampled {np.mean([int(r[f's_{c}']) / N_SAMPLED for r in rs]):.1%}")
    for k in sorted({ss.seed_of(r["fatal_agent"]) for r in deaths}):
        rs = [r for r in deaths if ss.seed_of(r["fatal_agent"]) == k]
        lines.append(f"on {rs[0]['fatal_agent']}'s {len(rs)} fatal blinds: greedy " +
                     _paired(per_blind(rs, sides[0], "greedy"), per_blind(rs, sides[1], "greedy")) +
                     "; sampled " + _paired(per_blind(rs, sides[0], "sampled"), per_blind(rs, sides[1], "sampled")))
    return lines


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--fatal", default="run07", help="model set whose recorded shop C games give the fatal blinds")
    p.add_argument("--players", nargs="+", default=["run08", "run07"], help="model sets that play those blinds (K != J)")
    p.add_argument("--models", nargs="*", default=None, help="subset of the fatal set's agents")
    p.add_argument("--seeds", type=int, default=300)
    p.add_argument("--seed-offset", type=int, default=100_000)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--chunk", type=int, default=10)
    p.add_argument("--out", default=str(OUT))
    p.add_argument("--summarize", action="store_true", help="only re-read the CSV in --out and print the summary")
    p.add_argument("--ckpt", default=str(ROOT / "runs" / "board_matched"), help="directory for the resumable per-chunk log ('' to disable)")
    args = p.parse_args()
    out = Path(args.out)
    csv_path, sum_path = out / f"{args.fatal}_fatal.csv", out / f"summary_{args.fatal}_fatal.txt"
    sides = tuple(reversed(args.players)) if len(args.players) == 2 else ("run07", "run08")   # (base, new): run07 -> run08 by default
    if args.summarize:
        text = "\n".join(summarize(list(csv.DictReader(open(csv_path))), sides))
        print(text)
        sum_path.write_text(text + "\n")
        return
    fatal = [m for m in ss.model_set(args.fatal) if args.models is None or m[0] in args.models]
    seeds = list(range(args.seed_offset, args.seed_offset + args.seeds))
    jobs = [(a, path, args.players, seeds[i:i + args.chunk]) for a, path in fatal for i in range(0, len(seeds), args.chunk)]
    # resumable: every finished chunk is appended to <fatal>_fatal.jsonl under --ckpt; a restart skips those
    # (fatal agent, seed) pairs. Every row depends only on its own seed, so a resumed pass gives the same rows.
    done: dict[tuple[str, int], dict] = {}
    ck = Path(args.ckpt) / f"{args.fatal}_fatal.jsonl" if args.ckpt else None
    if ck is not None and ck.exists():
        for line in open(ck):
            if line.strip():
                d = json.loads(line)
                if d.get("players") == args.players:
                    done[(d["row"]["fatal_agent"], d["row"]["seed"])] = d["row"]
    todo = [(a, path, pl, [x for x in ss_ if (a, x) not in done]) for a, path, pl, ss_ in jobs]
    todo = [j for j in todo if j[3]]
    print(f"{len(done)} rows from the checkpoint, {sum(len(j[3]) for j in todo)} games to play in {len(todo)} chunks", flush=True)

    def keep(res: list[dict]) -> None:
        for r in res:
            done[(r["fatal_agent"], r["seed"])] = r
        if ck is not None:
            ck.parent.mkdir(parents=True, exist_ok=True)
            with open(ck, "a") as f:
                for r in res:
                    f.write(json.dumps({"players": args.players, "row": r}) + "\n")
    if args.workers > 1:
        with ProcessPoolExecutor(args.workers) as ex:
            futs = [ex.submit(run_chunk, j) for j in todo]
            for n, fut in enumerate(as_completed(futs), 1):
                keep(fut.result())
                print(f"chunk {n}/{len(todo)} done", flush=True)
    else:
        for j in todo:
            keep(run_chunk(j))
    rows = list(done.values())
    out.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows if r.get("blind_name") for k in r)) or list(rows[0])
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, restval="")
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["fatal_agent"], r["seed"])))
    text = "\n".join(summarize(list(csv.DictReader(open(csv_path))), sides))
    print(text)
    sum_path.write_text(text + "\n")


if __name__ == "__main__":
    main()
