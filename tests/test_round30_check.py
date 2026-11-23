"""round30_check (round30_plan.md v4 sections 5-8 as amended by A1): the 5.3 purchase gate and prefix comparison, zero
fill, the screen and list checks, verified substitutions, the redemption rules, the Stage B schedule and verdict, the
sizing regions, and the readout -> panel route wiring. Synthetic games only: no game is played. The schedule tests read
the committed F1 list and boss list of 983000-985999 (files, no play)."""
from __future__ import annotations

import copy
import hashlib
import json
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


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def entry(step, visit, ante, voucher=dcr.DC, dollars=40):
    return {"seed": DEAL, "step": step, "visit": visit, "ante": ante, "dollars_in": dollars,
            "vouchers": [[voucher, 10, 0, 1]]}


def base_game(arm=C.CTRL) -> dict:
    """Two completed visits (NextRound at steps 3 and 7), entries at steps 1 / 5 / 9, a blind row ending at step 2."""
    ev = [{"phase": "shop", "action": "Buy", "step": 1}, {"phase": "shop", "action": "NextRound", "step": 3},
          {"phase": "shop", "action": "Reroll", "step": 5}, {"phase": "shop", "action": "NextRound", "step": 7}]
    return {"arm": arm, "row": {"seed": DEAL, "shop_visits": 3, "blinds": 10, "won": 0,
                                "dc": {k: 0 for k in dcr.BLOCK_KEYS}},
            "events": ev, "dc_entries": [entry(1, 1, 1, "v_overstock_norm"), entry(5, 2, 2), entry(9, 3, 3)],
            "dc_exec": [{"step": s, "type": 5, "rule": ""} for s in range(10)],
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
    t = bought(base_game(), step=5)
    n = len(t["dc_exec"])
    t["row"].update(steps=n + 1)
    t["row"]["dc"].update(rerolled=1, reroll_step=n, boss_original=original, boss_selected=selected, dc_steps=2,
                          gate_failures=0)
    t["dc_exec"][5] = {"step": 5, "type": dcr.REDEEM, "rule": dcr.RULE, "key": dcr.DC}
    t["dc_exec"].append({"step": n, "type": dcr.REROLL_BOSS, "rule": dcr.RULE, "key": ""})
    t["blinds"].append({"ante": 8, "slot": "Boss", "blind_key": selected, "target": 1000.0, "end_step": n + 1})
    t["dc_log"] = [{"kind": "purchase", "step": 5, "ante": 2, "visit": 2, "cost": dcr.PRICE, "dollars_before": 40,
                    "dollars_after": 30},
                   {"kind": "reroll", "step": n, "boss_original": original, "boss_returned": selected,
                    "target_want": 1000.0, "dollars_before": 30, "dollars_after": 20, "boss_rerolled": 1,
                    "d6": [], "d7b_compat": [], "counters": [], "d7b_fixed": []},
                   {"kind": "reroll_d4", "d4_select": 1, "d4_hand": 1, "d4_row": 1}]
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

    def chunk(r, row, head, inputs, Lx, stats):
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
