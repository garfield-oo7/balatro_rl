"""Render every table the README quotes from data/. Usage: report.py DATA_DIR > tables.md"""
import csv
import glob
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

D = Path(sys.argv[1])
RUNS = ("v31", "a2")
NAME = {"v31": "v3.1", "a2": "A2"}
PH = ["hand", "shop", "pack", "blind_select"]


def f(x, n=3):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "-"
    return f"{x:.{n}g}"


def m3(xs, n=3):
    xs = [x for x in xs if x is not None and not np.isnan(x)]
    if not xs:
        return "-"
    return f"{f(np.mean(xs), n)} ({'/'.join(f(x, 2) for x in xs)})" if len(xs) > 1 else f(xs[0], n)


def table(head, rows):
    print("| " + " | ".join(head) + " |")
    print("|" + "---|" * len(head))
    for r in rows:
        print("| " + " | ".join(str(x) for x in r) + " |")
    print()


# ------------------------------------------------------------------ Q1 logs
def q1():
    d = defaultdict(dict)
    for r in csv.DictReader(open(D / "log_1m.csv")):
        d[(r["run"], r["metric"])].setdefault(int(r["bin_end"]), {})[int(r["seed"])] = float(r["value"])
    bins = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 18, 20, 25, 30]
    groups = {
        "Update size": ["train/approx_kl", "train/clip_fraction", "kl_over_lr2", "train/learning_rate"],
        "Losses and critic": ["train/entropy_loss", "train/explained_variance", "train/value_loss",
                              "train/policy_gradient_loss"],
        "Training games (last 200 episodes, sampled play on training deals)": [
            "balatro/win_rate", "balatro/mean_ante_reached", "balatro/mean_rounds_beaten", "run/agent_steps"],
        "Action mix (mean per-episode share of decisions)": [
            "actions/PlayHand", "actions/Discard", "actions/SkipBlind", "actions/BuyCard", "actions/SellJoker",
            "actions/Reroll", "actions/OpenBooster", "actions/PickPackCard", "actions/SkipPack"],
    }
    print("## Q1. Step-matched log tables (1M bins; 3-copy mean, then s1/s2/s3)\n")
    print("Each cell is the mean over the logged updates in the 1M steps that end at the column's step.\n")
    for g, mets in groups.items():
        print(f"### {g}\n")
        rows = []
        for m in mets:
            for run in RUNS:
                rows.append([m.split("/")[-1], NAME[run]] + [m3([d[(run, m)][b * 10**6].get(k) for k in (1, 2, 3)])
                                                              if b * 10**6 in d[(run, m)] else "-" for b in bins])
        table(["metric", "run"] + [f"{b}M" for b in bins], rows)
    print("### When the two runs separate\n")
    print("First 1M bin from which the 3 v3.1 copies and the 3 A2 copies do not overlap for 3 bins in a row.\n")
    rows = [[r["metric"], r["first_bin_apart"] and f"{int(r['first_bin_apart']) // 10**6}M", r["v31_vs_a2"],
             r["bins_apart_of_30"]] for r in csv.DictReader(open(D / "separation.csv"))]
    rows.sort(key=lambda r: int(r[1][:-1]) if r[1] else 99)
    table(["metric", "first bin apart", "v3.1 is", "bins apart (of 30)"], rows)


# ------------------------------------------------------------------ Q2/Q4/Q5 updates
def load_updates():
    U = defaultdict(dict)
    for p in glob.glob(str(D / "updates" / "up_*.json")):
        run, step, seed = re.search(r"up_(v31|a2)_(\d+)_s(\d)", p).groups()
        U[(run, int(step))][int(seed)] = json.load(open(p))
    return U


