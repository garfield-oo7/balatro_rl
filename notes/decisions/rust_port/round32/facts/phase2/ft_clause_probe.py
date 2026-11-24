"""Phase 2 facts probe 13: sizing amendment A3 item 2's Fortune Teller clause on Round 24 development states ONLY
(archive/round24/replay_{952000,c2,c3}/exits: shop21 Stage B replays, deals 952000-952449, Antes 4-6, rule R once per
exit at k = 0). No Phase 1 production, smoke or fixture state is read.

Part 1 (every exit, no simulation): per ante, R evaluations (exits) with Fortune Teller (FT) or Satellite (SAT) on the
board, FT among the joker offers, and FT in an eligible pair (R's slot, no_offer, gate J and Stone tests, then the
`ineligible` test with the exit's recorded sellable set), i.e. an evaluation where R would run a trial on a board
holding FT.
Part 2 (the exits in any of those sets): R's `evaluate` on
  raw  - the captured snapshot;
  A    - the public part over a fresh run, the 14 game-level fields copied back, consumeable_usage EMPTY and
         last_tarot_planet unset (A3 item 2's initialization);
  B    - A plus the hidden consumeable_usage and last_tarot_planet copied back.
Compares outcome, eligible pair set, chosen pair and next step (trade or stop) between A and B (and A, B vs raw).

    python ft_clause_probe.py WORKTREE
"""
import copy, glob, gzip, json, sys
from collections import Counter, defaultdict
wt = sys.argv[1]
sys.path.insert(0, wt + "/scripts")
import replacement_rule as rr, round24_clear as rc24, public_view as pv
import round32_capture as cap
from jackdaw.core.game import Game, _from_json
rs = rc24.rs
FT, SAT = "j_fortune_teller", "j_satellite"
ROOT = "/home/lostcase/personal_projects/balatro_rl/archive/round24"
PARAMS = [("game", k) for k in ("hand_size", "joker_slots", "consumable_slots", "interest_amount", "bankrupt_at",
                                 "probabilities_normal", "discount_percent", "base_reroll_cost", "starting_deck_size")] + \
         [("round_resets", k) for k in ("hands", "discards", "reroll_cost", "blind_ante")] + \
         [("current_round", "reroll_cost_increase")]
USAGE = [("consumeable_usage",), ("game", "last_tarot_planet")]
FRESH = cap.jsonable(Game.new("b_red", 1, "R32P2FT").to_dict())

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

def ft_trial(d, sellable, hidden, owns_stone):
    """R would run a trial on a board holding FT: R reaches its pairs and some eligible pair buys FT."""
    jk, g = d["areas"]["jokers"], d["game"]
    if len(jk) < int(g.get("joker_slots", 5)) or hidden:
        return False
    offers = [c for c in d["areas"]["shop_jokers"] if rr.is_joker_offer(c)]
    if not offers or (owns_stone and any(rr.key_of(j) in pv.STONE_SUPPRESS for j in jk)):
        return False
    elig = [(i, c) for i in sorted(int(x) for x in sellable) for c in offers
            if not rr.ohr.is_negative(c) and rr.ineligible(d, i, c, owns_stone, rr.CONFIG) == ""]
    return any(rr.key_of(c) == FT for _, c in elig)

def run(d0, deal, visit):
    g = rs.game_from_dict(d0)
    d = g.to_dict()
    sellable = sorted({int(a.card_index) for a in g.legal_actions() if type(a).__name__ == "SellCard" and a.area == "jokers"})
    fr = rr.evaluate(d, sellable=sellable, hidden=pv.gate_j(g), owns_stone=pv.owns_stone(g, list(g.hand)), deal=deal, visit=visit)
    pairs = sorted((p["sell_sid"], p["buy_sid"]) for p in fr.pairs)
    stats = {(p["sell_key"], p["buy_key"]): (round(p.get("mean_new", float("nan")), 4), p.get("status")) for p in fr.pairs}
    return {"outcome": fr.outcome, "pairs": pairs, "choice": (fr.row.get("sell_sid"), fr.row.get("buy_sid")) if fr.outcome == "swap" else None,
            "next": "trade" if fr.outcome == "swap" else "stop", "stats": stats, "m_old": fr.row.get("mean_old")}

