"""Stage 3 step 9 (plan_draft step 9): the slot head (`slot_head.py`, unchanged since pre-rust-port) on jackdaw 0.2.3.

1. Forward pass equal across the venvs: a SlotHeadPolicy with fixed weights (seeded init, the zero-init last layer
   perturbed by a seeded generator) is built in py-rust023 from this worktree's modules and, from the same state dict,
   in a py-42404f6 subprocess from the frozen checkout's modules (`pre-rust-port`); on the same observations (42404f6's
   recorded 2.3 teacher observations and Rust observations from a native run10-stack game) the masked logits, the
   values and the slot term are equal bit for bit (one thread each, torch 2.14.1 in both venvs).
2. tests/test_slot_head.py's behaviour tests, ported: the layout against compat_env's enumeration; the slot map
   against the live Rust action table and card rows (a random legal walk, seeds 793721-793730 instead of 3-22); the
   head off outside hand play, above hand size 8 and on non-card slots; the histograms; an untrained head equal to the
   baseline with the baseline's trunk init; save and load. Policies are built from the observation space directly
   (train_bc.build_model and record_teacher.make_teacher_env are Stage 3 step 10 ports, not yet on 0.2.3).
"""
from __future__ import annotations

import glob
import json
import os
import subprocess
import sys
from itertools import combinations
from pathlib import Path

import gymnasium as gym
import numpy as np
import pytest
import torch as th

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_players_support as P  # noqa: E402

import balatro_wrappers as bw  # noqa: E402
import compat_env as ce  # noqa: E402
from hand_features import HandSummaryWrapper  # noqa: E402
from rust_view import adapt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PY42 = os.environ.get("JRU_PY42", os.path.expanduser("~/.cache/jdvenvs/py-42404f6/bin/python"))
FROZEN = Path(os.environ.get("JRU_FROZEN", os.path.expanduser("~/.t3/worktrees/balatro_rl/pre-rust-port")))
TEACH = Path(os.environ.get("JRU_S3TEACH", "/tmp/jru/stage3_teach"))
G_PHASE_HAND, G_HANDS, G_DISCARDS, G_HAND_SIZE = 1, 13, 14, 15
N_ACTIONS = 640

# The forward pass, run in either venv: argv = scripts dir, spec.json, weights.pt, obs.npz, out.npz.
FORWARD = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import numpy as np, torch as th, gymnasium as gym
th.set_num_threads(1)
spec = json.load(open(sys.argv[2]))
mod = __import__(spec["module"])
cls = getattr(mod, spec["cls"])
space = gym.spaces.Dict({k: gym.spaces.Box(-np.inf, np.inf, shape=tuple(s), dtype=np.float32) for k, s in spec["shapes"].items()})
th.manual_seed(spec["seed"])
pol = cls(space, gym.spaces.Discrete(spec["n_actions"]), lambda _: 3e-4, **spec.get("kwargs", {}))
pol.load_state_dict(th.load(sys.argv[3]), strict=True)
pol.eval()
z = np.load(sys.argv[4])
obs = {k: th.as_tensor(z[k]) for k in spec["shapes"]}
mask = z["mask"]
with th.no_grad():
    lat = pol.extract_latent(obs)
    out = {"logits": pol.get_distribution(obs, action_masks=mask).distribution.logits.numpy(),
           "values": pol.predict_values(obs).numpy()}
    if spec["cls"] == "SlotHeadPolicy":
        out["term"] = pol.slot_term(obs, lat).numpy()
    else:
        out["head"] = pol.shop_logits(obs, lat).numpy()
np.savez(sys.argv[5], **out)
"""


def space_of(shapes: dict) -> gym.spaces.Dict:
    return gym.spaces.Dict({k: gym.spaces.Box(-np.inf, np.inf, shape=tuple(s), dtype=np.float32) for k, s in shapes.items()})


def build(cls, shapes: dict, seed: int = 11, **kwargs):
    th.manual_seed(seed)
    return cls(space_of(shapes), gym.spaces.Discrete(N_ACTIONS), lambda _: 3e-4, **kwargs)


def perturb(policy, names: tuple[str, ...], seed: int = 5) -> None:
    """Give the zero-initialised last layers weights (a seeded generator, so the test is fixed)."""
    g = th.Generator().manual_seed(seed)
    with th.no_grad():
        for name, p in policy.named_parameters():
            if name.startswith(names):
                p.add_(0.1 * th.randn(p.shape, generator=g))


def teacher_obs(n: int = 64) -> tuple[dict, np.ndarray]:
    """42404f6's recorded 2.3 teacher observations (record_teacher.py, lookahead and greedy): every key and the mask."""
    files = sorted(glob.glob(str(TEACH / "teacher_*" / "game_*.npz")))
    if not files:
        pytest.skip(f"{TEACH}/teacher_*/ missing: stage3/regen/run_mac.sh lane 4 (notes_123.md)")
    zs = [np.load(f) for f in files]
    obs = {k[4:]: np.concatenate([z[k] for z in zs])[:n] for k in zs[0].files if k.startswith("obs_")}
    return obs, np.concatenate([z["mask"] for z in zs])[:n]