def q2(U):
    steps = sorted({s for _r, s in U})
    print("## Q2. One update, replayed exactly, by phase\n")
    print("Each row is the update the run made right after the checkpoint (the logged approx_kl matches the log). "
          "Cells: 3-copy mean (s1/s2/s3). KL is the exact KL(old || new) per decision on the update's own 8,192 "
          "decisions. dlogit is the RMS change of the centred legal log-probabilities.\n")
    rows = []
    for s in steps:
        for run in RUNS:
            us = U.get((run, s), {})
            if not us:
                continue
            g = lambda fn: m3([fn(us[k]) if k in us else None for k in (1, 2, 3)])   # noqa: E731
            u1 = lambda d: d["updates"]["1.0"]                                     # noqa: E731
            rows.append([f"{s / 1e6:.1f}M", NAME[run], g(lambda d: u1(d)["logged"]["approx_kl"]),
                         g(lambda d: u1(d)["logged"]["clip_fraction"]), g(lambda d: u1(d)["rollout"]["mean_kl"])]
                        + [g(lambda d, p=p: u1(d)["rollout"]["phases"].get(p, {}).get("mean_kl")) for p in PH])
    table(["step", "run", "logged approx_kl", "clip", "exact KL", "hand KL", "shop KL", "pack KL", "blind KL"], rows)
    print("### Share of decisions and share of the KL, by phase (3-copy means)\n")
    rows = []
    for s in steps:
        for run in RUNS:
            us = U.get((run, s), {})
            if not us:
                continue
            ph = lambda d: d["updates"]["1.0"]["rollout"]["phases"]          # noqa: E731
            mean = lambda fn: f(np.mean([fn(us[k]) for k in us]))            # noqa: E731
            rows.append([f"{s / 1e6:.1f}M", NAME[run]]
                        + [f"{mean(lambda d, p=p: ph(d).get(p, {}).get('share_decisions', 0))} / "
                           f"{mean(lambda d, p=p: ph(d).get(p, {}).get('share_kl', 0))}" for p in PH])
    table(["step", "run"] + [f"{p}: decisions / KL" for p in PH], rows)
    print("### Entropy, logit movement and top-action change, by phase (3-copy means)\n")
    rows = []
    for s in steps:
        for run in RUNS:
            us = U.get((run, s), {})
            if not us:
                continue
            ph = lambda d: d["updates"]["1.0"]["rollout"]["phases"]          # noqa: E731
            mean = lambda fn: f(np.mean([fn(us[k]) for k in us]))            # noqa: E731
            rows.append([f"{s / 1e6:.1f}M", NAME[run]]
                        + [f"{mean(lambda d, p=p: ph(d).get(p, {}).get('entropy', np.nan))} / "
                           f"{mean(lambda d, p=p: ph(d).get(p, {}).get('rms_dlogit', np.nan))} / "
                           f"{mean(lambda d, p=p: ph(d).get(p, {}).get('top_flip', np.nan))}" for p in PH])
    table(["step", "run"] + [f"{p}: entropy / dlogit / top flip" for p in PH], rows)
    print("### The exact-KL gap split into action mix and within-phase change (3-copy means)\n")
    print("gap = sum over phases of (v3.1 share x v3.1 KL - A2 share x A2 KL) = mix part + within part, with "
          "mix = sum (share_v31 - share_a2) x KL_a2 and within = sum share_v31 x (KL_v31 - KL_a2).\n")
    rows = []
    for s in steps:
        if not U.get(("v31", s)) or not U.get(("a2", s)):
            continue
        sh, kl = {}, {}
        for run in RUNS:
            us = U[(run, s)]
            for p in ("hand", "shop", "pack", "blind_select", "round_eval"):
                sh[(run, p)] = np.mean([us[k]["updates"]["1.0"]["rollout"]["phases"].get(p, {}).get("share_decisions", 0)
                                        for k in us])
                kl[(run, p)] = np.mean([us[k]["updates"]["1.0"]["rollout"]["phases"].get(p, {}).get("mean_kl", 0)
                                        for k in us])
        ps = ("hand", "shop", "pack", "blind_select", "round_eval")
        gap = sum(sh[("v31", p)] * kl[("v31", p)] - sh[("a2", p)] * kl[("a2", p)] for p in ps)
        mix = sum((sh[("v31", p)] - sh[("a2", p)]) * kl[("a2", p)] for p in ps)
        within = {p: sh[("v31", p)] * (kl[("v31", p)] - kl[("a2", p)]) for p in ps}
        rows.append([f"{s / 1e6:.1f}M", f(gap), f(mix)] + [f(within[p]) for p in PH])
    table(["step", "gap", "mix part", "within: hand", "within: shop", "within: pack", "within: blind"], rows)


