"""Record a teacher's decisions as training examples (the teacher route, notes/decisions/advisor/run10_s1.md).

Each game is played on a "TEACH" deal (never a panel or training deal) with scripted shop C making the
shop and pack decisions, as in the step-0 panel (entry 30). At every other decision, the ones a student
network makes at evaluation (blind select, hand play, cash-out), the recorder saves the student's
observation (the run10 encoding: honest menu, discard menu, 640 actions), the action mask, the teacher's
action, and the reward that followed, so a network can be trained to copy the teacher and its critic to
predict the teacher's returns.

The actor can differ from the labeller (DAgger): with `--student MODEL` and `--beta B`, each decision is
taken by the teacher with probability B and by the student otherwise, while the label is always the
teacher's. Labels are computed before the action, from the same state, so the teacher never sees the
student's choice.

One compressed file per game, `<out>/game_<seed>.npz`, so a stopped run resumes by skipping finished
games. Fields: one array per observation key, `mask` (bool), `label` (teacher's action), `acted`
(the action taken), `reward` (summed over the env steps until the next recorded decision, scripted shop
steps included), `phase`, `return_` (discounted by `--gamma` per recorded decision, the step PPO sees),
`hands_left`, `discards_left`, and the lookahead's option values `v_play` (best play) and `v_discard` (best
discard; NaN where it did not search: a clearing play, no discard left, or another phase).

Usage:
    .balatro/bin/python scripts/record_teacher.py --teacher greedy --games 2 --out /tmp/teach_smoke      # smoke
    .balatro/bin/python scripts/record_teacher.py --teacher lookahead --games 200 --workers 6 --out runs/teacher_data
    .balatro/bin/python scripts/record_teacher.py --teacher lookahead --student runs/bc1/final.zip --beta 0.5 \\
        --games 100 --first-seed 10000 --workers 6 --out runs/teacher_dagger1
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent

PREFIX = "TEACH"
ENV_FLAGS = dict(honest_menu=True, discard_menu=True, actions=640)      # the run10 student encoding


def make_teacher_env(prefix: str = PREFIX):
    """The recording env. prefix "EVAL" gives the panel's deals: only for labelling a student's own panel states
    (teacher01 readout 2); train_bc.py refuses such a folder."""
    from evaluate import make_env
    return make_env(seed_prefix=prefix, **ENV_FLAGS)


def play_and_record(env, teacher, ctrl, seed: int, student=None, beta: float = 1.0, gamma: float = 0.99) -> dict:
    """One game. Mirrors scripted_shop.play_seed's control flow (the controller acts in the shop phases,
    the player everywhere else) and records the player's decisions."""
    rng = np.random.default_rng(seed)
    teacher.start(seed)
    obs, info = env.reset(seed=seed)
    ctrl.start(seed)
    rec: dict[str, list] = {"mask": [], "label": [], "acted": [], "reward": [], "phase": [], "hands_left": [], "discards_left": [],
                            "v_play": [], "v_discard": []}
    obs_keys = sorted(obs)
    for k in obs_keys:
        rec["obs_" + k] = []
    done, steps, illegal_labels, pending = False, 0, 0, None
    while not done:
        raw, phase = env.raw_state, env._phase()  # noqa: SLF001
        ctrl.observe(raw, phase)
        mask = env.action_masks()
        table = env.action_table
        decision = ctrl.act(raw, phase, mask, table)
        if decision is not None:
            a = decision[0]
        else:
            m = ctrl.restrict(raw, phase, mask, table)
            label = int(teacher.predict(obs, action_masks=m)[0])
            opts = getattr(getattr(teacher, "player", None), "last_options", None) or []
            v_play = [v for (kind, _), v in opts if kind == "play"]
            v_disc = [v for (kind, _), v in opts if kind != "play"]
            illegal_labels += int(not m[label])
            if student is not None and rng.random() >= beta:
                a = int(student.predict(obs, action_masks=m, deterministic=True)[0])
            else:
                a = label
            for k in obs_keys:
                rec["obs_" + k].append(np.array(obs[k], copy=True))
            rec["mask"].append(m.copy())
            rec["label"].append(label)
            rec["acted"].append(a)
            rec["reward"].append(0.0)
            rec["phase"].append(phase)
            cr = raw.get("current_round") or {}                     # live counters (the top-level fields are stale:
            rec["hands_left"].append(int(cr.get("hands_left", 0) or 0))         # advisor/teacher01_data.md, 26 Oct)
            rec["discards_left"].append(int(cr.get("discards_left", 0) or 0))
            rec["v_play"].append(max(v_play) if v_play else np.nan)        # the lookahead's option values (NaN when it
            rec["v_discard"].append(max(v_disc) if v_disc else np.nan)     # did not search: shortcut or other phase)
            pending = len(rec["reward"]) - 1
        fa = table[int(a)] if int(a) < len(table) else None
        if fa is not None:
            ctrl.record_action(raw, phase, fa, decision[1] if decision is not None else "")
        obs, r, term, trunc, info = env.step(int(a))
        if pending is not None:
            rec["reward"][pending] += float(r)
        steps += 1
        done = term or trunc
    n = len(rec["label"])
    ret, out = 0.0, np.zeros(n, dtype=np.float32)
    for i in range(n - 1, -1, -1):
        ret = rec["reward"][i] + gamma * ret
        out[i] = ret
    arrays = {k: np.stack(v) for k, v in rec.items() if k.startswith("obs_")} if n else {}
    arrays.update(mask=np.array(rec["mask"], dtype=bool), label=np.array(rec["label"], dtype=np.int64),
                  acted=np.array(rec["acted"], dtype=np.int64), reward=np.array(rec["reward"], dtype=np.float32),
                  phase=np.array(rec["phase"]), return_=out, hands_left=np.array(rec["hands_left"], dtype=np.int16),
                  discards_left=np.array(rec["discards_left"], dtype=np.int16), v_play=np.array(rec["v_play"], dtype=np.float32),
                  v_discard=np.array(rec["v_discard"], dtype=np.float32))
    summary = {"seed": seed, "decisions": n, "steps": steps, "blinds": int(info.get("run/blinds_beaten", 0)),
               "ante": int(info.get("run/ante", 1)), "won": int(bool(info.get("run/won", False))),
               "illegal_labels": illegal_labels, "student_moves": int(np.sum(arrays["acted"] != arrays["label"])) if n else 0}
    return {"arrays": arrays, "summary": summary}


