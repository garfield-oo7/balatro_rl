"""shop01c (notes/decisions/shop01c_preregistration.md): a decision rule on the trained shop01b heads, in
ShopHeadPolicy._predict. sell_rule=None (the default) must predict exactly as before; a rule acts only on a greedy
prediction with a mask, in the shop phase with five or more jokers and a legal SellJoker row. "mass": the best legal
SellJoker row when the total SellJoker probability beats every other row; "ln3": argmax after adding ln 3 to the
legal SellJoker logits. The derived models (scripts/derive_sell_rule.py) carry shop01b's weights unchanged, and the
panel path reproduces the held-out rule counts measured in notes/decisions/shop01c_facts.md section 2."""
from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import torch as th

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import shop_head as sh  # noqa: E402
import shop_view as sv  # noqa: E402
from test_shop_head import _base_model, _fixture_obs, _shop_obs  # noqa: E402

SELL = sv.TYPE.start + sv.SHOP_TYPES.index(sv.SELL_JOKER)
SHOP01B_S1 = ROOT / "runs/shop01b_s1/final.zip"


def _model(tmp_path, rule=None):
    model, _ = sh.build_from(str(_base_model(tmp_path)), seed=1, offers=True)
    with th.no_grad():
        for p in model.policy.shop_out.parameters():
            p.add_(0.5 * th.randn_like(p))
    model.policy.sell_rule = rule
    return model


def _predict(policy, obs, mask):
    keys = policy.observation_space.spaces
    with th.no_grad():
        t = {k: th.as_tensor(v) for k, v in obs.items() if k in keys}
        return policy._predict(t, deterministic=True, action_masks=mask).numpy()


def _reference(policy, obs, mask, rule):
    """The rule in numpy from the masked distribution (diag3.py's definitions), for every state."""
    keys = policy.observation_space.spaces
    with th.no_grad():
        t = {k: th.as_tensor(v) for k, v in obs.items() if k in keys}
        d = policy.get_distribution(t, action_masks=mask).distribution
        p, lg = d.probs.numpy(), d.logits.numpy()
    n = policy.n_rows
    sell = np.zeros_like(mask, dtype=bool)
    sell[:, :n] = (obs["shop_actions"][:, :, SELL] > 0) & mask[:, :n]
    scope = (obs["global"][:, sh.G_PHASE_SHOP] > 0.5) & (np.round(obs["entity_counts"][:, sh.E_JOKER]) >= 5) & sell.any(1)
    out = p.argmax(1)
    if rule == "mass":
        fire = scope & ((p * sell).sum(1) > np.where(sell, -1, p).max(1))
        out = np.where(fire, np.where(sell, p, -1).argmax(1), out)
    elif rule == "ln3":
        out = np.where(scope, (lg + math.log(3) * sell).argmax(1), out)
    return out, scope


def test_unknown_rule_is_refused(tmp_path):
    with pytest.raises(ValueError):
        sh.build_from(str(_base_model(tmp_path)), seed=1, offers=True, sell_rule="ln4")


@pytest.mark.parametrize("rule", ["mass", "ln3"])
def test_outside_the_shop_a_rule_changes_nothing(tmp_path, rule):
    obs, mask = _fixture_obs()
    obs["shop_item"] = np.zeros(obs["shop_item"].shape, np.float32)
    m = _model(tmp_path)
    base = _predict(m.policy, obs, mask)
    m.policy.sell_rule = rule
    assert (_predict(m.policy, obs, mask) == base).all()


@pytest.mark.parametrize("rule", ["mass", "ln3"])
def test_in_the_shop_the_rule_matches_the_numpy_reference_and_only_inside_its_scope(tmp_path, rule):
    obs, mask = _shop_obs(80)
    m = _model(tmp_path)
    argmax = _predict(m.policy, obs, mask)
    m.policy.sell_rule = rule
    got = _predict(m.policy, obs, mask)
    want, scope = _reference(m.policy, obs, mask, rule)
    assert (got == want).all()
    assert (got[~scope] == argmax[~scope]).all()
    assert mask[np.arange(len(got)), got].all()


