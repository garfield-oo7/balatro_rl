"""shop19 build (notes/decisions/rust_port/shop19_plan.md; Sol plan r1/r2): the trainer flags --deal-seed and --reseed
(absent = the legacy argument list) and the resume guards. The readout statistics and the lane tests left with
shop19_check.py in the AO cut (18 Dec 2026)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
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
