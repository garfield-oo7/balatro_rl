"""Stage 3 step 2.4 fixtures for steps 1 and 3, 42404f6 side (py-42404f6, frozen checkout, one core).

Both start from a natural state: greedy + shop C (`ScriptedHandModel("greedy")`, `ShopController("C")`, `make_env()`,
the 2.1 driver) played from reset to the entry of shop visit N, with the exporter's tracker on every engine step.

passives SEED VISIT OUT.jsonl.gz
    Stage 0 (iii)'s case list (`stage0/iii/passives_py.py`) rebuilt on that shop state: every joker key x none / foil /
    holo / polychrome / negative, add and remove; every key debuffed (add); a decayed Turtle Bean (add, remove); a
    second Oops with one held, one of two Oops sold; an Eternal Juggler sold; a crowded board (Juggler foil, Oops,
    Stuntman, Turtle Bean at h_size 3, Troubadour held) with every key added and each held joker removed; six
    candidates flagged added_to_deck. Line 1: {"base": converted snapshot, "seed", "visit", "jokers": held keys}; then one
    line per case: {id, kind, key, edition, note, diff (the case state's converted snapshot minus the base, per top-level
    section and per area), cand (exported card, add cases) or held_index (remove cases), flag_added, py: [hand_size,
    probabilities normal]} where py is `scripted_shop._passives` on the case state.

identity SEED VISIT OUT.jsonl.gz
    The `_seen` refresh case (stage3.md decision 3): Egg (its sell value grows at every round end) and Ice Cream (its
    chips fall with every hand) are put into the shop of visit N with $20 added, bought, the blind is played by the
    greedy rule (the best structural combo by `pure_score.Scorer` on `scoring_view`, as ScriptedPlayer("greedy")), the
    round is cashed out, and in the next shop both are sold. Records: the converted start state with the 42404f6
    sort_ids (`sids`), the action tape (each action with the 42404f6 sort_ids of the cards it names), the two jokers as
    exported when first offered, as held just before the sale, and as the live objects are after the sale; then the
    Buffoon-pack estimate 42404f6 computes with them in `_seen` (`ShopController._pack_estimate` on a fresh
    `Valuation` of that state), with the seen list exported.
Seeds: 794001-794999 (decision 9)."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORT = HERE.parents[4]
sys.path.insert(0, str(PORT / "tests" / "parity"))
import exporter as X  # noqa: E402
import canon  # noqa: E402
import convert as CV  # noqa: E402

import balatro_wrappers as bw  # noqa: E402
import pure_score  # noqa: E402
import scripted_shop as ss  # noqa: E402
from evaluate import make_env  # noqa: E402
from hand_features import structural_combos  # noqa: E402
from lookahead_shop_panel import ScriptedHandModel  # noqa: E402
from jackdaw.engine import actions as A  # noqa: E402
from jackdaw.engine import card as card_module  # noqa: E402
from jackdaw.engine.card_factory import create_joker  # noqa: E402
from jackdaw.engine.data.prototypes import JOKERS  # noqa: E402

TR = {"t": None}
SEEDS = (794001, 794999)


def jl(v):
    return json.loads(json.dumps(canon.to_json_compatible(v)))


def ex_card(c, raw=None):
    return jl(CV.export_card(c, raw))


def reach_shop(seed: int, visit: int):
    """Greedy + C from reset to the entry of shop visit `visit` (1-based). Returns (env, raw, ctrl)."""
    assert SEEDS[0] <= seed <= SEEDS[1] and not X.forbidden(seed)
    card_module.reset_sort_id_counter()
    X.hook_wrapper_step(bw.RunWrapper, lambda env: TR["t"])
    env = make_env()
    model = ScriptedHandModel("greedy")
    model.bind(env)
    model.start(seed)
    ctrl = ss.ShopController("C")
    obs, _ = env.reset(seed=seed)
    ctrl.start(seed)
    TR["t"] = X.Tracker()
    TR["t"].observe(env.raw_state)
    last = None
    while True:
        raw, phase = env.raw_state, env._phase()  # noqa: SLF001
        ctrl.observe(raw, phase)
        if phase == "shop" and last != "shop" and len(ctrl.visits) == visit:
            return env, raw, ctrl
        last = phase
        mask, table = env.action_masks(), env.action_table
        d = ctrl.act(raw, phase, mask, table)
        a = d[0] if d is not None else int(model.predict(obs, action_masks=mask)[0])
        if int(a) < len(table):
            ctrl.record_action(raw, phase, table[int(a)], d[1] if d else "")
        obs, _, term, trunc, _ = env.step(int(a))
        if term or trunc:
            raise SystemExit(f"seed {seed} ended before shop visit {visit}")


def diff(base: dict, snap: dict) -> dict:
    out = {}
    for k, v in snap.items():
        if k == "areas":
            areas = {a: x for a, x in v.items() if base["areas"].get(a) != x}
            if areas:
                out["areas"] = areas
        elif base.get(k) != v:
            out[k] = v
    return out


# --------------------------------------------------------------------------------------------- passives
def passives(seed: int, visit: int, path: str):
    env, base, ctrl = reach_shop(seed, visit)
    hist = TR["t"].hist
    base_snap = X.snap(base, hist)
    f = X.gz_writer(path)
    f.write(json.dumps({"base": base_snap, "seed": seed, "visit": visit, "sids": sorted(
        {c.sort_id for a, _ in CV.AREAS for c in base.get(a) or []}), "jokers": [j.center_key for j in base.get("jokers") or []]}) + "\n")
    n = {"i": 0}
    EDITIONS = [None, {"foil": True}, {"holo": True}, {"polychrome": True}, {"negative": True}]

    def emit(kind, raw, cand=None, held_index=None, **extra):
        with X.Guard(raw):
            snap = X.snap(raw, hist)
            if cand is not None:
                hs, pr = ss._passives(raw, cand, add=True)
                cd = ex_card(cand, raw)
            else:
                hs, pr = ss._passives(raw, raw["jokers"][held_index], add=False)
                cd = None
        f.write(json.dumps({"id": n["i"], "kind": kind, "diff": diff(base_snap, snap), "cand": cd, "held_index": held_index,
                            "py": [int(hs), jl(pr.get("normal"))], **jl(extra)}) + "\n")
        n["i"] += 1

    def holding(raw, card):
        """raw with `card` held, its passive applied the way the engine's buy does (add_to_deck on the copied state)."""
        r = copy.copy(raw)
        r["jokers"] = list(raw["jokers"]) + [card]
        for k in ("probabilities", "round_resets", "current_round"):
            r[k] = copy.deepcopy(raw[k])
        card.add_to_deck(r)
        return r

    for key in sorted(JOKERS):
        for ed in EDITIONS:
            emit("add", base, create_joker(key, ed), key=key, edition=ed)
            held = holding(base, create_joker(key, ed))
            emit("remove", held, held_index=len(held["jokers"]) - 1, key=key, edition=ed)
        c = create_joker(key)
        c.debuff = True
        emit("add_debuffed", base, c, key=key)
    tb = create_joker("j_turtle_bean")
    tb.ability["extra"]["h_size"] = 2
    emit("add", base, tb, key="j_turtle_bean", note="decayed h_size 2")
    held = holding(base, copy.deepcopy(tb))
    emit("remove", held, held_index=len(held["jokers"]) - 1, key="j_turtle_bean", note="decayed")
    oops_held = holding(base, create_joker("j_oops"))
    emit("add", oops_held, create_joker("j_oops"), key="j_oops", note="second Oops")
    two = holding(oops_held, create_joker("j_oops"))
    emit("remove", two, held_index=len(two["jokers"]) - 1, key="j_oops", note="sell one of two")
    e = create_joker("j_juggler", eternal=True)
    held = holding(base, e)
    emit("remove", held, held_index=len(held["jokers"]) - 1, key="j_juggler", note="eternal")
    crowd = base
    for k in ["j_juggler", "j_oops", "j_stuntman", "j_turtle_bean", "j_troubadour"]:
        c = create_joker(k, {"foil": True} if k == "j_juggler" else None)
        if k == "j_turtle_bean":
            c.ability["extra"]["h_size"] = 3
        crowd = holding(crowd, c)
    for key in sorted(JOKERS):
        emit("add_crowded", crowd, create_joker(key), key=key)
    for i in range(len(crowd["jokers"])):
        emit("remove_crowded", crowd, held_index=i, key=crowd["jokers"][i].center_key)
    for key in ["j_juggler", "j_oops", "j_troubadour", "j_stuntman", "j_merry_andy", "j_turtle_bean"]:
        emit("add_flagged", base, create_joker(key), key=key, flag_added=True)
    f.close()
    print("passives cases", n["i"], "seed", seed, "visit", visit, "held", [j.center_key for j in base.get("jokers") or []])


