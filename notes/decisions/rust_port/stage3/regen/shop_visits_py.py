"""Stage 3 step 2.1: shop visits regenerated on non-panel seeds, 42404f6 side (py-42404f6, frozen checkout, one core).

Plays `scripted_shop.play_seed` exactly as 42404f6 does (the frozen module, unedited; every hook below only reads and
records) and writes one gzip JSONL file per game, `<OUT>/<tag>/s<seed>.jsonl.gz`, with:

- "decision": every call of `ShopController.act` in a shop phase (scripted arms) or of `restrict` (arm B): the converted
  state (Stage 2 converter with the run history, `next_action` = the action taken, O15), `sids` (42404f6 sort_ids in
  rank order: snapshot sort_id = index + 1, the converter's SORT mapping), the action table (fa form), the mask, the
  decision index and rule, the `_pending` plan after it (kind, 42404f6 sort_id, rule), the `_event` row; `helpers`
  (42404f6's answers: spendable_dollars, can_afford per costed item, boss_target, bl_small chips, most_played, booster
  config per offered pack, consumable target info per Tarot in the pack/consumables); `pyview` (the 42404f6 state as
  the Stage 3 code reads it: scalars and every card's attributes, facts section 4); and what ran inside the decision:
  `valuations` (each new `Valuation`: pool sort_ids, draws, seed, seed_base, max_size, stage, target, bl_small),
  `boards` (each `_eval` miss: jokers, levels key, hand size, sampled size, probabilities, `best` and `dollars` per
  sample), `passives` (each `_passives` call: hand-size override, the card exported, add/remove, the output, whether the
  fallback fired), `seq` (each `BoardSequence` play / end_round, stage-2 arms), `deck` (each C3 `apply_tarot`,
  `DeckValuation._score`, `value`, `arcana_estimate`), `pack_estimates` (each `_pack_estimate`: the seen jokers exported
  as the live objects are at that moment, and the estimate).
- "cashout": the round_eval state before every CashOut, with `round_earnings.interest` and total.
- "end": play_seed's row.

Usage: shop_visits_py.py ARM FIRST_SEED N_GAMES OUT [--model RUN_DIR/final.zip] [--tag NAME]
  ARM one of C D C2 C2s D2 E2 C3 B. Without --model the hand player is ScriptedHandModel("greedy") on make_env() (the
  Stage 0 (ix) / facts section 8 driver); with --model (arm B, or run07_s1 + C) the model plays on
  make_env(honest_menu=True), as scripted_shop.run_job builds it. Seeds must be in 790301-791999 (decision 9)."""
from __future__ import annotations

import argparse
import json
import os
import pickle
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PORT = HERE.parents[4]
sys.path.insert(0, str(PORT / "tests" / "parity"))
import exporter as X  # noqa: E402  (puts the frozen scripts on sys.path)
import canon  # noqa: E402
import convert as CV  # noqa: E402

import balatro_wrappers as bw  # noqa: E402
import pure_score  # noqa: E402
import scripted_shop as ss  # noqa: E402
from evaluate import make_env  # noqa: E402
from hand_features import HAND_TYPES  # noqa: E402
from jackdaw.engine import card as card_module  # noqa: E402
from jackdaw.engine.economy import can_afford, spendable_dollars  # noqa: E402

SEED_BLOCK = (790301, 791999)
PY_AREAS = [a for a, _ in CV.AREAS]


def jsafe(v):
    return json.loads(json.dumps(canon.to_json_compatible(CV.plain(v))))


def ex_card(c, raw=None):
    return json.loads(json.dumps(canon.to_json_compatible(CV.export_card(c, raw))))


def sids_of(raw) -> list[int]:
    """42404f6 sort_ids in the converter's rank order (convert._renumber: areas + pending_deck_bottom)."""
    ids = {c.sort_id for a in PY_AREAS for c in raw.get(a) or []}
    ids |= {c.sort_id for c in raw.get("pending_deck_bottom") or []}
    return sorted(ids)


