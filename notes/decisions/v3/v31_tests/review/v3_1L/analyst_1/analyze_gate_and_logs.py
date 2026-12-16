"""Independent verification of Gate Bar 1, log health, provenance, and 0-5M training curves.

Read-only on jobs/. Writes CSVs beside this script.
"""
from __future__ import annotations

import csv
import glob
import hashlib
import json
import math
import re
import statistics as st
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent
JOBS = Path("/Users/garfield007/personal_projects/balatro_rl/jobs")

LOG_GLOBS = {
    "v3_1L": str(JOBS / "v31t/run/logs/v3_1L_s{k}.*.log"),
    "v3.1": str(JOBS / "v31/run/logs/v3_1_s{k}.*.log"),
    "A2": str(JOBS / "v3a2/run/logs/v3_0_short_s{k}.*.log"),
}

ROW_RE = re.compile(r"^\|\s*(\S[^|]*?)\s*\|\s*([^|]*?)\s*\|$")
T_2DF = 4.302652729911275


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_blocks(path: str):
    cur, sect = {}, ""
    with open(path, errors="replace") as f:
        for line in f:
            m = ROW_RE.match(line.rstrip("\n"))
            if not m:
                if cur:
                    yield cur
                cur, sect = {}, ""
                continue
            k, v = m.group(1), m.group(2)
            if k.endswith("/") and v == "":
                sect = k
            else:
                try:
                    cur[sect + k] = float(v)
                except ValueError:
                    pass
    if cur:
        yield cur


def parse_series(pattern: str, k: int) -> tuple[list[str], list[dict]]:
    files = sorted(
        glob.glob(pattern.format(k=k)),
        key=lambda p: re.search(r"\.(\d{4}_\d{6})\.", p).group(1),
    )
    rows = {}
    for f in files:
        got = [b for b in parse_blocks(f) if "time/total_timesteps" in b]
        if not got:
            continue
        t0 = got[0]["time/total_timesteps"]
        rows = {t: r for t, r in rows.items() if t < t0}
        for b in got:
            rows[b["time/total_timesteps"]] = b
    return files, [rows[t] for t in sorted(rows)]


