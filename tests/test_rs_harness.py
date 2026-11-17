"""Stage 1 step 7 (changes 1-5): the T harness itself. The conditional known-timing rules, the sort_id card matching
with Rust's pending deck bottom, the class signature, and the strict allowlist check, each with a control that must
be caught. Uses one real 42404f6 walk state (P1 tape 710002 b200_a500, t=18, a Standard pack open in ante 2) as the
base; skips without the step-1 tapes."""
from __future__ import annotations

import copy
import os
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_support as S  # noqa: E402
import test_rs_allowlist as AL  # noqa: E402
import test_rs_p1_replay as R  # noqa: E402

WALK = S.walk_file(S.TAPES, "w710002_b200_a500.jsonl.gz")   # Stage 2 converter (s1plain re-export; decision 11)


@pytest.fixture(scope="module")
def snap():
    S.require(WALK)
    s = {w["t"]: w for w in S.lines(WALK) if "t" in w}[18]["snap"]
    assert s["phase"] == "pack_opening" and s["pack"]["kind"] == "Standard"
    return s


CTX = {"phase_py": "shop", "phase_rs": "shop", "after_boss": False, "rs_temp_reroll": False}


def test_known_timing_conditions():
    kt = S.known_timing
    card, joker = {"front": "D_K"}, {"front": None, "center": "j_joker"}
    assert kt("$.areas.pack_cards[*].costs.cost", CTX, card)
    assert not kt("$.areas.pack_cards[*].costs.cost", CTX, joker)                    # K is playing cards only
    assert not kt("$.current_round.reroll_cost", CTX)
    assert kt("$.current_round.reroll_cost", {**CTX, "rs_temp_reroll": True})        # G53 while Rust's temp is set
    re_boss = {**CTX, "phase_py": "round_eval", "after_boss": True}
    for p in ("$.round_resets.blind_choices.Boss", "$.round_resets.blind_tags.Big", "$.sets.bosses_used.bl_hook",
              "$.sim.pending_cashout", "$.tags[*].key"):
        assert kt(p, re_boss), p                                                      # class A / I window
        assert not kt(p, {**re_boss, "after_boss": False}), p
        assert not kt(p, {**CTX, "phase_py": "shop", "after_boss": True}), p           # not in the shop (change 2)
    assert kt("$.blind.chips", CTX) and not kt("$.game.dollars", CTX)


def test_matched_diff_pairs_cards_by_sort_id(snap):
    assert S.matched_diff(snap, copy.deepcopy(snap)) == {}
    rs = copy.deepcopy(snap)
    for ar in rs["areas"].values():                                                   # other absolute ids, same ranks
        for c in ar:
            c["sort_id"] += 1000
    assert S.matched_diff(snap, rs) == {}
    rs = copy.deepcopy(snap)
    d = rs["areas"]["deck"]
    d[0], d[1] = d[1], d[0]
    assert S.matched_diff(snap, rs) == {"ORDER:deck": [len(d)]}


def test_matched_diff_ranks_pack_dealt(snap):
    """Follow-up 2 (a): `pack.dealt` holds absolute sort ids, ranked with the cards' own (norm_ids). Both sides list
    the pack's cards with other absolute ids and the same ranks: no difference. Controls: another order, or an id held
    by another card, is still a difference."""
    py = copy.deepcopy(snap)
    py["pack"]["dealt"] = [c["sort_id"] for c in py["areas"]["pack_cards"]]
    rs = copy.deepcopy(py)
    for ar in rs["areas"].values():
        for c in ar:
            c["sort_id"] += 1000
    rs["pack"]["dealt"] = [x + 1000 for x in rs["pack"]["dealt"]]
    assert S.matched_diff(py, rs) == {}
    swapped = copy.deepcopy(rs)
    swapped["pack"]["dealt"][:2] = swapped["pack"]["dealt"][1::-1]
    assert list(S.matched_diff(py, swapped)) == ["$.pack.dealt[*]"]
    other = copy.deepcopy(rs)
    other["pack"]["dealt"][0] = other["areas"]["deck"][0]["sort_id"]
    assert list(S.matched_diff(py, other)) == ["$.pack.dealt[*]"]


def test_couponed_on_an_owned_card_is_unread(snap):
    """Follow-up 2 (b): `couponed` on an owned joker is the unread class `couponed_owned_unread` (Lua card.lua:383 and
    Rust card.rs:871 read it only in the shop). Control: the same flag on a shop joker is a rule difference."""
    rs = copy.deepcopy(snap)
    rs["areas"]["jokers"][0]["ability"]["couponed"] = not rs["areas"]["jokers"][0]["ability"].get("couponed", False)
    dv = S.matched_diff(snap, rs)
    assert list(dv) == ["$.areas.jokers[*].ability.couponed"]
    assert S.classify_diff(dv, "pack_opening") == {"sig": ["couponed_owned_unread"], "gated": True, "obs_cols": []}
    assert S.classify_diff({"$.areas.consumables[*].ability.couponed": []}, "shop")["gated"]
    shop = S.classify_diff({"$.areas.shop_jokers[*].ability.couponed": []}, "shop")
    assert shop["gated"] is False and shop["sig"] == ["$.areas.shop_jokers[*].ability.couponed"]


