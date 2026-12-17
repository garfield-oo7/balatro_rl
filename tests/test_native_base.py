"""Piece A of the native observation (decision 21): the balatro_native base layer against the Python route.

Needs `balatro_native` (built from native/, pieces/A.md) and the jackdaw wheel in the same venv; skips otherwise.
Fixture checks use $NOBS_FX_DIR (default ~/jru/native_obs/data/fx1) when present.
"""
from __future__ import annotations

import base64
import gzip
import json
import os
import sys
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pytest

bn = pytest.importorskip("balatro_native")
_core = pytest.importorskip("jackdaw._core")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

SEEDS = range(785001, 785021)


def test_g0_reset_matches_core_new():
    env = bn.NativeBase("NOBS", 600, 0)
    for s in SEEDS:
        env.reset(s)
        assert env.game_seed == str(s)
        assert env.state_hash() == _core.Game.new("b_red", 1, str(s)).state_hash()
        assert env.phase == "blind_select"


def test_unseeded_counter_semantics():
    env = bn.NativeBase("NOBS", 600, 0)
    env.reset(785001)
    env.reset()
    assert env.game_seed == "NOBS_1" and env.episode_count == 2
    assert env.state_hash() == _core.Game.new("b_red", 1, "NOBS_1").state_hash()
    env.reset()
    assert env.game_seed == "NOBS_2"


def test_np_rng_matches_numpy():
    calls = [(44, 3), (9, 5), (381, 218), (700, 640), (41, 2), (12000, 300)]
    for seed in (0, 785001, 2714800363, 2**64 + 5):
        out, (state, inc, has, uint) = bn._np_choices(seed, calls)
        g = np.random.default_rng(seed)
        assert out == [g.choice(n, size=k, replace=False).tolist() for n, k in calls]
        st = g.bit_generator.state
        assert (state, inc, has, uint) == (st["state"]["state"], st["state"]["inc"], bool(st["has_uint32"]), st["uinteger"])
    env = bn.NativeBase("NOBS", 600, 0)
    env.reset(785003)
    st = np.random.default_rng(785003).bit_generator.state
    assert env.np_rng_state == (st["state"]["state"], st["state"]["inc"], False, 0)


def test_two_engines_in_one_process():
    """Both engines allocate in one process (the oracle and these tests do). With mimalloc in both modules this
    corrupted memory on macOS (pieces/A.md); the default build uses the system allocator."""
    env = bn.NativeBase("NOBS", 600, 0)
    for s in SEEDS:
        env.reset(s)
        g = _core.Game.new("b_red", 1, str(s))
        for _ in range(3):
            env.step_entry(2) if env.phase == "blind_select" else env.step_entry(19)
            g.step(g.factored_to_engine(2 if g.phase == "blind_select" else 19))
        assert env.state_hash() == g.state_hash(), s


def _play_to_hand(env):
    env.reset(785001)
    t, trunc, np_ = env.step_entry(2)      # SelectBlind
    assert env.phase == "selecting_hand" and not t and not trunc and np_ is None


def test_illegal_action_raises_and_changes_nothing():
    """Sol amendment 1: the live step is transactional; on_refusal="raise". Same as the Python route's engine."""
    env = bn.NativeBase("NOBS", 600, 0)
    env.reset(785001)
    h0, sc0 = env.state_hash(), env.step_count
    with pytest.raises(bn.IllegalActionError):
        env.step_entry(0, None, [0])       # PlayHand at blind select
    assert env.state_hash() == h0 and env.step_count == sc0
    g = _core.Game.new("b_red", 1, "785001")
    with pytest.raises(_core.IllegalActionError):
        g.step(json.dumps(["PlayHand", [0]]))


def test_returned_arrays_are_fresh():
    """Sol amendment 2: keep step t's arrays, take step t+1, step t's arrays are unchanged."""
    env = bn.NativeBase("NOBS", 600, 0)
    env.reset(785001)
    o0 = bn.as_arrays(env.obs(), bn.BASE_SHAPES)
    keep = {k: v.copy() for k, v in o0.items()}
    _ = env.step_entry(2)
    o1 = bn.as_arrays(env.obs(), bn.BASE_SHAPES)
    assert any(not np.array_equal(o1[k], keep[k]) for k in keep)    # the state did change
    for k in keep:
        assert np.array_equal(o0[k], keep[k]), k
        assert not np.shares_memory(o0[k], o1[k]), k


def test_step_max_steps_truncates():
    env = bn.NativeBase("NOBS", 3, 0)
    _play_to_hand(env)
    # two hand sorts (types 19, 20) are always legal in hand play with 2+ cards
    assert env.step_entry(19) == (False, False, None)
    assert env.step_entry(20) == (False, True, None)
    assert env.step_count == 3


def _fx_files():
    d = Path(os.environ.get("NOBS_FX_DIR", Path.home() / "jru/native_obs/data/fx1"))
    return sorted(d.glob("*.jsonl.gz")) if d.is_dir() else []


#: jackdaw >= 1.3.0's player view changed two v1 card-row features, so the 0.2.3 fixtures differ there by design
#: (upgrade 17 Dec 2026, notes/decisions/upstream/jackdaw_130/repin.md): times played (column 11) on every row, and a
#: Stone card's rank, suit, rank chips and face flag (columns 0, 1, 2, 8). The Rust test base_fixtures scopes the same.
JACKDAW_130 = tuple(int(x) for x in version("jackdaw").split("+")[0].split(".")[:2]) >= (1, 3)
CARD_AREA = {"hand_card": "hand", "pack_card": "pack_cards"}


def _without_130_changes(rows: np.ndarray, cards: list) -> np.ndarray:
    out = rows.copy()
    out[:, 11] = 0
    for i, c in enumerate(cards[: len(out)]):
        if c["center"] == "m_stone":
            out[i, [0, 1, 2, 8]] = 0
    return out


@pytest.mark.skipif(not _fx_files(), reason="no fixture files")
def test_fixture_base_keys_via_python():
    """A-fixture through the Python binding on a sample (the full check is the Rust test base_fixtures)."""
    env = bn.NativeBase("NOBS", 600, 0)
    n = 0
    for path in _fx_files():
        with gzip.open(path, "rt") as f:
            f.readline()
            for i, line in enumerate(f):
                if i % 25:
                    continue
                r = json.loads(line)
                env.set_from_snapshot(r["fx"]["snap"])
                ours = bn.as_arrays(env.obs(), bn.BASE_SHAPES)
                areas = json.loads(r["fx"]["snap"])["areas"]
                for key in ("hand_card", "joker", "consumable", "shop_item", "pack_card", "entity_counts"):
                    dt, shape, b64 = r["raw"][key]
                    rec = np.frombuffer(base64.b64decode(b64), dtype=dt).reshape(shape)
                    got = ours[key]
                    if JACKDAW_130 and key in CARD_AREA:
                        got = _without_130_changes(got, areas[CARD_AREA[key]])
                        rec = _without_130_changes(rec, areas[CARD_AREA[key]])
                    assert got.tobytes() == rec.tobytes(), (path.name, r["k"], r["t"], key)
                n += 1
    assert n > 0


def test_native_env_full_stack_status():
    """Until piece E lands, the full stack refuses to reset (no table): it never hands out an observation built
    on a missing piece."""
    from native_env import STUB_PIECES, make_native_env
    env = make_native_env(seed_prefix="NOBS")
    if "E" in STUB_PIECES:
        with pytest.raises(bn.UnsupportedError):
            env.reset(seed=785001)
