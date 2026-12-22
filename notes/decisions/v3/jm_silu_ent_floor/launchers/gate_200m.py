"""Entropy-aware branching gate for v3_jm_silu_ent_floor (Sharpened Option A).

Reads ONLY the validated V3_DEV panel via panel_valid.validated_summary (recomputed from results.json.gz)
and the Batch 0 training logs.

usage:
  PYTHONPATH=<job>/run/native/python <job>/run/.venvs/py-j130-fast/bin/python gate_200m.py JOB OUT.json

Exit codes:
  0 = PASS_300M       -> launch Batch 1 (3x300M, ent 0.020 -> 0.005 over 300M)
  2 = FALLBACK_ENT010 -> launch Batch 2 (3x200M, ent 0.020 -> 0.010 over 200M)
  1 = STOP            -> stop cleanly without launching Batch 1 or Batch 2
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

BATCH = "jm_silu_200m_ent020_005"
RUN = "v3_entfl_jm200_e020_005"
SEEDS = (1, 2, 3)

KV_RE = re.compile(r"^\|\s+([A-Za-z0-9_./-]+)\s+\|\s+([-+0-9.e]+)\s+\|$")


def parse_log_metrics(log_path: Path) -> tuple[float, float]:
    """Return (last5_substep_share, mean_h150) from one training log."""
    if not log_path.is_file():
        return float("nan"), float("nan")
    blocks: list[dict[str, float]] = []
    cur: dict[str, float] = {}
    for line in log_path.read_text(errors="replace").splitlines():
        if line.startswith("----") and cur:
            if "total_timesteps" in cur:
                blocks.append(cur)
                cur = {}
        else:
            m = KV_RE.match(line)
            if m:
                try:
                    cur[m.group(1)] = float(m.group(2))
                except ValueError:
                    pass
    if cur and "total_timesteps" in cur:
        blocks.append(cur)

    sub_vals = [b["substep_share"] for b in blocks if "substep_share" in b]
    sh5 = sum(sub_vals[-5:]) / len(sub_vals[-5:]) if sub_vals else float("nan")

    h150_vals = [
        -b["entropy_loss"]
        for b in blocks
        if 145_000_000 <= b.get("total_timesteps", 0.0) <= 155_000_000 and "entropy_loss" in b
    ]
    h150 = sum(h150_vals) / len(h150_vals) if h150_vals else float("nan")
    return sh5, h150


def evaluate_gate(job_dir: Path, out_path: Path, validated_summary_fn=None) -> int:
    if validated_summary_fn is None:
        sys.path.insert(0, str(job_dir / "run/scripts"))
        import panel_valid  # noqa: E402
        validated_summary_fn = panel_valid.validated_summary

    eval_dir = job_dir / f"run/eval/{RUN}_s1-3_{BATCH}_dev"
    valid_marker = eval_dir.with_suffix(".VALID")
    stopped = job_dir / f"run/logs/{BATCH}/guard.STOPPED"
    guard_stopped = stopped.read_text().strip() if stopped.is_file() else None

    res: dict = {
        "batch": BATCH,
        "run": RUN,
        "valid_marker": valid_marker.is_file(),
        "guard_stopped": guard_stopped,
    }
    if not valid_marker.is_file() or guard_stopped is not None:
        res["verdict"] = "STOP"
        res["reason"] = "missing .VALID marker or guard stopped"
        out_path.write_text(json.dumps(res, indent=1) + "\n")
        print(f"gate_200m STOP: {res['reason']}")
        return 1

    try:
        summary = validated_summary_fn(eval_dir, run=RUN, seeds=SEEDS)
    except SystemExit as e:
        res["verdict"] = "STOP"
        res["reason"] = f"panel_valid failed: {e}"
        out_path.write_text(json.dumps(res, indent=1) + "\n")
        print(f"gate_200m STOP: {res['reason']}")
        return 1

    copies = {}
    all_final = True
    no_fidget = True
    all_ge_30 = True
    active_move_copies = 0
    h150_list = []

    for k in SEEDS:
        name = f"{RUN}_s{k}"
        c = summary["copies"][name]
        final_ok = (job_dir / f"run/runs/jackdaw_1.3.0/{name}/final.zip").is_file()
        all_final &= final_ok
        sh5, h150 = parse_log_metrics(job_dir / f"run/logs/{BATCH}/{name}.log")
        if math.isfinite(h150):
            h150_list.append(h150)
        jm = c.get("joker_moves") or {}
        moves_g = float(jm.get("moves_per_game", 0.0))
        cap_hits_g = float(jm.get("cap_hits_total", 0)) / max(1, int(c["games"]))
        wr = float(c["win_rate"])
        copy_no_fidget = math.isfinite(sh5) and sh5 < 0.25 and cap_hits_g < 1.0
        copy_active = moves_g >= 1.0
        copy_ge_30 = wr >= 0.30
        no_fidget &= copy_no_fidget
        all_ge_30 &= copy_ge_30
        if copy_active:
            active_move_copies += 1
        copies[f"s{k}"] = {
            "final_zip": final_ok,
            "win_rate": wr,
            "moves_per_game": moves_g,
            "cap_hits_per_game": cap_hits_g,
            "train_last5_substep_share": sh5 if math.isfinite(sh5) else None,
            "train_h_150m": round(h150, 4) if math.isfinite(h150) else None,
            "active_moves": copy_active,
            "no_fidget": copy_no_fidget,
            "ge_30pct": copy_ge_30,
        }

    pooled_wr = float(summary["pooled"]["win_rate"])
    mean_h150 = sum(h150_list) / len(h150_list) if len(h150_list) == len(SEEDS) else float("nan")

    g0 = bool(all_final and valid_marker.is_file() and guard_stopped is None)
    g1 = bool(no_fidget)
    g2 = bool(active_move_copies == len(SEEDS))
    g3 = bool(pooled_wr >= 0.42 and all_ge_30)
    g4_fallback = bool(
        g0 and g1 and g2 and all_ge_30
        and (0.38 <= pooled_wr < 0.42)
        and math.isfinite(mean_h150) and mean_h150 < 0.40
    )

    if g0 and g1 and g2 and g3:
        verdict, rc = "PASS_300M", 0
    elif g4_fallback:
        verdict, rc = "FALLBACK_ENT010", 2
    else:
        verdict, rc = "STOP", 1

    gates = {
        "G0_complete_valid": g0,
        "G1_no_fidget": g1,
        "G2_starvation_fixed_3of3": g2,
        "G3_pooled_ge_42pct_copies_ge_30pct": g3,
        "G4_fallback_low_ent_150m": g4_fallback,
    }
    res["pooled_win_rate"] = pooled_wr
    res["active_move_copies"] = active_move_copies
    res["mean_h_150m"] = round(mean_h150, 4) if math.isfinite(mean_h150) else None
    res["copies"] = copies
    res["gates"] = gates
    res["verdict"] = verdict
    out_path.write_text(json.dumps(res, indent=1) + "\n")
    h_str = f"{mean_h150:.3f}" if math.isfinite(mean_h150) else "nan"
    print(f"gate_200m {verdict} (pooled={pooled_wr*100:.2f}%, active_moves={active_move_copies}/3, mean_h150={h_str}, gates={gates})")
    return rc


def main() -> int:
    return evaluate_gate(Path(sys.argv[1]), Path(sys.argv[2]))


if __name__ == "__main__":
    raise SystemExit(main())
