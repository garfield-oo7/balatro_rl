"""Stage 1 decision 2: the base-observation compatibility layer (scripts/obs_compat.py), jackdaw 0.2.3 vs 42404f6.

* Native lockstep (the Q2 measurement, `stage1/obsdiff/lock_py.py` on the 43 Stage 0 walk seeds 700101-700143, 40
  steps, b218_a500; 1,054 steps with edit (e)): 42404f6's recorded indices replayed on make_base_env(); at every step until the first table
  difference the base observation equals 42404f6's on every key, shape, dtype and element (before the layer: 354/888
  steps differ in 16 global columns).
* Transferred states (`obsdiff/obs_py.py`, 2,251 states: the (vi) cases and 43 game-over states): each Game installed
  into a make_base_env() env with the test-only helper, the observation taken from the env's own path (the layer
  included) equals 42404f6's. Stage 2 decision 11: the states come from the Stage 2 converter (tests/parity/convert.py,
  with the run history): injected states from `stage2/build/s1obs_py.py` (regen_compare.py: every other field equals
  the Stage 1 file), walk states from the Stage 2 re-export of the Stage 0 walks (test_rs_support.S0_WALKS). The
  converter writes Rust's own out-of-round values, so the layer is given the context it has natively (council round
  1, Sol objection 2): each case carries its source 42404f6 state's `obs_record` (exporter.obs_record, state fields),
  `install_game` passes it to `ObsCompat.installed(record)`, and the layer seeds its last-round record from it. With
  mutation controls (a record field, a rebuilt column) and the pass-through control. The native lockstep reads no
  converted state.
* Rule checks for columns the lockstep does not reach ([6] blind_on_deck None, [123] disabled, [129] face debuff,
  [131]/[132], [234] urgency): the layer's formulas against 42404f6's on synthetic records.
Data: JRU_LOCK (default /tmp/jru/obsdiff/lock43.jsonl.gz), JRU_OBS_CASES (default
/tmp/jru/stage2_910/obs/cases_obs_r1.jsonl.gz)."""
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
OBS_CASES = os.environ.get("JRU_OBS_CASES", "/tmp/jru/stage2_910/obs/cases_obs_r1.jsonl.gz")   # stage2/build/s1obs_py.py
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


def _snap(c):
    return c["snap"] if "snap" in c else S.tape_rows(os.path.join(S.S0_WALKS, f"w{c['seed']}.jsonl.gz"))[c["t"]]["snap"]


def _transferred(cases, record=True, edit=None):
    """(n, equal, Counter of differing columns, ids that differ). Each case installed with its source state's
    `obs_record` (record=True) or without it (the Stage 1 pass-through); `edit(c)` may change a case first."""
    env = bw.RunWrapper(bw.make_base_env())
    env.reset(seed=710002)
    n = equal = 0
    bad, ids = collections.Counter(), []
    for c in cases:
        if edit is not None:
            c = edit(c)
        obs = S.install_game(env, S.game_from_snap(_snap(c)), c["obs_record"] if record else None)
        d = diff_cols(c["obs"], c["shape"], c["dtype"], obs)
        n += 1
        equal += not d
        bad.update(d)
        if d:
            ids.append(c["id"])
    bw.make_base_env()
    return n, equal, bad, ids


def test_transferred_states_stay_equal_through_the_env():
    """Stage 2 council round 1 (Sol objection 2): every one of the 2,251 transferred states, installed with the layer's
    last-round record seeded from its source 42404f6 state (`obs_record`: state fields, never observation columns;
    `ObsCompat.installed(record)`), gives 42404f6's observation exactly, every key and element."""
    n, equal, bad, _ = _transferred(S.lines(S.require(OBS_CASES)))
    assert n == 2251 and equal == n, dict(bad)


def _out_of_round(k=40):
    """The first k cases outside a round (where the layer rebuilds REBUILT_COLS)."""
    out = []
    for c in S.lines(S.require(OBS_CASES)):
        if c["phase"] in oc.OUT_OF_ROUND:
            out.append(c)
            if len(out) == k:
                break
    return out


def test_control_without_the_record_the_installed_state_is_passed_through():
    """Control: the same cases installed without the record (the Stage 1 pass-through) differ, in REBUILT_COLS only:
    the Stage 2 converter writes Rust's own out-of-round values, which the layer rebuilds only from a record."""
    cases = _out_of_round()
    n, equal, bad, _ = _transferred(cases, record=False)
    assert equal < n and set(bad) <= {f"global[{c}]" for c in oc.REBUILT_COLS}, dict(bad)


