"""Round 33 Step 1 I0 runner (scripts/round33_i0.py; round33/step1_prereg.md section 4 I0). The checks are tested on
built records, so no game is played here: each check passes on equal records and fails on a perturbed trace, log or
archive line. The dev-list refusal keeps every 939xxx deal out of development runs."""
from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round33_i0 as I  # noqa: E402
import round33_run as R  # noqa: E402

P1 = "shop26c2p1_s1+ov2"
K = (P1, 974001)


def i0_list(deals, parts) -> str:
    return "order\tagent\tdeal\tpart\n" + "".join(f"{i}\t{P1}\t{d}\t{p}\n" for i, (d, p) in enumerate(zip(deals, parts)))


#: one shop exit before the cut (visit 2 follows blinds 1-2, both beaten): the shape first_scripted_row checks
NR = {"rule": "", "action": "NextRound"}
BEATEN2 = [{"blind_no": 1, "outcome": "beaten"}, {"blind_no": 2, "outcome": "beaten"}]


def trace(n=10, salt=""):
    return [[s, s % 7, f"h{s}{salt}"] for s in range(n)]


def game(seed=974001, *, rao=None, rr=None, events=None, calls=3):
    g = {"identity": {"model_sha256": "m", "engine": {"v": 1}, "s26c": {"deps": {"jackdaw": "0.2.3"}, "code": {}}},
         "thresholds": {"t": 1}, "row": {"seed": seed, "steps": 10, "r33_calls": calls, "r33_swaps": 0},
         "events": events if events is not None else [{"rule": ""}], "blinds": BEATEN2, "hands": [], "ao_log": [],
         "seconds": 1.0}
    if rao is not None:
        g["rao_log"] = rao
    if rr is not None:
        g["rr_log"] = rr
    return g


def r_swap(step=5, eb=1):
    return {"outcome": "swap", "step": step, "events_before": eb, "visit": 2, "blinds_done": 2, "sale_action": step % 7,
            "sale_hash": f"h{step}", "sell_sid": 11, "buy_sid": 22}


def rec(tr, reset="r0", trades=(), marks=()):
    """A trace-pass record; `marks` are the trace indices R's or RR's scripted blocks appended in the live play."""
    return {"agent": P1, "deal": 974001, "reset_hash": reset, "trace": tr, "trades": list(trades),
            "rule_idx": list(marks)}


# ------------------------------------------------------------------------------------------------ the game list
def test_dev_list_refuses_the_frozen_block(tmp_path):
    f = tmp_path / "l.tsv"
    f.write_text(i0_list([974000, 939001], ["base", "base"]))
    with pytest.raises(SystemExit, match="974000-974999 or 989000-989099 only"):
        I.dev_rows(f)
    f.write_text(i0_list([974000, 989001, 974002], ["base", "base", "ext"]))
    assert [d for _, _, d, _ in I.dev_rows(f)] == [974000, 989001, 974002]


def test_list_shape_refused(tmp_path):
    with pytest.raises(SystemExit, match="base games, all before"):
        I.parse_i0_text(i0_list([974000, 974001], ["ext", "base"]))
    with pytest.raises(SystemExit, match="listed twice"):
        I.parse_i0_text(i0_list([974000, 974000], ["base", "base"]))


def test_dev_admission_widens_only_the_i0_rule_and_only_inside():
    dev = {P1: [974000, 974001]}
    with pytest.raises(SystemExit, match="fit deals only"):
        R.check_lists("I0", [P1], dev)
    with I.DevAdmission():
        R.check_lists("I0", [P1], dev)
        with pytest.raises(SystemExit):                              # a 939xxx non-fit deal: the frozen rule
            R.check_lists("I0", [P1], {P1: [974000, 939000 + next(d for d in range(1000)
                                                                   if 939000 + d not in R.allocation()[1][:200])]})
        with pytest.raises(SystemExit, match="fixture plays"):
            R.check_lists("fixture", [P1], dev)
    with pytest.raises(SystemExit, match="fit deals only"):
        R.check_lists("I0", [P1], dev)