def check_provenance_and_health(all_series: dict) -> None:
    print("=" * 96)
    print("1. PROVENANCE, CHECKSUMS, SCHEDULES, AND LOG HEALTH")
    print("=" * 96)
    eval_meta = json.loads((JOBS / "v31t/run/eval/v3_1L_5M_dev200/v3_eval.json").read_text())
    for k in (1, 2, 3):
        cname = f"v3_1L_s{k}"
        run_dir = JOBS / f"v31t/run/runs/jackdaw_0.2.3/{cname}"
        fzip = run_dir / "final.zip"
        man = run_dir / "manifest.json"
        f_sha = sha256_file(fzip)
        m_sha = sha256_file(man)
        meta_c = eval_meta["copies"][cname]
        f_ok = f_sha == meta_c["model_sha256"]
        m_ok = m_sha == meta_c["manifest_sha256"]

        files, rows = all_series[("v3_1L", k)]
        last = rows[-1]
        # Scan raw log for NaN/Inf/Traceback
        bad_lines = 0
        for fp in files:
            with open(fp, errors="replace") as f:
                for ln in f:
                    low = ln.lower()
                    if "traceback" in low or "nan" in low or " inf" in low:
                        # exclude normal words containing nan/inf if any
                        if re.search(r"\b(traceback|nan|inf|-inf)\b", low):
                            bad_lines += 1
        print(
            f"  {cname}: files={len(files)} updates={len(rows)} "
            f"t_range=[{int(rows[0]['time/total_timesteps'])}, {int(last['time/total_timesteps'])}] "
            f"final_sha_ok={f_ok} manifest_sha_ok={m_ok} bad_lines={bad_lines}"
        )
        print(
            f"    last update: lr={last.get('train/learning_rate', float('nan')):.6g} "
            f"ent_coef={last.get('train/ent_coef', float('nan')):.6g} "
            f"ref_ovf={last.get('shop/ref_overflow_total', 0):.0f} "
            f"sub={last.get('shop/subsampled_total', 0):.0f} "
            f"hand_ovf={last.get('hand/ref_overflow_total', 0):.0f} "
            f"dead={last.get('balatro/dead_ends', 0):.0f} "
            f"forced={last.get('balatro/forced_exits', 0):.0f}"
        )

    # Check theoretical linear schedules at 5,005,312 of 30,000,000
    # Note: SB3 logs train/learning_rate from previous update (4,997,120)
    frac = 4_997_120 / 30_000_000
    exp_lr = 3e-4 + (3e-5 - 3e-4) * frac
    exp_ent = 0.03 + (0.005 - 0.03) * frac
    print(f"  Expected 30M linear schedule at ~5.00M: lr={exp_lr:.6g}, ent_coef={exp_ent:.6g}")

    # Check A2 and v3.1 lr at 5M
    for r in ("v3.1", "A2"):
        lrs = []
        for k in (1, 2, 3):
            _, rows = all_series[(r, k)]
            near5 = [x for x in rows if 4_990_000 <= x["time/total_timesteps"] <= 5_015_000]
            if near5:
                lrs.append(near5[-1].get("train/learning_rate", float("nan")))
        print(f"  {r} lr near 5M: {[round(x, 7) for x in lrs]}")

    # Check heartbeats speed and rss_samples for v3_1L
    hb_path = JOBS / "v31t/run/logs/heartbeats.tsv"
    if hb_path.exists():
        sps_by_copy = {1: [], 2: [], 3: []}
        with open(hb_path) as f:
            hdr = f.readline().strip().split("\t")
            for ln in f:
                parts = ln.strip().split("\t")
                if len(parts) < len(hdr):
                    continue
                d = dict(zip(hdr, parts))
                run = d.get("run", "") or d.get("copy", "")
                if "v3_1L_s" in run:
                    k = int(run[-1])
                    try:
                        v = float(d.get("window_sps", d.get("sps_window", d.get("sps", "nan"))))
                        if v > 50:  # exclude 0 during pause
                            sps_by_copy[k].append(v)
                    except ValueError:
                        pass
        print("  Heartbeats (active window_sps > 50, excluding pause):")
        for k in (1, 2, 3):
            xs = sps_by_copy[k]
            if xs:
                print(f"    v3_1L_s{k}: n={len(xs)} med={st.median(xs):.1f} mean={st.fmean(xs):.1f} min={min(xs):.1f} max={max(xs):.1f}")
            else:
                print(f"    v3_1L_s{k}: no parsed sps (header={hdr})")

    # Also check time/fps in SB3 logs (excluding paused rollout)
    print("  SB3 logged steps_per_second_window (active > 50):")
    for r in ("v3_1L", "v3.1", "A2"):
        meds = []
        for k in (1, 2, 3):
            _, rows = all_series[(r, k)]
            xs = [
                x["time/steps_per_second_window"]
                for x in rows
                if x["time/total_timesteps"] <= 5_020_000
                and "time/steps_per_second_window" in x
                and x["time/steps_per_second_window"] > 50
            ]
            if xs:
                meds.append(round(st.median(xs), 1))
        print(f"    {r:6s} (0-5M): per-copy median window sps = {meds}")


def window_stats(rows: list[dict], lo: int, hi: int, col: str) -> dict:
    vals = [r[col] for r in rows if lo < r["time/total_timesteps"] <= hi and col in r]
    if not vals:
        return {"n": 0, "mean": float("nan"), "sd": float("nan"), "sem": float("nan"), "min": float("nan"), "max": float("nan")}
    arr = np.array(vals, dtype=float)
    sd = float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0
    return {
        "n": len(arr),
        "mean": float(np.mean(arr)),
        "sd": sd,
        "sem": sd / math.sqrt(len(arr)),
        "min": float(np.min(arr)),
        "max": float(np.max(arr)),
    }


