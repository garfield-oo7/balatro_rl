"""Stage 3 step 6 on jackdaw 0.2.3 (py-rust023): the shop controller (`rust_scripted_shop.ShopController`) against
42404f6's recorded decisions (step 2.1, every arm: C, D, C3, C3_inject, run07_s1_C, C2, C2s, D2, E2, run07_s1_B).

The replay. One controller per game, fed the recorded states in order as `play_seed` fed 42404f6's: each decision's
converted state (42404f6's sort_ids restored, `s3_records.native`) and each cash-out's round_eval state. 42404f6 calls
`observe` on every step; the records hold only the shop decisions and the cash-outs, so an off-shop `observe` is put in
where the record shows one happened:
- scripted arms: every shop-phase step is a record (`act` runs on each), so a step gap between two records means a
  non-shop step (a new visit, or a tag pack outside the shop);
- arm B: only `restrict` in phase `shop` is recorded (pack openings inside the shop are not), so the off-shop observe is
  put in when the record's visit index moves on. B's visit count is therefore given, not tested; its visits' fields
  are, except `pack_picks` (counted on those unrecorded pack_opening steps; the regenerated play_seed rows check it).
After each decision the replay records the action 42404f6 took (the port stays on 42404f6's track when it differs; the
difference is counted).

Compared per decision: the action index and rule (`act`), the restricted mask (`restrict`, arm B), `_pending` (kind,
sort_id, rule), the seen-joker order, the boards the decision valued (cache misses), the `_event` row; per cash-out the
interest (`round_interest`, rental_paid False on a transferred state); per game the play_seed row's `visits` (every
VisitStats field but the two seconds fields; NaN equal to NaN), `interest`, `shop_visits`, `dollars_at_shops`; per pack
estimate, the seen jokers as the port holds them against 42404f6's live objects at the call (notes_123 open point 4).

A differing decision is re-run with the game replayed under the named classes switched off (`Valuation.switched`, the
step 4-5 routes): equal there is that class, anything else is unexplained and fails.

JRU_S3_EVERY=n (default 1) takes every n-th game file per arm, for quick local runs; the gate uses every file.
"""
from __future__ import annotations

import math
import os
import sys
from collections import Counter, namedtuple
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s3_records as R  # noqa: E402

import rust_scripted_shop as rss  # noqa: E402
import rust_shop_state as rs3  # noqa: E402

EVERY = int(os.environ.get("JRU_S3_EVERY", "1"))
ALL_TAGS = R.STAGE1_TAGS + R.STAGE2_TAGS + ("run07_s1_B",)
need_visits = pytest.mark.skipif(not R.have_visits(ALL_TAGS), reason=f"step 2.1 data missing in {R.VISITS}")
FA = namedtuple("FA", "action_type entity_target card_target")
CASHOUT = 4
SECONDS = ("valuation_seconds", "decision_seconds")
SWITCHED = ("dollar_buffer", "g21", "g17", "g22", "g23", "g182")


def _files(tags):
    for t in tags:
        for p in sorted((R.VISITS / t).glob("s*.jsonl.gz"))[::EVERY]:
            yield p


def _eq(a, b) -> bool:
    if isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b):
        return True
    return a == b


def _visit_diff(mine: dict, rec: dict) -> list[str]:
    rec = R.canon.from_json_compatible(rec)
    return [f"{k}: py={rec[k]} rs={mine.get(k)}" for k in rec if k not in SECONDS and not _eq(mine.get(k), rec[k])]