def card_view(c) -> dict:
    """The attributes the Stage 3 modules and 42404f6's encoders read off a Card (facts section 4)."""
    b = c.base
    ab = c.ability or {}
    return {"sort_id": c.sort_id, "center_key": c.center_key, "card_key": c.card_key, "cost": c.cost,
            "sell_cost": c.sell_cost, "base_cost": c.base_cost, "extra_cost": c.extra_cost,
            "ability": jsafe(ab), "edition": jsafe(c.edition) if c.edition else None, "seal": c.seal,
            "base": None if b is None else {"id": b.id, "suit": CV.plain(b.suit), "nominal": b.nominal,
                                            "value": CV.plain(b.rank)},
            "facing": c.facing, "debuff": bool(c.debuff), "eternal": bool(c.eternal),
            "perishable": bool(c.perishable), "perish_tally": c.perish_tally, "rental": bool(c.rental)}


def pyview(raw) -> dict:
    hl = raw["hand_levels"]
    rr, cr = raw.get("round_resets") or {}, raw.get("current_round") or {}
    return {
        "scalars": {k: jsafe(raw.get(k)) for k in ("dollars", "hand_size", "joker_slots", "consumable_slots",
                                                    "bankrupt_at", "interest_amount", "interest_cap", "chips",
                                                    "discards_left", "hands_left", "skips", "inflation",
                                                    "discount_percent", "rental_rate")},
        "probabilities": jsafe(raw.get("probabilities")),
        "round_resets": {k: jsafe(rr.get(k)) for k in ("ante", "hands", "discards", "blind_choices", "reroll_cost")},
        "current_round": {k: jsafe(cr.get(k)) for k in ("free_rerolls", "reroll_cost", "hands_left", "discards_left",
                                                        "discards_used")},
        "modifiers": jsafe(raw.get("modifiers", {})),
        "starting_params": jsafe(raw.get("starting_params", {})),
        "hand_levels": {str(ht): [hl.get_state(ht).level, hl.get_state(ht).chips, hl.get_state(ht).mult,
                                  hl.get_state(ht).played] for ht in HAND_TYPES},
        "areas": {a: [card_view(c) for c in raw.get(a) or []] for a in PY_AREAS},
    }


def helpers(raw) -> dict:
    from jackdaw.engine.blind import Blind
    from jackdaw.engine.data.prototypes import BOOSTERS
    from jackdaw.env.action_space import get_consumable_target_info
    rr = raw["round_resets"]
    out = {"spendable": spendable_dollars(raw), "most_played": str(getattr(raw["hand_levels"].most_played(), "value",
                                                                          raw["hand_levels"].most_played()))}
    try:
        out["boss_target"] = ss.boss_target(raw)
        out["bl_small"] = float(Blind.create("bl_small", rr["ante"], scaling=raw.get("modifiers", {}).get("scaling", 1),
                                             ante_scaling=raw["starting_params"].get("ante_scaling", 1.0)).chips)
    except Exception as e:  # noqa: BLE001
        out["boss_error"] = repr(e)
    out["can_afford"] = {a: [[int(c.cost), can_afford(raw, int(c.cost))] for c in raw.get(a) or []]
                         for a in ("shop_cards", "shop_boosters", "shop_vouchers")}
    out["boosters"] = {c.center_key: dict(BOOSTERS[c.center_key].config) for c in raw.get("shop_boosters") or []}
    out["targets"] = {c.center_key: list(get_consumable_target_info(c)) for a in ("pack_cards", "consumables")
                      for c in raw.get(a) or [] if (c.ability or {}).get("set") == "Tarot"}
    return out


class Rec:
    """The per-game recorder; `cur` is the record of the decision being computed (hooks append to it)."""

    def __init__(self, path):
        self.f = X.gz_writer(path)
        self.cur = None
        self.tracker = X.Tracker()
        self.step = 0

    def write(self, d):
        self.f.write(json.dumps(d) + "\n")


R: Rec | None = None


def log(kind, item):
    if R is not None and R.cur is not None:
        R.cur.setdefault(kind, []).append(item)


# ---------------------------------------------------------------------------------------------- hooks (read only)
_orig_passives = ss._passives


def passives_hook(raw, card, add):
    add_ = add
    hs_in = int(raw.get("hand_size", 8))
    fell = {"v": False}
    scratch_ok = True
    out = _orig_passives(raw, card, add_)
    # the fallback fires when add_to_deck / remove_from_deck raises: recompute on a copy to know whether it did
    try:
        c = ss._copy(card)
        scratch = {"hand_size": hs_in, "probabilities": dict(raw.get("probabilities") or {"normal": 1}),
                   "round_resets": ss._copy(raw.get("round_resets", {})), "current_round": ss._copy(raw.get("current_round", {})),
                   "bankrupt_at": raw.get("bankrupt_at", 0), "joker_slots": raw.get("joker_slots", 5),
                   "consumable_slots": raw.get("consumable_slots", 2), "interest_amount": raw.get("interest_amount", 1)}
        (c.add_to_deck if add_ else c.remove_from_deck)(scratch)
    except Exception:  # noqa: BLE001
        scratch_ok = False
    fell["v"] = not scratch_ok
    log("passives", {"hand_size_in": hs_in, "add": bool(add_), "sort_id": card.sort_id, "card": ex_card(card),
                     "out": [int(out[0]), jsafe(out[1])], "fallback": fell["v"]})
    return out


