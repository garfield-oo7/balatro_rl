"""Copied from deckvalue/dv_py.py (HEAD 934463e) for readers/: only the main/pack TAROTS list differs.
Stage 0 (iv) PROTOTYPE, Python side: shop C3 `DeckValuation._score` boards (before and after a Tarot) on a non-panel
walk shop state, with per-permutation per-combo totals. Asserts the dumped per-permutation bests equal `_score`.

Usage: dv_py.py WALK.jsonl OUT.jsonl MODE [N_HANDS]
MODE: main  - synthetic edits (2 Steel, 2 Stone, enhanced to 16, 6 cards destroyed), 7 joker sets x 8 Tarots
      pack  - main plus 8 deck cards moved to the hand (an opened-pack state: deck_cards_remaining < pool)
      fail_steel_<pc> / fail_stone_<pc> - exactly pc Steel (Stone) cards in the pool, Steel (Stone) Joker held,
             The Chariot (The Tower) on a non-category card, perms forced to hold the target and every category card.
Line 1: {"base": converted snapshot, "seed", "mode", "frozen": Python's view counts, "conv_check"}; then one line per board."""
import copy, dataclasses, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "upstream_0ca1802"), os.path.expanduser("~/.t3/worktrees/balatro_rl/pre-rust-port/scripts")]
import convert, canon, pure_score
import scripted_shop as S
import deck_value as DV
from hand_features import structural_combos
from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter
from jackdaw.engine.game import step as py_step
from jackdaw.engine import actions as A
from jackdaw.engine.card_factory import create_joker

walk, out_path, mode = sys.argv[1], sys.argv[2], sys.argv[3]
n_hands = int(sys.argv[4]) if len(sys.argv) > 4 else 16
rows = [json.loads(l) for l in open(walk)]
seed = int(rows[0]["snap"]["run"]["seed"])
assert not (100000 <= seed <= 100299 or 200000 <= seed <= 200029)
env = BalatroGymnasiumEnv(adapter_factory=DirectAdapter); env.reset(seed=seed); gs = env._inner._adapter._gs
for r in rows:
    if str(gs["phase"]) == "shop": break
    name, *vals = r["action"]; cls = getattr(A, name)
    gs = py_step(gs, cls(**{f.name: (tuple(v) if isinstance(v, list) else v) for f, v in zip(dataclasses.fields(cls), vals)}))
assert str(gs["phase"]) == "shop"
raw = gs
print("live shop state: deck", len(raw["deck"]), "hand", len(raw.get("hand") or []), "discard", len(raw.get("discard_pile") or []),
      "jokers", [j.center_key for j in raw.get("jokers") or []], "hand_size", raw.get("hand_size"), "sds", raw.get("starting_deck_size"))
deck = raw["deck"]
CAT = lambda c: c.center_key
pre_enh = [CAT(c) for c in deck if CAT(c) not in ("", "c_base")]
assert not pre_enh, pre_enh                      # the walks' first shop has no enhanced cards; the edits set every count

def J(key):
    return create_joker(key, None)

FAIL = None
if mode in ("main", "pack"):
    for c in deck[0:2]: c.set_ability("m_steel")
    for c in deck[2:4]: c.set_ability("m_stone")
    for i, c in enumerate(deck[4:16]): c.set_ability(("m_bonus", "m_mult", "m_wild")[i % 3])
    del deck[40:46]                                # Erosion: 6 below the starting size
    if mode == "pack":
        for _ in range(8): raw["hand"].append(deck.pop())   # an opened-pack state: 8 cards dealt
    SETS = {"none": [], "steel": ["j_steel_joker"], "stone": ["j_stone"], "license": ["j_drivers_license"],
            "blue": ["j_blue_joker"], "erosion": ["j_erosion"],
            "combo": ["j_steel_joker", "j_stone", "j_blue_joker", "j_erosion"]}
    TAROTS = ["c_magician", "c_lovers", "c_justice", "c_heirophant", "c_devil", "c_moon", "c_sun", "c_world"]   # readers/: the 8 kinds deckvalue/ did not run (Opus r1 objection 3)
