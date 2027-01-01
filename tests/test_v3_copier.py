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
import v3_copier as vc  # noqa: E402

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


def test_copy_rule_matches_real_plays():
    """Every order of the board is played on the engine; the score says which effects were applied, and so what was copied."""
    env = hm._make_env(hand_moves=True, joker_moves=True)  # noqa: SLF001
    env.reset(seed=1098960)
    cards = [hm._make_card(s, r, 10 + i) for i, (s, r) in enumerate((("Spades", "Ace"), ("Hearts", "3"), ("Clubs", "5"), ("Diamonds", "7"), ("Spades", "9")))]  # noqa: SLF001
    ability = {"j_joker": {"mult": 4}, "j_stuntman": {"extra": {"chip_mod": 250, "h_size": 2}},
               "j_gros_michel": {"extra": {"odds": 6, "mult": 15}}}

    def joker(k, i, debuff):
        j = hm._make_joker(k, 100 + i)  # noqa: SLF001
        j["ability"].update(ability.get(k, {}))
        j["debuff"] = debuff
        return j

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
