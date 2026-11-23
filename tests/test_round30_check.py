"""round30_check (round30_plan.md v4 sections 5-8 as amended by A1): the 5.3 purchase gate and prefix comparison, zero
fill, the screen and list checks, verified substitutions, the redemption rules, the Stage B schedule and verdict, the
sizing regions, and the readout -> panel route wiring. Synthetic games only: no game is played. The schedule tests read
the committed F1 list and boss list of 983000-985999 (files, no play)."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import sys
import types
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import dc_rule as dcr  # noqa: E402
import round29_check as r29  # noqa: E402
import round30_check as C  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
import rust_shop_panel as rsp  # noqa: E402

H = "a" * 40
DEAL = 980001
VESSEL, LEAF = "bl_final_vessel", "bl_final_leaf"
NORMAL = {LEAF: 100000.0, VESSEL: 300000.0, "bl_final_bell": 100000.0}   # Ante 8 base 50,000 x the boss mult (Red, White)

@pytest.fixture(autouse=True)
def _restore_environ():
    """Review r2 should-fix: rust_shop_panel.round30_precheck sets ROUND30_ADMISSION in os.environ for its workers (in
    the CLI it is the launch process's own environment); after an in-process call the whole environment is restored,
    a variable that started absent included, so no later test (Round 29's) inherits an admission."""
    saved = dict(os.environ)
    yield
    os.environ.clear()
    os.environ.update(saved)



def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def entry(step, visit, ante, voucher=dcr.DC, dollars=40):
    return {"seed": DEAL, "step": step, "visit": visit, "ante": ante, "dollars_in": dollars,
            "vouchers": [[voucher, 10, 0, 1]]}


def base_game(arm=C.CTRL) -> dict:
    """Two completed visits (NextRound at steps 3 and 7), entries at steps 1 / 5 / 9, a blind row ending at step 2."""
    ev = [{"phase": "shop", "action": "Buy", "step": 1}, {"phase": "shop", "action": "NextRound", "step": 3},
          {"phase": "shop", "action": "Reroll", "step": 5}, {"phase": "shop", "action": "NextRound", "step": 7}]
    phase = {0: "round_eval", 4: "round_eval", 8: "round_eval"}
    return {"arm": arm, "row": {"seed": DEAL, "shop_visits": 3, "blinds": 10, "won": 0, "steps": 10,
                                "visits": [{"ante": a, "dollars_in": 40} for a in (1, 2, 3)],
                                "dc": {k: 0 for k in dcr.BLOCK_KEYS}},
            "events": ev, "dc_entries": [entry(1, 1, 1, "v_overstock_norm"), entry(5, 2, 2), entry(9, 3, 3)],
            "dc_exec": [{"step": s, "type": 4 if s in phase else 5, "rule": "", "phase": phase.get(s, "shop")}
                        for s in range(10)],
            "blinds": [{"ante": 1, "slot": "Small", "end_step": 2}], "hands": [{"step": 0}, {"step": 6}],
            "rr_track": [], "dc_log": []}


def bought(g: dict, step=5, visit=2, ante=2) -> dict:
    t = copy.deepcopy(g)
    t["arm"] = C.TREAT
    t["row"]["dc"].update(bought=1, buy_ante=ante, buy_visit=visit, buy_step=step)
    return t


# ------------------------------------------------------------------------------------------------ 5.3
def test_prefix_equal_through_the_cut_passes_live():
    c = base_game()
    t = bought(c)
    t["events"][2:] = [{"phase": "shop", "action": "NextRound", "step": 6}]            # after S*: free to differ
    t["hands"][1] = {"step": 6, "x": 1}
    assert C.prefix_failures("x", c, t, C.purchase_live(c), None) == []


def test_prefix_earlier_visit_mismatch_fails():
    c = base_game()
    t = bought(c)
    t["events"][0] = {"phase": "shop", "action": "Sell", "step": 1}                      # visit 1, before the cut visit
    assert any("visit groups 1..1" in x for x in C.prefix_failures("x", c, t, C.purchase_live(c), None))


def test_prefix_rr_retention_timestamp_after_the_cut_is_ignored_before_it_fails():
    import replacement_rule as rao
    row = {c: "" for c in rao.RR_TRACK_COLUMNS}
    row.update(step=2)
    c = base_game()
    c["rr_track"] = [dict(row)]
    t = bought(c)
    after = dict(row)
    after.update(removed_step=8)                                                        # a removal recorded after S*
    t["rr_track"] = [after]
    assert C.prefix_failures("x", c, t, C.purchase_live(c), None) == []
    before = dict(row)
    before.update(removed_step=4)                                                       # recorded before S*
    t["rr_track"] = [before]
    assert any("rr_track" in x for x in C.prefix_failures("x", c, t, C.purchase_live(c), None))


def test_purchase_gate_missed_extra_and_wrong_visit():
    c = base_game()
    buy = C.purchase_live(c)
    assert buy == (2, 2, 5)
    assert any("purchase gate" in x for x in C.prefix_failures("x", c, copy.deepcopy(c), buy, None))      # missed
    assert any("not purchase-qualified" in x for x in C.purchase_gate("x", None, bought(c)))             # extra
    assert any("purchase gate" in x for x in C.purchase_gate("x", buy, bought(c, step=9, visit=3, ante=3)))


def test_purchase_live_reads_cash_and_ownership_from_the_entry_rows():
    c = base_game()
    for e in c["dc_entries"]:
        e["dollars_in"] = 20                                                            # below $25 + $10: never
    assert C.purchase_live(c) is None


def test_entries_reconcile_with_the_visits_and_the_executed_stream():
    """Review r1 finding 1: every visit-entry row is checked against the recorded visit (ante, cash), its pre-action
    step (the first shop step after a cash-out in the executed stream); a removed qualifying entry fails although the
    8.3 list check alone passes."""
    g = base_game()
    assert C.entry_failures("x", g) == []
    gone = copy.deepcopy(g)
    del gone["dc_entries"][1]                                                           # the qualifying entry removed
    L = {(DEAL, 1): "v_overstock_norm", (DEAL, 2): dcr.DC, (DEAL, 3): dcr.DC}
    assert C.list_failures("x", gone, L) == [] and C.purchase_live(gone) == (3, 3, 9)
    assert C.entry_failures("x", gone)
    cash = copy.deepcopy(g)
    cash["dc_entries"][1]["dollars_in"] = 30                                            # not the visit's dollars_in
    assert C.entry_failures("x", cash)
    step = copy.deepcopy(g)
    step["dc_entries"][1]["step"] = 6                                                   # not the visit's first shop step
    assert C.entry_failures("x", step)


def test_masked_dc_index_with_enough_cash_fails_the_control_gate():
    """Review r1 finding 1 (3.1): a Director's Cut slot with $35+ and its redeem index masked is an eligibility-gate
    failure in the control (never an ordinary non-qualified pair)."""
    g = base_game()
    g["dc_entries"][1]["vouchers"] = [[dcr.DC, 10, 0, 0]]
    assert any("eligibility" in x for x in C.entry_failures("x", g))
    with pytest.raises(r29.Refused):
        C.purchase_live(g)


def test_archive_prefix_applies_the_predicate_to_the_treatment_entry():
    """Review r1 finding 1: an archive-prefix fixture with the right visit and cash but the redeem bit cleared at S*
    fails (the predicate is applied to the treatment's actual entry)."""
    c = base_game()
    L = {(DEAL, 1): "v_overstock_norm", (DEAL, 2): dcr.DC, (DEAL, 3): dcr.DC}
    t = bought(c)
    assert C.prefix_failures("x", c, t, (2, 2), L) == []
    t["dc_entries"][1]["vouchers"] = [[dcr.DC, 10, 0, 0]]
    assert any("predicate" in x for x in C.prefix_failures("x", c, t, (2, 2), L))


def test_live_pairs_compare_the_lhf_fields_and_interim_consoles_are_redacted():
    """Review r1 should-fix: two live games compare every shared row field (the LHF summary fields included; archive
    fills keep Round 29's normalization); the per-chunk consoles print game keys, never the failure details."""
    a, b = base_game(), base_game()
    a["row"]["lhf_decisions"], b["row"]["lhf_decisions"] = 2, 3
    assert any("LHF" in x for x in C.end_to_end_failures("x", a, b, archive=False))
    assert any("LHF" in x for x in C.machine_failures("x", a, b))
    assert not any("LHF" in x for x in C.end_to_end_failures("x", a, b, archive=True))
    g = C.new_gates()
    g["dc"].append("copy 2 LHF2RR78AOa4 deal 983001: visit 3 slot v_hone is not the F1 list's v_directors_cut")
    lines = C.gate_lines(g, redact=True)
    assert lines[0] == "FAIL [dc] copy 2 deal 983001" and "v_hone" not in "".join(lines)


def test_diagnostic_steps_reconcile_with_the_post_purchase_network_decisions():
    t = bought(base_game(), step=5)
    t["dc_exec"][7].update(scripted=1, rule="AO")                                       # an AO swap after S*:
    t["row"]["dc"].update(diag_steps=[6, 7, 9], diag_decisions=3)                       # the decision before it
    assert C.diag_reconciliation({(1, DEAL): t}) == {"games": 1, "differ": []}
    t["row"]["dc"].update(diag_steps=[6, 9], diag_decisions=2)
    assert C.diag_reconciliation({(1, DEAL): t})["differ"] == [[1, DEAL]]


def test_plain_boss_list_command_refuses_the_held_block(capsys, tmp_path):
    assert C.main(["boss-list", "--deals", "953000", "953001", "--check", str(tmp_path)]) == 2


# ------------------------------------------------------------------------------------------------ zero fill (5.4)
def test_zero_fill_unplayed_pairs_enter_as_zero():
    ctrl = {(k, d): {"row": {"won": 0, "blinds": 10}} for k in C.COPIES for d in (1, 2)}
    treat = {(1, 1): {"row": {"won": 1, "blinds": 24}}}
    world = {key: treat.get(key, g) for key, g in ctrl.items()}
    est, s = C.deal_estimate(ctrl, world, [1, 2], lambda g: int(g["row"]["won"]))
    assert list(s) == [pytest.approx(1 / 3), 0.0] and est["nonzero_deals"] == 1
    assert est["summed_distribution"]["1"] == 1 and est["summed_distribution"]["0"] == 1


# ------------------------------------------------------------------------------------------------ 8.3 screen and list checks
def test_screen_check_fails_when_the_control_slot_shows_directors_cut():
    g = base_game()
    assert C.screen_control_failures("x", g)                                            # entries show DC
    for e in g["dc_entries"]:
        e["vouchers"] = [["v_overstock_norm", 10, 0, 1]]
    assert C.screen_control_failures("x", g) == []


def test_list_check_mismatch_fails_and_stops_after_a_redemption():
    g = base_game()
    L = {(DEAL, 1): "v_overstock_norm", (DEAL, 2): dcr.DC, (DEAL, 3): dcr.DC}
    assert C.list_failures("x", g, L) == []
    bad = dict(L)
    bad[(DEAL, 3)] = "v_hone"
    assert any("visit 3" in x for x in C.list_failures("x", g, bad))
    g["dc_exec"][6] = {"step": 6, "type": dcr.REDEEM, "rule": ""}                        # redeemed before visit 3
    assert C.list_failures("x", g, bad) == []


# ------------------------------------------------------------------------------------------------ section 6
def rerolled_game(original=VESSEL, selected=LEAF) -> dict:
    """The recorded shape of a live reroll (deal 980066, copy 1: RerollBoss at 130 and SelectBlind at 131, both at
    blind select, the Ante 8 Boss row entered at 132)."""
    t = bought(base_game(), step=5)
    n = len(t["dc_exec"])
    t["row"].update(steps=n + 2)
    t["row"]["dc"].update(rerolled=1, reroll_step=n, boss_original=original, boss_selected=selected, dc_steps=2,
                          gate_failures=0, boss_returned=selected, reroll_dollars_before=30, reroll_dollars_after=20)
    t["dc_exec"][5] = {"step": 5, "type": dcr.REDEEM, "rule": dcr.RULE, "key": dcr.DC}
    t["dc_exec"].append({"step": n, "type": dcr.REROLL_BOSS, "rule": dcr.RULE, "key": "", "scripted": 1,
                         "phase": "blind_select"})
    t["dc_exec"].append({"step": n + 1, "type": C.SELECT_BLIND, "rule": "", "key": "", "scripted": 0,
                         "phase": "blind_select"})
    t["blinds"].append({"ante": 8, "slot": "Boss", "blind_key": selected, "target": NORMAL[selected],
                        "entry_step": n + 2, "end_step": n + 3, "entry_dollars": 20, "outcome": "beaten"})
    t["dc_log"] = [{"kind": "purchase", "step": 5, "ante": 2, "visit": 2, "cost": dcr.PRICE, "dollars_before": 40,
                    "dollars_after": 30},
                   {"kind": "reroll", "step": n, "boss_original": original, "boss_returned": selected, "due": 1,
                    "engine_flag": 1, "target_want": NORMAL[selected], "dollars_before": 30, "dollars_after": 20,
                    "boss_rerolled": 1, "d6": [], "d7b_compat": [], "counters": [], "d7b_fixed": []},
                   {"kind": "reroll_d4", "d4_select": 1, "d4_hand": 1, "d4_row": 1, "boss_selected_live": selected}]
    return t


def test_verified_substitution_passes_and_a_wrong_dc_event_fails():
    t = rerolled_game()
    assert C.dc_failures("x", t, DEAL, list_key=lambda d: VESSEL) == []
    assert C.dc_failures("x", t, DEAL, list_key=lambda d: "bl_final_acorn")             # original != boss list
    w = rerolled_game()
    w["dc_log"][1]["boss_returned"] = "bl_final_bell"                                    # event != selected row
    assert C.dc_failures("x", w, DEAL, list_key=lambda d: VESSEL)
    w = rerolled_game()
    w["dc_log"][1]["target_want"] = 999.0                                                # wrong live target
    assert C.dc_failures("x", w, DEAL, list_key=lambda d: VESSEL)
    w = rerolled_game()
    w["dc_log"] = w["dc_log"][:1] + w["dc_log"][2:]                                      # a missing reroll event
    assert C.dc_failures("x", w, DEAL, list_key=lambda d: VESSEL)


def test_substitution_gates_reconcile_every_type21_step_and_compute_the_normal_target():
    """Review r1 finding 2: an unlabeled executed type 21, a wrong target written consistently into both records, and a
    block reroll step moved on its own each fail; the normal target is computed from the boss key."""
    ok = lambda t: C.dc_failures("x", t, DEAL, list_key=lambda d: VESSEL)  # noqa: E731
    assert ok(rerolled_game()) == []
    t = rerolled_game()
    t["dc_exec"][7] = {"step": 7, "type": dcr.REROLL_BOSS, "rule": "", "phase": "blind_select"}   # an extra RerollBoss
    assert ok(t)
    t = rerolled_game()
    t["blinds"][-1]["target"] = t["dc_log"][1]["target_want"] = 99999.0                  # both records agree, wrongly
    assert ok(t)
    t = rerolled_game()
    t["row"]["dc"]["reroll_step"] = 3                                                    # the block's step alone
    assert ok(t)
    t = rerolled_game()
    t["blinds"][-1]["entry_step"] = t["dc_log"][1]["step"]                               # the Boss row before the reroll
    assert ok(t)


def test_dc_gate_rejects_a_control_reroll_a_false_engine_flag_and_a_reroll_off_the_boss_select():
    """Review r2 blocker 1 (A1.1): an executed RerollBoss in the control, labelled or not; a treatment reroll whose
    pre-check read a false (or no) engine flag; a reroll before the Ante 8 Boss's own select interval (a hand played
    in between); and a D4 record whose live selected blind is not the Boss row's each fail the gate."""
    ok = lambda t: C.dc_failures("x", t, DEAL, list_key=lambda d: VESSEL)  # noqa: E731
    assert ok(base_game()) == [] and ok(rerolled_game()) == []
    for rule in ("", dcr.RULE):
        c = base_game()
        c["dc_exec"][6] = {"step": 6, "type": dcr.REROLL_BOSS, "rule": rule, "phase": "blind_select", "scripted": 0}
        assert any("RerollBoss" in x for x in ok(c)), rule
    for flag in (0, None):
        t = rerolled_game()
        t["dc_log"][1]["engine_flag"] = flag
        assert any("engine flag" in x for x in ok(t)), flag
    t = rerolled_game()
    del t["dc_log"][1]["engine_flag"]
    assert any("engine flag" in x for x in ok(t))
    t = rerolled_game()                                                                  # a hand between reroll and
    sel = t["dc_exec"][-1]                                                               # the Boss's own select
    t["dc_exec"][-1:] = [{"step": 11, "type": 0, "rule": "", "scripted": 0, "phase": "selecting_hand"},
                         {**sel, "step": 12}]
    t["blinds"][-1].update(entry_step=13, end_step=14)
    assert any("select interval" in x for x in ok(t))
    t = rerolled_game()
    t["dc_log"][2]["boss_selected_live"] = "bl_final_bell"
    assert any("D4" in x for x in ok(t))


def test_an_unrerolled_win_needs_the_normal_target():
    g = base_game()
    g["row"]["won"] = 1
    g["blinds"].append({"ante": 8, "slot": "Boss", "blind_key": VESSEL, "target": 300000, "entry_step": 8,
                        "end_step": 9, "outcome": "beaten"})
    assert C.target_failures("x", g) == []
    g["blinds"][-1]["target"] = 100000                                                   # Vessel's target is 6x
    assert C.target_failures("x", g)


def test_a_missing_required_reroll_fails_from_the_recorded_select_state():
    """Review r1 finding 2: a bought game that reaches the Ante 8 Boss with a listed boss and $10 or more must reroll;
    the recorded due flag is recomputed from the boss shown and the cash, and the pre-check record is required."""
    t = rerolled_game()
    t["row"]["dc"].update(rerolled=0, reroll_step=None, boss_selected=VESSEL, dc_steps=1, boss_returned=None,
                          reroll_dollars_before=None, reroll_dollars_after=None)
    del t["dc_exec"][-2]                                                                 # no RerollBoss row
    t["dc_exec"][-1]["step"] = 10                                                        # SelectBlind at 10
    t["row"]["steps"] = 11
    t["blinds"][-1].update(blind_key=VESSEL, target=300000.0, entry_dollars=30, entry_step=11, end_step=12)
    sel = {"kind": "boss_select", "step": 10, "boss_original": VESSEL, "rerolled": 0, "dollars_before": 30, "due": 0,
           "engine_flag": None}
    t["dc_log"] = [t["dc_log"][0], sel]
    ok = lambda g: C.dc_failures("x", g, DEAL, list_key=lambda d: VESSEL)  # noqa: E731
    assert any("reroll" in x for x in ok(t))                                             # due recomputed: 1
    t["dc_log"] = [t["dc_log"][0]]
    assert any("pre-check" in x for x in ok(t))                                          # no select record at all
    t["dc_log"] = [t["dc_log"][0], {**sel, "boss_original": LEAF}]
    t["blinds"][-1].update(blind_key=LEAF, target=100000.0)
    assert ok(t) == []                                                                   # unlisted: no reroll due
    t["dc_log"][1]["dollars_before"] = 9
    assert ok(t)                                                                         # cash is not the Boss row's
    t["dc_exec"][-1:] = [{"step": 10, "type": 9, "rule": "", "scripted": 0, "phase": "blind_select"},
                         {**t["dc_exec"][-1], "step": 11}]
    t["blinds"][-1].update(entry_step=12, end_step=13)
    t["dc_log"][1]["dollars_before"] = 25                                                # a joker sold at the select
    assert ok(t) == []                                                                   # (legal there, mask.rs:165)
    r = rerolled_game()                                                                  # a sale after the reroll
    r["dc_exec"][-1:] = [{"step": 11, "type": 9, "rule": "", "scripted": 0, "phase": "blind_select"},
                         {**r["dc_exec"][-1], "step": 12}]
    r["blinds"][-1].update(entry_step=13, end_step=14, entry_dollars=26)
    assert C.dc_failures("x", r, DEAL, list_key=lambda d: VESSEL) == []


def test_redemption_after_the_purchase_is_reported_before_it_fails():
    t = rerolled_game()
    t["dc_exec"][7] = {"step": 7, "type": dcr.REDEEM, "rule": "", "key": "v_hone"}       # after S* = 5
    assert C.dc_failures("x", t, DEAL, list_key=lambda d: VESSEL) == []
    assert C.redemption_report(t) == {"v_hone": 1}
    t["dc_exec"][3] = {"step": 3, "type": dcr.REDEEM, "rule": "", "key": "v_hone"}       # before S*
    assert any("before the DC purchase" in x for x in C.dc_failures("x", t, DEAL, list_key=lambda d: VESSEL))
    r = rerolled_game()
    r["dc_exec"][7] = {"step": 7, "type": dcr.REDEEM, "rule": "", "key": dcr.RETCON}
    assert any("Retcon" in x for x in C.dc_failures("x", r, DEAL, list_key=lambda d: VESSEL))
    c = base_game()
    c["dc_exec"][4] = {"step": 4, "type": dcr.REDEEM, "rule": "", "key": "v_hone"}       # any in the control
    assert any("control" in x for x in C.dc_failures("x", c, DEAL, list_key=lambda d: VESSEL))


def test_boss_list_agreement_counts_verified_substitutions_apart():
    import boss_list as bl
    lists = {1: ["a"] * 7 + [VESSEL]}
    rec = {(1, 8): {LEAF}}
    assert bl.agreement(lists, rec)["disagree"] == 1 and "substituted" not in bl.agreement(lists, rec)
    got = bl.agreement(lists, rec, {(1, 8): (VESSEL, LEAF)})
    assert (got["substituted"], got["disagree"]) == (1, 0)
    assert bl.agreement(lists, rec, {(1, 8): ("bl_final_acorn", LEAF)})["disagree"] == 1


def _won(g: dict, won: int, boss: str = VESSEL, rerolled: int = 0, original: str = VESSEL) -> dict:
    g = copy.deepcopy(g)
    g["row"]["won"] = won
    g["row"]["dc"].update(rerolled=rerolled, boss_original=original, boss_selected=boss)
    g["blinds"] = [{"ante": 8, "slot": "Boss", "blind_key": boss, "target": NORMAL[boss], "outcome": "beaten"}]
    return g


def test_mechanism_readout_splits_gains_by_reroll_keeps_unplayed_games_and_counts_agreement_per_copy():
    """Review r1 finding 7 (8.7-8.8): paired gains and losses split by whether the treatment rerolled; the boss table
    over every offered pair (zero-filled ones as kept); the agreement counted per copy (a verified reroll in one copy
    and the original boss in another are one substitution and one agreement)."""
    d = DEAL
    ctrl = {(k, d): _won(base_game(), 0) for k in C.COPIES}
    treat = {(1, d): _won(bought(base_game()), 1, LEAF, 1), (2, d): _won(bought(base_game()), 0)}
    ctrl[(2, d)] = _won(base_game(), 1)
    M = C.mechanism(ctrl, treat, [d], lambda dd: ["x"] * 7 + [VESSEL])
    gl = M["gains_losses"]
    assert gl["rerolled"]["1"] == {"gained": 1, "lost": 0} and gl["kept"]["2"] == {"gained": 0, "lost": 1}
    assert gl["kept"]["3"] == {"gained": 0, "lost": 0}
    table = M["by_boss"]
    assert sum(v["arrivals"] for k, v in table.items() if k.startswith("treatment|")) == 3       # copy 3 kept, unplayed
    ag = M["boss_list_agreement"]["treatment"]
    assert (ag["substituted"], ag["agree"], ag["disagree"]) == (1, 2, 0)


def test_purchase_cost_interest_lost_from_the_buy_visit_and_rr_swaps_apart():
    """Review r1 finding 7 (7.4): interest lost against the control over the visits after the buy visit, and RR's
    evaluations, rerolls and executed swaps after the purchase counted separately."""
    c, t = base_game(), bought(base_game(), step=5, visit=2)
    c["row"]["interest"], t["row"]["interest"] = "1 2 3 4", "1 2 1 0"
    rows = [{"kind": "eval", "step": 6}, {"kind": "eval", "step": 6}, {"kind": "reroll", "step": 6},
            {"kind": "eval", "step": 2}]
    t["rr_log"], c["rr_log"] = rows, rows[:1]
    t["rr_track"], c["rr_track"] = [{"step": 6}, {"step": 3}], []
    pc = C.purchase_cost({(1, DEAL): c}, {(1, DEAL): t})
    assert pc["interest_lost"] == {"total": 6, "per_buyer": 6.0}
    assert pc["rr_after_purchase"]["treatment"] == {"evaluations": 2, "rerolls": 1, "swaps": 1}
    assert pc["rr_after_purchase"]["control"] == {"evaluations": 1, "rerolls": 0, "swaps": 0}


def test_purchase_cost_counts_a_control_rr_firing_at_the_purchase_step():
    """Review r2 blocker 4 (7.4): RR stamps a firing's first step on every row, so a control firing at the control's
    first decision of the buy visit (step S*, where the treatment redeems Director's Cut) counts in full; the
    treatment counts only after S*."""
    c, t = base_game(), bought(base_game(), step=5, visit=2)
    c["row"]["interest"] = t["row"]["interest"] = "1 2 3"
    at = [{"kind": "eval", "step": 5}, {"kind": "eval", "step": 5}, {"kind": "reroll", "step": 5}]
    c["rr_log"], c["rr_track"] = at, [{"step": 5}]
    t["rr_log"], t["rr_track"] = at, [{"step": 5}]
    pc = C.purchase_cost({(1, DEAL): c}, {(1, DEAL): t})
    assert pc["rr_after_purchase"]["control"] == {"evaluations": 2, "rerolls": 1, "swaps": 1}
    assert pc["rr_after_purchase"]["treatment"] == {"evaluations": 0, "rerolls": 0, "swaps": 0}


def test_committed_boss_list_is_pinned_and_read_without_play(monkeypatch):
    import boss_list as bl
    monkeypatch.setattr(bl, "boss_list", lambda d: (_ for _ in ()).throw(AssertionError("played")))
    bl._CACHE.clear()  # noqa: SLF001
    assert len(bl.cached(983000)) == 8 and sha(bl.ROUND30_LIST) == bl.ROUND30_LIST_SHA256
    monkeypatch.setattr(bl, "ROUND30_LIST_SHA256", "0" * 64)
    bl._CACHE.clear()  # noqa: SLF001
    with pytest.raises(RuntimeError):
        bl.cached(983001)
    bl._CACHE.clear()  # noqa: SLF001


# ------------------------------------------------------------------------------------------------ Stage B lists and schedule
def test_stage_b_list_qualified_skip_check_screen_and_an_empty_copy():
    row = {"chunk": 0, "offered": [983001, 983002], "screen": [983005]}
    ctrl = {}
    for k in C.COPIES:
        for d in row["offered"]:
            g = base_game()
            g["row"]["seed"] = d
            for e in g["dc_entries"]:
                e["dollars_in"] = 40 if (k, d) == (1, 983001) else 0
            g["row"]["blinds"] = 3
            ctrl[(k, d)] = g
    got = C.stage_b_list(ctrl, row)
    assert got == {1: [983001, 983005], 2: [983005], 3: [983005]}
    hit = next((k, d) for k in (2, 3) for d in row["offered"] if int(C.h("r30skipB", k, d), 16) % 10 == 0) \
        if any(int(C.h("r30skipB", k, d), 16) % 10 == 0 for k in (2, 3) for d in row["offered"]) else None
    if hit:
        ctrl[hit]["row"]["blinds"] = 15
        assert hit[1] in C.stage_b_list(ctrl, row)[hit[0]]
    empty = C.stage_b_list(ctrl, {"chunk": 0, "offered": row["offered"], "screen": []})
    assert empty[3] == [] or hit and hit[0] == 3
    text = C.list_text({1: [983001], 2: [], 3: []})
    assert C.keyset({1: [983001], 2: [], 3: []}) == {(1, 983001)} and text.count("\n") == 1


def test_schedule_chunks_never_mix_blocks_and_screen_deals_follow_the_rules():
    L = C.f1_list(C.F1_B)
    rows = C.chunk_rows(1200, L, None)
    assert [len(r["offered"]) for r in rows] == [50] * 24
    off = [d for r in rows for d in r["offered"]]
    assert off == C.offered_list(C.BLOCK_B, L)[:1200]
    scr = [d for r in rows for d in r["screen"]]
    assert len(scr) == C.exact_m(1200, L, None) >= 20 and not set(scr) & set(off)
    assert all(not C.offered(d, L) and off[0] <= d <= off[-1] for d in scr)
    for i, r in enumerate(rows):
        for d in r["screen"]:
            covering = r["offered"][0] <= d <= r["offered"][-1]
            gap = i + 1 < len(rows) and r["offered"][-1] < d < rows[i + 1]["offered"][0]
            assert covering or gap
    last = C.chunk_rows(1220, L, None)
    assert len(last[-1]["offered"]) == 20                                               # the block's last chunk
    with pytest.raises(C.Refused):
        C.chunk_rows(1250, L, None)                                                     # 7.6 (ii) needs list 2


def test_screen_floor_tops_up_with_the_lowest_hashes_and_refuses_below_20():
    L = C.f1_list(C.F1_B)
    off = C.offered_list(C.BLOCK_B, L)
    got = C.screen_deals(C.BLOCK_B, off[0], off[49], L)
    pool = [d for d in range(off[0], off[49] + 1) if not C.offered(d, L)]
    hits = [d for d in pool if int(hashlib.sha256(f"r30screenB:{d}".encode()).hexdigest(), 16) % 40 == 0]
    assert len(got) == max(20, len(hits)) and set(hits) <= set(got)
    assert C.screen_deals(C.BLOCK_B, off[0], off[3], L) == [] or len(
        [d for d in range(off[0], off[3] + 1) if not C.offered(d, L)]) >= 20


def test_schedule_text_parses_and_a_tampered_schedule_fails():
    L = C.f1_list(C.F1_B)
    rows = C.chunk_rows(400, L, None)
    text = C.schedule_text(rows, ["mac"], "s" * 64, "", 400)
    meta, parsed = rsp.round30_parse_schedule(text.encode())
    assert meta == {"sizing_sha256": "s" * 64, "amendment_sha256": "-", "N_off": "400"}
    assert C.schedule_failures(parsed, 400, L, None) == []
    parsed[1]["screen"] = parsed[1]["screen"] + [parsed[1]["offered"][0] + 1]
    assert C.schedule_failures(parsed, 400, L, None)
    with pytest.raises(C.Refused):
        C.schedule_text(rows, ["mac", "linux"], "s" * 64, "", 400)


# ------------------------------------------------------------------------------------------------ 7.6 sizing
def test_sizing_matches_the_plans_scale_examples_and_regions():
    assert [C.n_sized(s)["N_sized"] for s in (0.081, 0.091, 0.154)] == [700, 850, 2400]
    assert C.n_sized(0.01)["N_sized"] == 400 and abs(C.DELTA - 0.009727) < 1e-6
    L = C.f1_list(C.F1_B)
    fast = dict(c=60, c0=40, t=70, u=60, q_buy=1.38, q_skip=0.05, f=1.42)
    got = C.classify(C.n_sized(0.05), fast, L, None, None)
    assert got["region"] == "launch" and got["N_off"] % 50 == 0 and got["N_off"] >= 400 and got["T_off"] <= 16
    slow = dict(fast, c=400, c0=400, t=400, u=400)
    assert C.classify(C.n_sized(0.091), slow, L, None, None)["region"] in ("council", "stop")
    assert C.classify(C.n_sized(0.154), fast, L, None, None)["region"] == "pending"     # two-block checks first
    assert C.classify(C.n_sized(0.154), fast, L, None, False)["region"] == "stop"
    assert C.classify(C.n_sized(0.2), fast, L, None, None)["region"] == "stop"          # N_sized > 2,440
    assert C.exposure_floor(13, 1200, 386) == 21


def test_hours_formula():
    inp = dict(c=1.0, c0=2.0, t=3.0, u=4.0, q_buy=0.5, q_skip=0.25, f=1.5)
    assert C.hours(100, 10, inp) == pytest.approx((300 + 150 + 100 + 120) * 1.5 / (12 * 3600))


# ------------------------------------------------------------------------------------------------ 8.5, 8.6
def test_verdict_order_and_exposure():
    def M(pl, pu, hu, rr=5):
        return {"P_W": {"lower": pl, "upper": pu}, "H_B": {"upper": hu}, "rerolls": {str(k): rr for k in C.COPIES}}
    floor = {str(k): 3 for k in C.COPIES}
    assert C.verdict_b(M(0.01, 0.02, 0.5), floor) == (C.HELPS, [C.HELPS])
    assert C.verdict_b(M(0.01, 0.02, 0.5, rr=2), floor) == (C.NEX, [C.NEX])
    assert C.verdict_b(M(0.01, 0.02, -0.1), floor) == (C.HARM, [C.HARM])
    assert C.verdict_b(M(-0.03, -0.01, -0.1), floor) == (C.HARM, [C.HARM, C.HURTS])
    assert C.verdict_b(M(-0.03, -0.01, 0.2), floor) == (C.HURTS, [C.HURTS])
    assert C.verdict_b(M(-0.01, 0.01, 0.2), floor) == (C.NMR, [C.NMR])
    assert C.verdict_b(M(0.0, 0.01, 0.2), floor) == (C.NMR, [C.NMR])                   # strict inequality


def test_sign_flip_is_seeded_and_sensible():
    s = np.array([1 / 3] * 30 + [0.0] * 70)
    a, b = C.sign_flip(s, n=20_000), C.sign_flip(s, n=20_000)
    assert a == b and a["p"] < 0.001
    assert C.sign_flip(np.array([1 / 3, -1 / 3] * 20), n=20_000)["p"] > 0.5


# ------------------------------------------------------------------------------------------------ readout -> panel wiring
class NS(types.SimpleNamespace):
    def __getattr__(self, k):
        return None


def sizing_doc(n=400) -> dict:
    return {"tool": rsp.ROUND30_SIZING_TOOL, "status": "PASS", "go": True, "build_head": H, "region": "launch",
            "N_off": n, "stop_rules": {"S1": False, "S2": False, "S3": False}, "s_plan": 0.08,
            "exposure_floor": {str(k): 1 for k in C.COPIES}}


def test_stage_b_readout_opens_the_panel_route(tmp_path, monkeypatch):
    """stage-b over the 8 scheduled chunks of N_off = 400 (check_chunk stubbed: every offered pair won by the treatment,
    one reroll per copy) writes a HELPS readout and a helps receipt that rust_shop_panel's panel precheck accepts; the
    precheck refuses another verdict, offset, arm or receipt."""
    monkeypatch.setattr(r29, "resolve", lambda p: Path(p))
    monkeypatch.setattr(r29, "rel", lambda p: str(p))
    szp = tmp_path / "sizing.json"
    szp.write_text(json.dumps(sizing_doc()))
    L = C.f1_list(C.F1_B)
    rows = C.chunk_rows(400, L, None)
    sched = tmp_path / "chunks.tsv"
    sched.write_text(C.schedule_text(rows, ["mac"], sha(szp), "", 400))
    table = tmp_path / "outs.tsv"
    table.write_text("chunk\tmachine\tcontrol_out\ttreatment_out\tlist_file\tlist_sha256\treceipt\treceipt_sha256\t"
                     "status\n" + "".join(f"{i}\tmac\tc{i}\tt{i}\tl{i}\tx\tr{i}\ty\tdone\n" for i in range(len(rows))))

    def game(arm, d, won, rr=0):
        dc = {k: 0 for k in dcr.BLOCK_KEYS}
        dc.update(rerolled=rr, boss_original=VESSEL if rr else "", boss_selected=LEAF if rr else "")
        return {"arm": arm, "row": {"seed": d, "blinds": 24 if won else 20, "won": won, "dc": dc}, "blinds": [],
                "hands": []}

    def chunk(r, row, head, inputs, Lx, stats, boss_of=None):
        keys = [(k, d) for k in C.COPIES for d in row["offered"] + row["screen"]]
        first = row["offered"][0] if row["chunk"] == 0 else None
        return ({x: game(C.CTRL, x[1], 0) for x in keys},
                {x: game(C.TREAT, x[1], int(x[1] in row["offered"]), int(x[1] == first)) for x in keys},
                C.new_gates(), [{"path": f"c{row['chunk']}", "sha256": "c" * 64, "ckpt": [],
                                 "doc": {"results": [{"arm": C.CTRL}]}},
                                {"path": f"t{row['chunk']}", "sha256": "d" * 64, "ckpt": [],
                                 "doc": {"results": [{"arm": C.TREAT}]}}])
    monkeypatch.setattr(C, "check_chunk", chunk)
    monkeypatch.setattr(C, "obelisk", lambda games, arm: [])
    out = tmp_path / "readoutB.json"
    args = ["stage-b", "--chunks", str(table), "--schedule", str(sched), "--schedule-sha256", sha(sched),
            "--sizing", str(szp), "--sizing-sha256", sha(szp), "--build-head", H, "--out", str(out)]
    assert C.main(args) == 0
    v = json.loads(out.read_text())
    assert (v["tool"], v["verdict"], v["build_head"], v["N_off"]) == (rsp.ROUND30_VERDICT_TOOL, C.HELPS, H, 400)
    assert v["measures"]["P_W"]["mean"] == pytest.approx(1.0) and len(v["chunks"]) == len(rows)
    assert 0 < v["measures"]["P_W"]["all_deal"]["share"] < 1
    assert C.main(args) == 2                                                            # computed once
    rp = r29.receipt_path(out)
    rsp.round30_receipt(str(rp), sha(rp), "helps", H, verdict_sha256=sha(out))

    def pre(**kw):
        a = NS(agents=list(rsp.ROUND30_AGENTS), arms=[C.TREAT], out=str(tmp_path / "panel"), round30_head=H,
               round30_verdict=str(out), round30_verdict_sha256=sha(out), round30_receipt=str(rp),
               round30_receipt_sha256=sha(rp), seed_offset=100000, seeds=300)
        for k, x in kw.items():
            setattr(a, k, x)
        monkeypatch.delenv(rss.ROUND30_ADMISSION_ENV, raising=False)
        return rsp.round30_precheck(a)

    assert pre() is None and json.loads(__import__("os").environ[rss.ROUND30_ADMISSION_ENV])["route"] == "panel"
    for bad in ({"seed_offset": 100001}, {"arms": [C.CTRL]}, {"round30_receipt_sha256": "0" * 64},
                {"agents": list(rsp.ROUND30_AGENTS[:2])}, {"round30_head": "b" * 40}):
        with pytest.raises(SystemExit):
            pre(**bad)
    nmr = tmp_path / "nmr.json"
    nmr.write_text(json.dumps({**v, "verdict": C.NMR}))
    with pytest.raises(SystemExit):
        pre(round30_verdict=str(nmr), round30_verdict_sha256=sha(nmr))


def test_stage_b_refuses_a_schedule_the_hash_rules_do_not_give(tmp_path, monkeypatch):
    monkeypatch.setattr(r29, "resolve", lambda p: Path(p))
    szp = tmp_path / "sizing.json"
    szp.write_text(json.dumps(sizing_doc()))
    L = C.f1_list(C.F1_B)
    rows = C.chunk_rows(400, L, None)
    rows[0]["screen"] = rows[0]["screen"][1:]
    sched = tmp_path / "chunks.tsv"
    sched.write_text(C.schedule_text(rows, ["mac"], sha(szp), "", 400))
    a = types.SimpleNamespace(sizing=str(szp), sizing_sha256=sha(szp), build_head=H, schedule=str(sched),
                              schedule_sha256=sha(sched), approval=None, approval_sha256=None, amendment=None,
                              amendment_sha256=None, list2=None)
    with pytest.raises(C.Refused):
        C.b_context(a)
    council = tmp_path / "council.json"
    council.write_text(json.dumps({**sizing_doc(), "region": "council"}))
    with pytest.raises(C.Refused):                                                     # council region: confirmation
        C.b_context(types.SimpleNamespace(**{**vars(a), "sizing": str(council), "sizing_sha256": sha(council)}))


# ------------------------------------------------------------------------------------------------ smoke and Stage A wiring
needs_archive = pytest.mark.skipif(not C.ARCHIVE.exists(), reason="the Round 29 archive is not on this machine")


@pytest.fixture(scope="module")
def ref_world():
    L = C.f1_list()
    W, prov = C.world()
    E, bad = C.eligibility(W, L)
    assert not bad
    return W, prov, E


def as_treatment(W: dict, E: dict, keys) -> dict:
    out = {}
    for key in keys:
        g = W[key]
        dc = {k: 0 for k in dcr.BLOCK_KEYS}
        if E[key]["buy"]:
            dc.update(bought=1, buy_ante=E[key]["buy"][0], buy_visit=E[key]["buy"][1], buy_step=10 ** 6,
                      rerolled=int(E[key]["reroll"]), diag_decisions=4, diag_changed=0)
        out[key] = {**g, "arm": C.TREAT, "row": {**g["row"], "dc": dc, "dc_steps": dc["bought"] + dc["rerolled"]},
                    "dc_entries": [], "dc_exec": [], "dc_log": []}
    return out


MANIFESTS: dict[str, dict] = {}


def stub_checks(monkeypatch, ref_world, games_by_path):
    W, prov, E = ref_world
    monkeypatch.setattr(C, "world", lambda archive=None: (W, prov))
    monkeypatch.setattr(r29, "resolve", lambda p: Path(p))
    monkeypatch.setattr(r29, "rel", lambda p: str(p))
    monkeypatch.setattr(r29, "list_binding_failures", lambda *a, **k: [])
    monkeypatch.setattr(r29, "finalized_failures", lambda o: [])
    monkeypatch.setattr(C, "read_outs", lambda paths: [{"path": p, "sha256": hashlib.sha256(p.encode()).hexdigest(),
                                                        "manifest": MANIFESTS.get(p, {})} for p in paths or []])
    monkeypatch.setattr(r29, "out_platform", lambda o: o["path"] if o["path"] in ("mac", "linux") else "mac")
    monkeypatch.setattr(C, "prefix_failures", lambda *a, **k: [])
    monkeypatch.setattr(C, "end_to_end_failures", lambda *a, **k: [])

    def checks(outs, arm, want, head, route, gates, inputs=None, platform=None, list_key=None):
        got = {}
        for o in outs:
            got.update(games_by_path[o["path"]])
        gates["complete"] += r29.set_failures(f"{arm} games", want, set(got))
        return got
    monkeypatch.setattr(C, "arm_checks", checks)
    monkeypatch.setattr(C, "ckpt_secs", lambda outs: {(k, g["arm"], d): 100.0 for o in outs
                                                      for (k, d), g in games_by_path[o["path"]].items()})


def crash_dir(tmp_path, name: str) -> tuple[Path, str]:
    d = tmp_path / name
    d.mkdir()
    (d / rsp.ROUND30_CRASH_MARKER).write_text(json.dumps({"tool": "round30 crash dir", "out": name}))
    return d, sha(d / rsp.ROUND30_CRASH_MARKER)


def test_crash_dirs_are_one_per_run_and_bound_to_its_launch(tmp_path):
    """Review r1 finding 6 (A1.6): each smoke out names its own crash-dir marker in its manifest; each given dir holds
    that marker and nothing else; one folder supplied for two runs fails."""
    (m, ms), (l, ls) = crash_dir(tmp_path, "mac"), crash_dir(tmp_path, "linux")
    outs = [{"path": "mac", "manifest": {"crash_marker_sha256": ms}},
            {"path": "linux", "manifest": {"crash_marker_sha256": ls}}]
    assert C.crash_failures([m, l], outs) == []
    assert C.crash_failures([m], outs)                                                  # one dir for two runs
    assert C.crash_failures([m, m], outs)
    assert C.crash_failures([m, l], [outs[0], {"path": "linux", "manifest": {"crash_marker_sha256": ms}}])
    assert C.crash_failures([m, l], [outs[0], {"path": "linux", "manifest": {}}])        # no launch-bound dir
    (l / "crash_x.json").write_text("{}")
    assert C.crash_failures([m, l], outs)                                               # a capture file


def test_smoke_extension_needs_its_receipt_bound_to_the_initial_outs(tmp_path, monkeypatch):
    """Review r1 finding 6: extension outputs count only with the PASS smoke-extension receipt binding the frozen lists
    and exactly the initial Mac and Linux outputs, named by every extension out's manifest (Round 29's rule)."""
    monkeypatch.setattr(r29, "resolve", lambda p: Path(p))
    names = rsp.ROUND30_LISTS["smoke"]
    init = [{"path": "m", "sha256": "1" * 64, "manifest": {}}, {"path": "l", "sha256": "2" * 64, "manifest": {}}]
    rp = tmp_path / "ext.receipt.json"
    rp.write_text(json.dumps({"tool": rsp.ROUND30_RECEIPT_TOOL, "gate": "smoke-extension", "status": "PASS",
                              "build_head": H, "binds": {"list_sha256": names["smoke.txt"],
                                                         "extension_sha256": names["smoke_ext.txt"],
                                                         "initial_results": ["1" * 64, "2" * 64]}}))
    ext = [{"path": "e", "sha256": "3" * 64, "manifest": {"inputs": {"receipt_sha256": sha(rp)}}}]
    assert C.extension_failures(str(rp), H, init, ext) == []
    assert C.extension_failures(None, H, init, ext)
    assert C.extension_failures(str(rp), H, init[:1], ext)                              # not these initial outs
    assert C.extension_failures(str(rp), H, init, [{**ext[0], "manifest": {"inputs": {"receipt_sha256": "x"}}}])


@needs_archive
def test_smoke_wiring_receipt_and_coverage(tmp_path, monkeypatch, ref_world):
    W, prov, E = ref_world
    first, ext = C.smoke_lists(E)
    games = as_treatment(W, E, C.keyset(first))
    stub_checks(monkeypatch, ref_world, {"mac": games, "linux": games})
    lst = str(C.LIST_DIR / "smoke.txt")
    (cm, ms), (cl, ls) = crash_dir(tmp_path, "crash_mac"), crash_dir(tmp_path, "crash_linux")
    deals = {"file_sha256": rsp.ROUND30_LISTS["smoke"]["smoke.txt"]}
    monkeypatch.setitem(MANIFESTS, "mac", {"crash_marker_sha256": ms, "deals": deals})
    monkeypatch.setitem(MANIFESTS, "linux", {"crash_marker_sha256": ls, "deals": deals})
    crash = [str(cm), str(cl)]
    out = tmp_path / "smoke.json"
    assert C.main(["smoke", "--list", lst, "--treatment", "mac", "--linux", "linux", "--crash-dir", *crash,
                   "--build-head", H, "--out", str(out)]) == 0
    rep = json.loads(out.read_text())
    assert rep["status"] == "PASS" and rep["covered"] and rep["stats"] == {"purchase_qualified": 18,
                                                                          "not_qualified": 6}
    rp = r29.receipt_path(out)
    rsp.round30_receipt(str(rp), sha(rp), "smoke", H, list_sha256=rsp.ROUND30_LISTS["smoke"]["smoke.txt"])
    key = next(k for k, g in games.items() if g["row"]["dc"]["bought"])                # purchases allowed; any
    lin = {**games[key], "row": {**games[key]["row"], "dc": {**games[key]["row"]["dc"], "buy_step": 7}}}
    assert C.machine_failures("x", games[key], games[key]) == []                        # dc difference fails
    assert C.machine_failures("x", games[key], lin)
    assert C.machine_failures("x", games[key], {**games[key], "dc_log": [{"kind": "purchase"}]})
    for g in games.values():                                                            # no reroll: extension route
        g["row"]["dc"]["rerolled"] = 0
    out2 = tmp_path / "smoke2.json"
    assert C.main(["smoke", "--list", lst, "--treatment", "mac", "--linux", "linux", "--crash-dir", *crash,
                   "--build-head", H, "--out", str(out2)]) == 0
    rp2 = r29.receipt_path(out2)
    rsp.round30_receipt(str(rp2), sha(rp2), "smoke-extension", H, need=("initial_results",),
                        list_sha256=rsp.ROUND30_LISTS["smoke"]["smoke.txt"],
                        extension_sha256=rsp.ROUND30_LISTS["smoke"]["smoke_ext.txt"])
    out3 = tmp_path / "smoke3.json"                                                    # Linux missing: invalid
    assert C.main(["smoke", "--list", lst, "--treatment", "mac", "--crash-dir", str(cm), "--build-head", H,
                   "--out", str(out3)]) == 1
    for g in games.values():
        g["row"]["dc"]["rerolled"] = 1
    assert C.main(["smoke", "--list", lst, "--treatment", "mac", "--linux", "linux", "--crash-dir", str(cm),
                   "--build-head", H, "--out", str(tmp_path / "smoke4.json")]) == 1          # one dir for two runs
    (cl / "crash_x.json").write_text("{}")                                             # a crash capture: invalid
    assert C.main(["smoke", "--list", lst, "--treatment", "mac", "--linux", "linux", "--crash-dir", *crash,
                   "--build-head", H, "--out", str(tmp_path / "smoke5.json")]) == 1


@needs_archive
def test_stage_a_wiring_measures_stops_and_a_sizing_record_the_launch_accepts(tmp_path, monkeypatch, ref_world):
    W, prov, E = ref_world
    treat_l, skip_l, rerun_l = C.stage_a_lists(E, prov)
    T = as_treatment(W, E, C.keyset(treat_l))
    S = as_treatment(W, E, C.keyset(skip_l))
    R = {key: {**W[key], "arm": C.CTRL} for key in C.keyset(rerun_l)}
    stub_checks(monkeypatch, ref_world, {"t": T, "s": S, "r": R})
    ckpt_outs(monkeypatch, tmp_path, {"t": T, "s": S, "r": R})
    out, szo = tmp_path / "readoutA.json", tmp_path / "sizing.json"
    args = ["stage-a", "--treatment", "t", "--skip", "s", "--rerun", "r", "--build-head", H, "--out", str(out),
            "--sizing-out", str(szo), "--wall-seconds", "6610", "--active-hours", "1.8361", "--smoke-receipt",
            smoke_receipt(tmp_path), *A2_ARGS]
    assert C.main(args) == 0
    rep, sz = json.loads(out.read_text()), json.loads(szo.read_text())
    M = rep["measures"]
    assert M["R_c"] == {"1": 13, "2": 13, "3": 25} and M["offered_deals"] == 386 and M["s_A"] == 0.0
    assert M["purchases"] == {"1": 186, "2": 177, "3": 170}
    assert sz["N_sized"] == 400 and sz["region"] == "launch" and sz["go"] is True
    assert sz["inputs"]["q_buy"] == pytest.approx(533 / 386) and sz["inputs"]["f"] == pytest.approx(1.42)
    inp = sz["inputs"]                                                                  # c scaled by the rerun ratio
    assert inp["c"] == pytest.approx(inp["archive"]["c"] * max(1.0, inp["rerun_ratio"])) and inp["archive"]["n_offered"] == 1158
    assert sz["readout_sha256"] == sha(out)
    assert rsp.round30_n_off(sz, H) == (sz["N_off"], "launch")
    assert sz["exposure_floor"] == {str(k): C.exposure_floor(r, sz["N_off"], 386)
                                    for k, r in ((1, 13), (2, 13), (3, 25))}
    assert C.main(args) == 2                                                            # computed once
    for k in (1, 2):                                                                    # S1: copy 1 under half of 13
        for key in [x for x in T if x[0] == 1 and T[x]["row"]["dc"]["rerolled"]][:8]:
            T[key]["row"]["dc"]["rerolled"] = 0
    d4 = tmp_path / "v4"
    d4.mkdir()
    ckpt_outs(monkeypatch, d4, {"t": T, "s": S, "r": R})
    out4, szo4 = tmp_path / "a4.json", tmp_path / "s4.json"
    assert C.main([*args[:9], "--out", str(out4), "--sizing-out", str(szo4), *args[13:]]) == 0
    s4 = json.loads(szo4.read_text())
    assert s4["stop_rules"]["S1"] is True and s4["go"] is False
    with pytest.raises(SystemExit):
        rsp.round30_n_off(s4, H)


A2_P = 5764                                             # the committed launcher timing file's treatment pause
A2_TIMING = ROOT / "notes/decisions/rust_port/round30/stageA/stageA_timing.txt"
A2_STATUS = ROOT / "notes/decisions/rust_port/round30/stageA/stageA_status.txt"
A2_TIMING_SHA = "ce3f6ff897310af37219b4a26a751b451050f359bf4926973e847f319e6d15f9"     # pinned in A2.1
A2_STATUS_SHA = "bdbd75c255c58a6c6dc8519f05c23c0373dae48a25d5e0d760ad472df4651050"
A2_KEYS = frozenset({(1, d) for d in (980170, 980266, 980485, 980708, 980776, 980844)} |   # A2.1 (b)
                    {(2, d) for d in (980012, 980067, 980162, 980243, 980350, 980433)})
A2_ARGS = ["--timing", str(A2_TIMING), "--timing-sha256", A2_TIMING_SHA, "--status", str(A2_STATUS),
           "--status-sha256", A2_STATUS_SHA]


def ckpt_outs(monkeypatch, tmp_path, games_by_path, edit=None, gz=False):
    """read_outs returns each out with real checkpoint files: one line per game (its row, identity and 100 s; the
    treatment's A2 spanning games P + 100 s), named <agent>_<arm>[_partXofY].jsonl as run_job writes them, each line
    over P in its own part (the launcher's pause hit one game per worker); `edit(path, copy, lines)` may change the
    lines first; `gz` writes the first such part gzipped."""
    import gzip
    outs = {}
    for p, games in games_by_path.items():
        d = tmp_path / f"ck_{p}"
        d.mkdir()
        files = []
        for k in C.COPIES:
            lines = [{"row": g["row"], "identity": g.get("identity"),
                      "seconds": A2_P + 100.0 if p == "t" and (k, dd) in A2_KEYS else 100.0}
                     for (kk, dd), g in sorted(games.items()) if kk == k]
            arm = next(iter(games.values()))["arm"]
            if edit:
                lines = edit(p, k, lines)
            over = lambda x: isinstance(x.get("seconds"), float) and x["seconds"] > A2_P  # noqa: E731
            parts = [[x] for x in lines if over(x)] + [[x for x in lines if not over(x)]]
            for i, part in enumerate(parts):
                f = d / (f"shop13c_s{k}+ov2_{arm}" + (f"_part{i}of{len(parts)}" if len(parts) > 1 else "") + ".jsonl")
                text = "".join(json.dumps(x) + "\n" for x in part)
                if gz and i == 0 and len(parts) > 1:
                    f = f.with_suffix(".jsonl.gz")
                    gz = False
                    with gzip.open(f, "wt") as fh:
                        fh.write(text)
                else:
                    f.write_text(text)
                files.append(f)
        outs[p] = {"path": p, "sha256": hashlib.sha256(p.encode()).hexdigest(), "ckpt": files}
    monkeypatch.setattr(C, "read_outs", lambda paths: [outs[p] for p in paths or []])


def smoke_receipt(d: Path, head: str = H, gate: str = "smoke") -> str:
    p = d / f"smoke_{gate}_{head[:4]}.receipt.json"
    if not p.exists():
        p.write_text(json.dumps({"tool": rsp.ROUND30_RECEIPT_TOOL, "gate": gate, "status": "PASS", "build_head": head,
                                 "binds": {"list_sha256": rsp.ROUND30_LISTS["smoke"]["smoke.txt"],
                                           "extension_sha256": ""}}))
    return str(p)


@needs_archive
def test_stage_a_timing_gate_before_sizing(tmp_path, monkeypatch, ref_world):
    """Review r1 finding 4: Stage A prices Stage B only from exactly one positive finite checkpoint timing per expected
    game, equal to the checked game (round29_check.ckpt_timings), checked before the evidence is declared valid; the
    wall time and active hours are validated inputs; the timing files are bound to the sizing record."""
    W, prov, E = ref_world
    treat_l, skip_l, rerun_l = C.stage_a_lists(E, prov)
    T = as_treatment(W, E, C.keyset(treat_l))
    S = as_treatment(W, E, C.keyset(skip_l))
    R = {key: {**W[key], "arm": C.CTRL} for key in C.keyset(rerun_l)}
    games = {"t": T, "s": S, "r": R}
    stub_checks(monkeypatch, ref_world, games)
    monkeypatch.setattr(C, "ckpt_secs", lambda outs: (_ for _ in ()).throw(AssertionError("Stage A used ckpt_secs")))

    def run(tag, edit=None, wall="6610", act="1.8361", receipt=None):
        mp = pytest.MonkeyPatch()
        try:
            d = tmp_path / tag
            d.mkdir()
            ckpt_outs(mp, d, games, edit)
            out, szo = d / "readoutA.json", d / "sizing.json"
            rc = C.main(["stage-a", "--treatment", "t", "--skip", "s", "--rerun", "r", "--build-head", H, "--out",
                         str(out), "--sizing-out", str(szo), "--wall-seconds", wall, "--active-hours", act,
                         "--smoke-receipt", receipt or smoke_receipt(tmp_path), *A2_ARGS])
            return rc, out, szo
        finally:
            mp.undo()
    rc, out, szo = run("ok")
    assert rc == 0 and szo.exists()
    sz = json.loads(szo.read_text())                     # 3 copies x 3 outs + the 12 spanning games' own parts
    assert sz["inputs"]["t"] == pytest.approx(100.0) and len(sz["inputs"]["timing_files"]) == 21
    rc, out, szo = run("dup_skip", lambda p, k, xs: xs + [{**xs[0], "seconds": 1.0}] if (p, k) == ("s", 1) else xs)
    assert rc == 1 and not szo.exists() and json.loads(out.read_text())["status"] == C.INVALID   # a duplicate line
    slow = lambda p, k, xs: xs + [{**xs[0], "seconds": 1.0}] if (p, k) == ("t", 1) else xs  # noqa: E731
    rc, out, szo = run("dup", slow)                                                       # a duplicate line
    assert rc == 1 and not szo.exists() and json.loads(out.read_text())["status"] == C.INVALID
    zero = lambda p, k, xs: [{**xs[0], "seconds": None}, *xs[1:]] if (p, k) == ("s", 2) else xs  # noqa: E731
    rc, out, szo = run("zero", zero)                                                      # missing seconds
    assert rc == 1 and not szo.exists()
    gone = lambda p, k, xs: xs[1:] if (p, k) == ("r", 3) else xs  # noqa: E731
    rc, out, szo = run("gone", gone)                                                      # a missing rerun sample
    assert rc == 1 and not szo.exists()
    for wall, act in (("nan", "3"), ("0", "3"), ("3600", "-1"), ("3600", "inf")):
        assert run(f"in_{wall}_{act}", wall=wall, act=act)[0] == 2
    # review r1 finding 6: the Stage A evidence binds the PASS smoke receipt its outs launched with
    assert run("rc1", receipt=smoke_receipt(tmp_path, gate="smoke-extension"))[0] == 2
    assert run("rc2", receipt=smoke_receipt(tmp_path, head="b" * 40))[0] == 2
    assert json.loads((tmp_path / "ok" / "readoutA.json").read_text())["inputs"]["smoke_receipt_sha256"] == \
        sha(smoke_receipt(tmp_path))


# ------------------------------------------------------------------------------------------------ A2: the battery pause
def a2_files(tmp_path, monkeypatch, timing=None, status=None, wall="6610", act="1.8361") -> types.SimpleNamespace:
    """The committed launcher files, or edited copies with A2's pins moved to them (so the named check, not the pin,
    refuses)."""
    monkeypatch.setattr(r29, "resolve", lambda p: Path(p))
    t, s = A2_TIMING, A2_STATUS
    if timing is not None or status is not None:
        t, s = tmp_path / "timing.txt", tmp_path / "status.txt"
        t.write_text(A2_TIMING.read_text() if timing is None else timing)
        s.write_text(A2_STATUS.read_text() if status is None else status)
        monkeypatch.setattr(C, "A2_TIMING_SHA256", sha(t))
        monkeypatch.setattr(C, "A2_STATUS_SHA256", sha(s))
    return types.SimpleNamespace(timing=str(t), timing_sha256=sha(t), status=str(s), status_sha256=sha(s),
                                 wall_seconds=wall, active_hours=act)


def a2_refused(a, what: str):
    with pytest.raises(C.Refused) as e:
        C.a2_pause(a, float(a.wall_seconds), float(a.active_hours))
    assert what in str(e.value), str(e.value)


def test_a2_pause_record_from_the_committed_launcher_files(tmp_path, monkeypatch):
    a = a2_files(tmp_path, monkeypatch)
    p = C.a2_pause(a, 6610.0, 1.8361)
    assert (p["P"], p["raw_wall"], p["active_wall"], p["treatment_run"]) == (5764, 12374, 6610, [1795419993, 1795431522])
    assert (p["paused_at"], p["resumed_at"]) == (C.a2_epoch("2026-11-23T08:21:35Z"), C.a2_epoch("2026-11-23T09:57:39Z"))
    assert (p["timing_sha256"], p["status_sha256"]) == (A2_TIMING_SHA, A2_STATUS_SHA)
    assert p["active_hours"] == 1.8361                       # 6610 / 3600 at the launcher's 4 decimals
    for act in ("1.8361", "1.83606"):                        # both log as 1.8361; the pinned wall supplies the hours
        assert C.a2_pause(a2_files(tmp_path, monkeypatch, act=act), 6610.0, float(act))["active_hours"] == 1.8361


def test_a2_pause_record_refusals(tmp_path, monkeypatch):
    """A2.1 (a), (e) and the pins: each failure is Refused naming its check."""
    a2_refused(a2_files(tmp_path, monkeypatch, wall="12374"), "A2 (e)")             # the raw wall, not the active one
    a2_refused(a2_files(tmp_path, monkeypatch, act="3.4372"), "A2 (e)")
    a2_refused(a2_files(tmp_path, monkeypatch, act="1.83616"), "A2 (e)")      # logs as 1.8362 at 4 decimals
    a = a2_files(tmp_path, monkeypatch)                                                 # sha256: given, bytes, pins
    a2_refused(types.SimpleNamespace(**{**vars(a), "timing_sha256": "0" * 64}), "A2: --timing")
    a2_refused(types.SimpleNamespace(**{**vars(a), "status_sha256": A2_TIMING_SHA}), "A2: --status")
    t = tmp_path / "pinned_but_edited.txt"
    t.write_text(A2_TIMING.read_text().replace("5764", "5700"))
    a2_refused(types.SimpleNamespace(**{**vars(a), "timing": str(t), "timing_sha256": sha(t)}), "A2: --timing")
    st, tm = A2_STATUS.read_text(), A2_TIMING.read_text()
    two = st + "2026-11-23T10:00:00Z PAUSED stageA_treatment (battery)\n2026-11-23T10:01:00Z RESUMED stageA_treatment\n"
    for tag, kw in (("two pause pairs", {"status": two}),
                    ("a skip pause line", {"status": st + "2026-11-23T11:00:00Z PAUSED stageA_skip (battery)\n"}),
                    ("no RESUMED line", {"status": st.replace("RESUMED", "noted")}),
                    ("resumed 5 s late", {"status": st.replace("09:57:39Z", "09:57:44Z")}),
                    ("pause outside the run", {"timing": tm.replace("1795431522", "1795425000")}),
                    ("skip paused", {"timing": tm.replace("1795431946 0", "1795431946 7")}),
                    ("rerun paused", {"timing": tm.replace("1795432367 0", "1795432367 1")}),
                    ("a missing row", {"timing": "\n".join(tm.splitlines()[:2]) + "\n"})):
        d = tmp_path / tag.replace(" ", "_")
        d.mkdir()
        a2_refused(a2_files(d, monkeypatch, **kw), "A2 (a)")


A2_OTHERS = [(3, 980_000 + i) for i in range(521)]
A2_SPAN = sorted(A2_KEYS)


def a2_sample(tmp_path, t=None, part_of=None, skip=None, gz=False):
    """Synthetic Stage A checkpoint lines for a2_correct: 521 treatment games at 100-149 s and the 12 spanning games
    at P + 100-133 s, each spanning game in its own part unless `part_of` says otherwise; a skip and a rerun sample."""
    import gzip
    t = t or {**{key: 100.0 + i % 50 for i, key in enumerate(A2_OTHERS)},
              **{key: A2_P + 100.0 + 3 * j for j, key in enumerate(A2_SPAN)}}
    part_of = part_of or (lambda key: f"_part{A2_SPAN.index(key)}of13" if key in A2_SPAN else "_part12of13")
    skip = skip or {(1, 981_000 + i): 90.0 + i for i in range(5)}
    rerun = {(2, 982_000 + i): 80.0 + i for i in range(5)}
    sets, secs = {}, {}
    for name, arm, games, parts in (("stageA_treatment.txt", C.TREAT, t, part_of),
                                    ("stageA_skip.txt", C.TREAT, skip, lambda key: ""),
                                    ("stageA_rerun.txt", C.CTRL, rerun, lambda key: "")):
        d = tmp_path / name.split(".")[0]
        d.mkdir(parents=True)
        files = {}
        for (k, deal), s in sorted(games.items()):
            files.setdefault(d / f"shop13c_s{k}+ov2_{arm}{parts((k, deal))}.jsonl", []).append(
                json.dumps({"row": {"seed": deal}, "seconds": s}) + "\n")
        for f, lines in files.items():
            if gz and name == "stageA_treatment.txt" and "_part0of" in f.name:
                with gzip.open(f.with_suffix(".jsonl.gz"), "wt") as fh:
                    fh.write("".join(lines))
            else:
                f.write_text("".join(lines))
        sets[name] = ([{"ckpt": sorted(d.iterdir())}], None)
        secs[name] = {(k, arm, deal): s for (k, deal), s in games.items()}
    return sets, secs, set(t)


A2_PAUSE = {"P": A2_P, "raw_wall": 12374, "active_wall": 6610}


def test_a2_clean_correction_replaces_exactly_the_twelve_spanning_timings(tmp_path):
    sets, secs, keys = a2_sample(tmp_path, gz=True)
    assert any(f.suffix == ".gz" for f in sets["stageA_treatment.txt"][0][0]["ckpt"])
    out, log = C.a2_correct(A2_PAUSE, sets, secs, keys)
    t_raw, t = secs["stageA_treatment.txt"], out["stageA_treatment.txt"]
    for j, (k, d) in enumerate(A2_SPAN):
        assert t[(k, C.TREAT, d)] == 100.0 + 3 * j
    assert all(t[(k, C.TREAT, d)] == t_raw[(k, C.TREAT, d)] for k, d in A2_OTHERS)
    assert out["stageA_skip.txt"] == secs["stageA_skip.txt"] and out["stageA_rerun.txt"] == secs["stageA_rerun.txt"]
    assert log["t_raw"] == pytest.approx(np.mean(list(t_raw.values())))
    assert log["t_corrected"] == pytest.approx(np.mean(list(t.values())))
    assert log["t_raw"] - log["t_corrected"] == pytest.approx(12 * A2_P / 533)
    assert log["summed_seconds_raw"] - log["summed_seconds_corrected"] == pytest.approx(12 * A2_P)
    assert log["wall_factor_raw"] == pytest.approx(12374 * 12 / log["summed_seconds_raw"])
    assert log["wall_factor_corrected"] == pytest.approx(6610 * 12 / log["summed_seconds_corrected"])
    assert [(x["copy"], x["deal"], x["raw"] - x["corrected"]) for x in log["spanning"]] == \
        [(k, d, A2_P) for k, d in A2_SPAN]


def test_a2_spanning_set_and_bounds_refusals(tmp_path):
    """A2.1 (b) and (c) on synthetic lines: each failure is Refused naming its check."""
    base = a2_sample(tmp_path / "base")[1]["stageA_treatment.txt"]
    t0 = {(k, d): s for (k, _, d), s in base.items()}
    first = A2_SPAN[0]
    cases = (("outside key over P", "A2 (b)", {"t": {**t0, A2_OTHERS[0]: A2_P + 120.0}}),
             ("two in one part", "A2 (b)", {"part_of": lambda key: "_part0of2" if key in A2_SPAN[:2] else
                                            f"_part{A2_SPAN.index(key)}of13" if key in A2_SPAN else "_part12of13"}),
             ("non-positive correction: raw = P is not over P", "A2 (b)", {"t": {**t0, first: float(A2_P)}}),
             ("skip line over P", "A2 (b)", {"skip": {(1, 981_000): A2_P + 1.0}}),
             ("between P/2 and P", "A2 (c)", {"t": {**t0, A2_OTHERS[0]: A2_P / 2 + 1}}),
             ("correction above the range", "A2 (c)", {"t": {**t0, first: A2_P + 500.0}}),
             ("correction below the range", "A2 (c)", {"t": {**t0, first: A2_P + 1.0}}))
    for tag, what, kw in cases:
        sets, secs, keys = a2_sample(tmp_path / tag.replace(" ", "_").replace("/", ""), **kw)
        with pytest.raises(C.Refused) as e:
            C.a2_correct(A2_PAUSE, sets, secs, keys)
        assert what in str(e.value), (tag, str(e.value))
    sets, secs, keys = a2_sample(tmp_path / "missing")                                  # 532 of 533 timings
    del secs["stageA_treatment.txt"][(3, C.TREAT, 980_000)]
    with pytest.raises(C.Refused, match=r"A2 \(c\)"):
        C.a2_correct(A2_PAUSE, sets, secs, keys)
    sets, secs, keys = a2_sample(tmp_path / "other")                                  # the line is not the timing
    secs["stageA_treatment.txt"][(first[0], C.TREAT, first[1])] += 1
    with pytest.raises(C.Refused, match=r"A2 \(b\)"):
        C.a2_correct(A2_PAUSE, sets, secs, keys)


def a2_stage_a(tmp_path, monkeypatch, ref_world, tag, edit=None, gz=False, wall="6610", act="1.8361"):
    W, prov, E = ref_world
    treat_l, skip_l, rerun_l = C.stage_a_lists(E, prov)
    games = {"t": as_treatment(W, E, C.keyset(treat_l)), "s": as_treatment(W, E, C.keyset(skip_l)),
             "r": {key: {**W[key], "arm": C.CTRL} for key in C.keyset(rerun_l)}}
    stub_checks(monkeypatch, ref_world, games)
    d = tmp_path / tag
    d.mkdir()
    ckpt_outs(monkeypatch, d, games, edit, gz)
    out, szo = d / "readoutA.json", d / "sizing.json"
    rc = C.main(["stage-a", "--treatment", "t", "--skip", "s", "--rerun", "r", "--build-head", H, "--out", str(out),
                 "--sizing-out", str(szo), "--wall-seconds", wall, "--active-hours", act, "--smoke-receipt",
                 smoke_receipt(tmp_path), *A2_ARGS])
    return rc, out, szo


@needs_archive
def test_a2_stage_a_logs_raw_and_corrected_timing_and_prices_the_corrected(tmp_path, monkeypatch, ref_world):
    vary = lambda p, k, xs: [{**x, "seconds": x["seconds"] + (i % 7) * 10.0} for i, x in enumerate(xs)] \
        if p == "t" else xs  # noqa: E731
    rc, out, szo = a2_stage_a(tmp_path, monkeypatch, ref_world, "clean", vary, gz=True, act="1.83606")
    assert rc == 0
    rep, sz = json.loads(out.read_text()), json.loads(szo.read_text())
    pc = sz["pause_correction"]
    assert pc == rep["pause_correction"]
    assert (pc["P"], pc["raw_wall"], pc["active_wall"]) == (5764, 12374, 6610)
    assert (pc["timing_sha256"], pc["status_sha256"]) == (A2_TIMING_SHA, A2_STATUS_SHA)
    assert sorted((x["copy"], x["deal"]) for x in pc["spanning"]) == A2_SPAN
    assert all(x["raw"] - x["corrected"] == 5764 and 100 <= x["corrected"] <= 160 for x in pc["spanning"])
    assert pc["t_raw"] - pc["t_corrected"] == pytest.approx(12 * 5764 / 533)
    assert sz["inputs"]["t"] == pytest.approx(pc["t_corrected"]) and pc["f"] == sz["inputs"]["f"]
    M = rep["measures"]                                     # quantiles and the wall factor on the corrected seconds
    assert M["timing"]["stageA_treatment.txt"]["max"] == 160.0 and M["wall_seconds"] == 6610
    assert M["wall_factor"] == pytest.approx(pc["wall_factor_corrected"])
    assert pc["wall_factor_raw"] == pytest.approx(12374 * 12 / pc["summed_seconds_raw"])
    assert pc["summed_seconds_raw"] - pc["summed_seconds_corrected"] == pytest.approx(12 * 5764)
    disc, cls = pc["raw_t_disclosure"], sz["classification"]
    assert disc["governs"] is False and disc["t"] == pc["t_raw"] and disc["region"]
    assert cls["M"] is not None and cls["T"] == C.hours(sz["N_sized"], cls["M"], sz["inputs"])
    assert disc["T"] == C.hours(sz["N_sized"], cls["M"], {**sz["inputs"], "t": pc["t_raw"]}) > cls["T"]
    assert sz["active_hours"] == 1.8361 == rep["stop_rules"]["S3"]["active_hours"]   # the pinned wall's logged hours
    assert any(f.endswith(".jsonl.gz") for f in sz["inputs"]["timing_files"])


@needs_archive
def test_a2_frozen_treatment_timing_gate_decides_before_the_correction(tmp_path, monkeypatch, ref_world):
    """Sol code review r1 blocking 1: a frozen treatment timing gate failure is INVALID EVIDENCE (rc 1) with the usual
    diagnostic readout, even where the A2 correction checks would also fail; A2 runs only on frozen PASS."""
    t1 = lambda f: lambda p, k, xs: f(xs) if (p, k) == ("t", 1) else xs  # noqa: E731
    cases = (("t_dup", t1(lambda xs: xs + [{**xs[0], "seconds": 1.0}])),
             ("t_missing", t1(lambda xs: xs[1:])),
             ("t_mismatch", t1(lambda xs: [{**xs[0], "identity": {"other": 1}}, *xs[1:]])),
             ("t_extra_over_P", t1(lambda xs: xs + [{**xs[0], "row": {**xs[0]["row"], "seed": 999_999},
                                                    "seconds": A2_P + 500.0}])),
             ("t_zero", t1(lambda xs: [{**xs[0], "seconds": 0.0}, *xs[1:]])),
             ("t_inf", t1(lambda xs: [{**xs[0], "seconds": float("inf")}, *xs[1:]])))
    for tag, edit in cases:
        rc, out, szo = a2_stage_a(tmp_path, monkeypatch, ref_world, tag, edit=edit)
        assert rc == 1 and not szo.exists(), tag
        rep = json.loads(out.read_text())
        assert rep["status"] == C.INVALID and rep["failures"]["complete"] and "pause_correction" not in rep, tag


@needs_archive
def test_a2_stage_a_refuses_before_writing_anything(tmp_path, monkeypatch, ref_world):
    """A2.1 (g): an A2 failure is Refused (rc 2) with neither the readout nor the sizing record written."""
    one_more = lambda p, k, xs: [{**xs[0], "seconds": 5800.0}, *xs[1:]] if (p, k) == ("t", 3) else xs  # noqa: E731
    for tag, kw in (("outside_key", {"edit": one_more}), ("raw_wall", {"wall": "12374"})):
        rc, out, szo = a2_stage_a(tmp_path, monkeypatch, ref_world, tag, **kw)
        assert rc == 2 and not out.exists() and not szo.exists(), tag


# ------------------------------------------------------------------------------------------------ 7.6 (ii) end to end
TRACKD_REPORT = ROOT / "notes/decisions/rust_port/round30/facts/block_check.json"   # 983000-985999, both machines


def block_report(edit=None) -> dict:
    """A Track D report of 953000-955999 in round30_block_check.py's shape: the committed 983000-985999 report (both
    machines' roots, two resolved unreadable Mac files) relabelled, then `edit(doc)`."""
    doc = json.loads(TRACKD_REPORT.read_text())
    doc["block"] = "953000-955999"
    if edit is not None:
        edit(doc)
    return doc


def amendment(tmp_path, pp: Path, n_off: int, inputs: dict, offers, name: str = "amendment.json", block=None):
    """A dated 7.6 (ii) amendment binding the pending record `pp` and the second block's evidence (synthetic files: an
    F1 list offering Director's Cut at Ante 2 on the deals `offers` picks, a boss list, the block check `block` or
    `block_report()`), with the exact schedule's body hash, M and T when the schedule exists."""
    import round30_schedule as rs30
    l2 = tmp_path / f"{name}.f1.tsv"
    l2.write_text("deal\tante\tengine\treplica\tagree\n" + "".join(
        f"{d}\t{a}\t{v}\t{v}\t1\n" for d in C.BLOCK_2 for a in range(1, 9)
        for v in [dcr.DC if (offers(d) and a == 2) else "v_hone"]))
    b2 = tmp_path / f"{name}.boss.tsv"
    b2.write_text("deal\tante\tboss\tgated\n" + "".join(f"{d}\t{a}\t{VESSEL if a == 8 else 'bl_hook'}\t0\n"
                                                       for d in C.BLOCK_2 for a in range(1, 9)))
    bc = tmp_path / f"{name}.block.json"
    bc.write_text(json.dumps(block_report() if block is None else block))
    doc = {"tool": rsp.ROUND30_AMENDMENT_TOOL, "N_off": n_off, "sizing_sha256": sha(pp), "logged": "2026-11-24",
           "f1_list": l2.name, "f1_list_sha256": sha(l2), "boss_list": b2.name, "boss_list_sha256": sha(b2),
           "block_check": bc.name, "block_check_sha256": sha(bc)}                      # beside the amendment file
    try:
        rows = rs30.chunk_rows(n_off, C.f1_list(C.F1_B), rs30.f1_rows(l2))
        m = sum(len(r["screen"]) for r in rows)
        doc.update(schedule_sha256=rs30.body_sha256(rows), M=m, T=rs30.hours(n_off, m, inputs))
    except C.Refused:
        doc.update(schedule_sha256="", M=None, T=None)
    am = tmp_path / name
    am.write_text(json.dumps(doc))
    return am, l2


def pending_record(tmp_path, s_a: float, inputs: dict) -> tuple[Path, dict]:
    nz = C.n_sized(s_a)
    pend = {"tool": rsp.ROUND30_SIZING_TOOL, "status": "PASS", "go": False, "build_head": H, "region": "pending",
            "N_off": None, "stop_rules": {"S1": False, "S2": False, "S3": False}, **nz, "inputs": inputs,
            "R_c": {"1": 13, "2": 13, "3": 25}, "offered_deals_A": 386}
    pp = tmp_path / f"pending_{s_a}.json"
    pp.write_text(json.dumps(pend))
    return pp, nz


def test_failed_second_block_checks_record_s3(tmp_path, monkeypatch):
    """Review r1 finding 5 (7.6 (ii)): the sizing step recomputes the second block's checks from the amendment's own
    evidence; a block offering under 25% (231 of 3,000 deals at N_off 1,250) or too few deals records S3 and a stop
    region instead of a council record or an exception."""
    monkeypatch.setattr(r29, "resolve", lambda p: Path(p))
    fast = dict(c=60.0, c0=40.0, t=70.0, u=60.0, q_buy=1.38, q_skip=0.05, f=1.42)
    pp, nz = pending_record(tmp_path, 0.11, fast)
    assert nz["N_sized"] == 1250
    no_scan = block_report(BAD_REPORTS["empty scans"])                                  # review r2 blocker 3
    for name, offers, block in (("low_share.json", lambda d: d < 953231, None),
                                ("too_few.json", lambda d: d < 953020, None),
                                ("no_scan.json", lambda d: d % 3 == 0, no_scan)):
        am, l2 = amendment(tmp_path, pp, 1250, fast, offers, name, block=block)
        fin = tmp_path / f"sizing_{name}"
        assert C.main(["sizing", "--pending", str(pp), "--pending-sha256", sha(pp), "--list2", str(l2), "--build-head",
                       H, "--amendment", str(am), "--amendment-sha256", sha(am), "--out", str(fin)]) == 0
        sz = json.loads(fin.read_text())
        assert sz["region"] == "stop" and sz["stop_rules"]["S3"] is True and sz["go"] is False and sz["N_off"] is None
        assert sz["two_block_failures"]


def _drop_root(doc, host, suffix):
    doc["scans"][host]["roots"] = {r: v for r, v in doc["scans"][host]["roots"].items() if not r.endswith(suffix)}


BAD_REPORTS = {
    "empty scans": lambda d: d.update(scans={"linux": {}, "mac": {}}),
    "no Mac": lambda d: d["scans"].pop("mac"),
    "Mac ~/jru missing": lambda d: _drop_root(d, "mac", "/jru"),
    "Linux worktree list missing": lambda d: d["scans"]["linux"]["roots"].pop(
        next(r for r in d["scans"]["linux"]["roots"] if r.startswith("files-from:"))),
    "a root not read": lambda d: d["scans"]["linux"]["roots"]["/home/lostcase/balatro_backup"].update(exists=False),
    "unexplained hit": lambda d: d["unexplained"].append({"host": "mac", "path": "x", "kind": "number"}),
    "unreadable file": lambda d: d["unreadable"].append({"path": "x", "error": "EOF"}),
    "unresolved scan error": lambda d: d.update(unreadable_resolved=[]),
    "hit count mismatch": lambda d: d["scans"]["linux"].update(hits=d["scans"]["linux"]["hits"] + 1),
    "an unexplained class": lambda d: d["hits"][0].update({"class": "unexplained"}),
    "no refs searched": lambda d: d.update(refs_searched=0),
}


@pytest.mark.parametrize("what", sorted(BAD_REPORTS))
def test_two_block_gate_rejects_missing_or_contradictory_trackd_evidence(tmp_path, monkeypatch, what):
    """Review r2 blocker 3 (7.6 (ii)): the second block's Track D report must show both machines' required roots read,
    no unexplained hit and no unresolved unreadable file, with hit counts that agree; a PASS label alone is not
    evidence. The committed report's shape passes; each defect fails the shared gate."""
    import round30_schedule as rs30
    monkeypatch.setattr(r29, "resolve", lambda p: Path(p))
    fast = dict(c=60.0, c0=40.0, t=70.0, u=60.0, q_buy=1.38, q_skip=0.05, f=1.42)
    pp, nz = pending_record(tmp_path, 0.13, fast)
    L1 = C.f1_list(C.F1_B)
    good, _ = amendment(tmp_path, pp, nz["N_sized"], fast, lambda d: d % 3 == 0, "good.json")
    assert rs30.two_block_failures(json.loads(good.read_text()), nz["N_sized"], fast, L1, tmp_path)[0] == []
    am, _ = amendment(tmp_path, pp, nz["N_sized"], fast, lambda d: d % 3 == 0, "bad.json",
                      block=block_report(BAD_REPORTS[what]))
    failed = rs30.two_block_failures(json.loads(am.read_text()), nz["N_sized"], fast, L1, tmp_path)[0]
    assert any("block check" in x for x in failed), (what, failed)


def test_stage_b_precheck_rebuilds_the_exact_schedule(tmp_path, monkeypatch):
    """Review r1 finding 5: a schedule with the right sizing hash and offered count but a substituted deal outside the
    first 400 offered deals (correctly hashed) is refused at the launch boundary, before any game (a file test)."""
    szp = tmp_path / "sizing.json"
    szp.write_text(json.dumps(sizing_doc()))
    L = C.f1_list(C.F1_B)
    rows = C.chunk_rows(400, L, None)
    late = C.offered_list(C.BLOCK_B, L)[500]
    rows[0]["offered"] = sorted(rows[0]["offered"][1:] + [late])
    sched = tmp_path / "chunks.tsv"
    sched.write_text(C.schedule_text(rows, ["mac"], sha(szp), "", 400))
    lst = tmp_path / "control.txt"
    lst.write_text("".join(f"{ag} {d}\n" for ag in rsp.ROUND30_AGENTS for d in sorted(rows[0]["offered"] +
                                                                                     rows[0]["screen"])))
    monkeypatch.setattr(rsp, "round28_machine", lambda: "mac")
    monkeypatch.delenv(rss.ROUND30_ADMISSION_ENV, raising=False)
    x = NS(agents=list(rsp.ROUND30_AGENTS), arms=[C.CTRL], out=str(tmp_path / "o"), round30_head=H,
           round30_production="B", lh_deal_list=str(lst), list_sha256=sha(lst), round30_sizing=str(szp),
           round30_sizing_sha256=sha(szp), round30_schedule=str(sched), round30_schedule_sha256=sha(sched))
    with pytest.raises(SystemExit, match="schedule"):
        rsp.round30_precheck(x)
    assert rss.ROUND30_ADMISSION_ENV not in __import__("os").environ


def test_two_block_path_pending_amendment_sizing_schedule_and_the_b_precheck(tmp_path, monkeypatch):
    """A pending record (1,220 < N_sized <= 2,440), a dated amendment binding it and a (synthetic) second F1 list, the
    `sizing` step to a council record, the two-block schedule, b_context with the council's confirmation, and
    rust_shop_panel's Stage B precheck for a control chunk of the second block (a file test: no game)."""
    monkeypatch.setattr(r29, "resolve", lambda p: Path(p))
    monkeypatch.setattr(r29, "rel", lambda p: str(p))
    fast = dict(c=60.0, c0=40.0, t=70.0, u=60.0, q_buy=1.38, q_skip=0.05, f=1.42)
    nz = C.n_sized(0.13)
    assert 1220 < nz["N_sized"] <= 2440
    L1 = C.f1_list(C.F1_B)
    assert C.classify(nz, fast, L1, None, None)["region"] == "pending"
    pend = {"tool": rsp.ROUND30_SIZING_TOOL, "status": "PASS", "go": False, "build_head": H, "region": "pending",
            "N_off": None, "stop_rules": {"S1": False, "S2": False, "S3": False}, **nz, "inputs": fast,
            "R_c": {"1": 13, "2": 13, "3": 25}, "offered_deals_A": 386}
    pp = tmp_path / "sizing_pending.json"
    pp.write_text(json.dumps(pend))
    with pytest.raises(SystemExit):
        rsp.round30_n_off(pend, H)
    am, l2 = amendment(tmp_path, pp, nz["N_sized"], fast, lambda d: d % 3 == 0)
    fin = tmp_path / "sizing.json"
    base = ["sizing", "--pending", str(pp), "--pending-sha256", sha(pp), "--list2", str(l2), "--build-head", H]
    assert C.main([*base, "--amendment", str(am), "--amendment-sha256", sha(am), "--out", str(fin)]) == 0
    sz = json.loads(fin.read_text())
    assert (sz["region"], sz["N_off"], sz["go"]) == ("council", nz["N_sized"], True)
    assert sz["pending_sizing_sha256"] == sha(pp) and sz["amendment_sha256"] == sha(am)
    assert rsp.round30_n_off(sz, H) == (nz["N_sized"], "council")
    bad = tmp_path / "amendment_bad.json"                                              # binds no pending record
    bad.write_text(json.dumps({**json.loads(am.read_text()), "sizing_sha256": "0" * 64}))
    assert C.main([*base, "--amendment", str(bad), "--amendment-sha256", sha(bad), "--out",
                   str(tmp_path / "x.json")]) == 2
    sched = tmp_path / "chunks.tsv"
    two = ["--amendment", str(am), "--amendment-sha256", sha(am), "--list2", str(l2)]
    assert C.main(["schedule", "--sizing", str(fin), "--sizing-sha256", sha(fin), "--build-head", H, "--machines", "mac",
                   "--out", str(sched), *two]) == 0
    meta, rows = rsp.round30_parse_schedule(sched.read_bytes())
    assert meta["amendment_sha256"] == sha(am) and sum(len(r["offered"]) for r in rows) == nz["N_sized"]
    first = [r for r in rows if r["block"] == 983000]
    assert len(first[-1]["offered"]) == 20 and all(r["block"] == 953000 for r in rows[len(first):])
    assert all(C.BLOCK_2.start <= d <= C.BLOCK_2[-1] for r in rows[len(first):] for d in r["offered"] + r["screen"])
    ap = tmp_path / "approval.json"
    ap.write_text(json.dumps({rsp.ROUND30_APPROVAL_KEY: nz["N_sized"], "sizing_sha256": sha(fin),
                              "schedule_sha256": sha(sched)}))
    a = types.SimpleNamespace(sizing=str(fin), sizing_sha256=sha(fin), build_head=H, schedule=str(sched),
                              schedule_sha256=sha(sched), approval=str(ap), approval_sha256=sha(ap), amendment=str(am),
                              amendment_sha256=sha(am), list2=str(l2))
    ctx = C.b_context(a)
    assert ctx["amendment_sha256"] == sha(am) and ctx["region"] == "council" and len(ctx["rows"]) == len(rows)
    with pytest.raises(C.Refused):                                                     # no confirmation: refused
        C.b_context(types.SimpleNamespace(**{**vars(a), "approval": None, "approval_sha256": None}))
    # ruling 10: the second block's boss list is the amendment's committed one, read without play, at gate and report
    import boss_list as bl
    monkeypatch.setattr(bl, "boss_list", lambda d: (_ for _ in ()).throw(AssertionError("played")))
    assert ctx["boss_of"](953001) == ["bl_hook"] * 7 + [VESSEL]
    with pytest.raises(C.Refused):
        C.boss_list_of(953001)
    loose = tmp_path / "approval_loose.json"                                           # binds no schedule
    loose.write_text(json.dumps({rsp.ROUND30_APPROVAL_KEY: nz["N_sized"], "sizing_sha256": sha(fin)}))
    with pytest.raises(C.Refused):
        C.b_context(types.SimpleNamespace(**{**vars(a), "approval": str(loose), "approval_sha256": sha(loose)}))
    row = rows[len(first)]                                                             # a second-block control chunk
    lst = tmp_path / "control.txt"
    lst.write_text("".join(f"{ag} {d}\n" for ag in rsp.ROUND30_AGENTS for d in sorted(row["offered"] + row["screen"])))
    monkeypatch.setattr(rsp, "round28_machine", lambda: "mac")
    monkeypatch.delenv(rss.ROUND30_ADMISSION_ENV, raising=False)

    def pre(**kw):
        x = NS(agents=list(rsp.ROUND30_AGENTS), arms=[C.CTRL], out=str(tmp_path / "o"), round30_head=H,
               round30_production="B", lh_deal_list=str(lst), list_sha256=sha(lst), round30_sizing=str(fin),
               round30_sizing_sha256=sha(fin), round30_approval=str(ap), round30_approval_sha256=sha(ap),
               round30_amendment=str(am), round30_amendment_sha256=sha(am), round30_schedule=str(sched),
               round30_schedule_sha256=sha(sched))
        for k, v in kw.items():
            setattr(x, k, v)
        return rsp.round30_precheck(x)
    assert pre() is not None
    assert json.loads(__import__("os").environ[rss.ROUND30_ADMISSION_ENV])["amendment_sha256"] == sha(am)
    with pytest.raises(SystemExit):
        pre(round30_amendment=str(bad), round30_amendment_sha256=sha(bad))
    with pytest.raises(SystemExit):
        pre(round30_amendment=None, round30_amendment_sha256=None)
    with pytest.raises(SystemExit):
        pre(round30_approval=str(loose), round30_approval_sha256=sha(loose))
    # review r2 blocker 3: the launch boundary and b_context run the same Track D evidence check as sizing
    import round30_schedule as rs30
    monkeypatch.setitem(rs30.TRACKD_ROOTS, "mac", (*rs30.TRACKD_ROOTS["mac"], "/never_scanned"))
    with pytest.raises(C.Refused, match="block check"):
        C.b_context(a)
    with pytest.raises(SystemExit, match="block check"):
        pre()


# ------------------------------------------------------------------------------------------------ review r3 blocker
PIN = "323705a41edde16be2dd6e69e1b6ebf860075fa6"         # the build head code review r3 read
FREEZE_REFS = ("scripts/rust_scripted_shop.py", "scripts/rust_shop_panel.py", "notes/decisions/handoff.md",
               "notes/decisions/jackdaw_rust_upgrade_campaign.tsv", "notes/decisions/rust_port/round30_plan.md",
               "notes/decisions/rust_port/round30/amendment_A1.md", "notes/decisions/rust_port/shop26/stageC_prereg.md")
HELD = (953000, 955999)
HOMES = {"linux": "/home/lostcase/personal_projects/balatro_rl/", "mac": "/Users/garfield007/personal_projects/balatro_rl/"}
ROOTS = {"linux": ("/home/lostcase/personal_projects/balatro_rl", "/home/lostcase/balatro_backup",
                   "/home/lostcase/.config/systemd/user", "files-from:/home/lostcase/worktrees.lst"),
         "mac": ("/Users/garfield007/personal_projects/balatro_rl", "/Users/garfield007/balatro_backup",
                 "/Users/garfield007/jru")}


def pinned(path: str) -> bytes:
    import subprocess
    return subprocess.run(["git", "-C", str(ROOT), "show", f"{PIN}:{path}"], capture_output=True, check=True).stdout


def held_block_report(tmp_path, monkeypatch, name: str, extra: dict | None = None, args=()) -> tuple[int, Path]:
    """Review r3: round30_block_rescan.py on 953000-955999, its scans, refs and line reads all given the pinned commit's
    freeze references (plus `extra` {path: appended text}) as each source shapes them: both machines' scan outputs of
    whole files, one committed ref line by line. Returns (exit code, report path)."""
    import round30_block_check as bc
    import round30_block_rescan as R
    import round30_block_scan as bs
    texts = {p: pinned(p) for p in FREEZE_REFS}
    for p, t in (extra or {}).items():
        texts[p] = texts.get(p, b"") + t
    d = tmp_path / name
    d.mkdir()
    scans = {}
    for host, home in HOMES.items():
        hits: dict = {}

        def add(path, kind, value, ctx, hits=hits):
            k = (path, kind, value)
            if k in hits:
                hits[k]["count"] += 1
            else:
                hits[k] = {"path": path, "kind": kind, "value": value, "count": 1, "context": ctx()}
        for p, t in texts.items():
            bs.scan_buf(t, *HELD, add, home + p)
        scans[host] = d / f"{host}.json"
        scans[host].write_text(json.dumps({"host": host, "lo": HELD[0], "hi": HELD[1], "errors": [],
                                           "roots": {r: {"files": 100, "bytes": 10 ** 6, "exists": True}
                                                     for r in ROOTS[host]},
                                           "hits": sorted(hits.values(), key=lambda h: (h["path"], h["kind"]))}))
    lines = [(p, ln) for p, t in texts.items() for ln in t.split(b"\n")]

    def refs_scan(lo, hi):                                  # round30_block_check.refs_scan over the one ref
        agg: dict = {}
        for path, text in lines:
            def add(_p, kind, value, ctx, path=path):
                k = (path, kind, value)
                if k not in agg:
                    agg[k] = {"host": "git", "path": path, "kind": kind, "value": value, "count": 0, "context": ctx(),
                              "refs": ["origin/round30"]}
                agg[k]["count"] += 1
            bs.scan_buf(text, lo, hi, add)
        return list(agg.values()), ["origin/round30"]
    monkeypatch.setattr(bc, "refs_scan", refs_scan)
    monkeypatch.setattr(R, "list_refs", lambda: ["origin/round30"])
    monkeypatch.setattr(R, "grep_ref", lambda ref, lo, hi: lines)
    monkeypatch.setattr(R, "read_lines", lambda host, paths, lo, hi: {
        p: {"lines": [x.decode() for x in texts[p[len(HOMES[host]):]].split(b"\n")]} for p in paths})
    out = d / "block_check_953000_955999.json"
    return R.main(["--lo", str(HELD[0]), "--hi", str(HELD[1]), "--linux", str(scans["linux"]), "--mac",
                   str(scans["mac"]), "--out", str(out), *args]), out


def test_held_block_rescan_of_the_freeze_references_passes_sizing_and_the_b_precheck(tmp_path, monkeypatch):
    """Review r3 blocker: the documented Track D command for 953000-955999 classified Round 30's own held-block lines
    (ROUND30_HELD, the handoff reservation, the freeze row) as unexplained, so sizing at N_sized 1,250 recorded S3. The
    rescan wrapper names them: on the pinned commit's freeze references its report passes the shared gate, sizing reaches
    the council region and the Stage B precheck admits a second-block chunk. A foreign reservation or a game in the same
    files as Round 30's own lines (the same number, so the same scanner key) still fails, as does an unresolved
    unreadable file; Track D's own report is never written (a file test: no game)."""
    import round30_block_rescan as R
    import round30_schedule as rs30
    monkeypatch.setattr(r29, "resolve", lambda p: Path(p))
    monkeypatch.setattr(r29, "rel", lambda p: str(p))
    trackd_sha = sha(TRACKD_REPORT)
    rc, rep = held_block_report(tmp_path, monkeypatch, "pin")
    report = json.loads(rep.read_text())
    assert report["unexplained"] == [] and (rc, report["verdict"]) == (0, "PASS")
    assert rs30.block_check_failures(report, "953000-955999") == []
    cls = R.classes(*HELD)
    for p in FREEZE_REFS:                                   # every scanner window, in both shapes, is named
        t = pinned(p)
        ws = R.windows(HOMES["linux"] + p, "linux", t, *HELD) + [
            w for ln in t.split(b"\n") for w in R.windows(p, "git", ln, *HELD, ["origin/round30"])]
        assert all(R.classify(w, cls) != "unexplained" for w in ws), p
    assert {"round30_held_guard", "round30_held_note", "round30_plan", "round30_candidate"} <= \
        set(report["hits_by_class"])

    fast = dict(c=60.0, c0=40.0, t=70.0, u=60.0, q_buy=1.38, q_skip=0.05, f=1.42)
    pp, nz = pending_record(tmp_path, 0.11, fast)
    assert nz["N_sized"] == 1250

    def sizing(name, block):
        am, l2 = amendment(tmp_path, pp, 1250, fast, lambda d: d % 3 == 0, name, block=block)
        fin = tmp_path / f"sizing_{name}"
        assert C.main(["sizing", "--pending", str(pp), "--pending-sha256", sha(pp), "--list2", str(l2), "--build-head",
                       H, "--amendment", str(am), "--amendment-sha256", sha(am), "--out", str(fin)]) == 0
        return json.loads(fin.read_text()), fin, am, l2
    sz, fin, am, l2 = sizing("held.json", report)
    assert (sz["region"], sz["stop_rules"]["S3"], sz["go"], sz["two_block_failures"]) == ("council", False, True, [])
    sched = tmp_path / "chunks.tsv"
    assert C.main(["schedule", "--sizing", str(fin), "--sizing-sha256", sha(fin), "--build-head", H, "--machines",
                   "mac", "--out", str(sched), "--amendment", str(am), "--amendment-sha256", sha(am), "--list2",
                   str(l2)]) == 0
    _, rows = rsp.round30_parse_schedule(sched.read_bytes())
    row = next(r for r in rows if r["block"] == 953000)
    ap = tmp_path / "approval.json"
    ap.write_text(json.dumps({rsp.ROUND30_APPROVAL_KEY: 1250, "sizing_sha256": sha(fin), "schedule_sha256": sha(sched)}))
    lst = tmp_path / "control.txt"
    lst.write_text("".join(f"{ag} {d}\n" for ag in rsp.ROUND30_AGENTS for d in sorted(row["offered"] + row["screen"])))
    monkeypatch.setattr(rsp, "round28_machine", lambda: "mac")
    monkeypatch.delenv(rss.ROUND30_ADMISSION_ENV, raising=False)
    x = NS(agents=list(rsp.ROUND30_AGENTS), arms=[C.CTRL], out=str(tmp_path / "o"), round30_head=H,
           round30_production="B", lh_deal_list=str(lst), list_sha256=sha(lst), round30_sizing=str(fin),
           round30_sizing_sha256=sha(fin), round30_approval=str(ap), round30_approval_sha256=sha(ap),
           round30_amendment=str(am), round30_amendment_sha256=sha(am), round30_schedule=str(sched),
           round30_schedule_sha256=sha(sched))
    assert rsp.round30_precheck(x) is not None

    for name, extra in (                                   # each appended after Round 30's own line, same number
            ("foreign_reservation", {"notes/decisions/handoff.md": b"- **953000-955999 reserved for Round 31** (Stage B)\n"}),
            ("foreign_freeze_row", {"notes/decisions/jackdaw_rust_upgrade_campaign.tsv":
                                    b"2026-11-30T00:00:00Z\tfreeze\tRound 31 FROZEN: reserved 953000-955999\n"}),
            ("played", {"notes/decisions/jackdaw_rust_upgrade_campaign.tsv":
                        b"2026-11-30T01:00:00Z\tsmoke\tsmoke on deals 953000 and 955999: 2 games, rc 0\n"}),
            ("played_guard", {"scripts/rust_scripted_shop.py": b"PLAYED = [953000, 955999]  # games run\n"})):
        rc, rep = held_block_report(tmp_path, monkeypatch, name, extra)
        bad = json.loads(rep.read_text())
        assert (rc, bad["verdict"]) == (1, "FAIL"), name
        assert {h.get("source") for h in bad["unexplained"]} >= {"line pass, committed", "line pass, linux disk",
                                                                 "line pass, mac disk"}, name
        assert rs30.block_check_failures(bad, "953000-955999"), name
    sz, *_ = sizing("foreign.json", bad)
    assert sz["region"] == "stop" and sz["stop_rules"]["S3"] is True

    # a Round 30 line written after review fails until it is read by hand into a block-tagged --hand file
    row = {"notes/decisions/jackdaw_rust_upgrade_campaign.tsv":
           b"2026-11-24T00:00:00Z\tlog\tRound 30 fix r3 merged; the held block 953000-955999 still unplayed\n"}
    hand = tmp_path / "hand_953.json"
    hand.write_text(json.dumps({"block": "953000-955999", "rows": [
        {"class": "round30_held_note", "path": "notes/decisions/jackdaw_rust_upgrade_campaign.tsv",
         "substring": "the held block 953000-955999 still unplayed", "why": "Round 30's fix r3 merge row"}]}))
    assert held_block_report(tmp_path, monkeypatch, "late_row", row)[0] == 1
    rc, rep = held_block_report(tmp_path, monkeypatch, "late_row_hand", row, ("--hand", str(hand)))
    assert rc == 0 and json.loads(rep.read_text())["hand_list"][-1]["source"] == str(hand)
    hand.write_text(json.dumps({"block": "983000-985999", "rows": []}))
    with pytest.raises(SystemExit, match="not a hand file"):
        held_block_report(tmp_path, monkeypatch, "late_row_other", row, ("--hand", str(hand)))

    gz = "/Users/garfield007/x/s791001.jsonl.gz"            # an unreadable Mac file: resolved for this block only
    real_check = R.run_check

    def run_check(lo, hi, linux, mac, resolved, cls):
        m = json.loads(Path(mac).read_text())
        Path(mac).write_text(json.dumps({**m, "errors": [{"path": gz, "error": "EOFError()"}]}))
        return real_check(lo, hi, linux, mac, resolved, cls)
    monkeypatch.setattr(R, "run_check", run_check)
    rc, rep = held_block_report(tmp_path, monkeypatch, "unresolved")
    assert rc == 1 and rs30.block_check_failures(json.loads(rep.read_text()), "953000-955999")
    res = tmp_path / "resolved_953.json"
    res.write_text(json.dumps({"block": "953000-955999", "resolved": {gz: {"block_hits": 0}}}))
    rc, rep = held_block_report(tmp_path, monkeypatch, "resolved", args=("--resolved", str(res)))
    assert rc == 0 and rs30.block_check_failures(json.loads(rep.read_text()), "953000-955999") == []
    with pytest.raises(SystemExit, match="not a resolution file"):          # the 98[345]xxx resolutions
        held_block_report(tmp_path, monkeypatch, "first", args=("--resolved", str(R.FIRST_RESOLVED)))
    with pytest.raises(SystemExit, match="Track D"):
        R.main(["--lo", "953000", "--hi", "955999", "--linux", "x", "--mac", "y", "--out", str(TRACKD_REPORT)])
    assert sha(TRACKD_REPORT) == trackd_sha


@needs_archive
def test_measures_b_on_archived_games_with_the_obelisk_line_and_boss_agreement(ref_world):
    """measures_b unstubbed (Obelisk line, boss-list agreement with verified substitutions, per-boss tables, purchase
    cost) on 40 offered archived deals, the treatment a copy of the control with the qualified pairs marked bought."""
    W, prov, E = ref_world
    deals = sorted({d for (k, d), e in E.items() if e["offered"]})[:40]
    ctrl = {(k, d): {**W[(k, d)], "arm": C.CTRL} for k in C.COPIES for d in deals}
    treat = as_treatment(W, E, [x for x in ctrl if E[x]["buy"]])
    M = C.measures_b(ctrl, treat, deals, [], [(deals[0], deals[-1])], {"control": {}, "treatment": {}})
    assert M["P_W"]["mean"] == 0.0 and M["H_B"]["mean"] == 0.0 and M["P_W"]["nonzero_deals"] == 0
    assert M["boss_list_agreement"]["control"]["disagree"] == 0 and M["boss_list_agreement"]["control"]["agree"] > 0
    assert M["obelisk"]["control"] and all(isinstance(x, str) for x in M["obelisk"]["control"])
    assert M["purchases"] == {str(k): sum(1 for x in treat if x[0] == k) for k in C.COPIES}
    assert M["P_W"]["all_deal"]["share"] == pytest.approx(40 / (deals[-1] - deals[0] + 1))