else:
    _, cat, pc = mode.split("_"); pc = int(pc)
    ench = {"steel": "m_steel", "stone": "m_stone"}[cat]
    for c in deck[0:pc]: c.set_ability(ench)
    SETS = {cat: [{"steel": "j_steel_joker", "stone": "j_stone"}[cat]]}
    TAROTS = [{"steel": "c_chariot", "stone": "c_tower"}[cat]]
    FAIL = (cat, ench, pc)

base_snap = convert.py_state_to_snapshot(raw)
out = open(out_path, "w")
view0 = pure_score.scoring_view(raw)
frozen = {k: view0[k] for k in ("deck_cards_remaining", "playing_cards_count", "steel_tally", "stone_tally", "enhanced_card_count")}
frozen["starting_deck_size"] = raw.get("starting_deck_size", 52)
print("frozen", frozen)

# Converter fidelity: an unchanged pool card exported by export_card equals the base snapshot's dict (debuff/facing cleared).
bpool = {c["sort_id"]: c for a in ("deck", "hand", "discard") for c in base_snap["areas"][a]}
def export(c):
    d = convert.export_card(c, raw)
    d["added_to_deck"] = bpool[c.sort_id]["added_to_deck"] if c.sort_id in bpool else True
    return d
def norm(d):
    d = copy.deepcopy(d); d["debuff"] = False; d["facing"] = "front"; return canon.to_json_compatible(d)
tmpval = S.Valuation(raw, seed=seed, n_hands=n_hands, stage=1)
conv_bad = [c.sort_id for c in tmpval.cards if norm(export(c)) != norm(bpool[c.sort_id])]
print("converter check: pool", len(tmpval.cards), "differ", len(conv_bad))
out.write(json.dumps({"base": canon.to_json_compatible(base_snap), "seed": seed, "mode": mode, "frozen": frozen,
                      "conv_check": [len(tmpval.cards), conv_bad]}) + "\n")

def dump_score(dv, cards, perms, removed):
    """`DeckValuation._score`'s exact loop, keeping every combo's total."""
    gs = dv.base._view(dv.jokers, dv.raw.get("hand_levels"), dv.size, dict(dv.raw.get("probabilities") or {"normal": 1}))
    for k in frozen:
        if k != "starting_deck_size": assert gs[k] == frozen[k], (k, gs[k], frozen[k])
    assert gs.get("starting_deck_size", 52) == frozen["starting_deck_size"]
    prev = pure_score.set_rng_mode("independent", dv.base.seed_base)
    samples = []
    try:
        for k, perm in enumerate(perms):
            idx = [i for i in perm if i not in removed][:dv.size] if removed else perm[:dv.size]
            hand = [cards[i] for i in idx]
            gs["hand"] = hand
            scorer = pure_score.Scorer(gs, hand)
            combos = structural_combos(hand)
            samples.append({"idx": [int(i) for i in idx], "ids": [c.sort_id for c in hand], "combos": [list(c) for c in combos],
                            "totals": [scorer.total(c) for c in combos]})
    finally:
        pure_score.set_rng_mode(prev)
    return samples

def forced_perms(n, size, must, n_perm, rng):
    must = list(must); others = [i for i in range(n) if i not in set(must)]
    out = []
    for _ in range(n_perm):
        o = rng.permutation(others).tolist()
        first = must + o[:size - len(must)]; rng.shuffle(first)
        out.append(np.array(first + o[size - len(must):]))
    return out