def q5(U):
    steps = sorted({s for _r, s in U})
    print("## Q5. Size and direction of one update\n")
    print("held-out / rollout: the update's exact KL on decisions it did not train on (the pre-update policy's play on "
          "KLAN deals) divided by its KL on its own rollout. lr x0.5: the same update (same rollout, same minibatch "
          "order) at half the learning rate, as a ratio of the full-lr KL. Gradient cosine: the policy gradient on "
          "envs 0-3 against envs 4-7, all actor parameters, raw and Adam-preconditioned. KL per |dtheta|^2: exact KL "
          "divided by the squared norm of the actor's parameter step.\n")
    rows = []
    for s in steps:
        for run in RUNS:
            us = U.get((run, s), {})
            if not us:
                continue
            g = lambda fn: m3([fn(us[k]) if k in us else None for k in (1, 2, 3)])   # noqa: E731
            u1 = lambda d: d["updates"]["1.0"]                                     # noqa: E731
            rows.append([f"{s / 1e6:.1f}M", NAME[run],
                         g(lambda d: u1(d)["heldout"]["mean_kl"] / u1(d)["rollout"]["mean_kl"]),
                         g(lambda d: d["updates"]["0.5"]["rollout"]["mean_kl"] / u1(d)["rollout"]["mean_kl"]
                           if "0.5" in d["updates"] else None),
                         g(lambda d: d["grad_split"]["raw"]["ALL_ACTOR"]["cos"]),
                         g(lambda d: d["grad_split"]["adam"]["ALL_ACTOR"]["cos"]),
                         g(lambda d: u1(d)["actor_step_norm"]),
                         g(lambda d: u1(d)["kl_per_actor_step2"])])
    table(["step", "run", "held-out / rollout KL", "lr x0.5 KL ratio", "grad cos raw", "grad cos Adam",
           "actor |dtheta|", "KL per |dtheta|^2"], rows)
    print("### Held-out KL by phase (3-copy means): held-out KL / rollout KL\n")
    rows = []
    for s in steps:
        for run in RUNS:
            us = U.get((run, s), {})
            if not us:
                continue
            u1 = lambda d: d["updates"]["1.0"]                                     # noqa: E731
            cell = []
            for p in PH:
                h = np.mean([u1(us[k])["heldout"]["phases"].get(p, {}).get("mean_kl", np.nan) for k in us])
                r = np.mean([u1(us[k])["rollout"]["phases"].get(p, {}).get("mean_kl", np.nan) for k in us])
                cell.append(f"{f(h)} / {f(r)}")
            rows.append([f"{s / 1e6:.1f}M", NAME[run]] + cell)
    table(["step", "run"] + PH, rows)


def q4(U):
    steps = sorted({s for _r, s in U})
    mods = ["trunk_ln", "trunk_l1", "trunk_l2", "action_net", "menu", "hand_inp", "hand_enc", "hand_ctx", "hand_out",
            "shop_inp", "shop_ctx", "shop_mid", "shop_out", "key_emb", "attn_query", "enc_hand_card_mlp",
            "enc_hand_card_ln", "enc_joker_mlp", "enc_joker_ln", "enc_shop_item_mlp", "enc_consumable_mlp"]
    for title, key in (("Gradient cosine between the two halves of the rollout (raw), per module", "cos_raw"),
                       ("Pre-clip gradient norm per module (mean over the update's minibatches)", "gn"),
                       ("Relative parameter step |dtheta| / |theta| in one update, per module", "rel")):
        print(f"### {title} (3-copy means)\n")
        rows = []
        for m in mods:
            row = [m]
            for s in steps:
                for run in RUNS:
                    us = U.get((run, s), {})
                    vals = []
                    for d in us.values():
                        u1 = d["updates"]["1.0"]
                        v = {"cos_raw": d["grad_split"]["raw"].get(m, {}).get("cos"),
                             "gn": u1["grad_norm_by_group_mean"].get(m), "rel": u1["rel_step"].get(m)}[key]
                        if v is not None:
                            vals.append(v)
                    row.append(f(np.mean(vals)) if vals else "-")
            rows.append(row)
        table(["module"] + [f"{s / 1e6:.0f}M {NAME[r]}" for s in steps for r in RUNS], rows)


def q4_sweep():
    p = D / "param_sweep.csv"
    if not p.exists():
        return
    rows = list(csv.DictReader(open(p)))
    by = defaultdict(list)
    for r in rows:
        by[(r["run"], r["group"], int(r["step"]))].append(r)
    marks = [540672, 1032192, 2015232, 5013504, 10027008, 15040512, 20004864, 25018368, 30007296]
    print("## Q4. Weights and Adam state per module, every checkpoint (3-copy means)\n")
    for col, title in (("norm", "Weight norm"), ("below_eps", "Share of entries with sqrt(v_hat) below eps (not trained)"),
                       ("adam_ratio_live", "Adam |m_hat| / sqrt(v_hat) over live entries: one step's size in units of lr"),
                       ("rel_adam_step_live", "One Adam step relative to the module's RMS weight (live entries)"),
                       ("ln_gain_mean", "LayerNorm mean gain")):
        print(f"### {title}\n")
        out = []
        for run in RUNS:
            groups = sorted({g for (r, g, _s) in by if r == run})
            for g in groups:
                vals = []
                for s in marks:
                    v = [float(x[col]) for x in by.get((run, g, s), []) if x[col] != ""]
                    vals.append(f(np.mean(v)) if v else "-")
                if any(v != "-" for v in vals):
                    out.append([NAME[run], g] + vals)
        table(["run", "module"] + [f"{s / 1e6:.1f}M" for s in marks], out)


