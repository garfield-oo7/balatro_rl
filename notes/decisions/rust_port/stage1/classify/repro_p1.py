"""Stage 1 step 7 PROTOTYPE: transferred-state reproducers for the P1 first-divergence classes.
One converted 42404f6 state conv(S_t) from a P1 walk sidecar, the same engine action(s) on both engines, the same
fields printed. Run the same command in both venvs (1 core, writes nothing):
  ~/.cache/jdvenvs/py-42404f6/bin/python -I repro_p1.py TAPE_DIR CASE|all    # replays the tape from reset(seed) to t
  ~/.cache/jdvenvs/py-rust023/bin/python -I repro_p1.py TAPE_DIR CASE|all    # Game.from_dict(conv(S_t)), steps it
42404f6 side: the frozen make_base_env + RunWrapper reset (as testdata/tapes_py.py), then 42404f6's engine step on
the sidecar's engine actions, with the no-drift check (sort ids by rank) at t. Rust side: Game.from_dict on the
sidecar's conv(S_t). A case may add a fixture step ("mod": blind chips set to 1 so the next hand wins the round) and
more engine actions after the tape's own action; both engines get exactly the same ones.
"""
import dataclasses
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
S0 = os.path.join(os.path.dirname(os.path.dirname(HERE)), "stage0")
TAPES = sys.argv[1]

# case: (tape, t, extra actions after the tape's action at t (None = a fixture step), fields, note)
CASES = {
    "K_costs": ("p1_710002_b200_a500", 17, [], ["areas.pack_cards.front", "areas.pack_cards.costs"],
                "A6/K (G122): Standard pack cards $1/$1 (+edition) vs $0/$0"),
    "N_world": ("p1_710003_b218_a500", 7, [], ["changed:S", "areas.consumables.center"],
                "G50: The World keeps each card's creation-suit tiebreak (Rust) vs the new suit's (42404f6)"),
    "G38_pick": ("p1_710001_b218_a640", 22, [], ["deck_bottom3", "deck_top3"],
                 "G38: a Standard pick goes to the deck bottom (Rust) vs top (42404f6)"),
    "G38p_G60_grim": ("p1_710018_b200_a500", 33, [], ["aces", "deck_bottom3", "deck_top3"],
                      "G60 + G38 (pack routing): Grim's Aces: one 'grim_create' draw per Ace, made in the pack's hand "
                      "and returned with it to the deck bottom (Rust) vs two draws, appended to the deck top (42404f6)"),
    "G38p_cryptid": ("p1_710004_b218_a500", 30, [], ["deck_bottom3", "deck_top3", "areas.hand.front"],
                     "G38 (pack routing): Cryptid's copies join the pack's hand and return with it to the deck bottom "
                     "(Rust) vs appended to the deck top (42404f6)"),
    "O_todo": ("p1_710006_b200_a500", 5, [], ["areas.shop_jokers.center", "areas.shop_jokers.ability.to_do_poker_hand"],
               "G182: To Do List's hand from the same 'to_do' draw, different pairs(G.GAME.hands) order"),
    "DB_sell": ("p1_710008_b218_a500", 14, [], ["blind.key", "debuff:discard", "debuff:hand"],
                "G13: selling a joker re-runs the boss debuffs over every playing card (Rust) vs no re-check (42404f6)"),
    "SF_coupon": ("p1_710020_b218_a500", 17, [], ["sim.shop_free", "tags", "areas.shop_jokers.costs.cost"],
                  "G42: the Coupon Tag marks shop_free (Rust); 42404f6 has no such state (converter writes false)"),
    "X_bosstag": ("p1_710008_b218_a640", 26, [], ["round_resets.blind_choices.Boss", "round_resets.boss_rerolled",
                                                  "tags"],
                  "G41: the Boss Tag's reroll sets boss_rerolled (Rust) vs not (42404f6); the same new boss"),
    "LY_loyalty": ("p1_710028_b218_a640", 22, [], ["areas.jokers.ability.loyalty_remaining", "game.hands_played"],
                   "G59: Loyalty Card stores its countdown (Rust) vs computes it without storing (42404f6)"),
    "W_hook": ("p1_710029_b218_a640", 10, [], ["areas.discard.front", "blind.key"],
               "G57: The Hook discards its two cards in hand order (Rust) vs pick order (42404f6)"),
    "SH_blackhole": ("p1_710015_b218_a500", 16, [], ["visible", "levels"],
                     "G35: a hand becomes visible when played (Rust) vs when leveled (42404f6): Black Hole"),
    "RR_d6": ("p1_710008_b200_a640", 23, [None, "MARK", ["PlayHand", [0, 1, 2, 3, 4]], "MARK", ["CashOut"], "MARK"],
              ["reroll", "phase"],
              "G53: the D6 Tag's reroll price cleared at round end (Rust, Lua) vs round start (42404f6); "
              "fixture: blind chips 1 after SelectBlind, one hand wins, cash out to the next shop"),
    # deeper tapes (classify/out/deep/tapes)
    "G55_marble": ("p1_710041_b200_a640", 20, [], ["stone", "areas.hand.front"],
                   "G55: Marble Joker's Stone is shuffled into the deck by the round's 'nr' shuffle (Rust, vanilla) vs "
                   "joins the deck bottom after it (42404f6, Steamodded's order)"),
    "G37_sell_andy": ("p1_710051_b200_a500", 19, [], ["game.hand_size", "areas.hand.front"],
                      "G37: selling Merry Andy mid-round grows the hand, which draws at once (Rust) vs not (42404f6)"),
    "G265_lost_bean": ("p1_710056_b200_a500", 98, [], ["phase", "game.hand_size", "areas.jokers.ability.extra"],
                       "G265: a lost round's queued events never run, so Turtle Bean's -1 hand size is not applied "
                       "(Rust) vs applied (42404f6)"),
    "G12_luchador": ("p1_710035_b218_a640", 21, [], ["blind.key", "blind.disabled", "phase"],
                     "G12: at blind select after a beaten boss, selling Luchador disables the stale boss (42404f6) vs "
                     "no blind to disable (Rust, blind reset at defeat)"),
}


