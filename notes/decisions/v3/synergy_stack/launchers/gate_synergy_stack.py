"""Post-eval gate for v3_synergy_stack (3-way Pure-RL Synergy Stack: --joker-moves --tarot-steps --hand-moves --hmove-anchor [+ opt-in --jmove-anchor]).

Exit codes:
  0 = PASS_NEW_RECORD   (G0 + G1 incl. lost-blind ceiling + G2 3/3 active joker moves + pooled > 39.90% & every copy >= 35%)
  2 = PASS_HEALTHY      (G0 + G1 + G2 pass cleanly, below new-record bar)
  1 = FAIL              (missing .VALID, guard stop, fidget/lost-blind stalling, missing evidence, or move starvation)
"""
from __future__ import annotations

import gzip
import json
import math
import re
import sys
from pathlib import Path

BATCH = "synergy_stack"
RUN = "v3_synergy_stack"
SEEDS = (1, 2, 3)
ENT100_BASELINE_POOLED = 0.3990
LOST_BLIND_EXTRA_STEPS_CEILING = 15.0

SEC_RE = re.compile(r"^\|\s+([A-Za-z0-9_./-]+)/\s+\|\s+\|$")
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
            "last5_move_substep_share": float("nan"),
            "last5_hand_move_substep_share": float("nan"),
            "last5_combined_substep_share": float("nan"),
            "last5_sells_per_game": float("nan"),
            "min_sells_per_game_past_5m": float("nan"),
            "last5_p_hand_move": float("nan"),
            "last5_p_joker_move_hand": float("nan"),
            "last5_p_move_shop": float("nan"),
            "last5_h_tarot": float("nan"),
            "last5_tarot_uses": float("nan"),
            "last5_hm_moves": float("nan"),
            "last5_hm_plays_after_move": float("nan"),
            "last5_hm_score_improved": float("nan"),
        }
    blocks: list[dict[str, float]] = []
    for p in paths:
        file_blocks: list[dict[str, float]] = []
        cur: dict[str, float] = {}
        sec = ""
        for line in p.read_text(errors="replace").splitlines():
            if line.startswith("----"):
                if cur and "time/total_timesteps" in cur:
                    file_blocks.append(cur)
                    cur = {}
                sec = ""
            else:
                sm = SEC_RE.match(line)
                if sm:
                    sec = sm.group(1)
                    continue
                m = KV_RE.match(line)
                if m:
                    try:
                        key = f"{sec}/{m.group(1)}" if sec else m.group(1)
                        cur[key] = float(m.group(2))
                    except ValueError:
                        pass
        if cur and "time/total_timesteps" in cur:
            file_blocks.append(cur)
        if not file_blocks:
            continue
        if blocks:
            t0 = file_blocks[0]["time/total_timesteps"]
            blocks = [b for b in blocks if b["time/total_timesteps"] < t0]
        blocks.extend(file_blocks)
    blocks.sort(key=lambda b: b["time/total_timesteps"])
    last5 = blocks[-5:] if len(blocks) >= 5 else []
    if len(last5) == 5 and all("move/substep_share" in b and "hand_move/substep_share" in b for b in last5):
        msh5 = sum(b["move/substep_share"] for b in last5) / 5.0
        hsh5 = sum(b["hand_move/substep_share"] for b in last5) / 5.0
        csh5 = sum(b["move/substep_share"] + b["hand_move/substep_share"] for b in last5) / 5.0
    else:
        msh5 = float("nan")
        hsh5 = float("nan")
        csh5 = float("nan")
    sell_vals = [b["balatro/sells_per_game"] for b in blocks if "balatro/sells_per_game" in b]
    sells5 = sum(sell_vals[-5:]) / len(sell_vals[-5:]) if sell_vals else float("nan")
    sell_5p = [
        b["balatro/sells_per_game"]
        for b in blocks
        if b.get("time/total_timesteps", 0.0) >= 5_000_000 and "balatro/sells_per_game" in b
    ]

    def _last5_avg(key: str) -> float:
        vals = [b[key] for b in last5 if key in b]
        return sum(vals) / len(vals) if vals else float("nan")

    return {
        "last5_move_substep_share": msh5,
        "last5_hand_move_substep_share": hsh5,
        "last5_combined_substep_share": csh5,
        "last5_sells_per_game": sells5,
        "min_sells_per_game_past_5m": min(sell_5p) if sell_5p else float("nan"),
        "last5_p_hand_move": _last5_avg("diag/p_hand_move"),
        "last5_p_joker_move_hand": _last5_avg("diag/p_joker_move_hand"),
        "last5_p_move_shop": _last5_avg("diag/p_move_shop"),
        "last5_h_tarot": _last5_avg("diag/h_tarot"),
        "last5_tarot_uses": _last5_avg("tarot/uses"),
        "last5_hm_moves": _last5_avg("hand_move/moves"),
        "last5_hm_plays_after_move": _last5_avg("hand_move/plays_after_move"),
        "last5_hm_score_improved": _last5_avg("hand_move/score_improved_plays"),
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
    copies = {}
    all_final, no_fidget, no_lost_stall, all_ge_35 = True, True, True, True
    active_moves, active_hm, active_tarot = 0, 0, 0
    tot_lost_blinds = 0
    tot_lost_extra = 0.0
    for k in SEEDS:
        name = f"{RUN}_s{k}"
        c = summary["copies"][name]
        final_ok = (job_dir / f"run/runs/jackdaw_1.3.0/{name}/final.zip").is_file()
        all_final &= final_ok
        lm = parse_log_metrics(job_dir / f"run/logs/{BATCH}/{name}.log")
        msh5 = lm["last5_move_substep_share"]
        hsh5 = lm["last5_hand_move_substep_share"]
        csh5 = lm["last5_combined_substep_share"]
        jm = c.get("joker_moves")
        ts = c.get("tarot_steps")
        hm = c.get("hand_moves")
        jo = c.get("joker_order")
        n_games = int(c["games"])
        if isinstance(jm, dict) and "moves_per_game" in jm and "cap_hits_total" in jm and n_games > 0:
            moves_g = float(jm["moves_per_game"])
            cap_hits_g = float(jm["cap_hits_total"]) / n_games
        else:
            moves_g = float("nan")
            cap_hits_g = float("nan")
        if isinstance(hm, dict) and "moves_per_game" in hm and "cap_hits_total" in hm and n_games > 0:
            hmoves_g = float(hm["moves_per_game"])
            hcap_hits_g = float(hm["cap_hits_total"]) / n_games
        else:
            hmoves_g = float("nan")
            hcap_hits_g = float("nan")
        if isinstance(ts, dict) and "uses_per_game" in ts:
            t_uses_g = float(ts["uses_per_game"])
            t_pack_g = float(ts.get("pack_uses_per_game", 0.0))
            t_held_g = float(ts.get("held_uses_per_game", 0.0))
            t_death = int(ts.get("death_uses_total", 0))
            t_death_reord = int(ts.get("death_reorders_total", 0))
        else:
            t_uses_g = float("nan")
            t_pack_g = float("nan")
            t_held_g = float("nan")
            t_death = 0
            t_death_reord = 0
        wr = float(c["win_rate"])
        bs = blind_stats.get(name)
        lost_ex = float(bs["mean_lost_blind_extra_steps"]) if bs is not None else float("nan")
        if bs is not None:
            tot_lost_blinds += int(bs.get("lost_blinds", 0))
            tot_lost_extra += float(bs.get("sum_lost_blind_extra_steps", 0.0))
        ok_lost = math.isfinite(lost_ex) and lost_ex < LOST_BLIND_EXTRA_STEPS_CEILING
        ok_fidget = (
            math.isfinite(msh5)
            and math.isfinite(hsh5)
            and math.isfinite(csh5)
            and csh5 < 0.25
            and math.isfinite(cap_hits_g)
            and cap_hits_g < 1.0
            and math.isfinite(hcap_hits_g)
            and hcap_hits_g < 1.0
            and ok_lost
        )
        ok_mv = math.isfinite(moves_g) and moves_g >= 1.0
        hm_d = hm if isinstance(hm, dict) else {}
        hm_pam = float(hm_d.get("plays_after_move_per_game", 0.0)) if hm_d else 0.0
        if math.isfinite(hmoves_g) and (hmoves_g >= 0.5 or hm_pam > 0.0):
            active_hm += 1
        if math.isfinite(t_uses_g) and t_uses_g > 0.0:
            active_tarot += 1
        no_lost_stall &= ok_lost
        no_fidget &= ok_fidget
        all_ge_35 &= (wr >= 0.35)
        if ok_mv:
            active_moves += 1
        jo_d = jo if isinstance(jo, dict) else {}
        copies[f"s{k}"] = {
            "final_zip": final_ok,
            "win_rate": wr,
            "joker_moves_per_game": moves_g if math.isfinite(moves_g) else None,
            "joker_cap_hits_per_game": cap_hits_g if math.isfinite(cap_hits_g) else None,
            "joker_order_best_rate": jo_d.get("best_order_rate"),
            "joker_order_rescue_hands": jo_d.get("rescue_hands"),
            "joker_order_blinds_lost_after_rescue": jo_d.get("blinds_lost_after_rescue"),
            "tarot_uses_per_game": t_uses_g if math.isfinite(t_uses_g) else None,
            "tarot_pack_uses_per_game": t_pack_g if math.isfinite(t_pack_g) else None,
            "tarot_held_uses_per_game": t_held_g if math.isfinite(t_held_g) else None,
            "tarot_death_uses_total": t_death,
            "tarot_death_reorders_total": t_death_reord,
            "hand_moves_per_game": hmoves_g if math.isfinite(hmoves_g) else None,
            "hand_cap_hits_per_game": hcap_hits_g if math.isfinite(hcap_hits_g) else None,
            "hand_plays_after_move_per_game": float(hm_d.get("plays_after_move_per_game", 0.0)) if hm_d else None,
            "hand_play_order_changed_per_game": float(hm_d.get("play_order_changed_per_game", 0.0)) if hm_d else None,
            "hand_held_order_changed_per_game": float(hm_d.get("held_order_changed_per_game", 0.0)) if hm_d else None,
            "hand_score_improved_plays_per_game": float(hm_d.get("score_improved_plays_per_game", 0.0)) if hm_d else None,
            "mean_lost_blind_extra_steps": round(lost_ex, 3) if math.isfinite(lost_ex) else None,
            "train_last5_move_substep_share": round(msh5, 4) if math.isfinite(msh5) else None,
            "train_last5_hand_move_substep_share": round(hsh5, 4) if math.isfinite(hsh5) else None,
            "train_last5_combined_substep_share": round(csh5, 4) if math.isfinite(csh5) else None,
            "train_last5_sells_per_game": round(lm["last5_sells_per_game"], 3) if math.isfinite(lm["last5_sells_per_game"]) else None,
            "train_last5_p_joker_move_hand": lm["last5_p_joker_move_hand"] if math.isfinite(lm["last5_p_joker_move_hand"]) else None,
            "train_last5_p_move_shop": lm["last5_p_move_shop"] if math.isfinite(lm["last5_p_move_shop"]) else None,
            "train_last5_p_hand_move": lm["last5_p_hand_move"] if math.isfinite(lm["last5_p_hand_move"]) else None,
            "train_last5_h_tarot": round(lm["last5_h_tarot"], 4) if math.isfinite(lm["last5_h_tarot"]) else None,
            "train_last5_tarot_uses": round(lm["last5_tarot_uses"], 3) if math.isfinite(lm["last5_tarot_uses"]) else None,
            "train_last5_hm_moves": round(lm["last5_hm_moves"], 3) if math.isfinite(lm["last5_hm_moves"]) else None,
            "train_last5_hm_plays_after_move": round(lm["last5_hm_plays_after_move"], 3) if math.isfinite(lm["last5_hm_plays_after_move"]) else None,
            "train_last5_hm_score_improved": round(lm["last5_hm_score_improved"], 4) if math.isfinite(lm["last5_hm_score_improved"]) else None,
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
        active_tarot_copies=active_tarot,
        active_hand_moves_copies=active_hm,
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
    print(
        f"gate_synergy_stack {verdict} (pooled={pooled_wr*100:.2f}%, "
        f"active_jm={active_moves}/3, active_tarot={active_tarot}/3, active_hm={active_hm}/3)"
    )
    return rc


def main() -> int:
    return evaluate_gate(Path(sys.argv[1]), Path(sys.argv[2]))


if __name__ == "__main__":
    raise SystemExit(main())
