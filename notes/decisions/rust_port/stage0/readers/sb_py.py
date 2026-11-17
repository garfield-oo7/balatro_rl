"""Copied from iii/shopboard_py.py for readers/ (frozen-field reader audit): adds Opus r1's rd_* boards, raw["skips"] = 3,
Tarot usage 2, and boards for the other context readers (Fortune Teller, Loyalty, Supernova/Card Sharp/Obelisk, Idol,
Ancient, Blueprint/Brainstorm next to Stencil). Stage 0 (iii)/(iv) PROTOTYPE, Python side: shop C stage-1 boards (Valuation._eval's exact loop) on non-panel shop
states, with per-combo totals for every sampled hand. Writes JSONL: first line {"base": converted shop snapshot,
"seed": walk seed}, then one line per board {name, jokers (converted dicts), hands (converted levels), hand_size,
normal, seed_base, blind_chips, samples: [{ids, combos, totals}]}.
Usage: shopboard_py.py WALK.jsonl OUT.jsonl [N_SAMPLES]"""
import copy, dataclasses, json, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "upstream_0ca1802"), os.path.expanduser("~/.t3/worktrees/balatro_rl/pre-rust-port/scripts")]
import convert, canon, pure_score
import scripted_shop as S
from hand_features import structural_combos
from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter
from jackdaw.engine.game import step as py_step
from jackdaw.engine import actions as A
from jackdaw.engine.card_factory import create_joker

walk, out_path = sys.argv[1], sys.argv[2]; n_samples = int(sys.argv[3]) if len(sys.argv) > 3 else 8
variant = sys.argv[4] if len(sys.argv) > 4 else "full"   # "thin": 8 cards destroyed, 18 enhanced (Erosion, Driver's License fire)
rows = [json.loads(l) for l in open(walk)]
seed = int(rows[0]["snap"]["run"]["seed"])
env = BalatroGymnasiumEnv(adapter_factory=DirectAdapter); env.reset(seed=seed); gs = env._inner._adapter._gs
for r in rows:
    if str(gs["phase"]) == "shop": break
    name, *vals = r["action"]; cls = getattr(A, name)
    gs = py_step(gs, cls(**{f.name: (tuple(v) if isinstance(v, list) else v) for f, v in zip(dataclasses.fields(cls), vals)}))
assert str(gs["phase"]) == "shop"
raw = gs
# Synthetic edits on the live shop state (both engines see them through the converter):
deck = raw["deck"]
for c in deck[:6]: c.ability["perma_bonus"] = c.ability.get("perma_bonus", 0) + 5 * (1 + deck.index(c))   # Hiker-touched
deck[6].debuff = True                                                                                     # stale debuff (Valuation clears)
deck[7].set_ability("m_steel"); deck[8].set_ability("m_stone"); deck[9].set_ability("m_glass"); deck[10].set_ability("m_lucky")
deck[11].set_ability("m_bonus"); deck[12].set_ability("m_mult"); deck[13].set_edition({"foil": True}); deck[14].set_edition({"polychrome": True})
deck[15].seal = "Gold"; deck[16].seal = "Red"
if variant == "thin":
    del deck[40:48]
    for c in deck[17:29]: c.set_ability("m_bonus" if deck.index(c) % 2 else "m_wild")
raw["skips"] = 3                                                    # Throwback reads 1 + 3 x 0.25 (Opus r1)
raw["consumable_usage_total"] = {"tarot": 2, "planet": 0, "all": 2}  # Fortune Teller reads 2 (scoring_view line 155)
HP = int(raw.get("hands_played", 0))                                # Loyalty reads the run-wide count (pre-increment)
out = open(out_path, "w")
out.write(json.dumps({"base": canon.to_json_compatible(convert.py_state_to_snapshot(raw)), "seed": seed}) + "\n")
val = S.Valuation(raw, seed=seed, n_hands=n_samples, stage=1)

def J(key, ed=None, **ab):
    c = create_joker(key, ed); c.set_cost()          # readers/: real sell values (create_joker leaves sell_cost 0, so Swashbuckler read 0)
    for k, v in ab.items():
        if k == "extra" and isinstance(v, dict): c.ability["extra"].update(v)
        else: c.ability[k] = v
    return c

