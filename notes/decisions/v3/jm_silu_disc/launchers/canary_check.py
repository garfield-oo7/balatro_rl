"""Pass/fail gates of the joker-moves sub-step discount canary (prereg: notes/decisions/v3/jm_silu_disc/prereg.md).

usage: PYTHONPATH=<job>/run/native/python <job>/run/.venvs/py-j130-fast/bin/python canary_check.py JOB OUT.json [probe_steps]
       canary_check.py --probe-only MODEL OUT.json [probe_steps]
Exit 0 for PASS, 1 for FAIL, 2 for INCOMPLETE."""
import json
import re
import sys
from pathlib import Path

import numpy as np
import torch as th

JOB = Path(sys.argv[1])
_HERE = Path(__file__).resolve().parent
SCRIPTS = (JOB / "run/scripts" if sys.argv[1] != "--probe-only"
           else next(d for d in (_HERE / "run/scripts", _HERE.parents[4] / "scripts") if (d / "native_env.py").is_file()))
sys.path.insert(0, str(SCRIPTS))
import native_env  # noqa: E402
import v3_policy  # noqa: E402
from sb3_contrib import MaskablePPO  # noqa: E402

BATCH = "canary_jm_silu"
RUN = "v3_jmsilu_canary_jm_silu"
SEEDS = (1, 2, 3)
RUNB_LOGS = Path.home() / "personal_projects/balatro_rl/jobs/v3noao100m_na_b1b2/run/logs"
V3_BASE = dict(obs_version="v3", actions=2304, honest_menu=True, discard_menu=True, shop_actions=True, max_steps=1000,
               reward_mode="v3", shop_visit_cap=30)
KEYS = ("total_timesteps", "substep_share", "cap_hits", "moves", "Reroll", "SwapJokersLeft", "SwapJokersRight",
        "win_rate", "mean_ante_reached")


def windows(log: Path) -> list[dict]:
    out, cur = [], {}
    for line in log.read_text(errors="replace").splitlines():
        m = re.match(r"^\|\s+([A-Za-z_/]+)\s+\|\s+([-+0-9.e]+)\s+\|$", line)
        if m and m.group(1) in KEYS:
            cur[m.group(1)] = float(m.group(2))
        elif line.startswith("---") and cur.get("total_timesteps") is not None:
            out.append(cur)
            cur = {}
    return out


def reroll_share(w: dict) -> float:
    return w.get("Reroll", 0.0) / max(1e-9, 1.0 - w.get("SwapJokersLeft", 0.0) - w.get("SwapJokersRight", 0.0))


def last5(ws: list[dict], key: str, f=None) -> float:
    vals = [f(w) for w in ws[-5:]] if f else [w[key] for w in ws if key in w][-5:]
    return float(np.mean(vals)) if vals else float("nan")


def run_b_reroll(k: int, step: float) -> float | None:
    logs = sorted(RUNB_LOGS.rglob(f"v3_noao100m_na_b1b2_s{k}.log"))
    if not logs:
        return None
    ws = [w for w in windows(logs[0]) if "Reroll" in w]
    near = sorted(ws, key=lambda w: abs(w["total_timesteps"] - step))[:5]
    return float(np.mean([reroll_share(w) for w in near])) if near else None


def newest_model(rd: Path) -> Path | None:
    if (rd / "final.zip").is_file():
        return rd / "final.zip"
    ckpts = list((rd / "ckpt").glob("ppo_*_steps.zip")) if (rd / "ckpt").is_dir() else []
    return max(ckpts, key=lambda p: int(p.name.split("_")[1])) if ckpts else None