def q3():
    files = sorted(glob.glob(str(D / "drift" / "drift_*.json")))
    if not files:
        return
    R = defaultdict(dict)
    for p in files:
        d = json.load(open(p))
        R[d["run"]][d["seed"]] = d
    print("## Q3. Fixed decision set, every checkpoint\n")
    print("kl_gapG: mean exact KL between checkpoints G apart (about G x 1M steps). cos: cosine between successive "
          "1M changes of the centred log-probs (negative = undoing, 0 = unrelated, positive = same direction). "
          "top chg: share of decisions whose top action changes between consecutive checkpoints. revert: share of "
          "those whose top action returns at the next checkpoint (A -> B -> A). path/net: TV path over 4 gaps / "
          "TV net (1 = straight). 3-copy means (s1/s2/s3).\n")
    for w in ("1-5M", "5-10M", "10-20M", "20-30M"):
        print(f"### Window {w}\n")
        rows = []
        for p in PH:
            for run in RUNS:
                g = lambda key: m3([R[run][k]["windows"][w].get(p, {}).get(key) for k in sorted(R[run])])  # noqa: E731
                rows.append([p, NAME[run], g("kl_gap1"), g("kl_gap2"), g("kl_gap3"), g("kl_gap5"),
                             g("cos_consec"), g("top_change"), g("revert"), g("tv_path_over_net_4")])
        table(["phase", "run", "kl_gap1", "kl_gap2", "kl_gap3", "kl_gap5", "cos", "top chg", "revert", "path/net"], rows)
    print("### The last three checkpoints (6 and 3 updates apart)\n")
    rows = []
    for run in RUNS:
        for k in sorted(R[run]):
            c = R[run][k]["consecutive"]
            for r in c[-2:]:
                for p in ("hand", "shop"):
                    x = r["phases"].get(p, {})
                    rows.append([NAME[run], k, f"{r['from']}->{r['to']}", p, f(x.get("kl")), f(x.get("cos_consec")),
                                 f(x.get("top_change")), f(x.get("revert"))])
    table(["run", "seed", "pair", "phase", "KL", "cos to next", "top chg", "revert"], rows)
    print("### Tanh saturation of the heads (|a| > 0.95), on the fixed set\n")
    rows = []
    for run in RUNS:
        for k in sorted(R[run]):
            sat = R[run][k]["tanh_sat"]
            for t in ("1032192", "5013504", "10027008", "20004864", "30007296"):
                if t in sat:
                    rows.append([NAME[run], k, t] + [f(sat[t][h]) for h in ("hand", "shop1", "shop2")])
    table(["run", "seed", "step", "hand hidden", "shop hidden 1", "shop hidden 2"], rows)


def module_kl():
    files = glob.glob(str(D / "module_kl" / "mk_*.json"))
    if not files:
        return
    M = defaultdict(dict)
    for p in files:
        run, step, seed = re.search(r"mk_(v31|a2)_(\d+)_s(\d)", p).groups()
        M[(run, int(step))][int(seed)] = json.load(open(p))["updates"]["1.0"]
    print("### Which module's step makes the KL (one update; the step of one module group applied alone)\n")
    print("Exact KL on the update's own rollout when only that group's part of the update is applied, the rest left "
          "at the old weights. 'latent path' = every module before the actor latent (trunk, and in v3.1 the entity "
          "encoders, attention queries and key embeddings). 'heads' = everything after it (action_net, menu, hand "
          "and shop heads). The parts do not add up exactly: KL is not additive. 3-copy means.\n")
    keys = ["ALL_SHARED(latent path)", "ALL_HEADS(after latent)", "trunk_l1", "trunk_l2", "shop_ctx", "hand_ctx",
            "action_net", "hand_inp", "hand_enc", "enc_joker_mlp", "enc_hand_card_mlp", "enc_shop_item_mlp"]
    rows = []
    for s in sorted({s for _r, s in M}):
        for run in RUNS:
            us = M.get((run, s), {})
            if not us:
                continue
            full = np.mean([u["rollout"]["mean_kl"] for u in us.values()])
            for k in keys:
                if k not in next(iter(us.values()))["module_kl"]:
                    continue
                v = lambda p: f(np.mean([u["module_kl"][k].get(p, np.nan) for u in us.values()]))   # noqa: E731
                rows.append([f"{s / 1e6:.0f}M", NAME[run], k, f(full), v("mean_kl"), v("hand"), v("shop"), v("pack"),
                             v("blind_select")])
    table(["step", "run", "step applied", "full update KL", "KL all", "hand", "shop", "pack", "blind"], rows)