ss._passives = passives_hook

_orig_val_init = ss.Valuation.__init__


def val_init(self, raw, seed, n_hands=ss.N_HANDS, stage=1):
    _orig_val_init(self, raw, seed, n_hands, stage)
    draws = [d.tolist() for d in self.draws] if stage == 1 else [[d.tolist() for d in s] for s in self.draws]
    log("valuations", {"token": self._token, "seed": seed, "seed_base": self.seed_base, "stage": stage,
                       "n_hands": n_hands, "pool": [c.sort_id for c in self.cards], "max_size": self.max_size,
                       "target": self.target, "bl_small": float(self.blind.chips), "draws": draws})


ss.Valuation.__init__ = val_init

_orig_eval = ss.Valuation._eval


def eval_hook(self, jokers, levels=None, hand_size=None, probs=None):
    key, lv, hs, pr = self._key(jokers, levels, hand_size, probs)
    hit = key in self._boards
    out = _orig_eval(self, jokers, levels, hand_size, probs)
    if not hit:
        log("boards", {"token": self._token, "jokers": [j.sort_id for j in jokers],
                       "joker_cards": [ex_card(j) for j in jokers],
                       "levels": [list(lv.get(ht)) for ht in HAND_TYPES], "hand_size": hs,
                       "size": max(1, min(hs, self.max_size)), "probs": jsafe(pr),
                       "best": [float(x) for x in out[0]], "dollars": [float(x) for x in out[1]]})
    return out


ss.Valuation._eval = eval_hook

_orig_seq_play, _orig_seq_end = pure_score.BoardSequence.play, pure_score.BoardSequence.end_round


def seq_play(self, hand, combos, hands_left):
    res = _orig_seq_play(self, hand, combos, hands_left)
    log("seq", {"op": "play", "hand": [int(i) for i in hand], "n_combos": len(combos), "hands_left": hands_left,
                "total": res.total, "chips": res.chips, "mult": res.mult, "hand_type": str(res.hand_type),
                "dollars_earned": res.dollars_earned, "jokers_removed": [j.sort_id for j in res.jokers_removed],
                "state_dollars": self.state["dollars"], "hand_size": self.state["hand_size"]})
    return res


def seq_end(self, hands_left=0, discards_left=0):
    paid = _orig_seq_end(self, hands_left, discards_left)
    log("seq", {"op": "end_round", "hands_left": hands_left, "discards_left": discards_left, "paid": paid,
                "dollars": self.dollars, "state": jsafe({k: self.state[k] for k in ("hand_size", "dollars", "probabilities")}),
                "jokers": [ex_card(j) for j in self.jokers]})
    return paid


pure_score.BoardSequence.play, pure_score.BoardSequence.end_round = seq_play, seq_end

_orig_pack_est = ss.ShopController._pack_estimate


def pack_est(self, val, key, jokers, free):
    seen = [c for c in self._seen if all(c is not j for j in jokers)][-ss.SEEN_CAP:]
    out = _orig_pack_est(self, val, key, jokers, free)
    log("pack_estimates", {"key": key, "free": free, "held": [j.sort_id for j in jokers],
                           "seen_all": [c.sort_id for c in self._seen],
                           "seen": [[c.sort_id, ex_card(c), card_view(c)] for c in seen], "estimate": out})
    return out


ss.ShopController._pack_estimate = pack_est