c1 = defaultdict(Counter)
todo = []
for src in ("replay_952000", "replay_c2", "replay_c3"):
    for f in sorted(glob.glob(f"{ROOT}/{src}/exits/*.json.gz")):
        D = json.load(gzip.open(f))
        for ex in D["exits"]:
            d = ex["snapshot"]
            ante = int(d["round_resets"]["ante"])
            keys = [rr.key_of(j) for j in d["areas"]["jokers"]]
            offers = [rr.key_of(c) for c in d["areas"]["shop_jokers"]]
            flags = {"ft_board": FT in keys, "sat_board": SAT in keys, "ft_offer": FT in offers,
                     "ft_trial": ft_trial(d, ex["sellable"], ex["hidden"], ex["owns_stone"])}
            flags["any_clause"] = flags["ft_board"] or flags["sat_board"] or flags["ft_trial"]
            c1[ante]["evaluations"] += 1
            for k, v in flags.items():
                c1[ante][k] += v
            if flags["any_clause"]:
                todo.append((src, int(D["deal"]), int(ex["visit"]), ante, flags, d))
tot = Counter()
for a in sorted(c1):
    print("ante", a, dict(c1[a]))
    tot.update(c1[a])
print("all antes", dict(tot))

c2 = Counter()
for src, deal, visit, ante, flags, d in todo:
    raw = run(d, deal, visit)
    A = run(rebuild(d, PARAMS), deal, visit)
    B = run(rebuild(d, PARAMS + USAGE), deal, visit)
    tags = [k for k in ("ft_board", "sat_board", "ft_trial") if flags[k]]
    for t in tags + ["all"]:
        c2[f"{t}:n"] += 1
        for f_ in ("outcome", "pairs", "choice", "next"):
            c2[f"{t}:A!=B:{f_}"] += A[f_] != B[f_]
            c2[f"{t}:A!=raw:{f_}"] += A[f_] != raw[f_]
            c2[f"{t}:B!=raw:{f_}"] += B[f_] != raw[f_]
        c2[f"{t}:A!=B:stats"] += A["stats"] != B["stats"]
    if A["stats"] != B["stats"] or A["outcome"] != B["outcome"]:
        tarots = ((d.get("consumeable_usage") or {}).get("totals") or {}).get("tarot", 0)
        print("  differs:", src, deal, visit, "ante", ante, tags, "tarots used", tarots, "| A", A["outcome"], A["choice"],
              "m_old", A["m_old"], "| B", B["outcome"], B["choice"], "m_old", B["m_old"])
        for k in sorted(set(A["stats"]) | set(B["stats"])):
            if A["stats"].get(k) != B["stats"].get(k):
                print("     pair", k, "A", A["stats"].get(k), "B", B["stats"].get(k))
print({k: v for k, v in sorted(c2.items())})

# Part 3 (no simulation): among the clause's exits, how many reached R's estimator in the recorded replay
# (r_row.current_attempt) and how many had a Tarot used before (consumeable_usage.totals.tarot > 0), by flag.
c3 = Counter()
for src, deal, visit, ante, flags, d in todo:
    pass
for src in ("replay_952000", "replay_c2", "replay_c3"):
    for f in sorted(glob.glob(f"{ROOT}/{src}/exits/*.json.gz")):
        D = json.load(gzip.open(f))
        for ex in D["exits"]:
            d = ex["snapshot"]
            keys = [rr.key_of(j) for j in d["areas"]["jokers"]]
            tar = (((d.get("consumeable_usage") or {}).get("totals") or {}).get("tarot") or 0) > 0
            att = bool((ex.get("r_row") or {}).get("current_attempt"))
            for name, on in (("ft_board", FT in keys), ("sat_board", SAT in keys),
                             ("ft_trial", ft_trial(d, ex["sellable"], ex["hidden"], ex["owns_stone"]))):
                if on:
                    c3[f"{name}:n"] += 1
                    c3[f"{name}:estimator"] += att
                    c3[f"{name}:tarot_used"] += tar
                    c3[f"{name}:estimator_and_tarot_used"] += att and tar
print("part 3:", dict(sorted(c3.items())))

# Part 4 (no simulation): game-level rate, the share of Round 24 games (copy x deal) with at least one clause exit,
# and the mean number of R evaluations (exits) per game.
games, hit = 0, 0
for src in ("replay_952000", "replay_c2", "replay_c3"):
    for f in sorted(glob.glob(f"{ROOT}/{src}/exits/*.json.gz")):
        D = json.load(gzip.open(f))
        games += 1
        hit += any(FT in [rr.key_of(j) for j in ex["snapshot"]["areas"]["jokers"]] or
                   SAT in [rr.key_of(j) for j in ex["snapshot"]["areas"]["jokers"]] or
                   ft_trial(ex["snapshot"], ex["sellable"], ex["hidden"], ex["owns_stone"]) for ex in D["exits"])
print("part 4: games", games, "with a clause exit", hit)