@pytest.mark.parametrize("field,value", [("chips", lambda v: v + 1), ("hands_left", lambda v: v + 1),
                                         ("discards_left", lambda v: v + 1), ("blind.chips", lambda v: v * 2),
                                         ("blind.boss", lambda v: not v), ("phase", lambda v: "blind_select")])
def test_mutation_a_corrupted_record_field_is_caught(field, value):
    """Mutation control: one record field changed on every out-of-round case that has a round behind it; each changed
    field must make some case differ (the gate reads every field it is given)."""
    def edit(c):
        c = json.loads(json.dumps(c))
        r = c["obs_record"]
        if "." in field:
            a, b = field.split(".")
            r[a][b] = value(r[a][b])
        else:
            r[field] = value(r[field])
        return c
    cases = [c for c in _out_of_round(200) if c["obs_record"]["blind"] is not None
             and (field != "phase" or c["phase"] == "shop")]
    assert cases
    n, equal, bad, _ = _transferred(cases, edit=edit)
    assert equal < n, (field, n)


@pytest.mark.parametrize("col", [13, 18, 19, 124, 7])
def test_mutation_a_corrupted_rebuilt_column_is_caught(col):
    """Mutation control: one REBUILT_COLS value of 42404f6's observation changed on an installed out-of-round state:
    the comparison must fail on that column."""
    c = next(c for c in _out_of_round(200) if c["obs_record"]["blind"] is not None and c["phase"] == "shop")
    c = json.loads(json.dumps(c))
    c["obs"]["global"][col] += 0.5
    n, equal, bad, _ = _transferred([c])
    assert equal == 0 and set(bad) == {f"global[{col}]"}, dict(bad)


# ---------------------------------------------------------------- rules for columns the lockstep does not reach
PY42 = os.environ.get("JRU_PY42", os.path.expanduser("~/.cache/jdvenvs/py-42404f6/bin/python"))   # as test_rs_scripts
PY_HANDS = os.environ.get("JRU_PY42_HANDS", str(Path(PY42).absolute().parent.parent / "lib" / "python3.13" /
                                                "site-packages" / "jackdaw" / "engine" / "data" / "hands.py"))


def _py_hands():
    """42404f6's own hand table (engine/data/hands.py, dataclasses and enum only), loaded from the installed py-42404f6
    file: the oracle for the base score is 42404f6's code, not a copy of the layer's."""
    import importlib.util
    if not os.path.exists(PY_HANDS):
        pytest.skip(f"no 42404f6 install at {PY_HANDS}")
    spec = importlib.util.spec_from_file_location("py42404f6_hands", PY_HANDS)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod            # dataclasses resolves the module of the class
    spec.loader.exec_module(mod)
    return mod


def _py_base_score(name: str, level: int) -> int:
    """42404f6 observation.py:893-904 (`base_score_val`): HAND_BASE[ht].chips_at(level) * mult_at(level)."""
    h = _py_hands()
    bd = h.HAND_BASE[h.HandType(name)]
    return bd.chips_at(level) * bd.mult_at(level)


class _Levels:
    """A stand-in for `Game` with the one read the layer makes for [226] / [234]: `hand_levels[name].level`."""

    def __init__(self, levels: dict | None = None):
        from types import SimpleNamespace
        self.reads = 0
        self._levels = {n: SimpleNamespace(level=(levels or {}).get(n, 1)) for n in oc.HAND_ORDER}

    @property
    def hand_levels(self):
        self.reads += 1
        return self._levels


def _py_global_cols(rec, phase_post_round, base, bod_next, after_boss):
    """42404f6 observation.py:742-956 for the rebuilt columns, written out from its source; `base` is the integer
    base score of the best hand (`_py_base_score`)."""
    v = {}
    v[13], v[14] = rec["hands"] / 10.0, rec["discards"] / 10.0
    v[19] = oc._log_scale(rec["chips"])  # noqa: SLF001
    v[20] = min(rec["chips"] / max(rec["bc"], 1), 10.0) / 10.0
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