def test_sampled_and_unmasked_predictions_ignore_the_rule(tmp_path):
    obs, mask = _shop_obs(40)
    m = _model(tmp_path, rule="ln3")
    keys = m.policy.observation_space.spaces
    t = {k: th.as_tensor(v) for k, v in obs.items() if k in keys}
    with th.no_grad():
        m.policy.sell_rule = None
        th.manual_seed(0); a = m.policy._predict(t, deterministic=False, action_masks=mask)
        b = m.policy._predict(t, deterministic=True, action_masks=None)
        m.policy.sell_rule = "ln3"
        th.manual_seed(0); a2 = m.policy._predict(t, deterministic=False, action_masks=mask)
        b2 = m.policy._predict(t, deterministic=True, action_masks=None)
    assert th.equal(a, a2) and th.equal(b, b2)


def test_rule_changes_are_counted(tmp_path):
    obs, mask = _shop_obs(80)
    m = _model(tmp_path)
    argmax = _predict(m.policy, obs, mask)
    m.policy.sell_rule = "ln3"
    m.policy.sell_rule_changed = 0
    got = _predict(m.policy, obs, mask)
    assert m.policy.sell_rule_changed == int((got != argmax).sum())


def test_derive_keeps_the_weights_and_round_trips(tmp_path):
    from sb3_contrib import MaskablePPO
    src = tmp_path / "src.zip"
    _model(tmp_path).save(str(src))
    dst = tmp_path / "dst" / "final.zip"
    subprocess.run([sys.executable, str(ROOT / "scripts/derive_sell_rule.py"), str(src), str(dst), "--rule", "mass"], check=True)
    a, b = MaskablePPO.load(str(src), device="cpu"), MaskablePPO.load(str(dst), device="cpu")
    assert a.policy.sell_rule is None and b.policy.sell_rule == "mass" and b.policy.offers is True
    sa, sb = a.policy.state_dict(), b.policy.state_dict()
    assert sa.keys() == sb.keys() and all(th.equal(sa[k], sb[k]) for k in sa)
    meta = json.loads((dst.parent / "derived.json").read_text())
    assert meta["rule"] == "mass" and meta["source"] == str(src)


@pytest.mark.parametrize("rule,fired_pos,fired_neg", [("mass", 255, 129), ("ln3", 321, 242)])
def test_panel_path_reproduces_the_measured_held_out_counts(rule, fired_pos, fired_neg):
    """shop01c_facts.md section 2, shop01b_s1: full-slot states where the rule picks a SellJoker row, C sells (493) or
    not (7,033). Here through _predict on the full recorded observations, not the cached-latent path."""
    from sb3_contrib import MaskablePPO
    if not SHOP01B_S1.exists():
        pytest.skip("runs/shop01b_s1 not present (runs/ is git-ignored)")
    th.set_num_threads(2)
    m = MaskablePPO.load(str(SHOP01B_S1), device="cpu")
    m.policy.sell_rule = rule
    held = json.loads((ROOT / "runs/shop01b_s1/bc_log.json").read_text())["heldout_seeds"]
    keys = sorted(m.observation_space.spaces)
    pos = neg = 0
    for s in held:
        z = np.load(ROOT / f"runs/shop01_labels_r{0 if s < 3000 else 1 if s < 4500 else 2}/game_{s}.npz")
        if "phase" not in z.files or not len(z["label"]):
            continue
        obs = {k: z["obs_" + k] for k in keys}
        a = _predict(m.policy, obs, z["mask"])
        sold = obs["shop_actions"][np.arange(len(a)), np.minimum(a, sv.N_ROWS - 1), SELL] > 0
        sold &= a < sv.N_ROWS
        fs = (z["phase"] == "shop") & (np.round(obs["entity_counts"][:, 1]) >= 5) & (obs["shop_actions"][:, :, SELL] > 0).any(1)
        pos += int((sold & fs & (z["rule"] == "swap_sell")).sum())
        neg += int((sold & fs & (z["rule"] != "swap_sell")).sum())
    assert (pos, neg) == (fired_pos, fired_neg)


