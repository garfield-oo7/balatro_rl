"""Stage 1 step 6: Sixth Sense on a debuffed six (rule-fix candidate, `stage0.md:169`; Opus r2 refinement 1),
jackdaw 0.2.3, py-rust023.

Fixtures (`stage1/testdata/fixtures_py.py`, made on 42404f6; Stage 2 step 10: the copy `stage2/build/s1fixtures_py.py`
writes the same records with the state converted by the Stage 2 converter `tests/parity/convert.py`): Sixth
Sense held, the six of clubs debuffed by The Club, The Pillar (six marked `played_this_ante`) or Verdant Leaf, played
alone as the round's first hand; and the control, the six not debuffed at the Small blind.

* Lua 1.0.1o: `card.lua:2603-2604` (Sixth Sense's `destroying_card` branch: one card, `get_id() == 6`,
  `hands_played == 0`, no debuff test; `get_id` card.lua:957-962 has none either) is called for every scoring card by
  `functions/state_events.lua:951-958`, which tests debuff only for Glass (:961). So vanilla destroys a debuffed six
  and makes a Spectral (`create_card('Spectral', ..., 'sixth')`, card.lua:2605-2611) when there is room.
* Rust 0.2.3: `scoring.rs:586-602` (the `DestroyingCard` loop, no debuff test outside Glass) and
  `joker/batch_d.rs:387-405` (`sixth_sense`, no debuff test): the same as Lua.
* 42404f6: `engine/scoring.py:931-933` (`for sc in scoring_cards: if sc.debuff: continue`) skips the debuffed six,
  so it is not destroyed and no Spectral is made.

Expected and checked: Rust destroys the six and makes one Spectral; 42404f6 (the fixture's `py_result`) does neither;
chips, phase, ante and blind on deck are equal. The control: both engines destroy it and make the same Spectral
(`c_grim`, the `sixth` stream). The reproducer check reruns `s1fixtures_py.py` on 42404f6 and gets the same records."""
from __future__ import annotations

import gzip
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_support as S  # noqa: E402
from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402
from jackdaw.env.game_interface import game_state  # noqa: E402

DEBUFFED = ["sixth_sense_bl_club", "sixth_sense_bl_pillar", "sixth_sense_bl_final_leaf"]
CONTROL = "sixth_sense_no_boss_control"
PY42 = os.environ.get("JRU_PY42", os.path.expanduser("~/.cache/jdvenvs/py-42404f6/bin/python"))
FIXTURE_SCRIPT = S.ROOT / "notes" / "decisions" / "rust_port" / "stage2" / "build" / "s1fixtures_py.py"   # step 10


def _all_sort_ids(game) -> set[int]:
    d = game.to_dict()
    return {c["sort_id"] for area in d["areas"].values() for c in area}


def _play(fid):
    fx = S.fixtures()[fid]
    env = RunWrapper(make_base_env())
    env.reset(seed=710002)
    g = S.game_from_snap(fx["snap"])
    S.install_game(env, g)
    i = fx["py_result"]["six_index"]
    six = g.hand[i]
    pre = {"debuff": six.debuff, "rank": six.rank, "suit": six.suit, "sort_id": six.sort_id,
           "hands_played": g.to_dict()["current_round"]["hands_played"], "consumables": len(g.consumables),
           "jokers": [j.key for j in g.jokers]}
    idx = next(k for k, a in enumerate(env.action_table) if a.action_type == ActionType.PlayHand
               and tuple(a.card_target) == (i,))
    assert env.action_masks()[idx]
    _obs, _r, term, trunc, info = env.step(idx)
    live = env.unwrapped.live_game
    st = game_state(live)
    post = {"six_alive": pre["sort_id"] in _all_sort_ids(live), "consumables": [c.key for c in live.consumables],
            "chips": live.chips, "phase": st.phase.value, "ante": st.ante, "blind_on_deck": st.blind_on_deck,
            "won": st.won, "term": term, "trunc": trunc}
    return fx, pre, post


