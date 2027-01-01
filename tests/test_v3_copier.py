"""`--copier-facts`: what Blueprint and Brainstorm would copy (notes/decisions/v3/copier_facts/design.md, "Checks").

The copy rule is checked against real plays on the engine, the C++ twin against PyTorch, and every route that plays or
trains (training actor, evaluator, GPU trainer) against the PyTorch policy.
"""
from __future__ import annotations

import copy
import ctypes
import itertools
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import torch as th

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "scripts", ROOT / "tests"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import test_v3_hand_moves as hm  # noqa: E402  (snapshot builders)
import v3_amx  # noqa: E402
import v3_buffer  # noqa: E402
import v3_copier as vc  # noqa: E402
import v3_eval_amx  # noqa: E402
import v3_metal_train  # noqa: E402
import v3_policy  # noqa: E402

N_KEYS = 299


def key_id(k):
    from jackdaw.env.observation import center_key_id
    return center_key_id(k)


def board_obs(jokers, *, debuffed=(), face_down=()):
    """The two observation keys the facts read, for one decision."""
    mj = np.zeros((1, 16, 15), dtype=np.float32)
    for i, k in enumerate(jokers):
        mj[0, i, 9] = i / 20
        if i in face_down:
            continue
        mj[0, i, 0] = key_id(k) / N_KEYS
        mj[0, i, 8] = float(i in debuffed)
        mj[0, i, 10] = (i + 1) / 7
    return {"move_jokers": th.from_numpy(mj), "entity_counts": th.tensor([[0.0, len(jokers), 0, 0, 0]])}


def move_targets(obs, kind, fr=0, to=0):
    """(slots named by the facts of one move row, how many copy nothing)"""
    refs = th.zeros(1, 32, 5)
    refs[0, 0] = th.tensor([kind, 0, fr, to, 0.0])
    feat, keys = vc.move_facts({**obs, "move_refs": refs}, N_KEYS)
    return [int(s) for s in th.nonzero(keys[0])[:, 0]], round(float(feat[0, 1]) * 8)


# ----------------------------------------------------------------------------------------------------- the copy rule
ADDS = {"j_joker": (0, 4), "j_stuntman": (250, 0), "j_gros_michel": (0, 15), "j_golden": (0, 0)}   # chips, mult


ABILITY = {"j_joker": {"mult": 4}, "j_stuntman": {"extra": {"chip_mod": 250, "h_size": 2}},
           "j_gros_michel": {"extra": {"odds": 6, "mult": 15}}, "j_golden": {"extra": 4}}


def joker(k, i, debuff=False):
    j = hm._make_joker(k, 100 + i)  # noqa: SLF001
    j["ability"].update(ABILITY.get(k, {}))
    j["debuff"] = debuff
    return j


def test_copy_rule_matches_real_plays():
    """Every order of the board is played on the engine; the score says which effects were applied, and so what was copied."""
    env = hm._make_env(hand_moves=True, joker_moves=True)  # noqa: SLF001
    env.reset(seed=1098960)
    cards = [hm._make_card(s, r, 10 + i) for i, (s, r) in enumerate((("Spades", "Ace"), ("Hearts", "3"), ("Clubs", "5"), ("Diamonds", "7"), ("Spades", "9")))]  # noqa: SLF001
    boards = [b for names in (("j_blueprint", "j_brainstorm", "j_joker", "j_stuntman"),
                              ("j_blueprint", "j_golden", "j_gros_michel", "j_brainstorm"),
                              ("j_blueprint", "j_blueprint", "j_joker", "j_stuntman"))
              for b in dict.fromkeys(itertools.permutations(names))]
    checked = copied = 0
    for names, sick in [(b, None) for b in boards] + [(b, 1) for b in boards[:12]]:
        snap = hm._base_hand_snap(cards, [joker(k, i, i == sick) for i, k in enumerate(names)])  # noqa: SLF001
        obs, _ = hm._inject_snap(env, snap)  # noqa: SLF001
        o = {k: th.from_numpy(np.asarray(obs[k])[None]).float() for k in ("move_jokers", "entity_counts")}
        b = vc.Board(o, N_KEYS)
        target = vc.resolve(b.id, b.debuff, b.n)[0, :len(names)].tolist()
        chips, mult = 5 + 11, 1                                 # High Card, one Ace
        for i, k in enumerate(names):
            if i == sick:
                continue
            if k in ADDS:
                add = ADDS[k]
            elif target[i] >= 0:
                add, copied = ADDS[names[target[i]]], copied + 1
            else:
                add = (0, 0)
            chips, mult = chips + add[0], mult + add[1]
        env.step(hm._find_play_action_with_cards(env, (0,)))  # noqa: SLF001
        got = json.loads(env.native.snapshot())["game"]["chips"]
        assert got == chips * mult, (names, sick, target, got, chips * mult)
        checked += 1
    assert checked == len(boards) + 12 and copied > 60


