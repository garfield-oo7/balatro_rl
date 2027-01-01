"""Turn a finished `--policy v3` checkpoint into one that has the copier facts (v3_copier.py), ready for `--fork-from`.

    python scripts/v3_add_copier_facts.py PARENT_RUN/ckpt/ppo_200002519_steps.zip NEW_RUN_DIR

NEW_RUN_DIR (must not exist) gets the same checkpoint with three extra weight tables, all zero, so it plays exactly as the
parent. Every parent weight and optimizer number is kept; the new tables have no optimizer history. The live games in the
resume bundle are copied byte for byte. final.zip is the same file, so v3_eval can play the folder before any training.
The manifest is the parent's, with `copier_facts` on and a `copier_facts_from` block naming the parent files by sha256.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import torch as th
from stable_baselines3.common.save_util import load_from_zip_file, save_to_zip_file

sys.path.insert(0, str(Path(__file__).resolve().parent))
import train_ppo_baseline as tpb  # noqa: E402
import v3_copier  # noqa: E402
import v3_train as v3t  # noqa: E402


def convert(parent: Path, child: Path) -> None:
    """Write `child`, the parent zip with the three zero tables."""
    data, params, variables = load_from_zip_file(parent, device="cpu")
    if data["policy_kwargs"].get("copier_facts"):
        raise SystemExit(f"{parent} already has the copier facts")

    def build(**extra):
        kw = {**data["policy_kwargs"], **extra}
        return data["policy_class"](data["observation_space"], data["action_space"], lambda _: 0.0, **kw)

    old_names = [n for n, _ in build().named_parameters()]
    new = build(copier_facts=True)
    new_names = [n for n, _ in new.named_parameters()]
    if [n for n in new_names if n not in v3_copier.PARAMS] != old_names:
        raise SystemExit("the copier facts changed the order or set of the parent's parameters")
    weights = dict(params["policy"])
    for n in v3_copier.PARAMS:
        weights[n] = th.zeros_like(new.get_parameter(n))
    new.load_state_dict(weights, strict=True)

    opt = params["policy.optimizer"]
    if [len(g["params"]) for g in opt["param_groups"]] != [len(old_names)]:
        raise SystemExit("expected one optimizer group holding every parameter")
    opt = {"state": {new_names.index(old_names[i]): s for i, s in opt["state"].items()},
           "param_groups": [{**opt["param_groups"][0], "params": list(range(len(new_names)))}]}
    new.optimizer.load_state_dict(opt)
    data["policy_kwargs"] = {**data["policy_kwargs"], "copier_facts": True}
    save_to_zip_file(child, data=data, params={"policy": new.state_dict(), "policy.optimizer": new.optimizer.state_dict()},
                     pytorch_variables=variables)


def main(parent: Path, out: Path) -> None:
    src = parent.parent.parent
    manifest = json.loads((src / "manifest.json").read_text())
    args = manifest["args"]
    need = ("joker_moves", "tarot_steps", "compact_actor")
    if args.get("policy") != "v3" or not all(args.get(k) for k in need):
        raise SystemExit(f"{src}: the copier facts need --policy v3 and {need}")
    bundle = v3t.bundle_path(parent)
    rows = {(Path(r["file"]).name, r["sha256"]) for r in map(json.loads, (src / tpb.ARTIFACT_LEDGER).read_text().splitlines())}
    for f in (parent, bundle):
        if (f.name, tpb.zip_sha256(f)) not in rows:
            raise SystemExit(f"{f} is not a file run {src.name} saved")
    (out / "ckpt").mkdir(parents=True)
    child = out / "ckpt" / parent.name
    convert(parent, child)
    shutil.copyfile(bundle, v3t.bundle_path(child))
    shutil.copyfile(child, out / "final.zip")
    args.update(copier_facts=True, run_name=out.name)
    manifest["v3"]["copier_facts"] = {"table_sha256": v3_copier.table_sha256()}
    manifest["copier_facts_from"] = {"run": src.name, "manifest_sha256": tpb.zip_sha256(src / "manifest.json"),
                                     "zip": parent.name, "zip_sha256": tpb.zip_sha256(parent)}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    with open(out / tpb.ARTIFACT_LEDGER, "w") as f:
        for p in (v3t.bundle_path(child), child, out / "final.zip"):
            f.write(json.dumps({"file": str(p.relative_to(out)), "run": out.name, "sha256": tpb.zip_sha256(p)}) + "\n")
    print(f"{out}: {parent.name} of {src.name} with the copier facts, all zero")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]))