def replay(path: Path, control: str = "", switched=()) -> tuple[Counter, list]:
    """One game's records through a fresh controller; (counts, differences)."""
    g = R.GameRecords(path)
    end = g.end()
    arm = end["arm"]
    seed = end["seed"]
    ctrl = rss.ShopController(arm, native=False, control=control, switched=switched)
    ctrl.start(seed)
    n, bad = Counter(), []
    prev = None
    for r in g.recs:
        if r["kind"] == "cashout":
            snap = rs3.ShopSnapshot(R.canon.from_json_compatible(r["snap"]))   # converter sort_ids (no `sids`):
            ctrl.observe(None, "round_eval")                                   # no seen-joker refresh from it
            ctrl.record_action(snap, "round_eval", FA(CASHOUT, None, None))
            n["cashouts"] += 1
            if ctrl.interest[-1] != r["interest"]:
                bad.append((g.name, r["step"], "interest", r["interest"], ctrl.interest[-1]))
            prev = r["step"]
            continue
        if r["kind"] != "decision":
            continue
        if "nsnap" not in r:
            r["nsnap"] = R.native(R.canon.from_json_compatible(r["snap"]), r["sids"])
        snap = rs3.ShopSnapshot(r["nsnap"])
        phase = r["phase"]
        if ctrl.scripted:
            if prev is not None and r["step"] != prev + 1:
                ctrl.observe(None, "blind_select")
        elif r["visit"] > len(ctrl.visits):
            ctrl.observe(None, "blind_select")
        ctrl.observe(snap, phase)
        if ctrl.scripted and len(ctrl.visits) != r["visit"]:
            bad.append((g.name, r["step"], "visit index", r["visit"], len(ctrl.visits)))
        mask = np.array(r["mask"], dtype=bool)
        table = [FA(*t) for t in r["table"]]
        n["decisions"] += 1
        if r["via"] == "act":
            boards0 = ctrl.n_boards()
            out = ctrl.act(snap, phase, mask, table)
            if out is None or (int(out[0]), out[1]) != (r["decision"], r["rule"]):
                bad.append((g.name, r["step"], "decision", (r["decision"], r["rule"]), out))
            else:
                n["decisions equal"] += 1
            if not mask[out[0]] if out is not None else False:
                bad.append((g.name, r["step"], "illegal", out))
            pend = ctrl.pending_record()
            if pend != r["pending"]:
                bad.append((g.name, r["step"], "pending", r["pending"], pend))
            if ctrl.seen_ids() != r["seen"]:
                bad.append((g.name, r["step"], "seen", r["seen"][-4:], ctrl.seen_ids()[-4:]))
            nb = ctrl.n_boards() - boards0
            if nb != len(r.get("boards") or []):
                bad.append((g.name, r["step"], "boards", len(r.get("boards") or []), nb))
            for pe in r.get("pack_estimates") or []:
                for sid, d, _ in pe["seen"]:
                    n["seen cards at estimates"] += 1
                    mine = ctrl.seen.get(sid)
                    if mine == rs3.card(d):
                        n["seen cards equal"] += 1
                    elif _per_frame_only(mine, rs3.card(d)):
                        n["seen cards: per-frame export form"] += 1
                    else:
                        bad.append((g.name, r["step"], "seen card", sid))
            rule = r["rule"]
        else:
            m = ctrl.restrict(snap, phase, mask, table)
            if [bool(x) for x in m] != r["restricted"]:
                bad.append((g.name, r["step"], "restrict"))
            else:
                n["masks equal"] += 1
            rule = ""
        fa = table[r["decision"]] if r["decision"] < len(table) else None
        if fa is not None:
            if phase in rss.SHOP_PHASES:
                ev = rss.event(snap, phase, fa, seed, rule)
                if r.get("event") is not None and ev != r["event"]:
                    bad.append((g.name, r["step"], "event", r["event"], ev))
            ctrl.record_action(snap, phase, fa, rule)
        prev = r["step"]
    row = end["row"]
    mine = ctrl.row_fields()
    for k in ("shop_visits", "dollars_at_shops", "interest"):
        if mine[k] != row[k]:
            bad.append((g.name, "end", k, row[k], mine[k]))
    for i, (v, rv) in enumerate(zip(mine["visits"], row["visits"])):
        if not ctrl.scripted:           # arm B: the pack_opening steps (the model's picks) are not in the records
            rv = {k: x for k, x in rv.items() if k != "pack_picks"}
            n["B visits: pack_picks not in the records"] += 1
        d = _visit_diff(v, rv)
        if d:
            bad.append((g.name, "visit", i, d[:4]))
    n["visits"] += len(row["visits"])
    return n, bad


