"""Stage 2 steps 6-8, follow-up 1 (py-rust023): the honest summary's face-down fraction ([60]) outside hand play.

42404f6 counted face-down hand cards in every phase (`raw["hand"]`); the port first read no hand outside hand play, and
step 11's T met the difference at a game over under The Fish (760014 dm t=75: 42404f6 0.875, Rust 0). The coordinator's
ruling: count in every phase, through the same per-step hand memo, so a step still makes at most one Game.hand read
(`hand_features.any_phase_hand`; the one-read check is test_rs_feat_legacy's K2 test).

Fixtures, each compared with 42404f6 on every honest key and element, `global` included with no column excluded
(Follow-up 3, council round 1: each record is installed with its source state's obs_compat record, `obs_record`):
- the 760014 state itself (step 11's tape and walk sidecar, JRU_T2_TAPES), in the run10 stack it was recorded in;
- facedown_phases_py.py (with `obs_record`, JRU_FD): every 2.1 honest-walk state outside hand play that holds a hand (43 pack openings, 120 game
  overs) with hand positions 0 and 3 turned face down on 42404f6, then transferred;
- round eval, shop and blind select hold no hand in either engine: checked on every such 2.1 record and step 11 walk
  state (snapshot and transferred Rust game), so there is no face-down card to count there.
Control: with the hand read only in hand play (the old port), the fixtures differ in [60]."""
from __future__ import annotations

import glob
import gzip
import json
import os
from pathlib import Path

import numpy as np
import pytest

import test_rs_feat_support as F

import hand_features as hf  # noqa: E402
import honest_view as hv  # noqa: E402
import obs_compat  # noqa: E402

T2 = Path(os.environ.get("JRU_T2_TAPES", "/tmp/jru/stage2_1113/t11"))
FD = Path(os.environ.get("JRU_FD", "/tmp/jru/stage2_910/fd/facedown_phases_r1.jsonl.gz"))
need_t2 = pytest.mark.skipif(not (T2 / "t2_760014_dm_a640.jsonl.gz").exists(), reason=f"step 11 tapes missing in {T2}")
need_fd = pytest.mark.skipif(not FD.exists(), reason=f"{FD} missing (stage2/build/facedown_phases_py.py, notes_678.md)")
NO_HAND_PHASES = ("round_eval", "shop", "blind_select")


def _t2_record(t: int = 75) -> dict:
    # A game over: the obs_compat layer rebuilds nothing there (`apply` passes game over through, natively too), so
    # the step 11 walk needs no `obs_record` for it; t11_py.py is unchanged (Follow-up 3).
    tape = {r["t"]: r for r in F.lines(T2 / "t2_760014_dm_a640.jsonl.gz") if "t" in r}
    walk = {r["t"]: r for r in F.lines(T2 / "w760014_dm_a640.jsonl.gz") if "t" in r}
    return {**tape[t], "snap": walk[t]["snap"], "seed": 760014, "step": t}


def _compare(env, rec) -> list[str]:
    """The honest keys that differ (every key, no column excluded; installed with the record's `obs_record`)."""
    obs = F.transfer(env, rec)
    return [k for k in F.HONEST_KEYS if not F.same(rec, obs, k)]


@need_t2
def test_760014_game_over_under_the_fish_equals_42404f6():
    rec = _t2_record()
    assert rec["phase"] == "game_over"
    assert F.py_obs(rec, "hand_summary")[60] == np.float32(0.875)
    env = F.stack("dm", 640, "T2")
    assert _compare(env, rec) == []
    assert np.asarray(F.transfer(env, rec)["hand_summary"])[60] == np.float32(0.875)
    for k in F.DM_KEYS:
        assert F.same(rec, F.transfer(env, rec), k), k


@need_fd
def test_face_down_cards_outside_hand_play_every_phase_with_a_hand():
    recs = list(F.lines(FD))
    by_phase = {p: [r for r in recs if r["phase"] == p] for p in ("pack_opening", "game_over")}
    assert len(by_phase["pack_opening"]) == 43 and len(by_phase["game_over"]) == 120
    env = F.stack("honest")
    for rec in recs:
        frac = len(rec["facedown"]) / 8
        assert F.py_obs(rec, "hand_summary")[60] == np.float32(frac), rec["id"]
        assert _compare(env, rec) == [], rec["id"]


