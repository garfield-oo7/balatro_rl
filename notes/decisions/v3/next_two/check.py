"""Checks for the two runs of prereg.md. Exit 0 = same.

    python check.py log NEW_LOG PARENT_LOG            every logged value but the clock equals the parent's, row by row
    python check.py manifest RUN_DIR PARENT_RUN_DIR   the recipe equals the 0.995 parent's but for the one change the run's name says
    python check.py tables FINAL_ZIP                  the three copier tables, zero at the start, have all moved
"""
import importlib.util
import pathlib
import sys

spec = importlib.util.spec_from_file_location("half_lr_check", pathlib.Path(__file__).resolve().parents[1] / "half_lr/check.py")
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)
c.FREE = {"recoveries", "args.run_name", "args.seed", "args.timesteps", "git_commit", "engine.repo_commit"}     # names, seed, budget, commit
c.DEFAULTS = {}
G = 0.997
GAMMA = {"args.gamma": G, "v3.norm_reward.gamma": G, "effective.v3.gamma": G, "effective.v3.norm_reward": [False, True, 10.0, G]}
FACTS = {"args.copier_facts": True, "effective.v3.copier_facts": True,                                          # the hash of the archived copier test
         "v3.copier_facts.table_sha256": "8f8d2f85e4b9da018902ab3f3a2a9c1e45c3f83da754adc6f0883b425e75638c"}
CHANGE = {"v3_gamma997": GAMMA, "smoke_g997": GAMMA, "v3_gamma995_cf": FACTS, "smoke_cf": FACTS, "control_g995": {}}


def manifest(new, old):
    c.RATE = CHANGE[pathlib.Path(new).name.rsplit("_s", 1)[0]]
    return c.manifest(new, old)


def tables(path):
    import io, zipfile
    import torch as th
    sd = th.load(io.BytesIO(zipfile.ZipFile(path).read("policy.pth")), map_location="cpu", weights_only=True)
    got = {k: float(v.abs().max()) for k, v in sd.items() if any(t in k for t in ("vf_copy", "copy_shop", "copy_move"))}
    print("largest weight", got)
    return len(got) >= 3 and all(got.values())


if __name__ == "__main__":
    sys.exit(not {"log": c.log, "manifest": manifest, "tables": tables}[sys.argv[1]](*sys.argv[2:]))