def test_train_frac_drops_training_games_only_and_one_keeps_the_default_path(tmp_path):
    """train_bc.py --train-frac (shop01c learning curve): held-out and validation games unchanged; 1.0 is the default
    run bit for bit (same saved weights, same log)."""
    from sb3_contrib import MaskablePPO
    fix = ROOT / "tests/fixtures/shop01_labels"
    init = _base_model(tmp_path)
    def bc(name, *extra):
        out = tmp_path / name
        r = subprocess.run([sys.executable, str(ROOT / "scripts/train_bc.py"), "--data", str(fix), "--policy", "shop", "--init", str(init),
                            "--epochs", "3", "--lr", "1e-2", "--batch", "16", "--holdout", "0.25", "--val-frac", "0.34", "--seed", "2",
                            "--out", str(out), *extra], capture_output=True, text=True, cwd=ROOT)
        assert r.returncode == 0, r.stderr[-2000:]
        return json.loads((out / "bc_log.json").read_text()), MaskablePPO.load(str(out / "final.zip"), device="cpu").policy.state_dict()
    (la, sa), (lb, sb), (lc, _) = bc("default"), bc("one", "--train-frac", "1.0"), bc("half", "--train-frac", "0.5")
    assert all(th.equal(sa[k], sb[k]) for k in sa) and la["epochs"] == lb["epochs"] and lb["train_games_dropped"] == 0
    assert (lc["heldout_seeds"], lc["val_seeds"]) == (la["heldout_seeds"], la["val_seeds"])
    assert lc["train_games_dropped"] == 1 and lc["train_decisions"] < la["train_decisions"]
    r = subprocess.run([sys.executable, str(ROOT / "scripts/train_bc.py"), "--data", str(fix), "--out", str(tmp_path / "x"),
                        "--train-frac", "0.5"], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode != 0


def _results(path, agent, games):
    """A scripted_shop results.json with one arm A job; games: {seed: (row fields, events)}."""
    rows = [{"seed": s, "blinds": b, "steps": st, "jokers_at_end": j, **({"sell_rule_changed": c} if c is not None else {})}
            for s, ((b, st, j, c), _) in games.items()]
    events = [{"seed": s, "phase": ph, "action": act, "key": "", "cost": "", "dollars": 0} for s, (_, ev) in games.items() for ph, act in ev]
    path.write_text(json.dumps({"results": [{"agent": agent, "arm": "A", "rows": rows, "events": events}]}))
    return str(path)


def test_g2c_passes_identical_and_rule_changed_games_and_fires_on_any_other_difference(tmp_path):
    import shop01_gates as g
    ev = [("shop", "BuyCard"), ("shop", "NextRound")]
    sold = [("shop", "SellJoker"), ("shop", "BuyCard"), ("shop", "NextRound")]
    base = _results(tmp_path / "b.json", "shop01b_s1", {1: ((5, 80, "j_a", None), ev), 2: ((7, 90, "j_b", None), ev)})
    ok = _results(tmp_path / "ok.json", "shop01c_s1", {1: ((5, 80, "j_a", 0), ev), 2: ((9, 99, "j_c", 1), sold)})
    assert g.g2c(ok, "shop01c_s1", base, "shop01b_s1")[0]
    leak = _results(tmp_path / "leak.json", "shop01c_s1", {1: ((5, 81, "j_a", 0), ev), 2: ((7, 90, "j_b", 0), ev)})
    assert not g.g2c(leak, "shop01c_s1", base, "shop01b_s1")[0]        # no rule change, yet the row moved
    wrong = _results(tmp_path / "w.json", "shop01c_s1", {1: ((5, 80, "j_a", 0), ev), 2: ((9, 99, "j_c", 1), [("shop", "Reroll")] + ev)})
    assert not g.g2c(wrong, "shop01c_s1", base, "shop01b_s1")[0]       # first difference is not a SellJoker
    missing = _results(tmp_path / "m.json", "shop01c_s1", {1: ((5, 80, "j_a", 0), ev)})
    assert not g.g2c(missing, "shop01c_s1", base, "shop01b_s1")[0]


def test_lane_dry_run_starts_with_the_derive_step_and_stops_at_a_fired_gate(tmp_path):
    import os
    runs = tmp_path / "runs"
    runs.mkdir()
    env = {**os.environ, "RUNS_DIR": str(runs), "DATA_DIR": str(tmp_path / "data"), "DRY": "1"}
    r = subprocess.run(["bash", str(ROOT / "scripts/shop01c_lanes.sh")], capture_output=True, text=True, cwd=ROOT, env=env)
    assert r.returncode == 0 and r.stdout.strip().endswith("--rule mass") and "derive_s1" in r.stdout
    (runs / "shop01c_gate_G2c_shop01c_s1.fired").write_text("fired")
    r = subprocess.run(["bash", str(ROOT / "scripts/shop01c_lanes.sh")], capture_output=True, text=True, cwd=ROOT, env=env)
    assert r.returncode == 0 and "present: stop" in r.stdout