def test_moves_are_worked_out_on_the_new_order():
    jokers = ["j_joker", "j_blueprint", "j_golden", "j_stuntman", "j_brainstorm"]
    obs = board_obs(jokers)
    assert move_targets(obs, 1) == ([0], 1)                     # Blueprint looks at Golden (cannot be copied); Brainstorm at Joker
    for fr, to in itertools.permutations(range(1, 6), 2):
        new = jokers.copy()
        new.insert(to - 1, new.pop(fr - 1))
        want = move_targets(board_obs(new), 1)
        got = move_targets(obs, 3, fr, to)
        assert ({jokers[s] for s in got[0]}, got[1]) == ({new[s] for s in want[0]}, want[1]), (fr, to)


def test_face_down_debuffed_and_loops():
    assert move_targets(board_obs(["j_blueprint", "j_joker"], face_down=(1,)), 1) == ([], 0)          # unknown, not "nothing"
    assert move_targets(board_obs(["j_blueprint", "j_joker"], debuffed=(1,)), 1) == ([], 1)
    assert move_targets(board_obs(["j_blueprint", "j_joker"], debuffed=(0,)), 1) == ([], 1)
    assert move_targets(board_obs(["j_blueprint", "j_brainstorm"]), 1) == ([], 2)                     # they copy each other
    assert move_targets(board_obs(["j_joker", "j_stuntman"]), 1) == ([], 0)                           # no copier held


def test_shop_rows():
    obs = board_obs(["j_brainstorm", "j_golden", "j_joker", "j_blueprint", "j_stuntman"])

    def facts(kind, key, entity=0):
        row = th.zeros(1, 108)
        row[0, kind], row[0, vc.KEY], row[0, vc.ENTITY] = 1, key_id(key), entity / 10
        feat, keys = vc.shop_facts(obs, th.tensor([0]), row, N_KEYS)
        rows = obs["move_jokers"][0][keys[0] > 0].sum(0)
        assert th.equal(feat[0, 2:], rows)
        return [int(s) for s in th.nonzero(keys[0])[:, 0]], float(feat[0, 0]) * 8, float(feat[0, 1]) * 8
    # for sale: Joker and Stuntman (named once, though Blueprint copies it too); Brainstorm and Golden give nothing
    assert facts(vc.BUY, "j_blueprint") == ([2, 4], 2, 2) == facts(vc.PICK, "j_brainstorm")
    assert facts(vc.SELL, "j_blueprint", entity=4) == ([4], 1, 0)
    assert facts(vc.SELL, "j_brainstorm", entity=1) == ([], 0, 1)
    assert facts(vc.BUY, "j_joker") == facts(0, "j_blueprint") == ([], 0, 0)


# -------------------------------------------------------------------------------------------------- the C++ twin
SHIM = """
#include "v3_copier.h"
extern "C" void facts(const float* mj, float n, const uint8_t* compat, int n_keys, int bp, int bs, const float* row, int key,
                      int kind, int fr, int to, const float* emb, float* in) {
    copier::Table t{compat, n_keys, bp, bs};
    copier::Board b = copier::read_board(mj, n, t);
    float feat[copier::FEAT]; int32_t keys[copier::JOKERS];
    if (kind) copier::move_facts(mj, b, kind, fr, to, t, feat, keys);
    else copier::shop_facts(mj, b, row, key, t, feat, keys);
    copier::input(feat, keys, emb, in);
}
"""