def lines(path):
    with gzip.open(path, "rt") as f:
        for ln in f:
            yield json.loads(ln)


def norm(d):
    d = json.loads(json.dumps(d))
    cards = [c for a in d["areas"].values() for c in a] + list(d["sim"].get("pending_deck_bottom", []))
    rank = {s: i for i, s in enumerate(sorted({c["sort_id"] for c in cards}))}
    for c in cards:
        c["sort_id"] = rank[c["sort_id"]]
    if d.get("pack"):
        d["pack"]["dealt"] = sorted(rank.get(x, -1) for x in d["pack"]["dealt"])
    d["sim"].pop("next_sort_id", None)
    return d


def get(d, path):
    for k in path.split("."):
        if isinstance(d, list):
            d = [x.get(k, "<missing>") if isinstance(x, dict) else x for x in d]
        elif isinstance(d, dict):
            d = d.get(k, "<missing>")
    return d


def derived(s, f):
    deck = list(s["sim"].get("pending_deck_bottom") or []) + s["areas"]["deck"]   # bottom first; draws take the last
    if f == "deck_bottom3":
        return [c["front"] for c in deck[:3]]
    if f == "deck_top3":
        return [c["front"] for c in deck[-3:]]
    if f.startswith("changed:"):
        return sorted((c["front"], c["base"]["suit_nominal_original"]) for a in ("hand", "deck") for c in s["areas"][a]
                      if c["front"].startswith(f[8:] + "_") and c["base"]["suit_nominal_original"] != 0.004)
    if f.startswith("debuff:"):
        a = s["areas"][f[7:]]
        return f"{sum(c['debuff'] for c in a)} of {len(a)} debuffed"
    if f == "aces":
        return sorted((c["front"], c["center"]) for ar in ("deck", "hand") for c in s["areas"][ar]
                      if c["center"] in ("m_wild", "m_steel") and c["front"].endswith("_A"))
    if f == "visible":
        return {k: v["visible"] for k, v in s["hands"].items() if k in ("Five of a Kind", "Flush Five", "Flush House")}
    if f == "levels":
        return {k: v["level"] for k, v in s["hands"].items() if k in ("Five of a Kind", "Flush Five", "Flush House")}
    if f == "stone":
        return [(i, c["front"]) for i, c in enumerate(deck) if c["center"] == "m_stone"] + \
            [("hand", c["front"]) for c in s["areas"]["hand"] if c["center"] == "m_stone"]
    if f == "reroll":
        return {"current_round.reroll_cost": s["current_round"]["reroll_cost"],
                "round_resets.temp_reroll_cost": s["round_resets"]["temp_reroll_cost"],
                "round_resets.reroll_cost": s["round_resets"]["reroll_cost"],
                "free_rerolls": s["current_round"].get("free_rerolls")}
    return get(s, f)


