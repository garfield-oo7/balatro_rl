"""Round 31 checker (scripts/round31_check.py; round31_plan.md v3 section 4, F3(c), F6; amendment A1 item 1).

Fixture replays are world records (`round30_check.world`, pinned) copied and edited the way a replay would differ:
an `ld_log` stream, live steps on shop events, an LD action at the archived terminal candidate, a saved blind after
it. No game is played. Skipped where the Round 29 archive is absent."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round31_check as C  # noqa: E402
import round29_check as r29  # noqa: E402
import round31_lists as R  # noqa: E402


@pytest.fixture(scope="module")
def world():
    import round30_check as r30
    if not r30.ARCHIVE.exists():
        pytest.skip(f"no Round 29 archive at {r30.ARCHIVE}")
    W, prov = r30.world()
    return W, prov, R.classify(W)


HAND_KEY = [9, "Spades", "c_base", "", "", False, 0.0]   # a public card key (no chance card)


def ld_row(r: dict, row: str = "declined", acted: int = 0, u: float | None = None, reasons=None, static=False,
           board=("j_misprint",), offered=((0, 1),), exec_targets="0 1") -> dict:
    """An ld_log row at archived lh row `r`, as ld_rule writes it: the baseline decision fields copied from the lh_log
    row, the baseline and executed table indices (index 0 is the trace's action at every step), the execution record
    the play loop stamps (`live_*`), one ranked C1 candidate on an LD row, a chance joker on the board by default (route
    "high"); `static=True` empties the board (route "preview", U = best_score)."""
    board = () if static else board
    plain = R.plain(r)
    if reasons is None:
        reasons = [] if row == "ld" else (["mr_bones"] if plain else ["hidden"])
        if row != "ld" and "j_mr_bones" not in board and plain:
            board = (*board, "j_mr_bones")
    ex = (1, exec_targets) if acted else (r["lh_type"], r["lh_targets"])
    chosen = [int(i) for i in exec_targets.split()] if row == "ld" else None
    return {"row": row, "reasons": list(reasons), "seed": r["seed"], **{f: r[f] for f in C.CUT_FIELDS},
            "path": "lh2" if plain else "hidden", "u": u, "u_route": ("preview" if static else "high") if plain else "",
            "static": static if plain else None, "board": list(board), "hand": [HAND_KEY] * int(r["n_hand"]),
            "offered_disc": [list(t) for t in offered], "level": "C1" if row == "ld" else "",
            "cands": [[chosen, 0.5]] if chosen else [], "chosen": chosen,
            "would_type": 1 if row == "ld" else r["lh_type"], "would_targets": exec_targets if row == "ld" else r["lh_targets"],
            "base_type": r["lh_type"], "base_targets": r["lh_targets"], "base_index": 5 if acted else 0,
            "exec_index": 0, "exec_type": ex[0], "exec_targets": ex[1], "live_type": ex[0], "live_targets": ex[1],
            "acted": acted, "mode": "act"}


def replay_of(ref: dict) -> dict:
    """A replay record equal to the world record: live steps on events (synthetic, increasing, before every LH row)."""
    g = copy.deepcopy(ref)
    first = min([int(r["step"]) for r in g.get("lh_log", [])] or [10**6])
    steps = sorted({int(x["step"]) for x in g.get("rr_log", []) if "step" in x} | {0})
    g["events"] = [{**e, "step": i} for i, e in enumerate(g.get("events", []))]
    g["ld_log"] = []
    g["identity"] = {**g["identity"], "ld": {"mode": "act"}}
    g["row"] = {**g["row"], "ld_candidates": 0}
    g["trace"] = [[i, 0, f"h{i}"] for i in range(int(g["row"]["engine_steps"]))]
    g.setdefault("lhf_exec", [])                        # the LD arm records LHF's stream and zero summaries on a fill
    for f in r29.LHF_FIELDS:
        g["row"].setdefault(f, 0)
    return g


def trigger_key(world, pred=lambda k, v: True):
    W, prov, cls = world
    for k in sorted(cls):
        v = cls[k]
        if v["kind"] == "trigger" and pred(k, v):
            return k
    raise LookupError


def test_declined_only_replay_passes_end_to_end_and_one_action_fails(world):
    """Section 4 (Opus r1 should-fix 1): a replay whose LD rows all declined equals its control after the strip; one
    executed LD action fails the end-to-end comparison."""
    W, prov, cls = world
    k = trigger_key(world)
    ref, term = W[k], cls[k]["row"]
    rep = replay_of(ref)
    hand = C.control_hand(ref, term)
    rep["ld_log"] = [ld_row(term, u=float(hand["total"]) + 5)]
    c = C.game_check(k, ref, rep, prov[k] == "fill", "trigger", "pilot", check_identity=False)
    assert c["stops"] == {} and c["cut"] is None and c["counts"]["compared"] == 1
    bad = C.end_to_end_failures("x", ref, {**rep, "ld_log": [ld_row(term, "ld", 1, u=0.0)]}, prov[k] == "fill")
    assert any("executed LD action" in m for m in bad)
    rep2 = copy.deepcopy(rep)
    rep2["row"]["blinds"] = ref["row"]["blinds"] + 0
    rep2["hands"] = rep2["hands"][:-1]
    assert C.end_to_end_failures("x", ref, rep2, prov[k] == "fill")


def saved_replay(ref: dict, term: dict, shop_after: bool = True) -> dict:
    """A replay that discards at the terminal candidate and clears that blind (a same-ante shop after the cut)."""
    rep = replay_of(ref)
    cut = int(term["step"])
    rep["ld_log"] = [ld_row(term, "ld", 1, u=float(term["need"]) - 1)]
    rep["hands"] = [h for h in rep["hands"] if int(h["step"]) <= cut]
    for b in rep["blinds"]:
        if int(b["entry_step"]) <= cut < int(b["end_step"]):
            b.update(outcome="beaten", end_step=cut + 9)
    rep["row"] = {**rep["row"], "blinds": ref["row"]["blinds"] + 1}
    saved = next(b for b in rep["blinds"] if b["outcome"] == "beaten" and b["end_step"] == cut + 9)
    if rep["row"]["blinds"] == 24:                      # the Ante 8 Boss: the save wins the run
        rep["row"]["won"] = 1
        rep["game_end"] = [{**rep["game_end"][0], "outcome": "won"}]
    else:                                               # the next blind is lost: a consistent terminal record
        rep["blinds"].append({**saved, "blind_no": saved["blind_no"] + 1, "blind_index": saved["blind_index"] + 1,
                              "entry_step": cut + 11, "end_step": cut + 20, "outcome": "lost"})
    if shop_after:
        rep["events"].append({"seed": ref["row"]["seed"], "ante": term["ante"], "phase": "shop", "action": "NextRound",
                              "key": "", "set": "", "cost": "", "dollars": 3, "rule": "", "step": cut + 10})
        rep["row"]["visits"] = list(rep["row"]["visits"]) + [{"ante": term["ante"], "dollars_in": 3}]
        if int(term["ante"]) >= 3:                      # AO fires at that in-scope exit, as a real replay records
            last = rep["ao_log"][-1]
            rep["ao_log"].append({**last, "step": cut + 10, "visit": int(last["visit"]) + 1, "ante": term["ante"],
                                  "swaps": 0, "changed": 0})
            rep["row"]["ao_firings"] += 1
    return rep


def test_prefix_dig_with_a_same_ante_shop_after_the_cut_passes(world):
    """Sol r2 item 3: a Small or Big Blind dig that clears its blind and adds a same-ante shop after the cut passes the
    prefix comparison; copy 3 deal 980107 (cut at step 106, four Ante 6 shop rows already recorded) is one."""
    W, prov, cls = world
    for k in ((3, 980107), trigger_key(world, lambda k, v: v["cell"][1] in ("Small", "Big") and k != (3, 980107))):
        ref, term = W[k], cls[k]["row"]
        assert cls[k]["cell"][1] in ("Small", "Big")
        rep = saved_replay(ref, term)
        c = C.game_check(k, ref, rep, prov[k] == "fill", "trigger", "pilot", check_identity=False)
        assert c["stops"] == {} and c["cut"] == int(term["step"]) and c["blinds"] == 1, (k, c["stops"])
    assert int(cls[(3, 980107)]["row"]["step"]) == 106
    assert sum(1 for e in W[(3, 980107)]["events"] if int(e["ante"]) == 6) >= 4


@pytest.mark.parametrize("fault", ["missing", "extra", "no_step"])
def test_prefix_shop_fault_before_the_cut_fails(world, fault):
    W, prov, cls = world
    k = (3, 980107)
    ref, term = W[k], cls[k]["row"]
    rep = saved_replay(ref, term)
    if fault == "missing":
        del rep["events"][2]
    elif fault == "extra":
        rep["events"].insert(1, {**rep["events"][1], "step": 1})
    else:
        rep["events"][0].pop("step")
    c = C.game_check(k, ref, rep, prov[k] == "fill", "trigger", "pilot", check_identity=False)
    assert 2 in c["stops"] and any("shop" in m for m in c["stops"][2])


def test_cut_row_mismatch_is_stop_3_and_a_non_terminal_action_is_stop_4(world):
    W, prov, cls = world
    k = (3, 980107)
    ref, term = W[k], cls[k]["row"]
    rep = saved_replay(ref, term)
    row = next(r for r in rep["lh_log"] if int(r["step"]) == int(term["step"]))
    row["need"] += 1
    c = C.game_check(k, ref, rep, prov[k] == "fill", "trigger", "pilot", check_identity=False)
    assert set(c["stops"]) == {3}
    rep = saved_replay(ref, term)
    early = next(r for r in ref["lh_log"] if int(r["step"]) < int(term["step"]))
    rep["ld_log"].insert(0, ld_row(early, "ld", 1, u=float(early["need"]) - 1))
    c = C.game_check(k, ref, rep, prov[k] == "fill", "trigger", "pilot", check_identity=False)
    assert 4 in c["stops"]
    c = C.game_check(k, ref, saved_replay(ref, term), prov[k] == "fill", "none", "pilot", check_identity=False)
    assert 4 in c["stops"]                             # an LD action in a screen game


def test_stop_6_scope_through_the_cut_and_zero_ld_replays(world):
    """Amendment A1 item 1: U below the control total at a supported candidate through and including the cut, or in a
    zero-LD replay, stops; a candidate after the cut has no archived counterpart and does not."""
    W, prov, cls = world
    k = (3, 980107)
    ref, term = W[k], cls[k]["row"]
    total = float(C.control_hand(ref, term)["total"])
    rep = saved_replay(ref, term)
    rep["ld_log"][0]["u"] = total - 1
    assert 6 in C.game_check(k, ref, rep, False, "trigger", "pilot", check_identity=False)["stops"]
    rep = saved_replay(ref, term)
    later = {**term, "step": int(term["step"]) + 5}
    rep["ld_log"].append(ld_row(later, u=0.0))
    c = C.game_check(k, ref, rep, prov[k] == "fill", "trigger", "pilot", check_identity=False)
    assert 6 not in c["stops"] and c["coverage"] == [] and c["counts"]["rows"] == 1   # the after-cut row is out of scope
    rep = replay_of(ref)
    rep["ld_log"] = [ld_row(term, u=total - 1)]
    assert 6 in C.game_check(k, ref, rep, prov[k] == "fill", "trigger", "pilot", check_identity=False)["stops"]
    rep["ld_log"] = [ld_row(term, u=total + 1, static=True)]
    c = C.game_check(k, ref, rep, prov[k] == "fill", "trigger", "shadow", check_identity=False)
    assert any("static board" in m for m in c["coverage"])   # F3(c): equality on static boards


def test_stop_5_8_and_1(world):
    W, prov, cls = world
    k = (3, 980107)
    ref, term = W[k], cls[k]["row"]
    for edit in (dict(board=["j_mr_bones"]), dict(u=float(term["need"])), dict(u=None), dict(reasons=["the_hook"])):
        rep = saved_replay(ref, term)
        r = rep["ld_log"][0]
        if "u" in edit and edit["u"] is not None:
            r["u"] = edit["u"]
        elif "u" in edit:
            r["u"] = None
        if "board" in edit:
            r["board"] = edit["board"]
        if "reasons" in edit:
            r["reasons"] = edit["reasons"]
        assert 5 in C.game_check(k, ref, rep, False, "trigger", "pilot", check_identity=False)["stops"], edit
    rep = saved_replay(ref, term)
    rep["ld_log"][0]["exec_targets"] = "2 3"
    assert 8 in C.game_check(k, ref, rep, False, "trigger", "pilot", check_identity=False)["stops"]
    rep = saved_replay(ref, term)
    rep["row"]["dead_end"] = 1
    assert 8 in C.game_check(k, ref, rep, False, "trigger", "pilot", check_identity=False)["stops"]
    rep = saved_replay(ref, term)
    rep["row"]["blinds"] = ref["row"]["blinds"] - 1
    assert 1 in C.game_check(k, ref, rep, False, "trigger", "pilot", check_identity=False)["stops"]
    assert 8 in C.game_check(k, ref, None, False, "trigger", "pilot")["stops"]


def test_coverage_needs_an_ld_row_at_every_archived_candidate(world):
    W, prov, cls = world
    k = (3, 980107)
    ref = W[k]
    rep = replay_of(ref)
    c = C.game_check(k, ref, rep, prov[k] == "fill", "trigger", "shadow", check_identity=False)
    assert any("no replay ld_log row" in m for m in c["coverage"])


def test_fill_replay_with_f_activity_fails(world):
    W, prov, cls = world
    k = next(k for k in sorted(W) if prov[k] == "fill" and cls[k]["kind"] == "none")
    rep = replay_of(W[k])
    rep["lhf_exec"] = [{"seed": k[1], "step": 5, "type": 0, "targets": "0"}]
    assert any("LHF records" in m for m in C.end_to_end_failures("x", W[k], rep, True))
    rep["lhf_exec"] = []
    assert C.end_to_end_failures("x", W[k], rep, True) == []


def test_smoke_repeat_stop_7():
    a = {"row": {"seed": 1, "blinds": 20, "won": 0, "seconds": 3.0, "engine_steps": 2},
         "ld_log": [{"step": 4, "u": 1.0, "seconds": 1.0}],
         "trace": [[0, 1, "h0"], [1, 2, "h1"]]}
    b = copy.deepcopy(a)
    b["row"]["seconds"] = 9.0
    b["ld_log"][0]["seconds"] = 7.0
    assert C.repeat_failures("x", a, b) == []
    for edit in (lambda g: g["trace"][1].__setitem__(2, "hX"), lambda g: g["row"].__setitem__("blinds", 21),
                 lambda g: g["ld_log"][0].__setitem__("u", 2.0)):
        c = copy.deepcopy(b)
        edit(c)
        assert C.repeat_failures("x", a, c)


def test_identity_pins(world, monkeypatch):
    """Section 4: the replay identity is the LHF arm's gameplay identity plus the arm's ld block; model and wheel pins."""
    import ld_rule
    import round29_check as r29
    W, prov, cls = world
    k = next(k for k in sorted(W) if prov[k] == "played")
    g = {"identity": {**copy.deepcopy(W[k]["identity"]), "ld": ld_rule.config(True)}}
    assert C.identity_failures("x", k[0], g, C.ACT) == []
    assert C.identity_failures("x", k[0], g, C.SHADOW)
    g2 = copy.deepcopy(g)
    g2["identity"]["ld"]["draws"] = 8
    assert C.identity_failures("x", k[0], g2, C.ACT)
    assert C.identity_failures("x", k[0] % 3 + 1, g, C.ACT)


def test_clopper_pearson_matches_known_values():
    lo, hi = C.clopper_pearson(3, 152)
    assert abs(lo - 0.00408) < 2e-4 and abs(hi - 0.0566) < 5e-4
    assert C.clopper_pearson(0, 10)[0] == 0.0 and C.clopper_pearson(10, 10)[1] == 1.0


def test_readouts_on_fixture_runs(world):
    """Readouts: the control-clear rows (five Mr. Bones rows and the hidden (1, 980980)) carry the replay's declined row;
    the Ante 8 Boss save rate has both intervals; the deal-level difference counts all 1,000 deals."""
    W, prov, cls = world
    keys = [(2, 980159), (2, 980187), (1, 980783), (2, 980783), (1, 980980)]
    games = {}
    for k in keys:
        rep = replay_of(W[k])
        rep["ld_log"] = [ld_row(r, reasons=["mr_bones"]) for r in W[k]["lh_log"] if R.candidate(r)]
        games[k] = rep
    per = {k: C.game_check(k, W[k], games[k], prov[k] == "fill", cls[k]["kind"], "pilot", check_identity=False)
           for k in keys}
    out = C.readouts(per, games, W, cls, "pilot")
    cc = {(x["copy"], x["deal"]) for x in out["control_clears"]}
    assert cc == set(keys) and all(x["ld_row"] == "declined" for x in out["control_clears"])
    assert [x["hidden"] for x in out["control_clears"] if (x["copy"], x["deal"]) == (1, 980980)] == [True]
    assert out["deal_blinds"]["deals"] == 1000 and out["deal_blinds"]["mean"] == 0.0
    assert out["a8_boss_saves"]["of"] == 152 and out["a8_boss_saves"]["deal_cluster_95"] == (0.0, 0.0)
    lo, hi = C.cluster_interval([(1, 1), (1, 1), (2, 0), (3, 0)])
    assert lo < 0.5 < hi
    t = {(1, d): {"t0": 0.0, "t1": 100.0, "active": 100.0} for d in (1, 2)}
    m = {"workers": 2, "active_seconds": 120.0, "pauses": [],
         "records": [{"copy": 1, "deal": d, "status": "pass", **x} for (_, d), x in t.items()]}
    assert C.elapsed_factor(m, t) == 1.2
    assert C.elapsed_factor(m, {k: {"active": 100.0} for k in t}) is None   # incomplete timing


def test_f6_overlap_compares_traces_through_the_pre_action_state():
    """F6 overlap (plan section 4): shadow and pilot traces are equal before the pilot's first LD action (the entry at
    the cut and after it may differ); with no LD action they are equal end to end. Scripted shop entries (step None)
    count like any other entry."""
    base = [[0, 3, "h0"], [None, 7, "h0s"], [1, 2, "h1"], [2, 5, "h2"], [3, 1, "h3"]]
    act = {"row": "ld", "acted": 1, "step": 2}
    shadow = {"trace": [tuple(x) for x in base], "ld_log": [{**act, "row": "declined", "acted": 0}]}
    pilot = {"trace": base[:3] + [[2, 9, "x2"], [3, 4, "x3"]], "ld_log": [act]}
    assert C.overlap_failures("g", shadow, pilot) == []
    bad = {**pilot, "trace": [[0, 3, "h0"], [None, 7, "DIFF"], [1, 2, "h1"], [2, 9, "x2"]]}
    assert any("before the cut step 2" in m for m in C.overlap_failures("g", shadow, bad))
    assert any("missing from the pilot" in m for m in C.overlap_failures("g", shadow, {**pilot, "trace": base[:2]}))
    none = {"trace": base[:4] + [[3, 4, "x3"]], "ld_log": []}
    assert any("no LD action" in m for m in C.overlap_failures("g", shadow, none))
    assert C.overlap_failures("g", shadow, {"trace": base, "ld_log": []}) == []
    assert C.overlap_failures("g", {"ld_log": []}, pilot) == ["g: a shadow or pilot record has no trace"]


@pytest.mark.skipif(not __import__("os").environ.get("ROUND31_SWEEP"), reason="archive sweep (~160 s): ROUND31_SWEEP=1")
def test_archive_sweep_every_record(world):
    """The comparator on every archive record, no game played: (a) all 3,000 world records replayed as themselves with
    an ld_log row at every archived candidate (U = the archived control total; none on hidden or Hook rows) pass end to
    end in both modes with full F3(c) coverage; (b) every control fill fails round29_check.eligible (F2); (c) every
    non-Hook trigger game's saved replay (an LD action at the terminal candidate, the blind cleared, with and without a
    same-ante shop after the cut) passes the prefix comparison, and every Hook trigger's is stop 5."""
    import round29_check as r29
    W, prov, cls = world
    import ld_rule
    hook = ld_rule.HOOK
    bad, hooks, n_fill = [], 0, 0
    for k, ref in W.items():
        rep = replay_of(ref)
        rows = []
        for r in ref["lh_log"]:
            if not R.candidate(r):
                continue
            x = ld_row(r)
            if R.plain(r) and r["blind_key"] == hook:
                x.update(u=None, reasons=["the_hook", "mr_bones"], u_route="", static=None)
            elif R.plain(r):
                h = C.control_hand(ref, r)
                x["u"] = float(h["total"]) if h is not None else float(r["need"])
            rows.append(x)
        rep["ld_log"] = rows
        for mode in ("shadow", "pilot"):
            c = C.game_check(k, ref, rep, prov[k] == "fill", cls[k]["kind"], mode, check_identity=False)
            bad += [m for v in c["stops"].values() for m in v] + c["coverage"]
        if prov[k] == "fill":
            n_fill += 1
            if r29.eligible(ref):
                bad.append(f"{k}: a control fill is round29_check.eligible")
        if cls[k]["kind"] == "trigger":
            for after in (True, False):
                c = C.game_check(k, ref, saved_replay(ref, cls[k]["row"], shop_after=after), prov[k] == "fill",
                                 "trigger", "pilot", check_identity=False)
                if cls[k]["hook"]:
                    hooks += 1
                    if set(c["stops"]) != {5}:
                        bad.append(f"{k}: Hook saved replay stops {sorted(c['stops'])}, want [5]")
                elif c["stops"]:
                    bad.append(f"{k}: saved replay {c['stops']}")
    assert bad == [], (len(bad), bad[:5])
    assert len(W) == 3000 and n_fill == 1718 and hooks == 2 * R.COUNTS["hook"]