def test_cpp_twin_equals_pytorch(tmp_path):
    (tmp_path / "shim.cpp").write_text(SHIM)
    subprocess.run(["clang++", "-O2", "-std=c++17", "-shared", "-fPIC", f"-I{ROOT / 'scripts'}", str(tmp_path / "shim.cpp"),
                    "-o", str(tmp_path / "shim.dylib")], check=True)
    lib = ctypes.CDLL(str(tmp_path / "shim.dylib"))
    compat, bp, bs = vc.table()
    emb = th.nn.Embedding(N_KEYS + 1, 8, padding_idx=0)
    rng = np.random.default_rng(5)
    jokers = ["j_blueprint", "j_brainstorm", "j_joker", "j_golden", "j_stuntman", "j_baron"]
    ptr = lambda a: a.ctypes.data_as(ctypes.c_void_p)  # noqa: E731
    some = 0
    for _ in range(3000):
        n = int(rng.integers(0, 17))
        pick = list(rng.choice(jokers, n))
        sick = set(np.flatnonzero(rng.random(n) < 0.1))
        down = set(range(n)) if rng.random() < 0.05 else set()
        obs = board_obs(pick, debuffed=sick, face_down=down)
        mj = obs["move_jokers"][0].numpy().copy()
        row = np.zeros(108, dtype=np.float32)
        kind = int(rng.integers(0, 4))
        fr, to = int(rng.integers(0, 18)), int(rng.integers(0, 18))
        key = key_id(str(rng.choice(jokers[:3])))
        row[int(rng.choice([0, vc.BUY, vc.SELL, vc.PICK]))] = 1
        row[vc.KEY], row[vc.ENTITY] = key, int(rng.integers(0, 18)) / 10
        if kind:
            refs = th.zeros(1, 32, 5)
            refs[0, 0] = th.tensor([kind, 0, fr, to, 0.0])
            f = vc.move_facts({**obs, "move_refs": refs}, N_KEYS)
        else:
            f = vc.shop_facts(obs, th.tensor([0]), th.from_numpy(row)[None], N_KEYS)
        want = vc.inputs(f, emb)[0].detach().numpy()
        got = np.empty(vc.IN, dtype=np.float32)
        lib.facts(ptr(mj), ctypes.c_float(float(n)), ptr(compat), N_KEYS, bp, bs, ptr(row), key, kind, fr, to,
                  ptr(emb.weight.detach().numpy()), ptr(got))
        np.testing.assert_allclose(got, want, atol=1e-6, err_msg=str((pick, sick, down, kind, fr, to)))
        some += bool(want.any())
    assert some > 800


# -------------------------------------------------------------------------- the network, and every route that plays it
RECIPE = dict(slot_act="silu", slot_center=True, hmove_anchor=True, hmove_init_bias=-4.0, jmove_anchor=True,
              jmove_init_bias=-3.0, move_phase_bias=True, compact_actor=True)
T, E = 48, 8


@pytest.fixture(scope="module")
def decisions():
    """T x E decisions from games started with copiers on the board, each followed for a few random steps. Some jokers for
    sale are relabelled as copiers, because random play rarely meets one."""
    env = hm._make_env(hand_moves=True, joker_moves=True, tarot_steps=True)  # noqa: SLF001
    rng = np.random.default_rng(11)
    cards = [hm._make_card(s, r, 10 + i) for i, (s, r) in enumerate((("Spades", "Ace"), ("Hearts", "3"), ("Clubs", "5"), ("Diamonds", "7"), ("Spades", "9")))]  # noqa: SLF001
    names = ["j_blueprint", "j_brainstorm", "j_joker", "j_golden", "j_stuntman"]
    obs_list, masks = [], []
    env.reset(seed=1098960)
    left = 0
    while len(obs_list) < T * E:
        if left == 0:
            env.reset(seed=1098960)
            board = [joker(str(k), i) for i, k in enumerate(rng.choice(names, int(rng.integers(2, 6))))]
            obs, mask = hm._inject_snap(env, hm._base_hand_snap(cards, board, blind_chips=10))  # noqa: SLF001
            left = 32
        o = {k: np.array(v, dtype=np.float32) for k, v in obs.items()}
        forsale = (o["shop_base"][:, vc.BUY] > 0.5) & (rng.random(64) < 0.7)
        o["shop_base"][forsale, vc.KEY] = rng.choice(vc.table()[1:], int(forsale.sum()))
        obs_list.append(o)
        masks.append(np.array(mask, dtype=bool))
        kinds = np.array([t[0] for t in env.native.table_tuples()])
        legal = np.flatnonzero(mask[:len(kinds)])
        legal = legal[kinds[legal] == rng.choice(np.unique(kinds[legal]))]        # every kind of action equally often
        obs, _r, term, trunc, _i = env.step(int(rng.choice(legal)))
        mask = env.action_masks()
        left = 0 if term or trunc else left - 1
    return obs_list, masks


