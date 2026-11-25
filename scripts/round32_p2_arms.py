"""Round 32 Phase 2 arms: one paired draw at one anchor (plan 6.2; A4 items 1, 3, 9; A5; A6 items 1, 5-9, 12-14,
16, 19, 22). Build stage 2a deliverable 1.

    play_pair(public, descriptor, bank, draw) -> PAIR (JSON-able)

`public` is the anchor's expanded public record, `descriptor` the A4 item 9 descriptor with "cells" (the requested
target cells, used only to label results). Both arms start from one `round32_p2_map.rebuild` of the draw
`round32-p2-<bank>:<draw>` (deck order, per-round targets and run seed shared). R's surrogate deal is the first eight
bytes, big-endian, of SHA-256 of `round32-rr78-v1:<bank>:<draw>`, with the descriptor's visit.

Data shapes:
    PAIR = {"token", "status": "ok" | "unsupported", "reason", "cash_diff": treatment - control exit cash | None,
            "control": ARM, "treatment": ARM}
    ARM  = {"start_hash", "trace": [STEP], "results": {cell: {"outcome": "cleared" | "not_cleared" | "unsupported",
            "reason", "save"}}, "exit_cash", "flags": {"refused_recorded", "refused_rr78", "refused_first_action",
            "face_down", "bones_save"}, "hand_decisions", "adapter_rr78"}
STEP is `round32_p2_policy`'s. `adapter_rr78` says the arm evaluated an adapter-run RR78 decision (plan 6.2's
gate-failed branch reads it).

Routes (plan 6.2). The control takes the recorded first decision: at an exit proposal in RR78's scope or a kind (b)
point the recorded RR78 decision under the hard guards (`round32_rr_bare.fire`), a refusal "control refusal: <guard>";
another kind (a) action on engine legality, a refusal "control refusal: first action", then a baseline-opened pack is
closed with SkipPack, then S32 on the shelf the arm faces, then the exit sequence (RR78 from count 0, AO v1,
NextRound); kind (c) is AO v1 and NextRound. The treatment of a roster rule executes the candidate's section 4.3
sequence (`_candidate`), then the same route, except that a refused recorded RR78 decision runs the adapter from the
same count (A6 item 6) and another recorded action also needs its debit to be at most the displayed cash (A6 item 19),
a refusal skipping it (A4 item 1; a recorded card no longer present is no longer legal, coordinator ruling). K12's
treatment enters the exit sequence directly. The null rule (rule and candidate None) is the control's route (A6
item 16). P32 (`round32_p2_policy.play_horizon`) then plays the horizon.

An arm ends at its first unsupported condition (`round32_p2_policy.Stop`), and the pair is unsupported, with every cell
of both arms unsupported, when either arm stopped (A6 item 7). The control plays first; once it stops, the treatment
does not act (Sol r1 A1): a rule's treatment is reported unplayed (no trace), the null rule's carries the control's
identical record. A recorded first decision whose price or free-reroll fact is unknown stops the arm ("unknown
price"). A descriptor whose rule, candidate and point kind are not one route raises ValueError (`route_failure`). A map
refusal (`Unsupported`, `Unscorable`) is returned the same way with the map's message (A6 item 12).

`isolation_state(public, descriptor)` is the process RNG states (`random`, numpy's global generator) and the canonical
bytes of the inputs; `play_pair` raises AssertionError when it changes around a continuation (plan 6.5, section 10).
"""
from __future__ import annotations

import copy
import hashlib
import random
import types

import jackdaw.engine.actions as A
import numpy as np
import round32_capture as rc
import round32_p2_map as pm
import round32_p2_policy as p32
import round32_rr_bare as rb
import round32_rules as rules
from round32_p2_policy import Arm, Stop, need, step

ROSTER = ("K1", "K2", "K4", "K5", "K7", "K9", "K11", "K12")
PACK_RULES = {"K2": "Celestial", "K5": "Arcana", "K7": "Standard", "K9": "Spectral"}
PLANET_HAND = {v: k for k, v in rules.PLANET.items()}
FLAG_KEYS = ("refused_recorded", "refused_rr78", "refused_first_action", "face_down", "bones_save")


def draw_seed(bank: str, draw: int) -> str:
    return f"round32-p2-{bank}:{int(draw)}"


def surrogate(bank: str, draw: int) -> int:
    return int.from_bytes(hashlib.sha256(f"round32-rr78-v1:{bank}:{int(draw)}".encode()).digest()[:8], "big")


