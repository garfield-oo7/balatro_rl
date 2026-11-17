"""Stage 0 (x) PROTOTYPE, Python side (jackdaw 42404f6): shop C stage-2 BoardSequence boards on a walk's first shop
state, logged checkpoint by checkpoint. Writes JSONL: line 1 {"base": converted shop snapshot, "seed", "pool": sort ids
in Valuation.cards order, "max_size", "hands", "discards", "seq_rounds", "seq_hands"}, then one line per board
{name, jokers (converted dicts), levels (converted), hand_size, normal, seed_base, blind, start_dollars, samples}.
Each sample: draws (sort ids, draw[:max_size] per hand), hands (per hand: ids, combos, winner, score fields, dollars
earned, jokers removed, cards after, jokers after, consumables after, rng after, state after), rounds (paid, rng,
jokers, state after end_round), mean, dollars. The logged loop is asserted equal to Valuation._eval.
Usage: seq_py.py WALK.jsonl OUT.jsonl N_SAMPLES VARIANT(plain|rich|readers16|readers15|sixth|cloud9|license16|r3) BOARD[,BOARD...]"""
import copy, dataclasses, json, os, pickle, sys, time
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "upstream_0ca1802"), os.path.expanduser("~/.t3/worktrees/balatro_rl/pre-rust-port/scripts")]
import convert, canon, pure_score
import scripted_shop as S
from hand_features import structural_combos
from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter
from jackdaw.engine.game import step as py_step
from jackdaw.engine import actions as A
from jackdaw.engine.card_factory import create_joker
from jackdaw.engine.scoring import score_hand
from jackdaw.engine.data.hands import HandType

walk, out_path, n_samples, variant, board_names = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5].split(",")
rows = [json.loads(l) for l in open(walk)]
seed = int(rows[0]["snap"]["run"]["seed"])
env = BalatroGymnasiumEnv(adapter_factory=DirectAdapter); env.reset(seed=seed); gs = env._inner._adapter._gs
for r in rows:
    if str(gs["phase"]) == "shop": break
    name, *vals = r["action"]; cls = getattr(A, name)
    gs = py_step(gs, cls(**{f.name: (tuple(v) if isinstance(v, list) else v) for f, v in zip(dataclasses.fields(cls), vals)}))
assert str(gs["phase"]) == "shop"
raw = gs
assert int(raw["round_resets"]["hands"]) - S.SEQ_HANDS >= 1, "a non-final play could reach hands_left 0"
if variant == "rich":   # synthetic pool edits (both engines see them through the converter)
    deck = raw["deck"]
    for c in deck[:6]: c.ability["perma_bonus"] = c.ability.get("perma_bonus", 0) + 5 * (1 + deck.index(c))
    deck[6].set_ability("m_steel"); deck[7].set_ability("m_glass"); deck[8].set_ability("m_glass"); deck[9].set_ability("m_gold")
    deck[10].set_ability("m_gold"); deck[11].set_ability("m_lucky"); deck[12].set_ability("m_bonus"); deck[13].set_ability("m_mult")
    deck[14].set_edition({"polychrome": True}); deck[15].set_edition({"foil": True})
    deck[16].seal = "Gold"; deck[17].seal = "Blue"; deck[18].seal = "Red"; deck[10].seal = "Red"; deck[19].set_ability("m_stone")
    deck[1].set_ability("m_glass"); deck[3].set_ability("m_glass")   # Hiker-touched Glass cards
