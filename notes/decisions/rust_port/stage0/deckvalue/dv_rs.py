"""Stage 0 (iv) PROTOTYPE, Rust 0.2.3 side: rebuild every permutation of dv_py's dump (before and after the Tarot) as a
pad-route board with enhanced pads that reproduce Python's frozen pre-Tarot counts, and compare every combo's total.
Boards the pad route cannot make exact (a held Steel/Stone Joker and more cards of its category in the hand than in the
whole pre-Tarot pool) are run three ways: plain (deck holds none of the category), joker-parameter route with the naive
ratio `extra * pc / rc`, and with the nearest float `extra'` for which `extra' * rc` rounds to `extra * pc`.
Usage: dv_rs.py DUMP.jsonl"""
import collections, copy, json, math, os, sys, time
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "upstream_0ca1802")]
import canon, board
from jackdaw.core import Game

lines = open(sys.argv[1]).read().splitlines()
CONTROL = os.environ.get("S0DV_CONTROL")
head = json.loads(lines[0]); base = canon.from_json_compatible(head["base"]); F = head["frozen"]
POOL = {c["sort_id"]: c for a in ("deck", "hand", "discard") for c in base["areas"][a]}
ENH = lambda c: c["center"] not in ("", "c_base")
READER = {"j_steel_joker": "steel", "j_stone": "stone", "j_drivers_license": "enh"}

def counts(cards):
    return {"steel": sum(c["center"] == "m_steel" for c in cards), "stone": sum(c["center"] == "m_stone" for c in cards),
            "enh": sum(ENH(c) for c in cards)}

def fix_deck(deck, want):
    """Re-centre deck cards (never scored) so the deck holds want[steel], want[stone], want[enh] cards. False if impossible."""
    ok = True
    def setc(c, center): c["center"] = center
    for cat, center in (("steel", "m_steel"), ("stone", "m_stone")):
        cur = [c for c in deck if c["center"] == center]
        while len(cur) > want[cat]: setc(cur.pop(), "m_bonus")
        while len(cur) < want[cat]:
            c = next((c for c in reversed(deck) if not ENH(c)), None) or next((c for c in deck if ENH(c) and c["center"] not in ("m_steel", "m_stone")), None)
            if c is None: ok = False; break
            setc(c, center); cur.append(c)
    other = [c for c in deck if ENH(c) and c["center"] not in ("m_steel", "m_stone")]
    n = sum(ENH(c) for c in deck)
    while n > want["enh"]:
        if not other: ok = False; break
        setc(other.pop(), "c_base"); n -= 1
    while n < want["enh"]:
        c = next((c for c in reversed(deck) if not ENH(c)), None)
        if c is None: ok = False; break
        setc(c, "m_bonus"); n += 1
    return ok

def build(spec, s, k, changed, joker_extra=None, plain_cat=None):
    """(Game, info). Hand = the permutation's cards (after-Tarot dicts where changed); deck = pre-Tarot rest + pads, re-centred."""
    d = copy.deepcopy(base)
    hand = []
    for sid in s["ids"]:
        c = copy.deepcopy(changed.get(str(sid)) or POOL[sid]); c["debuff"] = False; c["facing"] = "front"; hand.append(c)
    hid = set(s["ids"])
    rest = [copy.deepcopy(c) for sid, c in POOL.items() if sid not in hid]
    for c in rest: c["debuff"] = False; c["facing"] = "front"
    D = F["deck_cards_remaining"]
    while len(rest) > D:                                  # deck length = Python's deck_cards_remaining
        rest.remove(next(c for c in reversed(rest) if not ENH(c)))
    pads = [board.pad_card(hand[0]) for _ in range(D - len(rest))]; board._new_ids(d, pads)
    deck = rest + pads
    hc = counts(hand)
    want = {cat: F[{"steel": "steel_tally", "stone": "stone_tally", "enh": "enhanced_card_count"}[cat]] - hc[cat] for cat in hc}
    held = {READER[j["center"]] for j in spec["jokers"] if j["center"] in READER}
    infeasible = [cat for cat in ("steel", "stone") if want[cat] < 0 and cat in held]
    if "enh" in held and want["enh"] < 0 and (hc["enh"] >= 16) != (F["enhanced_card_count"] >= 16): infeasible.append("enh")
    want_c = {cat: max(0, v) for cat, v in want.items()}
    want_c["enh"] = max(want_c["enh"], want_c["steel"] + want_c["stone"])
    fixed = fix_deck(deck, want_c) if os.environ.get("S0DV_CONTROL") != "nofix" else True   # control: (iii) pads only
    jokers = copy.deepcopy(spec["jokers"]); board._new_ids(d, jokers)
    for j in jokers: j["added_to_deck"] = True
    rc = {cat: hc[cat] + counts(deck)[cat] for cat in hc}
    if joker_extra:                                       # joker-parameter route: {center: extra'}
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
    """Nearest float e' to e*pc/rc with Rust's arithmetic bit-equal to Python's (steel: 1+e'*rc; stone: e'*rc)."""
    f = (lambda x: 1.0 + x * rc) if kind == "steel" else (lambda x: x * rc)
    target = (1 + e * pc) if kind == "steel" else e * pc
    x0 = e * pc / rc
    cands = [x0]; lo = hi = x0
    for _ in range(64):
        lo = math.nextafter(lo, -math.inf); hi = math.nextafter(hi, math.inf); cands += [hi, lo]
    for x in cands:
        if f(x) == target: return x, x0, f(x0) == target, abs(f(x0) - target)
    return None, x0, f(x0) == target, abs(f(x0) - target)