def test_matched_diff_reads_pending_deck_bottom(snap):
    rs = copy.deepcopy(snap)
    bottom = rs["areas"]["deck"].pop(0)                                               # Rust parks a pick until close
    rs["sim"]["pending_deck_bottom"] = [bottom]
    assert S.matched_diff(snap, rs) == {}
    rs["sim"]["pending_deck_bottom"] = []                                             # control: the card is lost
    dv = S.matched_diff(snap, rs)        # ranks are per side, so a lost card shifts every later match: noisy, never empty
    assert dv and not S.classify_diff(dv, "pack_opening")["gated"]


def test_matched_diff_k_costs_and_classes(snap):
    rs = copy.deepcopy(snap)
    pc = rs["areas"]["pack_cards"]
    assert pc and pc[0].get("front")
    pc[0]["costs"]["cost"] = 1
    pc[0]["costs"]["sell_cost"] = 1
    assert S.matched_diff(snap, rs) == {}                                             # K: a pack's playing card
    rs["areas"]["discard"] = copy.deepcopy(rs["areas"]["deck"][:1])
    rs["areas"]["deck"] = rs["areas"]["deck"][1:]
    dv = S.matched_diff(snap, rs)
    assert set(dv) == {"MOVE:deck->discard"}
    cl = S.classify_diff(dv, "pack_opening")
    assert cl == {"sig": ["MOVE:deck->discard"], "gated": False, "obs_cols": []}
    assert S.classify_diff({"$.sim.shop_free": ["false != true"]}, "shop")["gated"]  # G42: unread, gated
    g35 = S.classify_diff({"$.hands.Flush Five.visible": ["true != false"]}, "shop")
    assert g35["gated"] and g35["obs_cols"] == [34, 39, 44]
    assert not S.classify_diff({"$.game.hand_size": ["11 != 12"]}, "shop")["gated"]  # G265 only at game over


def test_strict_check_catches_a_missing_and_a_stale_entry():
    tape = "p1_710003_b218_a500"
    entry = AL.ALLOWLIST[tape][0]
    run = {"tape": tape, "events": [{"t": entry["t"], "sig": entry["sig"]}], "first_table_diff": None,
           "aura_stop": None, "obs_excused": []}
    assert R.strict_problems([run]) == []
    assert R.strict_problems([{**run, "events": run["events"] + [{"t": 99, "sig": ["$.game.dollars"]}]}])
    assert R.strict_problems([{**run, "events": []}])                                 # a stale allowlist entry
    assert R.strict_problems([{**run, "events": [{"t": entry["t"], "sig": ["$.game.dollars"]}]}])   # other class
    obs = {"tape": "p1_710035_b218_a640", "events": [{"t": e["t"], "sig": e["sig"]}
                                                     for e in AL.ALLOWLIST["p1_710035_b218_a640"]],
           "first_table_diff": None, "aura_stop": None, "obs_excused": []}
    assert R.strict_problems([obs])                                                   # the G12-obs entry unused
    assert R.strict_problems([{**obs, "obs_excused": [{"t": 22, "allow": "G12_obs_luchador"}]}]) == []


def test_every_allowlist_label_is_a_documented_class():
    known = {"G38_standard_pick", "G38_pack_routing", "G60_grim_suit", "G50_suit_tiebreak",
             "G50_suit_tiebreak(downstream position)", "G57_hook_order", "G182_todo_hand", "G13_discard_debuff",
             "G41_boss_rerolled", "G42_shop_free", "G59_loyalty", "G35_secret_visible", "G55_marble_stone_shuffled_in",
             "G37_hand_grows_draws", "G265_lost_round_events", "G38_bought_playing_card", "G182_todo_payout",
             "G30_death_copies_ability", "G13_redebuff_on_enhancement"}
    for tape, evs in AL.ALLOWLIST.items():
        for e in evs:
            assert set(e["label"].split("+")) <= known, (tape, e)
            assert e["src"] in ("report", "notes_7", "notes_9_10"), (tape, e)   # notes_9_10: the step-10 G42 update (allowlist_patch_10.diff)


