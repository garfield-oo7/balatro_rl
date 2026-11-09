"""Stage 3 step 2.4, the `BoardSequence` fixtures (O6, O8, O9; plan_draft step 5), 42404f6 side (py-42404f6, frozen
checkout, one core).

The stage-2 walks miss boards the plan names: a Glass six destroyed by Sixth Sense (O9), Pareidolia + Midas Mask,
Satellite, 8 Ball with free and with full consumable slots (G22), Cavendish extinction, DNA's copy, a Negative joker,
Blueprint copying Loyalty Card, Delayed Gratification, interest at the cap with To the Moon, a high early hand, random
round-end jokers then a Bull / Bootstraps hand. This plays seed s with the greedy driver and arm C2 (shop_visits_py's
recorder) up to the first shop decision, then values each fixture board there with 42404f6's own
`Valuation(stage=2)._eval` (N_FIX samples, every sample recorded deep: seq_deep_py.DeepSequence with K_DEEP raised) on
a variant of the live state (pool edits as stage0/x/seq_py.py's variants, made on copies; the live game is untouched),
writes one record per variant and stops the game.

Record (kind "fixture"), the layout of a 2.1 decision record: `variant`, `seed`, `snap` (the edited state, converted
with the run history), `sids`, `valuations`, `boards` (each with `name`), `seq` (384 / 32 x N_FIX per board, in board
order), `passives`.

Usage: seq_fixtures_py.py FIRST_SEED N_GAMES OUT        (seeds 794301-794399; output OUT/seqfix/s<seed>.jsonl.gz)"""
from __future__ import annotations

import copy
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seq_deep_py as sd  # noqa: E402  (installs shop_visits_py's recorder and DeepSequence)

sv = sd.sv
ss = sv.ss
from jackdaw.engine.card_factory import create_joker  # noqa: E402
from jackdaw.engine.data.hands import HandType  # noqa: E402

SEED_BLOCK = (794301, 794399)
N_FIX = 4
sd.K_DEEP = 1000                                  # every fixture sample deep


class Done(Exception):
    pass


def J(key, ed=None, **ab):
    c = create_joker(key, ed)
    for k, v in ab.items():
        if k == "extra" and isinstance(v, dict):
            c.ability["extra"].update(v)
        else:
            c.ability[k] = v
    c.set_cost()
    return c


def rk(c):
    return str(getattr(c.base.rank, "value", c.base.rank))


def variant(raw, name):
    """(edited shallow copy of raw, note). Card edits on copies; the live raw is never written."""
    r = dict(raw)
    r["deck"] = [ss._copy(c) for c in raw["deck"]]
    deck = r["deck"]
    if name == "plain":
        return r
    if name == "rich":                            # seq_py "rich": Hiker-touched, Steel, Glass, Gold, Lucky, seals
        for c in deck[:6]:
            c.ability["perma_bonus"] = c.ability.get("perma_bonus", 0) + 5 * (1 + deck.index(c))
        for i, e in ((6, "m_steel"), (7, "m_glass"), (8, "m_glass"), (9, "m_gold"), (10, "m_gold"), (11, "m_lucky"),
                     (12, "m_bonus"), (13, "m_mult"), (19, "m_stone")):
            deck[i].set_ability(e)
        deck[14].set_edition({"polychrome": True})
        deck[15].set_edition({"foil": True})
        deck[16].seal, deck[17].seal, deck[18].seal, deck[10].seal = "Gold", "Blue", "Red", "Red"
        return r
    if name == "sixth":                           # one-card plays; many sixes, some Glass: Sixth Sense fires (O9)
        r["hand_size"] = 1
        n = 0
        for c in deck:
            if rk(c) in ("2", "3", "4") and c.center_key in ("", "c_base") and n < 12:
                c.change_rank("6")
                n += 1
        sixes = [c for c in deck if rk(c) == "6"]
        for c in sixes[:6]:
            c.set_ability("m_glass")
        return r
    if name == "eights":                          # many 8s: 8 Ball (G22)
        n = 0
        for c in deck:
            if rk(c) in ("2", "3", "4", "5") and n < 16:
                c.change_rank("8")
                n += 1
        return r
    raise ValueError(name)


def levels_up(raw, n_by_type):
    lv = copy.deepcopy(raw["hand_levels"])
    for ht, n in n_by_type.items():
        for _ in range(n):
            lv.level_up(ht)
    return lv