def make_model(copier_facts, seed=3):
    from native_vec_env import NativeVecEnv
    env = NativeVecEnv([f"COPIER{i}" for i in range(E)], **{**hm.V3_BASE, "hand_moves": True, "joker_moves": True, "tarot_steps": True, "threads": 2})
    return v3_buffer.V3MaskablePPO(
        v3_policy.V3Policy, env, n_steps=T, batch_size=64, n_epochs=1, seed=seed, device="cpu",
        policy_kwargs={**RECIPE, **({"copier_facts": True} if copier_facts else {})},
        rollout_buffer_class=v3_buffer.V3RolloutBuffer, substep_gamma=1.0, substep_lambda=0.95)


def copier_weights(policy):
    return [dict(policy.named_parameters())[n] for n in vc.PARAMS]


def spread(policy):
    """Weights far from the start, so a wrong number in any head shows."""
    with th.no_grad():
        for m in (policy.move_out, policy.hmove_out, policy.shop_out, policy.action_net):
            th.nn.init.normal_(m.weight, std=0.2)
        for w in copier_weights(policy):
            th.nn.init.normal_(w, std=0.3)


def batch(decisions, at):
    obs_list, masks = decisions
    return {k: np.stack([obs_list[i][k] for i in at]) for k in obs_list[0]}, np.stack([masks[i] for i in at])


def torch_logits(policy, obs, masks):
    with th.no_grad():
        ot = {k: th.as_tensor(v) for k, v in obs.items()}
        return policy.get_distribution(ot, action_masks=masks).distribution.logits, policy.predict_values(ot).flatten()


def test_batch_has_every_kind_of_fact(decisions):
    obs, _ = batch(decisions, range(T * E))
    ot = {k: th.as_tensor(v) for k, v in obs.items()}
    b, _a, rows = v3_policy.shop_rows(ot)
    shop = vc.shop_facts(ot, b, rows, N_KEYS)[0].any(1)
    move = vc.move_facts(ot, N_KEYS)[0].any(1)
    kind = ot["move_refs"][..., 0][ot["move_refs"][..., 0] > 0.5]
    got = dict(buy=(shop & (rows[:, vc.BUY] > 0.5)).sum(), sell=(shop & (rows[:, vc.SELL] > 0.5)).sum(),
               **{f"move{k}": (move & (kind == k)).sum() for k in (1, 2, 3)})
    assert all(n >= 20 for n in got.values()), got


def test_new_tables_start_silent_and_then_matter(decisions):
    """The child plays exactly as its parent at step zero, and differently once the tables are not zero."""
    parent, child = make_model(False).policy, make_model(True).policy
    missing = child.load_state_dict(parent.state_dict(), strict=False)
    assert tuple(sorted(missing.missing_keys)) == tuple(sorted(vc.PARAMS)) and not missing.unexpected_keys
    obs, masks = batch(decisions, range(T * E))
    (l0, v0), (l1, v1) = torch_logits(parent, obs, masks), torch_logits(child, obs, masks)
    assert th.equal(l0, l1) and th.equal(v0, v1)
    spread(child)
    l2, v2 = torch_logits(child, obs, masks)
    for w in copier_weights(child):
        with th.no_grad():
            keep = w.clone()
            w.zero_()
        l3, v3 = torch_logits(child, obs, masks)
        assert not (th.equal(l2, l3) and th.equal(v2, v3))
        with th.no_grad():
            w.copy_(keep)


def test_training_actor_equals_pytorch(decisions):
    model = make_model(True)
    for start_silent in (True, False):
        if not start_silent:
            spread(model.policy)
        actor = v3_amx.AMXRolloutActor(model.policy, fast_tanh=False, fast_silu=False)
        for s in range(0, T * E, E):
            obs, masks = batch(decisions, range(s, s + E))
            a, v, lp = actor.forward_rollout(obs, masks)
            logits, want_v = torch_logits(model.policy, obs, masks)
            want_lp = logits.gather(1, a.reshape(-1, 1)).flatten()
            np.testing.assert_allclose(v.flatten().numpy(), want_v.numpy(), atol=1e-4)
            np.testing.assert_allclose(actor.predict_values(obs).flatten().numpy(), want_v.numpy(), atol=1e-4)
            np.testing.assert_allclose(lp.flatten().numpy(), want_lp.numpy(), atol=3e-4)