def run10_stack(prefix: str = "S3BHEAD"):
    base = bw.RunWrapper(bw.make_base_env(seed_prefix=prefix, actions=N_ACTIONS))
    return HandSummaryWrapper(base, scored_menu=True, honest=True, discard_menu=True)


def random_walk(env, seeds, steps: int = 200, rng=None):
    """(obs, table, hand rank ids, face-down flags, mask) per hand-play state of a random legal walk (NextRound in the
    shop as soon as it is legal, so the walk reaches later blinds)."""
    rng = rng or np.random.default_rng(0)
    out = []
    for seed in seeds:
        obs, _ = env.reset(seed=seed)
        for _ in range(steps):
            mask, table, phase = env.action_masks(), env.action_table, env._phase()  # noqa: SLF001
            legal = [i for i in np.flatnonzero(mask) if i < len(table)]
            if phase == "selecting_hand":
                hand = bw.run_wrapper_of(env).cache.hand
                out.append(({k: v.copy() for k, v in obs.items()}, list(table), [int(adapt(c).base.id) for c in hand],
                            [bool(c.face_down) for c in hand], mask.copy()))
                a = int(rng.choice(legal))
            else:
                nr = [i for i in legal if int(table[i].action_type) == 6]
                a = nr[0] if nr else int(rng.choice(legal))
            obs, _, term, trunc, _ = env.step(a)
            if term or trunc:
                break
    return out


def batch(obs_list: list[dict]) -> dict:
    return {k: th.as_tensor(np.stack([o[k] for o in obs_list])) for k in obs_list[0]}


def forward_here(policy, obs: dict, mask: np.ndarray, cls_name: str) -> dict:
    t = {k: th.as_tensor(v) for k, v in obs.items()}
    th.set_num_threads(1)
    with th.no_grad():
        lat = policy.extract_latent(t)
        out = {"logits": policy.get_distribution(t, action_masks=mask).distribution.logits.numpy(),
               "values": policy.predict_values(t).numpy()}
        if cls_name == "SlotHeadPolicy":
            out["term"] = policy.slot_term(t, lat).numpy()
        else:
            out["head"] = policy.shop_logits(t, lat).numpy()
    return out


def forward_42404f6(tmp_path: Path, module: str, cls_name: str, shapes: dict, policy, obs: dict, mask: np.ndarray,
                    kwargs: dict | None = None) -> dict:
    """The same forward pass in py-42404f6 on the frozen checkout's modules, from this policy's state dict."""
    if not os.path.exists(PY42):
        pytest.skip(f"{PY42} missing (the frozen 42404f6 venv)")
    if not (FROZEN / "scripts" / f"{module}.py").exists():
        pytest.skip(f"{FROZEN}/scripts/{module}.py missing (the frozen checkout)")
    spec = {"module": module, "cls": cls_name, "shapes": {k: list(v) for k, v in shapes.items()}, "seed": 11,
            "n_actions": N_ACTIONS, "kwargs": kwargs or {}}
    (tmp_path / "spec.json").write_text(json.dumps(spec))
    th.save(policy.state_dict(), tmp_path / "w.pt")
    np.savez(tmp_path / "obs.npz", mask=mask, **obs)
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH",)}
    env["OMP_NUM_THREADS"] = "1"
    res = subprocess.run([PY42, "-I", "-c", FORWARD, str(FROZEN / "scripts"), str(tmp_path / "spec.json"),
                          str(tmp_path / "w.pt"), str(tmp_path / "obs.npz"), str(tmp_path / "out.npz")],
                         capture_output=True, text=True, env=env, cwd=str(tmp_path))
    assert res.returncode == 0, res.stderr[-3000:]
    z = np.load(tmp_path / "out.npz")
    return {k: z[k] for k in z.files}


def rust_obs(n: int = 48) -> tuple[dict, np.ndarray]:
    states = random_walk(run10_stack(), range(793721, 793724), steps=80, rng=np.random.default_rng(4))[:n]
    assert states
    return {k: np.stack([s[0][k] for s in states]) for k in states[0][0]}, np.stack([s[4] for s in states])