# variant -> board name -> (jokers factory, state edits on the variant: probabilities, consumables, dollars, levels)
def boards(raw):
    hp = int(raw.get("hands_played", 0))
    return {
        "plain": {
            "pareidolia_midas": (lambda: [J("j_pareidolia"), J("j_midas_mask"), J("j_golden")], {}),
            "satellite_moon": (lambda: [J("j_satellite"), J("j_to_the_moon"), J("j_golden")],
                               {"planets_used": ("c_pluto", "c_mercury", "c_venus")}),
            "cavendish_extinct": (lambda: [J("j_cavendish"), J("j_gros_michel")], {"normal": 1000}),
            "dna": (lambda: [J("j_dna"), J("j_hiker")], {}),
            "negative": (lambda: [J("j_joker", {"negative": True}), J("j_abstract"), J("j_stencil")], {}),
            "blueprint_loyalty": (lambda: [J("j_blueprint"), J("j_loyalty_card", hands_played_at_create=hp - 5)], {}),
            "loyalty_early": (lambda: [J("j_loyalty_card", hands_played_at_create=hp - 4), J("j_joker")], {}),
            "delayed_grat": (lambda: [J("j_delayed_grat"), J("j_golden")], {}),
            "interest_cap_moon": (lambda: [J("j_to_the_moon"), J("j_rocket"), J("j_egg")], {"dollars": 100}),
            "high_early": (lambda: [J("j_cavendish"), J("j_supernova"), J("j_obelisk"), J("j_duo"), J("j_popcorn")],
                           {"levels": {HandType.PAIR: 10, HandType.HIGH_CARD: 8}}),
            "random_then_bull": (lambda: [J("j_misprint"), J("j_gros_michel"), J("j_bull"), J("j_bootstraps"),
                                          J("j_business")], {"dollars": 12}),
        },
        "rich": {
            "bull_rich": (lambda: [J("j_bull"), J("j_bootstraps"), J("j_hiker"), J("j_delayed_grat"), J("j_cloud_9")], {}),
            "glass_hiker": (lambda: [J("j_glass"), J("j_hiker"), J("j_steel_joker"), J("j_stone")], {"normal": 4}),
        },
        "sixth": {
            "sixth_glass": (lambda: [J("j_sixth_sense"), J("j_hiker"), J("j_glass")], {"normal": 4}),
        },
        "eights": {
            "eight_ball_free": (lambda: [J("j_8_ball"), J("j_joker")], {"normal": 4, "consumables": 0}),
            "eight_ball_full": (lambda: [J("j_8_ball"), J("j_joker")], {"normal": 4, "consumables": "full"}),
        },
    }


def consumables_full(raw):
    from jackdaw.engine.card import Card
    out = []
    for _ in range(int(raw.get("consumable_slots", 2))):
        c = Card()
        c.set_ability("c_strength")
        out.append(c)
    return out


def run_fixtures(ctrl, raw):
    seed = ctrl.episode_seed
    tracker = sv.R.tracker
    for vname, bd in boards(raw).items():
        for bname, (make, edits) in bd.items():
            r = variant(raw, vname)
            if "normal" in edits:
                r["probabilities"] = {"normal": edits["normal"]}
            if "planets_used" in edits:            # the run's Planet usage (Satellite: G17), as the game writes it
                r["consumable_usage"] = {**(raw.get("consumable_usage") or {}),
                                         **{k: {"count": 1, "set": "Planet"} for k in edits["planets_used"]}}
            if "dollars" in edits:
                r["dollars"] = edits["dollars"]
            if edits.get("consumables") == 0:
                r["consumables"] = []
            elif edits.get("consumables") == "full":
                r["consumables"] = consumables_full(raw)
            rec = {"kind": "fixture", "variant": vname, "name": bname, "seed": seed, "visit": 1}
            sv.R.cur = rec
            with sv.X.Guard(raw):
                jokers = make()
                levels = levels_up(r, edits["levels"]) if "levels" in edits else r["hand_levels"]
                size, probs = int(r.get("hand_size", 8)), dict(r.get("probabilities") or {"normal": 1})
                for j in jokers:
                    size, probs = ss._passives({**r, "hand_size": size, "probabilities": probs}, j, add=True)
                rec["snap"] = sv.X.snap(r, tracker.hist)
                rec["sids"] = sv.sids_of(r)
                assert len(rec["sids"]) == rec["snap"]["sim"]["next_sort_id"] - 1, "sort_id rank map"
                val = ss.Valuation(r, seed=seed * 100 + 1, n_hands=N_FIX, stage=2)
                t0 = time.perf_counter()
                val._eval(jokers, levels, size, probs)
                rec["seconds"] = time.perf_counter() - t0
                rec["boards"][-1]["name"] = bname
                rec["board_levels"] = sv.jsafe(sv.CV._export_hands(levels))
            sv.R.cur = None
            sv.R.write(rec)
            print(json.dumps({"seed": seed, "variant": vname, "board": bname, "best": rec["boards"][-1]["best"],
                              "dollars": rec["boards"][-1]["dollars"], "s": round(rec["seconds"], 2)}), flush=True)


