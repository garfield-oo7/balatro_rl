"""shop12 smoke check (Sol plan r1 finding 1 and 3; plan section 5.3). Run on the Mac in the smoke clone after smoke2.sh:

    python notes/decisions/rust_port/shop12/build/smoke_check.py RUNS_DIR START TOTAL

Checks, on shop12t_s1 (killed after its first milestone and recovered) and shop12c_s1 (plain):
1. no zip (checkpoints, final) of either run carries the hook: the zip's "data" has no `train` / `_teacher` entry and
   loads as a plain MaskablePPO whose `train` is MaskablePPO.train;
2. teacher.jsonl: every record did exactly one imitation step; every PPO update from START + 2,560 to TOTAL has a
   record; an update appears at most twice (once before the kill, once replayed after the recovery), never nested;
3. the manifest records two teacher entries (launch, recovery) with the same digest and settings, and one recovery;
4. the control has no teacher.jsonl and no teacher entry;
5. the KL calibration (plan section 3): median kl_rollout over the records; > 0.005 -> TEACH_COEF 0.5 for production.
Prints a JSON report; exits 1 on any failure."""
from __future__ import annotations

import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[5] / "scripts"))   # the policy classes (shop_head, ...)
ROLLOUT = 2560


def main() -> int:
    runs, start, total = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    from sb3_contrib import MaskablePPO
    t, c = runs / "shop12t_s1", runs / "shop12c_s1"
    fails, rep = [], {}
    for d in (t, c):
        zips = sorted((d / "ckpt").glob("*.zip")) + [d / "final.zip"]
        for z in zips:
            data = json.loads(zipfile.ZipFile(z).read("data"))
            bad = [k for k in data if k in ("train", "_teacher") or "teacher" in k.lower()]
            if bad:
                fails.append(f"{z}: data carries {bad}")
        m = MaskablePPO.load(str(d / "final.zip"), device="cpu")
        if type(m) is not MaskablePPO or type(m).train is not MaskablePPO.train or "train" in vars(m):
            fails.append(f"{d}/final.zip loads as {type(m).__name__} with a replaced train")
        rep[d.name] = {"zips": len(zips)}
    recs = [json.loads(x) for x in open(t / "teacher.jsonl")]
    steps = Counter(r["steps"] for r in recs)
    if set(steps) != {1}:
        fails.append(f"teacher.jsonl: imitation steps per record {dict(steps)} (want only 1)")
    seen = Counter(r["num_timesteps"] for r in recs)
    man = json.loads((t / "manifest.json").read_text())
    # updates on the START grid up to the recovery checkpoint C, then on the C grid (C = START + 50,000 is off the
    # 2,560 grid) up to the recovered final C + 2,560 x ceil((TOTAL - C) / 2,560) (shop10 plan section 3)
    ck = int(man["recoveries"][0]["checkpoint"]["num_timesteps"]) if man.get("recoveries") else total
    final = int(json.loads(zipfile.ZipFile(t / "final.zip").read("data"))["num_timesteps"])
    want = list(range(start + ROLLOUT, ck + 1, ROLLOUT)) + list(range(ck + ROLLOUT, final + 1, ROLLOUT))
    if final != ck + ROLLOUT * -(-(total - ck) // ROLLOUT):
        fails.append(f"final counter {final} is not the recovered final of C={ck}")
    extra = sorted(set(seen) - set(want))
    rep["killed_segment_updates"] = extra            # after C on the START grid: trained, then discarded by the kill
    missing = [u for u in want if u not in seen]
    if missing:
        fails.append(f"teacher.jsonl: {len(missing)} PPO updates without a record, first {missing[:3]}")
    if max(seen.values()) > 2:
        fails.append(f"teacher.jsonl: an update recorded {max(seen.values())} times")
    tl = man.get("teacher") or []
    keys = ("digest", "coef", "steps", "batch")
    if len(tl) != 2 or any(tl[0][k] != tl[1][k] for k in keys):
        fails.append(f"manifest teacher entries {len(tl)} (want 2, equal on {keys})")
    if len(man.get("recoveries") or []) != 1:
        fails.append(f"manifest recoveries {len(man.get('recoveries') or [])} (want 1)")
    if (c / "teacher.jsonl").exists() or json.loads((c / "manifest.json").read_text()).get("teacher"):
        fails.append("the control has a teacher")
    kl = [r["kl_rollout"] for r in recs]
    med = float(np.median(kl))
    held = [r["heldout"] for r in recs if "heldout" in r]
    rep.update(records=len(recs), updates_twice=sum(v == 2 for v in seen.values()), kl_median=med,
               kl_p90=float(np.percentile(kl, 90)), ce_first=recs[0]["ce"], ce_last=recs[-1]["ce"],
               heldout_first=held[0] if held else None, heldout_last=held[-1] if held else None,
               calibration="TEACH_COEF 0.5" if med > 0.005 else "TEACH_COEF 1.0 (unchanged)",
               teacher=tl[:1], fails=fails, verdict="PASS" if not fails else "FAIL")
    print(json.dumps(rep, indent=1, default=str))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
