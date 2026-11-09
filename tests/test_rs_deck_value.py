"""Stage 3 step 7 on jackdaw 0.2.3 (py-rust023): shop C3's deck valuation (`scripts/rust_deck_value.py`) against
42404f6's recorded C3 decisions (step 2.1 arms C3 and C3_inject; C3_inject holds Fortune Teller, Steel Joker and Stone
Joker, O1-O3) and the owner decision 3 fixtures (`stage3_fixtures/c3fix`).

Per recorded C3 decision, the port's controller (step 6) is run on the decision's state and every deck operation it
makes is compared with 42404f6's, in order: `apply_tarot` (the destroyed targets; the changed cards' scoring fields),
`score` (removed set, size, `best` per permutation), `value`, `arcana_estimate`; then the decision. The after-Tarot
dicts are Rust's own (`UseConsumable`); a changed card's fields that Rust writes differently are compared under their
class: `hands_played_at_create` (unread on playing cards), `base.original_value` (unread), a Death copy's `costs`
(unread on playing cards), Death's copy of `ability.played_this_ante` (G30, admitted; read by The Pillar only, never
on these Small Blind boards), `base.suit_nominal_original` (G50, admitted; it breaks High Card ties): a game whose
`score` differs is re-run with 42404f6's `suit_nominal_original` on the changed cards (and the step 4-5 named classes)
switched off, equal there is that class.

Routes and decision 3: every board's route is counted (`DeckValuation.routes`); the counts are printed and recorded.
Controls: no enhanced pads, the plain derived-tally board, no stand-in, the NOPEEK seed shifted by one; each fails on
a board it serves.

JRU_S3_EVERY=n (default 1) takes every n-th game file per arm, for quick local runs; the gate uses every file.
"""
from __future__ import annotations

import os
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s3_records as R  # noqa: E402

import rust_deck_value as dv  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
import rust_shop_state as rs3  # noqa: E402
from test_rs_shop_decisions import FA, CASHOUT  # noqa: E402

EVERY = int(os.environ.get("JRU_S3_EVERY", "1"))
C3_TAGS = ("C3", "C3_inject")
need_visits = pytest.mark.skipif(not R.have_visits(C3_TAGS), reason=f"step 2.1 C3 data missing in {R.VISITS}")
UNREAD = ("ability.hands_played_at_create", "base.original_value", "costs.")


def _files(tags):
    for t in tags:
        for p in sorted((R.VISITS / t).glob("s*.jsonl.gz"))[::EVERY]:
            yield p


def _ddiff(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b), key=str):
            out += _ddiff(a.get(k, "<missing>"), b.get(k, "<missing>"), f"{path}.{k}" if path else k)
        return out
    return [] if a == b else [path]


def _norm(base: dict, cards: list[dict]) -> list[dict]:
    """Rust's export of the recorded (42404f6-exported) cards: a from_dict / to_dict round trip on a scratch hand."""
    import copy
    import rust_score as rs
    d = dict(base)
    d["phase"], d["pack"] = "selecting_hand", None
    d["areas"] = dict(base["areas"], hand=[dict(copy.deepcopy(c), debuff=False, facing="front") for c in cards], deck=[],
                      discard=[], play=[], consumables=[], pack_cards=[], shop_jokers=[], shop_vouchers=[],
                      shop_booster=[])
    return rs.game_to_dict(rs.game_from_dict(d))["areas"]["hand"]


SWITCHED = ("g50", "dollar_buffer", "g21", "g17", "g22", "g23", "g182")


