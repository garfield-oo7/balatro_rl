"""Post-eval gate for v3_jm_silu_ent_fork50m (Option B — Paired 50M Fork).

Reads ONLY the validated V3_DEV panel via panel_valid.validated_summary (recomputed from results.json.gz),
recomputes mean extra non-play/non-discard steps per lost blind directly from results.json.gz (required
losing-blind stalling ceiling from Entry 86 Opus + Astra reviews), and parses the training logs.

usage:
  PYTHONPATH=<job>/run/native/python <job>/run/.venvs/py-j130-fast/bin/python gate_fork50m.py JOB OUT.json

Exit codes:
  0 = PASS_BEAT_ENT100  (G0 + G1 incl. lost-blind ceiling + G2 + pooled > 39.90% & every copy >= 30%)
  2 = PASS_HEALTHY_FLAT (G0 + G1 + G2 pass cleanly, but pooled <= 39.90% or copy < 30%)
  1 = FAIL              (missing .VALID, guard stop, fidget/lost-blind stalling, or move starvation)
"""
from __future__ import annotations

import gzip
import json
import math
import re
import sys
from pathlib import Path

BATCH = "jm_silu_200m_fork50m"
RUN = "v3_fork50m_jm200_fork50m"
SEEDS = (1, 2, 3)
ENT100_BASELINE_POOLED = 0.3990
LOST_BLIND_EXTRA_STEPS_CEILING = 15.0

KV_RE = re.compile(r"^\|\s+([A-Za-z0-9_./-]+)\s+\|\s+([-+0-9.e]+)\s+\|$")


def parse_log_metrics(log_path: Path) -> dict[str, float]:
    """Return last5 substep_share, mean H@150M, last5 sells_per_game, and min sells_per_game past 60M.
    Aggregates `<name>.log` followed by any `<name>.resume*.log` files in chronological order.
    """
    paths: list[Path] = []
    if log_path.is_file():
        paths.append(log_path)
    if log_path.parent.is_dir():
        stem = log_path.name[:-4] if log_path.name.endswith(".log") else log_path.name
        paths.extend(sorted(log_path.parent.glob(f"{stem}.resume*.log")))
    if not paths:
        return {
            "last5_substep_share": float("nan"),
            "h_150m": float("nan"),
            "last5_sells_per_game": float("nan"),
            "min_sells_per_game_past_60m": float("nan"),
        }
    blocks: list[dict[str, float]] = []
    cur: dict[str, float] = {}
    for p in paths:
        for line in p.read_text(errors="replace").splitlines():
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
            cur = {}

    sub_vals = [b["substep_share"] for b in blocks if "substep_share" in b]
    sh5 = sum(sub_vals[-5:]) / len(sub_vals[-5:]) if sub_vals else float("nan")

    h150_vals = [
        -b["entropy_loss"]
        for b in blocks
        if 145_000_000 <= b.get("total_timesteps", 0.0) <= 155_000_000 and "entropy_loss" in b
    ]
    h150 = sum(h150_vals) / len(h150_vals) if h150_vals else float("nan")

    sell_vals = [b["sells_per_game"] for b in blocks if "sells_per_game" in b]
    sells5 = sum(sell_vals[-5:]) / len(sell_vals[-5:]) if sell_vals else float("nan")
    sell_60p = [
        b["sells_per_game"]
        for b in blocks
        if b.get("total_timesteps", 0.0) >= 60_000_000 and "sells_per_game" in b
    ]
    min_sell_60p = min(sell_60p) if sell_60p else float("nan")

    return {
        "last5_substep_share": sh5,
        "h_150m": h150,
        "last5_sells_per_game": sells5,
        "min_sells_per_game_past_60m": min_sell_60p,
    }


def lost_blind_extra_steps_by_copy(eval_dir: Path) -> dict[str, dict[str, float]]:
    """Compute mean extra non-play/non-discard steps per lost and beaten blind from results.json(.gz)."""
    gz = eval_dir / "results.json.gz"
    raw = eval_dir / "results.json"
    if gz.is_file():
        data = json.loads(gzip.open(gz, "rt", encoding="utf-8").read())
    elif raw.is_file():
        data = json.loads(raw.read_text(encoding="utf-8"))
    else:
        return {}
    out: dict[str, dict[str, float]] = {}
    for entry in data.get("results", []):
        name = entry.get("agent")
        if not name:
            continue
        lost_extra: list[int] = []
        beaten_extra: list[int] = []
        for b in entry.get("blinds", []):
            extra = int(b["end_step"]) - int(b["entry_step"]) - int(b["hands_played"]) - int(b["discards_used"])
            if b.get("outcome") == "lost":
                lost_extra.append(extra)
            elif b.get("outcome") == "beaten":
                beaten_extra.append(extra)
        out[name] = {
            "lost_blinds": len(lost_extra),
            "mean_lost_blind_extra_steps": (sum(lost_extra) / len(lost_extra)) if lost_extra else 0.0,
            "max_lost_blind_extra_steps": float(max(lost_extra)) if lost_extra else 0.0,
            "beaten_blinds": len(beaten_extra),
            "mean_beaten_blind_extra_steps": (sum(beaten_extra) / len(beaten_extra)) if beaten_extra else 0.0,
        }
    return out