def _per_frame_only(a, b) -> bool:
    """Seen cards differing only in a per-frame field (Stencil, Throwback x_mult; Swashbuckler mult) that 42404f6's
    live object holds bare and the converter wrote (notes_123 section 5, compat measure)."""
    import dataclasses
    if a is None or b is None:
        return False
    da, db = dataclasses.asdict(a), dataclasses.asdict(b)
    keys = {k for k in da if da[k] != db[k]} - {"ability", "source"}
    if keys:
        return False
    from rust_shop_view import PER_FRAME_FIELDS
    fix = PER_FRAME_FIELDS.get(a.center_key)
    if fix is None or any(db["ability"].get(f) != v for f, v in fix.items()):
        return False
    return {**da["ability"], **fix} == db["ability"]


def check(tags, control: str = "") -> tuple[Counter, list]:
    n, bad = Counter(), []
    for p in _files(tags):
        m, b = replay(p, control)
        n.update(m)
        if b and control:               # a control only has to fail once
            return n, b
        if b and not control:
            m2, b2 = replay(p, switched=SWITCHED)
            if not b2:
                n[f"games equal with {'+'.join(SWITCHED)} switched off"] += 1
                continue
            b = b2
        bad += b
    return n, bad


@need_visits
@pytest.mark.parametrize("tag", ALL_TAGS)
def test_recorded_shop_decisions(tag):
    n, bad = check((tag,))
    print(tag, dict(n))
    for e in bad[:10]:
        print("  UNEXPLAINED", e)
    assert n["decisions"] > 0
    assert not bad, f"{len(bad)} unexplained, e.g. {bad[:2]}"


CONTROLS = {                    # control -> an arm whose records it must fail on
    "pending_by_index": "C",    # `_pending` found by the bought card's index at the plan, not its sort_id
    "no_leave_rule": "C",       # a seen joker that left the game keeps added_to_deck (C/s790324, s790330 Gros Michel)
    "reserve_flat": "C2",       # the reserve schedule read as flat
    "vpd_per_visit": "C2",      # stage 2's exchange rate from this visit's offers only
}


@need_visits
@pytest.mark.parametrize("control", sorted(CONTROLS))
def test_shop_decision_controls_fail(control):
    n, bad = check((CONTROLS[control],), control)
    assert n["decisions"] > 0
    assert bad, f"control {control} passed: the check cannot see it"


# ------------------------------------------------------------------------------------- seen joker removed in a step
def _seen_game(keys, before_blind: bool, seed: str = "794901"):
    """A native 0.2.3 game (probe seeds 794901-794999) holding `keys`, each offered to a fresh SeenJokers as an
    off-shop observe would hold it (refresh_held from the jokers view)."""
    import json
    from jackdaw.core import Game
    from jackdaw.engine.actions import SelectBlind
    g = Game.new(seed=seed)
    if not before_blind:
        g.step(SelectBlind())
    sids = [g.debug_add(k) for k in keys]
    return g, sids, json


def test_seen_ramen_keeps_42404f6_value_when_a_discard_eats_it():
    """Sol r1 objection (stage3_sol.md point 1): a seen Ramen at x_mult 1.025 (extra 0.01) eaten by a 3-card discard.
    42404f6 (`engine/jokers.py:2571-2583`, Lua card.lua:2757-2787) runs the discard handler per card, testing before
    it decrements: 1.015, 1.005, then removal at 1.005. The port's pre-step view holds 1.025."""
    from jackdaw.core import Game
    from jackdaw.engine.actions import Discard
    from jackdaw.env.action_space import ActionType
    g, (sid,), json = _seen_game(["j_ramen"], before_blind=False)
    d = g.to_dict()
    j = next(j for j in d["areas"]["jokers"] if j["sort_id"] == sid)
    j["ability"]["x_mult"] = 1.025
    g = Game.from_dict(d)
    seen = rs3.SeenJokers()
    seen.offer(rs3.card(j))
    seen.refresh_held(json.loads(g._g.view("jokers")))
    g.step(Discard(card_indices=(0, 1, 2)))
    now = json.loads(g._g.view("jokers"))
    assert all(x["sort_id"] != sid for x in now), "Ramen not eaten: the probe does not reach the case"
    seen.refresh_held(now, step=(int(ActionType.Discard), 3), game=g)
    c = seen.get(sid)
    assert c.ability["x_mult"] == 1.025 - 0.01 - 0.01 and abs(c.ability["x_mult"] - 1.005) < 1e-12
    assert c.added_to_deck is False