# ------------------------------------------------------------------------------------------------ fix round 1, item 1
def played_trigger(world):
    W, prov, cls = world
    return trigger_key(world, lambda k, v: prov[k] == "played" and W[k].get("lhf_exec") and not v["hook"])


def fill_trigger(world):
    W, prov, cls = world
    return trigger_key(world, lambda k, v: prov[k] == "fill" and not v["hook"])


@pytest.mark.parametrize("fault", ["no_lhf_exec", "changed_summary", "no_summary"])
def test_played_reference_needs_every_lhf_field_and_stream(world, fault):
    """Code review r1 item 1: a played LHF reference keeps its LHF summaries and lhf_exec stream in the comparison; a
    replay missing the stream, or with a changed or missing summary, fails end to end and in prefix mode."""
    W, prov, cls = world
    k = played_trigger(world)
    ref, term = W[k], cls[k]["row"]
    for build, check in ((replay_of, lambda rep: C.end_to_end_failures("x", ref, rep, False)),
                         (lambda g: saved_replay(g, term), lambda rep: C.prefix_failures("x", ref, rep, False)[0])):
        rep = build(ref)
        assert check(rep) == [], (k, check(rep))
        if fault == "no_lhf_exec":
            rep.pop("lhf_exec")
        elif fault == "changed_summary":
            rep["row"]["lhf_decisions"] = 42
        else:
            rep["row"].pop("lhf_decisions")
        if build is replay_of or fault == "no_lhf_exec":
            assert check(rep), (fault, build)