def test_install_game_after_real_steps_resets_every_episode_counter():
    """Sol refinement 5: `install_game` on an env that has already played. Off-panel game seed 711003: SelectBlind and
    three plays win the Small Blind (blinds 1, agent steps 4, base step count 4). Installing a new run must leave every
    episode counter as `reset` leaves it, so the base env's step cap (8) counts from the install and the episode-end
    `run/*` and `balatro/*` info count only the installed episode's steps."""
    import balatro_wrappers as bw
    from jackdaw.core import Game

    def pick(t):
        m = env.action_masks()
        return max((len(a.card_target or ()), i) for i, a in enumerate(env.action_table)
                   if int(a.action_type) == t and m[i])[1]

    env = bw.RunWrapper(bw.make_base_env(max_steps=8))
    env.reset(seed=711003)
    env.step(pick(2))
    while env._phase() == "selecting_hand":  # noqa: SLF001
        env.step(pick(0))
    base, inner = env.unwrapped, env.unwrapped._inner  # noqa: SLF001
    before = (env._blinds, env._agent_steps, base._episode_blinds_beaten, inner._step_count)  # noqa: SLF001
    assert before == (1, 4, 1, 4) and env._phase() == "round_eval", before  # noqa: SLF001
    S.install_game(env, Game.new(seed="FIXR1_INSTALL"))
    assert (env._blinds, env._agent_steps, dict(env._action_counts)) == (0, 0, {})  # noqa: SLF001
    assert (base._episode_blinds_beaten, inner._step_count, inner.episode_length, inner.episode_won,  # noqa: SLF001
            inner.episode_ante, base._episode_max_ante, env._max_ante) == (0, 0, 0, False, 1, 1, 1)  # noqa: SLF001
    assert env._phase() == "blind_select"  # noqa: SLF001
    steps, info, done = 0, {}, False
    env.step(pick(2))
    steps += 1
    while not done:
        _, _, term, trunc, info = env.step(pick(0))
        steps += 1
        done = term or trunc
    bw.make_base_env()
    assert steps <= 8 and not trunc, (steps, trunc)                     # the cap counts from the install
    assert info["run/agent_steps"] == steps and sum(info["run/action_counts"].values()) == steps, info
    # FIXR1_INSTALL loses its Small Blind in 5 steps; before the fix the old step count (4) hit the cap at the 4th
    # step and the episode-end info counted 9 agent steps and 1 blind
    assert (steps, env._phase(), term) == (5, "game_over", True)  # noqa: SLF001
    assert info["run/blinds_beaten"] == info["balatro/rounds_beaten"] == 0, info


def test_in_stretch_new_class_is_reported_planted_control(monkeypatch):
    """Sol refinement 4 (reported, not strict; Stage 3 obligation in stage1/fix_r1/notes.md): a class that first appears
    inside an ungated stretch is not an event (the allowlist cannot see it) but `in_stretch_new` lists it. Planted
    control: P1 tape 710003 b218_a500 is ungated from its first divergence at t=8; a path planted at t=12 must show in
    `in_stretch_new` at t=12 and must not change the events."""
    path = os.path.join(S.TAPES, "p1_710003_b218_a500.jsonl.gz")
    S.require(path)
    base = R.replay(path)
    assert [e["t"] for e in base["events"]] == [8]
    assert not any("$.planted.new_class" in e["new"] for e in base["in_stretch_new"])
    real, calls = S.matched_diff, {"n": 0}

    def planted(py, rs):
        out = real(py, rs)
        calls["n"] += 1
        if calls["n"] == 13:                           # the 13th compared state is t=12
            out = {**out, "$.planted.new_class": ["planted"]}
        return out
    monkeypatch.setattr(S, "matched_diff", planted)
    res = R.replay(path)
    assert [e["t"] for e in res["events"]] == [8]                       # the onset rule alone misses it
    hit = [e for e in res["in_stretch_new"] if "$.planted.new_class" in e["new"]]
    assert [e["t"] for e in hit] == [12], res["in_stretch_new"]


def test_install_game_hands_out_the_observation_as_step_does():
    """Opus objection 6: `install_game` returns the observation through the env's `_output`, as reset and step do: with
    copy=False that is the env's own buffer views (the next step overwrites them), with the same values a copy=True env
    hands out for the same installed state, the compat layer applied."""
    import balatro_wrappers as bw
    from jackdaw.core import Game
    bw.make_base_env()
    env = S.ce.CompatGymEnv(back_keys=["b_red"], stakes=[1], copy=False)
    env.reset(seed=711005)
    ref = bw.make_base_env()
    ref.reset(seed=711005)
    g = Game.new(seed="FIXR1_OUTPUT")
    o = S.install_game(env, g.clone())
    want = S.install_game(ref, g.clone())
    bw.make_base_env()
    assert all(o[k] is env._obs_views[k] for k in o)  # noqa: SLF001
    assert all(np.array_equal(o[k], want[k]) for k in want)