@pytest.mark.parametrize("keys,seed,victim", [
    (["j_ceremonial", "j_madness"], "794901", "j_madness"),          # Dagger slices Madness
    (["j_madness", "j_ceremonial", "j_joker"], "794903", "j_ceremonial"),   # Madness's roll picks Dagger
])
def test_seen_dagger_and_madness_keep_their_blind_select_mutation(keys, seed, victim):
    """42404f6 runs every `setting_blind` handler before it applies the destructions (`game.py:2303-2360`; it never sets
    `getting_sliced`): Ceremonial Dagger (`jokers.py:1930-1955`) adds twice its right neighbour's sell cost to its mult
    and Madness (`jokers.py:1857-1866`) adds `extra` to its x_mult on a non-boss blind, both before either is
    destroyed. On 0.2.3 (as Lua) the sliced joker runs no handler, so the pre-step view lacks the change. Small Blind:
    the destroyed seen joker is held at 42404f6's removal value."""
    from jackdaw.engine.actions import SelectBlind
    from jackdaw.env.action_space import ActionType
    g, sids, json = _seen_game(keys, before_blind=True, seed=seed)
    pre = json.loads(g._g.view("jokers"))
    seen = rs3.SeenJokers()
    for x in pre:
        seen.offer(rs3.card(x))
    seen.refresh_held(pre)
    g.step(SelectBlind())
    now = json.loads(g._g.view("jokers"))
    sid = next(s for s, k in zip(sids, keys) if k == victim)
    assert all(x["sort_id"] != sid for x in now), f"{victim} not destroyed: the probe does not reach the case"
    seen.refresh_held(now, step=(int(ActionType.SelectBlind), 0), game=g)
    i = next(i for i, x in enumerate(pre) if x["sort_id"] == sid)
    ab = pre[i]["ability"]
    want = (("x_mult", ab["x_mult"] + ab["extra"]) if victim == "j_madness"
            else ("mult", ab["mult"] + 2 * pre[i + 1]["costs"]["sell_cost"]))
    c = seen.get(sid)
    assert c.ability[want[0]] == want[1] and c.ability[want[0]] != ab[want[0]]
    assert c.added_to_deck is False


def _hook_game(blind: str, disabled: bool, x_mult: float = 1.015, seed: str = "794904"):
    """Native 0.2.3 (probe seed 794904, Sol r2): the Small Blind set to `blind`, selected, a Ramen at `x_mult` held,
    optionally the blind disabled. Returns (game, Ramen's sort_id)."""
    from jackdaw.core import Game
    from jackdaw.engine.actions import SelectBlind
    g = Game.new(seed=seed)
    d = g.to_dict()
    d["round_resets"]["blind_choices"]["Small"] = blind
    g = Game.from_dict(d)
    g.step(SelectBlind())
    sid = g.debug_add("j_ramen")
    d = g.to_dict()
    next(j for j in d["areas"]["jokers"] if j["sort_id"] == sid)["ability"]["x_mult"] = x_mult
    if disabled:
        d["blind"]["disabled"] = True
    return Game.from_dict(d), sid


