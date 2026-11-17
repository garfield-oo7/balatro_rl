"""shop18 probe (notes/decisions/rust_port/shop18_plan.md section 3 step 1; Round 19 Q2): can the network learn teacher
v2's exact discard slot from its own inputs? Imitation only, no games, no PPO.

For K = 1-3: a fresh copy of shop13c_sK's final (sha256 checked against the shop13 pins) is trained with the teacher
loss alone, once with v1 (shop12's) and once with v2 (lh_teacher.teacher_nll_v2), through lh_teacher.batch_nll (the
loss the lanes run): the policy's own optimizer as saved in the zip (Adam state included) at lr 1e-4, PPO's
max_grad_norm clip, `--steps` steps of `--batch` labels from shop12's training split of copy K's labels
(~/jru/shop12_run/runs/shop12_labels/sK; batches from np.random.default_rng([1812, K, step]), the same for v1 and v2).
Held-out agreement (deal % 10 == 9) every `--every` steps: the v1 fields and the v2 components (lh_teacher.agreement).

The labels were recorded by shop10v_sK playing arm LH2AO (shop12's labels): shop10v-copy states read by shop13c models.
The probe models are never saved.

Readout (`summary`): per copy and target, held-out exact-slot agreement on the same v2-exact-eligible discard subset at
the start and the end (numerator / denominator), play-or-discard on LH-play labels and exact slot on scored plays before
and after; the label-flag cross-check against the facts (LH discard slot ratio nonzero, tied discards, unscored plays);
the stop rule (v2 exact-discard gain below +0.05 in any copy -> stop) and G = min(0.05, 0.5 x the smallest gain),
printed, not acted on.

    python scripts/shop18_probe.py --labels ~/jru/shop12_run/runs/shop12_labels --out notes/decisions/rust_port/shop18/build/probe
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import lh_teacher as lt  # noqa: E402
import shop18_facts as sf  # noqa: E402

PROBE_TAG = 1812
LR = 1e-4
STEPS, BATCH, EVERY = 391, 256, 50
STOP_GAIN = 0.05
NOTE = ("labels: shop12's LH2AO labels, recorded by shop10v_sK (shop10v-copy states), read by shop13c_sK models; "
        "training split only for the steps, held-out split (deal % 10 == 9) for every readout")


def model_rel(k: int) -> str:
    return f"{sf.RUNS}/shop13c_s{k}/final.zip"


def check_pin(k: int) -> str:
    rel = model_rel(k)
    h = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
    want = sf.pins().get(rel)
    if h != want:
        raise SystemExit(f"{rel}: sha256 {h[:8]} != pin {str(want)[:8]}")
    return h


def check_split(data: dict, where: str) -> None:
    sf.check_deals(data["deal"], where)


def label_checks(data: dict) -> dict:
    """The label flags against the facts (facts.md: LH's discard slot ratio nonzero ~92%; 16-19% tied; ~23% of LH's
    plays unscored): counts of LH discard labels excluded by a tie and by a zero ratio."""
    rows = np.arange(data["n"])
    lab, types = data["label"], data["types"]
    want = types[rows, lab]
    play, disc = want == lt.PLAY, want == lt.DISCARD
    ratio = data["obs"]["menu_discard_ratio"][rows, lab]
    menu = data["obs"]["menu"][rows, lab]
    nd, npl = int(disc.sum()), int(play.sum())
    r0, tie = disc & ~(ratio > 0), disc & data["tied"]
    return {"n": int(data["n"]), "n_lh_play": npl, "n_lh_discard": nd,
            "play_scored": int((play & (menu > 0)).sum()), "play_unscored": int((play & ~(menu > 0)).sum()),
            "discard_ratio_zero_excluded": int(r0.sum()), "discard_tie_excluded": int(tie.sum()),
            "discard_tie_and_ratio_zero": int((r0 & tie).sum()),
            "discard_exact_eligible": int((disc & data["exact"]).sum()),
            "share_discard_ratio_nonzero": round(1 - r0.sum() / max(nd, 1), 4),
            "share_discard_tied": round(tie.sum() / max(nd, 1), 4),
            "share_discard_eligible": round((disc & data["exact"]).sum() / max(nd, 1), 4),
            "share_play_unscored": round((play & ~(menu > 0)).sum() / max(npl, 1), 4)}


def subset_hits(policy, held: dict) -> dict:
    """Greedy hits on the fixed held-out subsets (the same labels at every readout): exact slot on v2-eligible discards,
    play-or-discard on LH plays, exact slot on scored plays; numerator and denominator each."""
    g = lt.greedy_actions(policy, held)
    rows = np.arange(held["n"])
    want, got = held["types"][rows, held["label"]], held["types"][rows, g]
    exact = g == held["label"]
    play, disc = want == lt.PLAY, want == lt.DISCARD
    out = {}
    for name, hit, sel in (("discard_exact_eligible", exact, disc & held["exact"]), ("kind_on_lh_play", got == want, play),
                           ("play_exact_scored", exact, play & held["exact"]), ("kind_on_lh_discard", got == want, disc),
                           ("discard_exact_all", exact, disc)):
        out[name] = [int(hit[sel].sum()), int(sel.sum())]
    return out


def train_probe(k: int, target: str, train: dict, held: dict, steps: int, batch: int, every: int, threads: int) -> dict:
    import torch as th
    from sb3_contrib import MaskablePPO
    th.set_num_threads(threads)
    model = MaskablePPO.load(str(ROOT / model_rel(k)), device="cpu")          # a fresh copy per target; never saved
    pol = model.policy
    opt = pol.optimizer
    adam_state = sum(1 for s in opt.state.values() if s)
    for grp in opt.param_groups:
        grp["lr"] = LR
    frozen = [n for n, q in pol.named_parameters() if not q.requires_grad]
    reads, ces = [], []

    def read(step: int) -> None:
        pol.set_training_mode(False)
        reads.append({"step": step, "agreement": lt.agreement(pol, held), "subsets": subset_hits(pol, held),
                      "ce_last": ces[-1] if ces else None})
        print(f"[probe] s{k} {target} step {step}: {json.dumps(reads[-1]['subsets'])}", flush=True)

    read(0)
    for step in range(steps):
        rng = np.random.default_rng([PROBE_TAG, k, step])
        idx = rng.choice(train["n"], size=batch, replace=False)
        pol.set_training_mode(True)
        obs, mask = lt._tensors(model.device, train, idx)  # noqa: SLF001
        dist = pol.get_distribution(obs, action_masks=mask)
        ce = lt.batch_nll(target, dist.distribution.logits, train, idx, model.device).mean()
        opt.zero_grad()
        ce.backward()
        th.nn.utils.clip_grad_norm_(pol.parameters(), model.max_grad_norm)
        opt.step()
        ces.append(round(float(ce), 5))
        if (step + 1) % every == 0 or step + 1 == steps:
            read(step + 1)
    return {"target": target, "lr": [g["lr"] for g in opt.param_groups], "max_grad_norm": model.max_grad_norm,
            "optimizer": type(opt).__name__, "adam_state_tensors_loaded": adam_state, "frozen_params": frozen,
            "ce_first": ces[0], "ce_last": ces[-1], "reads": reads}


def rate(nd):
    return nd[0] / nd[1] if nd[1] else float("nan")


def summarize(res: dict) -> dict:
    out = {"copies": {}}
    gains = {}
    for k, r in res["copies"].items():
        row = {}
        for tgt in ("v1", "v2"):
            a, b = r[tgt]["reads"][0]["subsets"], r[tgt]["reads"][-1]["subsets"]
            row[tgt] = {name: {"before": a[name], "after": b[name], "gain": round(rate(b[name]) - rate(a[name]), 4)} for name in a}
        if r["v1"]["reads"][0]["subsets"] != r["v2"]["reads"][0]["subsets"]:
            raise SystemExit(f"copy {k}: the step-0 readouts of v1 and v2 differ (both are the same loaded model)")
        if row["v2"]["discard_exact_eligible"]["before"][1] == 0:
            raise SystemExit(f"copy {k}: empty v2-exact-eligible discard subset")
        gains[k] = row["v2"]["discard_exact_eligible"]["gain"]
        out["copies"][k] = row
    gmin = min(gains.values())
    out["v2_exact_discard_gain"] = gains
    out["stop_rule"] = {"threshold": STOP_GAIN, "min_gain": gmin, "any_copy_below": bool(gmin < STOP_GAIN),
                        "reading": "STOP before labels (Round 20)" if gmin < STOP_GAIN else "PASS: labels may follow"}
    out["G"] = round(min(STOP_GAIN, 0.5 * gmin), 4)
    return out


def fmt(nd) -> str:
    return f"{rate(nd):.3f} ({nd[0]}/{nd[1]})"


def text(res: dict, s: dict) -> str:
    L = [f"shop18 probe ({res['git']}, {res['seconds_total']:.0f} s); {NOTE}.",
         f"Steps {res['steps']} x batch {res['batch']}, lr {LR}, PPO max_grad_norm, the zip's optimizer; batches "
         f"default_rng([{PROBE_TAG}, K, step]). Held-out greedy agreement, start -> end (numerator/denominator).", ""]
    names = (("discard_exact_eligible", "exact discard slot, v2-eligible discards"),
             ("kind_on_lh_play", "play-or-discard on LH-play labels"),
             ("play_exact_scored", "exact play slot, scored plays"),
             ("kind_on_lh_discard", "play-or-discard on LH-discard labels"),
             ("discard_exact_all", "exact discard slot, all LH discards"))
    for k, row in s["copies"].items():
        r = res["copies"][k]
        L.append(f"Copy {k} (shop13c_s{k} {r['model_sha256'][:8]}; train {r['n_train']} labels, held out {r['n_heldout']})")
        for name, desc in names:
            L.append(f"  {desc:42s}  v1 {fmt(row['v1'][name]['before'])} -> {fmt(row['v1'][name]['after'])} "
                     f"[{row['v1'][name]['gain']:+.3f}]   v2 -> {fmt(row['v2'][name]['after'])} [{row['v2'][name]['gain']:+.3f}]")
        c = r["label_checks_heldout"]
        L.append(f"  held-out LH discards {c['n_lh_discard']}: ratio-zero excluded {c['discard_ratio_zero_excluded']}, tie "
                 f"excluded {c['discard_tie_excluded']} (both {c['discard_tie_and_ratio_zero']}), eligible "
                 f"{c['discard_exact_eligible']}; LH plays {c['n_lh_play']}, unscored {c['play_unscored']}")
        c = r["label_checks_train"]
        L.append(f"  training-split shares: LH discard ratio nonzero {c['share_discard_ratio_nonzero']}, tied "
                 f"{c['share_discard_tied']}, eligible {c['share_discard_eligible']}; LH plays unscored {c['share_play_unscored']}")
        L.append(f"  ce v1 {r['v1']['ce_first']} -> {r['v1']['ce_last']}; v2 {r['v2']['ce_first']} -> {r['v2']['ce_last']}; "
                 f"Adam state tensors loaded {r['v2']['adam_state_tensors_loaded']}; frozen params {len(r['v2']['frozen_params'])}; "
                 f"{r['seconds']:.0f} s")
        L.append("")
    L.append("Trajectory, v2 exact discard slot on v2-eligible held-out discards (step: rate):")
    for k, r in res["copies"].items():
        L.append(f"  s{k} v2: " + ", ".join(f"{x['step']}: {rate(x['subsets']['discard_exact_eligible']):.3f}" for x in r["v2"]["reads"]))
        L.append(f"  s{k} v1: " + ", ".join(f"{x['step']}: {rate(x['subsets']['discard_exact_eligible']):.3f}" for x in r["v1"]["reads"]))
    L.append("")
    st = s["stop_rule"]
    L.append(f"Stop rule (plan section 3.1): v2 exact-discard gain per copy {s['v2_exact_discard_gain']}; min {st['min_gain']:+.4f} "
             f"vs +{st['threshold']}: {st['reading']}. G = min(0.05, 0.5 x min gain) = {s['G']}. Printed, not acted on.")
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--labels", required=True, help="shop12's label root (folders s1 s2 s3)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--copies", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--steps", type=int, default=STEPS)
    ap.add_argument("--batch", type=int, default=BATCH)
    ap.add_argument("--every", type=int, default=EVERY)
    ap.add_argument("--threads", type=int, default=4)
    a = ap.parse_args()
    t0 = time.time()
    git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "scripts", "tests"], cwd=ROOT, capture_output=True, text=True).stdout
    if dirty.strip():
        raise SystemExit(f"the clone's scripts/tests are not clean:\n{dirty}")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    res = {"note": NOTE, "git": git, "steps": a.steps, "batch": a.batch, "every": a.every, "lr": LR, "copies": {}}
    for k in a.copies:
        tk = time.time()
        sha = check_pin(k)
        d = str(Path(a.labels).expanduser() / f"s{k}")
        rec = json.loads((Path(d) / "recording.json").read_text())
        train, held = lt.load_labels([d], heldout=False), lt.load_labels([d], heldout=True)
        check_split(train, d)
        check_split(held, d)
        if set(train["deal"]) & set(held["deal"]) or any(lt.is_heldout(x) for x in train["deal"]):
            raise SystemExit(f"{d}: training and held-out deals overlap")
        r = {"model": model_rel(k), "model_sha256": sha, "labels": d, "labels_agent": rec.get("agent"), "labels_arm": rec.get("arm"),
             "labels_digest": lt.labels_digest([d]), "n_train": train["n"], "n_heldout": held["n"],
             "label_checks_train": label_checks(train), "label_checks_heldout": label_checks(held)}
        for tgt in ("v1", "v2"):
            r[tgt] = train_probe(k, tgt, train, held, a.steps, a.batch, a.every, a.threads)
        r["seconds"] = round(time.time() - tk, 1)
        res["copies"][k] = r
        print(f"[probe] copy {k} done in {r['seconds']} s", flush=True)
    res["seconds_total"] = round(time.time() - t0, 1)
    s = summarize(res)
    res["summary"] = s
    (out / "probe.json").write_text(json.dumps(res, indent=1))
    (out / "probe.txt").write_text(text(res, s))
    print(text(res, s))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
