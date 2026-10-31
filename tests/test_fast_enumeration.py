"""install_fast_enumeration (balatro_wrappers) must never change jackdaw's action table, on any pinned jackdaw.

jackdaw 42404f6 changed `_card_combos` to (legal tuple, first, stop, required) and caches the card actions itself
(upstream PR #27); the 3-argument replacement written for ca0c061 then raised TypeError on the first PlayHand
table. Same seeds and same random actions, with the patch installed and with jackdaw's own functions: the tables
must agree entry for entry at every step, with the full 218-combo budget and the legacy 200-combo dropout."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import balatro_wrappers as bw  # noqa: E402

_jw = bw._jw  # noqa: SLF001


def _tables(full_combos: bool, seed: int, steps: int) -> list[list[tuple]]:
    env = bw.make_base_env(seed_prefix="TEST", full_combos=full_combos)
    cached = getattr(_jw, "_cached_card_actions", None)  # 42404f6+: a warm cache would skip a bad _card_combos
    if cached is not None:
        cached.cache_clear()
    rng = np.random.default_rng(seed)
    env.reset(seed=seed)
    out = []
    for _ in range(steps):
        table = env._action_table  # noqa: SLF001
        out.append([(a.action_type, a.card_target, a.entity_target) for a in table])
        _, _, term, trunc, _ = env.step(int(rng.integers(len(table))))
        if term or trunc:
            env.reset(seed=int(rng.integers(1, 10_000)))
    return out


@pytest.mark.parametrize("full_combos", [True, False])
def test_patched_enumeration_gives_jackdaws_own_table(monkeypatch, full_combos):
    monkeypatch.setenv("BALATRO_FAST_ENUM", "1")
    patched = _tables(full_combos, seed=7, steps=300)
    assert any(len(t) >= 400 for t in patched)              # card-select tables were built (8-card hands)
    monkeypatch.setenv("BALATRO_FAST_ENUM", "0")
    monkeypatch.setattr(_jw, "_card_combos", bw._orig_card_combos)  # noqa: SLF001
    monkeypatch.setattr(_jw, "FactoredAction", bw._orig_factored_action)  # noqa: SLF001
    assert patched == _tables(full_combos, seed=7, steps=300)


def test_patch_is_not_installed_where_jackdaw_caches_itself(monkeypatch):
    """On 42404f6 and later the patch must be absent, not merely harmless: its 3-argument _card_combos is wrong there."""
    if not hasattr(_jw, "_cached_card_actions"):
        pytest.skip("this jackdaw (ca0c061) has no own cache; the patch is meant to be installed")
    monkeypatch.setenv("BALATRO_FAST_ENUM", "1")
    monkeypatch.setattr(_jw, "_card_combos", bw._orig_card_combos)  # noqa: SLF001
    monkeypatch.setattr(_jw, "FactoredAction", bw._orig_factored_action)  # noqa: SLF001
    bw.install_fast_enumeration()
    assert _jw._card_combos is bw._orig_card_combos  # noqa: SLF001
    assert _jw.FactoredAction is bw._orig_factored_action
