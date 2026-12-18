"""Markdown tables from probe.py's JSON outputs. Usage: python report.py SCRATCH_DIR > tables.md"""
import glob
import json
import sys
from collections import defaultdict

import numpy as np

S = sys.argv[1]
PH = ("hand", "shop", "pack", "blind_select")


def mean(xs):
    xs = [x for x in xs if x is not None]
    return float(np.mean(xs)) if xs else float("nan")


def kl_of(r):
    return r.get("kl") or r.get("kl_vs_patched_start")


def updates():
    print("## One controlled update (probe.py update)\n")
    rows = defaultdict(lambda: defaultdict(list))
    meta = {}
    for f in sorted(glob.glob(f"{S}/upd_*.json")):
        d = json.load(open(f))
        _, run, step, seed = f.rsplit("/", 1)[1].removesuffix(".json").split("_")
        meta[(run, step, seed)] = d
        for name, r in d["variants"].items():
            v = name.split("#")[0]
            k = kl_of(r)
            ph = k["phases"]
            rows[(run, step, v)]["approx_kl"].append(r["logged"]["approx_kl"])
            rows[(run, step, v)]["clip"].append(r["logged"]["clip_fraction"])
            rows[(run, step, v)]["kl"].append(k["mean_kl"])
            for p in PH:
                rows[(run, step, v)][f"kl_{p}"].append(ph.get(p, {}).get("mean_kl"))
                rows[(run, step, v)][f"share_{p}"].append(ph.get(p, {}).get("share_kl"))
            rows[(run, step, v)]["gn"].append(r["grad_norm_preclip"]["mean"])
            rows[(run, step, v)]["seeds"].append(seed)
    print("Means over training seeds and minibatch orders (n = runs averaged). approx_kl and clip_fraction are SB3's "
          "logged numbers (last-epoch mean on the taken actions; all-epoch mean); KL is the exact mean KL(before || "
          "after) over all legal actions of the 8,192 decisions; per phase the mean over that phase's decisions.\n")
    print("| run | step | variant | n | approx_kl | clip_frac | KL all | KL hand | KL shop | KL pack | KL blind | "
          "share hand | share shop | grad norm (pre-clip) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for (run, step, v), c in sorted(rows.items()):
        print(f"| {run} | {step} | {v} | {len(c['kl'])} | {mean(c['approx_kl']):.4f} | {mean(c['clip']):.3f} | "
              f"{mean(c['kl']):.4f} | {mean(c['kl_hand']):.4f} | {mean(c['kl_shop']):.4f} | {mean(c['kl_pack']):.4f} | "
              f"{mean(c['kl_blind_select']):.4f} | {mean(c['share_hand']):.2f} | {mean(c['share_shop']):.2f} | "
              f"{mean(c['gn']):.2f} |")
    print("\n### Per seed, base variant (minibatch-order mean) and the asrun replay\n")
    print("| run | step | seed | asrun approx_kl | asrun clip | base approx_kl | base KL all | adv std | lr | ent_coef |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for (run, step, seed), d in sorted(meta.items()):
        b = [r for n, r in d["variants"].items() if n.startswith("base#")]
        a = d["variants"].get("asrun#0")
        print(f"| {run} | {step} | {seed} | {a['logged']['approx_kl'] if a else float('nan'):.4f} | "
              f"{a['logged']['clip_fraction'] if a else float('nan'):.3f} | "
              f"{mean([r['logged']['approx_kl'] for r in b]):.4f} | {mean([r['kl']['mean_kl'] for r in b]):.4f} | "
              f"{d['advantages']['std']:.3f} | {d['lr']:.2e} | {d['ent_coef']:.4f} |")
    print("\n### Base variant: which term carries the KL (swap one term new-for-old), latent movement, RMS step\n")
    print("| run | step | seed | hand KL | hand: swap menu bias | hand: swap action_net | hand: swap head | "
          "shop KL | shop: swap shop head | blind: swap action_net | dlatent/latent hand |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for (run, step, seed), d in sorted(meta.items()):
        b = [r["kl"]["phases"] for n, r in d["variants"].items() if n.startswith("base#")]
        g = lambda p, k: mean([x.get(p, {}).get(k) for x in b])  # noqa: E731
        print(f"| {run} | {step} | {seed} | {g('hand','mean_kl'):.4f} | {g('hand','kl_swap_bias'):.4f} | "
              f"{g('hand','kl_swap_an'):.4f} | {g('hand','kl_swap_head'):.4f} | {g('shop','mean_kl'):.4f} | "
              f"{g('shop','kl_swap_shopz'):.4f} | {g('blind_select','kl_swap_an'):.4f} | {g('hand','dlatent_rel'):.3f} |")
    print("\n### Base variant: RMS parameter step per group in one update, and pre-clip gradient norm per group\n")
    groups = ("trunk", "action_net", "head", "menu", "shop", "critic")
    print("| run | step | seed | " + " | ".join(f"step {g}" for g in groups) + " | " + " | ".join(f"grad {g}" for g in groups)
          + " | share of minibatches clipped |")
    print("|---|---|---|" + "---|" * (2 * len(groups) + 1))
    for (run, step, seed), d in sorted(meta.items()):
        b = [r for n, r in d["variants"].items() if n.startswith("base#")]
        st = " | ".join(f"{mean([r['rms_step_by_group'].get(g) for r in b]):.1e}" for g in groups)
        gn = " | ".join(f"{mean([r['grad_norm_by_group_mean'].get(g) for r in b]):.3f}" for g in groups)
        print(f"| {run} | {step} | {seed} | {st} | {gn} | {mean([r['grad_norm_preclip']['share_clipped'] for r in b]):.2f} |")
    print("\n### Adam state at the checkpoint: share of entries whose sqrt(v) is below eps (1e-5)\n")
    print("| run | step | seed | " + " | ".join(groups) + " |")
    print("|---|---|---|" + "---|" * len(groups))
    for (run, step, seed), d in sorted(meta.items()):
        if d["adam_state"]:
            print(f"| {run} | {step} | {seed} | " + " | ".join(
                f"{d['adam_state'].get(g, {}).get('share_below_eps', float('nan')):.2f}" for g in groups) + " |")


def pairs():
    fs = sorted(glob.glob(f"{S}/pair_*.json"))
    if not fs:
        return
    print("\n## Checkpoint drift (probe.py pair): decisions from the old checkpoint's own play on KLAN deals\n")
    print("| file | old -> new | decisions | KL all | KL hand | share hand | KL shop | share shop | KL pack | KL blind | "
          "hand: coarse (play/discard/other) | hand: within kinds | hand: swap head | hand: swap action_net | "
          "hand: swap menu |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for f in fs:
        d = json.load(open(f))
        for z, p in d["pairs"].items():
            s = p["summary"]
            ph = s["phases"]
            h = ph.get("hand", {})
            g = lambda n, k="mean_kl": ph.get(n, {}).get(k, float("nan"))  # noqa: E731
            name = d["old"].rsplit("/", 1)[1].split("_")[1] + " -> " + z.rsplit("/", 1)[1].split("_")[1]
            print(f"| {f.rsplit('/',1)[1]} | {name} | {s['n']} | {s['mean_kl']:.4f} | {g('hand'):.4f} | "
                  f"{g('hand','share_kl'):.2f} | {g('shop'):.4f} | {g('shop','share_kl'):.2f} | {g('pack'):.4f} | "
                  f"{g('blind_select'):.4f} | {h.get('kl_coarse_play_discard_other', float('nan')):.4f} | "
                  f"{h.get('kl_within_kinds', float('nan')):.4f} | {h.get('kl_swap_head', float('nan')):.4f} | "
                  f"{h.get('kl_swap_an', float('nan')):.4f} | {h.get('kl_swap_bias', float('nan')):.4f} |")
    print("\n### The old checkpoint's own logits: entropy by phase, and term sizes on legal hand slots\n")
    print("Spread = standard deviation across the legal play and discard slots of one hand-play decision, averaged "
          "over decisions. For v3.1 the action_net column is shown for reference only: v3.1's play and discard "
          "logits do not include it.\n")
    print("| file | model | ent hand | ent shop | ent pack | ent blind | spread menu bias | spread action_net | "
          "spread head | spread final logit | p(play) | p(discard) | head out-weight norm | menu weights |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for f in fs:
        d = json.load(open(f))
        ph = d["self"]["phases"]
        h = ph.get("hand", {})
        par = d["old_params"]
        hn = par.get("hand_out_w_norm", par.get("slot_out_w_norm"))
        print(f"| {f.rsplit('/',1)[1]} | {d['old'].rsplit('/',1)[1].split('_')[1]} | {h.get('ent_old', 0):.2f} | "
              f"{ph.get('shop', {}).get('ent_old', float('nan')):.2f} | {ph.get('pack', {}).get('ent_old', float('nan')):.2f} | "
              f"{ph.get('blind_select', {}).get('ent_old', float('nan')):.2f} | {h.get('sd_bias_hand_slots', 0):.3f} | "
              f"{h.get('sd_an_hand_slots', 0):.3f} | {h.get('sd_head_hand_slots', 0):.3f} | "
              f"{h.get('sd_logit_hand_slots', 0):.3f} | {h.get('p_play', 0):.2f} | {h.get('p_discard', 0):.2f} | "
              f"{hn:.3f} | {par['menu_weights']} |")


updates()
pairs()
