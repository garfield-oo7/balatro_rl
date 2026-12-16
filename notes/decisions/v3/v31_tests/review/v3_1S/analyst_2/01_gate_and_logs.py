"""Independent recomputation of the 5M gate, provenance/health checks, and 0-5M training curves
for Arm S (v3_1S) against A2, plain v3.1, and Arm L (v3_1L).

Read-only on jobs/. Writes CSV outputs to the script's directory.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path

import numpy as np

OUT_DIR = Path(__file__).resolve().parent
REPO = Path("/Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0")
JOBS = Path("/Users/garfield007/personal_projects/balatro_rl/jobs")

sys.path.insert(0, str(REPO / "notes/decisions/v3/v31/kl_analysis"))
import parse_logs  # noqa: E402

ARMS = {
    "A2": {
        "logs": str(JOBS / "v3a2/run/logs/v3_0_short_s{k}.*.log"),
        "eval_dir": JOBS / "v3a2/run/eval/curves/v3_0_short_5013504_dev200",
        "run_dir": JOBS / "v3a2/run/runs/jackdaw_0.2.3/v3_0_short_s{k}",
        "copy_prefix": "v3_0_short_s",
    },
    "v3.1": {
        "logs": str(JOBS / "v31/run/logs/v3_1_s{k}.*.log"),
        "eval_dir": JOBS / "v31/run/eval/curves/v3_1_5013504_dev200",
        "run_dir": JOBS / "v31/run/runs/jackdaw_0.2.3/v3_1_s{k}",
        "copy_prefix": "v3_1_s",
    },
    "L": {
        "logs": str(JOBS / "v31t/run/logs/v3_1L_s{k}.*.log"),
        "eval_dir": JOBS / "v31t/run/eval/v3_1L_5M_dev200",
        "run_dir": JOBS / "v31t/run/runs/jackdaw_0.2.3/v3_1L_s{k}",
        "copy_prefix": "v3_1L_s",
    },
    "S": {
        "logs": str(JOBS / "v31t/run/logs/v3_1S_s{k}.*.log"),
        "eval_dir": JOBS / "v31t/run/eval/v3_1S_5M_dev200",
        "run_dir": JOBS / "v31t/run/runs/jackdaw_0.2.3/v3_1S_s{k}",
        "copy_prefix": "v3_1S_s",
    },
}

ANTE_BAR, COPIES_BAR, BOSS5_BAR = 3.65, 2, 0.30


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, center - half), min(1.0, center + half))


def clustered_bootstrap_ci(per_deal_means: np.ndarray, n_boot: int = 20000, seed: int = 42) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    n = len(per_deal_means)
    idx = rng.integers(0, n, size=(n_boot, n))
    boots = per_deal_means[idx].mean(axis=1)
    lo, hi = np.quantile(boots, [0.025, 0.975])
    return float(lo), float(hi)


def two_sided_sign_test_p(n_pos: int, n_neg: int) -> float:
    n = n_pos + n_neg
    if n == 0:
        return 1.0
    k = min(n_pos, n_neg)
    # exact binomial p-value: 2 * sum_{i=0..k} C(n, i) * 0.5^n
    # use log-space or math.comb
    total = sum(math.comb(n, i) for i in range(k + 1))
    return min(1.0, 2.0 * total * (0.5 ** n))


def recompute_boss_clears(results_path: Path) -> dict:
    """Recompute Boss clears, top Boss ante, wins, health directly from raw results.json."""
    raw = json.loads(results_path.read_text())
    copies = {}
    for entry in raw["results"]:
        agent = entry["agent"]
        rows = entry["rows"]
        blinds = entry["blinds"]
        mech = entry["mech"]
        ao_log = entry["ao_log"]

        # Map seed -> set of antes whose Boss was beaten
        boss_beaten_by_seed: dict[int, set[int]] = {r["seed"]: set() for r in rows}
        for b in blinds:
            if b.get("boss") and b.get("outcome") == "beaten":
                boss_beaten_by_seed[b["seed"]].add(int(b["ante"]))

        seeds = sorted(boss_beaten_by_seed.keys())
        n_games = len(seeds)
        wins = sum(int(r["won"]) for r in rows)
        wins_from_boss8 = sum(1 for s in seeds if 8 in boss_beaten_by_seed[s])
        assert wins == wins_from_boss8, f"{agent}: won={wins} != boss8={wins_from_boss8}"

        ante_boss_counts = {a: sum(1 for s in seeds if a in boss_beaten_by_seed[s]) for a in range(1, 9)}
        top_boss_antes = [max(boss_beaten_by_seed[s]) if boss_beaten_by_seed[s] else 0 for s in seeds]
        boss5_vec = np.array([1 if 5 in boss_beaten_by_seed[s] else 0 for s in seeds], dtype=float)

        dead_ends = sum(int(r.get("dead_end", 0)) for r in rows)
        masked_taken = sum(int(r.get("masked_taken", 0)) for r in rows)
        forced_exits = sum(int(m.get("forced_exits", 0)) for m in mech)
        truncations = sum(int(m.get("truncated", 0)) for m in mech)
        hand_ref_overflow = sum(int(m.get("hand_ref_overflow", 0)) for m in mech)
        ao_firings = len(ao_log)
        ao_changed = sum(int(x.get("changed", 0)) for x in ao_log)

        copies[agent] = {
            "games": n_games,
            "seeds": seeds,
            "wins": wins,
            "ante_boss_counts": ante_boss_counts,
            "ante_boss_rates": {a: ante_boss_counts[a] / n_games for a in range(1, 9)},
            "top_boss_ante_mean": float(np.mean(top_boss_antes)),
            "mean_blinds": float(np.mean([r["blinds"] for r in rows])),
            "boss5_vec": boss5_vec,
            "dead_ends": dead_ends,
            "masked_taken": masked_taken,
            "forced_exits": forced_exits,
            "truncations": truncations,
            "hand_ref_overflow": hand_ref_overflow,
            "ao_firings": ao_firings,
            "ao_changed": ao_changed,
        }
    return copies


def log_window(rows: list[dict], lo: int, hi: int, cols: list[str]) -> dict:
    ts = np.array([r["time/total_timesteps"] for r in rows])
    sel = np.flatnonzero((ts > lo) & (ts <= hi))
    out = {"updates": int(len(sel)), "t_min": int(ts[sel[0]]) if len(sel) else -1, "t_max": int(ts[sel[-1]]) if len(sel) else -1}
    for c in cols:
        vals = [rows[i].get(c, np.nan) for i in sel]
        vals_clean = [v for v in vals if not (isinstance(v, float) and math.isnan(v))]
        out[c] = float(np.mean(vals_clean)) if vals_clean else float("nan")
        out[c + "_sd"] = float(np.std(vals_clean, ddof=1)) if len(vals_clean) > 1 else float("nan")
    return out


def check_provenance_s() -> None:
    print("=== PROVENANCE & HEALTH CHECK (Arm S) ===")
    eval_meta = json.loads((ARMS["S"]["eval_dir"] / "v3_eval.json").read_text())
    for k in (1, 2, 3):
        copy = f"v3_1S_s{k}"
        rdir = Path(str(ARMS["S"]["run_dir"]).format(k=k))
        m = json.loads((rdir / "manifest.json").read_text())
        a = m["args"]
        eff = m["effective"]["v3"]
        f_sha = sha256_file(rdir / "final.zip")
        m_sha = sha256_file(rdir / "manifest.json")
        ev_c = eval_meta["copies"][copy]
        assert f_sha == ev_c["model_sha256"], f"{copy} final.zip sha mismatch!"
        assert m_sha == ev_c["manifest_sha256"], f"{copy} manifest sha mismatch!"
        # check log for NaNs/tracebacks/last timestep
        log_files = sorted(Path(JOBS / "v31t/run/logs").glob(f"v3_1S_s{k}.*.log"))
        assert len(log_files) == 1, f"{copy} expected 1 log file, got {log_files}"
        txt = log_files[0].read_text(errors="replace")
        n_nan = len(re.findall(r"\bnan\b|\binf\b", txt, re.IGNORECASE))
        n_tb = txt.count("Traceback")
        print(
            f"  {copy}: seed={a['seed']} policy={a['policy']} hand_cap={a['hand_cap']} "
            f"shop_direct={eff['shop_direct']} latent_norm={eff['latent_norm']} "
            f"timesteps={a['timesteps']} sched={a['schedule_steps']} "
            f"git={m['git_commit'][:8]} dirty={m['scripts_dirty']} native_dirty={m['engine']['native_dirty']} "
            f"sha_match=OK nan={n_nan} tb={n_tb} first_deal={m['joker_layer']['first_deals'][0]}"
        )
    # Check heartbeats & rss for Arm S (from 2026-12-16T19:27Z onward)
    hb_path = JOBS / "v31t/run/logs/heartbeats.tsv"
    if hb_path.exists():
        hb_lines = [ln.strip().split("\t") for ln in hb_path.read_text().splitlines() if ln.strip()]
        hdr = hb_lines[0]
        s_rows = [dict(zip(hdr, r)) for r in hb_lines[1:] if "v3_1S_" in "\t".join(r)]
        print(f"  heartbeats for v3_1S: {len(s_rows)} rows (header: {hdr})")
        if s_rows:
            sps = [float(r["steps_per_s"]) for r in s_rows if "steps_per_s" in r and r["steps_per_s"] not in ("", "nan")]
            if not sps:
                # check actual column names
                print("    sample hb row:", s_rows[0])
                print("    last hb row:", s_rows[-1])
            else:
                print(f"    sps median={np.median(sps):.1f} min={np.min(sps):.1f} max={np.max(sps):.1f}")
            # check battery / power column if present
            for col in hdr:
                if "batt" in col.lower() or "power" in col.lower():
                    print(f"    {col} unique:", set(r[col] for r in s_rows))
    rss_path = JOBS / "v31t/run/logs/rss_samples.tsv"
    if rss_path.exists():
        lines = rss_path.read_text().splitlines()
        print(f"  rss_samples.tsv: {len(lines)-1} rows; header={lines[0]}")


def main() -> None:
    check_provenance_s()

    metrics_log = [
        "balatro/mean_ante_reached",
        "balatro/mean_rounds_beaten",
        "balatro/win_rate",
        "train/approx_kl",
        "train/clip_fraction",
        "train/entropy_loss",
        "train/explained_variance",
        "train/value_loss",
        "train/policy_gradient_loss",
        "train/learning_rate",
    ]

    all_logs: dict[tuple[str, int], list[dict]] = {}
    all_eval: dict[str, dict] = {}

    for arm, cfg in ARMS.items():
        parse_logs.RUNS[arm] = cfg["logs"]
        for k in (1, 2, 3):
            all_logs[(arm, k)] = parse_logs.series(arm, k)
        all_eval[arm] = recompute_boss_clears(cfg["eval_dir"] / "results.json")

    print("\n=== GATE 5M RECOMPUTED FROM RAW LOGS & RESULTS.JSON ===")
    gate_rows = []
    for arm in ("A2", "v3.1", "L", "S"):
        pref = ARMS[arm]["copy_prefix"]
        ev = all_eval[arm]
        antes_45_50 = []
        boss5_vecs = []
        print(f"\n-- {arm} --")
        for k in (1, 2, 3):
            rows = all_logs[(arm, k)]
            w50 = log_window(rows, 4_500_000, 5_000_000, metrics_log)
            w25 = log_window(rows, 4_750_000, 5_000_000, ["balatro/mean_ante_reached"])
            w100 = log_window(rows, 4_000_000, 5_000_000, ["balatro/mean_ante_reached"])
            c = ev[f"{pref}{k}"]
            b5_k = c["ante_boss_counts"][5]
            b5_lo, b5_hi = wilson_ci(b5_k, c["games"])
            antes_45_50.append(w50["balatro/mean_ante_reached"])
            boss5_vecs.append(c["boss5_vec"])
            print(
                f"  s{k}: ante(4.5-5.0M)={w50['balatro/mean_ante_reached']:.4f} (sd={w50['balatro/mean_ante_reached_sd']:.3f}, n={w50['updates']}; "
                f"4.75-5.0M={w25['balatro/mean_ante_reached']:.3f}, 4.0-5.0M={w100['balatro/mean_ante_reached']:.3f}) | "
                f"kl={w50['train/approx_kl']:.4f} clip={w50['train/clip_fraction']:.3f} ent={w50['train/entropy_loss']:.3f} ev={w50['train/explained_variance']:.3f} | "
                f"Boss5={b5_k}/{c['games']} ({b5_k/c['games']:.1%}, W95 [{b5_lo:.1%},{b5_hi:.1%}]) topBoss={c['top_boss_ante_mean']:.2f} wins={c['wins']}"
            )
            gate_rows.append({
                "arm": arm,
                "copy": f"s{k}",
                "updates_45_50": w50["updates"],
                "ante_45_50": round(w50["balatro/mean_ante_reached"], 5),
                "ante_45_50_sd": round(w50["balatro/mean_ante_reached_sd"], 5),
                "ante_475_50": round(w25["balatro/mean_ante_reached"], 5),
                "ante_40_50": round(w100["balatro/mean_ante_reached"], 5),
                "blinds_45_50": round(w50["balatro/mean_rounds_beaten"], 5),
                "approx_kl_45_50": round(w50["train/approx_kl"], 5),
                "clip_frac_45_50": round(w50["train/clip_fraction"], 5),
                "entropy_45_50": round(w50["train/entropy_loss"], 5),
                "expl_var_45_50": round(w50["train/explained_variance"], 5),
                "val_loss_45_50": round(w50["train/value_loss"], 5),
                "boss5_count": b5_k,
                "boss5_games": c["games"],
                "boss5_rate": round(b5_k / c["games"], 5),
                "boss5_wilson_lo": round(b5_lo, 5),
                "boss5_wilson_hi": round(b5_hi, 5),
                "top_boss_ante": round(c["top_boss_ante_mean"], 4),
                "mean_blinds": round(c["mean_blinds"], 4),
                "wins": c["wins"],
                "dead_ends": c["dead_ends"],
                "masked_taken": c["masked_taken"],
                "forced_exits": c["forced_exits"],
                "truncations": c["truncations"],
                "hand_ref_overflow": c["hand_ref_overflow"],
                "ao_firings": c["ao_firings"],
                "ao_changed": c["ao_changed"],
            })
        # Pooled stats
        b5_mat = np.vstack(boss5_vecs)  # (3, 200)
        pooled_b5 = float(b5_mat.mean())
        pooled_b5_k = int(b5_mat.sum())
        per_deal = b5_mat.mean(axis=0)
        cb_lo, cb_hi = clustered_bootstrap_ci(per_deal)
        n_ok = sum(a >= ANTE_BAR for a in antes_45_50)
        ok_ante = n_ok >= COPIES_BAR
        ok_boss5 = pooled_b5 >= BOSS5_BAR
        verdict = "PASS" if (ok_ante and ok_boss5) else "FAIL"
        print(
            f"  POOLED {arm}: ante_mean={np.mean(antes_45_50):.4f}±{np.std(antes_45_50, ddof=1):.4f} "
            f"(>=3.65 in {n_ok}/3, {'PASS' if ok_ante else 'FAIL'}) | "
            f"Boss5={pooled_b5_k}/600 ({pooled_b5:.2%}, deal-clustered 95% CI [{cb_lo:.2%}, {cb_hi:.2%}], "
            f"copy SD={np.std(b5_mat.mean(axis=1), ddof=1):.3f}, {'PASS' if ok_boss5 else 'FAIL'}) | "
            f"VERDICT={verdict}"
        )
        gate_rows.append({
            "arm": arm,
            "copy": "pooled",
            "updates_45_50": 183,
            "ante_45_50": round(float(np.mean(antes_45_50)), 5),
            "ante_45_50_sd": round(float(np.std(antes_45_50, ddof=1)), 5),
            "ante_475_50": "",
            "ante_40_50": "",
            "blinds_45_50": "",
            "approx_kl_45_50": round(float(np.mean([r["approx_kl_45_50"] for r in gate_rows[-3:]])), 5),
            "clip_frac_45_50": round(float(np.mean([r["clip_frac_45_50"] for r in gate_rows[-3:]])), 5),
            "entropy_45_50": round(float(np.mean([r["entropy_45_50"] for r in gate_rows[-3:]])), 5),
            "expl_var_45_50": round(float(np.mean([r["expl_var_45_50"] for r in gate_rows[-3:]])), 5),
            "val_loss_45_50": round(float(np.mean([r["val_loss_45_50"] for r in gate_rows[-3:]])), 5),
            "boss5_count": pooled_b5_k,
            "boss5_games": 600,
            "boss5_rate": round(pooled_b5, 5),
            "boss5_wilson_lo": round(cb_lo, 5),  # deal-clustered CI for pooled
            "boss5_wilson_hi": round(cb_hi, 5),
            "top_boss_ante": round(float(np.mean([r["top_boss_ante"] for r in gate_rows[-3:]])), 4),
            "mean_blinds": round(float(np.mean([r["mean_blinds"] for r in gate_rows[-3:]])), 4),
            "wins": sum(r["wins"] for r in gate_rows[-3:]),
            "dead_ends": sum(r["dead_ends"] for r in gate_rows[-3:]),
            "masked_taken": sum(r["masked_taken"] for r in gate_rows[-3:]),
            "forced_exits": sum(r["forced_exits"] for r in gate_rows[-3:]),
            "truncations": sum(r["truncations"] for r in gate_rows[-3:]),
            "hand_ref_overflow": sum(r["hand_ref_overflow"] for r in gate_rows[-3:]),
            "ao_firings": sum(r["ao_firings"] for r in gate_rows[-3:]),
            "ao_changed": sum(r["ao_changed"] for r in gate_rows[-3:]),
        })

    with open(OUT_DIR / "gate_recomputed.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(gate_rows[0].keys()))
        w.writeheader()
        w.writerows(gate_rows)

    # Cross-check Boss 1-8 clear rates
    print("\n=== BOSS CLEAR RATES BY ANTE (600 GAMES POOLED) ===")
    boss_rows = []
    for arm in ("A2", "v3.1", "L", "S"):
        pref = ARMS[arm]["copy_prefix"]
        ev = all_eval[arm]
        rates = {}
        for a in range(1, 9):
            cnt = sum(ev[f"{pref}{k}"]["ante_boss_counts"][a] for k in (1, 2, 3))
            rates[a] = cnt / 600.0
        top_b = np.mean([ev[f"{pref}{k}"]["top_boss_ante_mean"] for k in (1, 2, 3)])
        print(f"  {arm:4s}: " + "  ".join(f"A{a}={rates[a]:.1%}" for a in range(1, 9)) + f"  | topBoss={top_b:.3f}")
        for k in (1, 2, 3):
            c = ev[f"{pref}{k}"]
            boss_rows.append({"arm": arm, "copy": f"s{k}", "top_boss_ante": round(c["top_boss_ante_mean"], 4), **{f"A{a}": round(c["ante_boss_rates"][a], 4) for a in range(1, 9)}})
        boss_rows.append({"arm": arm, "copy": "pooled", "top_boss_ante": round(float(top_b), 4), **{f"A{a}": round(rates[a], 4) for a in range(1, 9)}})
    with open(OUT_DIR / "curve_boss_clears.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(boss_rows[0].keys()))
        w.writeheader()
        w.writerows(boss_rows)

    # Paired deal comparison on Ante 5 Boss (S vs v3.1, S vs A2, S vs L)
    print("\n=== PAIRED DEAL COMPARISON ON ANTE 5 BOSS (600 PAIRED COPY-DEAL GAMES) ===")
    paired_rows = []
    for other in ("v3.1", "A2", "L"):
        s_vecs = np.vstack([all_eval["S"][f"v3_1S_s{k}"]["boss5_vec"] for k in (1, 2, 3)])
        o_pref = ARMS[other]["copy_prefix"]
        o_vecs = np.vstack([all_eval[other][f"{o_pref}{k}"]["boss5_vec"] for k in (1, 2, 3)])
        diff_per_deal = (s_vecs - o_vecs).mean(axis=0)  # 200 deals
        diff_mean = float(diff_per_deal.mean())
        ci_lo, ci_hi = clustered_bootstrap_ci(diff_per_deal)
        only_s = int(((s_vecs == 1) & (o_vecs == 0)).sum())
        only_o = int(((s_vecs == 0) & (o_vecs == 1)).sum())
        both = int(((s_vecs == 1) & (o_vecs == 1)).sum())
        # per twin
        twin_str = []
        for k in range(3):
            ps = int(((s_vecs[k] == 1) & (o_vecs[k] == 0)).sum())
            po = int(((s_vecs[k] == 0) & (o_vecs[k] == 1)).sum())
            pval = two_sided_sign_test_p(ps, po)
            twin_str.append(f"s{k+1}: {s_vecs[k].mean()-o_vecs[k].mean():+.1%} ({ps}/{po}, p={pval:.3g})")
        print(
            f"  S vs {other:4s}: diff={diff_mean:+.2%} (clustered 95% CI [{ci_lo:+.2%}, {ci_hi:+.2%}]) "
            f"| both={both} only_S={only_s} only_{other}={only_o} | " + "; ".join(twin_str)
        )
        paired_rows.append({
            "comparison": f"S_vs_{other}",
            "diff_pooled": round(diff_mean, 5),
            "ci95_lo": round(ci_lo, 5),
            "ci95_hi": round(ci_hi, 5),
            "both": both,
            "only_S": only_s,
            "only_other": only_o,
        })
    with open(OUT_DIR / "paired_boss5.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(paired_rows[0].keys()))
        w.writeheader()
        w.writerows(paired_rows)

    # 0-5M Training trajectory on 0.5M windows
    print("\n=== 0-5M TRAINING TRAJECTORY (0.5M WINDOWS, 3-COPY MEANS) ===")
    windows = [(i * 500_000, (i + 1) * 500_000) for i in range(10)]
    traj_rows = []
    for lo, hi in windows:
        line_parts = [f"{lo/1e6:.1f}-{hi/1e6:.1f}M:"]
        for arm in ("A2", "v3.1", "L", "S"):
            ws = [log_window(all_logs[(arm, k)], lo, hi, metrics_log) for k in (1, 2, 3)]
            ante_m = float(np.mean([w["balatro/mean_ante_reached"] for w in ws]))
            ante_per = "/".join(f"{w['balatro/mean_ante_reached']:.2f}" for w in ws)
            kl_m = float(np.mean([w["train/approx_kl"] for w in ws]))
            clip_m = float(np.mean([w["train/clip_fraction"] for w in ws]))
            ent_m = float(np.mean([w["train/entropy_loss"] for w in ws]))
            ev_m = float(np.mean([w["train/explained_variance"] for w in ws]))
            vl_m = float(np.mean([w["train/value_loss"] for w in ws]))
            bl_m = float(np.mean([w["balatro/mean_rounds_beaten"] for w in ws]))
            line_parts.append(f"{arm}={ante_m:.2f} (kl={kl_m:.4f})")
            traj_rows.append({
                "window": f"{lo/1e6:.1f}-{hi/1e6:.1f}M",
                "lo": lo,
                "hi": hi,
                "arm": arm,
                "ante_mean": round(ante_m, 4),
                "ante_s1": round(ws[0]["balatro/mean_ante_reached"], 4),
                "ante_s2": round(ws[1]["balatro/mean_ante_reached"], 4),
                "ante_s3": round(ws[2]["balatro/mean_ante_reached"], 4),
                "blinds_mean": round(bl_m, 4),
                "approx_kl": round(kl_m, 5),
                "clip_fraction": round(clip_m, 4),
                "entropy_loss": round(ent_m, 4),
                "explained_variance": round(ev_m, 4),
                "value_loss": round(vl_m, 4),
            })
        print("  " + " | ".join(line_parts))
    with open(OUT_DIR / "training_curve_500k.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(traj_rows[0].keys()))
        w.writeheader()
        w.writerows(traj_rows)


if __name__ == "__main__":
    main()