def isolation_state(public: dict, descriptor: dict):
    n = np.random.get_state()
    return (random.getstate(), (n[0], n[1].tobytes(), *n[2:]), rc.canon(public).encode(), rc.canon(descriptor).encode())


# ------------------------------------------------------------------------------------------------ U_T and pack picks
def _known_info(info) -> bool:
    """The engine's target-info result (min, max, needs) is fully known: two integers and a boolean."""
    if not isinstance(info, (tuple, list)) or len(info) != 3:
        return False
    lo, hi, needs = info
    return all(isinstance(x, int) and not isinstance(x, bool) for x in (lo, hi)) and isinstance(needs, bool)


def _resolve_among(tuples, key: str, row: dict, area: str, e: int, ctx: dict) -> rules.Tuple_:
    """`round32_rules.resolve`'s own ranking code run over `tuples` in place of the captured-fact tuple list: the
    frozen function is called with a globals map whose `legal_tuples` returns `tuples`. The frozen module is not
    changed (Sol r2 A3: the engine check is applied to the eligible tuples before U_T's ranking)."""
    scope = dict(rules.resolve.__globals__, legal_tuples=lambda *_: list(tuples))
    ranked = types.FunctionType(rules.resolve.__code__, scope, rules.resolve.__name__, rules.resolve.__defaults__,
                                rules.resolve.__closure__)
    return ranked(key, row, area, e, ctx)


def _use(area: str, e: int, t) -> object:
    """The engine action that uses the consumable at `area`[e] on hand positions `t`."""
    if area == "pack_cards":
        return A.PickPackCard(card_index=e, target_indices=tuple(t))
    return A.UseConsumable(card_index=e, target_indices=tuple(t))


def _ut(game, area: str, e: int) -> rules.Tuple_:
    """U_T (plan 4.2 with A1) through `round32_rules.resolve` on facts read from the bare game: the engine's target
    counts, the visible hand positions (a face-down card is never a target), the forced card. A target-info result
    that is not fully known is "unknown" (A6 item 22). U_T ranks only the visible tuples whose use the engine's action
    check accepts (Sol r2 A3: legality before the frozen ranking): "unavailable" when none is a preferred tuple."""
    d = game.to_dict()
    info = game._g.consumable_target_info(area, e)                  # noqa: SLF001
    if not _known_info(info):
        return rules.Tuple_("unknown")
    lo, hi, needs = info
    hand = d["areas"]["hand"]
    row = {"targeting": {area: [{"i": e, "key": d["areas"][area][e]["center"], "min": lo, "max": hi,
                                 "needs": needs}],
                         "card_mask": "".join("0" if c.get("facing") == "back" else "1" for c in hand),
                         "forced_card": next((i for i, c in enumerate(hand)
                                              if (c.get("ability") or {}).get("forced_selection")), None)},
           "pack": {"dealt_hand": [rc.card_brief(c) for c in hand]}}
    tuples = rules.legal_tuples(row, area, e)
    if tuples is None:
        return rules.Tuple_("unknown")
    if tuples == [()]:                                 # an untargeted card: its one use, if the engine accepts it
        return rules.Tuple_("untargeted" if game.check(_use(area, e, ())) is None else "unavailable")
    legal = [t for t in tuples if game.check(_use(area, e, t)) is None]
    return _resolve_among(legal, d["areas"][area][e]["center"], row, area, e, rules.context(_state(d)))


def _state(d: dict) -> dict:
    return {"areas/deck": d["areas"]["deck"], "areas/hand": d["areas"]["hand"], "areas/discard": d["areas"]["discard"],
            "hands": d["hands"]}


def u_t(game, area: str, index: int):
    """U_T's tuple of hand positions for the consumable at `area`[index]; () for an untargeted card; None when no
    legal preferred tuple exists (or the targeting facts are unknown)."""
    u = _ut(game, area, index)
    return tuple(u.cards) if u.status == "tuple" else (() if u.status == "untargeted" else None)


