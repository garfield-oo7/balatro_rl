"""dv2x: dv2_py.py plus (a) S0DV2_NPERM permutations (default 16) and (b) S0DV2_JOKERS_FIRST=key,key jokers held left of the reader, (c) CASE combo_tower: Stone Joker + Steel Joker
held, pc Stone cards, k Steel cards (grid entries pc:size:k) kept OUT of the hand by the forced permutations, The Tower on
a base card. Stage 0 (iv) deck_value round 2 PROTOTYPE, Python side: the pad-infeasible C3 case across hand sizes and counts.
For each (case, pc, size): the 52-card pool of walk 700103's first shop with exactly pc category cards, the reading joker
held with Juggler, Troubadour and Turtle Bean (hand-size jokers, scoring-inert), raw hand_size = size, and the case's
Tarot on base card(s). 16 forced permutations put the target(s) and every category card in the first `size` cards, so
the after-Tarot hand holds pc + added category cards. Dumps `_score`'s loop (every combo total) before and after, and
asserts the per-permutation bests equal `dv._score`. Usage: dv2_py.py WALK.jsonl OUT.jsonl CASE [pc:size ...]
CASE: steel_chariot | stone_tower | stone_death | steel_death | license_chariot | license_empress
(license_*: pc is the frozen enhanced count E, made of Bonus cards)."""
import copy, dataclasses, json, os, sys, time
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

walk, out_path, case = sys.argv[1], sys.argv[2], sys.argv[3]
grid = [tuple(int(x) for x in a.split(":")) + (0,) * (3 - len(a.split(":"))) for a in sys.argv[4:]]
NPERM = int(os.environ.get("S0DV2_NPERM", "16"))
rows = [json.loads(l) for l in open(walk)]
seed = int(rows[0]["snap"]["run"]["seed"])
assert not (100000 <= seed <= 100299 or 200000 <= seed <= 200029)
env = BalatroGymnasiumEnv(adapter_factory=DirectAdapter); env.reset(seed=seed); gs = env._inner._adapter._gs
for r in rows:
    if str(gs["phase"]) == "shop": break
    name, *vals = r["action"]; cls = getattr(A, name)
    gs = py_step(gs, cls(**{f.name: (tuple(v) if isinstance(v, list) else v) for f, v in zip(dataclasses.fields(cls), vals)}))
assert str(gs["phase"]) == "shop" and not gs.get("hand") and not gs.get("discard_pile")
raw = gs
pristine = DV._copy(raw["deck"])
assert all(c.center_key in ("", "c_base") for c in pristine)

ENH, READ, TAROT = {"steel_chariot": ("m_steel", "j_steel_joker", "c_chariot"), "stone_tower": ("m_stone", "j_stone", "c_tower"),
                    "stone_death": ("m_stone", "j_stone", "c_death"), "steel_death": ("m_steel", "j_steel_joker", "c_death"),
                    "license_chariot": ("m_bonus", "j_drivers_license", "c_chariot"),
                    "license_empress": ("m_bonus", "j_drivers_license", "c_empress"),
                    "combo_tower": ("m_stone", "j_stone", "c_tower")}[case]
EXTRA_J = ["j_steel_joker"] if case == "combo_tower" else []
FIRST_J = [k for k in os.environ.get("S0DV2_JOKERS_FIRST", "").split(",") if k]   # jokers placed left of the reader (e.g. j_abstract)
HS_JOKERS = ["j_juggler", "j_troubadour", "j_turtle_bean"]

def dump_score(dv, cards, perms, removed, frozen):
    g = dv.base._view(dv.jokers, dv.raw.get("hand_levels"), dv.size, dict(dv.raw.get("probabilities") or {"normal": 1}))
    for k in ("steel_tally", "stone_tally", "enhanced_card_count", "deck_cards_remaining", "playing_cards_count"):
        assert g[k] == frozen[k], (k, g[k], frozen[k])
    prev = pure_score.set_rng_mode("independent", dv.base.seed_base)
    samples = []
    try:
        for k, perm in enumerate(perms):
            idx = [i for i in perm if i not in removed][:dv.size] if removed else perm[:dv.size]
            hand = [cards[i] for i in idx]
            g["hand"] = hand
            scorer = pure_score.Scorer(g, hand)
            combos = structural_combos(hand)
            samples.append({"idx": [int(i) for i in idx], "ids": [c.sort_id for c in hand], "combos": [list(c) for c in combos],
                            "totals": [scorer.total(c) for c in combos]})
    finally:
        pure_score.set_rng_mode(prev)
    return samples

