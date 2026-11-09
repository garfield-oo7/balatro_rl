"""Stage 2 decision 8, G40 (the Orbital Tag's hand): the NATIVE lockstep reproducer (jackdaw 0.2.3, py-rust023).

* Lua 1.0.1o: building the blind-select screen rolls each blind's Orbital hand once per ante, from the visible hands
  only (`create_UIBox_blind_choice`, functions/UI_definitions.lua:1506-1516: `if v.visible`, `pseudorandom_element(
  _poker_hands, pseudoseed('orbital'))`); the tag takes that hand (`Tag:set_ability`, tag.lua:104-112) and levels it
  by 3 when applied (tag.lua:191-197).
* Rust 0.2.3: `select.rs::blind_select_build` (lines 53-71: three 'orbital' rolls per ante over the visible hands in
  PAIRS_ORDER, stored in `game.orbital_choices`); the Orbital Tag levels that hand (tags.rs:167-170).
* 42404f6: the hand is rolled when the tag is applied, over every hand sorted by order, visible or not
  (engine/tags.py:231-240). Upstream G40 (02c7b2b, not an ancestor of 42404f6).

The transferred-state reproducer cannot exist (decision 8: the converter refuses that transfer, test_rs_rulefix_g40).
Here instead both engines play the same game from reset on the same game seed, as Stage 1's T did: the recorded
Stage 1 tape is replayed natively on the Rust env to row t, a blind select with the Orbital Tag on the blind on deck
(15 such rows in the three tape sets; the tapes' own policy never skipped there), and both engines then play
SkipBlind. 42404f6's side: stage2/build/g40_native_py.py (its own replay of the same tape and the same skip). Where
the states agree at t (13 of 15; the other 2 tapes diverged earlier by G50 / G38), Rust levels the hand it rolled at
the screen build and 42404f6 another one. Switched off: with 42404f6's hand written into Rust's `orbital_choices`
before the skip, Rust levels 42404f6's hand."""
from __future__ import annotations

import gzip
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_support as S  # noqa: E402
import balatro_wrappers as bw  # noqa: E402

DATA = os.environ.get("JRU_S9G40", "/tmp/jru/stage2_910/rf/g40_native.jsonl.gz")
pytestmark = pytest.mark.skipif(not os.path.exists(DATA), reason=f"{DATA} missing (stage2/build/g40_native_py.py)")
SKIP_TYPE = 3          # ActionType.SkipBlind


def recs():
    with gzip.open(DATA, "rt") as f:
        return [json.loads(ln) for ln in f]


def to_row(r):
    """The Rust env replayed natively from reset on the tape's game seed to row t."""
    rows = list(S.lines(os.path.join(S.TESTDATA, r["dir"], f"p1_{r['name']}.jsonl.gz")))
    head, steps = rows[0], {x["t"]: x for x in rows if "t" in x}
    assert head["seed"] == r["seed"] and not (r["seed"] in S.PANEL or r["seed"] in S.PILOT)
    env = bw.RunWrapper(bw.make_base_env(full_combos=head["full_combos"], actions=head["actions"]))
    env.reset(seed=head["seed"])
    for t in range(r["t"]):
        env.step(steps[t]["action"])
    return env


def skip(env):
    idx = [i for i, a in enumerate(env.action_table) if int(a.action_type) == SKIP_TYPE]
    assert len(idx) == 1 and env.action_masks()[idx[0]]
    before = {h: v["level"] for h, v in env.unwrapped.live_game.to_dict()["hands"].items()}
    env.step(idx[0])
    after = {h: v["level"] for h, v in env.unwrapped.live_game.to_dict()["hands"].items()}
    return sorted(h for h in after if after[h] != before[h]), after


def test_same_seed_both_engines_skip_and_level_different_hands():
    rs = recs()
    assert len(rs) == 15 and all(r["tape_action"] != ["SkipBlind"] for r in rs)
    matched = differ = 0
    for r in rs:
        env = to_row(r)
        live = env.unwrapped.live_game.to_dict()
        if S.matched_diff(r["pre"], live):
            bw.make_base_env()
            continue                                          # diverged earlier (classified Stage 1 events)
        matched += 1
        choice = live["game"]["orbital_choices"][str(r["ante"])][r["slot"]]
        assert live["hands"][choice]["visible"]                # Rust (= Lua) rolls over the visible hands
        up, after = skip(env)
        assert up == [choice] and after[choice] == r["levels_before"][choice] + 3
        assert len(r["py_hand"]) == 1 and r["levels_after"][r["py_hand"][0]] == r["levels_before"][r["py_hand"][0]] + 3
        differ += up != r["py_hand"]
        bw.make_base_env()
    assert matched == 13 and differ == 13, (matched, differ)


def test_switched_off_rust_with_42404f6s_hand_levels_42404f6s_hand():
    n = 0
    for r in recs():
        env = to_row(r)
        g = env.unwrapped.live_game
        d = g.to_dict()
        if S.matched_diff(r["pre"], d):
            bw.make_base_env()
            continue
        d["game"]["orbital_choices"][str(r["ante"])][r["slot"]] = r["py_hand"][0]
        g.replace_state(d)
        up, after = skip(env)
        assert up == r["py_hand"] and after == {**r["levels_after"]}, (r["name"], up, r["py_hand"])
        n += 1
        bw.make_base_env()
    assert n == 13