def pack_pick(rule: str, game):
    """The next PickPackCard or SkipPack of `rule`'s frozen pack selector on the open pack's current public state (plan
    4.3; ties plan 4.2 and A6 item 14; T* and K7's fit recomputed at each pick, A6 items 13 and 22). An unknown U_T
    fact ahead of the chosen card, or with no chosen card, is unsupported (A6 item 22)."""
    d = game.to_dict()
    cont, st = d["areas"]["pack_cards"], _state(d)

    def legal(e, t=()):
        a = A.PickPackCard(card_index=e, target_indices=tuple(t))
        return a if game.check(a) is None else None

    if rule == "K2":
        tstar = rules.t_star({"hands": d["hands"]})
        hand = lambda c: PLANET_HAND[c["center"]]                     # noqa: E731
        order = sorted(((e, c) for e, c in enumerate(cont) if c["center"] in PLANET_HAND),
                       key=lambda ec: (hand(ec[1]) != tstar, -int(d["hands"][hand(ec[1])]["level"]),
                                       rules.HAND_ORDER.index(hand(ec[1])), ec[0]))
        return next((a for e, _ in order if (a := legal(e))), A.SkipPack())
    if rule == "K7":
        ctx = rules.context(st)
        for e, c in enumerate(cont):
            b = rc.card_brief(c)
            special = b["key"] not in (None, "", "c_base") or b.get("seal") or b.get("edition")
            if special and b.get("rank") is not None and rules.fits_brief(b, st, ctx) and (a := legal(e)):
                return a
        return A.SkipPack()
    if rule == "K5":
        order, ok = [e for e, c in enumerate(cont) if c["center"] in rules.L_T], ("tuple",)
    elif rule == "K9":
        order, ok = [e for k in rules.L_S for e, c in enumerate(cont) if c["center"] == k], ("tuple", "untargeted")
    else:
        raise ValueError(f"{rule} has no pack selector")
    unknown = False
    for e in order:
        u = _ut(game, "pack_cards", e)
        unknown = unknown or u.status == "unknown"
        if u.status in ok and (a := legal(e, u.cards)):
            if unknown:
                raise Stop("unknown targeting")
            return a
    if unknown:
        raise Stop("unknown targeting")
    return A.SkipPack()


# ------------------------------------------------------------------------------------------------ the qualifying visit
class _Draw:
    """The fixed inputs of one draw: the rebound descriptor, bank, draw, surrogate deal."""

    def __init__(self, built: pm.Rebuilt, bank: str, draw: int):
        self.desc, self.bank, self.draw = built.descriptor, bank, int(draw)
        self.seed, self.deal = draw_seed(bank, draw), surrogate(bank, draw)


def _rr78(arm: Arm, dr: _Draw, rerolls: int, recorded: dict | None, rule_arm: bool) -> None:
    """One RR78 firing on the arm's game: the recorded decision under the hard guards, else the adapter (plan 6.2)."""
    f = rb.fire(arm.game, dr.deal, dr.desc["visit"], rerolls, recorded)
    if recorded is not None and f.refusal is not None and f.refusal != rb.PRIVATE_HISTORY:
        if not rule_arm:
            raise Stop(f"control refusal: {f.refusal}")
        arm.refused_rr78 = True
        recorded = None
        f = rb.fire(arm.game, dr.deal, dr.desc["visit"], rerolls, None)
    arm.adapter_rr78 = arm.adapter_rr78 or recorded is None or (recorded["next"] == "reroll" and bool(f.actions))
    for x, h in zip(f.actions, f.hashes):
        arm.trace.append({"action": type(x["action"]).__name__, "fields": p32._fields(x["action"]), "hash": h})
    if f.refusal == rb.PRIVATE_HISTORY:
        raise Stop(rb.PRIVATE_HISTORY)


def _in_scope(d: dict) -> bool:
    o, _ = rc.next_blind_of(d)
    return o is not None and 4 <= (o - 1) // 3 + 1 <= 8


def _exit(arm: Arm, dr: _Draw, rerolls: int, recorded: dict | None, rule_arm: bool, rr78: bool = True) -> None:
    """The exit sequence: RR78 if the next blind is in Antes 4-8, AO v1, NextRound (exit cash read before it)."""
    if rr78 and _in_scope(arm.game.to_dict()):
        _rr78(arm, dr, rerolls, recorded, rule_arm)
    p32.ao_v1(arm)
    arm.exit_cash = int(arm.game.to_dict()["game"]["dollars"])
    step(arm, need(arm.game, A.NextRound()))


def _refuse(why: str):
    raise Stop(f"candidate refusal: {why}")