def test_evaluator_equals_predict(decisions):
    model = make_model(True)
    spread(model.policy)
    model.policy.set_training_mode(False)
    exact, fast = (v3_eval_amx.AMXEvalActor(model, fast_amx=f) for f in (False, True))
    obs_list, masks = decisions
    for o, m in zip(obs_list, masks):
        want = int(model.predict(o, action_masks=m, deterministic=True)[0])
        assert exact.predict_one(o, m) == want == fast.predict_one(o, m)
    assert exact.fallback_count < T * E / 10 and fast.fallback_count < T * E / 10


# ------------------------------------------------------------------------------------------------------ the GPU trainer
@pytest.mark.skipif(not v3_metal_train.metal_train_available(check_env=False), reason="Metal trainer unavailable on this host")
@pytest.mark.parametrize("silent", [True, False], ids=["tables_zero", "tables_random"])
@pytest.mark.parametrize("mixed", [False, True], ids=["fp32", "mixed_precision"])
def test_metal_update_equals_pytorch(decisions, silent, mixed):
    """One whole-batch PPO update on the decisions: the new tables' gradients and every updated weight equal PyTorch's.
    `tables_zero` is a fork's first update: trained heads, silent tables. Real runs train in mixed precision, which is coarser."""
    model = make_model(True)
    spread(model.policy)
    if silent:
        with th.no_grad():
            for w in copier_weights(model.policy):
                w.zero_()
    buf = model.rollout_buffer
    buf.reset()
    rng = np.random.default_rng(2)
    actor = v3_amx.AMXRolloutActor(model.policy, fast_tanh=False, fast_silu=False)
    for s in range(0, T * E, E):
        obs, masks = batch(decisions, range(s, s + E))
        a, v, lp = actor.forward_rollout(obs, masks)
        buf.add(obs, a.numpy(), rng.normal(size=E).astype(np.float32), np.zeros(E, dtype=bool), v, lp, action_masks=masks)
    buf.returns[:] = rng.normal(size=(T, E))
    buf.advantages[:] = rng.normal(size=(T, E))

    want, got = copy.deepcopy(model.policy), copy.deepcopy(model.policy)
    want.set_training_mode(True)
    np.random.seed(5)
    b = next(iter(buf.get(T * E)))
    vals, lp, ent = want.evaluate_actions(dict(b.observations), b.actions.long().flatten(), action_masks=b.action_masks)
    adv = (b.advantages - b.advantages.mean()) / (b.advantages.std() + 1e-8)
    ratio = th.exp(lp - b.old_log_prob)
    loss = (-th.min(adv * ratio, adv * th.clamp(ratio, 0.8, 1.2)).mean() - 0.005 * ent.mean()
            + 0.5 * th.nn.functional.mse_loss(b.returns, vals.flatten()))
    want.optimizer.zero_grad()
    loss.backward()
    grads = {n: p.grad.clone() for n, p in want.named_parameters()}
    th.nn.utils.clip_grad_norm_(want.parameters(), 0.5)
    want.optimizer.step()

    np.random.seed(5)
    trainer = v3_metal_train.V3MetalTrainer(got, fast_tanh=False, fast_silu=False, metal_na=mixed)
    trainer.set_lr(float(want.optimizer.param_groups[0]["lr"]))
    trainer.train_epochs(buf, batch_size=T * E, n_epochs=1, clip_range=0.2, clip_range_vf=None, ent_coef=0.005, vf_coef=0.5,
                         max_grad_norm=0.5, normalize_advantage=True, target_kl=None, jm_move_scale=1.0)
    for sl, name in ((v3_metal_train.P_VF_COPY_W, vc.PARAMS[0]), (v3_metal_train.P_COPY_SHOP_W, vc.PARAMS[1]),
                     (v3_metal_train.P_COPY_MOVE_W, vc.PARAMS[2])):
        g = th.from_numpy(trainer._slice_view(trainer._grad_buf, sl).copy()).view_as(grads[name])  # noqa: SLF001
        assert grads[name].abs().max() > 1e-4, name
        error = float((g - grads[name]).abs().max() / grads[name].abs().max())
        print(f"{name}: largest gradient {float(grads[name].abs().max()):.3g}, relative error {error:.2g}")
        assert error < (1e-2 if mixed else 1e-3), name
    trainer.sync_weights_to_cpu()
    worst = {n: float((p - q).abs().max()) for (n, p), (_, q) in zip(want.named_parameters(), got.named_parameters())}
    assert mixed or max(worst.values()) < 5e-6, sorted(worst.items(), key=lambda kv: -kv[1])[:5]
