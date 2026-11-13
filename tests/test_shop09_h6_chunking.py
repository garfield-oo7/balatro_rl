"""shop09 H6 across chunking and per-game resume (plan `notes/decisions/shop09_plan.md` section 4 H6; blast decision 2).

The panel (`scripts/rust_shop_panel.py` run_job) plays its seeds in order on one env per job; `--chunks` splits a seed
range and a resumed job skips the seeds already recorded, so a game can be the first on its env or come after other
games. On obs v2 the game must not depend on that: a game played alone (fresh env, reset(seed=d)) equals the same game
played after other games on the same env, at every observation: every observation key (bytes), the table, the mask,
the reward and end flags, and the table generator state (after the reset and after every step).

To keep this from passing vacuously (an 8-card table draws nothing from the generator, so a missing reseed would go
unseen), the earlier games and the target game install an oversized hand (11 cards) at their first hand-play decision
with the env's own generator, which draws from it; the earlier games must leave the generator off the S9 state before
the target's reset. The same install happens at the same point in both runs of the target game. v1 seeds the generator
from the deal at every reset, so it is chunking-invariant too and has no red evidence here.
Python route on the evaluation stack (with and without the panel's ExposureWrapper); native route when balatro_native
is importable (NativeEnv.inject_snapshot keeps the native generator). Deals 909750-909759 (prefix S9H, non-panel; the target is the first of 909750, 909753-909759 that reaches a shop)."""
from __future__ import annotations

import functools
import hashlib
import json

import numpy as np
import pytest

pytest.importorskip("jackdaw._core")

import shop09_support as S  # noqa: E402
from shop09_support import area  # noqa: E402

import public_view as pv  # noqa: E402

EARLIER, ABANDONED = 909751, 909752
CANDIDATES = (909750, *range(909753, 909760))    # the target: the first that reaches a shop and lasts 20 observations
CAP = 600


def _obs_digest(obs: dict) -> dict:
    return {k: (np.asarray(v).dtype.str, np.asarray(v).shape, hashlib.sha256(np.asarray(v).tobytes()).hexdigest())
            for k, v in sorted(obs.items())}


def _grow(text: str) -> str:
    d = json.loads(text)
    deck, hand = area(d, "deck"), area(d, "hand")
    hand.extend(deck[:3])
    del deck[:3]
    return json.dumps(d)


class PyAdapter:
    def __init__(self, exposure: bool):
        self.r = S.PyRoute("v2")
        self.top = self.r.env
        if exposure:
            from obs_exposure import ExposureWrapper
            self.top = ExposureWrapper(self.r.env)

    def reset(self, deal):
        return self.top.reset(seed=deal)[0]

    def step(self, a):
        return self.top.step(a)

    def table(self):
        return self.r.table()

    def mask(self):
        return np.asarray(self.top.action_masks(), dtype=bool)

    def rng(self):
        return S.rng_state_py(self.r.base._np_rng)  # noqa: SLF001

    def phase(self):
        return str(self.r.game.phase)

    def grow(self):
        return self.r.inject(_grow(json.dumps(self.r.snap())), table_seed=None)


class NatAdapter:
    def __init__(self):
        from native_env import make_native_env
        self.ne = make_native_env(seed_prefix=S.PREFIX, **S.FLAGS, obs_version="v2")

    def reset(self, deal):
        return self.ne.reset(seed=deal)[0]

    def step(self, a):
        return self.ne.step(a)

    def table(self):
        return [[int(t), None if e is None else int(e), None if c is None else [int(i) for i in c]]
                for t, e, c in self.ne.table_tuples()]

    def mask(self):
        return np.asarray(self.ne.action_masks(), dtype=bool)

    def rng(self):
        return tuple(self.ne.native.np_rng_state)

    def phase(self):
        return str(self.ne.native.phase)

    def grow(self):
        return self.ne.inject_snapshot(_grow(self.ne.native.snapshot()))


def play(ad, deal: int, steps: int = CAP, grow: bool = True) -> list:
    """One game from reset(seed=deal): S.menu_driver with default_rng(deal); at the first hand-play decision the
    hand is grown to 11 cards with the env's own generator. Returns one record per observation."""
    obs = ad.reset(deal)
    recs = [("reset", _obs_digest(obs), ad.table(), ad.mask().tobytes(), ad.rng())]
    rng = np.random.default_rng(deal)
    grown = not grow
    for _ in range(steps):
        if not grown and "selecting_hand" in ad.phase():
            obs = ad.grow()
            grown = True
            recs.append(("grow", _obs_digest(obs), ad.table(), ad.mask().tobytes(), ad.rng()))
        m = ad.mask()
        if not m.any():
            break
        a = S.menu_driver(rng, m, ad.table(), obs)
        obs, rew, term, trunc, _info = ad.step(a)
        recs.append((a, repr(float(rew)), bool(term), bool(trunc), ad.phase(), _obs_digest(obs), ad.table(),
                     ad.mask().tobytes(), ad.rng()))
        if term or trunc:
            break
    return recs


def _s9() -> tuple:
    return S.rng_state_of_seed(pv.S9_SEED)


@functools.lru_cache(maxsize=1)
def target() -> int:
    for d in CANDIDATES:
        recs = play(PyAdapter(False), d)
        if len(recs) >= 20 and any(r[4] == "shop" for r in recs[1:] if r[0] != "grow"):
            return d
    raise LookupError("no target deal reaches a shop")


def check_chunking(make) -> dict:
    tgt = target()
    alone = play(make(), tgt)
    assert alone[0][-1] == _s9()
    assert any(r[-1] != _s9() for r in alone), "the target game never drew from the generator"
    assert alone[-1][2] or alone[-1][3], "the target game did not end"
    env = make()
    first = play(env, EARLIER)                                 # a whole earlier game
    assert first[-1][-1] != _s9(), "the earlier game left the generator on S9"
    chained = play(env, tgt)
    assert len(chained) == len(alone)
    for t, (x, y) in enumerate(zip(alone, chained)):
        assert x == y, f"step {t}: the target game differs after an earlier game"
    env = make()                                               # per-game resume after a game abandoned mid-way
    part = play(env, ABANDONED, steps=12)
    assert part[-1][-1] != _s9()
    resumed = play(env, tgt)
    assert resumed == alone, "the target game differs after an abandoned game"
    return {"target": tgt, "steps": len(alone), "earlier": len(first), "abandoned": len(part)}


@pytest.mark.parametrize("exposure", [False, True], ids=["plain", "exposure_wrapper"])
def test_h6_chunking_python(exposure):
    print("python", check_chunking(lambda: PyAdapter(exposure)))


def test_h6_chunking_native():
    pytest.importorskip("balatro_native")
    print("native", check_chunking(NatAdapter))