def _candidate(arm: Arm, desc: dict) -> None:
    """The rule's section 4.3 action and its immediate pick or use sequence on the candidate's rebound entity."""
    rule, cand, g = desc["rule"], desc["candidate"], arm.game
    try:
        a = pm.engine_action(cand, g.to_dict()["areas"], "candidate")
    except pm.Malformed as e:
        _refuse(str(e))
    if g.check(a) is not None:
        _refuse(type(a).__name__)
    if rule == "K1":                                   # A6 item 5: BuyAndUse when the engine accepts it
        both = A.BuyAndUse(shop_index=a.shop_index, target_indices=())
        if g.check(both) is None:
            step(arm, both)
            return
        step(arm, a)
        i = next((i for i, c in enumerate(g.to_dict()["areas"]["consumables"])
                  if int(c["sort_id"]) == cand["entity_sid"]), None)
        use = A.UseConsumable(card_index=i, target_indices=()) if i is not None else None
        if use is None or g.check(use) is not None:
            _refuse("UseConsumable")
        step(arm, use)
    elif rule == "K4":
        step(arm, a)
        arm.k4_sid = cand["entity_sid"]
    elif rule == "K11":
        step(arm, a)
    elif rule in PACK_RULES:
        step(arm, a)
        while g.to_dict()["phase"] == "pack_opening":
            step(arm, pack_pick(rule, g))
    else:
        raise ValueError(f"{rule} is not a roster rule with a candidate sequence")


def _debit(g, a) -> int | None:
    """A6 item 19: the cash `a` takes in the current state: the rebound offer's price, the current reroll cost with a
    free reroll as no debit, 0 for an action with no debit; None when a fact it needs is unknown."""
    d = g.to_dict()
    try:
        if isinstance(a, (A.BuyCard, A.BuyAndUse)):
            return int(d["areas"]["shop_jokers"][a.shop_index]["costs"]["cost"])
        if isinstance(a, A.OpenBooster):
            return int(d["areas"]["shop_booster"][a.card_index]["costs"]["cost"])
        if isinstance(a, A.RedeemVoucher):
            return int(d["areas"]["shop_vouchers"][a.card_index]["costs"]["cost"])
        if isinstance(a, A.Reroll):
            cr = d["current_round"]
            return 0 if int(cr["free_rerolls"]) > 0 else int(cr["reroll_cost"])
    except (KeyError, IndexError, TypeError, ValueError):
        return None
    return 0


def _qualifying(arm: Arm, dr: _Draw, rule_arm: bool) -> None:
    desc = dr.desc
    kind, fa, r = desc["kind"], desc["first_action"], desc["rr78"]
    recorded = None if r is None else {k: r[k] for k in rb.DECISION_KEYS}
    rerolls = 0 if r is None else r["rerolls"]
    if rule_arm and desc["rule"] == "K12":            # plan 6.2: the exit proposal enters the exit sequence, no S32
        _exit(arm, dr, 0, None, rule_arm)
        return
    if rule_arm and desc["candidate"] is not None:
        _candidate(arm, desc)
    if kind == "c":                                    # RR78 has finished: AO v1, NextRound
        _exit(arm, dr, 0, None, rule_arm, rr78=False)
        return
    if fa["type"] == "NextRound":
        _exit(arm, dr, rerolls, recorded, rule_arm)
        return
    try:
        a = pm.engine_action(fa, arm.game.to_dict()["areas"], "first_action")
        legal = arm.game.check(a) is None
    except pm.Malformed:                               # its card is gone: no longer legal (coordinator ruling)
        a, legal = None, False
    if legal and rule_arm:                             # A6 item 19: a free action on legality alone
        debit = _debit(arm.game, a)
        try:
            cash = int(arm.game.to_dict()["game"]["dollars"])
        except (KeyError, TypeError, ValueError):
            cash = None
        if debit is None or (debit > 0 and cash is None):
            raise Stop("unknown price")                # an unknown required fact: the pair is missing
        legal = debit == 0 or debit <= cash
    if legal:
        step(arm, a)
    elif not rule_arm:
        raise Stop("control refusal: first action")
    else:
        arm.refused_first = True                       # A4 item 1: skip it and continue the route
    if arm.game.to_dict()["phase"] == "pack_opening":  # a baseline-opened pack is closed
        step(arm, need(arm.game, A.SkipPack()))
    p32.run_s32(arm)
    _exit(arm, dr, 0, None, rule_arm)