def replay_c3(path: Path, control: str = "", routes: Counter | None = None, switched=()) -> tuple[Counter, list]:
    g = R.GameRecords(path)
    end = g.end()
    ctrl = rss.ShopController(end["arm"], native=False, switched=switched)
    ctrl.start(end["seed"])
    n, bad, prev = Counter(), [], None
    for r in g.recs:
        if r["kind"] == "cashout":
            snap = rs3.ShopSnapshot(R.canon.from_json_compatible(r["snap"]))
            ctrl.observe(None, "round_eval")
            ctrl.record_action(snap, "round_eval", FA(CASHOUT, None, None))
            prev = r["step"]
            continue
        if r["kind"] != "decision":
            continue
        if "nsnap" not in r:
            r["nsnap"] = R.native(R.canon.from_json_compatible(r["snap"]), r["sids"])
        snap = rs3.ShopSnapshot(r["nsnap"])
        if prev is not None and r["step"] != prev + 1:
            ctrl.observe(None, "blind_select")
        ctrl.observe(snap, r["phase"])
        table = [FA(*t) for t in r["table"]]
        mask = np.array(r["mask"], dtype=bool)
        ctrl.deck_log, ctrl.deck_control = [], control
        out = ctrl.act(snap, r["phase"], mask, table)
        n["decisions"] += 1
        if out is not None and (int(out[0]), out[1]) == (r["decision"], r["rule"]):
            n["decisions equal"] += 1
        else:
            bad.append((g.name, r["step"], "decision", (r["decision"], r["rule"]), out))
        _compare_ops(g.name, r, ctrl.deck_log, n, bad)
        for x in (getattr(ctrl, "last_deck_valuation", None), ctrl._deck_val):
            if x is not None and routes is not None:
                routes.update(x.routes)
                x.routes.clear()
        ctrl.deck_log = None
        ctrl.record_action(snap, r["phase"], table[r["decision"]], r["rule"])
        prev = r["step"]
    return n, bad


def _compare_ops(name, r, log, n, bad):
    py = r.get("deck") or []
    if len(py) != len(log):
        bad.append((name, r["step"], "deck ops", len(py), len(log)))
    for a, b in zip(py, log):
        n[f"op {a['op']}"] += 1
        if a["op"] != b["op"]:
            bad.append((name, r["step"], "op order", a["op"], b["op"]))
            return
        if a["op"] == "apply_tarot":
            if (a["result"] is None) != (b["result"] is None):
                bad.append((name, r["step"], "apply None", a["key"]))
                continue
            if a["result"] is None:
                continue
            if a["result"]["destroyed"] != b["result"]["destroyed"]:
                bad.append((name, r["step"], "destroyed", a["key"], a["result"]["destroyed"], b["result"]["destroyed"]))
                continue
            want = dict((i, c) for i, c in a["result"]["changed"])
            got = dict((i, c) for i, c in b["result"]["changed"])
            keep = sorted(got)
            wn = _norm(r["nsnap"], [want.get(i) or got[i] for i in keep]) if keep else []
            for i, w in zip(keep, wn):
                for f in _ddiff(w, got[i]):
                    if f.startswith(UNREAD):
                        n[f"apply_tarot {f.split('.')[0]}.{f.split('.')[1]}: unread field"] += 1
                    elif f == "ability.played_this_ante" and a["key"] == "c_death":
                        n["apply_tarot ability.played_this_ante (Death): G30, read by The Pillar only"] += 1
                    elif f == "base.suit_nominal_original":
                        n["apply_tarot base.suit_nominal_original: G50"] += 1
                    else:
                        bad.append((name, r["step"], "after-Tarot field", a["key"], f))
            n["apply_tarot compared"] += 1
        elif a["op"] == "score":
            if (a["removed"], a["size"]) != (b["removed"], b["size"]) or a["best"] != b["best"]:
                bad.append((name, r["step"], "score", a["removed"],
                            [(k, x, y) for k, (x, y) in enumerate(zip(a["best"], b["best"])) if x != y][:4]))
            else:
                n["score equal"] += 1
        elif a["op"] in ("value", "arcana_estimate"):
            if a["value"] != b["value"]:
                bad.append((name, r["step"], a["op"], a["value"], b["value"]))
            else:
                n[f"{a['op']} equal"] += 1


@need_visits
@pytest.mark.parametrize("tag", C3_TAGS)
def test_recorded_c3_decisions(tag):
    n, bad, routes = Counter(), [], Counter()
    for p in _files((tag,)):
        m, b = replay_c3(p, routes=routes)
        n.update(m)
        if b:                           # the game again with G50 and the named classes switched off
            m2, b2 = replay_c3(p, switched=SWITCHED)
            if not b2:
                n[f"games equal with {'+'.join(SWITCHED)} switched off"] += 1
                continue
            b = b2
        bad += b
    print(tag, dict(n), "routes", dict(routes))
    for e in bad[:10]:
        print("  UNEXPLAINED", e)
    assert n["decisions"] > 0 and n["op score"] > 0
    assert not bad, f"{len(bad)} unexplained, e.g. {bad[:2]}"


