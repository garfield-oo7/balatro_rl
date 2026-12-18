"""The offline teacher (`scripts/bu_teacher.py`) reads only public information and never reaches training or evaluation.

Hidden state a player cannot see: the draw pile's order and the RNG streams. Scrambling both must leave the public
state, the scorer's numbers and the teacher's decision unchanged.
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

pytest.importorskip("balatro_native")
import bu_teacher as bt  # noqa: E402
from bu_teacher_run import make_env  # noqa: E402


def _scramble(snap: dict, seed: int) -> dict:
    s = json.loads(json.dumps(snap))
    random.Random(seed).shuffle(s["areas"]["deck"])
    s["rng"]["streams"] = {k: random.Random(seed + 1).random() for k in s["rng"]["streams"]}
    s["rng"]["hashed_seed"] = random.Random(seed + 2).random()
    return s


def _states(n_hand: int = 6, n_shop: int = 6):
    """Real snapshots from teacher play on scratch deal 1450000: hand-play and shop decisions."""
    env = make_env("TEACH")
    obs, _ = env.reset(seed=1450000)
    teacher = bt.Teacher(scorer=bt.Scorer(make_env))
    hand, shop = [], []
    while len(hand) < n_hand or len(shop) < n_shop:
        snap = json.loads(env.native.snapshot())
        p = bt.public_state(snap)
        legal = bt.legal_actions(env.table_tuples(), env.action_masks())
        if p.phase == "selecting_hand" and len(hand) < n_hand:
            hand.append((snap, legal, obs))
        if p.phase == "shop" and len(shop) < n_shop:
            shop.append((snap, legal, obs, json.loads(json.dumps(teacher.scorer.refs))))
        a, _ = teacher.act(p, legal, obs, snap)
        obs, _, term, trunc, _ = env.step(a)
        if term or trunc:
            break
    return hand, shop


def test_public_state_ignores_draw_order_and_rng():
    hand, shop = _states()
    for snap, *_ in hand + shop:
        assert bt.public_state(snap) == bt.public_state(_scramble(snap, 7))


def test_scorer_and_shop_decision_ignore_draw_order_and_rng():
    _, shop = _states()
    assert shop, "no shop decision reached"
    for snap, legal, obs, refs in shop:
        decisions = []
        for seed in (None, 11, 12):
            t = bt.Teacher(scorer=bt.Scorer(make_env))
            t.scorer.refs = [r if seed is None else dict(_scramble(r, seed), _id=r["_id"]) for r in refs]
            s = snap if seed is None else _scramble(snap, seed)
            js, hs = s["areas"]["jokers"], s["hands"]
            power = t.scorer.power(js, hs)
            decisions.append((t.act(bt.public_state(s), legal, obs, s), power))
        assert decisions[0] == decisions[1] == decisions[2]


def test_training_and_evaluation_never_import_the_teacher():
    for name in ("train_ppo_baseline.py", "v3_train.py", "v3_eval.py", "v3_play.py", "v3_policy.py", "v3_buffer.py",
                 "native_vec_env.py", "native_eval.py"):
        text = (ROOT / "scripts" / name).read_text()
        assert "bu_teacher" not in text, name


def test_empty_action_table_steps_zero_instead_of_crashing():
    t = bt.Teacher()
    assert t.act(_any_public(), [], {}) == (0, "no_legal_action")


def _any_public():
    hand, _ = _states(1, 0)
    return bt.public_state(hand[0][0])


def test_runner_refuses_reserved_numeric_blocks(tmp_path):
    import subprocess
    for deals in ("1400000:1400010", "1100000:1100005", "100000:100003"):
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "bu_teacher_run.py"), "--deals", deals,
                            "--out", str(tmp_path / "x")], capture_output=True, text=True)
        assert r.returncode != 0 and "overlaps the evaluation block" in r.stderr, deals