def evaluate_gate(job_dir: Path, out_path: Path, validated_summary_fn=None, blind_stats_fn=None) -> int:
    if validated_summary_fn is None:
        sys.path.insert(0, str(job_dir / "run/scripts"))
        import panel_valid  # noqa: E402
        validated_summary_fn = panel_valid.validated_summary
    if blind_stats_fn is None:
        blind_stats_fn = lost_blind_extra_steps_by_copy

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
        res["verdict"] = "FAIL"
        res["reason"] = "missing .VALID marker or guard stopped"
        out_path.write_text(json.dumps(res, indent=1) + "\n")
        print(f"gate_fork50m FAIL: {res['reason']}")
        return 1

    try:
        summary = validated_summary_fn(eval_dir, run=RUN, seeds=SEEDS)
    except SystemExit as e:
        res["verdict"] = "FAIL"
        res["reason"] = f"panel_valid failed: {e}"
        out_path.write_text(json.dumps(res, indent=1) + "\n")
        print(f"gate_fork50m FAIL: {res['reason']}")
        return 1

    blind_stats = blind_stats_fn(eval_dir)

    copies = {}
    all_final = True
    no_fidget = True
    no_lost_blind_stall = True
    all_ge_30 = True
    active_move_copies = 0
    h150_list = []

    for k in SEEDS:
        name = f"{RUN}_s{k}"
        c = summary["copies"][name]
        final_ok = (job_dir / f"run/runs/jackdaw_1.3.0/{name}/final.zip").is_file()
        all_final &= final_ok
        lm = parse_log_metrics(job_dir / f"run/logs/{BATCH}/{name}.log")
        sh5 = lm["last5_substep_share"]
        h150 = lm["h_150m"]
        if math.isfinite(h150):
            h150_list.append(h150)
        jm = c.get("joker_moves") or {}
        moves_g = float(jm.get("moves_per_game", 0.0))
        cap_hits_g = float(jm.get("cap_hits_total", 0)) / max(1, int(c["games"]))
        wr = float(c["win_rate"])

        bs = blind_stats.get(name)
        lost_extra = float(bs["mean_lost_blind_extra_steps"]) if bs is not None else float("nan")
        copy_no_lost_stall = math.isfinite(lost_extra) and lost_extra < LOST_BLIND_EXTRA_STEPS_CEILING
        copy_no_fidget = math.isfinite(sh5) and sh5 < 0.25 and cap_hits_g < 1.0 and copy_no_lost_stall
        copy_active = moves_g >= 1.0
        copy_ge_30 = wr >= 0.30

        no_lost_blind_stall &= copy_no_lost_stall
        no_fidget &= copy_no_fidget
        all_ge_30 &= copy_ge_30
        if copy_active:
            active_move_copies += 1

        copies[f"s{k}"] = {
            "final_zip": final_ok,
            "win_rate": wr,
            "moves_per_game": moves_g,
            "cap_hits_per_game": cap_hits_g,
            "mean_lost_blind_extra_steps": round(lost_extra, 3) if math.isfinite(lost_extra) else None,
            "max_lost_blind_extra_steps": bs["max_lost_blind_extra_steps"] if bs is not None else None,
            "train_last5_substep_share": round(sh5, 4) if math.isfinite(sh5) else None,
            "train_h_150m": round(h150, 4) if math.isfinite(h150) else None,
            "train_last5_sells_per_game": round(lm["last5_sells_per_game"], 3) if math.isfinite(lm["last5_sells_per_game"]) else None,
            "train_min_sells_per_game_past_60m": round(lm["min_sells_per_game_past_60m"], 3) if math.isfinite(lm["min_sells_per_game_past_60m"]) else None,
            "no_lost_blind_stall": copy_no_lost_stall,
            "no_fidget": copy_no_fidget,
            "active_moves": copy_active,
            "ge_30pct": copy_ge_30,
        }

    pooled_wr = float(summary["pooled"]["win_rate"])
    mean_h150 = sum(h150_list) / len(h150_list) if len(h150_list) == len(SEEDS) else float("nan")

    g0 = bool(all_final and valid_marker.is_file() and guard_stopped is None)
    g1 = bool(no_fidget and no_lost_blind_stall)
    g2 = bool(active_move_copies == len(SEEDS))
    g3 = bool(pooled_wr > ENT100_BASELINE_POOLED and all_ge_30)

    if g0 and g1 and g2 and g3:
        verdict, rc = "PASS_BEAT_ENT100", 0
    elif g0 and g1 and g2:
        verdict, rc = "PASS_HEALTHY_FLAT", 2
    else:
        verdict, rc = "FAIL", 1

    gates = {
        "G0_complete_valid": g0,
        "G1_no_fidget_and_lost_blind_ceiling": g1,
        "G1b_lost_blind_extra_steps_lt_15": no_lost_blind_stall,
        "G2_active_moves_3of3": g2,
        "G3_beat_ent100_39_90pct_and_copies_ge_30pct": g3,
    }
    res["pooled_win_rate"] = pooled_wr
    res["delta_vs_ent100_pp"] = round((pooled_wr - ENT100_BASELINE_POOLED) * 100.0, 2)
    res["active_move_copies"] = active_move_copies
    res["mean_h_150m"] = round(mean_h150, 4) if math.isfinite(mean_h150) else None
    res["copies"] = copies
    res["gates"] = gates
    res["verdict"] = verdict
    out_path.write_text(json.dumps(res, indent=1) + "\n")
    h_str = f"{mean_h150:.3f}" if math.isfinite(mean_h150) else "nan"
    print(f"gate_fork50m {verdict} (pooled={pooled_wr*100:.2f}%, delta={res['delta_vs_ent100_pp']:+.2f}pp, active_moves={active_move_copies}/3, mean_h150={h_str}, gates={gates})")
    return rc


def main() -> int:
    return evaluate_gate(Path(sys.argv[1]), Path(sys.argv[2]))


if __name__ == "__main__":
    raise SystemExit(main())