def forced_perms(n, size, must, n_perm, rng, avoid=()):
    must = list(must); others = [i for i in range(n) if i not in set(must) and i not in set(avoid)]
    assert len(must) <= size
    out = []
    for _ in range(n_perm):
        o = rng.permutation(others).tolist()
        first = must + o[:size - len(must)]; rng.shuffle(first)
        out.append(np.array(first + o[size - len(must):] + list(rng.permutation(list(avoid)))))
    return out

out = open(out_path, "w"); t0 = time.perf_counter()
for pc, size, ksteel in grid:
    raw2 = dict(raw); raw2["deck"] = DV._copy(pristine); raw2["hand_size"] = size
    deck = raw2["deck"]
    for c in deck[0:pc]: c.set_ability(ENH)
    for c in deck[pc:pc + ksteel]: c.set_ability("m_steel")
    raw2["jokers"] = [create_joker(k, None) for k in FIRST_J + [READ] + EXTRA_J + HS_JOKERS]
    view0 = pure_score.scoring_view(raw2)
    frozen = {k: view0[k] for k in ("deck_cards_remaining", "playing_cards_count", "steel_tally", "stone_tally", "enhanced_card_count")}
    frozen["starting_deck_size"] = raw2.get("starting_deck_size", 52)
    snap = convert.py_state_to_snapshot(copy.copy(raw2))
    val = S.Valuation(raw2, seed=seed, n_hands=16, stage=1)
    dv = DV.DeckValuation(val, raw2, seed=seed)
    assert dv.size == size, (dv.size, size)
    pool = val.cards
    cat_idx = [i for i, c in enumerate(pool) if c.center_key == ENH]
    base_idx = [i for i, c in enumerate(pool) if c.center_key in ("", "c_base")]
    avoid = [i for i, c in enumerate(pool) if c.center_key == "m_steel"] if case == "combo_tower" else []
    assert len(cat_idx) == pc
    if TAROT == "c_death":
        assert pc >= 1
        tgt = [base_idx[0], cat_idx[0]]          # rightmost (last) is the source: the base card becomes a copy
    elif TAROT == "c_empress":
        tgt = base_idx[:2]
    else:
        tgt = [base_idx[0]]
    tarot = DV.make_tarot(TAROT)
    res = DV.apply_tarot(tarot, [DV._copy(c) for c in pool], tgt, raw2)
    assert res is not None
    after_pool, destroyed = res
    assert not destroyed and [c.sort_id for c in after_pool] == [c.sort_id for c in pool]
    perms = forced_perms(dv.n, dv.size, sorted(set(tgt) | set(cat_idx)), NPERM, np.random.default_rng([seed, 99, pc, size, ksteel]), avoid)
    before = dump_score(dv, pool, perms, set(), frozen)
    after = dump_score(dv, after_pool, perms, set(), frozen)
    assert [max(s["totals"]) for s in before] == list(dv._score(pool, perms, set()))
    assert [max(s["totals"]) for s in after] == list(dv._score(after_pool, perms, set()))
    changed = {}
    for a, b in zip(after_pool, pool):
        da, db = convert.export_card(a, raw2), convert.export_card(b, raw2)
        if canon.to_json_compatible(da) != canon.to_json_compatible(db):
            da["added_to_deck"] = True; da["debuff"] = False; da["facing"] = "front"; changed[str(a.sort_id)] = canon.to_json_compatible(da)
    added = sum(c.center_key == ENH for c in after_pool) - pc if not READ.endswith("license") else \
        sum(c.center_key not in ("", "c_base") for c in after_pool) - pc
    out.write(json.dumps({"case": case, "pc": pc, "size": size, "ksteel": ksteel, "added": added, "frozen": frozen,
                          "base": canon.to_json_compatible(snap), "jokers": canon.to_json_compatible(snap["areas"]["jokers"]),
                          "changed": changed, "hand_size": size, "normal": dict(raw2.get("probabilities") or {"normal": 1}).get("normal"),
                          "seed_base": val.seed_base, "blind_chips": val.blind.chips, "hands": canon.to_json_compatible(snap["hands"]),
                          "before": before, "after": after}) + "\n")
    out.flush()
    print(f"case {case} pc {pc} size {size} k {ksteel} added {added} frozen {frozen} changed {len(changed)} combos/perm {np.mean([len(s['combos']) for s in after]):.1f} ok", flush=True)
print(f"ALL ASSERTS OK {case} {len(grid)} configs {time.perf_counter() - t0:.1f}s")
