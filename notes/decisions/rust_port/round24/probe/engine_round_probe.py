"""Round 24 probe (no panel games): can a shop snapshot be sanitized, stepped into its next blind by the engine, and
played out with a dealt hand that depends only on our seed? Made-up deals PROBE*, scratch only."""
import collections, copy, json, sys, time
sys.path.insert(0, "scripts")
from jackdaw.core import Game
import rust_score as rs
import replacement_rule as rao

def kinds(g): return collections.Counter(type(a).__name__ for a in g.legal_actions())
def act(g, name, pick=lambda xs: xs[0]):
    xs = [a for a in g.legal_actions() if type(a).__name__ == name]
    g.step(pick(xs)); return g

def to_shop(seed, n_shops):
    """Play a made-up deal with a dumb policy (best 5-card preview) until the n-th shop."""
    g = Game.new(seed=seed); shops = 0
    for _ in range(3000):
        d = g.to_dict(); ph = d["phase"]
        if ph == "game_over": return None
        k = kinds(g)
        if ph == "shop":
            shops += 1
            if shops == n_shops: return g
            act(g, "NextRound"); continue
        if "SelectBlind" in k: act(g, "SelectBlind"); continue
        if "PlayHand" in k:
            import itertools
            from jackdaw.engine.actions import PlayHand
            n = len(d["areas"]["hand"])
            cs = [c for k in range(1, 6) for c in itertools.combinations(range(n), k)]
            best = max(cs, key=lambda c: int(g.preview_play(c).total))
            g.step(PlayHand(card_indices=best)); continue
        if "CashOut" in k: act(g, "CashOut"); continue
        # anything else (packs): first legal non-buy action, prefer skip
        xs = g.legal_actions(); names = [type(a).__name__ for a in xs]
        g.step(xs[names.index("SkipPack")] if "SkipPack" in names else xs[0])
        if d["phase"] == "game_over": return None
    return None

g = None
for s in ("PROBE1", "PROBE2", "PROBE3", "PROBE4"):
    g = to_shop(s, 2)
    if g is not None: break
d = g.to_dict()
print("shop at ante", d["round_resets"]["ante"], "blind_states", d["round_resets"]["blind_states"], "choices", d["round_resets"]["blind_choices"])
print("legal kinds at shop:", dict(kinds(g)))
print("top-level keys:", sorted(d.keys())); print("rng keys:", list((d.get("rng") or {}).keys())[:10])

def sanitized(d, seed, perm_seed):
    s = copy.deepcopy(d)
    pool = rao.pool_of(s)                                    # deck+hand+discard scrubbed, sorted public order
    import numpy as np
    rng = np.random.default_rng(perm_seed)
    s["areas"]["deck"] = [pool[i] for i in rng.permutation(len(pool))]
    s["rng"] = rs.fresh_rng(seed); s["run"] = dict(s["run"], seed=seed)
    return s

def enter(s):
    g2 = Game.from_dict(s); act(g2, "NextRound")
    pass  # print("  after NextRound phase", g2.to_dict()["phase"], dict(kinds(g2)))
    act(g2, "SelectBlind"); return g2

for label, perm, seed in (("A", 1, "R24A"), ("B: same seeds, raw deck reversed first", 1, "R24A"), ("C: other perm seed", 2, "R24A"), ("D: other rng seed", 1, "R24B")):
    dd = copy.deepcopy(d)
    if label.startswith("B"): dd["areas"]["deck"] = dd["areas"]["deck"][::-1]
    t = time.perf_counter(); g2 = enter(sanitized(dd, seed, perm)); e = g2.to_dict()
    hand = [(c["base"]["value"], c["base"]["suit"]) for c in e["areas"]["hand"]]
    print(label, "| phase", e["phase"], "blind", e["blind"].get("key", e["blind"].get("name")), "chips", e["blind"].get("chips"),
          "hands", e["current_round"]["hands_left"], "discards", e["current_round"]["discards_left"], "| hand", hand, f"| {time.perf_counter()-t:.3f}s")

print("\n# boss entry resources when the shop after Big leads to a resource boss")
for boss in ("bl_needle", "bl_water", "bl_wall", "bl_small_check"):
    dd = copy.deepcopy(d)
    if boss != "bl_small_check": dd["round_resets"]["blind_choices"]["Boss"] = boss
    try:
        e = enter(sanitized(dd, "R24A", 1)).to_dict()
        print(boss, "blind", e["blind"].get("key"), "chips", e["blind"].get("chips"), "hands", e["current_round"]["hands_left"], "discards", e["current_round"]["discards_left"])
    except Exception as ex:
        print(boss, "ERR", repr(ex)[:200])

print("\n# full round with the simple policy, timing")
import itertools
from jackdaw.engine.actions import PlayHand, Discard
def play_round(g):
    """Simple public policy: play the best preview when it clears or no discard helps; else discard the cards outside
    the best combo (at most 5, lowest rank first). Returns (cleared, chips, plays, discards, previews)."""
    nprev = plays = discs = 0
    while True:
        e = g.to_dict()
        if e["phase"] != "selecting_hand":
            return e["phase"], e["game"]["chips"], plays, discs, nprev
        n = len(e["areas"]["hand"]); cr = e["current_round"]
        need = e["blind"]["chips"] - e["game"]["chips"]
        cs = [c for k in range(1, 6) for c in itertools.combinations(range(n), k)]
        tot = [int(g.preview_play(c).total) for c in cs]; nprev += len(cs)
        bi = max(range(len(cs)), key=lambda i: (tot[i], -len(cs[i])))
        if tot[bi] >= need or cr["discards_left"] == 0 or tot[bi] * cr["hands_left"] >= need:
            g.step(PlayHand(card_indices=cs[bi])); plays += 1
        else:
            rest = sorted((i for i in range(n) if i not in cs[bi]), key=lambda i: e["areas"]["hand"][i]["base"]["id"])[:5]
            if not rest:
                g.step(PlayHand(card_indices=cs[bi])); plays += 1
            else:
                g.step(Discard(card_indices=tuple(rest))); discs += 1
for boss in ("bl_manacle", "bl_needle", "bl_water", "bl_wall"):
    res = []; t = time.perf_counter()
    for k in range(16):
        dd = copy.deepcopy(d); dd["round_resets"]["blind_choices"]["Boss"] = boss
        g2 = Game.from_dict(sanitized(dd, f"R24S{k}", 1)); act(g2, "NextRound"); act(g2, "SelectBlind")
        res.append(play_round(g2))
    dt = (time.perf_counter() - t) / 16
    print(boss, "outcomes", collections.Counter(r[0] for r in res), "mean plays", sum(r[2] for r in res)/16, "discards", sum(r[3] for r in res)/16,
          "previews/round", sum(r[4] for r in res)/16, f"{dt:.3f}s per round")
