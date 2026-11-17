"""run09 (training-process audit item 6, campaign log run09_campaign.tsv): the width/activation flags reach
the network, the menu-head initialisation is honoured and survives save/load, and the five-seed model set
pairs with run07's three seeds the pre-registered way."""
from __future__ import annotations

import pytest  # noqa: E402

pytest.importorskip("jackdaw.engine.card", reason="needs the retired Python engine (jackdaw 42404f6/ca0c061); "
                    "rebuild recipe: notes/decisions/disk/python_engine/README.md")

import subprocess
import sys
from pathlib import Path

import torch as th

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import scripted_shop as ss  # noqa: E402
import train_ppo_baseline as tpb  # noqa: E402

LOAD = """
import sys; sys.path.insert(0, sys.argv[1])
from sb3_contrib import MaskablePPO
m = MaskablePPO.load(sys.argv[2], device="cpu")
print(m.policy.menu_w_init, m.policy.menu_weights.detach().tolist(), type(m.policy.mlp_extractor.policy_net[1]).__name__,
      m.policy.mlp_extractor.policy_net[0].out_features)
"""


def _model(flags: list[str], tmp_path=None):
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import DummyVecEnv

    from evaluate import make_env
    from scored_menu import ScoredMenuPolicy
    args = tpb.build_parser().parse_args(["--honest-menu", *flags])
    env = DummyVecEnv([lambda: make_env(honest_menu=True)])
    return MaskablePPO(ScoredMenuPolicy, env, n_steps=64, batch_size=64, n_epochs=1, seed=0, verbose=0,
                       policy_kwargs=tpb.policy_kwargs_of(args) or None)


def test_default_flags_give_sb3_defaults():
    args = tpb.build_parser().parse_args(["--honest-menu"])
    assert tpb.policy_kwargs_of(args) == {}
    m = _model([])
    assert m.policy.mlp_extractor.policy_net[0].out_features == 64 and isinstance(m.policy.mlp_extractor.policy_net[1], th.nn.Tanh)
    assert m.policy.menu_weights.detach().tolist() == [0.5, 0.5, 0.0]


def test_width_activation_and_menu_init_reach_the_policy_and_survive_save_load(tmp_path):
    m = _model(["--net-arch", "256", "256", "--activation", "relu", "--menu-init", "6"])
    pn, vn = m.policy.mlp_extractor.policy_net, m.policy.mlp_extractor.value_net
    assert pn[0].out_features == 256 and pn[2].out_features == 256 and isinstance(pn[1], th.nn.ReLU)
    assert vn[0].out_features == 256 and isinstance(vn[1], th.nn.ReLU)
    assert m.policy.menu_weights.detach().tolist() == [3.0, 3.0, 0.0]
    assert any(p is m.policy.menu_weights for g in m.policy.optimizer.param_groups for p in g["params"])
    m.learn(128)
    path = tmp_path / "m.zip"
    m.save(str(path))
    script = tmp_path / "load.py"
    script.write_text(LOAD)
    out = subprocess.run([sys.executable, str(script), str(ROOT / "scripts"), str(path)], capture_output=True, text=True, check=True).stdout.split()
    assert out[0] == "6.0" and out[-2] == "ReLU" and out[-1] == "256"
    assert abs(float(out[1].strip("[],")) - float(m.policy.menu_weights[0])) < 1e-6


def test_menu_init_needs_a_menu_recipe():
    import pytest
    with pytest.raises(SystemExit):
        tpb.policy_kwargs_of(tpb.build_parser().parse_args(["--menu-init", "6"]))


def test_five_seed_model_set_pairs_with_run07_the_pre_registered_way():
    assert [a for a, _ in ss.model_set("run09")] == [f"run09_s{k}" for k in (1, 2, 3, 4, 5)]
    assert [a for a, _ in ss.model_set("run07")] == ["run07_s1", "run07_s2", "run07_s3"]
    assert [ss.pair_seed(k, "run07") for k in (1, 2, 3, 4, 5)] == [1, 2, 3, 1, 2]
    rows = lambda vals: [{"blinds": v} for v in vals]  # noqa: E731
    results = [{"agent": f"run09_s{k}", "arm": "C", "rows": rows([5, 6, 7])} for k in (1, 2, 3, 4, 5)]
    rec = {f"run07_s{j}+shopC": [1, 2, 3] for j in (1, 2, 3)}
    lines = ss.vs_recorded(results, rec, "C", "run07")
    assert "run09_s4+shopC - run07_s1+shopC" in lines[3] and "run09_s5+shopC - run07_s2+shopC" in lines[4]
    assert lines[-1].endswith("IMPROVES (5 seeds)")
    assert ss.vs_recorded(results[:4], rec, "C", "run07")[-1].endswith("IMPROVES (4 seeds)")