def test_fill_reference_normalises_only_zero_lhf_summaries(world):
    """Item 1: a fill's replay may carry LHF summaries only at zero (or not at all) and no F activity through the cut,
    the cut row's LHF markers included."""
    W, prov, cls = world
    k = fill_trigger(world)
    ref, term = W[k], cls[k]["row"]
    rep = replay_of(ref)
    assert C.end_to_end_failures("x", ref, rep, True) == []
    rep["row"]["lhf_plain"] = 1
    assert C.end_to_end_failures("x", ref, rep, True)
    rep = saved_replay(ref, term)
    assert C.prefix_failures("x", ref, rep, True)[0] == []
    row = next(r for r in rep["lh_log"] if int(r["step"]) == int(term["step"]))
    row.update(lhf=1, path="plain", m_size=0)
    assert any("LHF" in m for m in C.prefix_failures("x", ref, rep, True)[0])
    rep = saved_replay(ref, term)
    rep["lhf_exec"] = [{"seed": k[1], "step": int(term["step"]), "type": 0, "targets": "0"}]
    assert any("LHF" in m for m in C.prefix_failures("x", ref, rep, True)[0])


@pytest.mark.parametrize("fault", ["lh_no_step", "lh_bad_step", "hands_no_step", "ao_no_step", "missing_stream",
                                   "blind_no_end", "duplicate_cut_row"])
