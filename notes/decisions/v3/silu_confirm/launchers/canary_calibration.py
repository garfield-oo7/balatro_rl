"""Calibrate the canary gates at 15M on runs whose outcome is known (prereg: ../prereg.md, "Canary gates").

usage: PYTHONPATH=native/python .venvs/py-j130-fast/bin/python canary_calibration.py OUT.json [probe_steps]
Applies canary_check.py's gates to:
- Fix A `jm_tanh` s1-s3 (20-21 Dec; fidgeted and was stopped): log windows and the checkpoint nearest 15M real steps;
- pre-Fix-A `v3_jm100m` s1-s3 (19 Dec; full entropy, 4-11 moves per episode, 17.00% on V3_DEV): the same at 15M
  steps (its steps count every environment step, sub-steps included).
A gate is useful when it fails the first group and passes the second. Read-only. G1 reads NaN (fails) where a log
never wrote `move/substep_share`, as v3_jm100m's did not."""
import json
import sys
from pathlib import Path

import importlib.util

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("canary_check", HERE / "canary_check.py")
sys.argv = [sys.argv[0], "--probe-only", *sys.argv[1:]]          # canary_check reads argv[1] at import
cc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cc)

H = Path.home() / "personal_projects/balatro_rl"
SWEEP = ("archive/v3_act_jm_sweep", "jobs/v3_act_jm_sweep/run")    # archive first; jobs/ is on the deletion list


def first(paths) -> Path:
    paths = list(paths)
    return next((p for p in paths if p.exists()), paths[0])


GROUPS = {
    "fix_a_jm_tanh": [(first(H / f"{r}/logs/jm_tanh/v3_actjm_jm_tanh_s{k}.log" for r in SWEEP),
                       first(H / f"{r}/runs/jackdaw_1.3.0/v3_actjm_jm_tanh_s{k}/ckpt" for r in SWEEP), k) for k in (1, 2, 3)],
    "pre_fix_v3_jm100m": [(H / f"jobs/v3jm100m/run/logs/v3_jm100m_s{k}.log",
                           H / f"jobs/v3jm100m/run/runs/jackdaw_1.3.0/v3_jm100m_s{k}/ckpt", k) for k in (1, 2, 3)],
}
AT = 15_000_000


def nearest_ckpt(d: Path) -> Path:
    return min(d.glob("ppo_*_steps.zip"), key=lambda p: abs(int(p.name.split("_")[1]) - AT))


def main() -> None:
    out, steps = Path(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 4000
    res = {}
    for group, copies in GROUPS.items():
        for log, ck, k in copies:
            ws = [w for w in cc.windows(log) if w["total_timesteps"] <= AT]
            c = {"real_steps": ws[-1]["total_timesteps"], "substep_share": cc.last5(ws, "substep_share"),
                 "cap_hits": cc.last5(ws, "cap_hits"), "moves": cc.last5(ws, "moves"),
                 "reroll_share": cc.last5(ws, "", cc.reroll_share)}
            c["run_b_reroll_share"] = cc.run_b_reroll(k, c["real_steps"])
            c["probe"] = cc.probe(nearest_ckpt(ck), steps)
            p = c["probe"]
            c["gates"] = {"G1_substep_share": c["substep_share"] < 0.15, "G2_cap_hits": c["cap_hits"] < 1.0,
                          "G4_p_move": p["p_move_offered"] < 0.5}
            c["diagnostics"] = {"reroll_vs_run_b": c["reroll_share"] / c["run_b_reroll_share"],
                                "h_real_gap": p["h_real_move_offered"] - p["h_real_no_move"]}
            res[f"{group}_s{k}"] = c
            print(f"{group} s{k}: steps {c['real_steps']:.3g} share {c['substep_share']:.3f} cap {c['cap_hits']:.2f} "
                  f"moves {c['moves']:.1f} reroll {c['reroll_share']:.4f}/{c['run_b_reroll_share']} p_move "
                  f"{p['p_move_offered']:.3f} h_gap {c['diagnostics']['h_real_gap']:.3f} {c['gates']}",
                  flush=True)
    out.write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