def _set_best(v, name: str, level: int, also=()) -> None:
    """Indicators and [223]/[224] as an encoder writes them for a hand whose best type is `name` (plus lower types)."""
    for n in (name, *also):
        v[oc.HAND_TYPE_COL + oc.HAND_ORDER.index(n)] = 1.0
    s_c, s_m, l_c, l_m = oc.HAND_BASE[name]
    v[223], v[224] = oc._log_scale(s_c + l_c * (level - 1)), oc._log_scale(s_m + l_m * (level - 1))  # noqa: SLF001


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
    _set_best(v, "Pair", 3, also=("High Card",))                               # a Pair at level 3: 40 x 4
    v[131] = 1.0
    game = _Levels({"Pair": 3})
    layer._rebuild(v, "shop", game)  # noqa: SLF001
    want = _py_global_cols({"hands": hands, "discards": 1, "chips": chips, "bc": bc}, True,
                           _py_base_score("Pair", 3), "Small", True)
    for c, x in want.items():
        assert v[c] == np.float32(x), (c, v[c], x)
    for c, x in zip(oc.BLIND_COLS, blind_cols):
        assert v[c] == np.float32(x)
    assert game.reads == 1


def test_hand_table_is_42404f6s():
    """The layer's HAND_BASE / HAND_ORDER are 42404f6's (hands.py), in the indicator order of [211:223]
    (observation.py:168 `_HAND_TYPES = list(HandType)`), and its base score is 42404f6's at every level checked."""
    h = _py_hands()
    assert oc.HAND_ORDER == tuple(t.value for t in h.HAND_ORDER) == tuple(t.value for t in h.HandType)
    for t, bd in h.HAND_BASE.items():
        assert oc.HAND_BASE[t.value] == (bd.s_chips, bd.s_mult, bd.l_chips, bd.l_mult)
    levels = list(range(-3, 300)) + [76_127, 10 ** 6 + 7, 2 ** 31 - 1]
    for name in oc.HAND_ORDER:
        for lv in levels:
            assert oc.base_score_at(name, lv) == _py_base_score(name, lv), (name, lv)


def test_no_hand_type_means_no_base_score_and_no_level_read():
    """42404f6: an empty hand (round eval, shop, blind select) gives best hand "" and a hand of no type "NULL": base 0,
    [226] = [234] = 0. The layer then reads no hand levels."""
    layer = oc.ObsCompat()
    layer._rec = oc._Record(blind_chips=300.0, chips=0.0, hands_left=4)  # noqa: SLF001
    v = np.zeros(235, dtype=np.float32)
    v[223], v[224], v[226], v[234] = 3.0, 1.0, 0.7, 0.7                       # whatever Rust wrote
    game = _Levels()
    layer._rebuild(v, "shop", game)  # noqa: SLF001
    assert v[226] == 0.0 and v[234] == 0.0 and game.reads == 0


def test_base_score_boundary_is_exact():
    """Sol's counterexample (stage1_sol.md objection 1): High Card at level 76,127 has base chips 761,265 and mult
    76,127; the float32 log in [223] inverts to 761,266, which gave [226] 0.44846147 where 42404f6 writes 0.44846144.
    Adapted to the new interface: the indicators and a hand-level source replace the inverse logs."""
    c, m, bc = 761_265, 76_127, 1e12
    assert _py_base_score("High Card", 76_127) == c * m
    old_inverse = int(round(2.0 ** float(np.float32(math.log2(1 + c))) - 1.0))
    assert old_inverse == 761_266                                              # the lossy inverse this replaces
    layer = oc.ObsCompat()
    layer._rec = oc._Record(blind_chips=bc, chips=bc - 10, hands_left=1)  # noqa: SLF001
    v = np.zeros(235, dtype=np.float32)
    _set_best(v, "High Card", 76_127)
    layer._rebuild(v, "pack_opening", _Levels({"High Card": 76_127}))  # noqa: SLF001
    want226 = np.float32(min(math.log1p(c * m) / math.log1p(bc), 2.0) / 2.0)
    want234 = np.float32(min(10 / (c * m * 1), 5.0) / 5.0)
    assert v[226] == want226 == np.float32(0.44846144), repr(v[226])
    assert v[234] == want234, (repr(v[234]), repr(want234))
    assert np.float32(min(math.log1p(old_inverse * m) / math.log1p(bc), 2.0) / 2.0) != want226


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