def test_malformed_prefix_fails(world, fault):
    """Item 1: every row of a step stream needs an integer step on both sides where the archive records one (no row
    drops out of a step-cut comparison), every such stream is present, and the cut has exactly one replay row."""
    W, prov, cls = world
    k = (3, 980107)
    ref, term = W[k], cls[k]["row"]
    rep = saved_replay(ref, term)
    first = rep["lh_log"][0]
    if fault == "lh_no_step":
        rep["lh_log"].insert(1, {kk: v for kk, v in first.items() if kk != "step"})
    elif fault == "lh_bad_step":
        rep["lh_log"].insert(1, {**first, "step": "7"})
    elif fault == "hands_no_step":
        rep["hands"].insert(1, {kk: v for kk, v in rep["hands"][0].items() if kk != "step"})
    elif fault == "ao_no_step":
        rep["ao_log"].insert(0, {kk: v for kk, v in rep["ao_log"][0].items() if kk != "step"})
    elif fault == "missing_stream":
        rep.pop("rr_log")
    elif fault == "blind_no_end":
        rep["blinds"][0] = {kk: v for kk, v in rep["blinds"][0].items() if kk != "end_step"}
    else:
        cut_row = next(r for r in rep["lh_log"] if int(r["step"]) == int(term["step"]))
        rep["lh_log"].append(copy.deepcopy(cut_row))
    c = C.game_check(k, ref, rep, prov[k] == "fill", "trigger", "pilot", check_identity=False)
    assert c["stops"].get(2) or c["stops"].get(3), (fault, c["stops"])


# ------------------------------------------------------------------------------------------------ fix round 1, item 2
def zero_ld(world, k, edit):
    """A zero-LD replay of world game `k` with a declined ld row at every archived candidate (U the control total on
    supported plain rows), then `edit(rep, rows)` applied."""
    W, prov, cls = world
    ref = W[k]
    rep = replay_of(ref)
    rows = []
    for r in ref["lh_log"]:
        if R.candidate(r):
            x = ld_row(r)
            if R.plain(r) and r["blind_key"] == "bl_hook":
                x.update(u=None, reasons=["the_hook", "mr_bones"], u_route="", static=None)
            elif R.plain(r):
                x["u"] = float(C.control_hand(ref, r)["total"])
            rows.append(x)
    rep["ld_log"] = rows
    edit(rep, rows)
    return C.game_check(k, ref, rep, prov[k] == "fill", cls[k]["kind"], "shadow", check_identity=False)


def hook_key(world):
    return trigger_key(world, lambda k, v: v["hook"])


def test_coverage_baseline_fixture_passes(world):
    for k in ((3, 980107), hook_key(world), trigger_key(world, lambda k, v: v["kind"] == "trigger")):
        c = zero_ld(world, k, lambda rep, rows: None)
        assert c["coverage"] == [] and c["stops"] == {}, (k, c["coverage"], c["stops"])
    W, prov, cls = world
    k = next(k for k in sorted(cls) if cls[k]["kind"] == "hidden_only")
    c = zero_ld(world, k, lambda rep, rows: None)
    assert c["coverage"] == [] and c["stops"] == {}, (k, c)


def _set(i, **kw):
    def edit(rep, rows):
        rows[i].update(kw)
    return edit


COVERAGE_FAULTS = {
    "duplicate_row": lambda rep, rows: rows.append(copy.deepcopy(rows[-1])),
    "extra_row_off_candidate": lambda rep, rows: rows.append({**copy.deepcopy(rows[-1]), "step": rows[-1]["step"] - 1}),
    "candidate_field": _set(-1, need=1),
    "baseline_play": _set(-1, base_targets="0 1 2 3 4"),
    "false_hidden": _set(-1, path="hidden", u=None, reasons=["hidden"], u_route="", static=None),
    "nan_u": _set(-1, u=float("nan")),
    "string_u": _set(-1, u="1e9"),
    "static_label": _set(-1, static=True, u_route="preview"),
    "missing_reason": _set(-1, reasons=[]),
    "decline_action_changed": _set(-1, exec_index=3),
    "live_record_differs": _set(-1, live_targets="9 9"),
    "exec_not_in_trace": lambda rep, rows: rep["trace"].__setitem__(int(rows[-1]["step"]), [rows[-1]["step"], 9, "x"]),
    "control_hand_changed": lambda rep, rows: next(h for h in rep["hands"] if h["step"] == rows[-1]["step"] + 1)
    .update(total=1),
}