def o7_record(ctrl, raw):
    """O7 on 42404f6: Valuation's cache key is (chips, mult) per hand type (ss:198-203), so a board whose hand levels
    differ only in `played` counts (Card Sharp, Supernova read them) is served from the cache. Records the two
    `_eval` results and `n_boards`, and the second board scored alone on a fresh Valuation (what a played-aware key
    would give)."""
    r = variant(raw, "plain")
    rec = {"kind": "o7", "seed": ctrl.episode_seed, "visit": 1}
    with sv.X.Guard(raw):
        jokers = [J("j_card_sharp"), J("j_supernova")]
        h1 = r["hand_levels"]
        h2 = copy.deepcopy(h1)
        for ht in (HandType.PAIR, HandType.HIGH_CARD, HandType.TWO_PAIR):
            h2.get_state(ht).played += 7
            h2.get_state(ht).played_this_round += 1
        rec["snap"] = sv.X.snap(r, sv.R.tracker.hist)
        rec["sids"] = sv.sids_of(r)
        rec["jokers"] = [sv.ex_card(j) for j in jokers]
        rec["hands2"] = sv.jsafe(sv.CV._export_hands(h2))
        seed = ctrl.episode_seed * 100 + 1
        val = ss.Valuation(r, seed=seed, n_hands=4, stage=1)
        a = val._eval(jokers, h1)[0]
        b = val._eval(jokers, h2)[0]
        rec.update(seed_val=seed, n_boards=val.n_boards, best1=[float(x) for x in a], best2=[float(x) for x in b])
        fresh = ss.Valuation(r, seed=seed, n_hands=4, stage=1)
        rec["best2_alone"] = [float(x) for x in fresh._eval(jokers, h2)[0]]
    sv.R.write(rec)
    print(json.dumps({k: rec[k] for k in ("seed", "n_boards", "best1", "best2", "best2_alone")}), flush=True)


_prev_act = ss.ShopController.act


def act(self, raw, phase, mask, table):
    if phase == "shop":
        run_fixtures(self, raw)
        o7_record(self, raw)
        raise Done
    return _prev_act(self, raw, phase, mask, table)


ss.ShopController.act = act


def main():
    first, n, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    seeds = list(range(first, first + n))
    assert all(SEED_BLOCK[0] <= s <= SEED_BLOCK[1] for s in seeds), seeds
    od = Path(out) / "seqfix"
    od.mkdir(parents=True, exist_ok=True)
    from lookahead_shop_panel import ScriptedHandModel
    env = sv.make_env()
    model = ScriptedHandModel("greedy")
    model.bind(env)
    ctrl = ss.ShopController("C2")
    for seed in seeds:
        sv.card_module.reset_sort_id_counter()
        sv.R = sv.Rec(od / f"s{seed}.jsonl.gz")
        sv.R.ctrl, sv.R.pending_rec = ctrl, None
        model.start(seed)
        orig_reset = env.reset

        def reset(*a, **kw):
            o = orig_reset(*a, **kw)
            sv.R.tracker = sv.X.Tracker()
            sv.R.tracker.observe(sv.bw.run_wrapper_of(env).raw_state)
            return o
        env.reset = reset
        try:
            ss.play_seed(env, model, ctrl, seed, events=[])
            print(json.dumps({"seed": seed, "note": "no shop reached"}), flush=True)
        except Done:
            pass
        env.reset = orig_reset
        sv.R.f.close()


if __name__ == "__main__":
    main()
