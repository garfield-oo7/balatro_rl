"""Stage 1 council round 1, Sol objection 3: the G12-obs transferred-state reproducer (deeper tape 710035 b218_a640,
t=21 -> 22: Luchador sold at blind select after a beaten boss, The Hook).

42404f6 keeps the beaten boss until the next SelectBlind (game.py:179) and selling Luchador disables it (game.py:1382,
jokers.py:2279-2283): obs [123] = 1 at t=22 (the tape's own 42404f6 observation). Lua `Blind:defeat` resets the blind
(blind.lua:276-344, G12 a704f30), as Rust does (blind.rs:543-545), and Luchador acts only on a current Boss
(card.lua:2355-2359): [123] = 0.

conv(S_21) (the walk sidecar's converted 42404f6 state) still carries 42404f6's timing in two fields that Rust has
already changed by blind select. This test normalizes exactly those two, test-local, each a Stage 0 convention
(stage0/conv_classes, classes B and C; obs_compat's docstring has the same lines):
  * class B, `blind`: 42404f6 keeps the defeated blind until SelectBlind (game.py:179); Rust empties it at defeat
    (blind.rs:543-545). Set to Rust's empty blind (a new run's blind-select `blind`, which equals the native Rust
    state's at t=21: checked below).
  * class C, `game.chips`: 42404f6 resets the round's chips at SelectBlind (game.py:180); Rust at cash out
    (shop.rs:33). Set to 0.
Nothing else is changed. The audit: the normalized state agrees with the native Rust replay's state at t=21 on every
path outside IGNORE and the known timing conventions (matched_diff is empty), and the full residual difference is
listed with each path's convention. Without the normalization the transfer is invalid: Rust disables the stale boss,
sees the chips (1,100 of 600) beat it and ends the round (control a). Keeping the stale boss and normalizing only the
chips (control b) shows that Rust's Luchador disables a boss that is still there: the emptied blind alone makes [123] 0.
Data: JRU_TESTDATA/deep_tapes (the deeper set, stage1/classify)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_support as S  # noqa: E402
import balatro_wrappers as bw  # noqa: E402
import canon  # noqa: E402

DEEP = os.path.join(S.TESTDATA, "deep_tapes")
TAPE, WALK = os.path.join(DEEP, "p1_710035_b218_a640.jsonl.gz"), os.path.join(DEEP, "w710035_b218_a640.jsonl.gz")
T = 21
pytestmark = pytest.mark.skipif(not (os.path.exists(TAPE) and os.path.exists(WALK)), reason=f"no deeper tapes in {DEEP}")
# The residual difference between the normalized conv(S_21) and the native Rust state at t=21, path by path, with the
# convention that covers it (IGNORE / BS_IGNORE / KNOWN_TIMING in test_rs_support; stage0 conv_classes).
RESIDUAL = {
    r"\$\.areas\.deck\[\d+\]\.costs\.(cost|sell_cost)": "IGNORE A6/K: playing-card costs",
    r"\$\.current_round\.(hands_left|discards_left)": "H: Rust refills at cash out, 42404f6 at SelectBlind (BS_IGNORE)",
    r"\$\.current_round\.most_played_poker_hand": "KNOWN_TIMING: round-start current_round fields",
    r"\$\.game\.orbital_choices\.\d+": "IGNORE A4: orbital choices",
    r"\$\.rng\.streams\.\w+": "KNOWN_TIMING rng: the stream table",
    r"\$\.sim\.last_blind_was_boss": "KNOWN_TIMING: Rust-only bookkeeping",
}


@pytest.fixture(scope="module")
def case():
    from jackdaw.core import Game
    rows = list(S.lines(TAPE))
    head, steps = rows[0], {r["t"]: r for r in rows if "t" in r}
    walk = {w["t"]: w for w in S.lines(WALK)}
    env = bw.RunWrapper(bw.make_base_env(full_combos=head["full_combos"], actions=head["actions"]))
    env.reset(seed=head["seed"])
    for t in range(T):
        env.step(steps[t]["action"])
    native = env.unwrapped.live_game.to_dict()
    native_tab = [S.fa(a) for a in env.action_table]
    obs22, *_ = env.step(steps[T]["action"])
    out = {"head": head, "steps": steps, "walk": walk, "native": native, "native_tab": native_tab,
           "native_obs22": obs22["global"].copy(), "native_phase22": env._phase(),  # noqa: SLF001
           "empty_blind": Game.new(seed="FIXR1_G12").to_dict()["blind"]}
    bw.make_base_env()
    return out


def normalized(case, blind=True, chips=True) -> dict:
    d = S.game_from_snap(case["walk"][T]["snap"]).to_dict()
    if blind:
        d["blind"] = dict(case["empty_blind"])          # class B
    if chips:
        d["game"]["chips"] = 0                          # class C
    return d


def sell_luchador(case, d: dict):
    from jackdaw.core import Game
    env = bw.RunWrapper(bw.make_base_env(full_combos=case["head"]["full_combos"], actions=case["head"]["actions"]))
    env.reset(seed=711004)
    S.install_game(env, Game.from_dict(d))
    tab = [S.fa(a) for a in env.action_table]
    a = case["steps"][T]["action"]
    assert tab == case["steps"][T]["table"] and env.action_table[a].action_type == 9      # SellJoker 3: Luchador
    assert env.unwrapped.live_game.jokers[3].key == "j_luchador"
    obs, *_ = env.step(a)
    res = {"phase": env._phase(), "blind": env.unwrapped.live_game.to_dict()["blind"],  # noqa: SLF001
           "g": obs["global"].copy()}
    bw.make_base_env()
    return res


def test_42404f6_disables_the_stale_boss(case):
    """The tape's own 42404f6 observations: [123] 0 at t=21, 1 at t=22, both at blind select."""
    s = case["steps"]
    assert case["walk"][T]["snap"]["blind"]["key"] == "bl_hook" and case["walk"][T]["action"] == ["SellCard", "jokers", 3]
    assert (s[T]["phase"], s[T + 1]["phase"]) == ("blind_select", "blind_select")
    assert (s[T]["obs"]["global"][123], s[T + 1]["obs"]["global"][123]) == (0.0, 1.0)