@pytest.mark.parametrize("fault", sorted(COVERAGE_FAULTS))
def test_f3c_coverage_rejects_unbound_or_misclassified_rows(world, fault):
    """Code review r1 item 2: LD rows join one to one to the archived candidates through the cut, bound to the
    archive's candidate fields, baseline play and paired control hand; the checker applies the class and route rules
    itself (hidden from the archive, Hook, Mr. Bones, static from the logged board and hand); U is a finite number on
    supported plain rows; each row's executed action is the trace's action at its step."""
    c = zero_ld(world, (3, 980107), COVERAGE_FAULTS[fault])
    assert c["coverage"] or c["stops"], fault


def test_hook_row_needs_its_named_reason_and_the_control_action(world):
    """Item 2: a Hook candidate with no decline reason, or with a changed action, fails coverage."""
    k = hook_key(world)
    for edit in (lambda rep, rows: [r.update(reasons=[]) for r in rows if r["blind_key"] == "bl_hook"],
                 lambda rep, rows: [r.update(reasons=["mr_bones"]) for r in rows if r["blind_key"] == "bl_hook"],
                 lambda rep, rows: [r.update(exec_index=4, acted=0) for r in rows if r["blind_key"] == "bl_hook"]):
        assert zero_ld(world, k, edit)["coverage"]


def test_live_ld_failures_reject_an_excluded_board(world, monkeypatch):
    """Item 2: an executed LD action on a board class F3 excluded is stop 5 whatever the row's reasons say."""
    import ld_rule
    W, prov, cls = world
    k = (3, 980107)
    ref, term = W[k], cls[k]["row"]
    rep = saved_replay(ref, term)
    rep["ld_log"][0]["board"] = ["j_misprint", "j_excluded_test"]
    assert 5 not in C.game_check(k, ref, rep, False, "trigger", "pilot", check_identity=False)["stops"]
    monkeypatch.setattr(ld_rule, "EXCLUDED_JOKERS", frozenset({"j_excluded_test"}))
    assert 5 in C.game_check(k, ref, rep, False, "trigger", "pilot", check_identity=False)["stops"]


def test_coverage_is_part_of_every_gate(world):
    """Item 2: coverage failures fail the per-game gate in shadow, smoke and pilot, and a pilot run's status."""
    import round31_dispatch as D
    c = {"stops": {}, "coverage": ["x: uncovered"]}
    for mode in ("shadow", "smoke", "pilot"):
        assert D.gate_failures(c, mode) == ["coverage: x: uncovered"]
    W, prov, cls = world
    k = (3, 980107)
    rep = replay_of(W[k])
    out = C.check_run({k: rep}, "pilot", W, prov, lists={"t": [k]})
    assert out["coverage_failures"] and out["status"] != "PASS"


# ------------------------------------------------------------------------------------------------ fix round 1, item 3
@pytest.mark.parametrize("fault", ["truncated", "dead_end", "no_game_end", "two_game_ends", "won_mismatch"])
def test_stop_8_reads_the_terminal_record(world, fault):
    """Code review r1 item 3: the terminal record is read directly; a game_end truncation ("truncated by a step cap"),
    a dead end, a missing or doubled game_end row and an outcome the run row contradicts are each stop 8."""
    W, prov, cls = world
    k = (3, 980107)
    ref, term = W[k], cls[k]["row"]
    rep = saved_replay(ref, term)
    assert C.game_check(k, ref, rep, False, "trigger", "pilot", check_identity=False)["stops"] == {}
    end = rep["game_end"][0]
    rep["game_end"] = {"truncated": [{**end, "outcome": "truncated"}], "dead_end": [{**end, "outcome": "dead_end"}],
                       "no_game_end": [], "two_game_ends": [end, end],
                       "won_mismatch": [{**end, "outcome": "won"}]}[fault]
    stops = C.game_check(k, ref, rep, False, "trigger", "pilot", check_identity=False)["stops"]
    assert 8 in stops, (fault, stops)
    rep.pop("game_end")
    assert 8 in C.game_check(k, ref, rep, False, "trigger", "pilot", check_identity=False)["stops"]


def test_stop_9_is_kept_apart_from_stop_8(world):
    """Item 3: a game ended by an information-leak or isolation assert is stop 9; any other crash or refusal, LD's own
    offered-discard assert included, is stop 8. The dispatcher's ledger records the stop and the standalone check
    reports it from the ledger."""
    import round31_dispatch as D
    for err, n in (("AssertionError: LH changed the live game or a generator (seed 1, step 2)", 9),
                   ("LDLeak: LD information leak: a live id on LD's board", 9),
                   ("AssertionError: LHF live H2: the scorer's board fails provenance", 9),
                   ("AssertionError: LD: an action outside the offered discards", 8),
                   ("SystemExit: round 31 admission refused", 8), ("worker 3 exited (code -9)", 8)):
        assert D.stop_of_error(err) == n, err
    W, prov, cls = world
    k = (3, 980107)
    out = C.check_run({}, "pilot", W, prov, lists={"t": [k]},
                      failed={k: {"stop": 9, "error": "LDLeak: LD information leak: x"}})
    assert set(out["stops"]) == {"9"} and "LD information leak" in out["stops"]["9"][0]
    out = C.check_run({}, "pilot", W, prov, lists={"t": [k]})
    assert set(out["stops"]) == {"8"}


def test_repeat_needs_both_traces_present_and_complete():
    """Code review r1 item 6 (the reviewer's repro): a smoke repeat with both traces absent, or a broken trace, fails."""
    a = {"row": {"seed": 1, "blinds": 20, "won": 0, "engine_steps": 2}, "ld_log": [], "trace": [[0, 1, "h0"], [1, 2, "h1"]]}
    assert C.repeat_failures("x", a, copy.deepcopy(a)) == []
    for edit in (lambda g: g.pop("trace"), lambda g: g.__setitem__("trace", [[0, 1, "h0"]]),
                 lambda g: g.__setitem__("trace", [[0, 1, "h0"], [None, 2, "h1"]])):
        x, y = copy.deepcopy(a), copy.deepcopy(a)
        edit(x)
        edit(y)
        assert C.repeat_failures("x", x, y), edit



def test_production_gate_needs_a_complete_trace(world):
    """Code review r1 should-fix: every record's trace is one entry per engine step in the per-game gate."""
    W, prov, cls = world
    k = (3, 980107)
    rep = zero_ld_rep = replay_of(W[k])
    assert 2 not in C.game_check(k, W[k], rep, prov[k] == "fill", "trigger", "pilot", check_identity=False)["stops"]
    for t in (rep["trace"][:-1], rep["trace"][:3] + [[None, 0, "x"]] + rep["trace"][4:], None):
        bad = {**zero_ld_rep, "trace": t}
        assert 2 in C.game_check(k, W[k], bad, prov[k] == "fill", "trigger", "pilot", check_identity=False)["stops"]