# levels at which the float32 log of the base chips or mult does not invert to the integer and the inverse moves [226]
# at blind chips 1e12 (search: notes/decisions/rust_port/stage1/fix_r1/notes.md); High Card's is Sol's 76,127
BOUNDARY_LEVELS = {"Flush Five": 76_129, "Flush House": 76_128, "Five of a Kind": 76_141, "Straight Flush": 76_145,
                   "Four of a Kind": 76_127, "Full House": 76_129, "Flush": 76_138, "Straight": 76_127,
                   "Three of a Kind": 76_133, "Two Pair": 76_131, "Pair": 76_130, "High Card": 76_127}


def test_base_score_boundary_through_a_real_pack_opening():
    """Sol's boundary through the env's own path. Off-panel game seed 711001: SelectBlind, then (test-only install) the
    hand-play state with every hand at a boundary level, blind chips 1e12 and chips 1e12 - 1; a native PlayHand ends
    the round (the layer's record: blind chips 1e12), CashOut, then OpenBooster on the shop's Arcana pack, which deals
    a hand. 42404f6's [226] there is min(log1p(base) / log1p(1e12), 2) / 2 with base = chips_at * mult_at of the best
    hand (High Card on this deal) at its level: 0.44846144. The inverse-log rebuild wrote 0.44846147."""
    from jackdaw.core import Game
    hb = _py_hands()

    def pick(t, ent=None):
        m = env.action_masks()
        return next(i for i, a in enumerate(env.action_table)
                    if int(a.action_type) == t and (ent is None or a.entity_target == ent) and m[i])

    env = bw.RunWrapper(bw.make_base_env())
    env.reset(seed=711001)
    env.step(pick(oc.SELECT_BLIND))
    d = env.unwrapped.live_game.to_dict()
    for name, lv in BOUNDARY_LEVELS.items():
        bd = hb.HAND_BASE[hb.HandType(name)]
        d["hands"][name].update(level=lv, chips=bd.chips_at(lv), mult=bd.mult_at(lv))
    d["blind"]["chips"], d["game"]["chips"] = 1e12, 1e12 - 1
    S.install_game(env, Game.from_dict(d))
    env.step(pick(0))                                                       # PlayHand: the round is won
    assert env._phase() == "round_eval"  # noqa: SLF001
    env.step(pick(4))                                                       # CashOut
    g = env.unwrapped.live_game
    k = next(j for j, b in enumerate(g.shop_boosters) if b.key.startswith("p_arcana"))
    obs, *_ = env.step(pick(13, k))                                         # OpenBooster: Arcana deals a hand
    bw.make_base_env()
    v = obs["global"]
    assert env._phase() == "pack_opening" and len(env.unwrapped.live_game.hand) > 0  # noqa: SLF001
    best = next(t.value for j, t in enumerate(hb.HandType) if v[211 + j])     # 42404f6: first type in HAND_ORDER
    assert best == "High Card"
    base = _py_base_score(best, BOUNDARY_LEVELS[best])
    assert v[226] == np.float32(min(math.log1p(base) / math.log1p(1e12), 2.0) / 2.0) == np.float32(0.44846144), \
        repr(v[226])
    assert v[234] == 0.0                                                    # chips beat the blind


def test_rule_21_rereads_after_a_consumable_changes_the_jokers(monkeypatch):
    """Opus objection 3: 42404f6 recomputes `current_round.reroll_cost` on every Chaos the Clown add or remove
    (engine/card.py:779-787, 849-853, shop.calculate_reroll_cost), and in hand play a UseConsumable can add Chaos
    (Judgement, Ankh; Wraith and The Soul make Rare / Legendary jokers, Chaos is Common) or destroy it (Hex). Stand-in: jokers [Joker, Chaos], free_rerolls 1, Rust's
    temp_reroll_cost set; Hex destroys Chaos (free_rerolls 0): 42404f6's [21] goes 0 -> 0.5, so the layer must re-read."""
    _patch_state(monkeypatch)
    layer = oc.ObsCompat()
    g = _FakeGame("selecting_hand", temp=0, free=1, cost=5, inc=0)
    assert _col21(layer, g, oc.SELECT_BLIND) == pytest.approx(0.0) and g.reads == 1
    g.d["current_round"]["free_rerolls"] = 0                                       # Hex destroyed Chaos the Clown
    assert _col21(layer, g, oc.USE_CONSUMABLE) == pytest.approx(0.5) and g.reads == 2
    assert _col21(layer, g, 0) == pytest.approx(0.5) and g.reads == 2              # a play: the cache holds