elif variant in ("readers16", "readers15", "sixth", "cloud9", "license16"):   # round 2 pools (report_r2.md)
    deck = raw["deck"]; used = set()
    def rk(c): return str(getattr(c.base.rank, "value", c.base.rank)) if hasattr(c.base, "rank") else str(c.base.value)
    def pick(ranks, n):
        out = []
        for want in ranks:
            for c in deck:
                if id(c) not in used and rk(c) == want and c.center_key in ("", "c_base") and not c.seal and not c.edition:
                    used.add(id(c)); out.append(c); break
            if len(out) == n: break
        assert len(out) == n, (ranks, n, len(out))
        return out
    if variant.startswith("readers"):
        for c in pick(["3", "4", "5", "3", "4", "5"], 6): deck.remove(c)          # Erosion reads 52 - 46 = 6
        for c, e in zip(pick(["King", "Queen", "10", "8", "7"], 5), ["m_steel"] * 5): c.set_ability(e)   # 2 Steel faces (Midas)
        for c in pick(["2", "2", "3", "4"], 4): c.set_ability("m_stone")
        for c, e in zip(pick(["10", "8", "7", "6", "6", "7"], 6), ["m_glass", "m_bonus", "m_bonus", "m_mult", "m_mult", "m_gold"]): c.set_ability(e)
        if variant == "readers16": pick(["9"], 1)[0].set_ability("m_bonus")     # enhanced = 16 (Driver's License fires); 15 otherwise
    elif variant == "sixth":
        raw["hand_size"] = 1                                                      # every play is one card: Sixth Sense fires on a 6
        for c in pick(["2", "3", "4"] * 4, 12): c.change_rank("6")
        for c, e in zip([c for c in deck if rk(c) == "6"][:3], ["m_bonus", "m_steel", "m_mult"]): c.set_ability(e)
    elif variant == "license16":   # a 16-card hand from a 17-card pool: the hand alone can hold more enhanced cards than frozen
        raw["hand_size"] = 16
        kings = pick(["King"] * 4, 4)
        keep = pick(["2", "3", "4", "7", "8"] * 3, 13)                           # no straight; Four of a Kind Kings wins
        for c in keep: c.set_ability("m_gold")                                    # no played effect: Midas golds the Kings
        for c in [c for c in deck if id(c) not in used]: deck.remove(c)          # pool 17: 13 enhanced + 4 base Kings
    elif variant == "cloud9":
        for c in pick(["2", "3"] * 2, 4): c.change_rank("9")
        for c in [c for c in deck if rk(c) == "9"]: c.set_ability("m_glass")     # 8 Glass 9s
elif variant == "r3":   # round 3 (report_r3.md): the context readers; pool unedited
    raw["skips"] = 3                                                    # Throwback reads 1 + 3 x 0.25
    raw["consumable_usage_total"] = {"tarot": 2, "planet": 0, "all": 2}  # Fortune Teller reads 2 (scoring_view)
HP = int(raw.get("hands_played", 0))                                    # Loyalty reads the run-wide count from the view
val = S.Valuation(raw, seed=seed, n_hands=n_samples, stage=2)
pool_ids = [c.sort_id for c in val.cards]

def J(key, ed=None, rental=False, **ab):
    c = create_joker(key, ed)
    for k, v in ab.items():
        if k == "extra" and isinstance(v, dict): c.ability["extra"].update(v)
        else: c.ability[k] = v
    if rental: c.rental = True
    return c

def J3(key, ed=None, **ab):
    """Round 3: J() plus set_cost() (create_joker leaves sell_cost 0, so Swashbuckler would read 0)."""
    c = J(key, ed, **ab); c.set_cost(); return c

def levels_up(n_by_type):
    lv = copy.deepcopy(raw["hand_levels"])
    for ht, n in n_by_type.items():
        for _ in range(n): lv.level_up(ht)
    return lv