def test_record_binds_the_launched_host_pin_arm_and_baseline_thresholds():
    """Code review r1 should-fix: each record names the arm its list plays, carries the baseline's thresholds and the
    engine of the platform the run launched on (not merely some official wheel)."""
    import dataclasses
    import round29_check as r29
    import rust_scripted_shop as rss
    th = dataclasses.asdict(rss.ARM_THRESHOLDS.get("LHF2RR78AOa4", rss.THRESHOLDS))
    g = {"arm": C.ACT, "thresholds": th, "identity": {"engine": dict(r29.PLATFORM_ENGINES["linux"])}}
    assert C.record_binding_failures("x", g, C.ACT, "linux") == []
    assert C.record_binding_failures("x", g, C.ACT, "mac")                 # the other official wheel
    assert C.record_binding_failures("x", g, C.SHADOW, "linux")            # the other arm
    assert C.record_binding_failures("x", {**g, "thresholds": {**th, next(iter(th)): -1}}, C.ACT, "linux")
    assert C.record_binding_failures("x", {k: v for k, v in g.items() if k != "thresholds"}, C.ACT, "linux")


@pytest.mark.parametrize("fault", ["no_stream", "dropped_firing", "row_count", "changed_count", "swap_count", "visit_order"])
def test_each_game_reconciles_its_ao_firings_with_its_exits(world, fault):
    """Code review r1 should-fix: each game's AO stream is present, holds one firing per in-scope shop exit (Antes 3-8,
    in order), and its counts are the row's (firings, changing firings, swaps)."""
    W, prov, cls = world
    k = next(k for k in sorted(W) if len(W[k]["ao_log"]) >= 2)
    rep = replay_of(W[k])
    assert C.ao_failures("x", rep) == []
    if fault == "no_stream":
        rep.pop("ao_log")
    elif fault == "dropped_firing":
        rep["ao_log"] = rep["ao_log"][1:]
        rep["row"]["ao_firings"] -= 1
    elif fault == "row_count":
        rep["row"]["ao_firings"] += 1
    elif fault == "changed_count":
        rep["row"]["ao_changing_firings"] += 1
    elif fault == "swap_count":
        rep["row"]["ao_swaps"] += 1
    else:
        rep["ao_log"][0], rep["ao_log"][1] = rep["ao_log"][1], rep["ao_log"][0]
    assert C.ao_failures("x", rep), fault
    assert 2 in C.game_check(k, W[k], rep, prov[k] == "fill", cls[k]["kind"], "pilot", check_identity=False)["stops"]


def test_readouts_are_complete_and_refuse_incomplete_timing(world):
    """Code review r1 should-fix: readouts by cell and by copy give distinct deals, LD discards per game, truncations,
    failed and missing records, and timings from the ledger's validated, pause-corrected active seconds (per game, and
    per trigger only from games no pause overlapped); a decision input (the elapsed factor, seconds per game or per
    trigger) is refused (None, with the reason) when any accepted record's timing is incomplete."""
    W, prov, cls = world
    keys = [(3, 980107), trigger_key(world, lambda k, v: k[0] == 1), (2, 980159)]
    games, timing = {}, {}
    for i, k in enumerate(keys[:2]):
        rep = saved_replay(W[k], cls[k]["row"]) if i == 0 else replay_of(W[k])
        rep["ld_log"] = [{**r, "seconds": 2.0} for r in rep["ld_log"]]
        games[k] = rep
        timing[k] = {"t0": 0.0, "t1": 100.0 + i, "active": 90.0 + i}
    per = {k: C.game_check(k, W[k], games.get(k), prov[k] == "fill", cls[k]["kind"], "pilot", check_identity=False)
           for k in keys}
    man = {"workers": 2, "active_seconds": 120.0, "pauses": [[50.0, 60.0]],
           "records": [{"copy": k[0], "deal": k[1], "status": "pass", **x} for k, x in timing.items()]}
    out = C.readouts(per, games, W, cls, "pilot", timing=timing, manifest=man)
    g = out["by_group"]["copy3"]
    assert g["deals"] == 1 and g["games"] == 1 and g["ld_discards"] == 1 and g["active_seconds"] == 90.0
    assert out["by_group"]["copy2"]["missing"] == 1 and out["by_group"]["copy2"]["games"] == 0
    assert all("truncations" in x and "failed" in x for x in out["by_group"].values())
    assert out["timing"]["complete"] and out["elapsed_factor"] == 120.0 / ((90.0 + 91.0) / 2)
    assert out["timing"]["per_trigger_excluded_games"] == 2       # both windows overlap the pause
    arch = {keys[0]: 45.0, keys[1]: 45.5}
    out = C.readouts(per, games, W, cls, "pilot", timing=timing, manifest=man, arch=arch)
    assert out["cost_ratio"] == 181.0 / 90.5 and out["by_group"]["copy3"]["cost_ratio"] == 2.0
    bad = {**timing, keys[1]: {"t0": 0.0, "t1": 100.0, "active": None}}
    out = C.readouts(per, games, W, cls, "pilot", timing=bad, manifest=man)
    assert out["elapsed_factor"] is None and not out["timing"]["complete"] and out["timing"]["failures"]
    assert out["seconds_per_game"] is None


def test_a_run_job_shaped_line_passes_the_full_gate_and_binds_its_arm_by_name(world, tmp_path):
    """Advisor r1 (fix round): a record as run_job writes it (no `arm` key; thresholds, identity, row, streams, trace,
    seconds) goes through the full per-game gate with the identity checks on; its arm comes from its file name, so the
    same bytes under the shadow arm's name fail the binding. accepted() finds the file by name under OUT, wherever the
    ledger's path pointed when it was written."""
    import dataclasses
    import hashlib
    import json
    import ld_rule
    import round29_check as r29
    import round31_dispatch as D
    import rust_scripted_shop as rss
    W, prov, cls = world
    k = trigger_key(world, lambda k, v: prov[k] == "played" and not v["hook"])
    rep = replay_of(W[k])
    rep["ld_log"] = []
    zero_rows = zero_ld(world, k, lambda r, rows: None)   # the candidate rows a zero-LD replay logs
    assert zero_rows["coverage"] == []
    rep = {kk: v for kk, v in rep.items() if kk not in ("arm", "file", "seconds_per_game")}
    rep["identity"] = {**W[k]["identity"], "ld": ld_rule.config(True), "engine": dict(r29.PLATFORM_ENGINES["linux"])}
    rep["thresholds"] = dataclasses.asdict(rss.THRESHOLDS)
    rep["seconds"] = 100.0
    rows = []
    for r in W[k]["lh_log"]:
        if R.candidate(r):
            x = ld_row(r)
            x["u"] = float(C.control_hand(W[k], r)["total"]) if R.plain(r) else None
            rows.append(x)
    rep["ld_log"] = rows
    data = (json.dumps(rep) + "\n").encode()
    name = f"shop13c_s{k[0]}+ov2_{C.ACT}_{k[1]}.jsonl"
    g = D.load_record(name, data)
    assert "arm" not in rep and g["arm"] == C.ACT
    c = C.game_check(k, W[k], g, prov[k] == "fill", "trigger", "pilot", check_identity=True, platform="linux")
    assert c["stops"] == {} and c["coverage"] == [], (c["stops"], c["coverage"])
    g2 = D.load_record(name.replace(C.ACT, C.SHADOW), data)
    c = C.game_check(k, W[k], g2, prov[k] == "fill", "trigger", "pilot", check_identity=True, platform="linux")
    assert any("arm" in m for m in c["stops"][2])
    (tmp_path / "ckpt").mkdir()
    (tmp_path / "ckpt" / name).write_bytes(data)
    led = {"copy": k[0], "deal": k[1], "status": "pass", "file": f"/elsewhere/on/the/mac/ckpt/{name}",
           "sha256": hashlib.sha256(data).hexdigest()}
    (tmp_path / "ledger.jsonl").write_text(json.dumps(led) + "\n")
    games, _ = D.accepted(tmp_path)
    assert games[k]["arm"] == C.ACT


