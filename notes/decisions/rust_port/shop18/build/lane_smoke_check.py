"""shop18 lane smoke check (plan section 3 step 3; the shop12 smoke check's pattern). Run on the Mac in the lane-smoke
clone after lane_smoke.sh:

    python notes/decisions/rust_port/shop18/build/lane_smoke_check.py RUNS_DIR START TOTAL SHOP13C_MANIFEST PIN_SHA256

Checks, on shop18t_s1 (killed after its first milestone and recovered), shop18c_s1 and shop18d_s1 (plain):
1. no zip of any run carries the hook; each final loads as a plain MaskablePPO;
2. teacher.jsonl (shop18t): one imitation step per record; every PPO update START + 2,560 .. final has a record; none more
   than twice; kl_rollout logged (finite) on every record; the held-out readouts carry the v2 components (`v2`);
3. the shop18t manifest: two teacher entries (launch, recovery) equal on digest, coef, steps, batch and target, target
   v2, n_train >= 256; one recovery;
4. the controls have no teacher.jsonl and no teacher entry;
5. recipe: shop18c's manifest args equal shop13c_s1's except run_name, init_from and timesteps; shop18d's also differ in
   seed only (11); every init_from sha256 is the shop13c_s1 pin; module sha256 and obs version as shop13c's.
Prints a JSON report; exits 1 on any failure."""
from __future__ import annotations

import json
import math
import sys
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[5] / "scripts"))
ROLLOUT = 2560
RECIPE_FREE = {"run_name", "init_from", "timesteps"}


def args_diff(a: dict, b: dict) -> dict:
    return {k: (a.get(k), b.get(k)) for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)}


