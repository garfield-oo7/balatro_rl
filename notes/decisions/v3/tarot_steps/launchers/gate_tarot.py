"""Post-eval gate for v3_arm_t_tarot (Two-Step Tarot/Spectral Targeting on (128, 64) ent100_200m backbone).

Exit codes:
  0 = PASS_NEW_RECORD   (G0 + G1 incl. lost-blind ceiling + G2 3/3 active + pooled > 39.90% & every copy >= 35%)
  2 = PASS_HEALTHY      (G0 + G1 + G2 pass cleanly, below new-record bar)
  1 = FAIL              (missing .VALID, guard stop, fidget/lost-blind stalling, or move starvation)
"""
from __future__ import annotations

import gzip
import json
import math
import re
import sys
from pathlib import Path

BATCH = "arm_t_200m"
RUN = "v3_arm_t"
SEEDS = (1, 2, 3)
ENT100_BASELINE_POOLED = 0.3990
LOST_BLIND_EXTRA_STEPS_CEILING = 15.0

KV_RE = re.compile(r"^\|\s+([A-Za-z0-9_./-]+)\s+\|\s+([-+0-9.e]+)\s+\|$")


def _chronological_logs(log_path: Path) -> list[Path]:
    paths: list[Path] = []
    if log_path.is_file():
        paths.append(log_path)
    if log_path.parent.is_dir():
        stem = log_path.name[:-4] if log_path.name.endswith(".log") else log_path.name
        first_resume = log_path.parent / f"{stem}.resume.log"
        if first_resume.is_file():
            paths.append(first_resume)
        ts_resumes = sorted(
            p for p in log_path.parent.glob(f"{stem}.resume.*.log") if p.is_file()
        )
        paths.extend(ts_resumes)
    return paths


def parse_log_metrics(log_path: Path) -> dict[str, float]:
    paths = _chronological_logs(log_path)
    if not paths:
        return {
            "last5_substep_share": float("nan"),
            "last5_tarot_substep_share": float("nan"),
            "h_150m": float("nan"),
            "last5_sells_per_game": float("nan"),
            "min_sells_per_game_past_25m": float("nan"),
        }
    blocks: list[dict[str, float]] = []
    for p in paths:
        file_blocks: list[dict[str, float]] = []
        cur: dict[str, float] = {}
        for line in p.read_text(errors="replace").splitlines():
            if line.startswith("----") and cur:
                if "total_timesteps" in cur:
                    file_blocks.append(cur)
                    cur = {}
            else:
                m = KV_RE.match(line)
                if m:
                    try:
                        cur[m.group(1)] = float(m.group(2))
                    except ValueError:
                        pass
        if cur and "total_timesteps" in cur:
            file_blocks.append(cur)
        if not file_blocks:
            continue
        if blocks:
            t0 = file_blocks[0]["total_timesteps"]
            blocks = [b for b in blocks if b["total_timesteps"] < t0]
        blocks.extend(file_blocks)
    blocks.sort(key=lambda b: b["total_timesteps"])
    sub_vals = [b["substep_share"] for b in blocks if "substep_share" in b]
    sh5 = sum(sub_vals[-5:]) / len(sub_vals[-5:]) if sub_vals else float("nan")
    t_sub_vals = [b["tarot_substep_share"] for b in blocks if "tarot_substep_share" in b]
    tsh5 = sum(t_sub_vals[-5:]) / len(t_sub_vals[-5:]) if t_sub_vals else float("nan")
    h150_vals = [
        -b["entropy_loss"]
        for b in blocks
        if 145_000_000 <= b.get("total_timesteps", 0.0) <= 155_000_000 and "entropy_loss" in b
    ]
    h150 = sum(h150_vals) / len(h150_vals) if h150_vals else float("nan")
    sell_vals = [b["sells_per_game"] for b in blocks if "sells_per_game" in b]
    sells5 = sum(sell_vals[-5:]) / len(sell_vals[-5:]) if sell_vals else float("nan")
    sell_25p = [b["sells_per_game"] for b in blocks if b.get("total_timesteps", 0.0) >= 25_000_000 and "sells_per_game" in b]
    return {
        "last5_substep_share": sh5,
        "last5_tarot_substep_share": tsh5,
        "h_150m": h150,
        "last5_sells_per_game": sells5,
        "min_sells_per_game_past_25m": min(sell_25p) if sell_25p else float("nan"),
    }


