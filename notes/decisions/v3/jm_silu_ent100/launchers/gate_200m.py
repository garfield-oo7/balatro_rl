"""Gate deciding whether Batch 1 (3x300M) launches after Batch 0 (3x200M) in v3_jm_silu_ent100.

Reads ONLY the validated V3_DEV panel via panel_valid.validated_summary (recomputed from results.json.gz)
and the Batch 0 training logs.
usage: PYTHONPATH=<job>/run/native/python <job>/run/.venvs/py-j130-fast/bin/python gate_200m.py JOB OUT.json
Exit 0 for PASS, 1 for FAIL.
"""
import json
import math
import re
import sys
from pathlib import Path

JOB = Path(sys.argv[1])
OUT = Path(sys.argv[2])
sys.path.insert(0, str(JOB / "run/scripts"))
import panel_valid  # noqa: E402

BATCH = "jm_silu_200m_ent100"
RUN = "v3_ent100_jm200"
SEEDS = (1, 2, 3)


def last5_substep_share(log_path: Path) -> float:
    vals = []
    if log_path.is_file():
        for line in log_path.read_text(errors="replace").splitlines():
            m = re.match(r"^\|\s+substep_share\s+\|\s+([-+0-9.e]+)\s+\|$", line)
            if m:
                vals.append(float(m.group(1)))
    if not vals:
        return float("nan")
    tail = vals[-5:]
    return sum(tail) / len(tail)


def main() -> int:
    eval_dir = JOB / f"run/eval/{RUN}_s1-3_{BATCH}_dev"
    valid_marker = eval_dir.with_suffix(".VALID")
    stopped = JOB / f"run/logs/{BATCH}/guard.STOPPED"
    guard_stopped = stopped.read_text().strip() if stopped.is_file() else None

    res = {
        "batch": BATCH,
        "run": RUN,
        "valid_marker": valid_marker.is_file(),
        "guard_stopped": guard_stopped,
    }
    if not valid_marker.is_file() or guard_stopped is not None:
        res["verdict"] = "FAIL"
        res["reason"] = "missing .VALID marker or guard stopped"
        OUT.write_text(json.dumps(res, indent=1) + "\n")
        print(f"gate_200m FAIL: {res['reason']}")
        return 1

    try:
        summary = panel_valid.validated_summary(eval_dir, run=RUN, seeds=SEEDS)
    except SystemExit as e:
        res["verdict"] = "FAIL"
        res["reason"] = f"panel_valid failed: {e}"
        OUT.write_text(json.dumps(res, indent=1) + "\n")
        print(f"gate_200m FAIL: {res['reason']}")
        return 1

    copies = {}
    all_final = True
    no_fidget = True
    no_collapse = True
    active_move_copies = 0
    for k in SEEDS:
        name = f"{RUN}_s{k}"
        c = summary["copies"][name]
        final_ok = (JOB / f"run/runs/jackdaw_1.3.0/{name}/final.zip").is_file()
        all_final &= final_ok
        sh5 = last5_substep_share(JOB / f"run/logs/{BATCH}/{name}.log")
        jm = c.get("joker_moves") or {}
        moves_g = float(jm.get("moves_per_game", 0.0))
        cap_hits_g = float(jm.get("cap_hits_total", 0)) / max(1, int(c["games"]))
        wr = float(c["win_rate"])
        copy_no_fidget = (math.isfinite(sh5) and sh5 < 0.25 and cap_hits_g < 1.0)
        copy_active = moves_g >= 1.0
        copy_no_collapse = wr >= 0.20
        no_fidget &= copy_no_fidget
        no_collapse &= copy_no_collapse
        if copy_active:
            active_move_copies += 1
        copies[f"s{k}"] = {
            "final_zip": final_ok,
            "win_rate": wr,
            "moves_per_game": moves_g,
            "cap_hits_per_game": cap_hits_g,
            "train_last5_substep_share": sh5,
            "active_moves": copy_active,
            "no_fidget": copy_no_fidget,
            "no_collapse": copy_no_collapse,
        }

    pooled_wr = float(summary["pooled"]["win_rate"])
    gates = {
        "G0_complete_valid": bool(all_final and valid_marker.is_file() and guard_stopped is None),
        "G1_no_fidget": bool(no_fidget),
        "G2_starvation_fixed_ge2": bool(active_move_copies >= 2),
        "G3_pooled_ge_36pct_no_collapse": bool(pooled_wr >= 0.36 and no_collapse),
    }
    passed = all(gates.values())
    res["pooled_win_rate"] = pooled_wr
    res["active_move_copies"] = active_move_copies
    res["copies"] = copies
    res["gates"] = gates
    res["verdict"] = "PASS" if passed else "FAIL"
    OUT.write_text(json.dumps(res, indent=1) + "\n")
    print(f"gate_200m {res['verdict']} (pooled={pooled_wr*100:.2f}%, active_moves={active_move_copies}/3, gates={gates})")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
