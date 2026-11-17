"""Stage 3 step 2.4, the C3 `deck_value` fixtures for owner decision 3 (O2, O3; plan_draft step 7), 42404f6 side
(py-42404f6, frozen checkout, one core).

The pad-infeasible boards Stage 0 (iv) built (`stage0/deckvalue/dv2x_py.py`), on a real first-shop state: the pool's
deck re-made with exactly `pc` cards of the reader's category (and `ksteel` Steel cards kept out of the hand), the
reader joker(s) held, raw hand size `size`, the case's Tarot on base card(s); N_PERM permutations forced to put the
target(s) and every category card in the first `size` cards, so the after-Tarot hand holds more category cards than
42404f6's frozen count. 42404f6's own `DeckValuation._score` is run on the pool before and after `apply_tarot`, and the
recorder (shop_visits_py's hooks) logs `apply_tarot` and both `score` calls. Variants hold extra jokers left of the
reader: Abstract Joker (a joker-count reader), Swashbuckler (sums sell costs), Baseball Card (rarity), Blueprint
(copies the joker to its right). Cases:
- `combo_tower` 18:19:1: Stone Joker + Steel Joker, Stone 18, size 19, one Steel card outside the hand, The Tower;
  18:19:2 with Abstract Joker first and Juggler, Troubadour, Turtle Bean after the readers: the first failing board of
  stage0.md (iv) round 2 (a single Stone card scores 13432 on 42404f6, 13433 on the joker-parameter route);
- `steel_chariot` 19:20 (a neighbouring float fixes it), 37:38 (no float does: the Steel analogue);
- `stone_tower` 17:18 (the diagonal, bit-equal);
- `license_chariot` 15:16 (Driver's License crossing 16: `extra` 1).

Record (kind "c3fix"): case, pc, size, ksteel, first (the extra jokers), tarot, targets, perms, `snap` + `sids` (the
edited state, converted with the run history), `seed`, `pool` (42404f6 sort_ids, Valuation order), `deck` (the logged
ops). Usage: c3fix_py.py FIRST_SEED N_GAMES OUT        (seeds 794401-794499; OUT/c3fix/s<seed>.jsonl.gz)"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shop_visits_py as sv  # noqa: E402  (the recorder and its read-only hooks, deck_value included)

ss = sv.ss
import deck_value as DV  # noqa: E402
from jackdaw.engine.card_factory import create_joker  # noqa: E402

SEED_BLOCK = (794401, 794499)
N_PERM = 32
CASES = {"combo_tower": ("m_stone", ["j_stone", "j_steel_joker"], "c_tower"),
         "steel_chariot": ("m_steel", ["j_steel_joker"], "c_chariot"),
         "stone_tower": ("m_stone", ["j_stone"], "c_tower"),
         "license_chariot": ("m_bonus", ["j_drivers_license"], "c_chariot")}
GRID = [("combo_tower", 18, 19, 1), ("combo_tower", 18, 19, 2), ("steel_chariot", 19, 20, 0),
        ("steel_chariot", 37, 38, 0), ("stone_tower", 17, 18, 0), ("license_chariot", 15, 16, 0)]
HS_JOKERS = ["j_juggler", "j_troubadour", "j_turtle_bean"]   # stage0 (iv): hand-size jokers, scoring-inert
TAIL = {("combo_tower", 2): HS_JOKERS}                      # the first failing board (report_r2.md section 3): 6 jokers
VARIANTS = {"combo_tower": [[], ["j_abstract"], ["j_swashbuckler"], ["j_baseball"], ["j_blueprint"],
                            ["j_abstract", "j_swashbuckler"]],
            "steel_chariot": [[], ["j_abstract"]], "stone_tower": [[]], "license_chariot": [[]]}


class Done(Exception):
    pass


def dump_score(dv, cards, perms):
    """Per permutation: every structural combo's total on 42404f6's frozen view (deck_value._score's loop)."""
    import pure_score
    from hand_features import structural_combos
    g = dv.base._view(dv.jokers, dv.raw.get("hand_levels"), dv.size, dict(dv.raw.get("probabilities") or {"normal": 1}))
    prev = pure_score.set_rng_mode("independent", dv.base.seed_base)
    out = []
    try:
        for perm in perms:
            hand = [cards[i] for i in perm[:dv.size]]
            g["hand"] = hand
            scorer = pure_score.Scorer(g, hand)
            combos = structural_combos(hand)
            out.append({"combos": [list(c) for c in combos], "totals": [scorer.total(c) for c in combos]})
    finally:
        pure_score.set_rng_mode(prev)
    return out


def forced_perms(n, size, must, n_perm, rng, avoid=()):
    must = list(must)
    others = [i for i in range(n) if i not in set(must) and i not in set(avoid)]
    assert len(must) <= size
    out = []
    for _ in range(n_perm):
        o = rng.permutation(others).tolist()
        first = must + o[:size - len(must)]
        rng.shuffle(first)
        out.append(np.array(first + o[size - len(must):] + list(rng.permutation(list(avoid)))))
    return out


def run_cases(ctrl, raw):
    seed = ctrl.episode_seed
    pristine = [ss._copy(c) for c in raw["deck"]]
    base_ok = [i for i, c in enumerate(pristine) if c.center_key in ("", "c_base")]
    for case, pc, size, ksteel in GRID:
        enh, readers, tarot_key = CASES[case]
        tail = TAIL.get((case, ksteel), [])
        for first in ([["j_abstract"], []] if tail else VARIANTS[case]):
            r = dict(raw)
            r["deck"] = [ss._copy(c) for c in pristine]
            r["hand_size"] = size
            deck = r["deck"]
            plain = [deck[i] for i in base_ok]
            for c in plain[:pc]:
                c.set_ability(enh)
            for c in plain[pc:pc + ksteel]:
                c.set_ability("m_steel")
            r["jokers"] = [create_joker(k, None) for k in first + readers + tail]
            rec = {"kind": "c3fix", "case": case, "pc": pc, "size": size, "ksteel": ksteel, "first": first, "tail": tail,
                   "tarot": tarot_key, "seed": seed, "visit": 1}
            sv.R.cur = rec
            with sv.X.Guard(raw):
                rec["snap"] = sv.X.snap(r, sv.R.tracker.hist)
                rec["sids"] = sv.sids_of(r)
                val = ss.Valuation(r, seed=seed * 100 + 1, n_hands=N_PERM, stage=1)
                dv = DV.DeckValuation(val, r, seed=seed * 100 + 1)
                assert dv.size == size, (dv.size, size)
                pool = val.cards
                rec["pool"] = [c.sort_id for c in pool]
                cat = [i for i, c in enumerate(pool) if c.center_key == enh]
                base_idx = [i for i, c in enumerate(pool) if c.center_key in ("", "c_base")]
                avoid = [i for i, c in enumerate(pool) if c.center_key == "m_steel"] if case == "combo_tower" else []
                assert len(cat) == pc, (len(cat), pc)
                tgt = [base_idx[0]]
                rec["targets"] = tgt
                perms = forced_perms(dv.n, dv.size, sorted(set(tgt) | set(cat)), N_PERM,
                                     np.random.default_rng([seed, 99, pc, size, ksteel]), avoid)
                rec["perms"] = [[int(i) for i in p] for p in perms]
                res = DV.apply_tarot(DV.make_tarot(tarot_key), [DV._copy(c) for c in pool], tgt, r)
                assert res is not None and not res[1]
                t0 = time.perf_counter()
                before = dv._score(pool, perms, set())
                after = dv._score(res[0], perms, set())
                if size <= 20:                    # every combo's total (stage0 dv2x dump_score), after the Tarot
                    rec["combos_after"] = dump_score(dv, res[0], perms)
                rec["seconds"] = time.perf_counter() - t0
            sv.R.cur = None
            sv.R.write(rec)
            print(json.dumps({"seed": seed, "case": case, "pc": pc, "size": size, "first": first,
                              "before": [float(x) for x in before[:4]], "after": [float(x) for x in after[:4]],
                              "s": round(rec["seconds"], 1)}), flush=True)


_prev_act = ss.ShopController.act


def act(self, raw, phase, mask, table):
    if phase == "shop":
        run_cases(self, raw)
        raise Done
    return _prev_act(self, raw, phase, mask, table)


ss.ShopController.act = act


def main():
    first, n, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    seeds = list(range(first, first + n))
    assert all(SEED_BLOCK[0] <= s <= SEED_BLOCK[1] for s in seeds), seeds
    od = Path(out) / "c3fix"
    od.mkdir(parents=True, exist_ok=True)
    from lookahead_shop_panel import ScriptedHandModel
    env = sv.make_env()
    model = ScriptedHandModel("greedy")
    model.bind(env)
    ctrl = ss.ShopController("C3")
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