def hook_deck():
    import deck_value as dv
    o_apply, o_score, o_value, o_arc = dv.apply_tarot, dv.DeckValuation._score, dv.DeckValuation.value, dv.DeckValuation.arcana_estimate

    def apply_tarot(tarot, pool, target_idx, raw):
        before = [ex_card(c) for c in pool]
        out = o_apply(tarot, pool, target_idx, raw)
        rec = {"op": "apply_tarot", "key": tarot.center_key, "targets": list(map(int, target_idx)), "result": None}
        if out is not None:
            after, destroyed = out
            rec["result"] = {"destroyed": destroyed, "changed": [[i, ex_card(c)] for i, c in enumerate(after)
                                                                 if ex_card(c) != before[i]]}
        log("deck", rec)
        return out

    def _score(self, cards, perms, removed):
        best = o_score(self, cards, perms, removed)
        log("deck", {"op": "score", "removed": sorted(int(i) for i in removed), "size": self.size,
                     "best": [float(x) for x in best]})
        return best

    def value(self, change, affected):
        v = o_value(self, change, affected)
        aff = tuple(sorted(set(affected)))
        rec = {"op": "value", "affected": list(aff), "p_hit": self.p_hit(aff) if aff else 0.0, "value": v,
               "n": self.n, "size": self.size, "seed": self.seed}
        logged = self.__dict__.setdefault("_logged_perms", set())
        if aff in self._draws and aff not in logged:      # the conditional permutations, once per affected set
            logged.add(aff)
            rec["perms"] = [[int(i) for i in p] for p in self._draws[aff]]
        log("deck", rec)
        return v

    def arcana(self, booster_key, free_choices=None):
        v = o_arc(self, booster_key, free_choices)
        log("deck", {"op": "arcana_estimate", "key": booster_key, "free_choices": free_choices, "value": v})
        return v

    dv.apply_tarot, dv.DeckValuation._score, dv.DeckValuation.value, dv.DeckValuation.arcana_estimate = apply_tarot, _score, value, arcana


hook_deck()

_orig_event = ss._event


def event_hook(raw, phase, fa, seed, rule):
    e = _orig_event(raw, phase, fa, seed, rule)
    if R is not None and R.cur is not None and R.cur.get("event") is None:
        R.cur["event"] = jsafe(e)
    return e


ss._event = event_hook


def decision_record(ctrl, raw, phase, mask, table, kind):
    return {"kind": "decision", "seed": ctrl.episode_seed, "step": R.step, "phase": phase, "visit": len(ctrl.visits),
            "arm": ctrl.arm, "via": kind, "mask": [bool(x) for x in mask], "table": [X.fa(a) for a in table]}


def finish_decision(ctrl, raw, rec, action_index):
    """Export the state the decision was taken on, after the decision (the hooks may not change it: guarded)."""
    with X.Guard(raw):
        from jackdaw.env.action_space import factored_to_engine_action
        table = R.cur_table
        nxt = factored_to_engine_action(table[action_index], raw) if action_index < len(table) else None
        rec["snap"] = X.snap(raw, R.tracker.hist) if nxt is None else json.loads(json.dumps(canon.to_json_compatible(
            CV.convert(raw, R.tracker.hist, next_action=nxt))))
        rec["sids"] = sids_of(raw)
        assert len(rec["sids"]) == rec["snap"]["sim"]["next_sort_id"] - 1, "sort_id rank map"
        rec["helpers"] = helpers(raw)
        rec["pyview"] = pyview(raw)
        p = ctrl._pending
        rec["pending"] = None if p is None else [p[0], p[1].sort_id, p[2]]
        rec["seen"] = [c.sort_id for c in ctrl._seen]


_orig_act, _orig_restrict, _orig_record = ss.ShopController.act, ss.ShopController.restrict, ss.ShopController.record_action


def act_hook(self, raw, phase, mask, table):
    if not self.scripted or phase not in ss.SHOP_PHASES:
        return _orig_act(self, raw, phase, mask, table)
    R.cur = decision_record(self, raw, phase, mask, table, "act")
    R.cur_table = table
    fp = {k: pickle.dumps(v, protocol=pickle.HIGHEST_PROTOCOL) for k, v in raw.items()}
    t0 = time.perf_counter()
    out = _orig_act(self, raw, phase, mask, table)
    R.cur["seconds"] = time.perf_counter() - t0
    R.cur["live_changed"] = sorted(k for k, v in raw.items() if pickle.dumps(v, protocol=pickle.HIGHEST_PROTOCOL) != fp.get(k))
    R.cur["decision"], R.cur["rule"] = int(out[0]), out[1]
    R.pending_rec = R.cur
    return out


def restrict_hook(self, raw, phase, mask, table):
    out = _orig_restrict(self, raw, phase, mask, table)
    if self.scripted or not self.money or phase != "shop":
        return out
    R.cur = decision_record(self, raw, phase, mask, table, "restrict")
    R.cur_table = table
    R.cur["restricted"] = [bool(x) for x in out]
    R.pending_rec = R.cur
    return out


