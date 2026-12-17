"""Piece E (native action table): injected branches the natural fixtures miss (Aura, Cerulean Bell, the idle-only
fallback, Bell with a 9+ card hand and a whole-table overflow), recorded from the Python stack.

Each case starts from a seeded reset, plays to a state with the engine's own actions, then edits the live game with
jackdaw's debug setters (`apply_setup` force_boss, `debug_add`, `debug_set`, `debug_set_hand`). The table is then
built by the real Python code: `CompatGymEnv._enumerate_actions` on the env_view mask (vanilla, free moves), with the
table RNG set to `default_rng(rng_seed)`, and the mask by the real `RunWrapper.action_masks()`.

Run as a script to write the reference that the Rust test `native/crates/balatro_native/tests/E_inject.rs` replays:
    python tests/test_native_E_inject.py native/crates/balatro_native/tests/data/E_inject.json
As a pytest it rebuilds the cases and checks that the committed reference is current and that every case exercises
the branch it names. Seeds: 785201-785299 (the native-obs range).
"""
from __future__ import annotations

import functools
import json
import sys
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "native/crates/balatro_native/tests/data/E_inject.json"
sys.path.insert(0, str(ROOT / "scripts"))

IDLE = {15, 16, 17, 18, 19, 20}


def _imports():
    pytest.importorskip("jackdaw._core")
    from jackdaw.env.balatro_env import _action_mask_to_game, _rust_view

    import balatro_wrappers as bw
    return bw, _rust_view, _action_mask_to_game


def fa_tuple(fa) -> list:
    ct = getattr(fa, "card_target", None)
    return [int(fa.action_type), None if fa.entity_target is None else int(fa.entity_target),
            None if ct is None else [int(i) for i in ct]]


def _step_type(env, base, t: int) -> None:
    """Take the first table entry of type t through the whole wrapper stack."""
    i = next(i for i, fa in enumerate(base._action_table) if int(fa.action_type) == t)  # noqa: SLF001
    _obs, _r, term, trunc, _info = env.step(i)
    assert not (term or trunc)


def _record(name: str, actions: int, seed: int, ops, rng_seed: int) -> dict:
    bw, _rust_view, _action_mask_to_game = _imports()
    env = bw.make_env(seed_prefix="NOBSE", actions=actions)       # RunWrapper(make_base_env(...)), mask_idle=True
    rw = bw.run_wrapper_of(env)
    base = rw.env
    env.reset(seed=seed)
    game = base.live_game
    for op in ops:
        kind = op[0]
        if kind == "boss":
            game._g.apply_setup(json.dumps({"op": "force_boss", "key": op[1]}))  # noqa: SLF001
        elif kind == "step":
            _step_type(env, base, op[1])
            game = base.live_game
        elif kind == "add":
            game._g.debug_add(op[1], None, op[2] if len(op) > 2 else None)  # noqa: SLF001
        elif kind == "set":
            game._g.debug_set(op[1], float(op[2]))  # noqa: SLF001
        elif kind == "hand_plus_deck":            # the hand plus the deck's last n cards (drawn from the end)
            hand = [c.sort_id for c in game.hand]
            deck = [c.sort_id for c in game.deck]
            game._g.debug_set_hand(hand + deck[-op[1]:][::-1])  # noqa: SLF001
        else:
            raise ValueError(op)
    # The table as CompatGymEnv builds it after a step: env_view (vanilla, free moves), then _enumerate_actions.
    base._np_rng = np.random.default_rng(rng_seed)  # noqa: SLF001
    before = base._np_rng.bit_generator.state  # noqa: SLF001
    base._hand_memo = None  # noqa: SLF001 (the hand changed under the memo)
    rw.cache.invalidate()
    _obs, mask, _st, _sp = _rust_view(game._g.env_view("vanilla", True))  # noqa: SLF001
    gmask = _action_mask_to_game(mask)
    import compat_env
    draws: list = []
    orig = compat_env._subsample

    def _counting(items, budget, rng):
        if len(items) > budget:
            draws.append([len(items), budget])
        return orig(items, budget, rng)
    compat_env._subsample = _counting
    try:
        base._action_table = base._enumerate_actions(gmask, {"game": game})  # noqa: SLF001 (sets last_mask)
    finally:
        compat_env._subsample = orig
    st = base._np_rng.bit_generator.state  # noqa: SLF001
    wm = rw.action_masks()
    table = [fa_tuple(fa) for fa in base._action_table]  # noqa: SLF001
    hand = game.hand
    return {
        "name": name,
        "actions": actions,
        "seed": seed,
        "ops": ops,
        "rng_seed": rng_seed,
        "phase": bw._phase_value(game.phase),
        "n_hand": len(hand),
        "hand_editions": [c.edition for c in hand],
        "consumables": [c.key for c in game.consumables],
        "rng_moved": st != before,
        "draws": draws,
        "snap": game._g.snapshot(),  # noqa: SLF001
        "table": table,
        "np_rng": [str(st["state"]["state"]), str(st["state"]["inc"]), int(st["has_uint32"]), int(st["uinteger"])],
        "forced_card": gmask.forced_card,
        "wrapper_mask": "".join("1" if b else "0" for b in wm),
    }


