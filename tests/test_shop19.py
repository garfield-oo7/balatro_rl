"""shop19 build (notes/decisions/rust_port/shop19_plan.md; Sol plan r1/r2): the trainer flags --deal-seed and --reseed
(absent = the legacy argument list), the resume guards, the readout statistics on small known inputs (unequal cells),
and the lane's seed mapping (DRY=1 and a stub trainer, as tests/test_shop10_lanes.py)."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import shop19_check as s19  # noqa: E402
import train_ppo_baseline as tpb  # noqa: E402

SHOP18C_MANIFEST = ROOT / "notes/decisions/rust_port/shop18/build/lane_smoke/manifest_shop18c_s1.json"
LEGACY = ["--init-from", "runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s1/final.zip", "--shop-actions", "--discard-menu",
          "--actions", "640", "--seed-in-prefix", "--native", "--native-threads", "4", "--obs-version", "v2", "--resume-lr",
          "1e-4", "--resume-ent-coef", "0.01", "--n-envs", "5", "--torch-threads", "2", "--timesteps", "6108672", "--seed",
          "1", "--run-name", "shop18c_s1"]


# --- the trainer flags ------------------------------------------------------------------------------------------------
def _parse(argv):
    p = tpb.build_parser()
    a = p.parse_args(argv)
    tpb.check_args(p, a)
    return p, a


def test_absent_flags_leave_the_legacy_args_unchanged():
    _, a = _parse(LEGACY)
    assert "deal_seed" not in vars(a) and "reseed" not in vars(a)
    a.honest_menu = a.honest_menu or a.discard_menu                   # main() does this before the manifest
    want = json.loads(SHOP18C_MANIFEST.read_text())["args"]          # shop18c_s1's manifest, written by the old trainer
    assert vars(a) == want
    assert tpb.deal_prefix(a) == "TRAIN1x"


def test_deal_prefix_with_and_without_the_flag():
    _, a = _parse(LEGACY[:-4] + ["--seed", "21", "--run-name", "x", "--deal-seed", "1", "--reseed"])
    assert tpb.deal_prefix(a) == "TRAIN1x" and a.seed == 21 and a.deal_seed == 1 and a.reseed is True
    _, a = _parse(LEGACY[:-4] + ["--seed", "51", "--run-name", "x", "--reseed"])
    assert tpb.deal_prefix(a) == "TRAIN51x" and "deal_seed" not in vars(a)
    a = argparse.Namespace(seed=7, seed_in_prefix=False)
    assert tpb.deal_prefix(a) == "TRAIN"


def test_refusals():
    no_prefix = [x for x in LEGACY if x != "--seed-in-prefix"]
    with pytest.raises(SystemExit):
        _parse(no_prefix + ["--deal-seed", "1"])
    fresh = [x for i, x in enumerate(LEGACY) if i > 1]                 # no --init-from: a new model
    with pytest.raises(SystemExit):
        _parse(fresh + ["--reseed"])


def _resume_args(*extra):
    argv = ["--resume", "runs/x/ckpt/ppo_1_steps.zip"] + LEGACY[2:-4] + ["--seed", "21", "--run-name", "x", *extra]
    return _parse(argv)


def test_resume_guards():
    old = {"args": {"seed": 21, "seed_in_prefix": True, "deal_seed": 1, "reseed": True}, "effective": {"seed": 21}}
    p, a = _resume_args("--deal-seed", "1", "--reseed")
    tpb.check_resume_deal_seed(p, a, old)
    tpb.check_resume_reseed(p, a, old)
    p, a = _resume_args("--reseed")                                    # deal seed dropped
    with pytest.raises(SystemExit):
        tpb.check_resume_deal_seed(p, a, old)
    p, a = _resume_args("--deal-seed", "1")                            # reseed dropped
    with pytest.raises(SystemExit):
        tpb.check_resume_reseed(p, a, old)
    legacy = {"args": {"seed": 21, "seed_in_prefix": True}}
    p, a = _resume_args()
    tpb.check_resume_deal_seed(p, a, legacy)
    tpb.check_resume_reseed(p, a, legacy)
    # Sol r2: an F run (implicit prefix TRAIN<seed>x) resumed with another --seed changes both: refused
    oldF = {"args": {"seed": 51, "seed_in_prefix": True, "reseed": True}, "effective": {"seed": 51}}
    p, a = _resume_args("--reseed")                                    # --seed 21
    with pytest.raises(SystemExit):
        tpb.check_resume_reseed(p, a, oldF)
    oldR = {"args": {"seed": 21, "seed_in_prefix": True, "deal_seed": 2, "reseed": True}, "effective": {"seed": 21}}
    p, a = _resume_args("--deal-seed", "1", "--reseed")               # same seed, other prefix
    with pytest.raises(SystemExit):
        tpb.check_resume_reseed(p, a, oldR)


# --- the statistics ---------------------------------------------------------------------------------------------------
def test_quantiles():
    assert s19.t_ppf(0.975, 12) == pytest.approx(2.17881, abs=1e-4)
    assert s19.t_ppf(0.975, 2) == pytest.approx(4.30265, abs=1e-4)
    assert s19.t_ppf(0.975, 1e7) == pytest.approx(1.95996, abs=1e-4)
    assert s19.t_ppf(0.025, 12) == pytest.approx(-2.17881, abs=1e-4)
    assert s19.chi2_ppf(0.025, 12) == pytest.approx(4.40379, abs=1e-4)
    assert s19.chi2_ppf(0.975, 12) == pytest.approx(23.33666, abs=1e-4)
    assert s19.chi2_ppf(0.975, 1) == pytest.approx(5.02389, abs=1e-4)
    assert s19.chi2_ppf(0.025, 6) == pytest.approx(1.23734, abs=1e-4)


def _cells(R, F):
    return {**{(k, "R"): list(v) for k, v in zip((1, 2, 3), R)}, **{(k, "F"): list(v) for k, v in zip((1, 2, 3), F)}}


def test_primary_equal_cells_reduces_to_the_plan():
    R = [[1.0, 1.2, 0.8], [2.0, 2.1, 1.9], [3.0, 3.3, 2.7]]
    F = [[1.5, 1.4, 1.6], [2.2, 2.6, 2.4], [3.1, 3.0, 3.2]]
    P = s19.primary(_cells(R, F))
    S = np.mean([np.mean(f) - np.mean(r) for f, r in zip(F, R)])
    s2 = sum(((np.array(g) - np.mean(g)) ** 2).sum() for g in R + F) / 12
    assert P["S"] == pytest.approx(S) and P["df"] == 12 and P["s"] == pytest.approx(math.sqrt(s2))
    assert P["se"] == pytest.approx(math.sqrt(s2) * math.sqrt(2 / 9))
    assert P["lower"] == pytest.approx(S - 2.17881 * P["se"], abs=1e-4)
    assert P["verdict"] == s19.verdict(P["lower"], P["upper"])


def test_primary_unequal_cells():
    R = [[1.0, 1.4], [2.0, 2.2, 2.4], [3.0]]
    F = [[1.1, 1.3, 1.5], [2.5, 2.7], [3.5, 3.1]]
    P = s19.primary(_cells(R, F))
    nR, nF = [2, 3, 1], [3, 2, 2]
    df = sum(n - 1 for n in nR + nF)
    s2 = sum(((np.array(g) - np.mean(g)) ** 2).sum() for g in R + F) / df
    se = math.sqrt(s2 / 9 * sum(1 / a + 1 / b for a, b in zip(nF, nR)))
    assert df == 7 and P["df"] == 7 and P["se"] == pytest.approx(se)
    assert P["t"] == pytest.approx(2.36462, abs=1e-4)
    sR2 = (((np.array(R[0]) - 1.2) ** 2).sum() + ((np.array(R[1]) - 2.2) ** 2).sum()) / 3
    assert P["N"]["R"]["s"] == pytest.approx(math.sqrt(sR2)) and P["N"]["R"]["df"] == 3
    assert P["N"]["all"]["lower"] == pytest.approx(math.sqrt(s2 * 7 / s19.chi2_ppf(0.975, 7)))
    h = P["hetero"]                                    # arm-pooled variances, Satterthwaite df
    sF2 = P["N"]["F"]["s"] ** 2
    aF, aR = sum(1 / n for n in nF) / 9, sum(1 / n for n in nR) / 9
    v = aF * sF2 + aR * sR2
    assert h["se"] == pytest.approx(math.sqrt(v))
    assert h["df"] == pytest.approx(v * v / ((aF * sF2) ** 2 / P["N"]["F"]["df"] + (aR * sR2) ** 2 / 3))


def test_primary_empty_cell_and_zero_df():
    R = [[1.0, 1.4], [2.0], []]
    F = [[1.1], [2.5], [3.5]]
    P = s19.primary(_cells(R, F))
    assert P["S"] is None and "empty cell" in P["reason"]
    P = s19.primary(_cells([[1.0], [2.0], [3.0]], [[1.5], [2.5], [3.5]]))
    assert P["S"] == pytest.approx(0.5) and "lower" not in P and "unavailable" in P["reason"]
    assert P["N"]["all"]["s"] is None


def test_verdict_boundaries():
    assert s19.verdict(0.0001, 0.3) == s19.FRESH_HELPS
    assert s19.verdict(0.0, 0.3) == s19.NMR
    assert s19.verdict(-0.3, -0.0001) == s19.REPLAY_HELPS
    assert s19.verdict(-0.3, 0.0) == s19.NMR


def test_deal_part_and_sigma_train():
    a, b, c = np.array([1.0, 2.0, 3.0, 4.0]), np.array([2.0, 2.0, 5.0, 3.0]), np.array([0.0, 1.0, 3.0, 3.0])
    D = s19.deal_part({(1, "R"): [a, b], (1, "F"): [a, b, c], (2, "R"): [a]})
    m = 4
    r1 = np.var(a - b, ddof=1) / (2 * m)
    f1 = np.mean([np.var(a - b, ddof=1), np.var(a - c, ddof=1), np.var(b - c, ddof=1)]) / (2 * m)
    assert D["per_cell"] == {"1R": pytest.approx(r1), "1F": pytest.approx(f1)}
    assert D["pooled"] == pytest.approx((1 * r1 + 2 * f1) / 3)
    st = s19.sigma_train(0.5, 0.05)
    assert st["sigma_train2"] == pytest.approx(0.2) and not st["note"]
    assert s19.sigma_train(0.1, 0.05)["sigma_train"] == 0.0 and "negative" in s19.sigma_train(0.1, 0.05)["note"]


def test_budget_and_paired():
    assert s19.budget(0.25) == pytest.approx(2 * (1.96 + 0.8416) ** 2 * 0.0625 / 0.0225)
    assert math.ceil(s19.budget(0.25)) == 44
    big = s19.primary(_cells([[1.0, 1.5], [2.0, 2.5], [3.0, 3.5]], [[1.0, 1.5], [2.0, 2.5], [3.0, 3.5]]))
    small = s19.primary(_cells([[1.0, 1.01], [2.0, 2.01], [3.0, 3.01]], [[1.0, 1.01], [2.0, 2.01], [3.0, 3.01]]))
    assert "budget above 12" in " ".join(s19.n_lines(big)) and "at most 12" in " ".join(s19.n_lines(small))
    v = {(k, r): [np.full(5, float(k) + (0.2 if r == "F" else 0.0))] for k in (1, 2, 3) for r in "RF"}
    v[(1, "F")][0][0] += 1.0
    d = s19.blocked_paired(v)
    assert d["D"] == pytest.approx(0.2 + 1.0 / 15) and d["better"] == 5


def test_names_and_blocks():
    assert s19.FRESH == range(950000, 951000) and s19.SMOKE == range(960000, 960010)
    assert [s19.ppo_seed(r, 1) for r in s19.RUNS_NEW] == [21, 31, 41, 51, 61, 71]
    assert [s19.deal_seed(r, 2) for r in s19.RUNS_NEW] == [2, 2, 2, None, None, None]
    assert s19.role("shop18c") == "R" and s19.role("shop18d") == "F" and s19.split_agent("shop19fb_s3+ov2") == ("shop19fb", 3)
    with pytest.raises(s19.Refused):
        s19.record_plan("smoke", s19.DEFAULT_FRESH_DATA)
    E = {"agents": ["shop18c_s1+ov2", "shop19ra_s1+ov2"]}
    assert s19.block_agents(E, "panel") == ["shop19ra_s1+ov2"] and len(s19.block_cells(E, "fresh")) == 2


def test_registry():
    import reevaluate
    rows = {r[0]: r for r in reevaluate.ROWS}
    for run in s19.RUNS_NEW:
        for k in (1, 2, 3):
            r = rows[f"{run}_s{k}+ov2"]
            assert r[1] == s19.model_path(run, k) and r[3]["obs_version"] == "v2"
            assert reevaluate.TRAINED_OBS_VERSION[r[1]] == "v2"
        assert run in reevaluate.MANIFEST_BOUND_RUNS


def test_pair_failures_catch_identical_copies():
    idents = {"a_s1+ov2+shopAO": {"model_sha256": "h", "ao": {}}, "b_s1+ov2+shopAO": {"model_sha256": "h", "ao": {}}}
    bad = s19.pair_failures(idents, ["a_s1+ov2", "b_s1+ov2"], ("AO",))
    assert any("trained identically" in b for b in bad)


# --- the lane ---------------------------------------------------------------------------------------------------------
JD = "0.2.3+scoreapi.597d581"
FAKE_TRAINER = r'''
import json, math, os, sys, zipfile
from pathlib import Path
a = sys.argv[1:]
def opt(n, d=None):
    return a[a.index(n) + 1] if n in a else d
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write(json.dumps(a) + "\n")
out = Path(os.environ["FAKE_RUNS"]) / opt("--run-name")
T, n_envs = int(opt("--timesteps")), int(opt("--n-envs"))
src = json.loads(zipfile.ZipFile(opt("--init-from") or opt("--resume")).read("data"))
def save(p, n):
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("data", json.dumps({"num_timesteps": n, "n_steps": src["n_steps"], "n_envs": n_envs}))
out.mkdir()
json.dump({"args": {"seed": int(opt("--seed"))}, "milestone_anchor": src["num_timesteps"]}, open(out / "manifest.json", "w"))
(out / "ckpt").mkdir()
c = src["num_timesteps"]
nxt = c + 50000
save(out / "ckpt" / f"ppo_{nxt}_steps.zip", nxt)
(out / "ckpt" / f"ppo_{nxt}_steps.json").write_text(json.dumps({"milestone": nxt, "num_timesteps": nxt}))
sys.exit("fake: crashed after the first checkpoint")
'''


class Lane:
    def __init__(self, tmp: Path):
        self.root = tmp / "root"
        (self.root / "scripts").mkdir(parents=True)
        shutil.copy(ROOT / "scripts/shop19_mac_lanes.sh", self.root / "scripts/shop19_mac_lanes.sh")
        fake = tmp / "fake"
        pkg = fake / "pkgs/balatro_native"
        pkg.mkdir(parents=True)
        (pkg / "__init__.py").write_text("")
        (pkg / "_native.py").write_text("# fake module\n")
        dist = fake / f"pkgs/jackdaw-{JD}.dist-info"
        dist.mkdir()
        (dist / "METADATA").write_text(f"Metadata-Version: 2.1\nName: jackdaw\nVersion: {JD}\n")
        (fake / "fake_trainer.py").write_text(FAKE_TRAINER)
        self.py = fake / "py"
        self.py.write_text(f'''#!/bin/bash
case "$1" in
  scripts/train_ppo_baseline.py) shift; exec "{sys.executable}" "{fake}/fake_trainer.py" "$@" ;;
  scripts/shop02_checks.py|scripts/hand_drift.py) echo '{{"fired": []}}'; exit 0 ;;
esac
exec "{sys.executable}" "$@"
''')
        self.py.chmod(0o755)
        bin_ = tmp / "bin"
        bin_.mkdir()
        (bin_ / "sleep").write_text("#!/bin/sh\nexec /bin/sleep 0.05\n")
        (bin_ / "sleep").chmod(0o755)
        self.bin, self.pkgs = bin_, fake / "pkgs"
        self.module = hashlib.sha256((pkg / "_native.py").read_bytes()).hexdigest()
        self.runs = self.root / f"runs/jackdaw_{JD}"
        for k in (1, 2, 3):
            (self.runs / f"shop13c_s{k}").mkdir(parents=True)
            with zipfile.ZipFile(self.runs / f"shop13c_s{k}/final.zip", "w") as z:
                z.writestr("data", json.dumps({"num_timesteps": 6_000_000 + k, "n_steps": 512, "n_envs": 5}))
        self.log = tmp / "trainer.jsonl"

    def run(self, run: str, k: int, **extra) -> subprocess.CompletedProcess:
        env = {kk: v for kk, v in os.environ.items() if kk not in ("DRY", "RECOVER", "PYTHONPATH", "LANE_STEPS", "GATE_EVERY")}
        env.update({"PATH": f"{self.bin}:{os.environ['PATH']}", "PYTHONPATH": str(self.pkgs), "PY": str(self.py),
                    "MODULE_SHA256": self.module, "LANE_STEPS": "102400", "GATE_EVERY": "50000",
                    "FAKE_RUNS": str(self.runs), "FAKE_LOG": str(self.log)})
        env.update({kk: str(v) for kk, v in extra.items()})
        return subprocess.run(["bash", str(self.root / "scripts/shop19_mac_lanes.sh"), run, str(k)], cwd=self.root, env=env,
                              capture_output=True, text=True, timeout=120)


def _opt(words, name):
    return words[words.index(name) + 1] if name in words else None


@pytest.mark.parametrize("run", s19.RUNS_NEW)
@pytest.mark.parametrize("k", (1, 2, 3))
def test_lane_dry_seed_mapping(tmp_path, run, k):
    lane = Lane(tmp_path)
    r = lane.run(run, k, DRY=1)
    assert r.returncode == 0, r.stdout + r.stderr
    line = r.stdout.strip().splitlines()[-1].split()
    assert line[:3] == ["next", "train", f"{run}_s{k}:"]
    assert _opt(line, "--init-from").endswith(f"shop13c_s{k}/final.zip")
    assert _opt(line, "--seed") == str(s19.ppo_seed(run, k)) and "--reseed" in line
    assert _opt(line, "--deal-seed") == (str(k) if run in s19.R_RUNS else None)


def test_lane_trainer_call_and_recovery_line(tmp_path):
    lane = Lane(tmp_path)
    r = lane.run("shop19ra", 1)
    assert r.returncode == 1                                          # the fake crashed after its first checkpoint
    (call,) = [json.loads(x) for x in lane.log.read_text().splitlines()]
    assert _opt(call, "--seed") == "21" and _opt(call, "--deal-seed") == "1" and "--reseed" in call
    r = lane.run("shop19ra", 1, DRY=1, RECOVER=1)
    line = r.stdout.strip().splitlines()[-1].split()
    assert line[:2] == ["next", "recover"] and _opt(line, "--deal-seed") == "1" and _opt(line, "--seed") == "21"
    assert "--reseed" in line
    lane.run("shop19fa", 2)
    call = [json.loads(x) for x in lane.log.read_text().splitlines()][-1]
    assert _opt(call, "--seed") == "52" and "--deal-seed" not in call and "--reseed" in call
