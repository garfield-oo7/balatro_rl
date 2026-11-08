"""Stage 0 (iv) deck_value round 2 PROTOTYPE, Rust 0.2.3 side: rebuild every permutation of a dv2_py dump as a pad-route
board (as dv_rs.py: hand = the permutation's cards, deck = rest + pads re-centred to Python's frozen counts) and compare
every combo total. After-Tarot boards that the pads cannot make exact (hand count rc > frozen pc for a held reader) run
three ways: plain, joker-parameter naive (Steel/Stone `extra' = extra*pc/rc`; License `extra' = 1` when Python's frozen
count is below 16 and Rust's tally is not), and nudged (nearest float extra' whose effect is bit-equal to Python's).
One row per (pc, size). Usage: dv2_rs.py DUMP.jsonl"""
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

t0 = time.perf_counter()
print("case pc size added | before combos/equal | after combos | rc | plain= | naive= naive_effect_bit_equal | nudge= | first naive miss (perm, combo, py, rs)")
TOT = {"before": [0, 0], "after_feasible": [0, 0], "inf": [0, 0, 0, 0, 0]}
for ln in open(sys.argv[1]):
    spec = canon.from_json_compatible(json.loads(ln))
    spec["_base"] = spec["base"]; spec["_pool"] = {c["sort_id"]: c for a in ("deck", "hand", "discard") for c in spec["base"]["areas"][a]}
    F = spec["frozen"]
    bc = be = 0
    for k, s in enumerate(spec["before"]):
        g, info = build(spec, s, k, {})
        assert info["fixed"] and not info["infeasible"], info
        ok, ex = compare(g, s); bc += len(s["combos"]); be += ok
    TOT["before"][0] += bc; TOT["before"][1] += be
    ac = pl = nv = nd = fc = fe = 0; rcs = set(); naive_bit = set(); first = None; nud_ok = True
    for k, s in enumerate(spec["after"]):
        g, info = build(spec, s, k, spec["changed"])
        assert info["fixed"] or info["infeasible"], info
        ok, ex = compare(g, s); n = len(s["combos"])
        if not info["infeasible"]:
            fc += n; fe += ok; continue
        ac += n; pl += ok
        naive, nudged = {}, {}
        for j in spec["jokers"]:
            cat = READER.get(j["center"])
            if cat in ("steel", "stone") and info["rc"][cat] != F[FK[cat]]:
                x, x0, x0_ok = nudge(j["ability"]["extra"], F[FK[cat]], info["rc"][cat], cat)
                naive[j["center"]] = x0; nudged[j["center"]] = x; naive_bit.add(x0_ok); rcs.add(info["rc"][cat])
            if cat == "enh" and "enh" in info["infeasible"]:
                naive[j["center"]] = 1.0; nudged[j["center"]] = 1.0; naive_bit.add(True); rcs.add(info["rc"]["enh"])
        g2, _ = build(spec, s, k, spec["changed"], joker_extra=naive)
        ok2, ex2 = compare(g2, s); nv += ok2
        if ex2 and first is None: first = (k, ex2)
        if all(v is not None for v in nudged.values()):
            g3, _ = build(spec, s, k, spec["changed"], joker_extra=nudged)
            ok3, _ = compare(g3, s); nd += ok3
        else:
            nud_ok = False
    TOT["after_feasible"][0] += fc; TOT["after_feasible"][1] += fe
    for i, v in enumerate((ac, pl, nv, nd if nud_ok else 0, 0)): TOT["inf"][i] += v
    print(f"{spec['case']} {spec['pc']} {spec['size']} {spec['added']} | {bc}/{be} | {ac} (+{fc}/{fe} feasible) | {sorted(rcs)} | {pl} | {nv} {sorted(naive_bit)} | "
          f"{nd if nud_ok else 'n/a'} | {first}", flush=True)
print("TOTAL", TOT, f"{time.perf_counter() - t0:.1f}s")