BOARDS = {
    "scaling": lambda: ([J("j_hiker"), J("j_green_joker"), J("j_ride_the_bus"), J("j_runner"), J("j_square")], None),
    "round_end_a": lambda: ([J("j_gros_michel"), J("j_popcorn"), J("j_turtle_bean", extra={"h_size": 2}), J("j_golden"), J("j_cloud_9")], None),   # Turtle Bean dies at round 2 end
    "bull_plain": lambda: ([J("j_bull"), J("j_bootstraps"), J("j_golden"), J("j_rocket"), J("j_egg")], None),
    "round_end_b": lambda: ([J("j_cavendish"), J("j_gros_michel"), J("j_ice_cream"), J("j_gift"), J("j_egg", rental=True)], None),
    "bull_rich": lambda: ([J("j_bull"), J("j_bootstraps"), J("j_hiker"), J("j_delayed_grat"), J("j_cloud_9")], None),
    "levels_scaling": lambda: ([J("j_supernova"), J("j_obelisk"), J("j_ride_the_bus"), J("j_square"), J("j_turtle_bean")],
                               levels_up({HandType.PAIR: 6, HandType.TWO_PAIR: 4, HandType.HIGH_CARD: 3})),
    "high_early": lambda: ([J("j_cavendish"), J("j_supernova"), J("j_obelisk"), J("j_duo"), J("j_popcorn")],
                           levels_up({HandType.PAIR: 10, HandType.HIGH_CARD: 8})),
    "random": lambda: ([J("j_misprint"), J("j_bloodstone"), J("j_space"), J("j_gros_michel"), J("j_business")], None),
    "rental_money": lambda: ([J("j_rocket"), J("j_golden", rental=True), J("j_gift"), J("j_egg", rental=True), J("j_joker", rental=True)], None),
    "counters": lambda: ([J("j_acrobat"), J("j_dusk"), J("j_dna"), J("j_banner"), J("j_mystic_summit")], None),   # hands/discards readers, DNA copies
    # ---- round 2 (report_r2.md): full-deck readers, changed tallies, destruction by a joker, Cloud 9 ----
    "blue": lambda: ([J("j_blue_joker")], None),
    "steel": lambda: ([J("j_steel_joker")], None),
    "stone": lambda: ([J("j_stone")], None),
    "erosion": lambda: ([J("j_erosion")], None),
    "license": lambda: ([J("j_drivers_license")], None),
    "readers_all": lambda: ([J("j_blue_joker"), J("j_steel_joker"), J("j_stone"), J("j_erosion"), J("j_drivers_license")], None),
    "readers_scaling": lambda: ([J("j_steel_joker"), J("j_stone"), J("j_erosion"), J("j_drivers_license"), J("j_hiker")], None),
    "vamp_steel": lambda: ([J("j_vampire"), J("j_steel_joker"), J("j_hiker")], None),
    "vamp_stone": lambda: ([J("j_vampire"), J("j_stone"), J("j_blue_joker")], None),
    "vamp_license": lambda: ([J("j_vampire"), J("j_drivers_license"), J("j_erosion")], None),
    "midas_steel": lambda: ([J("j_midas_mask"), J("j_steel_joker"), J("j_golden")], None),
    "midas_license": lambda: ([J("j_midas_mask"), J("j_drivers_license"), J("j_hiker")], None),
    "changed_all": lambda: ([J("j_vampire"), J("j_midas_mask"), J("j_steel_joker"), J("j_stone"), J("j_drivers_license")], None),
    "sixth": lambda: ([J("j_sixth_sense"), J("j_hiker"), J("j_blue_joker"), J("j_cloud_9"), J("j_golden")], None),
    "sixth_vamp": lambda: ([J("j_sixth_sense"), J("j_vampire"), J("j_hiker"), J("j_steel_joker"), J("j_glass")], None),
    "cloud9_glass": lambda: ([J("j_cloud_9"), J("j_oops"), J("j_hiker"), J("j_golden")], None),
    "cloud9_glassjoker": lambda: ([J("j_cloud_9"), J("j_oops"), J("j_glass"), J("j_hiker"), J("j_steel_joker")], None),
    "license_hand16": lambda: ([J("j_midas_mask"), J("j_drivers_license")], None),
    # ---- round 3 (report_r3.md): the context readers on BoardSequence; each reader has a control without it ----
    "r3_empty": lambda: ([], None),
    "stencil": lambda: ([J3("j_stencil")], None),
    "swash_egg": lambda: ([J3("j_swashbuckler"), J3("j_egg"), J3("j_joker")], None),        # Egg's sell value grows per round
    "swash_ctrl": lambda: ([J3("j_egg"), J3("j_joker")], None),
    "swash_gift": lambda: ([J3("j_swashbuckler"), J3("j_gift"), J3("j_egg")], None),         # Gift Card: +1 sell to every joker
    "gift_ctrl": lambda: ([J3("j_gift"), J3("j_egg")], None),
    "abstract": lambda: ([J3("j_abstract"), J3("j_gros_michel")], None),                     # Gros Michel can die at a round end
    "abstract_ctrl": lambda: ([J3("j_gros_michel")], None),
    "stencil_gros": lambda: ([J3("j_stencil"), J3("j_gros_michel"), J3("j_joker")], None),   # Stencil's X grows when Gros Michel dies
    "stencil_gros_ctrl": lambda: ([J3("j_gros_michel"), J3("j_joker")], None),
    "throwback": lambda: ([J3("j_throwback")], None),
    "fortune": lambda: ([J3("j_fortune_teller")], None),
    "loyalty_fires": lambda: ([J3("j_loyalty_card", hands_played_at_create=HP - 5)], None),  # (4 - 5) % 6 == 5: fires
    "loyalty_early": lambda: ([J3("j_loyalty_card", hands_played_at_create=HP - 4)], None),  # a hand early: never fires
    "loyalty_late": lambda: ([J3("j_loyalty_card", hands_played_at_create=HP - 6)], None),   # a hand late: never fires
    "card_sharp": lambda: ([J3("j_card_sharp")], None),
    "combined": lambda: ([J3("j_stencil"), J3("j_swashbuckler"), J3("j_throwback"), J3("j_fortune_teller"),
                          J3("j_loyalty_card", hands_played_at_create=HP - 5)], None),           # 5 jokers: Stencil reads X1
    "bp_bs": lambda: ([J3("j_stencil"), J3("j_blueprint"), J3("j_card_sharp"), J3("j_brainstorm")], None),  # BP copies Sharp, BS Stencil
    "bp_bs_ctrl": lambda: ([J3("j_stencil"), J3("j_egg"), J3("j_card_sharp"), J3("j_egg")], None),
    "bp_stencil": lambda: ([J3("j_blueprint"), J3("j_stencil"), J3("j_brainstorm")], None),  # BS copies BP copies Stencil
    "bp_stencil_ctrl": lambda: ([J3("j_egg"), J3("j_stencil"), J3("j_egg")], None),
    "stencil2_full": lambda: ([J3("j_stencil"), J3("j_stencil"), J3("j_joker"), J3("j_joker"), J3("j_joker")], None),  # probe: gate
    "held_mime": lambda: ([J("j_mime"), J("j_baron"), J("j_hiker"), J("j_ice_cream", extra={"chips": 10}), J("j_popcorn", mult=4)], None),   # Ice Cream melts in play, Popcorn at round 1 end
}