def main() -> int:
    runs, start, total = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    ref = json.loads(Path(sys.argv[4]).read_text())
    pin = sys.argv[5]
    from sb3_contrib import MaskablePPO
    t, c, d = runs / "shop18t_s1", runs / "shop18c_s1", runs / "shop18d_s1"
    fails, rep = [], {}
    for r in (t, c, d):
        zips = sorted((r / "ckpt").glob("*.zip")) + [r / "final.zip"]
        for z in zips:
            data = json.loads(zipfile.ZipFile(z).read("data"))
            bad = [k for k in data if k in ("train", "_teacher") or "teacher" in k.lower()]
            if bad:
                fails.append(f"{z}: data carries {bad}")
        m = MaskablePPO.load(str(r / "final.zip"), device="cpu")
        if type(m) is not MaskablePPO or type(m).train is not MaskablePPO.train or "train" in vars(m):
            fails.append(f"{r}/final.zip loads as {type(m).__name__} with a replaced train")
        man = json.loads((r / "manifest.json").read_text())
        rep[r.name] = {"zips": len(zips), "final_num_timesteps": int(m.num_timesteps), "seed": man["args"]["seed"],
                       "init_from": man["init_from"], "module_sha256": man["engine"]["module_sha256"],
                       "obs_version": man["args"].get("obs_version"), "git_commit": man["git_commit"],
                       "scripts_dirty": man["scripts_dirty"], "teacher_target_arg": man["args"].get("teacher_target")}
        if man["init_from"]["sha256"] != pin:
            fails.append(f"{r.name}: init_from sha256 {man['init_from']['sha256'][:8]} is not the shop13c_s1 pin")
        if man["engine"]["module_sha256"] != ref["engine"]["module_sha256"]:
            fails.append(f"{r.name}: module sha256 differs from shop13c's")
    # 5. the recipe
    mc, md = (json.loads((r / "manifest.json").read_text())["args"] for r in (c, d))
    dc = {k: v for k, v in args_diff(ref["args"], mc).items() if k not in RECIPE_FREE}
    dd = {k: v for k, v in args_diff(ref["args"], md).items() if k not in RECIPE_FREE}
    rep["recipe_diff_shop18c_vs_shop13c"] = dc
    rep["recipe_diff_shop18d_vs_shop13c"] = dd
    if dc:
        fails.append(f"shop18c's args differ from shop13c's beyond {sorted(RECIPE_FREE)}: {dc}")
    if dd != {"seed": (1, 11)}:
        fails.append(f"shop18d's args differ from shop13c's other than seed 1 -> 11: {dd}")
    mt = json.loads((t / "manifest.json").read_text())
    dt = {k: v for k, v in args_diff(ref["args"], mt["args"]).items() if k not in RECIPE_FREE}
    rep["recipe_diff_shop18t_vs_shop13c"] = {k: str(v) for k, v in dt.items()}
    if set(dt) - {"teacher_labels", "teacher_coef", "teacher_steps", "teacher_batch", "teacher_target"}:
        fails.append(f"shop18t's args differ from shop13c's beyond the teacher flags: {sorted(dt)}")
    # 2. teacher.jsonl
    recs = [json.loads(x) for x in open(t / "teacher.jsonl")]
    steps = Counter(r["steps"] for r in recs)
    if set(steps) != {1}:
        fails.append(f"teacher.jsonl: imitation steps per record {dict(steps)} (want only 1)")
    seen = Counter(r["num_timesteps"] for r in recs)
    ck = int(mt["recoveries"][0]["checkpoint"]["num_timesteps"]) if mt.get("recoveries") else total
    final = int(json.loads(zipfile.ZipFile(t / "final.zip").read("data"))["num_timesteps"])
    want = list(range(start + ROLLOUT, ck + 1, ROLLOUT)) + list(range(ck + ROLLOUT, final + 1, ROLLOUT))
    if final != ck + ROLLOUT * -(-(total - ck) // ROLLOUT):
        fails.append(f"final counter {final} is not the recovered final of C={ck}")
    rep["killed_segment_updates"] = sorted(set(seen) - set(want))
    missing = [u for u in want if u not in seen]
    if missing:
        fails.append(f"teacher.jsonl: {len(missing)} PPO updates without a record, first {missing[:3]}")
    if max(seen.values()) > 2:
        fails.append(f"teacher.jsonl: an update recorded {max(seen.values())} times")
    kl = [r.get("kl_rollout") for r in recs]
    if any(k is None or not math.isfinite(k) for k in kl):
        fails.append("teacher.jsonl: kl_rollout missing or not finite")
    held = [r["heldout"] for r in recs if "heldout" in r]
    if not held or any("v2" not in h for h in held):
        fails.append(f"teacher.jsonl: held-out readouts {len(held)}, v2 components in {sum('v2' in h for h in held)}")
    # 3. manifest teacher entries
    tl = mt.get("teacher") or []
    keys = ("digest", "coef", "steps", "batch", "target")
    if len(tl) != 2 or any(tl[0].get(k) != tl[1].get(k) for k in keys):
        fails.append(f"manifest teacher entries {len(tl)} (want 2, equal on {keys})")
    if not tl or tl[0].get("target") != "v2":
        fails.append(f"manifest teacher target {tl[0].get('target') if tl else None} (want v2)")
    if not tl or tl[0]["n_train"] < 256:
        fails.append(f"teacher training labels {tl[0]['n_train'] if tl else None} < 256")
    if len(mt.get("recoveries") or []) != 1:
        fails.append(f"manifest recoveries {len(mt.get('recoveries') or [])} (want 1)")
    # 4. controls clean
    for r in (c, d):
        if (r / "teacher.jsonl").exists() or json.loads((r / "manifest.json").read_text()).get("teacher"):
            fails.append(f"{r.name} has a teacher")
    rep.update(records=len(recs), updates_twice=sum(v == 2 for v in seen.values()), kl_median=float(np.median(kl)),
               kl_p90=float(np.percentile(kl, 90)), ce_first=recs[0]["ce"], ce_last=recs[-1]["ce"],
               acc_batch_first=recs[0]["acc_batch"], acc_batch_last=recs[-1]["acc_batch"],
               heldout_first=held[0] if held else None, heldout_last=held[-1] if held else None,
               teacher=[{k: v for k, v in e.items() if k != "dirs"} for e in tl], fails=fails,
               verdict="PASS" if not fails else "FAIL")
    print(json.dumps(rep, indent=1, default=str))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
