"""shop18 facts, discard ranking check (built-in advisor, 15 Nov 2026): does the network's discard-ratio input
(`obs_menu_discard_ratio`, the discard menu's mean best score / chips needed) single out LH v2's exact discard slot?

On every LH discard label (forced or searched, LH's slot is a Discard), per label folder:
- legal discard slots (mask & type Discard), how many carry a nonzero ratio (and a nonzero share `obs_menu_discard`);
- LH's slot rank by ratio among legal discard slots: top-1 (no slot strictly higher), unique top-1, top-3;
- each model's greedy choice: exact slot = LH's; chose a discard; its discard is the top-ratio slot.
Training-only deals (shop12 labels 31K000-31K599, shop18 shadow 931000-931049); refused: panel and 920000-920999.

    python scripts/shop18_ratio_check.py --dirs L/s1 --models runs/.../shop12c_s1/final.zip ... [--out-json f]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shop18_facts as sf  # noqa: E402

DISCARD = 1


def rank_stats(data: dict) -> tuple[np.ndarray, dict]:
    lab = data["label"]
    rows = np.arange(data["n"])
    types = data["types"]
    is_d = types[rows, lab] == DISCARD
    ratio = data["obs"]["menu_discard_ratio"]
    share = data["obs"]["menu_discard"]
    legal_d = data["mask"] & (types == DISCARD)
    idx = np.where(is_d)[0]
    out = {"n_lh_discard": int(len(idx))}
    top1 = uniq = top3 = 0
    nz_r, nz_s, nlegal, lh_nz = [], [], [], 0
    for i in idx:
        L = legal_d[i]
        r = np.where(L, ratio[i], -1.0)
        v = r[lab[i]]
        higher = int((r > v).sum())
        ties = int((r == v).sum()) - 1
        top1 += higher == 0
        uniq += higher == 0 and ties == 0 and v > 0
        top3 += higher < 3
        nz_r.append(int(((ratio[i] > 0) & L).sum()))
        nz_s.append(int(((share[i] > 0) & L).sum()))
        nlegal.append(int(L.sum()))
        lh_nz += v > 0
    n = max(len(idx), 1)
    out.update(lh_slot_ratio_nonzero=round(lh_nz / n, 3), lh_top1_by_ratio=round(top1 / n, 3),
               lh_unique_top1=round(uniq / n, 3), lh_top3=round(top3 / n, 3),
               mean_legal_discards=round(float(np.mean(nlegal)), 1) if nlegal else None,
               mean_ratio_nonzero=round(float(np.mean(nz_r)), 2) if nz_r else None,
               mean_share_nonzero=round(float(np.mean(nz_s)), 2) if nz_s else None)
    return idx, out


def model_stats(pred: np.ndarray, data: dict, idx: np.ndarray) -> dict:
    lab = data["label"]
    types = data["types"]
    ratio = data["obs"]["menu_discard_ratio"]
    legal_d = data["mask"] & (types == DISCARD)
    p = pred[idx]
    exact = float(np.mean(p == lab[idx])) if len(idx) else float("nan")
    chose_d = types[idx, p] == DISCARD
    top = []
    for j, i in enumerate(idx):
        if chose_d[j]:
            r = np.where(legal_d[i], ratio[i], -1.0)
            top.append(r[p[j]] >= r.max())
    return {"exact_slot": round(exact, 3), "chose_discard": round(float(np.mean(chose_d)), 3) if len(idx) else None,
            "own_discard_is_top_ratio": round(float(np.mean(top)), 3) if top else None}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dirs", nargs="+", required=True)
    ap.add_argument("--models", nargs="*", default=[], help="one list per folder: give --pairs instead")
    ap.add_argument("--pairs", nargs="*", default=[], help="folder=model1,model2 ...")
    ap.add_argument("--heldout-only", action="store_true")
    ap.add_argument("--out-json")
    a = ap.parse_args()
    pairs = dict(x.split("=", 1) for x in a.pairs)
    res = {}
    for d in a.dirs:
        data = sf.load_folder(d, obs_keys=None)
        if a.heldout_only:
            keep = np.where(data["heldout"])[0]
            data = {**data, "obs": {k: v[keep] for k, v in data["obs"].items()},
                    **{k: data[k][keep] for k in ("mask", "types", "label", "a_net")}, "n": len(keep)}
        idx, st = rank_stats(data)
        net = {"recorded_network": model_stats(data["a_net"], data, idx)}
        for m in (pairs.get(d, "").split(",") if pairs.get(d) else []):
            net[Path(m).parent.name] = model_stats(sf.predict(m, data), data, idx)
        res[d] = {**st, "models": net}
        print(d, json.dumps(res[d]))
    if a.out_json:
        Path(a.out_json).write_text(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
