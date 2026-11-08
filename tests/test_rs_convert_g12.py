"""Stage 2 step 1: G12-obs with the final converter and no test-local normalisation (Stage 1 council round 1, Sol
objection 3; tests/test_rs_g12_obs.py is the Stage 1 version, which normalises classes B and C in the test).

Tape: the deeper 710035 b218_a640 (Stage 1 deep_tapes), t=21 -> 22: Luchador sold at blind select after a beaten boss
(The Hook). conv(S_21) is the Stage 2 re-export (classes_p1/w710035_b218_a640.jsonl.gz, gen_classes.py: the run
replayed from reset by 42404f6's engine step, converted with every mapping and the history). The converter's class B
mapping (empty blind outside a round) and class C (chips 0) now do what test_rs_g12_obs.py did by hand."""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_support as S  # noqa: E402
import balatro_wrappers as bw  # noqa: E402
import canon  # noqa: E402

DATA = os.environ.get("JRU_S2DATA", "/tmp/jru/stage2_testdata")
REEXPORT = os.path.join(DATA, "classes_p1", "w710035_b218_a640.jsonl.gz")
DEEP = os.path.join(S.TESTDATA, "deep_tapes")
TAPE, WALK = os.path.join(DEEP, "p1_710035_b218_a640.jsonl.gz"), os.path.join(DEEP, "w710035_b218_a640.jsonl.gz")
T = 21
pytestmark = pytest.mark.skipif(not all(map(os.path.exists, (REEXPORT, TAPE, WALK))),
                                reason="needs the Stage 2 re-export (stage2/build/gen_classes.py) and the deeper tapes")
# Residual between the Stage 2 conv(S_21) and the native Rust state at t=21: the conventions the converter keeps as
# 42404f6 writes them (test_rs_convert.RESIDUAL; IGNORE in test_rs_support) and the rng stream table, which the native
# run advanced differently (KNOWN_TIMING rng). No blind, chips, hands or discards path is left.
RESIDUAL = {
    r"\$\.areas\.deck\[\d+\]\.costs\.(cost|sell_cost)": "A6/K: playing-card costs (no reader)",
    r"\$\.game\.orbital_choices\.\d+": "A4: orbital choices (G40)",
    r"\$\.rng\.streams\.\w+": "KNOWN_TIMING rng: the stream table",
}


@pytest.fixture(scope="module")
def case():
    from jackdaw.core import Game
    rows = list(S.lines(TAPE))
    head, steps = rows[0], {r["t"]: r for r in rows if "t" in r}
    new = {r["t"]: r for r in S.lines(REEXPORT) if "t" in r}
    old = {w["t"]: w for w in S.lines(WALK)}
    env = bw.RunWrapper(bw.make_base_env(full_combos=head["full_combos"], actions=head["actions"]))
    env.reset(seed=head["seed"])
    for t in range(T):
        env.step(steps[t]["action"])
    native = env.unwrapped.live_game.to_dict()
    obs22, *_ = env.step(steps[T]["action"])
    out = {"head": head, "steps": steps, "new": new, "old": old, "native": native,
           "native_obs22": obs22["global"].copy(), "native_phase22": env._phase(),  # noqa: SLF001
           "game_cls": Game}
    bw.make_base_env()
    return out


def sell_luchador(case, snap: dict):
    from jackdaw.core import Game
    env = bw.RunWrapper(bw.make_base_env(full_combos=case["head"]["full_combos"], actions=case["head"]["actions"]))
    env.reset(seed=711004)
    S.install_game(env, Game.from_dict(canon.from_json_compatible(snap)))
    a = case["steps"][T]["action"]
    assert [S.fa(x) for x in env.action_table] == case["steps"][T]["table"] and env.action_table[a].action_type == 9
    assert env.unwrapped.live_game.jokers[3].key == "j_luchador"
    obs, *_ = env.step(a)
    res = {"phase": env._phase(), "blind": env.unwrapped.live_game.to_dict()["blind"], "g": obs["global"].copy()}  # noqa: SLF001
    bw.make_base_env()
    return res


def test_reexport_is_the_same_state_as_the_tape(case):
    """The re-export's row 21 is the tape's state: the same action, and the prototype's snapshot of it (the sidecar)
    equals it with every Stage 2 mapping undone except where a mapping writes (checked in gen_classes.py: drift 0)."""
    r = case["new"][T]
    assert r["action"] == case["old"][T]["action"] == ["SellCard", "jokers", 3] and r["drift"] is False
    assert case["old"][T]["snap"]["blind"]["key"] == "bl_hook"                     # the prototype kept the stale boss


def test_converted_state_equals_native_rust(case):
    """No normalisation: the Stage 2 conv(S_21) agrees with the native Rust state at t=21 on every path outside the
    listed conventions; the blind is Rust's empty blind and the chips 0 (classes B and C, from the converter)."""
    new = case["new"][T]["snap"]
    assert new["blind"] == case["native"]["blind"] and new["blind"]["key"] == ""
    assert new["game"]["chips"] == 0 == case["native"]["game"]["chips"]
    assert S.matched_diff(new, case["native"]) == {}
    residual = [ln.partition(": ")[0] for ln in canon.diff(S.norm_ids(new), S.norm_ids(case["native"]), limit=10000)]
    bad = [k for k in residual if not any(re.fullmatch(p, k) for p in RESIDUAL)]
    assert bad == [], bad
    assert not any(k.startswith(("$.blind", "$.game.chips", "$.current_round")) for k in residual)


def test_rust_on_the_transfer(case):
    """The G12-obs claim on the plain transfer: Rust stays at blind select with no blind to disable and writes [123] 0
    where 42404f6 writes 1; the native Rust replay agrees."""
    r = sell_luchador(case, case["new"][T]["snap"])
    assert r["phase"] == "blind_select" and r["blind"]["key"] == "" and r["blind"]["disabled"] is False
    assert r["g"][123] == 0.0 and case["steps"][T + 1]["obs"]["global"][123] == 1.0
    assert case["native_phase22"] == "blind_select" and case["native_obs22"][123] == 0.0
    py22 = np.asarray(case["steps"][T + 1]["obs"]["global"], dtype=np.float32)
    assert sorted(np.flatnonzero(py22 != case["native_obs22"]).tolist()) == [123]   # native: the layer rebuilds B/C/H
    # As in test_rs_g12_obs, the installed state passes through obs_compat's layer (no native round end yet), so the
    # timing columns are Rust's own: [18], [20], [122], [124] (B), [19], [20] (C), and now also [13], [14] (H: the
    # converter writes Rust's cash-out refill, which test_rs_g12_obs's normalisation left at 42404f6's value).
    assert sorted(np.flatnonzero(py22 != r["g"]).tolist()) == [13, 14, 18, 19, 20, 122, 123, 124]


def test_control_prototype_snapshot_ends_the_round(case):
    """Control a: the prototype's conv(S_21) (stale Hook, 1,100 chips) ends the round on Rust."""
    assert sell_luchador(case, case["old"][T]["snap"])["phase"] == "round_eval"


def test_control_class_b_off_keeps_the_stale_boss(case):
    """Control b: the Stage 2 converter with class B off (stale Hook kept, chips 0): Rust's Luchador disables it."""
    r = sell_luchador(case, case["new"][T]["off"]["B"])
    assert r["phase"] == "blind_select" and r["blind"]["key"] == "bl_hook" and r["blind"]["disabled"] is True
    assert r["g"][123] == 1.0