def probe(model_path: Path, steps: int) -> dict:
    model = MaskablePPO.load(str(model_path), device="cpu")
    pol = model.policy
    pol.set_training_mode(False)
    env = native_env.NativeEnv(**V3_BASE, joker_moves=True)
    deal = 1098950
    obs, _ = env.reset(seed=deal)
    on, off = [], []
    with th.no_grad():
        for _ in range(steps):
            mask = env.action_masks()
            ot, _ = pol.obs_to_tensor(obs)
            mk = th.from_numpy(mask[None]).bool()
            if float(ot["pending"][0, 0]) > 0.5:
                logits = pol.get_distribution(ot, action_masks=mk).distribution.logits
                move = th.zeros_like(mk)
                refs = ot["move_refs"][0]
                for r in refs[refs[:, 0] > 0.5]:
                    move[0, int(round(float(r[1])))] = True
                move &= mk
                real = mk & ~move
                if real.any():
                    h = float(v3_policy._masked_real_entropy(logits, real))
                    p_m = float((th.softmax(logits, -1) * move).sum())
                    (on if move.any() else off).append((p_m, h))
            act, _ = model.predict(obs, action_masks=mask, deterministic=False)
            obs, _, term, trunc, _ = env.step(int(act))
            if term or trunc:
                deal += 1
                obs, _ = env.reset(seed=deal)
    env.close()
    mean = lambda xs, i: float(np.mean([x[i] for x in xs])) if xs else float("nan")  # noqa: E731
    return {"model": str(model_path), "rows_move_offered": len(on), "rows_no_move": len(off),
            "p_move_offered": mean(on, 0), "h_real_move_offered": mean(on, 1), "h_real_no_move": mean(off, 1)}


def main() -> int:
    if sys.argv[1] == "--probe-only":
        r = probe(Path(sys.argv[2]), int(sys.argv[4]) if len(sys.argv) > 4 else 4000)
        Path(sys.argv[3]).write_text(json.dumps(r, indent=1))
        print(r)
        return 0
    out, steps = Path(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 4000
    th.set_num_threads(2)
    res, ok, complete = {}, True, True
    stopped = JOB / f"run/logs/{BATCH}/guard.STOPPED"
    res["guard_stopped"] = stopped.read_text().strip() if stopped.is_file() else None
    complete &= res["guard_stopped"] is None
    for k in SEEDS:
        logs = list((JOB / f"run/logs/{BATCH}").glob(f"{RUN}_s{k}.log"))
        ws = windows(logs[0]) if logs else []
        step = ws[-1]["total_timesteps"] if ws else 0.0
        c = {"real_steps": step, "substep_share": last5(ws, "substep_share"), "cap_hits": last5(ws, "cap_hits"),
             "moves": last5(ws, "moves"), "reroll_share": last5(ws, "", reroll_share), "win_rate": last5(ws, "win_rate"),
             "mean_ante_reached": last5(ws, "mean_ante_reached")}
        c["run_b_reroll_share"] = run_b_reroll(k, step) if ws else None
        rd = JOB / f"run/runs/jackdaw_1.3.0/{RUN}_s{k}"
        c["final_zip"] = (rd / "final.zip").is_file()
        complete &= c["final_zip"]
        mdl = newest_model(rd)
        if mdl is None:
            c["probe"] = None
            c["gates"] = {"G1_substep_share": False, "G2_cap_hits": False, "G4_p_move": False}
            c["diagnostics"] = {"reroll_vs_run_b": None, "h_real_gap": None}
            ok = False
        else:
            c["probe"] = probe(mdl, steps)
            p = c["probe"]
            c["gates"] = {"G1_substep_share": bool(c["substep_share"] < 0.15), "G2_cap_hits": bool(c["cap_hits"] < 1.0),
                          "G4_p_move": bool(p["p_move_offered"] < 0.5)}
            c["diagnostics"] = {"reroll_vs_run_b": (c["reroll_share"] / c["run_b_reroll_share"]
                                                    if c["run_b_reroll_share"] else None),
                                "h_real_gap": p["h_real_move_offered"] - p["h_real_no_move"]}
            ok &= all(c["gates"].values())
        res[f"s{k}"] = c
        print(f"s{k}: {json.dumps(c)}", flush=True)
    res["verdict"] = "FAIL" if not ok else ("PASS" if complete else "INCOMPLETE")
    out.write_text(json.dumps(res, indent=1))
    print(f"canary {res['verdict']}")
    return {"PASS": 0, "FAIL": 1, "INCOMPLETE": 2}[res["verdict"]]


if __name__ == "__main__":
    raise SystemExit(main())