SB, BB, BOSS = "bl_small", "bl_big", "bl_final_bell"
# (name, actions, seed, ops, rng_seed): ops are applied in order on the live game.
CASES = [
    # Aura in the consumables while playing a hand, two hand cards given editions by debug_add (foil, holo).
    ("aura_hand", 500, 785201, [("step", 2), ("add", "c_aura"), ("add", "H_A", "foil"), ("add", "S_K", "holo")], 785201),
    # Aura and a targeting Tarot (The Magician, 1-2 cards) with a 10-card hand: per-type draws, targeting entries.
    ("aura_tarot_10cards", 640, 785202,
     [("step", 2), ("add", "c_aura"), ("add", "c_magician"), ("hand_plus_deck", 2)], 785202),
    # Cerulean Bell: the forced card filters PlayHand/Discard in RunWrapper's mask.
    ("bell", 500, 785203, [("boss", BOSS), ("step", 2)], 785203),
    # Bell with a 10-card hand and two targeting Tarots: per-type draws, then the whole table over 500.
    ("bell_10cards_overflow", 500, 785204,
     [("boss", BOSS), ("step", 2), ("add", "c_magician"), ("add", "c_lovers"), ("hand_plus_deck", 2)], 785204),
    # The Star (1-3 cards) with an 11-card hand: 11 + 55 + 165 = 231 combos, so a targeting draw between t=1's and the
    # whole table's (218 + 218 + 218 + idle > 500): every draw of the RNG order in one table.
    ("star_11cards_all_draws", 500, 785207, [("step", 2), ("add", "c_star"), ("hand_plus_deck", 3)], 785207),
    # The same at A = 640: 218 + 218 + 218 + 10 + 10 + 2 + 1 (SellConsumable) = 677 entries, so the whole-table draw at 640.
    ("star_11cards_640", 640, 785208, [("step", 2), ("add", "c_star"), ("hand_plus_deck", 3)], 785208),
    # No hands and no discards left: only the idle types remain, so RunWrapper restores the base mask.
    ("idle_only_fallback", 500, 785205, [("step", 2), ("set", "hands", 0), ("set", "discards", 0)], 785205),
    # The idle-only fallback under Cerulean Bell (the Bell filter runs after the fallback).
    ("idle_only_bell", 640, 785206, [("boss", BOSS), ("step", 2), ("set", "hands", 0), ("set", "discards", 0)], 785206),
]


@functools.lru_cache(maxsize=None)
def build() -> list[dict]:
    return [_record(*c) for c in CASES]


def _check_branches(recs: list[dict]) -> None:
    by = {r["name"]: r for r in recs}
    for r in recs:
        assert r["phase"] == "selecting_hand", (r["name"], r["phase"])
    aura = by["aura_hand"]
    assert "c_aura" in aura["consumables"] and any(e is not None for e in aura["hand_editions"])
    assert any(t == 11 and c is not None and len(c) == 1 for t, _e, c in aura["table"])
    a10 = by["aura_tarot_10cards"]
    assert a10["n_hand"] >= 9 and a10["rng_moved"]
    assert by["bell"]["forced_card"] is not None
    ov = by["bell_10cards_overflow"]
    assert ov["forced_card"] is not None and ov["n_hand"] >= 9 and ov["rng_moved"] and len(ov["table"]) == 500
    st = by["star_11cards_all_draws"]
    assert st["n_hand"] == 11 and len(st["table"]) == 500
    assert st["draws"] == [[1023, 218], [1023, 218], [231, 218], [st["draws"][3][0], 500]], st["draws"]
    s6 = by["star_11cards_640"]
    assert s6["draws"] == [[1023, 218], [1023, 218], [231, 218], [677, 640]] and len(s6["table"]) == 640, s6["draws"]
    for n in ("idle_only_fallback", "idle_only_bell"):
        r = by[n]
        assert r["table"] and all(t in IDLE for t, _e, _c in r["table"]), n
        assert r["wrapper_mask"][: len(r["table"])] == "1" * len(r["table"]), n
    assert by["idle_only_bell"]["forced_card"] is not None


def test_inject_branches():
    _check_branches(build())


@pytest.mark.parametrize("name", [c[0] for c in CASES])
def test_inject_reference_current(name):
    _imports()
    if name == "aura_hand" and tuple(int(x) for x in version("jackdaw").split("+")[0].split(".")[:2]) >= (1, 3):
        # The native table has the guard (table.rs; the Rust test E_inject replays this case and passes).
        pytest.skip("jackdaw >= 1.3.0: the Python lane offers Aura on editioned cards (compat_env.py:347 has no Aura "
                    "guard); Python lane retired (owner, 17 Dec 2026)")
    if not REF.exists():
        pytest.skip(f"no reference at {REF}; write it with: python {Path(__file__).name} {REF}")
    ref = {r["name"]: r for r in json.loads(REF.read_text())}
    assert list(ref) == [c[0] for c in CASES]
    a, b = ref[name], next(r for r in build() if r["name"] == name)
    for k in ("table", "np_rng", "forced_card", "wrapper_mask", "snap"):
        assert a[k] == b[k], (name, k)


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else REF
    recs = build()
    _check_branches(recs)
    out.write_text(json.dumps(recs))
    for r in recs:
        print(r["name"], r["phase"], "hand", r["n_hand"], "table", len(r["table"]), "forced", r["forced_card"],
              "draws", r["draws"], "editions", r["hand_editions"], "cons", r["consumables"])
