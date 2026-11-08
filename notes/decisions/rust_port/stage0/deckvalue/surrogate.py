"""Stage 0 (iv) deck_value round 2 PROTOTYPE, Rust 0.2.3 side: rebuild every permutation of a dv2_py dump as a pad-route
board (as dv_rs.py: hand = the permutation's cards, deck = rest + pads re-centred to Python's frozen counts) and compare
every combo total. After-Tarot boards that the pads cannot make exact (hand count rc > frozen pc for a held reader) run
three ways: plain, joker-parameter naive (Steel/Stone `extra' = extra*pc/rc`; License `extra' = 1` when Python's frozen
count is below 16 and Rust's tally is not), and nudged (nearest float extra' whose effect is bit-equal to Python's).
One row per (pc, size). Usage: dv2_rs.py DUMP.jsonl"""
# surrogate.py: candidate exact route for unfixable Stone counts, untested beyond the boards given: the held Stone Joker
# is replaced in its slot by a Stuntman (fixed +chip_mod, no tally) with chip_mod = 25 * pc, Python's exact effect.
# Prints combos equal per config. (Header text below is inherited from dv2_best.py.)
# the same boards, joker-parameter naive route only; per permutation, does the BEST combo total (what
# DeckValuation._score keeps) differ, and does the after-minus-before mean (the value's numerator) differ?
# Usage: dv2_best.py DUMP.jsonl
import copy, json, math, os, sys, time
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "upstream_0ca1802")]
import canon, board
from jackdaw.core import Game

ENH = lambda c: c["center"] not in ("", "c_base")
READER = {"j_steel_joker": "steel", "j_stone": "stone", "j_drivers_license": "enh"}
FK = {"steel": "steel_tally", "stone": "stone_tally", "enh": "enhanced_card_count"}

def counts(cards):
    return {"steel": sum(c["center"] == "m_steel" for c in cards), "stone": sum(c["center"] == "m_stone" for c in cards),
            "enh": sum(ENH(c) for c in cards)}

def fix_deck(deck, want):
    ok = True
    for cat, center in (("steel", "m_steel"), ("stone", "m_stone")):
        cur = [c for c in deck if c["center"] == center]
        while len(cur) > want[cat]: cur.pop()["center"] = "m_bonus"
        while len(cur) < want[cat]:
            c = next((c for c in reversed(deck) if not ENH(c)), None) or next((c for c in deck if ENH(c) and c["center"] not in ("m_steel", "m_stone")), None)
            if c is None: ok = False; break
            c["center"] = center; cur.append(c)
    other = [c for c in deck if ENH(c) and c["center"] not in ("m_steel", "m_stone")]
    n = sum(ENH(c) for c in deck)
    while n > want["enh"]:
        if not other: ok = False; break
        other.pop()["center"] = "c_base"; n -= 1
    while n < want["enh"]:
        c = next((c for c in reversed(deck) if not ENH(c)), None)
        if c is None: ok = False; break
        c["center"] = "m_bonus"; n += 1
    return ok