SPECTRAL_KEYS = {"c_familiar", "c_grim", "c_incantation", "c_talisman", "c_aura", "c_wraith", "c_sigil", "c_ouija",
                 "c_ectoplasm", "c_immolate", "c_ankh", "c_deja_vu", "c_hex", "c_trance", "c_medium", "c_cryptid",
                 "c_soul", "c_black_hole"}   # game.lua's Spectral set (c_soul and c_black_hole are soulable extras)


@pytest.mark.parametrize("fid", DEBUFFED)
def test_debuffed_six_rust_destroys_it_and_makes_a_spectral_42404f6_does_neither(fid):
    fx, pre, post = _play(fid)
    py = fx["py_result"]
    # the transferred state carries the debuff and the round's first hand
    assert pre["debuff"] is True and py["six_debuffed"] is True
    assert (pre["rank"], pre["suit"]) == ("6", "Clubs") and pre["hands_played"] == 0 == py["hands_played"]
    assert pre["jokers"] == ["j_sixth_sense"] and pre["consumables"] == 0
    # 42404f6: the six survives, no Spectral (scoring.py:931-933)
    assert py["six_alive_after"] == 1 and py["after"]["consumables"] == []
    # Rust (= Lua): the six is gone from every area, one Spectral made
    assert post["six_alive"] is False
    assert len(post["consumables"]) == 1 and post["consumables"][0] in SPECTRAL_KEYS, post["consumables"]
    # everything else equal: score, phase, ante, blind on deck, not won
    a = py["after"]
    assert (post["chips"], post["phase"], post["ante"], post["blind_on_deck"], post["won"]) == \
        (a["chips"], a["phase"], a["ante"], a["blind_on_deck"], a["won"]), (post, a)
    assert not post["term"] and not post["trunc"]


def test_control_undebuffed_six_both_engines_destroy_it_and_make_the_same_spectral():
    fx, pre, post = _play(CONTROL)
    py = fx["py_result"]
    assert pre["debuff"] is False and py["six_debuffed"] is False
    assert py["six_alive_after"] == 0 and post["six_alive"] is False
    assert post["consumables"] == py["after"]["consumables"] == ["c_grim"]       # same 'sixth' stream, same card
    a = py["after"]
    assert (post["chips"], post["phase"], post["ante"], post["blind_on_deck"]) == \
        (a["chips"], a["phase"], a["ante"], a["blind_on_deck"])


def test_debuffed_spectral_equals_the_controls_card():
    """The Spectral Rust makes for a debuffed six comes from the same 'sixth' stream as the control's."""
    made = {fid: _play(fid)[2]["consumables"] for fid in DEBUFFED}
    assert all(v == ["c_grim"] for v in made.values()), made


def test_reproducer_fixtures_rerun_on_42404f6_give_the_same_records(tmp_path):
    """The 42404f6 side is reproducible: s1fixtures_py.py rerun in py-42404f6 writes the same four Sixth Sense
    records."""
    tapes = os.path.join(S.TESTDATA, "tapes")
    if not os.path.exists(PY42) or not os.path.exists(os.path.join(tapes, "w710002_b218_a500.jsonl.gz")):
        pytest.skip("py-42404f6 or the step-1 tapes are missing")
    out = tmp_path / "fixtures.jsonl.gz"
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    res = subprocess.run([PY42, "-I", str(FIXTURE_SCRIPT), str(out), "710002", tapes],
                         capture_output=True, text=True, env=env, timeout=600)
    assert res.returncode == 0, res.stderr[-3000:]
    with gzip.open(out, "rt") as f:
        new = {r["id"]: r for r in map(json.loads, f) if r["id"].startswith("sixth_sense")}
    old = {k: v for k, v in S.fixtures().items() if k.startswith("sixth_sense")}
    assert set(new) == set(old) == set(DEBUFFED + [CONTROL])
    for k in old:
        assert new[k] == old[k], k
