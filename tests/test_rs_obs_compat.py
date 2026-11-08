"""Stage 1 decision 2: the base-observation compatibility layer (scripts/obs_compat.py), jackdaw 0.2.3 vs 42404f6.

* Native lockstep (the Q2 measurement, `stage1/obsdiff/lock_py.py` on the 43 Stage 0 walk seeds 700101-700143, 40
  steps, b218_a500; 1,054 steps with edit (e)): 42404f6's recorded indices replayed on make_base_env(); at every step until the first table
  difference the base observation equals 42404f6's on every key, shape, dtype and element (before the layer: 354/888
  steps differ in 16 global columns).
* Transferred states (`obsdiff/obs_py.py`, 2,251 states: the (vi) cases and 43 game-over states): each Game installed
  into a make_base_env() env with the test-only helper, the observation taken from the env's own path (the layer
  included) equals 42404f6's. The layer passes an installed state through, so it must not change these.
* Rule checks for columns the lockstep does not reach ([6] blind_on_deck None, [123] disabled, [129] face debuff,
  [131]/[132], [234] urgency): the layer's formulas against 42404f6's on synthetic records.
Data: JRU_LOCK (default /tmp/jru/obsdiff/lock43.jsonl.gz), JRU_OBS_CASES (default /tmp/jru/obsdiff/cases_obs.jsonl.gz)."""
from __future__ import annotations

import collections
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_support as S  # noqa: E402
import balatro_wrappers as bw  # noqa: E402
import obs_compat as oc  # noqa: E402

LOCK = os.environ.get("JRU_LOCK", "/tmp/jru/obsdiff/lock43.jsonl.gz")
OBS_CASES = os.environ.get("JRU_OBS_CASES", "/tmp/jru/obsdiff/cases_obs.jsonl.gz")
OUT = os.environ.get("JRU_OUT", "/tmp/jru/stage1_build")
LOCK_HINT = "make it with stage1/obsdiff/lock_py.py OUT 700101 700143 40 (py-42404f6, tapes in /tmp/jru/wb)"


def diff_cols(py_obs, py_shape, py_dtype, obs) -> list[str]:
    cols = []
    for k, pv in py_obs.items():
        a = np.asarray(pv, dtype=np.float32)
        b = obs[k]
        if list(b.shape) != py_shape[k] or str(b.dtype) != py_dtype[k]:
            cols.append(f"{k}:meta")
            continue
        for idx in zip(*np.nonzero(a != b)):
            cols.append(f"{k}[{idx[-1]}]")
    if set(obs) != set(py_obs):
        cols.append("keys")
    return sorted(set(cols))


def _lockstep(enabled: bool) -> dict:
    agg = collections.Counter()
    cols = collections.Counter()
    for run in S.lines(S.require(LOCK)):
        assert 700101 <= run["seed"] <= 700143
        env = bw.make_base_env(max_steps=10_000)
        env.obs_compat.enabled = enabled
        obs, _ = env.reset(seed=run["seed"])
        for st in run["steps"]:
            tab = [S.fa(a) for a in env._action_table]  # noqa: SLF001
            d = diff_cols(st["obs"], st["shape"], st["dtype"], obs)
            agg["steps"] += 1
            agg["differ"] += bool(d)
            cols.update(d)
            if not (tab == st["table"] or st.get("terminal", False)) or "action" not in st:
                agg["stopped_at_table_diff"] += tab != st["table"] and not st.get("terminal", False)
                break
            obs, *_ = env.step(st["action"])
    bw.make_base_env()
    return {"agg": dict(agg), "cols": dict(cols)}


def test_lockstep_without_the_layer_reproduces_the_q2_measurement():
    """Control: with the layer off the timing columns differ again. The Q2 report counted 888 steps and 354 differing
    because 8 runs stopped at the round-eval sells (G203); edit (e) lets them run on: 1,054 steps."""
    r = _lockstep(False)
    assert r["agg"]["steps"] == 1054 and r["agg"]["differ"] == 463 and not r["agg"].get("stopped_at_table_diff"), r
    assert all(c.startswith("global[") for c in r["cols"])


def test_lockstep_zero_differing_columns():
    r = _lockstep(True)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "obs_lockstep.json"), "w") as f:
        json.dump(r, f, indent=1)
    assert r["agg"]["steps"] == 1054
    assert r["agg"].get("differ", 0) == 0, r["cols"]


def test_transferred_states_stay_equal_through_the_env():
    env = bw.RunWrapper(bw.make_base_env())
    env.reset(seed=710002)
    n = equal = 0
    bad = collections.Counter()
    for c in S.lines(S.require(OBS_CASES)):
        snap = c["snap"] if "snap" in c else S.tape_rows(os.path.join(S.S0_TAPES, f"w{c['seed']}.jsonl"))[c["t"]]["snap"]
        obs = S.install_game(env, S.game_from_snap(snap))
        d = diff_cols(c["obs"], c["shape"], c["dtype"], obs)
        n += 1
        equal += not d
        bad.update(d)
    bw.make_base_env()
    assert n == 2251 and equal == n, dict(bad)