n_boards = n_valued = 0
for sname, keys in SETS.items():
    raw2 = dict(raw); raw2["jokers"] = [J(k) for k in keys]
    val = S.Valuation(raw2, seed=seed, n_hands=n_hands, stage=1)
    dv = DV.DeckValuation(val, raw2, seed=seed)
    tmp = copy.copy(raw2); snapj = convert.py_state_to_snapshot(tmp)
    jok = canon.to_json_compatible(snapj["areas"]["jokers"])
    pool = val.cards
    for tkey in TAROTS:
        tarot = DV.make_tarot(tkey)
        k, needs = DV.target_size(tarot)
        rng = np.random.default_rng([seed, 7])
        hand_idx = sorted(rng.choice(dv.n, size=min(dv.n, int(raw2.get("hand_size", 8))), replace=False).tolist())
        if FAIL:
            cat, ench, pc = FAIL
            cat_idx = [i for i, c in enumerate(pool) if c.center_key == ench]
            assert len(cat_idx) == pc, (cat_idx, pc)
            tgt = next(i for i, c in enumerate(pool) if c.center_key in ("", "c_base"))
            cands = [[tgt]]
        else:
            cands = dv.candidates(hand_idx, k, rng)
            steel_i = [i for i, c in enumerate(pool) if c.center_key == "m_steel"]
            stone_i = [i for i, c in enumerate(pool) if c.center_key == "m_stone"]
            extra = [steel_i[:1], stone_i[:1]] if k == 1 else [sorted([steel_i[0], stone_i[0]][:k])]
            for e in extra:
                if e and e not in cands: cands.append(e)
        for tgt in cands:
            res = DV.apply_tarot(tarot, [DV._copy(c) for c in pool], tgt, raw2)
            if res is None:
                out.write(json.dumps({"set": sname, "tarot": tkey, "tgt": tgt, "valued": False}) + "\n"); continue
            after_pool, destroyed = res
            n_valued += 1
            ids_after = [c.sort_id for c in after_pool]
            assert len(set(ids_after)) == len(ids_after), "duplicate sort ids after the Tarot"
            assert ids_after == [c.sort_id for c in pool], "sort ids moved"
            affected = tuple(sorted(set(tgt)))
            if FAIL:
                perms = forced_perms(dv.n, dv.size, [tgt[0]] + cat_idx, len(val.draws), np.random.default_rng([seed, 99, pc]))
            else:
                perms = dv.draws(affected)
            before = dump_score(dv, pool, perms, set())
            after = dump_score(dv, after_pool, perms, set(destroyed))
            ref_b = list(dv._score(pool, perms, set())); ref_a = list(dv._score(after_pool, perms, set(destroyed)))
            assert [max(s["totals"]) for s in before] == ref_b, (sname, tkey, tgt, "before")
            assert [max(s["totals"]) for s in after] == ref_a, (sname, tkey, tgt, "after")
            if not FAIL:   # the public path gives the same value from the same loop
                v = dv.value(lambda p, t=tgt: DV.apply_tarot(tarot, p, t, raw2), affected)
                exp = dv.p_hit(affected) * float(np.mean(np.array(ref_a) - np.array(ref_b))) / max(1.0, val.target)
                assert v == exp, (v, exp)
            changed = {}
            for i, (a, b) in enumerate(zip(after_pool, pool)):
                if i in destroyed: continue
                da, db = norm(export(a)), norm(export(b))
                if da != db: changed[str(a.sort_id)] = da
            out.write(json.dumps({"set": sname, "tarot": tkey, "tgt": tgt, "valued": True, "jokers": jok,
                                  "destroyed_ids": [pool[i].sort_id for i in destroyed], "changed": changed,
                                  "hand_size": dv.size, "normal": dict(raw2.get("probabilities") or {"normal": 1}).get("normal"),
                                  "seed_base": val.seed_base, "blind_chips": val.blind.chips, "hands": canon.to_json_compatible(snapj["hands"]),
                                  "before": before, "after": after}) + "\n")
            n_boards += 2
print("mode", mode, "seed", seed, "pool", len(pool), "size", dv.size, "valued targets", n_valued, "boards", n_boards, "ALL ASSERTS OK")