def build(spec, s, k, changed, joker_extra=None):
    base = spec["_base"]; F = spec["frozen"]; POOL = spec["_pool"]
    d = copy.deepcopy(base)
    hand = []
    for sid in s["ids"]:
        c = copy.deepcopy(changed.get(str(sid)) or POOL[sid]); c["debuff"] = False; c["facing"] = "front"; hand.append(c)
    hid = set(s["ids"])
    rest = [copy.deepcopy(c) for sid, c in POOL.items() if sid not in hid]
    for c in rest: c["debuff"] = False; c["facing"] = "front"
    D = F["deck_cards_remaining"]
    while len(rest) > D: rest.remove(next(c for c in reversed(rest) if not ENH(c)))
    pads = [board.pad_card(hand[0]) for _ in range(D - len(rest))]; board._new_ids(d, pads)
    deck = rest + pads
    hc = counts(hand)
    want = {cat: F[FK[cat]] - hc[cat] for cat in hc}
    held = {READER[j["center"]] for j in spec["jokers"] if j["center"] in READER}
    infeasible = [cat for cat in ("steel", "stone") if want[cat] < 0 and cat in held]
    if "enh" in held and want["enh"] < 0 and (hc["enh"] >= 16) != (F["enhanced_card_count"] >= 16): infeasible.append("enh")
    want_c = {cat: max(0, v) for cat, v in want.items()}
    want_c["enh"] = max(want_c["enh"], want_c["steel"] + want_c["stone"])
    fixed = fix_deck(deck, want_c)
    jokers = copy.deepcopy(spec["jokers"]); board._new_ids(d, jokers)
    for j in jokers: j["added_to_deck"] = True
    rc = {cat: hc[cat] + counts(deck)[cat] for cat in hc}
    if joker_extra:
        for j in jokers:
            if j["center"] in joker_extra: j["ability"]["extra"] = joker_extra[j["center"]]
    d["phase"] = "selecting_hand"; d["pack"] = None
    for a in ("shop_jokers", "shop_vouchers", "shop_booster", "pack_cards", "play", "discard"): d["areas"][a] = []
    d["areas"]["hand"] = hand; d["areas"]["deck"] = deck; d["areas"]["jokers"] = jokers
    d["game"]["starting_deck_size"] = F["starting_deck_size"] - F["playing_cards_count"] + len(deck) + len(hand)
    d["game"]["hand_size"] = spec["hand_size"]; d["game"]["probabilities_normal"] = spec["normal"]; d["game"]["chips"] = 0
    d["hands"] = copy.deepcopy(spec["hands"])
    rr = d["round_resets"]; cr = d["current_round"]
    cr.update(hands_left=rr["hands"], discards_left=rr["discards"], hands_played=0, discards_used=0)
    d["blind"] = {"key": "bl_small", "chips": spec["blind_chips"], "mult": 1, "dollars": 3, "boss": False, "disabled": False,
                  "triggered": False, "prepped": False, "eye_hands": [], "mouth_hand": None, "discards_sub": None, "hands_sub": None}
    d["game"]["blind_on_deck"] = "Small"
    board.seeded_rng(d, f"NOPEEK{spec['seed_base'] + k}")
    g = Game.from_dict(d)
    assert [c["sort_id"] for c in g.to_dict()["areas"]["hand"]] == [c["sort_id"] for c in hand]
    return g, {"infeasible": infeasible, "fixed": fixed, "rc": rc, "hc": hc}

def nudge(e, pc, rc, kind):
    f = (lambda x: 1.0 + x * rc) if kind == "steel" else (lambda x: x * rc)
    target = (1 + e * pc) if kind == "steel" else e * pc
    x0 = e * pc / rc
    cands = [x0]; lo = hi = x0
    for _ in range(64):
        lo = math.nextafter(lo, -math.inf); hi = math.nextafter(hi, math.inf); cands += [hi, lo]
    for x in cands:
        if f(x) == target: return x, x0, f(x0) == target
    return None, x0, f(x0) == target

def compare(g, s):
    ok, ex = 0, None
    for combo, py in zip(s["combos"], s["totals"]):
        rs = g.clone().preview_play(tuple(combo)).total
        if rs == py: ok += 1
        elif ex is None: ex = (combo, py, rs)
    return ok, ex


for ln in open(sys.argv[1]):
    spec = canon.from_json_compatible(json.loads(ln))
    spec["_base"] = spec["base"]; spec["_pool"] = {c["sort_id"]: c for a in ("deck", "hand", "discard") for c in spec["base"]["areas"][a]}
    F = spec["frozen"]
    for j in spec["jokers"]:
        if j["center"] == "j_stone":
            j["center"] = "j_stuntman"; j["ability"]["extra"] = {"chip_mod": float(25 * F["stone_tally"]), "h_size": 2}

    n = eq = 0
    for k, s in enumerate(spec["after"]):
        g, info = build(spec, s, k, spec["changed"])
        ok, ex = compare(g, s); n += len(s["combos"]); eq += ok
    print(f"{spec['case']} pc {spec['pc']} size {spec['size']} k {spec.get('ksteel')}: surrogate Stuntman chip_mod {25 * F['stone_tally']}: after combos {n} equal {eq}")