BOARDS = {
    "empty": [],
    "plain": [J("j_joker"), J("j_greedy_joker"), J("j_jolly")],
    "editioned": [J("j_joker", {"foil": True}), J("j_zany", {"holo": True}), J("j_droll", {"polychrome": True}), J("j_sly", {"negative": True})],
    "scaling": [J("j_green_joker", mult=7), J("j_ride_the_bus", mult=4), J("j_ice_cream", extra={"chips": 85}), J("j_runner", extra={"chips": 30}), J("j_square", extra={"chips": 16})],
    "held_effects": [J("j_baron"), J("j_shoot_the_moon"), J("j_raised_fist"), J("j_mime")],
    "deck_blue": [J("j_blue_joker")],
    "deck_steel_stone": [J("j_steel_joker"), J("j_stone")],
    "deck_erosion_license": [J("j_erosion"), J("j_drivers_license")],
    "deck_cloud9": [J("j_cloud_9")],
    "deck_stone_joker_wild": [J("j_stone"), J("j_erosion"), J("j_drivers_license"), J("j_blue_joker"), J("j_flower_pot"), J("j_seeing_double")],
    "deck_combo": [J("j_blue_joker"), J("j_steel_joker"), J("j_stone"), J("j_erosion"), J("j_drivers_license")],
    "hiker_photo": [J("j_hiker"), J("j_photograph"), J("j_scary_face"), J("j_smiley")],
    "random_misprint": [J("j_misprint")],
    "random_bloodstone": [J("j_bloodstone"), J("j_oops")],
    "random_mixed": [J("j_misprint"), J("j_bloodstone"), J("j_space"), J("j_business")],
    "money_bull": [J("j_bull"), J("j_bootstraps")],
    "acrobat_dusk_banner": [J("j_acrobat"), J("j_dusk"), J("j_banner"), J("j_mystic_summit")],
    # Opus r1 objection 2 reader boards (verbatim)
    "rd_stencil": [J("j_stencil")],
    "rd_stencil2_neg": [J("j_stencil"), J("j_stencil", {"negative": True}), J("j_joker")],
    "rd_swash_abstract": [J("j_swashbuckler"), J("j_abstract"), J("j_joker", {"foil": True}), J("j_egg")],
    "rd_throwback_ft": [J("j_throwback"), J("j_fortune_teller"), J("j_stencil")],
    "rd_full_slots": [J("j_stencil"), J("j_abstract"), J("j_swashbuckler"), J("j_joker"), J("j_jolly"), J("j_zany", {"negative": True})],
    # readers/ additions: the other ctx.game / context readers of 42404f6 jokers.py
    "rx_fortune_teller": [J("j_fortune_teller")],
    "rx_loyalty_fires": [J("j_loyalty_card", hands_played_at_create=HP - 5)],      # (4 - 5) % 6 == 5: fires in Python
    "rx_loyalty_next": [J("j_loyalty_card", hands_played_at_create=HP - 4)],       # one hand early: does not fire
    "rx_loyalty_prev": [J("j_loyalty_card", hands_played_at_create=HP - 6)],       # one hand late: does not fire
    "rx_idol_ancient": [J("j_idol"), J("j_ancient")],
    "rx_blueprint_stencil": [J("j_blueprint"), J("j_stencil"), J("j_brainstorm")],
    "rx_swash_sell": [J("j_swashbuckler"), J("j_joker", {"polychrome": True}), J("j_blueprint"), J("j_stencil")],
    "rx_swash_ctrl": [J("j_joker", {"polychrome": True}), J("j_blueprint"), J("j_stencil")],          # rx_swash_sell minus Swashbuckler
    "rx_throwback_ctrl": [J("j_fortune_teller"), J("j_stencil")],                                       # rd_throwback_ft minus Throwback
    "rx_combo_ctx": [J("j_stencil"), J("j_throwback"), J("j_fortune_teller"), J("j_bull"), J("j_blue_joker")],
}
for i, j in enumerate(raw.get("shop_cards") or []):
    if getattr(j, "ability", {}).get("set") == "Joker": BOARDS[f"shop_candidate_{i}_{j.center_key}"] = [j]

def emit(name, jokers, levels=None, add_passives=True):
    size, probs = int(raw.get("hand_size", 8)), dict(raw.get("probabilities") or {"normal": 1})
    for j in jokers:
        if add_passives: size, probs = S._passives({**raw, "hand_size": size, "probabilities": probs}, j, add=True)
    levels = levels if levels is not None else raw["hand_levels"]
    size_eff = max(1, min(size, val.max_size))
    view = val._view(jokers, levels, size_eff, probs)
    prev = pure_score.set_rng_mode("independent", val.seed_base)
    samples = []
    try:
        for k, draw in enumerate(val.draws):
            hand = [val.cards[i] for i in draw[:size_eff]]
            view["hand"] = hand
            scorer = pure_score.Scorer(view, hand)
            combos = structural_combos(hand)
            samples.append({"ids": [c.sort_id for c in hand], "combos": [list(c) for c in combos],
                            "totals": [scorer.total(c) for c in combos]})
    finally:
        pure_score.set_rng_mode(prev)
    best = [max(s["totals"]) for s in samples]
    ref = list(val.board(jokers, levels, size, probs))
    assert best == ref, (name, best, ref)                       # the dump reproduces Valuation._eval exactly
    tmp = copy.copy(raw); tmp["jokers"] = jokers; tmp["hand_levels"] = levels
    snap = convert.py_state_to_snapshot(tmp)
    out.write(json.dumps({"name": name, "jokers": canon.to_json_compatible(snap["areas"]["jokers"]),
                          "hands": canon.to_json_compatible(snap["hands"]), "hand_size": size_eff, "normal": probs.get("normal"),
                          "seed_base": val.seed_base, "blind_chips": val.blind.chips, "samples": samples}) + "\n")

for name, js in BOARDS.items():
    emit(name, js)
lv = copy.deepcopy(raw["hand_levels"])
from jackdaw.engine.data.hands import HandType
lv.level_up(HandType.PAIR) if hasattr(lv, "level_up") else None
emit("planet_pair_plus1", BOARDS["plain"], levels=lv)
lv2 = copy.deepcopy(raw["hand_levels"])                              # Supernova / Card Sharp / Obelisk read the levels' counts
for ht, st in lv2._hands.items():
    st.played = {HandType.PAIR: 9, HandType.HIGH_CARD: 4, HandType.TWO_PAIR: 6}.get(ht, st.played)
    st.played_this_round = {HandType.PAIR: 1, HandType.TWO_PAIR: 2, HandType.HIGH_CARD: 0}.get(ht, st.played_this_round)
emit("rx_levels_sharp_ctrl", [J("j_supernova"), J("j_obelisk", x_mult=2.0)], levels=lv2)   # minus Card Sharp (fresh objects: Valuation caches by joker ids)
emit("rx_levels_supernova_sharp_obelisk", [J("j_supernova"), J("j_card_sharp"), J("j_obelisk", x_mult=2.0)], levels=lv2)
print("boards", len(BOARDS) + 3, "seed", seed, "cards", len(val.cards), "max_size", val.max_size, "seed_base", val.seed_base)