def _play_one_through_controller(g, sid):
    """Sol r2's controller path: offer the Ramen, a decision refresh, `note_step` on PlayHand((0,)), the step, then the
    next off-shop `observe` (native: the jokers view). Returns (seen card, the joker dicts after the step)."""
    import json
    from jackdaw.env.action_space import ActionType, FactoredAction, factored_to_engine_action
    ctrl = rss.ShopController("C")
    ctrl.start(794904)
    j = next(j for j in g.to_dict()["areas"]["jokers"] if j["sort_id"] == sid)
    ctrl.seen.offer(rs3.card(j))
    ctrl.seen.refresh(rs3.ShopSnapshot(g.to_dict()))
    fa = FactoredAction(action_type=ActionType.PlayHand, card_target=(0,), entity_target=None)
    ctrl.note_step(fa, g)
    want = 2 if g.blind.key == "bl_hook" and not g.blind.disabled else 0      # min(2, cards left after the play)
    assert ctrl._step == (int(ActionType.PlayHand), want)
    g.step(factored_to_engine_action(fa, g))
    ctrl.observe(None, "selecting_hand", game=g)
    return ctrl.seen.get(sid), json.loads(g._g.view("jokers"))


def test_seen_ramen_eaten_by_the_hook_keeps_42404f6_value():
    """Sol r2 objection (stage3_sol_r2.md): The Hook's forced discard on a PlayHand runs Ramen's discard handler per
    hooked card (42404f6 game.py:3306-3340 -> `_fire_discard_effects(hook=True)` 3232-3295; Lua blind.lua:482). Ramen
    at 1.015, two hooked cards: 1.005, then removal at 1.005. Controller path (`note_step` -> `observe`)."""
    g, sid = _hook_game("bl_hook", disabled=False)
    c, now = _play_one_through_controller(g, sid)
    assert all(x["sort_id"] != sid for x in now), "Ramen not eaten: the probe does not reach the case"
    assert c.ability["x_mult"] == 1.015 - 0.01 and abs(c.ability["x_mult"] - 1.005) < 1e-12
    assert c.added_to_deck is False


@pytest.mark.parametrize("blind,disabled", [("bl_small", False), ("bl_hook", True)])
def test_seen_ramen_unchanged_by_a_play_without_an_active_hook(blind, disabled):
    """Control for the Hook rule: no Hook, or The Hook disabled (Chicot / Luchador). An ordinary play runs no discard
    handler: Ramen stays held at 1.015 and the seen card is the post-step view's."""
    g, sid = _hook_game(blind, disabled=disabled)
    c, now = _play_one_through_controller(g, sid)
    held = next(x for x in now if x["sort_id"] == sid)
    assert held["ability"]["x_mult"] == 1.015 and c.ability["x_mult"] == 1.015 and c.added_to_deck is True


def test_seen_ramen_eaten_by_the_hook_on_a_round_ending_play_snapshot_route():
    """Sol r2's case on the other observe route: the Hook play also wins the blind (chips 1), so the next step is
    round_eval and the controller refreshes from that decision's snapshot (`refresh(snap, step)`). The hooked cards
    are back in the deck by then; the count still comes from the engine clone (`hook_discards`)."""
    from jackdaw.core import Game
    from jackdaw.env.action_space import ActionType, FactoredAction, factored_to_engine_action
    g, sid = _hook_game("bl_hook", disabled=False)
    d = g.to_dict()
    d["blind"]["chips"] = 1
    g = Game.from_dict(d)
    ctrl = rss.ShopController("C")
    ctrl.start(794904)
    ctrl.seen.offer(rs3.card(next(j for j in d["areas"]["jokers"] if j["sort_id"] == sid)))
    ctrl.seen.refresh(rs3.ShopSnapshot(g.to_dict()))
    fa = FactoredAction(action_type=ActionType.PlayHand, card_target=(0,), entity_target=None)
    ctrl.note_step(fa, g)
    assert ctrl._step == (int(ActionType.PlayHand), 2)
    g.step(factored_to_engine_action(fa, g))
    snap = rs3.ShopSnapshot(g.to_dict())
    assert snap.d["phase"] == "round_eval", "the play did not end the round: the probe does not reach the route"
    assert all(x["sort_id"] != sid for x in snap.d["areas"]["jokers"]), "Ramen not eaten"
    ctrl.observe(snap, "round_eval")
    c = ctrl.seen.get(sid)
    assert c.ability["x_mult"] == 1.015 - 0.01 and c.added_to_deck is False