def compare(g, s):
    ok, ex = 0, None
    for combo, py in zip(s["combos"], s["totals"]):
        rs = g.clone().preview_play(tuple(combo)).total
        if rs == py: ok += 1
        elif ex is None: ex = (combo, py, rs)
    return ok, ex

agg = collections.OrderedDict(); fails = []; t0 = time.perf_counter(); nprev = 0
for ln in lines[1:]:
    spec = canon.from_json_compatible(json.loads(ln))
    key = (spec["tarot"], spec["set"])
    a = agg.setdefault(key, {"valued": 0, "skipped": 0, "boards": 0, "combos": 0, "equal": 0, "inf_boards": 0, "inf_combos": 0,
                             "plain_eq": 0, "naive_eq": 0, "nudge_eq": 0, "ex": None})
    if not spec["valued"]: a["skipped"] += 1; continue
    a["valued"] += 1
    for phase in ("before", "after"):
        changed = spec["changed"] if phase == "after" else {}
        for k, s in enumerate(spec[phase]):
            g, info = build(spec, s, k, changed)
            assert info["fixed"] or info["infeasible"], (key, phase, k, info)
            ok, ex = compare(g, s); n = len(s["combos"]); nprev += n
            if not info["infeasible"]:
                a["boards"] += 1; a["combos"] += n; a["equal"] += ok
                if ex and a["ex"] is None: a["ex"] = (phase, k, ex, info)
                continue
            a["inf_boards"] += 1; a["inf_combos"] += n; a["plain_eq"] += ok
            pcs = {"steel": F["steel_tally"], "stone": F["stone_tally"]}
            naive, nudged, rec = {}, {}, {"key": key, "phase": phase, "k": k, "info": info, "plain": (ok, n, ex)}
            for j in spec["jokers"]:
                cat = READER.get(j["center"])
                if cat in ("steel", "stone") and info["rc"][cat] != pcs[cat]:
                    e = j["ability"]["extra"]
                    x, x0, x0_ok, err = nudge(e, pcs[cat], info["rc"][cat], cat)
                    naive[j["center"]] = x0; nudged[j["center"]] = x
                    rec[cat] = {"pc": pcs[cat], "rc": info["rc"][cat], "extra": e, "naive": x0, "naive_bit_equal_effect": x0_ok,
                                "naive_effect_err": err, "nudged": x}
            g2, _ = board_n = build(spec, s, k, changed, joker_extra=naive)
            ok2, ex2 = compare(g2, s); a["naive_eq"] += ok2; rec["naive"] = (ok2, n, ex2)
            if all(v is not None for v in nudged.values()):
                g3, _ = build(spec, s, k, changed, joker_extra=nudged)
                ok3, ex3 = compare(g3, s); a["nudge_eq"] += ok3; rec["nudge"] = (ok3, n, ex3)
            fails.append(rec)
dt = time.perf_counter() - t0
print(f"control {CONTROL} seed {head['seed']} mode {head['mode']} frozen {F} conv_check {head['conv_check']}")
print(f"{'tarot':14s} {'set':8s} {'valued':>6s} {'skip':>4s} {'boards':>6s} {'combos':>7s} {'equal':>7s} | {'infeas':>6s} {'combos':>6s} {'plain=':>6s} {'naive=':>6s} {'nudge=':>6s}")
for (t, sname), a in agg.items():
    print(f"{t:14s} {sname:8s} {a['valued']:6d} {a['skipped']:4d} {a['boards']:6d} {a['combos']:7d} {a['equal']:7d} | {a['inf_boards']:6d} {a['inf_combos']:6d} {a['plain_eq']:6d} {a['naive_eq']:6d} {a['nudge_eq']:6d}"
          + ("" if a["equal"] == a["combos"] else f"  MISMATCH e.g. {a['ex']}"))
tot = {f: sum(a[f] for a in agg.values()) for f in ("boards", "combos", "equal", "inf_boards", "inf_combos", "plain_eq", "naive_eq", "nudge_eq")}
print("TOTAL", tot)
for r in fails[:400]:
    print("INFEASIBLE", json.dumps(r, default=str))
print(f"previews {nprev}  {dt:.1f}s")
