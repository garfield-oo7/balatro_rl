"""Phase 2 facts probe 2 (read-only; the fix C smoke capture of copy 1 of 980607, a game disclosed in
disclosure_addendum.md item 1). No game is played; at most a few recorded engine steps are re-stepped from fixtures.

(a) which hidden snapshot fields change within one game (counts of distinct values per path);
(b) the private fixtures: does Game.from_dict(snapshot) give the recorded pre_hash, and does re-stepping the recorded
    helper actions as engine actions (Reroll, SellCard, BuyCard by sort id) give each recorded hash_after;
(c) a naive public-only rebuild of one kind c record: public paths over a fresh run's hidden tree; does it import.

    python smoke_probe.py WORKTREE SMOKE_CAPTURE_DIR
"""
import copy, glob, gzip, json, sys
from collections import defaultdict
sys.path.insert(0, sys.argv[1] + "/scripts")
import round32_capture as rc
from jackdaw.core.game import Game, _from_json
from jackdaw.engine.actions import BuyCard, Reroll, SellCard

cap = sys.argv[2]
name = "shop13c_s1+ov2_980607.json.gz"
pub = json.load(gzip.open(f"{cap}/public/{name}"))
hid = json.load(gzip.open(f"{cap}/hidden/{name}"))
recs = json.load(gzip.open(f"{cap}/records/{name}"))

# (a)
vals = defaultdict(set)
for i in range(len(pub["records"])):
    p, h = rc.record_state(pub, hid, i)
    tree = h["tree"]
    for top, v in tree.items():
        if isinstance(v, dict):
            for k, x in v.items():
                vals[f"{top}/{k}"].add(rc.canon(x))
        else:
            vals[top].add(rc.canon(v))
print("records", len(pub["records"]))
print("hidden paths constant within the game:", sorted(k for k, s in vals.items() if len(s) == 1))
print("hidden paths that change (distinct values):", {k: len(s) for k, s in sorted(vals.items()) if len(s) > 1})
SHOW = ("game/hand_size", "game/joker_slots", "game/consumable_slots", "game/probabilities_normal",
        "game/bankrupt_at", "game/discount_percent", "game/interest_amount", "game/base_reroll_cost",
        "game/shop_joker_max", "game/ecto_minus", "round_resets/hands", "round_resets/discards",
        "round_resets/reroll_cost", "current_round/reroll_cost_increase", "game/edition_rate", "game/pack_size")
for k in SHOW:
    print(" ", k, sorted(vals.get(k, []))[:6])

# (b)
fx = json.load(gzip.open(f"{cap}/fixtures/{name}"))
fx = fx if isinstance(fx, list) else fx.get("fixtures", fx)
pre_ok = steps_ok = steps = 0
for x in fx:
    g = Game.from_dict(_from_json(x["snapshot"]))
    pre_ok += g.state_hash() == x["pre_hash"]
    for h in x["helper_trace"]:
        t = int(h["type"])
        if t == rc.REROLL:
            a = Reroll()
        elif t == rc.SELL_JOKER:
            a = SellCard(area="jokers", card_index=int(h["entity"]))
        elif t == rc.BUY:
            k = next(k for k, c in enumerate(g.shop_jokers) if int(c.sort_id) == int(h["entity_sid"]))
            a = BuyCard(shop_index=k)
        else:
            raise SystemExit(f"unexpected helper type {t}")
        g.step(a)
        steps += 1
        steps_ok += g.state_hash() == h["hash_after"]
print(f"fixtures {len(fx)}: from_dict pre_hash equal {pre_ok}; helper steps {steps}, post-step hashes equal {steps_ok}")

# (c)
i = next(i for i, r in enumerate(recs["decisions"]) if r["kind"] == "c")
p, h = rc.record_state(pub, hid, recs["decisions"][i]["public_ref"])
fresh = Game.new("b_red", 1, "R32P2PROBE").to_dict()
d = rc.jsonable(fresh)
for key, v in p.items():
    rc._put(d, rc._path(key), copy.deepcopy(v))
d["phase"] = "shop"
sids = [int(c["sort_id"]) for a in d["areas"].values() if isinstance(a, list) for c in a]
d["sim"]["next_sort_id"] = max(sids) + 1
for attempt in range(1, 4):
    try:
        g = Game.from_dict(_from_json(d))
        print(f"(c) naive rebuild attempt {attempt}: imported; legal action types",
              sorted({type(a).__name__ for a in g.legal_actions()}))
        break
    except Exception as e:  # noqa: BLE001
        msg = str(e)
        print(f"(c) naive rebuild attempt {attempt}: refused: {msg[:220]}")
        break

# (d) every hidden path (two levels) whose value differs from the fresh run's in every record of the game (constant but
# not the default), and the count of hidden paths that differ in at least one record
F = rc.jsonable(Game.new("b_red", 1, "R32P2PROBE").to_dict())
always, ever = None, set()
for i in range(len(pub["records"])):
    _, h = rc.record_state(pub, hid, i)
    diff = set()
    for top, v in h["tree"].items():
        subs = [(top, s) for s in v] if isinstance(v, dict) else [(top,)]
        for p in subs:
            if rc.canon(rc._get(h["tree"], p)[1]) != rc.canon(rc._get(F, p)[1]):
                diff.add("/".join(p))
    ever |= diff
    always = diff if always is None else always & diff
print("(d) hidden paths differing from a fresh run in every record:", sorted(always))
print("(d) hidden paths differing in at least one record:", len(ever))