def record_hook(self, raw, phase, fa, rule=""):
    if int(fa.action_type) == 4:                      # CashOut: the round_eval state and 42404f6's interest
        re = raw.get("round_earnings")
        with X.Guard(raw):
            R.write({"kind": "cashout", "seed": self.episode_seed, "step": R.step, "snap": X.snap(raw, R.tracker.hist),
                     "interest": int(getattr(re, "interest", 0) or 0) if re is not None else None,
                     "total": int(getattr(re, "total", 0) or 0) if re is not None else None,
                     "dollars": raw.get("dollars"), "rental": [bool(j.ability.get("rental")) for j in raw.get("jokers") or []],
                     "debuff": [bool(j.debuff) for j in raw.get("jokers") or []]})
    return _orig_record(self, raw, phase, fa, rule)


ss.ShopController.act, ss.ShopController.restrict, ss.ShopController.record_action = act_hook, restrict_hook, record_hook


def step_hook():
    """RunWrapper.step: the tracker sees every engine step; a decision record is completed and written on the step
    that takes its action (the model's choice under arm B's mask is known only then)."""
    from jackdaw.env.action_space import factored_to_engine_action
    orig = bw.RunWrapper.step

    def step(self, action):
        raw = self.raw_state
        table = self.action_table
        rec = getattr(R, "pending_rec", None)
        if rec is not None:
            if rec.get("decision") is None:
                rec["decision"] = int(action)
            finish_decision(R.ctrl, raw, rec, int(action))
            R.write(rec)
            R.pending_rec, R.cur = None, None
        if int(action) < len(table):
            R.tracker.before(raw, factored_to_engine_action(table[int(action)], raw))
            out = orig(self, action)
            R.tracker.after(self.raw_state)
        else:
            out = orig(self, action)
        R.tracker.observe(self.raw_state)
        R.step += 1
        return out
    bw.RunWrapper.step = step


step_hook()


def main():
    global R
    ap = argparse.ArgumentParser()
    ap.add_argument("arm")
    ap.add_argument("first", type=int)
    ap.add_argument("n", type=int)
    ap.add_argument("out")
    ap.add_argument("--model", default=None)
    ap.add_argument("--tag", default=None)
    a = ap.parse_args()
    seeds = list(range(a.first, a.first + a.n))
    assert all(SEED_BLOCK[0] <= s <= SEED_BLOCK[1] and not X.forbidden(s) for s in seeds), seeds
    tag = a.tag or (a.arm if a.model is None else f"{Path(a.model).parent.name}_{a.arm}")
    od = Path(a.out) / tag
    od.mkdir(parents=True, exist_ok=True)
    assert pure_score.rng_mode() == "copy"
    if a.model is None:
        from lookahead_shop_panel import ScriptedHandModel
        env = make_env()
        model = ScriptedHandModel("greedy")
        model.bind(env)
    else:
        from sb3_contrib import MaskablePPO
        model = MaskablePPO.load(a.model, device="cpu")
        env = make_env(honest_menu=True, **ss.recipe_flags(Path(a.model).parent.name))
    ctrl = ss.ShopController(a.arm)
    for seed in seeds:
        path = od / f"s{seed}.jsonl.gz"
        card_module.reset_sort_id_counter()
        R = Rec(path)
        R.ctrl = ctrl
        R.pending_rec = None
        if a.model is None:
            model.start(seed)
        t0 = time.perf_counter()
        orig_reset = env.reset

        def reset(*args, **kw):
            out = orig_reset(*args, **kw)
            R.tracker = X.Tracker()
            R.tracker.observe(bw.run_wrapper_of(env).raw_state)
            return out
        env.reset = reset
        row = ss.play_seed(env, model, ctrl, seed, events=[])
        env.reset = orig_reset
        R.write({"kind": "end", "seed": seed, "arm": a.arm, "tag": tag, "model": a.model, "row": jsafe(row),
                 "seconds": time.perf_counter() - t0})
        R.f.close()
        print(json.dumps({"seed": seed, "tag": tag, "blinds": row["blinds"], "ante": row["ante"],
                          "visits": row["shop_visits"], "s": round(time.perf_counter() - t0, 1)}), flush=True)


if __name__ == "__main__":
    main()