# ---------------------------------------------------------------------------------------------- owner decision 3
C3FIX = R.DATA / "stage3_fixtures" / "c3fix"
need_c3fix = pytest.mark.skipif(not C3FIX.exists(), reason=f"c3fix fixtures missing in {C3FIX}")


def c3fix_records():
    for p in sorted(C3FIX.glob("s*.jsonl.gz")):
        for r in R.lines(p):
            if r["kind"] == "c3fix":
                r["nsnap"] = R.native(R.canon.from_json_compatible(r["snap"]), r["sids"])
                yield r


def run_c3fix(r, control: str = "") -> tuple[list, list, Counter, list]:
    """(42404f6's before/after bests, the port's, the routes, the port's pool sort_ids) on one fixture board."""
    snap = rs3.ShopSnapshot(r["nsnap"])
    val = rss.Valuation(snap, seed=r["seed"] * 100 + 1, n_hands=len(r["perms"]), stage=1)
    d = dv.DeckValuation(val, snap, seed=r["seed"] * 100 + 1, control=control)
    perms = [np.array(p) for p in r["perms"]]
    after_pool, destroyed = dv.apply_tarot(r["tarot"], val.card_dicts, r["targets"], snap.d)
    mine = [list(d._score(val.card_dicts, perms, set())), list(d._score(after_pool, perms, set(destroyed)))]
    py = [x["best"] for x in r["deck"] if x["op"] == "score"]
    return py, mine, d.routes, [c["sort_id"] for c in val.card_dicts]


def combo_diffs(r, control: str = "") -> tuple[int, list, Counter]:
    """Every combo of every forced permutation after the Tarot, on the board of the route the port takes, against
    42404f6's totals (c3fix `combos_after`): (combos compared, differences (perm, combo, py, rs), routes)."""
    import rust_score as rs
    snap = rs3.ShopSnapshot(r["nsnap"])
    val = rss.Valuation(snap, seed=r["seed"] * 100 + 1, n_hands=len(r["perms"]), stage=1)
    d = dv.DeckValuation(val, snap, seed=r["seed"] * 100 + 1, control=control)
    after_pool, destroyed = dv.apply_tarot(r["tarot"], val.card_dicts, r["targets"], snap.d)
    n, out = 0, []
    for k, (perm, dump) in enumerate(zip(r["perms"], r["combos_after"])):
        idx = [int(i) for i in perm[:d.size]]
        g = rs.game_from_dict(d.route_board(after_pool, idx, set(destroyed), k))
        for combo, py in zip(dump["combos"], dump["totals"]):
            t = int(g.preview_play(tuple(combo)).total)
            n += 1
            if t != py:
                out.append((k, combo, py, t))
    return n, out, d.routes


def _route_of(routes: Counter) -> str:
    return "+".join(sorted(routes)) or "pads"


@need_c3fix
def test_decision3_fixtures():
    """Owner decision 3 (stage0.md "Owner decisions" 3; facts O2, O3): on every fixture board the before-Tarot bests are
    42404f6's (pads); the after-Tarot bests are 42404f6's on the pad, exact-float and stand-in routes; where the
    stand-in is blocked (Baseball Card, Blueprint held) the joker-parameter output is used and every differing sample is
    counted as a decision-3 case (Rust's value, the allowed difference), never the plain board."""
    n, bad, cases = Counter(), [], Counter()
    for r in c3fix_records():
        py, mine, routes, pool = run_c3fix(r)
        name = f"{r['case']} {r['pc']}:{r['size']} {'+'.join(r['first']) or '-'}"
        assert pool == r["pool"], name
        n["boards"] += 1
        if py[0] != mine[0]:
            bad.append((name, "before", [(k, a, b) for k, (a, b) in enumerate(zip(py[0], mine[0])) if a != b][:3]))
        diff = [(k, a, b) for k, (a, b) in enumerate(zip(py[1], mine[1])) if a != b]
        route = _route_of(routes)
        n[f"after: {route}"] += 1
        if diff:
            if "decision 3: joker-parameter output (Rust's value)" in routes:
                cases[name] += len(diff)
                assert all(b - a in (1, -1) for _, a, b in diff), (name, diff)      # 1 ulp of chips x mult, floored
            else:
                bad.append((name, route, diff[:3]))
    print(dict(n), "decision-3 differing samples:", dict(cases))
    for e in bad:
        print("  UNEXPLAINED", e)
    assert n["boards"] >= 10 and n["after: decision 3: stand-in"] >= 1
    assert not bad