def _k4_try(arm: Arm):
    """K4's one try at the first hand decision of the next blind, before P32 acts, on visible targets (A6 items 9,
    22): UseConsumable on U_T's tuple, or None to keep the Tarot unused."""
    d = arm.game.to_dict()
    i = next((i for i, c in enumerate(d["areas"]["consumables"]) if int(c["sort_id"]) == arm.k4_sid), None)
    if i is None:
        return None
    u = _ut(arm.game, "consumables", i)
    if u.status == "unknown":
        raise Stop("unknown targeting")
    if u.status not in ("tuple", "untargeted"):
        return None                                    # no legal preferred use: keep the Tarot (Sol r1, r2 A3)
    use = A.UseConsumable(card_index=i, target_indices=tuple(u.cards))
    return use if arm.game.check(use) is None else None


def _play(arm: Arm, dr: _Draw, public: dict, rule_arm: bool) -> None:
    try:
        _qualifying(arm, dr, rule_arm)
        p32.play_horizon(arm, public, dr.seed, _k4_try if arm.k4_sid is not None else None)
    except Stop as s:
        arm.stop = str(s.args[0])


# ------------------------------------------------------------------------------------------------ the pair
def _arm_out(arm: Arm | None, start: str | None, cells: list, hz: list, reason: str | None) -> dict:
    def result(cell):
        if reason is not None:
            return {"outcome": "unsupported", "reason": reason, "save": False}
        if cell not in hz:
            return {"outcome": "unsupported", "reason": "outside horizon", "save": False}
        return {"outcome": "cleared" if cell in arm.cleared else "not_cleared", "reason": None,
                "save": cell in arm.saves}
    arm = arm or Arm(game=None)
    flags = {"refused_recorded": arm.refused_rr78 or arm.refused_first, "refused_rr78": arm.refused_rr78,
             "refused_first_action": arm.refused_first, "face_down": arm.face_down, "bones_save": bool(arm.saves)}
    return {"start_hash": start, "trace": arm.trace, "results": {c: result(c) for c in cells},
            "exit_cash": arm.exit_cash, "flags": flags, "hand_decisions": arm.hand_decisions,
            "adapter_rr78": arm.adapter_rr78}


CANDIDATE_TYPE = {"K1": "BuyCard", "K4": "BuyCard", "K2": "OpenBooster", "K5": "OpenBooster", "K7": "OpenBooster",
                  "K9": "OpenBooster", "K11": "RedeemVoucher", "K12": "NextRound"}      # plan 4.3's action per rule


def public_in_scope(public: dict) -> bool:
    """RR78's scope on an expanded public record: the next blind is in Antes 4-8."""
    o, _ = rc.next_blind_of({"round_resets": {"ante": public.get("round_resets/ante"),
                                              "blind_states": public.get("round_resets/blind_states")}})
    return o is not None and 4 <= (o - 1) // 3 + 1 <= 8


def _count(r) -> int | None:
    x = r.get("rerolls") if isinstance(r, dict) else None
    return x if isinstance(x, int) and not isinstance(x, bool) else None


def _rr_route_failure(desc: dict, public: dict | None) -> str | None:
    """Why the point kind, first action and RR78 facts are not one plan 6.2 route (Sol r2 A5, coordinator ruling 5),
    or None. Kind (b): NextRound first, the joined decision at its captured count >= 1, inside RR78's scope (Sol r3
    A5: outside it `_exit` would skip the joined decision; scope is read from `public`, and without it this scope check
    is skipped). Kind (c): NextRound first (AO v1 and NextRound), no RR78 facts. Kind (a) exit (NextRound first): in
    RR78's scope the joined decision at count 0; out of scope no RR78 facts (scope is read from `public`; without it
    either is admitted here). Kind (a) non-exit: no RR78 facts."""
    kind, r = desc.get("kind"), desc.get("rr78")
    exit_ = (desc.get("first_action") or {}).get("type") == "NextRound"
    if kind == "b":
        if not exit_:
            return "kind (b) whose first action is not NextRound"
        if public is not None and not public_in_scope(public):      # Sol r3 A5: no joined decision outside Antes 4-8
            return "kind (b) outside RR78's scope (Antes 4-8)"
        return None if (_count(r) or 0) >= 1 else "kind (b) without its recorded decision at a count >= 1"
    if kind == "c":
        if not exit_:
            return "kind (c) whose first action is not NextRound"
        return None if r is None else "kind (c) with RR78 facts"
    if kind != "a":
        return f"point kind {kind!r}"
    if not exit_:
        return None if r is None else "kind (a) non-exit with RR78 facts"
    if public is None:
        return None if r is None or _count(r) == 0 else "kind (a) exit whose recorded decision is not at count 0"
    if public_in_scope(public):
        return None if _count(r) == 0 else "in-scope kind (a) exit without its recorded decision at count 0"
    return None if r is None else "out-of-scope kind (a) exit with RR78 facts"


