"""Stage 1 step 7 finish: label the T events (first divergence, later onsets) of tests/test_rs_p1_replay.py runs with
the classify report's classes, from the event's class signature and the 42404f6 context (the walk state before the
action). Heuristics in the spirit of classify/scan.py's attribute(); every label is checked against the paths and the
context printed next to it (notes_7.md says which ones were checked by hand). An event no rule names is UNEXPLAINED.

Usage: python3 label_events.py OUT_PREFIX RUN_JSON:TAPE_DIR [RUN_JSON:TAPE_DIR ...]
Writes OUT_PREFIX.json (labelled events) and OUT_PREFIX.md (a table); prints the ALLOWLIST literal."""
import gzip
import json
import os
import sys

SUIT_CHANGERS = {"c_star", "c_moon", "c_sun", "c_world", "c_sigil",
                 "c_death"}   # Death: copy_card -> a non-initial set_base (common_events.lua:2160), the G50 tiebreak
ENHANCERS = {"c_magician", "c_empress", "c_hierophant", "c_lovers", "c_chariot", "c_justice", "c_devil", "c_tower"}
PAYOUT_PATHS = {"$.game.dollars", "$.sim.last_score.dollars"}
PACK_CREATORS = {"c_cryptid", "c_grim", "c_familiar", "c_incantation"}
HAND_SIZE_JOKERS = {"j_merry_andy", "j_stuntman"}
GRIM_PATHS = {"$.areas.deck[*].base.suit", "$.areas.deck[*].base.suit_nominal", "$.areas.deck[*].front"}


def walk_of(tape_dir, tape):
    _, seed, a, b = tape.split("_")
    with gzip.open(os.path.join(tape_dir, f"w{seed}_{a}_{b}.jsonl.gz"), "rt") as f:
        return {w["t"]: w for w in map(json.loads, f)}


def played_hand(w0, w1):
    """The poker hand 42404f6 counted as played between two walk states (hands.*.played went up)."""
    if not (w0 and w1):
        return None
    h0, h1 = w0["snap"]["hands"], w1["snap"]["hands"]
    up = [k for k in h1 if h1[k].get("played", 0) > h0.get(k, {}).get("played", 0)]
    return up[0] if len(up) == 1 else None


def context(w):
    if not w:
        return {}
    s, a = w["snap"], w["action"]
    ctx = {"blind": (s.get("blind") or {}).get("key"), "pack": (s.get("pack") or {}).get("kind"),
           "phase_before": s["phase"], "jokers": [c["center"] for c in s["areas"]["jokers"]], "action": a}
    if a and a[0] == "SellCard" and a[1] == "jokers" and a[2] < len(s["areas"]["jokers"]):
        ctx["sold"] = s["areas"]["jokers"][a[2]]["center"]
    if a and a[0] == "PickPackCard" and a[1] < len(s["areas"]["pack_cards"]):
        ctx["picked"] = s["areas"]["pack_cards"][a[1]]["center"]
    if a and a[0] == "UseConsumable" and a[1] < len(s["areas"]["consumables"]):
        ctx["used"] = s["areas"]["consumables"][a[1]]["center"]
    if a and a[0] == "BuyCard" and a[1] < len(s["areas"]["shop_jokers"]):
        c = s["areas"]["shop_jokers"][a[1]]
        ctx["bought"] = c["center"]
        ctx["bought_playing_card"] = c.get("front") is not None
    return ctx