# ---------------------------------------------------------------- rules for columns the lockstep does not reach
def _py_global_cols(rec, phase_post_round, v223, v224, bod_next, after_boss):
    """42404f6 observation.py:742-956 for the rebuilt columns, written out from its source."""
    v = {}
    v[13], v[14] = rec["hands"] / 10.0, rec["discards"] / 10.0
    v[19] = oc._log_scale(rec["chips"])  # noqa: SLF001
    v[20] = min(rec["chips"] / max(rec["bc"], 1), 10.0) / 10.0
    base = round(2 ** v223 - 1) * round(2 ** v224 - 1)
    v[226] = min(math.log1p(base) / math.log1p(rec["bc"]), 2.0) / 2.0 if base > 0 and rec["bc"] > 0 else 0.0
    rem = max(rec["bc"] - rec["chips"], 0)
    v[234] = min(rem / (base * rec["hands"]), 5.0) / 5.0 if base > 0 and rec["hands"] > 0 else 0.0
    if phase_post_round:
        for i in range(4):
            v[6 + i] = 0.0
        v[6 + {None: 0, "Small": 1, "Big": 2, "Boss": 3}[bod_next]] = 1.0
        if after_boss:
            v[130], v[131], v[132] = 1.0, 0.0, 0.0
    return v


@pytest.mark.parametrize("chips,bc,hands", [(0.0, 300.0, 3), (250.0, 300.0, 2), (5000.0, 300.0, 1), (10.0, 0.0, 0)])
def test_rebuilt_formulas_match_42404f6(chips, bc, hands):
    """Urgency [234] is 0 after every beaten blind (chips >= blind chips); a record with chips below the blind (not
    reachable after a win) checks the formula itself, as do the blind-copied columns [123] and [129]."""
    layer = oc.ObsCompat()
    blind_cols = (math.log2(1 + bc), 1.0, 1.0, 0.5, 0.0, 0.0, 0.0, 0.0, 1.0)   # [18], [122] boss, [123] disabled, ...
    layer._rec = oc._Record(blind_cols=blind_cols, blind_chips=bc, chips=chips, hands_left=hands,  # noqa: SLF001
                            discards_left=1, next_on_deck="Small", after_boss=True)
    layer._post_round = True  # noqa: SLF001
    v = np.zeros(235, dtype=np.float32)
    v[223], v[224] = math.log2(1 + 30), math.log2(1 + 4)                        # a Pair-like base: 30 x 4
    v[131] = 1.0
    layer._rebuild(v, "shop")  # noqa: SLF001
    want = _py_global_cols({"hands": hands, "discards": 1, "chips": chips, "bc": bc}, True, float(v[223]),
                           float(v[224]), "Small", True)
    for c, x in want.items():
        assert v[c] == np.float32(x), (c, v[c], x)
    for c, x in zip(oc.BLIND_COLS, blind_cols):
        assert v[c] == np.float32(x)


def test_blind_on_deck_none_column_is_never_rebuilt_to():
    """[6] is 42404f6's `blind_on_deck` None. After a round end 42404f6 always names the next blind (game.py:2191-2215),
    so the layer writes [7]-[9] only; [6] stays Rust's (the round-end record never holds None)."""
    assert set(oc._NEXT_BLIND.values()) == {"Small", "Big", "Boss"}  # noqa: SLF001


# ---------------------------------------------------------------- the [21] rule (G53 / RR timing, step 7 change 7)
class _FakeGame:
    """A stand-in with the two reads the layer makes: game_state (patched) and to_dict."""

    def __init__(self, phase, temp, free=0, cost=5, inc=0):
        self.phase, self.d = phase, {"round_resets": {"temp_reroll_cost": temp, "reroll_cost": cost},
                                     "current_round": {"free_rerolls": free, "reroll_cost_increase": inc,
                                                       "reroll_cost": 0}}
        self.reads = 0

    def to_dict(self):
        self.reads += 1
        return self.d


def _patch_state(monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(oc, "game_state", lambda g: SimpleNamespace(
        phase=g.phase, blind_chips=300, blind_on_deck="Small", hands_left=4, discards_left=3, chips=0))


def _col21(layer, game, action_type, before=0.0):
    v = np.zeros(235, dtype=np.float32)
    v[21] = before
    layer.apply(v, game, action_type=action_type)
    return float(v[21])


def test_rule_21_rebuilds_42404f6s_reroll_cost_in_hand_play(monkeypatch):
    """42404f6 clears the D6 Tag's temp_reroll_cost at round start (run_init.py:414-417), Rust at round end
    (round.rs:211-213, Lua state_events.lua:271): while Rust's is set, hand play shows 42404f6's
    (0 if free_rerolls > 0 else reroll_cost + reroll_cost_increase) / 10 (classify report, rr_rule_check 25/25)."""
    _patch_state(monkeypatch)
    layer = oc.ObsCompat()
    g = _FakeGame("selecting_hand", temp=0, cost=5, inc=1)
    assert _col21(layer, g, oc.SELECT_BLIND) == pytest.approx(0.6)
    assert _col21(layer, g, 0) == pytest.approx(0.6) and g.reads == 1           # cached for the round
    g.d["current_round"]["free_rerolls"] = 1                                       # Chaos the Clown kept: 0
    assert _col21(layer, g, oc.SELL_JOKER) == pytest.approx(0.0) and g.reads == 2  # re-read after a joker sale
    over = _FakeGame("game_over", temp=0, cost=5)
    over.d = g.d
    assert _col21(layer, over, 0) == pytest.approx(0.0)                            # a loss from hand play
    assert _col21(layer, _FakeGame("shop", temp=0), 4, before=0.3) == pytest.approx(0.3)   # out of round: Rust's


def test_rule_21_passes_through_when_rusts_temp_is_null_or_installed(monkeypatch):
    _patch_state(monkeypatch)
    layer = oc.ObsCompat()
    assert _col21(layer, _FakeGame("selecting_hand", temp=None), oc.SELECT_BLIND, before=0.5) == pytest.approx(0.5)
    layer.installed()
    g = _FakeGame("selecting_hand", temp=0)
    assert _col21(layer, g, 0, before=0.0) == 0.0 and g.reads == 0                # no native SelectBlind: no read
