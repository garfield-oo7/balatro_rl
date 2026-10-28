"""gapw01 fact-finding: how noisy is the teacher's value gap |v_discard - v_play|?

A recorded teacher game (record_teacher.py) is replayed with its recorded actions in a fresh recording env (shop C in
the shop phases, as slot_map_check.py does); every recorded observation must come back bit for bit. At each hand
decision the lookahead (lookahead_shop_panel DRAWS, DEPTH) searches the same state again with several rngs:
- rep 0: the recording's own rng (seeded by the game seed, advanced only by the searches, in the same order), so its
  v_play and v_discard must equal the recorded ones: the check that the replay reproduces the teacher;
- reps 1..R: fresh rngs seeded by (game seed, rep): independent re-estimates of the same two values.
Rows (one per searched decision: recorded values and each rep's) go to --out as CSV; the summary (test-retest of the
gap and of its sign, by recorded-gap bin) is printed. Searching does not change the game: the replay check covers it.

Usage:
    .balatro/bin/python scripts/gap_noise_check.py --data runs/teacher01_data --seeds 8 11 13 --reps 2 --workers 4 --out data/gapw01/gap_noise.csv
"""
from __future__ import annotations

import argparse
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))


def search(player, table) -> tuple[float, float]:
    player.last_options = None
    player.hand_action(table)
    opts = player.last_options or []
    vp = [v for (k, _), v in opts if k == "play"]
    vd = [v for (k, _), v in opts if k != "play"]
    return (max(vp) if vp else np.nan, max(vd) if vd else np.nan)


def replay_game(args: tuple) -> dict:
    path, reps = args
    import scripted_shop as ss
    from balatro_wrappers import run_wrapper_of
    from baselines import ScriptedPlayer
    from lookahead_shop_panel import DEPTH, DRAWS
    from record_teacher import make_teacher_env
    z = np.load(path)
    seed = int(Path(path).stem.split("_")[1])
    keys = [k[4:] for k in z.files if k.startswith("obs_")]
    env, ctrl = make_teacher_env(), ss.ShopController("C")
    players = [ScriptedPlayer("lookahead", DRAWS, DEPTH, seed=0) for _ in range(reps + 1)]
    for r, pl in enumerate(players):
        pl.env = run_wrapper_of(env)
        pl.look.rng = np.random.default_rng(seed if r == 0 else [seed, r])
    obs, _ = env.reset(seed=seed)
    ctrl.start(seed)
    rows, i, done = [], 0, False
    while not done:
        raw, phase = env.raw_state, env._phase()  # noqa: SLF001
        ctrl.observe(raw, phase)
        mask, table = env.action_masks(), env.action_table
        decision = ctrl.act(raw, phase, mask, table)
        if decision is None:
            if i >= len(z["label"]) or not all(np.array_equal(obs[k], z["obs_" + k][i]) for k in keys):
                return {"game": path, "replay_ok": False, "at": i, "rows": rows}
            if phase == "selecting_hand" and not np.isnan(z["v_play"][i]) and not np.isnan(z["v_discard"][i]):
                vals = [search(pl, table) for pl in players]
                row = {"seed": seed, "i": i, "v_play": float(z["v_play"][i]), "v_discard": float(z["v_discard"][i])}
                for r, (vp, vd) in enumerate(vals):
                    row[f"vp{r}"], row[f"vd{r}"] = vp, vd
                rows.append(row)
            elif phase == "selecting_hand":
                players[0].hand_action(table)            # rep 0 consumes the rng exactly as the recording did
            a = int(z["acted"][i])
            i += 1
        else:
            a = decision[0]
        fa = table[a] if a < len(table) else None
        if fa is not None:
            ctrl.record_action(raw, phase, fa, decision[1] if decision is not None else "")
        obs, _, term, trunc, _ = env.step(a)
        done = term or trunc
    return {"game": path, "replay_ok": i == len(z["label"]), "rows": rows}


def summarize(rows: list[dict], reps: int) -> list[str]:
    g0 = np.array([r["v_discard"] - r["v_play"] for r in rows])
    rep0 = np.array([r["vd0"] - r["vp0"] for r in rows])
    out = [f"searched decisions {len(rows)}; rep 0 reproduces the recorded gap on {int(np.sum(np.isclose(rep0, g0)))}"]
    bins = [(0, 0), (1e-9, 0.1), (0.1, 0.2), (0.2, 0.4), (0.4, 1.01)]
    for r in range(1, reps + 1):
        gr = np.array([x[f"vd{r}"] - x[f"vp{r}"] for x in rows])
        out.append(f"rep {r}: corr(recorded gap, re-search gap) {np.corrcoef(g0, gr)[0, 1]:.3f}; sd of the difference {np.std(gr - g0):.3f}")
        for lo, hi in bins:
            sel = (np.abs(g0) == 0) if hi == 0 else (np.abs(g0) >= lo) & (np.abs(g0) < hi)
            if sel.any():
                same = np.mean(np.sign(gr[sel]) == np.sign(g0[sel]))
                out.append(f"  recorded |gap| in [{lo:.1f}, {hi:.1f}): n {int(sel.sum())}, same sign {same:.2f}, "
                           f"mean |re-search gap| {np.mean(np.abs(gr[sel])):.3f} (recorded {np.mean(np.abs(g0[sel])):.3f})")
    if reps >= 2:
        g1 = np.array([x["vd1"] - x["vp1"] for x in rows])
        g2 = np.array([x["vd2"] - x["vp2"] for x in rows])
        out.append(f"fresh vs fresh (reps 1, 2): corr {np.corrcoef(g1, g2)[0, 1]:.3f}; sd of one search's gap error ~ {np.std(g1 - g2) / np.sqrt(2):.3f}")
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--data", required=True)
    p.add_argument("--seeds", type=int, nargs="+", required=True)
    p.add_argument("--reps", type=int, default=2)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    jobs = [(str(Path(args.data) / f"game_{s}.npz"), args.reps) for s in args.seeds]
    with ProcessPoolExecutor(args.workers) as pool:
        res = list(pool.map(replay_game, jobs))
    bad = [r["game"] for r in res if not r["replay_ok"]]
    rows = [x for r in res if r["replay_ok"] for x in r["rows"]]
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"games {len(res)}, replay failures {len(bad)} {bad}")
    print("\n".join(summarize(rows, args.reps)))


if __name__ == "__main__":
    main()