def test_every_lh_row_at_the_cut_counts_asides_included(world):
    """Code review r2 item 2 (the reviewer's small repro): the cut compares the complete set of LH rows at its step; an
    extra `lhf_aside` row beside the matching decision is stop 3, not a clean cut."""
    term = {"step": 3, "k": 0, "seed": 980001, "ante": 4, "blind_key": "bl_big", "need": 10, "hands_left": 1,
            "discards_left": 1, "n_hand": 1, "n_face_down": 0, "seeds": 1, "best_value": 0.0, "best_score": 9.0,
            "net_type": 0, "net_targets": "0", "lh_type": 0, "lh_targets": "0", "changed": 0}
    blind = {"ante": 4, "blind_key": "bl_big", "entry_step": 2, "end_step": 4, "outcome": "lost"}
    ref = {**{s: [] for s in C.PREFIX_STEP_STREAMS}, "lh_log": [term], "blinds": [blind], "row": {}}
    rep = copy.deepcopy(ref)
    rep["ld_log"] = [ld_row(term, "ld", 1, u=9)]
    assert C.prefix_failures("fixture", ref, rep, False) == ([], [])
    rep["lh_log"].append({"row": "lhf_aside", "step": 3})
    bad, cutbad = C.prefix_failures("fixture", ref, rep, False)
    assert cutbad and "2 replay lh_log rows at the cut" in cutbad[0], (bad, cutbad)
    W, prov, cls = world
    k = played_trigger(world)
    ref, term = W[k], cls[k]["row"]
    rep = saved_replay(ref, term)
    rep["lh_log"].append({"seed": k[1], "step": int(term["step"]), "row": "lhf_aside", "lhf": 1, "aside": "gate_j"})
    assert 3 in C.game_check(k, ref, rep, False, "trigger", "pilot", check_identity=False)["stops"]


def post_cut(world, **edit):
    """A saved played-trigger replay with a second LD action one step after the cut (the trace records index 0 there,
    the row's executed index), `edit` applied to that row; returns game_check's result."""
    W, prov, cls = world
    k = played_trigger(world)
    ref, term = W[k], cls[k]["row"]
    rep = saved_replay(ref, term)
    cut = int(term["step"])
    if len(rep["trace"]) <= cut + 1:
        rep["trace"] += [[i, 0, f"h{i}"] for i in range(len(rep["trace"]), cut + 2)]
        rep["row"]["engine_steps"] = len(rep["trace"])
    later = ld_row({**term, "step": cut + 1}, "ld", 1, u=float(term["need"]) - 1)
    later.update(edit)
    rep["ld_log"].append(later)
    return C.game_check(k, ref, rep, False, "trigger", "pilot", check_identity=False)


def test_a_second_dig_after_the_cut_passes(world):
    """Code review r2 item 1: a legitimate later LD action (a supported plain decision, its execution record at its
    step) passes; no archive row exists for it, so the archive totals stay scoped through the cut."""
    c = post_cut(world)
    assert c["stops"] == {} and c["coverage"] == [], (c["stops"], c["coverage"])


@pytest.mark.parametrize("fault,stop", [
    ("exec_index_not_traced", 8), ("live_record_missing", 8), ("live_target_differs", 8), ("not_offered", 8),
    ("chosen_not_rule", 8), ("hands_left", 5), ("u_at_need", 5), ("route_preview_on_chance_board", 5),
    ("hidden_path", 5), ("declined_but_acted", 5), ("duplicate_step", 8)])
def test_every_acted_ld_row_is_bound_to_what_the_game_executed(world, fault, stop):
    """Code review r2 item 1 (the reviewer's repro: a post-cut row with exec_index 9999 where the trace records 0
    passed). Every acted row, after the cut as at it, needs a unique step, a supported plain LD decision by the row's
    own fields (trigger, bound and route guards), the rule's chosen target equal to the executed discard, and the
    execution record at its step: the trace's index and the play loop's executed type and targets."""
    W, prov, cls = world
    term = cls[played_trigger(world)]["row"]
    edit = {"exec_index_not_traced": dict(exec_index=9999),
            "live_record_missing": dict(live_type=None, live_targets=None),
            "live_target_differs": dict(live_targets="2 3"),
            "not_offered": dict(offered_disc=[[4, 5]]),
            "chosen_not_rule": dict(cands=[[[0, 1], 0.1], [[0, 2], 0.5]], chosen=[0, 1]),
            "hands_left": dict(hands_left=2),
            "u_at_need": dict(u=float(term["need"])),
            "route_preview_on_chance_board": dict(u_route="preview"),
            "hidden_path": dict(path="hidden"),
            "declined_but_acted": dict(row="declined", reasons=["mr_bones"]),
            "duplicate_step": {}}[fault]
    if fault == "duplicate_step":
        W, prov, cls = world
        k = played_trigger(world)
        ref = W[k]
        rep = saved_replay(ref, term)
        rep["ld_log"].append(copy.deepcopy(rep["ld_log"][0]))
        c = C.game_check(k, ref, rep, False, "trigger", "pilot", check_identity=False)
    else:
        c = post_cut(world, **edit)
    assert stop in c["stops"], (fault, c["stops"])


def test_the_cut_action_needs_the_chosen_target_executed(world):
    """Code review r2 item 1 (the reviewer's repro): at the cut a ranked choice of 2 3 with the executed discard 0 1
    passed. The chosen target must be the executed one."""
    W, prov, cls = world
    k = played_trigger(world)
    ref, term = W[k], cls[k]["row"]
    rep = saved_replay(ref, term)
    r = rep["ld_log"][0]
    r.update(chosen=[2, 3], cands=[[[2, 3], 0.5]], would_targets="2 3", offered_disc=r["offered_disc"] + [[2, 3]])
    assert 8 in C.game_check(k, ref, rep, False, "trigger", "pilot", check_identity=False)["stops"]


