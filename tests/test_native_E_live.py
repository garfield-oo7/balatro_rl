"""Piece E (native action table) on the live path: `balatro_native.NativeEnv` against the Python stack
(`evaluate.make_env`, run07 and run10), stepped side by side from live resets (no snapshot import).

After every reset and step: the action table (`table_tuples()` vs CompatGymEnv's `_action_table`), RunWrapper's
`action_masks()`, the table RNG's full PCG64 state (incl. the buffered u32), the game seed and the state hash. The
sequence is training's: a seeded reset, then unseeded resets that keep the RNG, then a reseed. The driver picks
uniformly over the mask with its own `default_rng`. Pieces B, C, D and O may still be stubs: their outputs are not
compared here. Seeds 785301-785399.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

bn = pytest.importorskip("balatro_native")
pytest.importorskip("jackdaw._core")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

CFG = {"run07": dict(honest_menu=True), "run10": dict(honest_menu=True, discard_menu=True, actions=640)}
STEPS_PER_EPISODE = 120


def _tuples(table) -> list:
    out = []
    for fa in table:
        ct = fa.card_target
        out.append((int(fa.action_type), None if fa.entity_target is None else int(fa.entity_target),
                    None if ct is None else [int(i) for i in ct]))
    return out


def _rng_tuple(g: np.random.Generator) -> tuple:
    st = g.bit_generator.state
    return (st["state"]["state"], st["state"]["inc"], bool(st["has_uint32"]), st["uinteger"])


def _run(name: str, driver, seeds, steps: int) -> dict:
    """Step the Python stack and NativeEnv side by side; `driver(obs, mask)` picks from the Python observation."""
    from balatro_wrappers import run_wrapper_of
    from evaluate import make_env

    import rust_score as rs
    rs.set_rng_mode("copy")
    py = make_env(seed_prefix="NOBSE", **CFG[name])              # sets the process-wide action space for this run
    rw = run_wrapper_of(py)
    base = rw.env
    a = int(py.action_space.n)
    nat = bn.NativeEnv("NOBSE", a, 600, True, name == "run10", 6, 0)
    stats = {"points": 0, "rng_moves": 0, "bell": 0, "overflow": 0}

    def compare(where: str, done: bool) -> np.ndarray:
        nt = [(t, e, None if c is None else list(c)) for t, e, c in nat.table_tuples()]
        assert nt == _tuples(base._action_table), f"{where}: table"  # noqa: SLF001
        assert nat.np_rng_state == _rng_tuple(base._np_rng), f"{where}: RNG"  # noqa: SLF001
        assert nat.state_hash() == base.live_game._g.state_hash(), f"{where}: state"  # noqa: SLF001
        mask = py.action_masks()
        nmask = np.frombuffer(nat.action_masks(), dtype=np.uint8).astype(bool)
        if not done:
            assert np.array_equal(nmask, mask), f"{where}: wrapper mask"
            stats["bell"] += base.last_mask.forced_card is not None
            stats["overflow"] += len(nt) == a
        stats["points"] += 1
        return mask

    for seed in seeds:
        obs, _i = py.reset(seed=seed)
        nat.reset(seed)
        mask = compare(f"{name} reset({seed})", False)
        for t in range(steps):
            act = driver(obs, mask)
            rng_before = _rng_tuple(base._np_rng)  # noqa: SLF001
            obs, _r, term, trunc, _i = py.step(act)
            _no, _nr, nterm, ntrunc, _ni = nat.step(act)
            assert (nterm, ntrunc) == (term, trunc), f"{name} {seed} t={t}: term/trunc"
            stats["rng_moves"] += _rng_tuple(base._np_rng) != rng_before  # noqa: SLF001 (a step that drew)
            mask = compare(f"{name} {seed} t={t}", term or trunc)
            if term or trunc:
                break
    print(name, stats)  # noqa: T201
    return stats


@pytest.mark.parametrize("name", ["run07", "run10"])
def test_live_table_mask_rng(name):
    drv = np.random.default_rng(785399)
    seeds = (785301, None, None, None, 785302, None, None, None, 785303, None, None, 785304, None, None)
    stats = _run(name, lambda _obs, mask: int(drv.choice(np.flatnonzero(mask))), seeds, STEPS_PER_EPISODE)
    assert stats["points"] > 100


@pytest.mark.parametrize("name", ["run07", "run10"])
def test_live_checkpoint_driver(name):
    """A trained policy reaches 9+ card hands and table overflows (RNG draws on the live path). The checkpoint acts on
    the Python observation; both envs take the same index (their tables are compared equal first).
    NOBS_E_CKPT_DIR holds run07_s1_final.zip and run10_s1_final.zip."""
    import os
    ck = os.environ.get("NOBS_E_CKPT_DIR")
    if not ck:
        pytest.skip("NOBS_E_CKPT_DIR not set")
    torch = pytest.importorskip("torch")
    from sb3_contrib import MaskablePPO
    torch.set_num_threads(1)
    model = MaskablePPO.load(str(Path(ck) / f"{name}_s1_final.zip"), device="cpu")

    def driver(obs, mask):
        a, _ = model.predict(obs, action_masks=mask, deterministic=True)
        return int(a)
    stats = _run(name, driver, (785311, None, 785312, None, 785001, None, 785002, 785003, None), 600)
    assert stats["rng_moves"] > 0