def ex_card(c, g=None): return canon.to_json_compatible(convert.export_card(c, g))

def ex_jokers(seq, jidx):
    """Jokers after a checkpoint. Round 3 exports them in the converter's form for the current state: Card:update's
    per-frame values (convert._per_frame: Stencil and Throwback x_mult, Swashbuckler mult) from this sequence's jokers,
    skips and joker slots, as a board built from Python's state would hold them. `jokers_after_raw` keeps the bare form
    (control S0X_CONTROL=py_raw_jokers). Rounds 1-2 keep the bare form (no per-frame joker on their boards)."""
    raw_form = [[jidx.get(j.sort_id), ex_card(j)] for j in seq.jokers]
    if variant != "r3":
        return {"jokers_after": raw_form}
    g = {"jokers": seq.jokers, "skips": raw.get("skips", 0), "joker_slots": raw.get("joker_slots", 5)}
    return {"jokers_after": [[jidx.get(j.sort_id), ex_card(j, g)] for j in seq.jokers], "jokers_after_raw": raw_form}

class LoggedSequence(pure_score.BoardSequence):
    """BoardSequence with `play` copied verbatim from pure_score.py plus a capture of the winner."""
    last_best = None
    def play(self, hand, combos, hands_left):
        cards = [self.cards[i] for i in hand]
        game_state = self._game_state(hands_left)
        probs = self.state["probabilities"].get("normal", 1)
        blob = pickle.dumps((cards, self.levels, self.blind, self.jokers, self.rng, self.consumables), protocol=pickle.HIGHEST_PROTOCOL)
        def score(c, levels, blind, jokers, rng, consumables, combo):
            idx = set(combo)
            return score_hand(played_cards=[c[i] for i in combo], held_cards=[x for i, x in enumerate(c) if i not in idx],
                              jokers=jokers, hand_levels=levels, blind=blind, rng=rng, probabilities_normal=probs,
                              game_state=dict(game_state), back_key=self.gs.get("selected_back_key"), blind_chips=blind.chips,
                              consumables=consumables)
        best = max(combos, key=lambda combo: score(*pickle.loads(blob), combo).total)
        result = score(cards, self.levels, self.blind, self.jokers, self.rng, self.consumables, best)
        self.hands_this_round += 1
        if result.dollars_earned:
            self.state["dollars"] += result.dollars_earned
            self.dollars += result.dollars_earned
        for j in result.jokers_removed:
            if j in self.jokers:
                self.jokers.remove(j)
                j.remove_from_deck(self.state)
        self.last_best = best
        return result

out = open(out_path, "w")
out.write(json.dumps({"base": canon.to_json_compatible(convert.py_state_to_snapshot(raw)), "seed": seed, "variant": variant,
                      "pool": pool_ids, "max_size": val.max_size, "hands": int(raw["round_resets"]["hands"]),
                      "discards": int(raw["round_resets"]["discards"]), "seq_rounds": S.SEQ_ROUNDS, "seq_hands": S.SEQ_HANDS,
                      "frozen": {k: pure_score.scoring_view(raw).get(k) for k in ("steel_tally", "stone_tally", "enhanced_card_count",
                                 "playing_cards_count", "deck_cards_remaining", "starting_deck_size")}}) + "\n")