# ------------------------------------------------------------------------------------------------ 1. cross-venv
def test_forward_pass_equals_42404f6_s_on_the_same_observations(tmp_path):
    from slot_head import SlotHeadPolicy
    tobs, tmask = teacher_obs()
    robs, rmask = rust_obs()
    assert set(tobs) == set(robs), set(tobs) ^ set(robs)
    obs = {k: np.concatenate([tobs[k], robs[k]]).astype(np.float32) for k in tobs}
    mask = np.concatenate([tmask, rmask]).astype(bool)
    shapes = {k: v.shape[1:] for k, v in sorted(obs.items())}
    pol = build(SlotHeadPolicy, shapes)
    perturb(pol, ("slot_head.2",))
    here = forward_here(pol, obs, mask, "SlotHeadPolicy")
    there = forward_42404f6(tmp_path, "slot_head", "SlotHeadPolicy", shapes, pol, obs, mask)
    on = (obs["global"][:, G_PHASE_HAND] > 0.5).sum()
    print(f"\n{len(mask)} observations ({len(tmask)} 42404f6, {len(rmask)} Rust; {on} in hand play)")
    assert np.abs(here["term"]).sum() > 0
    for k in here:
        assert here[k].dtype == there[k].dtype and np.array_equal(here[k], there[k]), k


def test_forward_control_fails(tmp_path):
    """One weight changed after the state dict was taken: the outputs differ."""
    from slot_head import SlotHeadPolicy
    obs, mask = teacher_obs(16)
    shapes = {k: v.shape[1:] for k, v in sorted(obs.items())}
    pol = build(SlotHeadPolicy, shapes)
    perturb(pol, ("slot_head.2",))
    there = forward_42404f6(tmp_path, "slot_head", "SlotHeadPolicy", shapes, pol, obs, mask)
    with th.no_grad():
        pol.action_net.bias[0] += 1e-3
    here = forward_here(pol, obs, mask, "SlotHeadPolicy")
    assert not np.array_equal(here["logits"], there["logits"])


# ------------------------------------------------------------------------------------------------ 2. ported behaviour
def test_layout_matches_the_compat_enumeration_for_every_hand_size():
    from slot_head import N_SLOTS, layout_tables
    sel, kind = layout_tables()
    for h in range(1, 9):
        combos = ce._card_combos(tuple(range(h)), 1, 6)  # noqa: SLF001
        for hp in (0, 1):
            for hd in (0, 1):
                lay = h * 4 + hp * 2 + hd
                expect = [(1, c) for c in combos] * hp + [(2, c) for c in combos] * hd
                got = [(int(kind[lay, i]), tuple(np.flatnonzero(sel[lay, i].numpy()).tolist())) for i in range(N_SLOTS)
                       if kind[lay, i] > 0]
                assert got == expect, (h, hp, hd)
                assert not sel[lay][kind[lay] == 0].any()


def test_slot_map_matches_the_live_rust_action_table_and_card_rows():
    from slot_head import slot_layout
    states = random_walk(run10_stack(), range(793721, 793731), rng=np.random.default_rng(0))
    assert len(states) > 50
    kind, sel, on = slot_layout(batch([s[0] for s in states]))
    no_discard = 0
    for b, (obs, table, ids, down, _) in enumerate(states):
        assert bool(on[b]) == (round(float(obs["global"][G_HAND_SIZE]) * 15) <= 8)
        if not on[b]:
            continue
        no_discard += obs["global"][G_DISCARDS] == 0
        want = [(int(fa.action_type) + 1, tuple(fa.card_target)) for fa in table if int(fa.action_type) in (0, 1)]
        got = [(int(kind[b, i]), tuple(np.flatnonzero(sel[b, i].numpy()).tolist())) for i in range(kind.shape[1]) if kind[b, i] > 0]
        assert got == want, b
        for i, (rank, hidden) in enumerate(zip(ids, down)):
            if i < 8 and not hidden:
                assert round(float(obs["hand_card"][i, 0]) * 14) == rank
    assert no_discard > 0


def _hand_batch(n: int = 8) -> dict:
    states = random_walk(run10_stack(), range(793724, 793727), steps=60, rng=np.random.default_rng(1))
    return batch([s[0] for s in states[:n]])