def test_auto_chunks_fill_the_workers():
    lists = {"a": list(range(8)), "b": list(range(8)), "c": list(range(8))}
    for w in (2, 8, 11, 15):
        cg = I.auto_chunk_games(lists, w)
        assert sum(-(-8 // cg) for _ in lists) >= w


# ------------------------------------------------------------------------------------------------ (i)
def test_i_passes_equal_and_fails_a_perturbed_archive_line():
    g = game(events=[{"rule": "", "action": "BuyCard"}])
    assert I.check_i([K], [("priced", {K: g})], {K: copy.deepcopy(g)})["pass"]
    bad = copy.deepcopy(g)
    bad["events"][0]["action"] = "SellJoker"
    r = I.check_i([K], [("priced", {K: g})], {K: bad})
    assert not r["pass"] and "events" in r["failures"][0]
    assert not I.check_i([K], [("trace", {K: g})], {})["pass"]           # no archive record


# ------------------------------------------------------------------------------------------------ (ii)
def test_ii_fails_a_perturbed_trace_or_reset_hash_and_a_silent_shadow():
    ks, lines = [K], {K: game()}
    assert I.check_ii(ks, {K: rec(trace())}, {K: rec(trace())}, lines)["pass"]
    t = trace()
    t[6][2] = "other"
    r = I.check_ii(ks, {K: rec(t)}, {K: rec(trace())}, lines)
    assert not r["pass"] and "first difference at entry 6" in r["failures"][0]
    assert not I.check_ii(ks, {K: rec(trace(), "r1")}, {K: rec(trace())}, lines)["pass"]
    assert not I.check_ii(ks, {K: rec(trace())}, {K: rec(trace())}, {K: game(calls=0)})["pass"]
    assert not I.check_ii(ks, {}, {K: rec(trace())}, lines)["pass"]      # a missing game fails


# ------------------------------------------------------------------------------------------------ (iii)
def test_iii_cuts_at_the_first_rule_step():
    ev = [NR, {"rule": "RAO", "action": "SellJoker"}, {"rule": "RAO", "action": "BuyCard"}]
    g = game(rao=[{"outcome": "no_pass", "step": 3}, r_swap(5)], events=ev)
    after = trace()[:5] + [[s, 1, f"x{s}"] for s in range(5, 9)]      # differs from the rule step on: allowed
    assert I.rule_cut(g, rec(trace(), marks=[5, 6]), "R") == 5
    r = I.check_iii("RAO1C", [K], {K: rec(trace(), marks=[5, 6])}, {K: rec(after)}, {K: g})
    assert r["pass"] and r["games_with_rule_step"] == 1
    before = trace()
    before[4][1] = 99                                                    # a difference before the rule step fails
    assert not I.check_iii("RAO1C", [K], {K: rec(before, marks=[5, 6])}, {K: rec(trace())}, {K: g})["pass"]
    wrong = trace()
    wrong[5][2] = "not the sale"                                         # the log and the trace disagree
    r = I.check_iii("RAO1C", [K], {K: rec(wrong, marks=[5, 6])}, {K: rec(trace())}, {K: g})
    assert not r["pass"] and "is not the first scripted log row's" in r["failures"][0]


def test_iii_rr_reroll_and_whole_trace_without_a_rule_step():
    ev = [NR, {"rule": "RR", "action": "Reroll"}]
    rr = [{"kind": "eval", "outcome": "no_pass", "step": 4, "events_before": 1},
          {"kind": "reroll", "outcome": "", "step": 4, "events_before": 1, "visit": 2, "blinds_done": 2, "action": 4,
           "hash_after": "h4"}]
    g = game(rr=rr, events=ev)
    assert I.rule_cut(g, rec(trace(), marks=[4]), "RR") == 4
    assert I.check_iii("RR78AO1C", [K], {K: rec(trace(), marks=[4])}, {K: rec(trace()[:4] + trace(6, "y")[4:])},
                       {K: g})["pass"]
    plain = game(rr=[], events=[{"rule": ""}])
    t = trace()
    t[-1][2] = "late"
    assert not I.check_iii("RR78AO1C", [K], {K: rec(t)}, {K: rec(trace())}, {K: plain})["pass"]
    assert I.coverage("RR78AO1C", [K], {K: g})["count"] == 1


def test_rule_marks_mark_only_r_and_rr_blocks():
    """RuleMarks marks the entries a watched firing's own trace list appends; another block's entries (AO's), even
    equal ones, never mark; the patches are undone on exit."""
    from types import SimpleNamespace as NS

    def scripted_trace(trace, entries, end):
        entries = list(entries)
        trace += [(end - len(entries) + i, sa, h) for i, (sa, h) in enumerate(entries)]
    fire = lambda *a, **kw: NS(trace=[(5, "h5"), (6, "h6")])               # noqa: E731
    rao, rss = NS(fire=fire, fire_rr=lambda *a, **kw: NS(trace=[(4, "h4")])), NS(scripted_trace=scripted_trace)
    tr = [(0, 1, "h0"), (1, 2, "h1")]
    with I.RuleMarks(rao, rss) as m:
        rss.scripted_trace(tr, [(9, "ao")], 3)                              # AO: not a watched firing
        r = rao.fire()
        rss.scripted_trace(tr, list(r.trace), 5)                            # an equal copy is not the firing's list
        rss.scripted_trace(tr, r.trace, 7)
        q = rao.fire_rr()
        rss.scripted_trace(tr, q.trace, 8)
        assert m.idx == [5, 6, 7] and [tr[i][0] for i in m.idx] == [5, 6, 7]
        m.new_game()
        assert m.idx == [] and m.fired == []
    assert rao.fire is fire and rss.scripted_trace is scripted_trace


def rr_reroll_game(step, action, hash_after):
    ev = [NR, {"rule": "RR", "action": "Reroll"}]
    rr = [{"kind": "eval", "outcome": "no_pass", "step": step, "events_before": 1},
          {"kind": "reroll", "outcome": "", "step": step, "events_before": 1, "visit": 2, "blinds_done": 2,
           "action": action, "hash_after": hash_after}]
    return game(rr=rr, events=ev)


def test_iii_false_cut_probe_fails():
    """Sol r2 FALSE_I0_CUT: RR first rerolled at trace entry 84 (the live marks); the logged row is pointed at entry 0
    and the rule arm's trace changed at entry 83. The cut is the first live mark, so both the log and the prefix
    fail."""
    live, ao = trace(90), trace(90)
    live[83][2] = "changed before the rule step"
    forged = rr_reroll_game(0, 0, "h0")
    r = I.check_iii("RR78AO1C", [K], {K: rec(live, marks=[84, 85])}, {K: rec(ao)}, {K: forged})
    assert not r["pass"]
    honest = rr_reroll_game(84, 84 % 7, "h84")
    r = I.check_iii("RR78AO1C", [K], {K: rec(live, marks=[84, 85])}, {K: rec(ao)}, {K: honest})
    assert not r["pass"] and "first difference at entry 83" in r["failures"][0]
    r = I.check_iii("RR78AO1C", [K], {K: rec(trace(90), marks=[84, 85])}, {K: rec(ao)}, {K: honest})
    assert r["pass"] and r["games_with_rule_step"] == 1


def test_iii_log_and_live_marks_must_agree():
    honest = rr_reroll_game(84, 84 % 7, "h84")
    r = I.check_iii("RR78AO1C", [K], {K: rec(trace(90), marks=[])}, {K: rec(trace(90))}, {K: honest})
    assert not r["pass"]                                                  # a logged rule step the live play never made
    plain = game(rr=[], events=[{"rule": ""}])
    r = I.check_iii("RR78AO1C", [K], {K: rec(trace(90), marks=[84])}, {K: rec(trace(90))}, {K: plain})
    assert not r["pass"]                                                  # a live rule step the log never recorded
    late = rr_reroll_game(85, 85 % 7, "h85")                              # the log names the second marked entry
    r = I.check_iii("RR78AO1C", [K], {K: rec(trace(90), marks=[84, 85])}, {K: rec(trace(90))}, {K: late})
    assert not r["pass"]


# ------------------------------------------------------------------------------------------------ (iv)
def trade(step=5, sid=(11, 22)):
    return {"step": step, "sell_sid": sid[0], "buy_sid": sid[1], "sale": {"row": 3}, "buy": {"obs_sha": "o"}}


def test_iv_counts_trades_and_fails_a_miss_or_a_gap():
    g = game(rao=[r_swap(5)], events=[NR, {"rule": "RAO", "action": "SellJoker"}])
    ok = lambda a, s, b: True                                            # noqa: E731
    r = I.check_iv("RAO1C", [K], {K: rec(trace(), trades=[trade()])}, {K: g}, ok)
    assert r["pass"] and r["trades"] == 1
    assert not I.check_iv("RAO1C", [K], {K: rec(trace(), trades=[trade()])}, {K: g}, lambda a, s, b: False)["pass"]

    def boom(a, s, b):
        raise AssertionError("Rebuilt: enumeration moved the table generator")
    assert not I.check_iv("RAO1C", [K], {K: rec(trace(), trades=[trade()])}, {K: g}, boom)["pass"]
    assert not I.check_iv("RAO1C", [K], {K: rec(trace(), trades=[])}, {K: g}, ok)["pass"]          # a capture gap
    assert not I.check_iv("RAO1C", [K], {K: rec(trace(), trades=[trade(sid=(11, 23))])}, {K: g}, ok)["pass"]
    assert not I.check_iv("RAO1C", [K], {}, {K: g}, ok)["pass"]                                    # a missing game
    assert I.coverage("RAO1C", [K], {K: g})["count"] == 1


def test_iv_reads_rr_swaps_after_rerolls():
    g = game(rr=rr_log_with_swap(), events=EV_RR)
    ok = lambda a, s, b: True                                                   # noqa: E731
    r = I.check_iv("RR78AO1C", [K], {K: rec(trace(), trades=[trade(4)])}, {K: g}, ok)
    assert r["pass"] and r["trades"] == 1
    assert not I.check_iv("RR78AO1C", [K], {K: rec(trace(), trades=[])}, {K: g}, ok)["pass"]


def test_passes_agree_ignores_timing_only():
    g = game(rao=[{**r_swap(5), "seconds": 0.5}], events=[NR, {"rule": "RAO", "action": "SellJoker"}])
    g["row"]["rao_seconds"] = 1.0
    again = copy.deepcopy(g)
    again["row"]["rao_seconds"], again["rao_log"][0]["seconds"] = 2.0, 0.7     # a second play's timing
    assert I.passes_agree("RAO1C", [K], {K: again}, {K: g})["pass"]
    again["rao_log"][0]["lb"] = 0.1                                             # anything else is a difference
    r = I.passes_agree("RAO1C", [K], {K: again}, {K: g})
    assert not r["pass"] and "rao_log" in r["failures"][0]
    assert not I.passes_agree("RAO1C", [K], {}, {K: g})["pass"]                 # a game one play lacks


# ------------------------------------------------------------------------------------------------ report pieces
def test_launch_rule_b2_alone_coverage_alone_and_shared_failures():
    ident, cov = {a: True for a in I.ARMS}, {"RAO1C": True, "RR78AO1C": True}
    assert I.launches(ident, cov) == {"a": True, "b1": True, "b2": True}
    assert I.launches(ident, {**cov, "RAO1C": False}) == {"a": True, "b1": False, "b2": True}   # coverage: that arm
    assert I.launches({**ident, "RR78AO1C": False}, cov) == {"a": True, "b1": True, "b2": False}
    for shared in ("AO1C", "SHAO1C", "RAO1C"):                                       # identity: every run
        assert I.launches({**ident, shared: False}, cov) == {"a": False, "b1": False, "b2": False}


def test_engine_and_deps_must_agree():
    g = game()
    assert I.same_identity([g, copy.deepcopy(g)]) == ({"v": 1}, {"jackdaw": "0.2.3"})
    h = copy.deepcopy(g)
    h["identity"]["s26c"]["deps"]["jackdaw"] = "0.2.4"
    with pytest.raises(SystemExit, match="dependency sets"):
        I.same_identity([g, h])


def test_info_unscripted_compares_only_games_without_a_rule_step():
    plain = game(rao=[{"outcome": "no_pass", "step": 3}])
    traded = game(974002, rao=[r_swap(5)], events=[NR, {"rule": "RAO", "action": "SellJoker"}])
    k2 = (P1, 974002)
    r = I.info_unscripted("RAO1C", [K, k2], {K: plain, k2: traded}, {K: copy.deepcopy(plain)})
    assert r["pass"] and r["games"] == 1 and r["gating"] is False


# ------------------------------------------------------------------------------------------------ the batch, end to end
#: the fake world's games: rows 0-1 base, 2-3 extension, all on P1
DEALS = (974000, 974001, 974002, 974003)
EV_R = [NR, {"rule": "RAO", "action": "SellJoker"}, {"rule": "RAO", "action": "BuyCard"}]
EV_RR = [NR, {"rule": "RR", "action": "Reroll"}, {"rule": "RAO", "action": "SellJoker"},
         {"rule": "RAO", "action": "BuyCard"}]


def rr_log_with_swap():
    """RR at step 4: k=0 no pass, a reroll (action 4, hash h4), then k=1 swaps 11 for 22."""
    return [{"kind": "eval", "outcome": "no_pass", "step": 4, "events_before": 1},
            {"kind": "reroll", "outcome": "", "step": 4, "events_before": 1, "visit": 2, "blinds_done": 2, "action": 4,
             "hash_after": "h4"},
            {"kind": "eval", "outcome": "swap", "step": 4, "events_before": 1, "visit": 2, "blinds_done": 2,
             "sale_action": 5, "sale_hash": "h5", "sell_sid": 11, "buy_sid": 22}]


def world_games(r_swaps=(974000, 974001), rr_games=(974000, 974001)) -> dict:
    """{arm: {key: (line, trace record)}}: R trades in `r_swaps`, an RR reroll and swap in `rr_games`."""
    out: dict = {a: {} for a in I.ARMS}
    for d in DEALS:
        k = (P1, d)
        out["AO1C"][k] = (game(d), rec(trace()))
        out["SHAO1C"][k] = (game(d), rec(trace()))
        out["RAO1C"][k] = ((game(d, rao=[r_swap(5)], events=EV_R), rec(trace(), trades=[trade(5)], marks=[5, 6]))
                           if d in r_swaps else (game(d, rao=[{"outcome": "no_pass", "step": 3}]), rec(trace())))
        out["RR78AO1C"][k] = ((game(d, rr=rr_log_with_swap(), events=EV_RR),
                               rec(trace(), trades=[trade(4)], marks=[4, 5, 6]))
                              if d in rr_games else (game(d, rr=[]), rec(trace())))
    return out


class World:
    """Fakes at the runner's play seams (priced_pass, trace_pass, load_lines, load_traces, s1.index_copy,
    sale_reaches_buy, tree_clean): games come from `games`, `priced` overrides a priced line, `throw` names the
    ("priced" | "trace", arm) calls that raise. Every call is recorded."""

    def __init__(self, mp, games, priced=None, throw=(), clean=(True, True)):
        self.games, self.priced, self.throw, self.clean = games, priced or {}, set(throw), list(clean)
        self.calls: list[tuple[str, str, dict]] = []
        self.at: dict[str, tuple[str, str, dict]] = {}
        mp.setattr(I, "priced_pass", self.priced_pass)
        mp.setattr(I, "trace_pass", self.trace_pass)
        mp.setattr(I, "load_lines", self.load_lines)
        mp.setattr(I, "load_traces", self.load_traces)
        mp.setattr(I, "sale_reaches_buy", lambda a, s, b: True)
        mp.setattr(I, "tree_clean", lambda: self.clean.pop(0), raising=False)
        mp.setattr(I.s1, "index_copy", lambda a, root, deals: {d: json.dumps(games["AO1C"][(a, d)][0]) for d in deals})

    def _play(self, what, arm, lists, where):
        nth = 1 + sum(c[:2] == (what, arm) for c in self.calls)
        if (what, arm) in self.throw or (what, arm, nth) in self.throw:
            raise AssertionError(f"injected: {what} {arm} call {nth}")
        self.calls.append((what, arm, copy.deepcopy(lists)))
        self.at[str(where)] = (what, arm, lists)

    def priced_pass(self, out, arm, lists, workers, chunk_games, time_cap, disk_cap):
        self._play("priced", arm, lists, Path(out) / "ckpt")
        n = sum(len(v) for v in lists.values())
        return {"games": n, "worker_s_per_game": 2.0, "games_per_s": 1.0, "bytes_per_game": 100.0,
                "in_game_s_per_game": 1.0, "workers": workers, "chunk_games": chunk_games, "chunks": n,
                "wall_seconds": 1.0, "finish_seconds": 0.5, "results_sha256": "r" * 64, "done_sha256": "d" * 64}

    def trace_pass(self, folder, arm, lists, workers):
        self._play("trace", arm, lists, Path(folder) / "ckpt")
        self.at[str(folder)] = ("trace", arm, lists)
        (Path(folder) / "traces").mkdir(parents=True)                  # a record file, for the report's trace_sha256
        (Path(folder) / "traces" / f"{arm}.jsonl").write_text(json.dumps(lists) + "\n")

    def keys(self, where):
        what, arm, lists = self.at[str(where)]
        return what, arm, [(a, d) for a, ds in lists.items() for d in ds]

    def load_lines(self, ckpt):
        what, arm, ks = self.keys(ckpt)
        return {k: copy.deepcopy(self.priced[(arm, k)] if what == "priced" and (arm, k) in self.priced
                                 else self.games[arm][k][0]) for k in ks}

    def load_traces(self, folder):
        _, arm, ks = self.keys(folder)
        return {k: copy.deepcopy(self.games[arm][k][1]) for k in ks}

    def priced_lists(self, arm):
        return [c[2] for c in self.calls if c[:2] == ("priced", arm)]


def run_main(tmp_path, *extra, workers=2):
    tmp_path.mkdir(parents=True, exist_ok=True)
    f = tmp_path / "dev.tsv"
    f.write_text(i0_list(list(DEALS), ["base", "base", "ext", "ext"]))
    out = tmp_path / "out"
    code = I.main(["--out", str(out), "--workers", str(workers), "--dev-list", str(f), "--archive", str(tmp_path),
                   "--ext-step", "1", *extra])
    rep = out / "i0_report.json"
    return code, (json.loads(rep.read_text()) if rep.exists() else None), out


def test_extension_games_are_priced_and_the_report_binds_each_roster(tmp_path, monkeypatch):
    """Sol r2 BASE_ONLY_PRICE: RAO1C's second trade is in the extension. Every game an arm plays goes through the
    priced driver pass (AO1C over the longest extension, SHAO1C base only), and the report binds each arm's roster."""
    w = World(monkeypatch, world_games(r_swaps=(974000, 974002)))
    code, rep, _ = run_main(tmp_path)
    assert code == 0 and rep["pass"] is True
    assert w.priced_lists("RAO1C") == [{P1: [974000, 974001, 974002]}]
    assert w.priced_lists("AO1C") == [{P1: [974000, 974001, 974002]}]
    assert w.priced_lists("SHAO1C") == [{P1: [974000, 974001]}]
    assert w.priced_lists("RR78AO1C") == [{P1: [974000, 974001]}]
    rows = I.parse_i0_text(i0_list(list(DEALS), ["base", "base", "ext", "ext"]))
    for arm, n in (("AO1C", 3), ("SHAO1C", 2), ("RAO1C", 3), ("RR78AO1C", 2)):
        x = rep["arms"][arm]
        assert x["priced_games"] == n and x["games"] == n and x["finish_seconds"] == 0.5 and x["error"] is None
        assert x["roster_sha256"] == hashlib.sha256(I.s1.i0_text(rows[:n]).encode()).hexdigest()
        assert x["done_sha256"] == "d" * 64
        assert all(isinstance(c["pass"], bool) for c in x["checks"].values())
    assert rep["arms"]["RAO1C"]["coverage_pass"] is True and rep["tree_clean"] is True and rep["optimize"] == 0


def test_iv_checks_rr_trades_too(tmp_path, monkeypatch):
    """Sol r2 RR_IV_MISSING: RR's swaps (R's execute, here after a reroll) are checked by (iv) like R's; a swap the
    capture missed fails b2 only."""
    games = world_games()
    World(monkeypatch, games)
    code, rep, _ = run_main(tmp_path / "ok")
    checks = rep["arms"]["RR78AO1C"]["checks"]
    assert code == 0 and "iv" in checks and checks["iv"]["pass"] and checks["iv"]["trades"] == 2
    games["RR78AO1C"][(P1, 974001)][1]["trades"] = []                  # the capture missed an executed RR swap
    World(monkeypatch, games)
    code, rep, _ = run_main(tmp_path / "gap")
    assert code == 2 and not rep["arms"]["RR78AO1C"]["checks"]["iv"]["pass"]
    assert [rep["arms"][a]["pass"] for a in ("SHAO1C", "RAO1C", "RR78AO1C")] == [True, True, False]


def test_priced_and_traced_plays_must_agree_in_every_game(tmp_path, monkeypatch):
    """Sol r2 PRICED_TRADE_IGNORED: the priced RAO1C play of 974001 traded, the traced one did not. Every game of every
    arm, traded or not, must be the same in both plays apart from timing."""
    games = world_games(r_swaps=(974000, 974002))                       # 974001: no trade in the traced play
    k = (P1, 974001)
    World(monkeypatch, games, priced={("RAO1C", k): game(974001, rao=[r_swap(5)], events=EV_R)})
    code, rep, _ = run_main(tmp_path / "trade")
    assert code == 1 and not rep["arms"]["RAO1C"]["checks"]["passes_agree"]["pass"]
    timing = copy.deepcopy(games["RAO1C"][k][0])
    timing["seconds"], timing["row"]["rao_seconds"], timing["rao_log"][0]["seconds"] = 7.0, 3.0, 9.0
    World(monkeypatch, games, priced={("RAO1C", k): timing})
    code, rep, _ = run_main(tmp_path / "timing")
    assert code == 0 and all(rep["arms"][a]["checks"]["passes_agree"]["pass"] for a in I.ARMS)
    other = game(974001)
    other["row"]["steps"] = 11
    World(monkeypatch, games, priced={("SHAO1C", k): other})
    code, rep, _ = run_main(tmp_path / "shadow")
    assert code == 1 and not rep["arms"]["SHAO1C"]["checks"]["passes_agree"]["pass"]


@pytest.mark.parametrize("games, throw", [
    (world_games(), ("priced", "RR78AO1C")),                            # Sol r2 RR_ONLY_THROW
    (world_games(), ("trace", "RR78AO1C")),
    (world_games(rr_games=(974000,)), ("trace", "RR78AO1C", 2))])       # in RR78AO1C's coverage extension
def test_an_exception_confined_to_rr78_fails_b2_only(tmp_path, monkeypatch, games, throw):
    World(monkeypatch, games, throw=[throw])
    code, rep, _ = run_main(tmp_path)
    assert code == 2 and rep is not None and rep["pass"] is True
    x = rep["arms"]["RR78AO1C"]
    assert x["pass"] is False and "injected" in x["error"] and x["price_worker_s"] is None
    assert [rep["arms"][a]["pass"] for a in ("AO1C", "SHAO1C", "RAO1C")] == [True, True, True]
    assert all(rep["arms"][a]["error"] is None for a in ("AO1C", "SHAO1C", "RAO1C"))


@pytest.mark.parametrize("throw", [("priced", "RAO1C"), ("trace", "RAO1C"), ("priced", "AO1C"), ("trace", "AO1C"),
                                   ("priced", "SHAO1C"), ("trace", "SHAO1C")])
def test_an_exception_in_shared_work_stops_the_batch(tmp_path, monkeypatch, throw):
    World(monkeypatch, world_games(rr_games=(974000,)), throw=[throw])
    code, rep, out = run_main(tmp_path)
    assert code == 1 and rep is None and "injected" in (out / "i0_failed.json").read_text()


def test_a_chunk_size_below_the_workers_is_refused_before_any_game(tmp_path, monkeypatch):
    """Sol r2 CHUNK_CONCURRENCY: --chunk-games that gives fewer than min(W, games) driver chunks is refused."""
    w = World(monkeypatch, world_games())
    code, rep, out = run_main(tmp_path, "--chunk-games", "25", workers=15)
    assert code == 1 and rep is None and w.calls == [] and "chunk" in (out / "i0_failed.json").read_text()


def test_more_workers_than_games_probe():
    """Sol r3 finding 4: 24 priced games at W=25 cannot measure the price at W (at most 24 workers get work)."""
    lists = {P1: list(range(974000, 974024))}
    with pytest.raises(SystemExit, match="games"):
        I.check_chunks(lists, 25, 1)
    I.check_chunks(lists, 24, 1)


def test_auto_chunks_fill_the_workers_on_uneven_lists():
    for lists in ({"a": list(range(10)), "b": list(range(7)), "c": list(range(7))}, {"a": [1], "b": list(range(9))}):
        games = sum(len(v) for v in lists.values())
        for w in (1, 2, 7, 8, 11, 15, 40):
            cg = I.auto_chunk_games(lists, w)
            assert sum(-(-len(v) // cg) for v in lists.values()) >= min(w, games)


def test_a_tree_changed_during_the_batch_blocks_every_launch(tmp_path, monkeypatch):
    World(monkeypatch, world_games(), clean=(True, False))
    code, rep, _ = run_main(tmp_path)
    assert code == 1 and rep["tree_clean"] is False and rep["pass"] is False
    assert not any(x["pass"] for x in rep["arms"].values())


def test_a_code_commit_during_the_batch_blocks_every_launch(tmp_path, monkeypatch):
    """A clean tree at both ends is not enough: the scripts/native/tests trees (or the pinned code) moving mid-batch
    means part of the batch played other code."""
    World(monkeypatch, world_games())
    trees = iter([{"scripts": "a"}, {"scripts": "b"}, {"scripts": "b"}])
    monkeypatch.setattr(I.r33, "git_trees", lambda *a: next(trees))
    code, rep, _ = run_main(tmp_path)
    assert code == 1 and rep["tree_clean"] is False and not any(x["pass"] for x in rep["arms"].values())


def test_a_notes_commit_during_the_batch_blocks_nothing(tmp_path, monkeypatch):
    """A1.1: heads are bound by their scripts/native/tests trees, so a log-row commit mid-batch changes no verdict."""
    World(monkeypatch, world_games())
    heads = iter(["a" * 40] + ["b" * 40] * 5)
    monkeypatch.setattr(I.r33, "git_head", lambda: next(heads))
    code, rep, _ = run_main(tmp_path)
    assert rep["tree_clean"] is True


def test_optimized_python_is_refused(tmp_path):
    import subprocess
    f = tmp_path / "dev.tsv"
    f.write_text(i0_list([974000], ["base"]))
    p = subprocess.run([sys.executable, "-O", str(ROOT / "scripts" / "round33_i0.py"), "--out", str(tmp_path / "o"),
                        "--workers", "1", "--dev-list", str(f)], capture_output=True, text=True)
    assert p.returncode == 1 and "-O" in (tmp_path / "o" / "i0_failed.json").read_text()


# ------------------------------------------------------------------------------------------------ admission re-derives
from test_round33_run import evidence, i0_report, on_mac, pins  # noqa: E402,F401  (fixtures and helpers)

RECHECK = I.recheck                                  # the real one, whatever a fixture of test_round33_run stubs in


def test_the_report_binds_every_trace_record_file_by_sha256(tmp_path, monkeypatch):
    """Property 1 (r4 fix): each arm's trace_sha256 lists every trace-pass record file in the I0 folder."""
    World(monkeypatch, world_games(r_swaps=(974000, 974002)))
    code, rep, out = run_main(tmp_path)
    assert code == 0
    for arm in I.ARMS:
        files = sorted((out / "trace" / arm).rglob("*.jsonl"))
        assert files and rep["arms"][arm]["trace_sha256"] == {
            str(p.relative_to(out)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def test_admission_refuses_checks_its_i0_records_do_not_back(pins, on_mac, tmp_path, monkeypatch):
    """r4 probe CHECKS_SELF_REPORTED: a hand-made report whose checks say pass while listing failures, beside certified
    priced outputs but with no trace pass, admits no run."""
    monkeypatch.setattr(I, "recheck", RECHECK)
    bad = {"pass": True, "n_fail": 5, "games": 24, "failures": ["deal x: trace differs"]}
    rep = i0_report(tmp_path / "i0" / "mac.json", "mac", 15,
                    arm={"RAO1C": {"checks": {"iii": bad, "iv": bad, "passes_agree": bad}}, "AO1C": {"checks": {"i": bad}}})
    assert not (rep.parent / "trace").exists()
    with pytest.raises(SystemExit, match="trace"):
        evidence(tmp_path / "b1", "b1", 15, rep)
    assert not (tmp_path / "b1" / "manifest.json").exists()


def test_admission_needs_each_check_recomputed_as_the_report_says(pins, on_mac, tmp_path, monkeypatch):
    """Property 2: every check the run needs, and the run arm's coverage, must be recomputed from the I0 records as
    passing and equal to the report's."""
    cov = {a: {"coverage": {"what": w, "count": 2, "need": 2, "games": 24, "pass": True}}       # as the batch writes it
           for a, w in (("RAO1C", "executed R trades"), ("RR78AO1C", "RR rerolls"))}
    rep = i0_report(tmp_path / "i0" / "mac.json", "mac", 15, arm=cov)
    doc = json.loads(rep.read_text())
    seen = []

    def recheck_as(changes):
        def recheck(folder, arms, rows=None, report=None, archive=None):
            seen.append((Path(folder), tuple(arms), report == doc))
            got = {a: {**copy.deepcopy(doc["arms"][a]["checks"]), "coverage": doc["arms"][a]["coverage"]} for a in arms}
            for (a, c), v in changes.items():
                got[a][c] = v
            return got
        monkeypatch.setattr(I, "recheck", recheck)

    recheck_as({})
    evidence(tmp_path / "ok", "b2", 15, rep)
    assert seen and set(seen) == {(rep.parent, tuple(I.ARMS), True)}       # build and admit each recheck
    for kind, (a, c), v in (("b1", ("RAO1C", "iv"), {"pass": False}), ("a", ("AO1C", "i"), {"pass": True, "n": 1}),
                            ("b2", ("RR78AO1C", "passes_agree"), {"pass": False}),
                            ("b1", ("RAO1C", "coverage"), {"count": 1, "pass": False})):
        recheck_as({(a, c): v})
        with pytest.raises(SystemExit, match="recompute"):
            evidence(tmp_path / f"{kind}{a}{c}", kind, 15, rep)


def trace_folder(tmp_path):
    """An I0 folder with one trace batch of one game (a checkpoint line and its trace record) and their sha256s."""
    out = tmp_path / "out"
    b = out / "trace" / "AO1C" / "b00"
    (b / "ckpt").mkdir(parents=True)
    (b / "traces").mkdir()
    line = {**game(974001), "identity": {**game()["identity"], "model_sha256": I.s1.PINS[P1]}}
    (b / "ckpt" / "x.jsonl").write_text(json.dumps(line) + "\n")
    (b / "traces" / "x.jsonl").write_text(json.dumps(rec(trace())) + "\n")
    return out, {str(p.relative_to(out)): hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in (b / "ckpt" / "x.jsonl", b / "traces" / "x.jsonl")}


def test_trace_records_are_read_only_as_the_report_hashed_them(tmp_path):
    """Property 2: a trace record file that is missing, altered or not listed refuses the recheck."""
    out, listed = trace_folder(tmp_path)
    lines, traces = I.trace_records(out, "AO1C", listed)
    assert list(lines) == [K] and traces[K]["trace"] == trace()
    p = out / "trace/AO1C/b00/traces/x.jsonl"
    good = p.read_bytes()
    p.write_bytes(good.replace(b"h1", b"h9"))
    with pytest.raises(SystemExit, match="sha256"):
        I.trace_records(out, "AO1C", listed)
    p.unlink()
    with pytest.raises(SystemExit, match="x.jsonl"):
        I.trace_records(out, "AO1C", listed)
    p.write_bytes(good)
    (p.parent / "y.jsonl").write_bytes(good)
    with pytest.raises(SystemExit, match="y.jsonl"):
        I.trace_records(out, "AO1C", listed)
    with pytest.raises(SystemExit, match="trace_sha256"):
        I.trace_records(out, "AO1C", None)


def test_i_requires_the_whole_roster_in_both_passes():
    other = (P1, 974002)
    arch = {K: game(), other: game(974002)}
    lines = {"AO1C": {K: arch[K]}}
    checks, _ = I.arm_checks("AO1C", [K, other], lines, {}, {K: arch[K]}, arch)
    assert not checks["i"]["pass"]
    assert checks["i"]["n_fail"] == 2