# --------------------------------------------------------------------------------------------- identity
def greedy_combo(gs):
    hand = gs.get("hand") or []
    view = pure_score.scoring_view(gs)
    sc = pure_score.Scorer(view, hand)
    return max(structural_combos(hand), key=lambda c: sc.total(c))


def identity(seed: int, visit: int, path: str):
    env, raw, ctrl = reach_shop(seed, visit)
    tr = TR["t"]
    gs = raw
    egg, ice = create_joker("j_egg"), create_joker("j_ice_cream")
    for c in (egg, ice):
        c.set_cost()
        gs["shop_cards"].append(c)
    gs["dollars"] += 20
    start = X.snap(gs, tr.hist)
    sids0 = sorted({c.sort_id for a, _ in CV.AREAS for c in gs.get(a) or []} |
                   {c.sort_id for c in gs.get("pending_deck_bottom") or []})
    offered = {"egg": ex_card(egg, gs), "ice": ex_card(ice, gs)}
    tape = []

    def do(action, names=()):
        nonlocal gs
        tape.append({"action": X.tape(action), "sids": list(names), "phase": X.phase(gs)})
        gs = tr.step(gs, action)
        tr.observe(gs)

    def idx(area, c):
        return next(i for i, x in enumerate(gs[area]) if x is c)

    do(A.BuyCard(idx("shop_cards", egg)), [egg.sort_id])
    do(A.BuyCard(idx("shop_cards", ice)), [ice.sort_id])
    do(A.NextRound())
    do(A.SelectBlind())
    while X.phase(gs) == "selecting_hand":
        combo = greedy_combo(gs)
        do(A.PlayHand(tuple(sorted(combo))), [gs["hand"][i].sort_id for i in sorted(combo)])
    assert X.phase(gs) == "round_eval", X.phase(gs)
    do(A.CashOut())
    assert X.phase(gs) == "shop", X.phase(gs)
    held = {"egg": ex_card(egg, gs), "ice": ex_card(ice, gs)}
    do(A.SellCard("jokers", idx("jokers", egg)), [egg.sort_id])
    do(A.SellCard("jokers", idx("jokers", ice)), [ice.sort_id])
    after = {"egg": ex_card(egg, gs), "ice": ex_card(ice, gs)}
    # the pack estimate with both in _seen (the live objects), as ShopController would value them
    ctrl._seen = [egg, ice] + [c for c in gs.get("shop_cards") or [] if (c.ability or {}).get("set") == "Joker"]
    ctrl._seen += [create_joker(k) for k in ("j_joker", "j_greedy_joker")][: max(0, ss.MIN_SEEN - len(ctrl._seen))]
    for c in ctrl._seen:
        if not c.sell_cost:
            c.set_cost()
    val = ss.Valuation(gs, seed=seed * 100 + len(ctrl.visits))
    jokers = list(gs.get("jokers") or [])
    est = ss.ShopController._pack_estimate(ctrl, val, "p_buffoon_normal_1", jokers, int(gs.get("joker_slots", 5)) - len(jokers))
    rec = {"seed": seed, "visit": visit, "start": start, "sids": sids0, "egg": egg.sort_id, "ice": ice.sort_id,
           "tape": tape, "offered": offered, "held_before_sale": held, "after_sale": after,
           "final": X.snap(gs, tr.hist), "final_sids": sorted({c.sort_id for a, _ in CV.AREAS for c in gs.get(a) or []}),
           "pack_estimate": {"seen": [[c.sort_id, ex_card(c, gs)] for c in ctrl._seen], "estimate": est,
                             "valuation_seed": seed * 100 + len(ctrl.visits)}}
    f = X.gz_writer(path)
    f.write(json.dumps(rec) + "\n")
    f.close()
    print("identity", seed, "tape", len(tape), "egg", offered["egg"]["costs"], "->", after["egg"]["costs"],
          "ice", offered["ice"]["ability"].get("extra"), "->", after["ice"]["ability"].get("extra"), "estimate", est)


if __name__ == "__main__":
    kind, seed, visit, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    {"passives": passives, "identity": identity}[kind](seed, visit, out)
