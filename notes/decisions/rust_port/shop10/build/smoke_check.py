"""shop10 lane smoke checks for one copy (plan section 4.2; run by smoke_lanes.sh check K from the smoke clone's root).

    python notes/decisions/rust_port/shop10/build/smoke_check.py K [--smoke-steps 102400] [--rollout 2560]

Prints one line per check (PASS or FAIL with its evidence) and exits 0 only if every check passes:
- the manifest: obs_version v2 (args and engine), v2 digest 7d6e2895..., module a6471310..., native tree b41afca8,
  native not dirty, init_from = the shop04c_sK final's frozen sha256, effective lr 1e-4 and entropy 0.01, the recipe
  (5 envs, 2 torch threads, 4 native threads), --timesteps = T_smoke = START + smoke steps, milestone_anchor = START;
- every checkpoint sidecar's anchor is START and its milestone is START + k x 50,000;
- every zip (checkpoints and final) has loaded n_steps x n_envs = the rollout B (2,560);
- the final counter: START rounded up to the rollout (T_smoke when 102,400 = 40 x 2,560) without a recovery; with the
  recovery, C + B x ceil((T_smoke - C) / B) for the reconciled checkpoint counter C, and equal to the value written
  before the recovery (logs/shop10/smoke_expected_sK.txt);
- recoveries: as many manifest.recoveries entries as attempt files (0 or 1), the entry with obs_version v2, the same
  recipe and module, and the reconciled checkpoint;
- the gate pass records (untrunk, health, stop at each milestone gate; untrunk on the final), the final S1-S3 readout
  record stop_sK_final.readout (review-diff r1 Spec 4; its value is not judged here) and lane_done.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import zipfile
from pathlib import Path

RUNS = Path("runs/jackdaw_0.2.3+scoreapi.597d581")
STARTS = Path("notes/decisions/rust_port/shop05/start_models.sha256")
MODULE = "a64713100c134368ddf360bf8a3bb3ddb236151253da72703b782fe4e5b26061"
NATIVE_TREE = "b41afca8c4e682ee1e5788da1b560d391d0160ac"
DIGEST = "7d6e289596972040c4f5ca082a0321488bdee785b700c3f759ca685051e50357"
GATE_EVERY = 50_000
MILESTONE = 50_000


def zip_data(path: Path) -> dict:
    with zipfile.ZipFile(path) as z:
        return json.loads(z.read("data"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("k", type=int, choices=(1, 2, 3))
    ap.add_argument("--smoke-steps", type=int, default=102_400)
    ap.add_argument("--rollout", type=int, default=2_560)
    a = ap.parse_args()
    k, B = a.k, a.rollout
    name = f"shop10v_s{k}"
    d = RUNS / name
    fails: list[str] = []

    def ok(label: str, cond: bool, evidence) -> None:
        print(f"{'PASS' if cond else 'FAIL'} {name} {label}: {evidence}")
        if not cond:
            fails.append(label)

    base = RUNS / f"shop04c_s{k}" / "final.zip"
    start = int(zip_data(base)["num_timesteps"])
    T = start + a.smoke_steps
    want_init = next(line.split()[0] for line in STARTS.read_text().splitlines() if line.split()[1] == str(base))
    m = json.loads((d / "manifest.json").read_text())
    args, eng = m.get("args", {}), m.get("engine", {})
    ok("obs_version v2", args.get("obs_version") == "v2" and eng.get("obs_version") == "v2",
       {"args": args.get("obs_version"), "engine": eng.get("obs_version")})
    ok("v2 digest", eng.get("v2_digest") == DIGEST, eng.get("v2_digest"))
    ok("module", eng.get("module_sha256") == MODULE, eng.get("module_sha256"))
    ok("native tree", eng.get("native_tree") == NATIVE_TREE and eng.get("native_dirty") is False,
       {"native_tree": eng.get("native_tree"), "native_dirty": eng.get("native_dirty"), "repo_commit": eng.get("repo_commit")})
    ok("init_from", m.get("init_from", {}).get("sha256") == want_init, m.get("init_from"))
    eff = m.get("effective", {})
    ok("effective lr and entropy", math.isclose(eff.get("learning_rate", 0), 1e-4) and math.isclose(eff.get("ent_coef", 0), 0.01),
       {"lr": eff.get("learning_rate"), "ent": eff.get("ent_coef")})
    recipe = {key: args.get(key) for key in ("n_envs", "torch_threads", "native_threads", "timesteps", "seed", "n_steps",
                                             "shop_actions", "discard_menu", "actions", "seed_in_prefix", "native",
                                             "resume_lr", "resume_ent_coef", "shop_swaps")}
    want_recipe = {"n_envs": 5, "torch_threads": 2, "native_threads": 4, "timesteps": T, "seed": k, "n_steps": 512,
                   "shop_actions": True, "discard_menu": True, "actions": 640, "seed_in_prefix": True, "native": True,
                   "resume_lr": 1e-4, "resume_ent_coef": 0.01, "shop_swaps": False}
    ok("recipe", recipe == want_recipe, recipe)
    ok("milestone_anchor", m.get("milestone_anchor") == start, {"anchor": m.get("milestone_anchor"), "START": start})

    sidecars = sorted((d / "ckpt").glob("ppo_*_steps.json"))
    bad = []
    for s in sidecars:
        j = json.loads(s.read_text())
        if j.get("anchor") != start or (j["milestone"] - start) % MILESTONE or s.name != f"ppo_{j['milestone']}_steps.json":
            bad.append({s.name: {"anchor": j.get("anchor"), "milestone": j.get("milestone")}})
    ok("sidecar anchors", bool(sidecars) and not bad,
       {"sidecars": [s.name for s in sidecars], "bad": bad, "START": start})
    zips = sorted((d / "ckpt").glob("ppo_*_steps.zip")) + [d / "final.zip"]
    sizes = {z.name: int(zip_data(z)["n_steps"]) * int(zip_data(z)["n_envs"]) for z in zips if z.exists()}
    ok("loaded rollout n_steps x n_envs", (d / "final.zip").exists() and set(sizes.values()) == {B}, sizes)

    attempt = RUNS / f"{name}.recovery_attempt"
    reconciled = RUNS / f"{name}.recovery_reconciled"
    recs = m.get("recoveries", [])
    final = int(zip_data(d / "final.zip")["num_timesteps"]) if (d / "final.zip").exists() else None
    if attempt.exists():
        ok("one recovery", len(recs) == 1 and reconciled.exists(), {"recoveries": len(recs), "reconciled": reconciled.exists()})
        r = json.loads(reconciled.read_text()) if reconciled.exists() else {}
        c = int(r.get("checkpoint", {}).get("num_timesteps", -1))
        expect = c + B * math.ceil((T - c) / B)
        pre = Path(f"logs/shop10/smoke_expected_s{k}.txt")
        pre_text = pre.read_text().strip() if pre.exists() else ""
        pre_val = int(pre_text.split("expected_final ")[1].split()[0]) if "expected_final " in pre_text else None
        ok("final counter (recovered)", final == expect == pre_val,
           {"C": c, "T_smoke": T, "B": B, "rule": expect, "written_before": pre_text, "final": final})
        if recs:
            rr = recs[-1]
            rargs, reng = rr.get("args", {}), rr.get("engine", {})
            same = {key: rargs.get(key) for key in want_recipe if key != "timesteps"} == {key: v for key, v in want_recipe.items() if key != "timesteps"}
            ok("recovery recipe, module and digest", rargs.get("obs_version") == "v2" and rargs.get("timesteps") == T and same
               and reng.get("module_sha256") == MODULE and reng.get("v2_digest") == DIGEST
               and rr.get("checkpoint") == r.get("checkpoint"),
               {"obs_version": rargs.get("obs_version"), "timesteps": rargs.get("timesteps"), "recipe_same": same,
                "module": reng.get("module_sha256"), "digest": reng.get("v2_digest"), "checkpoint": rr.get("checkpoint"),
                "resume": rargs.get("resume")})
    else:
        expect = start + B * math.ceil(a.smoke_steps / B)
        ok("final counter (no recovery)", final == expect and not recs, {"START": start, "rule": expect, "final": final, "recoveries": len(recs)})

    g = RUNS / f"{name}.gates"
    need = [f"{c}_s{k}_{t}.pass" for t in range(start + GATE_EVERY, T + 1, GATE_EVERY) for c in ("untrunk", "health", "stop")]
    need += [f"untrunk_s{k}_final.pass", f"stop_s{k}_final.readout", "lane_done"]
    missing = [n for n in need if not (g / n).exists()]
    ok("gate pass records and lane_done", not missing, {"required": need, "missing": missing})
    print(json.dumps({"copy": name, "START": start, "T_smoke": T, "final": final, "checks_failed": fails}))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