def route_failure(desc: dict, public: dict | None = None) -> str | None:
    """Why a descriptor's rule, candidate and point kind cannot be one route (plan 4.3, 6.2; A4 item 9; A6 item 16;
    Sol r1 A5, Sol r2 A5), or None. The null rule has rule and candidate None. A roster rule names its plan 4.3 action,
    with its public entity (none for K12's NextRound) and no targets. K12 acts only on the network's own Reroll or
    BuyCard at kind (a) (`round32_rules.evaluate`). Every descriptor's kind, first action and RR78 facts must be one
    route (`_rr_route_failure`, given the anchor's `public` for RR78's scope)."""
    rule, cand = desc.get("rule"), desc.get("candidate")
    if rule is None or cand is None:
        if not (rule is None and cand is None):
            return f"rule {rule!r} with candidate {cand!r}"
        return _rr_route_failure(desc, public)
    if rule not in ROSTER:
        return f"rule {rule!r} is not on the Phase 2 roster"
    if not isinstance(cand, dict) or cand.get("type") != CANDIDATE_TYPE[rule]:
        return f"{rule}'s candidate is not {CANDIDATE_TYPE[rule]}"
    e = cand.get("entity_sid")
    if (e is None) != (rule == "K12") or (e is not None and (not isinstance(e, int) or isinstance(e, bool))):
        return f"{rule}'s candidate entity {e!r}"
    if cand.get("target_sids"):
        return f"{rule}'s candidate carries targets"
    if rule == "K12" and (desc.get("kind") != "a" or (desc.get("first_action") or {}).get("type")
                          not in ("Reroll", "BuyCard")):
        return "K12 outside the network's own Reroll or BuyCard at kind (a)"
    return _rr_route_failure(desc, public)


def play_pair(public: dict, descriptor: dict, bank: str, draw: int) -> dict:
    """One paired draw (module docstring)."""
    if bank not in ("A", "B") or not isinstance(draw, int) or isinstance(draw, bool) or draw < 0:
        raise ValueError(f"bank {bank!r} draw {draw!r}: bank A or B and a draw index >= 0")
    if why := route_failure(descriptor, public):
        raise ValueError(f"inconsistent rule, candidate and point kind: {why}")
    token, cells = descriptor["token"], list(descriptor.get("cells") or [])
    try:
        built = pm.rebuild(copy.deepcopy(public), copy.deepcopy(descriptor), draw_seed(bank, draw))
    except (pm.Unsupported, pm.Unscorable) as e:
        why = str(e.args[0]) if e.args else ""
        out = _arm_out(None, None, cells, [], why)
        return {"token": token, "status": "unsupported", "reason": why, "cash_diff": None, "control": out,
                "treatment": copy.deepcopy(out)}
    hz = p32.horizon(public)
    dr, start = _Draw(built, bank, draw), built.game.state_hash()
    arms = {}
    for name in ("control", "treatment"):
        if name == "treatment" and arms["control"].stop is not None:
            # A6 item 7 (Sol r1 A1): no arm acts after an unsupported condition. The null rule's treatment is the
            # control's route, so it carries the control's record (Q1); a rule's treatment never starts.
            arms[name] = arms["control"] if descriptor["rule"] is None else Arm(game=None)
            break
        before = isolation_state(public, descriptor)
        arm = Arm(game=built.game.clone())
        _play(arm, dr, public, name == "treatment" and descriptor["rule"] is not None)
        if isolation_state(public, descriptor) != before:
            raise AssertionError(f"isolation_state changed around the {name} continuation")
        arms[name] = arm
    reason = next((a.stop for a in arms.values() if a.stop is not None), None)
    return {"token": token, "status": "ok" if reason is None else "unsupported", "reason": reason,
            "cash_diff": None if reason is not None else arms["treatment"].exit_cash - arms["control"].exit_cash,
            **{name: copy.deepcopy(_arm_out(a, start, cells, hz, reason)) for name, a in arms.items()}}