t_all = time.perf_counter()
for bname in board_names:
    jokers, levels = BOARDS[bname]()
    levels = raw["hand_levels"] if levels is None else levels
    jidx = {j.sort_id: i for i, j in enumerate(jokers)}
    size, probs = int(raw.get("hand_size", 8)), dict(raw.get("probabilities") or {"normal": 1})
    for j in jokers:
        size, probs = S._passives({**raw, "hand_size": size, "probabilities": probs}, j, add=True)
    # ---- the logged replay of Valuation._eval / _sequences (same view, same seeds) ----
    t0 = time.perf_counter()
    vsize = max(1, min(size, val.max_size))
    gs_view = val._view(jokers, levels, vsize, probs)
    hands_per_round = int(val.raw["round_resets"].get("hands", 4)); discards = int(val.raw["round_resets"].get("discards", 3))
    samples = []
    for k, seq_draws in enumerate(val.draws):
        seq = LoggedSequence(gs_view, val.cards, seed=val.seed_base + k)
        total = 0.0; hl = []; rl = []
        for r in range(S.SEQ_ROUNDS):
            for h in range(S.SEQ_HANDS):
                hsize = max(1, min(seq.state["hand_size"], val.max_size))
                idx = list(seq_draws[r * S.SEQ_HANDS + h][:hsize])
                hand = [seq.cards[i] for i in idx]
                combos = structural_combos(hand)
                before = {c.sort_id: ex_card(c) for c in hand}
                res = seq.play(idx, combos, hands_left=max(0, hands_per_round - 1 - h))
                total += float(res.total)
                after = {c.sort_id: ex_card(c) for c in hand}
                hl.append({"r": r, "h": h, "size": hsize, "ids": [c.sort_id for c in hand], "combos": [list(c) for c in combos],
                           "winner": list(seq.last_best), "total": res.total, "chips": res.chips, "mult": res.mult,
                           "hand_type": str(getattr(res.hand_type, "value", res.hand_type)), "dollars_earned": res.dollars_earned,
                           "jokers_removed": [jidx.get(j.sort_id) for j in res.jokers_removed],
                           "cards_destroyed": [c.sort_id for c in getattr(res, "cards_destroyed", []) or []],
                           "cards_after": after, "cards_changed": sorted(s for s in after if after[s] != before[s]),
                           **ex_jokers(seq, jidx),
                           "consumables_after": [ex_card(c) for c in seq.consumables],
                           "levels_after": canon.to_json_compatible(convert._export_hands(seq.levels)),
                           "rng_after": dict(convert._export_rng(seq.rng)["streams"]),
                           "state_after": {"dollars": seq.state["dollars"], "hand_size": seq.state["hand_size"],
                                           "normal": seq.state["probabilities"].get("normal", 1)}})
            paid = seq.end_round(hands_left=max(0, hands_per_round - S.SEQ_HANDS), discards_left=discards)
            rl.append({"r": r, "paid": paid, "rng_after": dict(convert._export_rng(seq.rng)["streams"]),
                       **ex_jokers(seq, jidx),
                       "consumables_after": [ex_card(c) for c in seq.consumables],
                       "pool_flags": dict(seq.state.get("pool_flags") or {}),
                       "state_after": {"dollars": seq.state["dollars"], "hand_size": seq.state["hand_size"],
                                       "normal": seq.state["probabilities"].get("normal", 1)}})
        samples.append({"k": k, "draws": [[val.cards[i].sort_id for i in d] for d in seq_draws], "hands": hl, "rounds": rl,
                        "mean": total / (S.SEQ_ROUNDS * S.SEQ_HANDS), "dollars": seq.dollars})
    dt = time.perf_counter() - t0
    ref_best, ref_dollars = val._eval(jokers, levels, size, probs)
    assert [s["mean"] for s in samples] == list(ref_best), (bname, [s["mean"] for s in samples], list(ref_best))
    assert [s["dollars"] for s in samples] == list(ref_dollars), (bname, [s["dollars"] for s in samples], list(ref_dollars))
    tmp = copy.copy(raw); tmp["jokers"] = jokers; tmp["hand_levels"] = levels
    snap = convert.py_state_to_snapshot(tmp)
    blind = convert._export_blind(val.blind)
    out.write(json.dumps({"name": bname, "jokers": canon.to_json_compatible(snap["areas"]["jokers"]),
                          "levels": canon.to_json_compatible(snap["hands"]), "hand_size": vsize, "normal": probs.get("normal"),
                          "seed_base": val.seed_base, "blind": canon.to_json_compatible(blind), "start_dollars": int(raw.get("dollars", 0)),
                          "py_seconds": dt, "samples": samples}) + "\n")
    print(f"{bname}: means {[round(s['mean'], 1) for s in samples]} dollars {[s['dollars'] for s in samples]} == Valuation._eval; {dt:.2f}s")
print("seed", seed, "variant", variant, "pool", len(pool_ids), "max_size", val.max_size, "seed_base", val.seed_base,
      f"total {time.perf_counter() - t_all:.1f}s")