def test_normalization_audit(case):
    """The normalization changes `blind` and `game.chips` only; the normalized state then agrees with the native Rust
    state at t=21 outside the conventions, and every residual path is a named convention."""
    import re
    raw, d = S.game_from_snap(case["walk"][T]["snap"]).to_dict(), normalized(case)
    changed = {ln.partition(": ")[0] for ln in canon.diff(raw, d, limit=1000)}
    assert changed and all(k.startswith("$.blind.") or k == "$.game.chips" for k in changed), changed
    assert case["empty_blind"] == case["native"]["blind"]                     # Rust's empty blind at blind select
    assert case["native"]["game"]["chips"] == 0
    assert S.matched_diff(case["walk"][T]["snap"], case["native"]) == {}      # 42404f6 vs native Rust at t=21
    assert S.matched_diff(d, case["native"]) == {}
    residual = [ln.partition(": ")[0] for ln in canon.diff(S.norm_ids(d), S.norm_ids(case["native"]), limit=10000)]
    assert residual and all(any(re.fullmatch(p, k) for p in RESIDUAL) for k in residual), \
        [k for k in residual if not any(re.fullmatch(p, k) for p in RESIDUAL)]
    assert case["native_tab"] == case["steps"][T]["table"]


def test_rust_on_the_normalized_transfer(case):
    """The claim: on the normalized transferred state Rust stays at blind select, has no blind to disable, and writes
    [123] 0 where 42404f6 writes 1. The native Rust replay agrees ([123] 0, blind select)."""
    r = sell_luchador(case, normalized(case))
    assert r["phase"] == "blind_select" and r["blind"]["key"] == "" and r["blind"]["disabled"] is False
    assert r["g"][123] == 0.0 and case["steps"][T + 1]["obs"]["global"][123] == 1.0
    assert case["native_phase22"] == "blind_select" and case["native_obs22"][123] == 0.0
    py22 = np.asarray(case["steps"][T + 1]["obs"]["global"], dtype=np.float32)
    native_cols = sorted(np.flatnonzero(py22 != case["native_obs22"]).tolist())
    assert native_cols == [123], native_cols          # native: the layer rebuilds the B/C/H columns, [123] stays Rust's
    # The installed state passes through the layer (no native round end yet, obs_compat docstring), so the class B and
    # C columns are Rust's own there: [18] blind chips, [122] boss, [124] blind mult (B), [19] chips (C), [20] chips /
    # blind (B, C). In native play the layer rebuilds them from its record (above); [123] is the only column the
    # layer passes through on purpose.
    transfer_cols = sorted(np.flatnonzero(py22 != r["g"]).tolist())
    assert transfer_cols == [18, 19, 20, 122, 123, 124], transfer_cols


def test_control_without_normalization_ends_the_round(case):
    """Control a: the raw conv(S_21) (stale boss, 1,100 chips) is an invalid transfer: Rust's Luchador disables the
    stale Hook, the chips beat its 600 and the round ends (round_eval), as the classify report found."""
    r = sell_luchador(case, normalized(case, blind=False, chips=False))
    assert r["phase"] == "round_eval"


def test_control_stale_boss_kept_is_disabled_by_rust(case):
    """Control b: only class C normalized, the stale Hook kept. Rust's Luchador disables it ([123] 1, blind select),
    so the difference in the claim comes from class B alone (the blind Rust emptied at defeat)."""
    r = sell_luchador(case, normalized(case, blind=False, chips=True))
    assert r["phase"] == "blind_select" and r["blind"]["key"] == "bl_hook" and r["blind"]["disabled"] is True
    assert r["g"][123] == 1.0