def test_rule_choice_is_the_frozen_score_and_tie_rule():
    """Plan section 2, action items 1-3, by hand-written cases: the highest mean wins; ties go to fewer cards, then the
    lexicographically smaller slot tuple; first-largest is its one unranked target; malformed candidates give None."""
    rc = lambda level, cands: C.rule_choice({"level": level, "cands": cands})  # noqa: E731
    assert rc("C1", [[[0, 1], 0.1], [[0, 2], 0.5]]) == [0, 2]
    assert rc("C1", [[[0, 1], 0.5], [[0, 1, 2], 0.5]]) == [0, 1]
    assert rc("C1", [[[0, 2], 0.5], [[1, 2], 0.5]]) == [0, 2]
    assert rc("C1", [[[0, 1, 2], 0.5], [[3], 0.5], [[1, 2], 0.5]]) is None
    assert rc("C2", [[[3, 4], 0.25]]) == [3, 4]
    assert rc("C2", [[[3, 4], 0.25], [[5], 0.5]]) is None
    assert C.rule_choice({"level": "first_largest", "cands": [[[0, 1, 2], None]],
                          "offered_disc": [[0], [0, 1, 2], [1, 2, 3]]}) == [0, 1, 2]   # the first largest offered
    assert rc("C1", [[[0, 1], float("nan")]]) is None and rc("C1", [[[0, 1], 1.5]]) is None
    assert rc("", []) is None and rc("C1", []) is None


def test_standalone_report_keeps_each_ledger_stop_and_counts_rejected_truncations(world):
    """Code review r2 should-fix: a record the dispatcher rejected keeps each failure under the stop its line names
    (stops 5, 6, 7 are not reported as a missing-record stop 8), a worker error keeps the ledger's stop, a coverage line
    stays a coverage failure, and a truncation in a rejected record is counted."""
    W, prov, cls = world
    k = (3, 980107)
    trunc = f"copy 3 deal 980107: game_end outcome 'truncated' (truncated by a step cap), the run row says lost"
    f = {"stop": 5, "error": "", "failures": ["stop 5: copy 3 deal 980107: LD action without a bound",
                                              "stop 6: copy 3 deal 980107: U below", f"stop 8: {trunc}",
                                              "coverage: copy 3 deal 980107: uncovered"]}
    out = C.check_run({}, "pilot", W, prov, lists={"t": [k]}, failed={k: f})
    assert set(out["stops"]) == {"5", "6", "8"} and out["stops"]["8"] == [trunc], out["stops"]
    assert out["coverage_failures"] == ["copy 3 deal 980107: uncovered"]
    assert out["readouts"]["by_group"]["copy3"]["truncations"] == 1
    out = C.check_run({}, "pilot", W, prov, lists={"t": [k]},
                      failed={k: {"stop": 7, "error": "", "failures": ["stop 7: copy 3 deal 980107 smoke: differ"]}})
    assert set(out["stops"]) == {"7"}
    out = C.check_run({}, "pilot", W, prov, lists={"t": [k]},
                      failed={k: {"stop": 8, "error": "worker 2 exited (code -9)", "failures": ["x: worker 2 exited"]}})
    assert set(out["stops"]) == {"8"} and "exited" in out["stops"]["8"][0]


def test_score_guard_error_is_stop_9():
    """Code review r2 should-fix: the pinned scorer's typed ScoreGuardError (its live-game isolation guard, when
    enabled) is stop 9, as the worker reports it."""
    import round31_dispatch as D
    import rust_score as rs
    err = rs.ScoreGuardError("hypothetical scoring changed the live game: state_hash a -> b (entry 19: ...)")
    assert D.stop_of_error(f"{type(err).__name__}: {err}"[:2000]) == 9


def test_trace_gate_needs_the_engine_step_count(world):
    """Code review r2 should-fix: the trace gate requires the row's engine_steps (an absent count is not a pass)."""
    W, prov, cls = world
    k = (3, 980107)
    rep = replay_of(W[k])
    assert C.trace_failures("x", rep) == []
    rep["row"].pop("engine_steps")
    assert C.trace_failures("x", rep)
    rep["row"]["engine_steps"] = float(len(rep["trace"]))
    assert C.trace_failures("x", rep)


def test_standalone_pilot_verdict_needs_complete_smoke_and_shadow_inputs(tmp_path):
    """Code review r2 should-fix: the standalone checker gives no pilot verdict without the smoke and shadow outputs,
    and refuses ones that lack an accepted record for any listed game."""
    for n in ("out", "smoke", "shadow"):
        (tmp_path / n).mkdir()
        (tmp_path / n / "ledger.jsonl").write_text("")
        (tmp_path / n / "manifest.json").write_text("{}")
    with pytest.raises(SystemExit, match="--smoke"):
        C.main(["pilot", str(tmp_path / "out")])
    with pytest.raises(SystemExit, match="no accepted record"):
        C.main(["pilot", str(tmp_path / "out"), "--smoke", str(tmp_path / "smoke"), "--shadow", str(tmp_path / "shadow")])


def test_standalone_timing_check_validates_pauses_and_reconciles_the_ledger():
    """Code review r2 item 4: the standalone readouts apply the same timing validation as F8 (complete pause intervals,
    active time reconstructed from their overlap, the accepted ledger equal to the manifest's pass records)."""
    t = {(1, 5): {"t0": 0.0, "t1": 100.0, "active": 80.0}}
    man = {"pauses": [[10.0, 30.0]], "records": [{"copy": 1, "deal": 5, "status": "pass", **t[(1, 5)]}]}
    assert C.timing_check(t, man) == {"complete": True, "failures": []}
    for bad_t, bad_m in ((t, {**man, "pauses": [[10.0, 29.0]]}), ({(1, 5): {**t[(1, 5)], "active": 1.0}}, man),
                         (t, {k: v for k, v in man.items() if k != "pauses"}), (t, {**man, "records": []}),
                         (t, {**man, "pauses": [[10.0, None]]})):
        assert not C.timing_check(bad_t, bad_m)["complete"]


# ------------------------------------------------------------------------------------------------ code review r3 should-fix
def test_rule_choice_first_largest_must_be_the_first_largest_offered_discard():
    """Code review r3 should-fix: the unranked fallback's logged target is the first entry of `offered_disc` with the
    most cards, not any one logged target."""
    import round31_check as C
    r = {"level": "first_largest", "cands": [[[0, 1], None]], "offered_disc": [[0], [0, 1], [0, 2], [3]]}
    assert C.rule_choice(r) == [0, 1]
    r["cands"] = [[[0, 2], None]]
    assert C.rule_choice(r) is None


def test_an_acted_row_needs_the_baseline_trigger_fields():
    """Code review r3 should-fix: every acted row carries the logged trigger: an exact-zero search, a baseline PlayHand
    and the plain-path markers (no face-down card, no anonymous discards); otherwise stop 5."""
    import round31_check as C
    base = {"row": "ld", "reasons": [], "acted": 1, "path": "lh2", "hands_left": 1, "discards_left": 2,
            "best_value": 0.0, "base_type": C.PLAY, "n_face_down": 0}
    assert C.trigger_field_failures(base) == []
    for k, v in (("best_value", 0.015625), ("base_type", C.DISCARD), ("n_face_down", 1), ("m_size", 2)):
        assert C.trigger_field_failures({**base, k: v}), k


def test_rule_choice_gives_none_on_a_malformed_offer():
    """Code review r4 should-fix: a malformed `offered_disc` gives no choice (stop 8 downstream), not a TypeError."""
    import round31_check as C
    assert C.rule_choice({"level": "first_largest", "cands": [[[0], None]], "offered_disc": [[0], None]}) is None
