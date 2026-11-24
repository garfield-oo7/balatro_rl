"""Phase 2 facts probe 7 (feasibility of plan 6.2 Check 2 under a public-only rebuild; Round 24 shop-exit snapshots of
the first 15 copy-2 sidecars, the same 87 states as facts/r_seed.py; disclosed in plan section 12).

For each state, R's `evaluate` (recorded deal and visit, sellable from SellCard(area='jokers'), gate J and Stone from
the Game) and AO v1's target order are computed on:
  raw     - the snapshot as captured;
  public  - round32_capture.split's public paths laid over a fresh Red Deck run's tree (phase shop, next_sort_id
            above every sort id); every other field is the fresh run's default;
  +params - public, plus the game-level parameters copied back from the raw snapshot (game.hand_size, joker_slots,
            consumable_slots, interest_amount, bankrupt_at, probabilities_normal, discount_percent, base_reroll_cost,
            starting_deck_size; round_resets.hands, discards, reroll_cost, blind_ante; current_round
            .reroll_cost_increase);
  +usage  - +params, plus consumeable_usage and game.last_tarot_planet copied back.
Prints match counts against raw only (outcome, chosen pair, passing count, pair means), and import refusals.

    python public_rebuild_probe.py WORKTREE
"""
import copy, glob, gzip, json, sys, collections
sys.path.insert(0, sys.argv[1] + "/scripts")
import replacement_rule as rr, round24_clear as rc24, public_view as pv, joker_order_rule as jor
import round32_capture as cap
from jackdaw.core.game import Game, _from_json
rs = rc24.rs

PARAMS = [("game", k) for k in ("hand_size", "joker_slots", "consumable_slots", "interest_amount", "bankrupt_at",
                                 "probabilities_normal", "discount_percent", "base_reroll_cost", "starting_deck_size")] + \
         [("round_resets", k) for k in ("hands", "discards", "reroll_cost", "blind_ante")] + \
         [("current_round", "reroll_cost_increase")]
USAGE = [("consumeable_usage",), ("game", "last_tarot_planet")]
FRESH = cap.jsonable(Game.new("b_red", 1, "R32P2REBUILD").to_dict())

def rebuild(raw, extra):
    rj = cap.jsonable(raw)
    pub, _ = cap.split(rj)
    d = copy.deepcopy(FRESH)
    for key, v in pub.items():
        cap._put(d, cap._path(key), copy.deepcopy(v))
    for path in extra:
        ok, v = cap._get(rj, path)
        if ok:
            cap._put(d, path, copy.deepcopy(v))
    d["phase"] = rj["phase"]
    sids = [int(c["sort_id"]) for a in d["areas"].values() if isinstance(a, list) for c in a]
    d["sim"]["next_sort_id"] = max(sids) + 1
    return _from_json(d)

def run(d0, deal, visit):
    g = rs.game_from_dict(d0)
    d = g.to_dict()
    sellable = sorted({int(a.card_index) for a in g.legal_actions() if type(a).__name__ == "SellCard" and a.area == "jokers"})
    fr = rr.evaluate(d, sellable=sellable, hidden=pv.gate_j(g), owns_stone=pv.owns_stone(g, list(g.hand)), deal=deal, visit=visit)
    ctx = jor.board_ctx(d)
    board = [jor.classify(c, ctx) for c in d["areas"]["jokers"]]
    reason = jor.noop_reason(board)
    ao = reason or tuple(board[i].sid for i in jor.target(board).perm)
    key = (fr.outcome, fr.row.get("sell_sid"), fr.row.get("buy_sid"), fr.row.get("passing"), fr.row.get("pairs_legal"),
           [round(p["mean_new"], 6) for p in fr.pairs if "mean_new" in p])
    return key, ao

c = collections.Counter()
errs = collections.Counter()
for f in sorted(glob.glob('/home/lostcase/personal_projects/balatro_rl/archive/round24/replay_c2/exits/*.json.gz'))[:15]:
    D = json.load(gzip.open(f))
    for ex in D["exits"]:
        deal, visit = int(D["deal"]), int(ex["visit"])
        base_key, base_ao = run(ex["snapshot"], deal, visit)
        c["states"] += 1
        for name, extra in (("public", []), ("+params", PARAMS), ("+usage", PARAMS + USAGE)):
            try:
                k, ao = run(rebuild(ex["snapshot"], extra), deal, visit)
            except Exception as e:  # noqa: BLE001
                errs[(name, type(e).__name__, str(e)[:90])] += 1
                continue
            c[f"{name}:imported"] += 1
            c[f"{name}:R_equal"] += k == base_key
            c[f"{name}:R_outcome_equal"] += k[0] == base_key[0]
            c[f"{name}:AO_equal"] += ao == base_ao
print(dict(c))
print("refusals:", dict(errs))
