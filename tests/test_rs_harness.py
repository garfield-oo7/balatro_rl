"""Stage 1 step 7 (changes 1-5): the T harness itself. The conditional known-timing rules, the sort_id card matching
with Rust's pending deck bottom, the class signature, and the strict allowlist check, each with a control that must
be caught. Uses one real 42404f6 walk state (P1 tape 710002 b200_a500, t=18, a Standard pack open in ante 2) as the
base; skips without the step-1 tapes."""
from __future__ import annotations

import copy
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_support as S  # noqa: E402
import test_rs_allowlist as AL  # noqa: E402
import test_rs_p1_replay as R  # noqa: E402

WALK = os.path.join(S.TAPES, "w710002_b200_a500.jsonl.gz")


@pytest.fixture(scope="module")
def snap():
    S.require(WALK)
    s = {w["t"]: w for w in S.lines(WALK)}[18]["snap"]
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
            assert e["src"] in ("report", "notes_7")