def test_head_is_zero_outside_hand_play_above_hand_size_8_and_off_card_slots():
    from slot_head import SlotHeadPolicy, slot_layout
    obs = _hand_batch()
    policy = build(SlotHeadPolicy, {k: tuple(v.shape[1:]) for k, v in obs.items()})
    with th.no_grad():
        for p in policy.slot_head.parameters():
            p.normal_(0, 0.5)
    term = policy.slot_term(obs, policy.extract_latent(obs))
    kind, _, on = slot_layout(obs)
    assert on.all()
    assert (term[:, :kind.shape[1]][kind > 0] != 0).all()
    assert (term[:, :kind.shape[1]][kind == 0] == 0).all() and (term[:, kind.shape[1]:] == 0).all()
    big = {k: v.clone() for k, v in obs.items()}
    big["global"][:, G_HAND_SIZE] = 9 / 15
    assert (policy.slot_term(big, policy.extract_latent(big)) == 0).all()
    other = {k: v.clone() for k, v in obs.items()}
    other["global"][:, :6] = 0
    other["global"][:, 0] = 1
    assert (policy.slot_term(other, policy.extract_latent(other)) == 0).all()


def test_histograms_tell_rank_multisets_apart_and_skip_face_down_cards():
    from slot_head import slot_features
    hc = th.zeros(2, 8, 15)
    for b, ranks in enumerate(((2, 7, 9), (3, 6, 9))):
        for i, r in enumerate(ranks):
            hc[b, i, 0], hc[b, i, 1] = r / 14, 1 / 3
    hc[:, 3, 7], hc[:, 3, 12] = 1.0, 3 / 20
    sel = th.zeros(2, 1, 8)
    sel[:, 0, :4] = 1
    in_hand = th.zeros(2, 8)
    in_hand[:, :4] = 1
    f = slot_features(hc, sel, in_hand)
    assert th.equal(f[0, 0, :30], f[1, 0, :30]) and not th.equal(f[0], f[1])
    rank_sel, suit_sel = f[:, 0, 30:43], f[:, 0, 43:47]
    assert rank_sel.sum(-1).tolist() == [3, 3] and suit_sel[:, 1].tolist() == [3, 3]
    assert f[:, 0, 47:64].sum().item() == 0


def test_untrained_slot_policy_equals_the_baseline_and_shares_its_trunk_init():
    from scored_menu import ScoredMenuPolicy
    from slot_head import SlotHeadPolicy
    obs = _hand_batch(16)
    shapes = {k: tuple(v.shape[1:]) for k, v in obs.items()}
    base, slot = build(ScoredMenuPolicy, shapes), build(SlotHeadPolicy, shapes)
    bs, ss_ = base.state_dict(), slot.state_dict()
    assert set(ss_) - set(bs) and all(k.startswith("slot_head.") for k in set(ss_) - set(bs)) and set(bs) <= set(ss_)
    assert all(th.equal(bs[k], ss_[k]) for k in bs)
    with th.no_grad():
        assert th.equal(base.get_distribution(obs).distribution.logits, slot.get_distribution(obs).distribution.logits)


def test_head_is_trained_and_survives_save_load(tmp_path):
    from slot_head import SlotHeadPolicy
    obs = _hand_batch(16)
    policy = build(SlotHeadPolicy, {k: tuple(v.shape[1:]) for k, v in obs.items()})
    params = {id(p) for g in policy.optimizer.param_groups for p in g["params"]}
    assert all(id(p) in params for p in policy.slot_head.parameters())
    n = obs["global"].shape[0]
    masks = np.zeros((n, N_ACTIONS), bool)
    masks[:, :20] = True
    label = th.zeros(n, dtype=th.long)
    opt = th.optim.Adam(policy.parameters(), lr=1e-2)
    for _ in range(2):
        loss = -policy.get_distribution(obs, action_masks=masks).log_prob(label).mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
    assert policy.slot_head[-1].weight.abs().sum() > 0
    policy.save(str(tmp_path / "slot.pt"))
    back = SlotHeadPolicy.load(str(tmp_path / "slot.pt"), device="cpu")
    assert type(back).__name__ == "SlotHeadPolicy"
    with th.no_grad():
        a = policy.get_distribution(obs, action_masks=masks).distribution.logits
        b = back.get_distribution(obs, action_masks=masks).distribution.logits
    assert th.equal(a, b)


def test_combos_helper_order_is_itertools_order():
    """compat_env's _card_combos lists sizes 1..5 in itertools.combinations order (the layout's assumption)."""
    for h in range(1, 9):
        assert ce._card_combos(tuple(range(h)), 1, 6) == [c for k in range(1, 6) for c in combinations(range(h), k)]  # noqa: SLF001