def _job(args: tuple) -> dict:
    seed, out, teacher_kind, student_path, beta, gamma, prefix = args
    path = Path(out) / f"game_{seed}.npz"
    meta = Path(out) / f"game_{seed}.json"
    if path.exists() and meta.exists():
        return json.loads(meta.read_text())
    import scripted_shop as ss
    from lookahead_shop_panel import ScriptedHandModel
    env = make_teacher_env(prefix)
    teacher = ScriptedHandModel(teacher_kind)
    teacher.bind(env)
    student = None
    if student_path:
        from sb3_contrib import MaskablePPO
        student = MaskablePPO.load(student_path, device="cpu")
    t0 = time.perf_counter()
    res = play_and_record(env, teacher, ss.ShopController("C"), seed, student, beta, gamma)
    res["summary"]["seconds"] = round(time.perf_counter() - t0, 2)
    tmp = path.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, **res["arrays"])
    tmp.rename(path)
    meta.write_text(json.dumps(res["summary"]))
    return res["summary"]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--teacher", default="lookahead", help="baselines.ScriptedPlayer kind (lookahead, greedy, ...)")
    p.add_argument("--student", default=None, help="DAgger: a MaskablePPO zip that acts with probability 1 - beta")
    p.add_argument("--beta", type=float, default=1.0)
    p.add_argument("--games", type=int, default=10)
    p.add_argument("--first-seed", type=int, default=0)
    p.add_argument("--gamma", type=float, default=0.99)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--out", required=True)
    p.add_argument("--prefix", default=PREFIX, help='deal prefix; "EVAL" (panel deals) only with --student, for matched-state agreement')
    args = p.parse_args()
    if args.student is None and args.beta != 1.0:
        p.error("--beta needs --student")
    if args.prefix == "EVAL" and args.student is None:
        p.error("--prefix EVAL needs --student (panel deals are for labelling a student's states, never for training data)")
    Path(args.out).mkdir(parents=True, exist_ok=True)
    (Path(args.out) / "config.json").write_text(json.dumps({**vars(args), "prefix": args.prefix, "env": ENV_FLAGS, "shop": "C"}, indent=2))
    jobs = [(s, args.out, args.teacher, args.student, args.beta, args.gamma, args.prefix) for s in range(args.first_seed, args.first_seed + args.games)]
    t0 = time.perf_counter()
    with ProcessPoolExecutor(args.workers) as pool:
        rows = list(pool.map(_job, jobs))
    n = sum(r["decisions"] for r in rows)
    blinds = np.array([r["blinds"] for r in rows])
    print(f"{len(rows)} games, {n} decisions, {sum(r['illegal_labels'] for r in rows)} illegal labels, "
          f"{sum(r['student_moves'] for r in rows)} student moves; blinds {blinds.mean():.2f}; wall {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    main()
