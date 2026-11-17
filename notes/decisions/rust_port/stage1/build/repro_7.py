"""Stage 1 step 7 finish: transferred-state reproducers for the tapes3 events (a copy of classify/repro_p1.py with new\ncases; the machinery is unchanged).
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
S0 = os.path.join(os.path.dirname(os.path.dirname(HERE)), "stage0")   # build/ and classify/ are at the same depth
TAPES = sys.argv[1]

# case: (tape, t, extra actions after the tape's action at t (None = a fixture step), fields, note)
CASES = {
    # tapes3 (/tmp/jru/stage1_testdata/tapes3), step 7 finish
    "G30_death_ability": ("p1_710062_b218_a500", 73, [], ["areas.hand.front", "areas.hand.ability.played_this_ante",
                                                          "areas.hand.base.suit_nominal_original"],
                          "G30 (+G50): Death's copy_card copies the source's whole ability (played_this_ante) and its "
                          "set_base keeps the target's suit tiebreak (Rust, Lua) vs base/edition/seal/center only, the "
                          "new suit's tiebreak (42404f6)"),
    "G50_death": ("p1_710069_b200_a500", 34, [], ["areas.hand.front", "areas.hand.base.suit_nominal_original"],
                  "G50 via Death: copy_card's set_base keeps the target's suit tiebreak (Rust) vs the new suit's (42404f6)"),
    "G38_bought": ("p1_710069_b200_a640", 44, [], ["deck_bottom3", "deck_top3", "areas.shop_jokers.center"],
                   "G38: a playing card bought in the shop goes to the deck bottom (Rust, Lua G.deck:emplace) vs top "
                   "(42404f6)"),
    "G13_magician_pillar": ("p1_710074_b200_a500", 76, [], ["blind.key", "areas.hand.front", "areas.hand.center",
                                                            "areas.hand.debuff", "areas.hand.ability.played_this_ante"],
                            "G13: an enhancement change re-runs the boss debuff on the card (Rust, Lua card.lua:365): "
                            "under The Pillar the new Lucky cards lost played_this_ante and are no longer debuffed vs no "
                            "re-check, still debuffed (42404f6)"),
    "G182_payout_downstream": ("p1_710061_b218_a500", 11, [], ["game.dollars", "sim.last_score.dollars",
                                                               "areas.jokers.ability.to_do_poker_hand"],
                               "G182 downstream: from the same converted state (42404f6's To Do List hand) both "
                               "engines pay the same; the tape's $4 difference comes from the To Do List hand alone"),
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