@need_c3fix
@pytest.mark.parametrize("control", ["plain_route", "no_stand_in"])
def test_decision3_controls_fail(control):
    """Each route switched off fails on the fixture boards: the plain derived-tally board and the joker-parameter
    output (no stand-in) differ from 42404f6 at combo level on stage0's first failing board (Stone 18 / size 19, two
    Steel cards in the deck, Abstract Joker first: a single Stone card 13433 against 13432); no pads and a shifted seed
    differ on the per-permutation bests (test_recorded_c3_controls_fail)."""
    for r in c3fix_records():
        if control in ("plain_route", "no_stand_in"):
            if (r["case"], r["ksteel"], r["first"]) != ("combo_tower", 2, ["j_abstract"]):
                continue
            _, diffs, _ = combo_diffs(r, control)
            if diffs:
                return
    pytest.fail(f"control {control} passed: the check cannot see it")


@need_visits
@pytest.mark.parametrize("control", ["no_pads", "seed_shift"])
def test_recorded_c3_controls_fail(control):
    """The pad route's enhanced pads and the NOPEEK seed, each switched off, fail on the recorded C3_inject decisions
    (Steel / Stone Joker held while Chariot / Tower change the counts; Lucky cards from The Magician roll)."""
    for p in sorted((R.VISITS / "C3_inject").glob("s*.jsonl.gz")):
        _, bad = replay_c3(p, control)
        if bad:
            return
    pytest.fail(f"control {control} passed: the check cannot see it")


@need_visits
def test_live_view_control_fails():
    """The boards read the decision's live view (DeckValuation._live; 42404f6 sets `Valuation.raw` every decision,
    scripted_shop.py:481). With the creating decision's snapshot instead (control `creating_snap`), C3_inject/s794204
    differs at step 112 (one $5 buy after the deck valuation was built: Bootstraps reads $125, not $130), with every
    named class switched off."""
    p = R.VISITS / "C3_inject" / "s794204.jsonl.gz"
    _, bad = replay_c3(p, "creating_snap", switched=SWITCHED)
    assert any(b[1] == 112 and b[2] == "score" for b in bad), bad[:4]


@need_c3fix
def test_decision3_combo_level():
    """Owner decision 3 at combo level (stage0.md (iv) round 2: the Stone 18 / size 19 board's single-Stone-card plays,
    13432 on 42404f6, 13433 on the joker-parameter route, 14098 on the plain board): the stand-in route gives 42404f6's
    total on every combo; where it is blocked, the joker-parameter output differs by at most 1 (logged); the plain board
    (control) differs more."""
    n, cases, bad = Counter(), Counter(), []
    for r in c3fix_records():
        if "combos_after" not in r:
            continue
        name = f"{r['case']} {r['pc']}:{r['size']} {'+'.join(r['first']) or '-'}"
        m, diffs, routes = combo_diffs(r)
        route = _route_of(routes)
        n[f"combos ({route})"] += m
        if diffs and "decision 3: joker-parameter output (Rust's value)" in routes:
            cases[name] += len(diffs)
            if any(abs(t - py) > 1 for *_, py, t in diffs):
                bad.append((name, route, diffs[:3]))
        elif diffs:
            bad.append((name, route, diffs[:3]))
    print(dict(n), "decision-3 combos at Rust's value:", dict(cases))
    for e in bad:
        print("  UNEXPLAINED", e)
    assert n["combos (decision 3: stand-in)"] > 0
    assert not bad
