"""Phase 2 follow-up probe 12: one continuation on a public-only rebuild (disclosed smoke game, copy 1 of 980607, fix C
capture). A late kind c shop-exit state is rebuilt from its PUBLIC part only, over a fresh Red Deck run, with the M8
derivations below. The same chain runs on the hidden-reassembled state of the same record. Both get the same fresh
RNG and the same deck order (the public part's sorted deck), so a difference comes only from hidden fields.

Chain: NextRound, SelectBlind, the next blind under round24_clear.policy_step (preview-best play), CashOut, one shop
(S32-like: buy the first affordable joker while a joker slot is free), NextRound, then check SelectBlind is legal.

Derivations (jackdaw-core cards.rs:94-135 add_to_deck, shop.rs:166-167, flow.rs:86-100, tags_probe.out):
  game.round = next-blind ordinal (1-24) - 1; first_shop_buffoon = True; hands_played = sum of hands[*].played;
  hand_size = 8 + sum(ability.h_size) + Turtle Bean / Troubadour extra.h_size - Stuntman extra.h_size;
  joker_slots = 5 + Negative jokers; consumable_slots = 2 + Negative consumables;
  bankrupt_at = -sum(Credit Card extra); interest_amount = 1 + sum(To the Moon extra);
  probabilities_normal = 2 ** (Oops! All 6s held); round_resets.hands = 4 + Troubadour extra.h_plays;
  round_resets.discards = fresh default + sum(ability.d_size); round_resets.blind_ante = ante;
  current_round.voucher = shelf voucher key or None; reroll_cost_increase = reroll_cost - round_resets.reroll_cost
  (no free reroll; else 0); sets.used_jokers = pool-read keys of visible cards; everything else the fresh default
  (unused_discards 0, last_hand_played None, current_round.hands_played 0, consumeable_usage empty, targets fresh).

    python continuation_probe.py WORKTREE SMOKE_CAPTURE_DIR [ANTE]
"""
import copy, gzip, json, sys
sys.path.insert(0, sys.argv[1] + "/scripts")
import round32_capture as rc
import round32_rules as rr
import round24_clear as r24
from jackdaw.core.game import Game, _from_json
from jackdaw.engine.actions import BuyCard, CashOut, NextRound, SelectBlind, PlayHand, Discard

cap = sys.argv[2]
want_ante = int(sys.argv[3]) if len(sys.argv) > 3 else 6
name = "shop13c_s1+ov2_980607.json.gz"
pub = json.load(gzip.open(f"{cap}/public/{name}"))
hid = json.load(gzip.open(f"{cap}/hidden/{name}"))
recs = json.load(gzip.open(f"{cap}/records/{name}"))
row = next(r for r in recs["decisions"] if r["kind"] == "c" and r["ante"] == want_ante)
p, h = rc.record_state(pub, hid, row["public_ref"])
orig = rc.reassemble(p, h)
SEED = "R32P2CONT"
FRESH = rc.jsonable(Game.new("b_red", 1, SEED).to_dict())
POOL_SETS = {"Joker", "Tarot", "Planet", "Spectral", "Voucher"}

def ex(c, k):
    e = (c.get("ability") or {}).get("extra")
    return float(e.get(k, 0)) if isinstance(e, dict) else 0.0

def derive(p):
    d = copy.deepcopy(FRESH)
    for key, v in p.items():
        rc._put(d, rc._path(key), copy.deepcopy(v))
    d["phase"] = "shop"
    jk = p.get("areas/jokers") or []
    cons = p.get("areas/consumables") or []
    nb, _ = rc.next_blind_of({"round_resets": {"ante": p["round_resets/ante"], "blind_states": p["round_resets/blind_states"]}})
    g, rres, cr = d["game"], d["round_resets"], d["current_round"]
    g["round"] = nb - 1
    g["first_shop_buffoon"] = True
    g["hands_played"] = sum(int(x["played"]) for x in p["hands"].values())
    hs = 8 + sum(float((c.get("ability") or {}).get("h_size") or 0) for c in jk)
    for c in jk:
        k = c.get("center")
        hs += ex(c, "h_size") if k in ("j_turtle_bean", "j_troubadour") else (-ex(c, "h_size") if k == "j_stuntman" else 0)
    g["hand_size"] = hs
    neg = lambda c: (c.get("edition") or {}).get("type") == "negative" or (c.get("edition") or {}).get("kind") == "negative" \
        or "negative" in json.dumps(c.get("edition") or "")
    g["joker_slots"] = 5 + sum(1 for c in jk if neg(c))
    g["consumable_slots"] = 2 + sum(1 for c in cons if neg(c))
    g["bankrupt_at"] = -sum(float((c.get("ability") or {}).get("extra") or 0) for c in jk if c.get("center") == "j_credit_card")
    g["interest_amount"] = 1 + sum(float((c.get("ability") or {}).get("extra") or 0) for c in jk if c.get("center") == "j_to_the_moon")
    g["probabilities_normal"] = 2.0 ** sum(1 for c in jk if c.get("center") == "j_oops")
    rres["hands"] = 4 + sum(ex(c, "h_plays") for c in jk if c.get("center") == "j_troubadour")
    rres["discards"] = FRESH["round_resets"]["discards"] + sum(float((c.get("ability") or {}).get("d_size") or 0) for c in jk)
    rres["blind_ante"] = p["round_resets/ante"]
    sv = p.get("areas/shop_vouchers") or []
    cr["voucher"] = sv[0]["center"] if sv else None
    free = int(p.get("current_round/free_rerolls") or 0)
    cr["reroll_cost_increase"] = 0 if free else int(p["current_round/reroll_cost"]) - int(rres["reroll_cost"])
    vis = set()
    for k in ("areas/jokers", "areas/consumables", "areas/shop_jokers", "areas/shop_booster", "areas/shop_vouchers", "areas/pack_cards"):
        vis |= {c["center"] for c in p.get(k) or [] if rr.card_set(c["center"]) in POOL_SETS}
    d["sets"]["used_jokers"] = sorted(vis)
    sids = [int(c["sort_id"]) for a in d["areas"].values() if isinstance(a, list) for c in a]
    d["sim"]["next_sort_id"] = max(sids) + 1
    return d