def run(case):
    tape, t, extra, fields, note = CASES[case]
    head = next(lines(os.path.join(TAPES, f"{tape}.jsonl.gz")))
    walk = {w["t"]: w for w in lines(os.path.join(TAPES, f"w{head['seed']}_{head['cfg']}.jsonl.gz"))}
    actions = [walk[t]["action"]] + list(extra)
    try:
        import jackdaw.core  # noqa: F401
        rust = True
    except ImportError:
        rust = False
    sys.path[:0] = [S0, os.path.join(S0, "upstream_0ca1802")]
    import canon
    outs = []
    if rust:
        from jackdaw.core import Game
        g = Game.from_dict(canon.from_json_compatible(walk[t]["snap"]))
        for a in actions:
            if a == "MARK":
                outs.append(canon.to_json_compatible(g.to_dict()))
                continue
            if a is None:                               # fixture: the blind's target drops to 1
                d = g.to_dict()
                d["blind"]["chips"] = 1.0
                g = Game.from_dict(d)
                continue
            g.step(a)
        outs.append(canon.to_json_compatible(g.to_dict()))
    else:
        sys.path.insert(0, os.path.expanduser("~/.t3/worktrees/balatro_rl/pre-rust-port/scripts"))
        import convert
        import balatro_wrappers as bw
        from jackdaw.engine import actions as A
        from jackdaw.engine import card as card_module
        from jackdaw.engine.game import step as py_step

        def act(tp):
            cls = getattr(A, tp[0])
            vals = [tuple(v) if isinstance(v, list) else v for f, v in zip(dataclasses.fields(cls), tp[1:])]
            return cls(*vals)

        def snap(gs):
            return canon.to_json_compatible(convert.py_state_to_snapshot(gs))
        card_module.reset_sort_id_counter()
        env = bw.RunWrapper(bw.make_base_env(full_combos=head["full_combos"], actions=head["actions"]))
        env.reset(seed=head["seed"])
        gs = env.unwrapped._inner._adapter._gs
        for k in range(t):
            gs = py_step(gs, act(walk[k]["action"]))
        assert norm(snap(gs)) == norm(walk[t]["snap"]), "replay drifted from the recorded tape"
        for a in actions:
            if a == "MARK":
                outs.append(snap(gs))
                continue
            if a is None:
                gs["blind"].chips = 1
                continue
            gs = py_step(gs, act(a))
        outs.append(snap(gs))
    print(f"[{'rust 0.2.3' if rust else 'py 42404f6'}] {case}: {tape} t={t} {walk[t]['snap']['phase']} "
          f"actions {json.dumps(actions)}  -- {note}")
    for i, s in enumerate(outs if len(outs) == 1 else outs[:-1]):
        s = norm(s)
        for f in fields:
            print(f"    [{i}] {f} = {json.dumps(derived(s, f))[:300]}")


if __name__ == "__main__":
    for c in (CASES if sys.argv[2] == "all" else sys.argv[2:]):
        if os.path.exists(os.path.join(TAPES, f"{CASES[c][0]}.jsonl.gz")):
            run(c)
