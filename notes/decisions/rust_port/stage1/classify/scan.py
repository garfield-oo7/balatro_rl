"""Stage 1 step 7 PROTOTYPE: replay 42404f6 P1-format tapes on RunWrapper(CompatGymEnv) (jackdaw 0.2.3, py-rust023) and
list every game-state difference at every walk state, path by path, with the class each path belongs to.

The replay machinery is tests/test_rs_p1_replay.py's (same env, same reset, same index actions, same state_diff and
KNOWN_TIMING from tests/test_rs_support.py). Two layers of classification on top:
  * KNOWN_TIMING (the builder's list): ignored, as in the test.
  * CLASSES below (this step's classification): each path outside KNOWN_TIMING that matches a class is tagged with it.
A tape's "first divergence" is the first walk state with any path outside KNOWN_TIMING (the test's definition). Its
"first unclassified" is the first state with a path outside KNOWN_TIMING and outside every convention/unread class;
the scan keeps comparing to the tape's end (index actions), so a transient difference shows as "reconverged" and a
real one as a growing list of later events.

Usage (1 core):  python -I scan.py OUT.json TAPE_DIR [glob]      e.g. TAPE_DIR=/tmp/jru/stage1_testdata/tapes
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys
from pathlib import Path

WT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(WT / "tests"))
os.environ.setdefault("JRU_TAPES", sys.argv[2] if len(sys.argv) > 2 else "/tmp/jru/stage1_testdata/tapes")
import test_rs_support as S  # noqa: E402
import balatro_wrappers as bw  # noqa: E402

# (name, kind, path regex). kind: conv = converter/timing convention (same game), unread = the values differ but no
# rule reads the field before it is rewritten or the state reconverges, rule = a named rule fix (the games differ),
# order = same cards in another order (attributed per event by attribute() below). The verdicts and their evidence
# are in report.md; a path matching nothing is "unclassified".
CLASSES = [
    ("K_A6_card_costs", "conv", r"\$\.areas\.pack_cards\[\*\]\.costs\.(cost|sell_cost|extra_cost)"
                                r"|\$\.areas\.(deck|hand|discard|play)\[\*\]\.costs\.extra_cost"),
    ("N_G50_suit_tiebreak", "rule", r"\$\.areas\.\w+\[\*\]\.base\.suit_nominal_original"),
    ("O_G182_todo_hand", "rule", r"\$\.areas\.\w+\[\*\]\.ability\.to_do_poker_hand"),
    ("SF_G42_shop_free", "unread", r"\$\.sim\.shop_free"),
    ("X_G41_boss_rerolled", "unread", r"\$\.round_resets\.boss_rerolled"),
    ("DB_G13_discard_debuff", "unread", r"\$\.areas\.discard\[\*\]\.debuff"),
    ("RR_G53_d6_reroll_cost", "conv", r"\$\.(current_round\.reroll_cost|round_resets\.temp_reroll_cost)"),
    ("SH_G35_secret_visible", "rule", r"\$\.hands\.(Five of a Kind|Flush Five|Flush House)\.visible"),
    ("LY_G59_loyalty", "unread", r"\$\.areas\.jokers\[\*\]\.ability\.loyalty_remaining"),
    ("I_investment_tag", "conv", r"\$\.sim\.pending_cashout|\$\.tags(\[\*\].*)?"),
    ("G265_lost_round_events", "rule", r"\$\.game\.hand_size"),
]
# Paths KNOWN_TIMING ignores everywhere but that must agree at blind select and in a round (outside class A's window,
# round eval after a boss): checked separately so a real boss or tag divergence cannot hide behind KNOWN_TIMING.
HIDDEN = ("round_resets.blind_choices", "round_resets.blind_tags", "sets.bosses_used")
CARD_AREAS = ("deck", "hand", "discard", "play", "jokers", "consumables", "shop_jokers", "shop_vouchers", "shop_booster",
              "pack_cards")


def classify(path: str) -> tuple[str, str]:
    for name, kind, rx in CLASSES:
        if re.fullmatch(rx, path):
            return name, kind
    return "unclassified", "none"


def _skip(k: str, phase_py: str, phase_rs: str) -> bool:
    if any(re.fullmatch(p, k) for p in S.IGNORE):
        return True
    if phase_py == "blind_select" and phase_rs == "blind_select" and k in S.BS_IGNORE:
        return True
    return bool(S.KNOWN_TIMING.search(k))


def matched_diff(py_snap: dict, rs_dict: dict) -> dict[str, list]:
    """The state difference outside IGNORE / KNOWN_TIMING, with cards matched by sort_id rank (Stage 0 analyze.py),
    not by list position. Rust's sim.pending_deck_bottom (a Standard pick parked until the pack closes) is read as the
    deck's bottom. Keys: "$.areas.<area>[*].<field>" for a field of the same card, "MOVE:<card>:<py area>-><rs area>"
    for a card in a different area, "ORDER:<area>" for the same cards in a different order, and every non-card path."""
    a, b = S.norm_ids(py_snap), S.norm_ids(rs_dict)
    for d in (a, b):
        pend = d.get("sim", {}).get("pending_deck_bottom") or []
        d["areas"]["deck"] = list(pend) + d["areas"]["deck"]     # bottom = index 0 (draws take the last card)
        d.get("sim", {}).pop("pending_deck_bottom", None)
    out: dict[str, list] = {}
    pa, pb = a.get("phase"), b.get("phase")
    loc_a = {c["sort_id"]: (ar, c) for ar in CARD_AREAS for c in a["areas"].get(ar, [])}
    loc_b = {c["sort_id"]: (ar, c) for ar in CARD_AREAS for c in b["areas"].get(ar, [])}
    for sid in sorted(set(loc_a) | set(loc_b)):
        ea, eb = loc_a.get(sid), loc_b.get(sid)
        if ea is None or eb is None or ea[0] != eb[0]:
            c = (ea or eb)[1]
            out.setdefault(f"MOVE:{ea and ea[0]}->{eb and eb[0]}", []).append(f"{c.get('front') or c.get('center')}")
            continue
        for ln in S.canon.diff(ea[1], eb[1], path=f"$.areas.{ea[0]}[*]", limit=1000):
            k, _, vals = ln.partition(": ")
            k = re.sub(r"\[\d+\]", "[*]", k)
            if not _skip(k, pa, pb):
                out.setdefault(k, []).append(f"{ea[1].get('front') or ea[1].get('center')}: {vals}")
    for ar in CARD_AREAS:
        sa = [c["sort_id"] for c in a["areas"].get(ar, [])]
        sb = [c["sort_id"] for c in b["areas"].get(ar, [])]
        if sa != sb and sorted(sa) == sorted(sb):
            out[f"ORDER:{ar}"] = [len(sa)]
    a2 = {k: v for k, v in a.items() if k != "areas"}
    b2 = {k: v for k, v in b.items() if k != "areas"}
    for ln in S.canon.diff(a2, b2, limit=100000):
        k, _, vals = ln.partition(": ")
        k = re.sub(r"\[\d+\]", "[*]", k)
        if not _skip(k, pa, pb):
            out.setdefault(k, []).append(vals)
    return out


def classify_key(k: str) -> tuple[str, str]:
    if k.startswith("ORDER:"):
        return f"ORDER_{k[6:]}", "order"
    if k.startswith("MOVE:"):
        return f"MOVE_{k[5:]}", "none"
    return classify(k)


def hidden_diff(py_snap: dict, rs_dict: dict) -> dict:
    """HIDDEN paths at blind select and in hand play (both engines in the phase), where no timing class applies."""
    if py_snap["phase"] not in ("blind_select", "selecting_hand"):
        return {}
    rs = S.canon.to_json_compatible(rs_dict)
    if rs["phase"] != py_snap["phase"]:
        return {}
    out = {}
    for p in HIDDEN:
        a, b = py_snap, rs
        for k in p.split("."):
            a, b = a.get(k), b.get(k)
        if json.dumps(a, sort_keys=True) != json.dumps(b, sort_keys=True):
            out[p] = [a, b]
    return out


def context(w: dict | None) -> dict:
    """The 42404f6 state before the action that led to the event: blind, pack kind, the picked pack card."""
    if not w:
        return {}
    s, a = w["snap"], w["action"]
    ctx = {"blind": (s.get("blind") or {}).get("key"), "pack": (s.get("pack") or {}).get("kind"),
           "jokers": [c["center"] for c in s["areas"]["jokers"]]}
    if a and a[0] == "SellCard" and a[1] == "jokers" and a[2] < len(s["areas"]["jokers"]):
        ctx["sold"] = s["areas"]["jokers"][a[2]]["center"]
    if a and a[0] == "PickPackCard" and a[1] < len(s["areas"]["pack_cards"]):
        ctx["picked"] = s["areas"]["pack_cards"][a[1]]["center"]
    if a and a[0] == "UseConsumable" and a[1] < len(s["areas"]["consumables"]):
        ctx["used"] = s["areas"]["consumables"][a[1]]["center"]
    return ctx


HAND_SIZE_JOKERS = {"j_merry_andy", "j_stuntman"}         # negative h_size: selling one grows the hand
PACK_CREATORS = {"c_cryptid", "c_grim", "c_familiar", "c_incantation"}
SUIT_CHANGERS = {"c_star", "c_moon", "c_sun", "c_world", "c_sigil"}


def attribute(ev: dict, earlier: list) -> list[str]:
    """Name each class of an event (PROTOTYPE heuristics, every one checked by hand in report.md):
    ORDER after a Standard pick = G38; ORDER/MOVE/content after a pack creator = G38 pack routing (+ G60 for Grim);
    ORDER of the discard (or the deck at round end) under The Hook = G57; anything after an earlier rule/order event
    = downstream of it."""
    ctx, act = ev["context"], ev["after_action"] or [None]
    prior_rule = any(any(c.endswith(("|rule", "|order")) or c.endswith("|none") for c in e["classes"]) for e in earlier)
    out = []
    for c in ev["classes"]:
        name, kind = c.split("|")
        if kind in ("conv", "unread", "rule"):
            if name.startswith("G265") and ev["phase"] != "game_over":
                out.append("UNEXPLAINED:" + name)
            elif name.startswith("I_") and ev["phase"] != "round_eval":
                out.append("UNEXPLAINED:" + name)
            elif name.startswith("N_") and ctx.get("picked", ctx.get("used")) not in SUIT_CHANGERS and prior_rule:
                out.append(name + " (downstream position)")
            else:
                out.append(name)
            continue
        picked = ctx.get("picked")
        if act[0] == "PickPackCard" and ctx.get("pack") == "Standard" and name == "ORDER_deck":
            out.append("G38_standard_pick")
        elif act[0] == "PickPackCard" and picked in PACK_CREATORS:
            out.append("G38_pack_routing" + ("+G60_grim_suit" if picked == "c_grim" and kind == "none" else ""))
        elif ctx.get("blind") == "bl_hook" and act[0] == "PlayHand" and name in ("ORDER_discard", "ORDER_deck"):
            out.append("G57_hook_order")
        elif act[0] == "SelectBlind" and "j_marble" in ctx.get("jokers", []) and not prior_rule:
            out.append("G55_marble_stone_shuffled_in")
        elif act[0] == "SellCard" and ctx.get("sold") in HAND_SIZE_JOKERS and name == "MOVE_deck->hand" \
                and not prior_rule:
            out.append("G37_hand_grows_draws")
        elif prior_rule:
            out.append(f"downstream:{name}")
        else:
            out.append(f"UNEXPLAINED:{name}")
    return out


def ante_of(snap: dict) -> int:
    return snap["round_resets"]["ante"]


def scan(path: str) -> dict:
    rows = list(S.lines(path))
    head, steps = rows[0], [r for r in rows if "t" in r]
    env = bw.RunWrapper(bw.make_base_env(full_combos=head["full_combos"], actions=head["actions"]))
    env.reset(seed=head["seed"])
    walk = {w["t"]: w for w in S.lines(os.path.join(S.TAPES, f"w{head['seed']}_{head['cfg']}.jsonl.gz"))}
    out = {"tape": Path(path).name, "seed": head["seed"], "cfg": head["cfg"], "steps": len(steps),
           "last_t": steps[-1]["t"], "last_ante": None, "first_divergence": None, "first_unclassified": None,
           "first_rule": None, "events": [], "table_diff": None, "hidden": []}
    rs_dict = None
    for r in steps:
        tab = [S.fa(a) for a in env.action_table]
        if out["table_diff"] is None and tab != r["table"] and not (r["action"] is None and (r["terminated"] or r["truncated"])):
            out["table_diff"] = {"t": r["t"], "phase": r["phase"], "len_py": len(r["table"]), "len_rs": len(tab)}
        if r["t"] in walk:
            py = walk[r["t"]]["snap"]
            out["last_ante"] = ante_of(py)
            rs_dict = env.unwrapped.live_game.to_dict()
            dv = matched_diff(py, rs_dict)
            hid = hidden_diff(py, rs_dict)
            if hid and len(out["hidden"]) < 20:
                out["hidden"].append({"t": r["t"], "phase": r["phase"], "diff": hid})
            if not dv and out["first_divergence"] is not None and out.get("reconverged") is None:
                out["reconverged"] = {"t": r["t"], "phase": r["phase"]}
            if dv:
                classes: dict[str, list] = {}
                for k, v in dv.items():
                    name, kind = classify_key(k)
                    classes.setdefault(f"{name}|{kind}", []).append([k, v[:4]])
                ev = {"t": r["t"], "phase": r["phase"], "ante": ante_of(py),
                      "after_action": walk.get(r["t"] - 1, {}).get("action"),
                      "context": context(walk.get(r["t"] - 1)), "classes": classes}
                ev["label"] = attribute(ev, out["events"])
                if out["first_divergence"] is None:
                    out["first_divergence"] = ev
                kinds = {c.split("|")[1] for c in classes}
                if len(out["events"]) < 200:
                    out["events"].append({"t": ev["t"], "phase": ev["phase"], "ante": ev["ante"],
                                          "classes": sorted(classes), "label": ev["label"]})
                if "none" in kinds and out["first_unclassified"] is None:
                    out["first_unclassified"] = ev
                if kinds & {"rule", "order"} and out["first_rule"] is None:
                    out["first_rule"] = ev
        if r["action"] is None:
            break
        env.step(r["action"])
    return out


def main():
    dst = sys.argv[1]
    pat = sys.argv[3] if len(sys.argv) > 3 else "p1_*.jsonl.gz"
    files = sorted(glob.glob(os.path.join(S.TAPES, pat)))
    res = [scan(p) for p in files]
    with open(dst, "w") as f:
        json.dump(res, f, indent=1, default=str)
    n = sum(1 for r in res if r["first_divergence"])
    u = [r["tape"] for r in res if r["first_unclassified"]]
    print(f"{len(res)} tapes, {n} with a first divergence, {len(u)} with an unclassified difference: {u}")


if __name__ == "__main__":
    main()
