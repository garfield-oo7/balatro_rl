"""PROTOTYPE reproducers for the RULE FIX CANDIDATE classes: one converted state, one action, both engines.
Run the same command in both venvs (1 core, writes nothing):
  ~/.cache/jdvenvs/py-42404f6/bin/python -I repro.py CASE      # 42404f6: replays the walk tape to step t, steps it
  ~/.cache/jdvenvs/py-rust023/bin/python -I repro.py CASE      # 0.2.3: Game.from_dict(conv(S_t)), steps it
Both print the same fields of the converted state after the action. CASE is one of the keys of CASES, or "all".
The walk tapes are /tmp/jru/wb/w<seed>.jsonl (non-panel seeds 700101-700143)."""
import dataclasses, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
WALKS = "/tmp/jru/wb"

# case: (seed, t, fields to print after the action, note)
CASES = {
    "todo":     (700102, 4, ["areas.pack_cards.center", "areas.pack_cards.ability.to_do_poker_hand", "rng.streams.to_do"],
                 "G182: To Do List's hand from the same 'to_do' draw, different pairs order"),
    "mostplay": (700103, 17, ["current_round.most_played_poker_hand", "hands_played_counts"],
                 "G09/G182: most played hand frozen at boss defeat (Rust) vs never written (42404f6 reads it live)"),
    "sort":     (700103, 8, ["areas.hand.front", "game.hand_sort"],
                 "G39: SortHand rank = vanilla 'desc' (Rust) vs ascending (42404f6)"),
    "deckpos":  (700103, 26, ["deck_top3", "deck_bottom3"],
                 "G38: a Standard-pack pick goes to the deck bottom (Rust) vs top (42404f6)"),
    "bossreroll": (700104, 6, ["round_resets.blind_choices.Boss", "round_resets.boss_rerolled"],
                 "G41: the Boss Tag's reroll sets boss_rerolled (Rust) vs not (42404f6)"),
    "suittie":  (700116, 2, ["changed_card"],
                 "G50: a suit-changed card keeps its creation suit tiebreak and loses original_value (Rust)"),
    "addeddeck": (700103, 26, ["picked_card"],
                 "G205: a Standard-pack pick is flagged added_to_deck (Rust) vs never (42404f6, converter writes false)"),
    "hook":     (700105, 24, ["areas.discard.front"],
                 "G57: The Hook discards its two cards in hand order (Rust) vs pick order (42404f6)"),
}

def norm(d):
    d = json.loads(json.dumps(d))
    cards = [c for a in d["areas"].values() for c in a] + list(d["sim"].get("pending_deck_bottom", []))
    rank = {s: i for i, s in enumerate(sorted({c["sort_id"] for c in cards}))}
    for c in cards: c["sort_id"] = rank[c["sort_id"]]
    if d.get("pack"): d["pack"]["dealt"] = sorted(rank.get(x, -1) for x in d["pack"]["dealt"])
    d["sim"].pop("next_sort_id", None)
    return d

def get(d, path):
    for k in path.split("."):
        if isinstance(d, list): d = [x.get(k) if isinstance(x, dict) else x for x in d]
        elif isinstance(d, dict): d = d.get(k, "<missing>")
    return d

def derived(snap, before, f):
    if f == "hands_played_counts":
        return {k: v["played"] for k, v in snap["hands"].items() if v["played"]}
    if f == "deck_top3":
        return [c["front"] for c in snap["areas"]["deck"][-3:]]      # draws take the last card (cardarea.lua:76-77)
    if f == "deck_bottom3":
        return [c["front"] for c in snap["areas"]["deck"][:3]]
    if f == "picked_card":    # the Standard-pack card the pick put into the deck (C_5, Lucky)
        return [{"front": c["front"], "center": c["center"], "added_to_deck": c["added_to_deck"]}
                for c in snap["areas"]["deck"] if c["front"] == "C_5"]
    if f == "changed_card":   # every Ace of Spades after The World turned the targeted Ace of Hearts into one
        return [{k: c["base"][k] for k in ("suit", "value", "suit_nominal_original", "original_value")}
                for a in snap["areas"].values() for c in a if c.get("front") == "S_A"]
    return get(snap, f)

def run(case):
    seed, t, fields, note = CASES[case]
    rows = [json.loads(l) for l in open(f"{WALKS}/w{seed}.jsonl")]
    r = rows[t]; assert r["t"] == t
    try:
        import jackdaw.core  # noqa: F401
        rust = True
    except ImportError:
        rust = False
    if rust:
        sys.path.insert(0, os.path.join(HERE, "..", "upstream_0ca1802"))
        import canon
        from jackdaw.core import Game
        g = Game.from_dict(canon.from_json_compatible(r["snap"])); g.step(r["action"])
        after = canon.to_json_compatible(g.to_dict()); extra = ""
    else:
        sys.path[:0] = [os.path.join(HERE, ".."), os.path.join(HERE, "..", "upstream_0ca1802")]
        import convert, canon
        from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter
        from jackdaw.engine import actions as A
        from jackdaw.engine.game import step as py_step
        env = BalatroGymnasiumEnv(adapter_factory=DirectAdapter); env.reset(seed=seed)
        gs = env._inner._adapter._gs

        def act(tape):
            cls = getattr(A, tape[0]); vals = []
            for f, v in zip(dataclasses.fields(cls), tape[1:]):
                vals.append(tuple(v) if isinstance(v, list) else v)
            return cls(*vals)
        for k in range(t):
            gs = py_step(gs, act(rows[k]["action"]))
        snap = canon.to_json_compatible(convert.py_state_to_snapshot(gs))
        # The walk's trial steps (walk_py.py deep-copies and steps) advanced 42404f6's process-global sort_id
        # counter, so absolute sort_ids differ from the tape; compare with sort_ids replaced by their ranks.
        assert norm(snap) == norm(r["snap"]), "replay drifted from the recorded tape"
        gs = py_step(gs, act(r["action"]))
        after = canon.to_json_compatible(convert.py_state_to_snapshot(gs))
        extra = f"  (42404f6 live hand_levels.most_played() = {gs['hand_levels'].most_played().value})" if case == "mostplay" else ""
    print(f"[{'rust 0.2.3' if rust else 'py 42404f6'}] {case}: seed {seed} t={t} {r['snap']['phase']} {r['action']}  -- {note}")
    for f in fields:
        print(f"    {f} = {json.dumps(derived(after, r['snap'], f))}")
    if extra: print(extra)

if __name__ == "__main__":
    for c in (CASES if sys.argv[1] == "all" else [sys.argv[1]]):
        run(c)