def q3_extra():
    files = sorted(glob.glob(str(D / "drift" / "drift_*.json")))
    if not files:
        return
    R = defaultdict(dict)
    for p in files:
        d = json.load(open(p))
        R[d["run"]][d["seed"]] = d
    print("### Latent size and head sensitivity on the fixed set\n")
    print("|z|: mean norm of the actor latent (the trunk output every head reads). KL@1%: mean exact KL when each "
          "decision's latent gets random noise of 1% of its own norm (fixed noise seed). 3-copy means.\n")
    steps = sorted(next(iter(R["v31"].values()))["latent_sensitivity_1pct"], key=int)
    rows = []
    for t in steps:
        row = [f"{int(t) / 1e6:.0f}M"]
        for run in RUNS:
            for p in ("hand", "shop", "pack"):
                row.append(f(np.mean([d["latent_sensitivity_1pct"][t][p]["kl"] for d in R[run].values()
                                      if t in d["latent_sensitivity_1pct"]])))
            row.append(f(np.mean([d["latent_sensitivity_1pct"][t]["hand"]["latent_norm"] for d in R[run].values()
                                  if t in d["latent_sensitivity_1pct"]])))
        rows.append(row)
    table(["step", "v3.1 hand KL@1%", "v3.1 shop KL@1%", "v3.1 pack KL@1%", "v3.1 |z| (hand)",
           "A2 hand KL@1%", "A2 shop KL@1%", "A2 pack KL@1%", "A2 |z| (hand)"], rows)
    U = load_updates()
    if not U:
        return
    print("### Net movement against per-update movement, at the 6-update gap (small-KL regime)\n")
    print("net = exact KL between checkpoints 29933568 and 29982720 (6 updates apart) on the fixed set. per-update = "
          "the replayed update at 29982720, held-out KL, x 6. With small steps, a ratio near 1 means the 6 updates "
          "add up like a random walk, near 6 that they keep one direction, below 1 that they cancel. At the 1M gaps "
          "the KL is 1 to 4 nats, outside that regime, so this calibration is only used here. 3-copy means "
          "(s1/s2/s3).\n")
    rows = []
    for p in ("hand", "shop", "pack"):
        row = [p]
        for run in RUNS:
            rs = []
            for k, d in sorted(R[run].items()):
                pair = [c for c in d["consecutive"] if c["from"] == 29933568]
                u = U.get((run, 29982720), {}).get(k)
                if pair and u:
                    per = u["updates"]["1.0"]["heldout"]["phases"][p]["mean_kl"] * 6
                    rs.append(pair[0]["phases"][p]["kl"] / per)
            row.append(m3(rs))
        rows.append(row)
    table(["phase", "v3.1 net / (6 x per-update)", "A2 net / (6 x per-update)"], rows)


def progress_vs_kl():
    d = defaultdict(dict)
    for r in csv.DictReader(open(D / "log_1m.csv")):
        d[(r["run"], r["metric"])].setdefault(int(r["bin_end"]), []).append(float(r["value"]))
    print("### Progress per 1M steps against update size (training logs, 3-copy means)\n")
    print("ante gain = change in mean ante reached (last 200 training games) over the window, per 1M steps. The "
          "entropy coefficient and the learning rate both fall linearly over the same 30M steps, so the windows "
          "differ in more than KL.\n")
    rows = []
    for lo, hi in ((1, 3), (3, 6), (6, 10), (10, 15), (15, 20), (20, 25), (25, 30)):
        row = [f"{lo}-{hi}M"]
        for run in RUNS:
            a = lambda b: np.mean(d[(run, "balatro/mean_ante_reached")][b * 10**6])            # noqa: E731
            kl = np.mean([np.mean(d[(run, "train/approx_kl")][b * 10**6]) for b in range(lo + 1, hi + 1)])
            row += [f((a(hi) - a(lo)) / (hi - lo)), f(kl)]
        rows.append(row)
    table(["window", "v3.1 ante gain / 1M", "v3.1 approx_kl", "A2 ante gain / 1M", "A2 approx_kl"], rows)


q1()
progress_vs_kl()
U = load_updates()
if U:
    q2(U)
    q5(U)
    module_kl()
    q4(U)
q4_sweep()
q3()
q3_extra()