def lost_blind_extra_steps_by_copy(eval_dir: Path) -> dict[str, dict[str, float]]:
    gz, raw = eval_dir / "results.json.gz", eval_dir / "results.json"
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
        lost_extra = [
            int(b["end_step"]) - int(b["entry_step"]) - int(b["hands_played"]) - int(b["discards_used"])
            for b in entry.get("blinds", [])
            if b.get("outcome") == "lost"
        ]
        out[name] = {
            "lost_blinds": len(lost_extra),
            "sum_lost_blind_extra_steps": float(sum(lost_extra)),
            "mean_lost_blind_extra_steps": (sum(lost_extra) / len(lost_extra)) if lost_extra else 0.0,
            "max_lost_blind_extra_steps": float(max(lost_extra)) if lost_extra else 0.0,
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
    log_dir = job_dir / f"run/logs/{BATCH}"
    stopped = log_dir / "guard.STOPPED"
    guard_stopped = stopped.read_text().strip() if stopped.is_file() else None
    recovered_stops = sorted(p.name for p in log_dir.glob("guard.STOPPED.recovered.*")) if log_dir.is_dir() else []
    res: dict = {
        "batch": BATCH,
        "run": RUN,
        "valid_marker": valid_marker.is_file(),
        "guard_stopped": guard_stopped,
        "recovered_guard_stops": recovered_stops,
    }
    if not valid_marker.is_file() or guard_stopped is not None:
        res["verdict"] = "FAIL"
        res["reason"] = "missing .VALID marker or guard stopped"
        out_path.write_text(json.dumps(res, indent=1) + "\n")
        return 1

    try:
        summary = validated_summary_fn(eval_dir, run=RUN, seeds=SEEDS)
    except SystemExit as e:
        res["verdict"] = "FAIL"
        res["reason"] = f"panel_valid failed: {e}"
        out_path.write_text(json.dumps(res, indent=1) + "\n")
        return 1

    blind_stats = blind_stats_fn(eval_dir)
    copies, all_final, no_fidget, no_lost_stall, all_ge_35, active_moves = {}, True, True, True, True, 0
    tot_lost_blinds = 0
    tot_lost_extra = 0.0
    for k in SEEDS:
        name = f"{RUN}_s{k}"
        c = summary["copies"][name]
        final_ok = (job_dir / f"run/runs/jackdaw_1.3.0/{name}/final.zip").is_file()
        all_final &= final_ok
        lm = parse_log_metrics(job_dir / f"run/logs/{BATCH}/{name}.log")
        sh5 = lm["last5_substep_share"]
        tsh5 = lm["last5_tarot_substep_share"]
        jm = c.get("joker_moves") or {}
        ts = c.get("tarot_steps") or {}
        moves_g = float(jm.get("moves_per_game", 0.0))
        cap_hits_g = float(jm.get("cap_hits_total", 0)) / max(1, int(c["games"]))
        wr = float(c["win_rate"])
        bs = blind_stats.get(name)
        lost_ex = float(bs["mean_lost_blind_extra_steps"]) if bs is not None else float("nan")
        if bs is not None:
            tot_lost_blinds += int(bs.get("lost_blinds", 0))
            tot_lost_extra += float(bs.get("sum_lost_blind_extra_steps", 0.0))
        ok_lost = math.isfinite(lost_ex) and lost_ex < LOST_BLIND_EXTRA_STEPS_CEILING
        ok_fidget = math.isfinite(sh5) and sh5 < 0.25 and cap_hits_g < 1.0 and ok_lost
        ok_mv = moves_g >= 1.0
        no_lost_stall &= ok_lost
        no_fidget &= ok_fidget
        all_ge_35 &= (wr >= 0.35)
        if ok_mv:
            active_moves += 1
        copies[f"s{k}"] = {
            "final_zip": final_ok,
            "win_rate": wr,
            "moves_per_game": moves_g,
            "cap_hits_per_game": cap_hits_g,
            "tarot_uses_per_game": float(ts.get("uses_per_game", 0.0)),
            "tarot_pack_uses_per_game": float(ts.get("pack_uses_per_game", 0.0)),
            "tarot_held_uses_per_game": float(ts.get("held_uses_per_game", 0.0)),
            "tarot_death_uses_total": int(ts.get("death_uses_total", 0)),
            "tarot_death_reorders_total": int(ts.get("death_reorders_total", 0)),
            "tarot_target_steps_per_game": float(ts.get("target_steps_per_game", 0.0)),
            "mean_lost_blind_extra_steps": round(lost_ex, 3) if math.isfinite(lost_ex) else None,
            "train_last5_substep_share": round(sh5, 4) if math.isfinite(sh5) else None,
            "train_last5_tarot_substep_share": round(tsh5, 4) if math.isfinite(tsh5) else None,
            "train_h_150m": round(lm["h_150m"], 4) if math.isfinite(lm["h_150m"]) else None,
            "train_last5_sells_per_game": round(lm["last5_sells_per_game"], 3) if math.isfinite(lm["last5_sells_per_game"]) else None,
            "no_lost_blind_stall": ok_lost,
            "no_fidget": ok_fidget,
            "active_moves": ok_mv,
        }

    pooled_wr = float(summary["pooled"]["win_rate"])
    pooled_lost_ex = (tot_lost_extra / tot_lost_blinds) if tot_lost_blinds > 0 else None
    g0 = bool(all_final and valid_marker.is_file() and guard_stopped is None)
    g1 = bool(no_fidget and no_lost_stall)
    g2 = bool(active_moves == len(SEEDS))
    g3 = bool(pooled_wr > ENT100_BASELINE_POOLED and all_ge_35)
    if g0 and g1 and g2 and g3:
        verdict, rc = "PASS_NEW_RECORD", 0
    elif g0 and g1 and g2:
        verdict, rc = "PASS_HEALTHY", 2
    else:
        verdict, rc = "FAIL", 1
    res.update(
        pooled_win_rate=pooled_wr,
        pooled_mean_lost_blind_extra_steps=round(pooled_lost_ex, 4) if pooled_lost_ex is not None else None,
        delta_vs_ent100_pp=round((pooled_wr - ENT100_BASELINE_POOLED) * 100.0, 2),
        active_move_copies=active_moves,
        copies=copies,
        gates={
            "G0_complete_valid": g0,
            "G1_no_fidget_and_lost_blind_ceiling": g1,
            "G2_active_moves_3of3": g2,
            "G3_new_record": g3,
        },
        verdict=verdict,
    )
    out_path.write_text(json.dumps(res, indent=1) + "\n")
    print(f"gate_tarot {verdict} (pooled={pooled_wr*100:.2f}%, active_moves={active_moves}/3)")
    return rc


def main() -> int:
    return evaluate_gate(Path(sys.argv[1]), Path(sys.argv[2]))


if __name__ == "__main__":
    raise SystemExit(main())