def analyze_gate_bar1(all_series: dict) -> None:
    print("\n" + "=" * 96)
    print("2. GATE BAR 1 RECOMPUTATION: TRAINING MEAN ANTE REACHED")
    print("   Bar: >= 3.65 in at least 2 of 3 copies in (4.5M, 5.0M]")
    print("=" * 96)

    windows = [
        ("(4.0M, 4.5M]", 4_000_000, 4_500_000),
        ("(4.25M, 4.75M]", 4_250_000, 4_750_000),
        ("(4.5M, 5.0M] [GATE]", 4_500_000, 5_000_000),
        ("(4.5M, 5.006M] [+final]", 4_500_000, 5_006_000),
        ("(4.75M, 5.0M]", 4_750_000, 5_000_000),
        ("(5.0M, 5.5M] [contract]", 5_000_000, 5_500_000),
    ]

    csv_rows = []
    for wname, lo, hi in windows:
        print(f"\n  Window {wname}:")
        for r in ("v3_1L", "v3.1", "A2"):
            means, sds, sems, ns = [], [], [], []
            kls, clips = [], []
            for k in (1, 2, 3):
                _, rows = all_series[(r, k)]
                st_a = window_stats(rows, lo, hi, "balatro/mean_ante_reached")
                st_kl = window_stats(rows, lo, hi, "train/approx_kl")
                st_cl = window_stats(rows, lo, hi, "train/clip_fraction")
                means.append(st_a["mean"])
                sds.append(st_a["sd"])
                sems.append(st_a["sem"])
                ns.append(st_a["n"])
                kls.append(st_kl["mean"])
                clips.append(st_cl["mean"])
                csv_rows.append({
                    "window": wname, "recipe": r, "copy": f"s{k}", "n_updates": st_a["n"],
                    "ante_mean": round(st_a["mean"], 5) if not math.isnan(st_a["mean"]) else "",
                    "ante_sd": round(st_a["sd"], 5) if not math.isnan(st_a["sd"]) else "",
                    "ante_sem": round(st_a["sem"], 5) if not math.isnan(st_a["sem"]) else "",
                    "ante_min": round(st_a["min"], 4) if not math.isnan(st_a["min"]) else "",
                    "ante_max": round(st_a["max"], 4) if not math.isnan(st_a["max"]) else "",
                    "approx_kl": round(st_kl["mean"], 5) if not math.isnan(st_kl["mean"]) else "",
                    "clip_fraction": round(st_cl["mean"], 5) if not math.isnan(st_cl["mean"]) else "",
                })
            if any(math.isnan(x) for x in means):
                print(f"    {r:6s}: N/A")
                continue
            m3 = st.fmean(means)
            sd3 = st.stdev(means)
            n_pass = sum(x >= 3.65 for x in means)
            per_str = " / ".join(f"{m:.4f}±{se:.4f}" for m, se in zip(means, sems))
            print(
                f"    {r:6s}: copies(mean±SEM)=[{per_str}] (n={ns}) | "
                f"3-copy={m3:.4f}±{sd3:.4f} | >=3.65: {n_pass}/3 | "
                f"kl={st.fmean(kls):.4f} clip={st.fmean(clips):.3f}"
            )

    # Paired comparisons in GATE window (4.5M, 5.0M]
    print("\n  Paired twin comparisons in GATE window (4.5M, 5.0M]:")
    gate_means = {}
    for r in ("v3_1L", "v3.1", "A2"):
        gate_means[r] = [window_stats(all_series[(r, k)][1], 4_500_000, 5_000_000, "balatro/mean_ante_reached")["mean"] for k in (1, 2, 3)]
    for ref in ("v3.1", "A2"):
        diffs = [gate_means["v3_1L"][i] - gate_means[ref][i] for i in range(3)]
        m = st.fmean(diffs)
        sd = st.stdev(diffs)
        se = sd / math.sqrt(3)
        t = m / se if se > 0 else float("inf")
        print(
            f"    v3_1L - {ref:4s}: diffs={[round(d, 4) for d in diffs]} | "
            f"mean={m:+.4f} sd={sd:.4f} t(2df)={t:+.2f} 95%CI=[{m - T_2DF*se:+.4f}, {m + T_2DF*se:+.4f}]"
        )
    margins = [x - 3.65 for x in gate_means["v3_1L"]]
    print(f"    v3_1L margin above 3.65 bar: {[round(x, 4) for x in margins]} (min={min(margins):+.4f}, mean={st.fmean(margins):+.4f})")

    with open(OUT / "gate_bar1_recomputed.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(csv_rows[0].keys()))
        w.writeheader()
        w.writerows(csv_rows)


def analyze_trajectories(all_series: dict) -> None:
    print("\n" + "=" * 96)
    print("3. TRAINING TRAJECTORY (0 - 5M, 500k BINS, 3-COPY MEANS)")
    print("=" * 96)

    cols = [
        "balatro/mean_ante_reached",
        "balatro/mean_rounds_beaten",
        "train/approx_kl",
        "train/clip_fraction",
        "train/entropy_loss",
        "train/explained_variance",
        "train/value_loss",
        "train/policy_gradient_loss",
        "balatro/win_rate",
        "actions/PlayHand",
        "actions/Discard",
        "actions/BuyCard",
        "actions/SkipBlind",
        "menu/w_low",
        "menu/w_high",
        "menu/w_discard_p",
    ]

    bins_500k = [(i * 500_000, (i + 1) * 500_000) for i in range(10)]
    rows_500k = []
    hdr = f"{'Bin':>9} | {'Run':<5} | {'Ante':>6} {'(s1/s2/s3)':>17} | {'Blinds':>6} | {'KL':>6} {'Clip':>5} | {'Ent':>6} {'EV':>5} {'VLoss':>5} | {'Skip%':>5} {'Disc%':>5} {'Buy%':>5}"
    print(hdr)
    print("-" * len(hdr))
    for lo, hi in bins_500k:
        label = f"{lo/1e6:.1f}-{hi/1e6:.1f}M"
        for r in ("v3_1L", "v3.1", "A2"):
            per = {c: [] for c in cols}
            for k in (1, 2, 3):
                _, rows = all_series[(r, k)]
                sel = [x for x in rows if lo < x["time/total_timesteps"] <= hi]
                for c in cols:
                    vs = [x[c] for x in sel if c in x]
                    per[c].append(float(np.mean(vs)) if vs else float("nan"))
            m = {c: float(np.nanmean(per[c])) for c in cols}
            a_str = "/".join(f"{x:.2f}" for x in per["balatro/mean_ante_reached"])
            print(
                f"{label:>9} | {r:<5} | {m['balatro/mean_ante_reached']:6.3f} ({a_str:>15}) | "
                f"{m['balatro/mean_rounds_beaten']:6.2f} | {m['train/approx_kl']:6.4f} {m['train/clip_fraction']:5.3f} | "
                f"{m['train/entropy_loss']:6.3f} {m['train/explained_variance']:5.3f} {m['train/value_loss']:5.3f} | "
                f"{m['actions/SkipBlind']*100:5.2f} {m['actions/Discard']*100:5.1f} {m['actions/BuyCard']*100:5.2f}"
            )
            row = {"bin": label, "lo": lo, "hi": hi, "recipe": r}
            for c in cols:
                row[c] = round(m[c], 6)
                for idx in range(3):
                    row[f"{c}_s{idx+1}"] = round(per[c][idx], 6)
            rows_500k.append(row)
        print("-" * len(hdr))

    with open(OUT / "training_bins_500k.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows_500k[0].keys()))
        w.writeheader()
        w.writerows(rows_500k)

    # Also write 250k bins for finer crossover check
    bins_250k = [(i * 250_000, (i + 1) * 250_000) for i in range(20)]
    rows_250k = []
    for lo, hi in bins_250k:
        for r in ("v3_1L", "v3.1", "A2"):
            row = {"lo": lo, "hi": hi, "recipe": r}
            for c in ("balatro/mean_ante_reached", "train/approx_kl", "train/clip_fraction", "train/entropy_loss", "train/explained_variance"):
                vals = []
                for k in (1, 2, 3):
                    _, rows = all_series[(r, k)]
                    vs = [x[c] for x in rows if lo < x["time/total_timesteps"] <= hi and c in x]
                    vals.append(float(np.mean(vs)) if vs else float("nan"))
                row[c] = round(float(np.nanmean(vals)), 6)
                for i in range(3):
                    row[f"{c}_s{i+1}"] = round(vals[i], 6)
            rows_250k.append(row)
    with open(OUT / "training_bins_250k.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows_250k[0].keys()))
        w.writeheader()
        w.writerows(rows_250k)

    # KL trajectory, spikes, and slopes over 2M-5M and 3M-5M
    print("\n" + "=" * 96)
    print("4. KL SPIKES, TREND SLOPES (2M-5M & 3M-5M), AND ENTROPY/CLIP TRAJECTORY")
    print("=" * 96)
    for r in ("v3_1L", "v3.1", "A2"):
        print(f"  == {r} ==")
        for k in (1, 2, 3):
            _, rows = all_series[(r, k)]
            r25 = [x for x in rows if 2_000_000 < x["time/total_timesteps"] <= 5_000_000]
            r35 = [x for x in rows if 3_000_000 < x["time/total_timesteps"] <= 5_000_000]
            kls25 = np.array([x["train/approx_kl"] for x in r25])
            ts25 = np.array([x["time/total_timesteps"] / 1e6 for x in r25])
            antes25 = np.array([x["balatro/mean_ante_reached"] for x in r25])
            ts35 = np.array([x["time/total_timesteps"] / 1e6 for x in r35])
            antes35 = np.array([x["balatro/mean_ante_reached"] for x in r35])
            kls35 = np.array([x["train/approx_kl"] for x in r35])

            slope_ante_25 = np.polyfit(ts25, antes25, 1)[0]
            slope_ante_35 = np.polyfit(ts35, antes35, 1)[0]
            slope_kl_25 = np.polyfit(ts25, kls25, 1)[0]
            slope_kl_35 = np.polyfit(ts35, kls35, 1)[0]
            gt03 = int(np.sum(kls25 > 0.03))
            gt04 = int(np.sum(kls25 > 0.04))
            print(
                f"    s{k}: KL(2-5M) mean={kls25.mean():.4f} p95={np.percentile(kls25,95):.4f} max={kls25.max():.4f} "
                f"(>0.03: {gt03}/{len(kls25)}={gt03/len(kls25)*100:4.1f}%, >0.04: {gt04}) | "
                f"KL slope 2-5M={slope_kl_25:+.4f}/M 3-5M={slope_kl_35:+.4f}/M | "
                f"Ante slope 2-5M={slope_ante_25:+.3f}/M 3-5M={slope_ante_35:+.3f}/M"
            )

    # Check per-copy SkipBlind action share over 4.5-5M (training)
    print("\n  Training action shares in (4.5M, 5.0M] per copy:")
    for r in ("v3_1L", "v3.1", "A2"):
        parts = []
        for k in (1, 2, 3):
            _, rows = all_series[(r, k)]
            sk = window_stats(rows, 4_500_000, 5_000_000, "actions/SkipBlind")["mean"] * 100
            dc = window_stats(rows, 4_500_000, 5_000_000, "actions/Discard")["mean"] * 100
            bc = window_stats(rows, 4_500_000, 5_000_000, "actions/BuyCard")["mean"] * 100
            parts.append(f"s{k}: skip={sk:.2f}% disc={dc:.1f}% buy={bc:.2f}%")
        print(f"    {r:6s}: " + " | ".join(parts))


def main() -> None:
    all_series = {}
    for r, pat in LOG_GLOBS.items():
        for k in (1, 2, 3):
            all_series[(r, k)] = parse_series(pat, k)
    check_provenance_and_health(all_series)
    analyze_gate_bar1(all_series)
    analyze_trajectories(all_series)


if __name__ == "__main__":
    main()