@need_fd
@pytest.mark.parametrize("what", ["column 13", "column 18", "column 7", "record chips", "record blind.chips",
                                  "no record"])
def test_mutation_controls_on_an_installed_pack_opening(what):
    """Follow-up 3 mutation controls on a face-down pack opening opened from the shop (the layer rebuilds REBUILT_COLS
    there): unmutated, every key is equal; one REBUILT_COLS value of 42404f6's `global`, one record field, or the record
    withheld (the old pass-through) makes `global` differ."""
    import copy
    env = F.stack("honest")
    cands = [r for r in F.lines(FD) if r["phase"] == "pack_opening" and r["obs_record"]["blind"] is not None
             and (r["obs_record"]["pack_return_phase"] or "shop") == "shop"]
    rec = next(r for r in cands if "global" in _compare(env, {**r, "obs_record": None}))
    assert _compare(env, rec) == []
    bad = copy.deepcopy(rec)
    kind, _, name = what.partition(" ")
    if kind == "column":
        assert int(name) in obs_compat.REBUILT_COLS
        bad["obs"]["global"][int(name)] += 0.5
    elif kind == "record":
        if name == "blind.chips":
            bad["obs_record"]["blind"]["chips"] *= 2
        else:
            bad["obs_record"][name] += 1
    else:
        bad["obs_record"] = None
    assert _compare(env, bad) == ["global"], what


@need_fd
def test_control_hand_play_only_read_differs(monkeypatch):
    """The old port (no hand outside hand play) gives 0 at [60] and fails the fixtures."""
    monkeypatch.setattr(hv, "any_phase_hand", hf.live_hand)
    env = F.stack("honest")
    recs = list(F.lines(FD))[:10]
    assert all("hand_summary" in _compare(env, rec) for rec in recs)


def test_round_eval_shop_and_blind_select_hold_no_hand_in_either_engine():
    """No face-down card to count there: the 2.1 honest records and the step 11 walks hold an empty hand in these
    phases (42404f6 snapshot), and so does the transferred Rust game."""
    env = F.stack("honest")
    n = 0
    for rec in F.golden_all("honest"):
        if rec["phase"] in NO_HAND_PHASES:
            assert rec["snap"]["areas"]["hand"] == [], (rec["seed"], rec["step"])
            F.transfer(env, rec)
            assert len(env.cache.game.hand) == 0 and F.py_obs(rec, "hand_summary")[60] == 0
            n += 1
    assert n == 757
    walks = sorted(glob.glob(str(T2 / "w*_a*.jsonl.gz")))
    if walks:
        m = 0
        for p in walks:
            with gzip.open(p, "rt") as f:
                for ln in f:
                    r = json.loads(ln)
                    if "snap" in r and r["snap"]["phase"] in NO_HAND_PHASES:
                        assert r["snap"]["areas"]["hand"] == [], (p, r["t"])
                        m += 1
        assert m > 500, m


@need_fd
def test_debuffed_share_scatter_and_its_control(monkeypatch):
    """[232] with a card face down: 42404f6's honest view divided the face-up debuffed cards by the face-up count, 0.2.3's
    encoder by the whole hand. With the identity (decision 2's first reading) exactly the 28 game-over fixtures that hold
    a debuffed face-up card differ, in global[232] only; with the scatter none does."""
    recs = list(F.lines(FD))
    env = F.stack("honest")
    monkeypatch.setattr(hv, "hide_in_base_obs", lambda obs, live: obs)
    hit = []
    for rec in recs:
        bad = _compare(env, rec)
        if bad:
            assert bad == ["global"], rec["id"]
            obs = F.transfer(env, rec)
            assert F.base_obs_diff(rec, obs, "global") == [hv.DEBUFFED_SHARE_COL] or rec["phase"] != "game_over"
            hit.append(rec["id"])
    assert len(hit) == 28 and all(h.startswith("fd_game_over_") for h in hit), hit