R = derive(p)
CHECK = ["game/round", "game/first_shop_buffoon", "game/hands_played", "game/unused_discards", "game/last_hand_played",
         "game/hand_size", "game/joker_slots", "game/consumable_slots", "game/bankrupt_at", "game/interest_amount",
         "game/probabilities_normal", "round_resets/hands", "round_resets/discards", "round_resets/blind_ante",
         "round_resets/reroll_cost", "current_round/voucher", "current_round/reroll_cost_increase",
         "current_round/hands_played", "current_round/most_played_poker_hand", "sets/used_jokers"]
print("state: ante", row["ante"], "kind", row["kind"], "next cell", row["next_cell"], "jokers", len(p["areas/jokers"]))
print("derived == hidden:", {k: rc._get(R, rc._path(k))[1] == rc._get(orig, rc._path(k))[1] for k in CHECK})

H = copy.deepcopy(orig)
for d in (R, H):
    d["rng"] = copy.deepcopy(FRESH["rng"])
    d["run"] = dict(d["run"], seed=SEED)
    d["areas"]["deck"] = copy.deepcopy(p["areas/deck"])

def look(g):
    d = g.to_dict()
    return {"phase": d["phase"], "dollars": d["game"]["dollars"], "round": d["game"]["round"],
            "hand_n": len(d["areas"]["hand"]), "hands_left": d["current_round"]["hands_left"],
            "discards_left": d["current_round"]["discards_left"], "jokers": len(d["areas"]["jokers"]),
            "boosters": [c["center"] for c in d["areas"].get("shop_booster") or []],
            "vouchers": [c["center"] for c in d["areas"].get("shop_vouchers") or []],
            "shop_jokers": [c["center"] for c in d["areas"].get("shop_jokers") or []],
            "blind": (d.get("blind") or {}).get("key"), "first_shop_buffoon": d["game"]["first_shop_buffoon"]}

def chain(d0, tag):
    log, g = [], Game.from_dict(_from_json(d0))
    def act(a, label):
        try:
            g.step(a)
            log.append((label, True, look(g)))
            return True
        except Exception as e:  # noqa: BLE001
            log.append((label, False, str(e)[:120]))
            return False
    if not act(NextRound(), "NextRound") or not act(SelectBlind(), "SelectBlind"):
        return log
    for t in range(60):
        e = g.to_dict()
        if e["phase"] != "selecting_hand":
            break
        kind, idx = r24.policy_step(g, e, f"{tag}/P{t}")
        if not act(PlayHand(card_indices=idx) if kind == "play" else Discard(card_indices=idx), f"{kind}{t}"):
            return log
    if g.to_dict()["phase"] != "round_eval":
        log.append(("blind not cleared", False, g.to_dict()["phase"]))
        return log
    if not act(CashOut(), "CashOut"):
        return log
    while True:
        d = g.to_dict()
        if len(d["areas"]["jokers"]) >= int(d["game"]["joker_slots"]):
            break
        k = next((k for k, c in enumerate(d["areas"]["shop_jokers"]) if str(c["center"]).startswith("j_")
                  and int(c["costs"]["cost"]) <= int(d["game"]["dollars"])), None)
        if k is None or not act(BuyCard(shop_index=k), f"BuyCard{k}"):
            break
    if act(NextRound(), "NextRound2"):
        log.append(("SelectBlind legal", any(type(a).__name__ == "SelectBlind" for a in g.legal_actions()), ""))
    return log

LR, LH = chain(R, "R"), chain(H, "R")
print("rebuilt steps legal:", all(ok for _, ok, _ in LR), "steps", len(LR), "| hidden steps legal:", all(ok for _, ok, _ in LH), "steps", len(LH))
for (a, oka, xa), (b, okb, xb) in zip(LR, LH):
    if a != b or xa != xb:
        diff = {k: (xa.get(k), xb.get(k)) for k in xa if isinstance(xa, dict) and isinstance(xb, dict) and xa.get(k) != xb.get(k)} \
            if isinstance(xa, dict) and isinstance(xb, dict) else (xa, xb)
        print(f"  step {a} / {b}: rebuilt vs hidden differ: {diff}")
print("rebuilt step labels:", [l for l, _, _ in LR])
print("last rebuilt step:", LR[-1][0], LR[-1][1], "| last hidden step:", LH[-1][0], LH[-1][1])
for label, ok, x in LR:
    if label in ("SelectBlind", "CashOut", "NextRound2"):
        print("  rebuilt", label, x if isinstance(x, dict) else ok)