def label(ev, ctx, prior):
    """One label per signature element, joined with '+'."""
    sig, act = set(ev["sig"]), (ctx.get("action") or [None])[0]
    out = []
    rest = set(sig)
    for name in ("G13_discard_debuff", "G41_boss_rerolled", "G42_shop_free", "G59_loyalty", "G35_secret_visible",
                 "G265_lost_round_events", "G182_todo_hand"):
        if name in rest:
            out.append(name)
            rest.discard(name)
    if "$.areas.hand[*].ability.played_this_ante" in rest and ctx.get("used") == "c_death":
        out.append("G30_death_copies_ability")
        rest.discard("$.areas.hand[*].ability.played_this_ante")
    if rest & PAYOUT_PATHS and "G182_todo_hand" in sig and act == "PlayHand":
        todo = [v for v in ev["paths"].get("$.areas.jokers[*].ability.to_do_poker_hand", [])]
        rs_hand = todo[0].split(" != ")[-1].strip('"') if todo else None
        dol = ev["paths"].get("$.game.dollars", ["0 != 0"])[0].split(" != ")
        # at round eval To Do List has already drawn its next hand: the hand it held is the previous event's
        if ctx.get("played") in (rs_hand, ctx.get("todo_before")) and int(dol[1]) - int(dol[0]) == 4:
            out.append("G182_todo_payout")
            rest -= PAYOUT_PATHS
    if "$.areas.hand[*].debuff" in rest and ctx.get("used") in ENHANCERS:
        out.append("G13_redebuff_on_enhancement")
        rest.discard("$.areas.hand[*].debuff")
    if rest & GRIM_PATHS and ctx.get("picked") == "c_grim":
        out.append("G60_grim_suit")
        rest -= GRIM_PATHS
    if "G50_suit_tiebreak" in rest:
        if ctx.get("picked", ctx.get("used")) in SUIT_CHANGERS:
            out.append("G50_suit_tiebreak")
        elif prior:
            out.append("G50_suit_tiebreak(downstream position)")
        elif ctx.get("picked") in PACK_CREATORS:
            out.append("G50_suit_tiebreak")      # Grim/Familiar/Incantation create cards via set_base (G60/G38 case)
        else:
            out.append("UNEXPLAINED:G50_suit_tiebreak")
        rest.discard("G50_suit_tiebreak")
    for k in sorted(rest):
        picked = ctx.get("picked")
        if act == "PickPackCard" and ctx.get("pack") == "Standard" and k == "ORDER:deck":
            out.append("G38_standard_pick")
        elif act == "BuyCard" and ctx.get("bought_playing_card") and k == "ORDER:deck":
            out.append("G38_bought_playing_card")
        elif act == "PickPackCard" and picked in PACK_CREATORS:
            out.append("G38_pack_routing")
        elif ctx.get("blind") == "bl_hook" and act == "PlayHand" and k in ("ORDER:discard", "ORDER:deck"):
            out.append("G57_hook_order")
        elif act == "SelectBlind" and "j_marble" in ctx.get("jokers", []) and k.startswith("MOVE:"):
            out.append("G55_marble_stone_shuffled_in")
        elif act == "SellCard" and ctx.get("sold") in HAND_SIZE_JOKERS and k == "MOVE:deck->hand":
            out.append("G37_hand_grows_draws")
        elif prior:
            out.append(f"downstream:{k}")
        else:
            out.append(f"UNEXPLAINED:{k}")
    return "+".join(dict.fromkeys(out))


def main():
    prefix = sys.argv[1]
    rows = []
    for arg in sys.argv[2:]:
        run_json, tape_dir = arg.split(":")
        runs = json.load(open(run_json))["runs"]
        for r in runs:
            if not r["events"]:
                continue
            walk = walk_of(tape_dir, r["tape"])
            prior = False
            todo_before = None
            for ev in r["events"]:
                ctx = context(walk.get(ev["t"] - 1))
                ctx["played"] = played_hand(walk.get(ev["t"] - 1), walk.get(ev["t"]))
                ctx["todo_before"] = todo_before
                for k, v in ev["paths"].items():
                    if k.endswith("to_do_poker_hand") and v:
                        todo_before = v[0].split(" != ")[-1].strip('"')
                lab = label(ev, ctx, prior and ev["kind"] == "first")
                rows.append({"tape": r["tape"], **{k: ev[k] for k in ("t", "kind", "phase", "ante", "sig", "gated")},
                             "label": lab, "ctx": {k: v for k, v in ctx.items() if k != "jokers"},
                             "paths": ev["paths"]})
    json.dump(rows, open(prefix + ".json", "w"), indent=1)
    with open(prefix + ".md", "w") as f:
        f.write("| tape | t | kind | phase | ante | label | context (42404f6 before the action) | paths (42404f6 != Rust) |\n")
        f.write("|---|---:|---|---|---:|---|---|---|\n")
        for x in rows:
            c = x["ctx"]
            cs = " ".join(str(v) for v in (c.get("action"), c.get("blind"), c.get("pack"), c.get("picked") or c.get("used")
                                           or c.get("sold")) if v)
            ps = "; ".join(f"`{k}` {v[:2]}" for k, v in list(x["paths"].items())[:3])
            f.write(f"| {x['tape'][3:]} | {x['t']} | {x['kind']} | {x['phase']} | {x['ante']} | {x['label']} | {cs} | "
                    f"{ps[:300]} |\n")
    bad = [x for x in rows if "UNEXPLAINED" in x["label"]]
    print(f"{len(rows)} events, {len(bad)} with an UNEXPLAINED part")
    for x in bad:
        print("  ", x["tape"], x["t"], x["label"], x["ctx"], json.dumps(x["paths"])[:400])


if __name__ == "__main__":
    main()
