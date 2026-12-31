"""The games of a v3 evaluation (`v3_eval.py`): the network plays every decision on the native route and the readers
record it. No script acts in the game, there is no arm table, and no rule module is imported (AO cut, 18 Dec 2026,
notes/decisions/v3/ao_cut/design.md). The one arm played is `V3`.

Before the cut these games ran through `rust_shop_panel.run_job` and `rust_scripted_shop.play_seed` with every rule
switched off. This module keeps exactly what that path wrote for arm V3, so outputs, checkpoints and resume are
unchanged (proof: notes/decisions/v3/ao_cut/proof/):
- Readers, outermost first: `HandEventWrapper` > `v3_eval.MechanicsWrapper` > `BlindRecorder` > `JokerOrderRecorder`
  (with the joker-order check on) > `CrashCaptureWrapper` > the native face (`native_eval.make_env`).
- Per game (`play_game`): one greedy `model.predict(obs, action_masks=mask, deterministic=True)` and one `env.step`
  per decision on the env's own mask; the 22-key row (`ROW` order), its shop `visits` (`VISIT` fields), `interest`
  at each CashOut and one `events` row per action in the shop phases. Fields the old shop controller filled only for
  its scripted arms keep their empty values (0, 0.0, NaN) so rows stay byte-identical.
- Per job (`run_job`): `<ckpt>/<agent>_V3<tag>.jsonl`, one JSON line per finished game; a restart reuses the lines
  whose `thresholds` and `identity` match, stops on a torn line or on a line with the same thresholds and another
  identity, and skips lines with other thresholds. `THRESHOLDS` is the old shop controller's default, kept as a
  constant because every line and `results.json` carry it.
- With `offer_log` in the source (`v3_eval.py --offer-log`), each line also holds `offers`: one row per shelf or opened
  pack the shop showed (`HandEventWrapper._offer`). It only reads snapshots; the games are the same with it on or off
  (tests/test_v3_play.py).
- `chunk_jobs` / `merge_chunks`: contiguous deal ranges per copy (larger first) and their merge, sorted by deal.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import gymnasium as gym

ROOT = Path(__file__).resolve().parents[1]
ARM = "V3"
THRESHOLDS = {"buy_bar": 0.01, "swap_margin": 0.3, "econ_discount": 0.5}
SHOP_PHASES = ("shop", "pack_opening")
SNAPSHOT_PHASES = (*SHOP_PHASES, "round_eval")
CASH_OUT, REROLL, BUY, SELL_JOKER, USE_CONSUMABLE, OPEN, PICK = 4, 5, 8, 9, 11, 13, 14
OFFER_AREA = {"shop": "shop_jokers", "pack_opening": "pack_cards"}
TAKES = {BUY: "shop", 22: "shop", PICK: "pack_opening"}                    # 22 is BuyAndUse
HAND_PHASE_TYPES = {SELL_JOKER: "SellJoker", USE_CONSUMABLE: "UseConsumable"}
TARGET_LIST = {"BuyCard": "shop_cards", "RedeemVoucher": "shop_vouchers", "OpenBooster": "shop_boosters",
               "SellJoker": "jokers", "SellConsumable": "consumables", "UseConsumable": "consumables",
               "PickPackCard": "pack_cards"}
TARGET_AREA_D = {"BuyCard": "shop_jokers", "RedeemVoucher": "shop_vouchers", "OpenBooster": "shop_booster",
                 "SellJoker": "jokers", "SellConsumable": "consumables", "UseConsumable": "consumables",
                 "PickPackCard": "pack_cards"}
SCORE_CHECK = ("checks", "matches", "mismatch_random", "mismatch_view", "mismatch_unexplained")
VISIT = {"ante": 0, "dollars_in": 0, "reserve": 0, "joker_buys": 0, "planet_buys": 0, "pack_picks": 0,
         "packs_opened": 0, "swaps": 0, "exceptions": 0, "pack_estimates": 0, "packs_declined": 0, "rerolls": 0,
         "reroll_spend": 0, "valuations": 0, "valuation_seconds": 0.0, "decision_seconds": 0.0, "decisions": 0,
         "best_vpd": float("nan"), "best_swap_delta": float("nan"), "best_value": float("nan"), "econ_buys": 0,
         "rule_actions": 0}
RECORDER_STREAMS = ("blinds", "hands", "game_end")
GAME_STREAMS = (*RECORDER_STREAMS, "af_changes", "af_sales", "mech", "joker_order")   # every checkpoint line
STREAMS = ("events", "hand_events", "offers", *RECORDER_STREAMS, "af_changes", "af_sales", "ao_log", "lh_log",
           "ld_log", "mech", "joker_order")                                          # merged per copy


# ------------------------------------------------------------------------------------------------------- per game
def item(card) -> tuple[str, str]:
    """(key, set) of a snapshot card (`rust_shop_state` raw): its center key, and its set from jackdaw's centers."""
    ability = getattr(card, "ability", None) or {}
    key = getattr(card, "center_key", None) or ability.get("name") or type(card).__name__
    kind = ability.get("set") or ("Booster" if str(key).startswith("p_") else "Voucher" if str(key).startswith("v_") else "?")
    return str(key), str(kind)


def _set(card) -> str:
    return str((getattr(card, "ability", None) or {}).get("set", ""))


def item_from_dict(card: dict, centers: dict) -> tuple[str, str]:
    """(key, set) of a snapshot card dict without building an RsCard."""
    center_key = card.get("center")
    center = centers.get(center_key, {}) if center_key is not None else {}
    key = center_key or center.get("name", "") or "RsCard"
    kind = center.get("set") or ("Booster" if str(key).startswith("p_") else "Voucher" if str(key).startswith("v_") else "?")
    return str(key), str(kind)


def _set_from_dict(card: dict, centers: dict) -> str:
    return str(centers.get(card.get("center"), {}).get("set", ""))


def _round_interest_d(d: dict) -> int:
    g = d["game"]
    money = g.get("dollars", 0)
    if money < 5 or (d.get("modifiers") or {}).get("no_interest"):
        return 0
    return int(g.get("interest_amount", 1)) * int(min(money // 5, g.get("interest_cap", 25) // 5))


def _event_from_dict(d: dict, phase: str, fa, seed: int, centers: dict, action_type_cls) -> dict:
    name = action_type_cls(fa.action_type).name
    key, kind, cost = "", "", ""
    area = TARGET_AREA_D.get(name)
    if area is not None and fa.entity_target is not None:
        pool = d["areas"][area]
        if fa.entity_target < len(pool):
            card = pool[fa.entity_target]
            key, kind = item_from_dict(card, centers)
            cost = (card.get("costs") or {}).get("cost")
    if name == "Reroll":
        cr = d.get("current_round") or {}
        cost = 0 if cr.get("free_rerolls", 0) > 0 else cr.get("reroll_cost", 5)
    return {"seed": seed, "ante": int((d.get("round_resets") or {}).get("ante", 0) or 0), "phase": phase,
            "action": name, "key": key, "set": kind, "cost": cost, "dollars": int(d["game"].get("dollars", 0)),
            "rule": ""}


def _count_action_from_dict(d: dict, phase: str, fa, visits: list[dict], interest: list, centers: dict) -> None:
    t = int(fa.action_type)
    if t == CASH_OUT:
        interest.append(_round_interest_d(d))
    if phase not in SHOP_PHASES or not visits:
        return
    v = visits[-1]
    if t == REROLL:
        cr = d.get("current_round") or {}
        v["rerolls"] += 1
        v["reroll_spend"] += 0 if cr.get("free_rerolls", 0) > 0 else int(cr.get("reroll_cost", 5))
    elif t == BUY and fa.entity_target is not None:
        kind = _set_from_dict(d["areas"]["shop_jokers"][fa.entity_target], centers)
        if kind == "Joker":
            v["joker_buys"] += 1
        elif kind == "Planet":
            v["planet_buys"] += 1
    elif t == PICK and fa.entity_target is not None and _set_from_dict(d["areas"]["pack_cards"][fa.entity_target], centers) == "Joker":
        v["pack_picks"] += 1
    elif t == OPEN:
        v["packs_opened"] += 1


def event(raw: dict, phase: str, fa, seed: int) -> dict:
    """One shop-phase row: the action, its target's key, set and cost, and the dollars before it."""
    from jackdaw.env import ActionType
    name = ActionType(fa.action_type).name
    key, kind, cost = "", "", ""
    lst = TARGET_LIST.get(name)
    if lst is not None and fa.entity_target is not None:
        pool = raw.get(lst) or []
        if fa.entity_target < len(pool):
            key, kind = item(pool[fa.entity_target])
            cost = getattr(pool[fa.entity_target], "cost", "")
    if name == "Reroll":
        cr = raw.get("current_round", {})
        cost = 0 if cr.get("free_rerolls", 0) > 0 else cr.get("reroll_cost", 5)
    return {"seed": seed, "ante": int(raw.get("round_resets", {}).get("ante", 0) or 0), "phase": phase, "action": name,
            "key": key, "set": kind, "cost": cost, "dollars": int(raw.get("dollars", 0)), "rule": ""}


def count_action(raw: dict, phase: str, fa, visits: list[dict], interest: list) -> None:
    """A CashOut's interest; in the shop phases, the open visit's rerolls, reroll spend, Joker and Planet buys, Joker
    picks from packs and packs opened (a pack opened from a tag counts on the last shop visit)."""
    import rust_shop_state as rs3
    t = int(fa.action_type)
    if t == CASH_OUT:
        interest.append(rs3.round_interest(raw, rental_paid=True))
    if phase not in SHOP_PHASES or not visits:
        return
    v = visits[-1]
    if t == REROLL:
        cr = raw.get("current_round", {}) or {}
        v["rerolls"] += 1
        v["reroll_spend"] += 0 if cr.get("free_rerolls", 0) > 0 else int(cr.get("reroll_cost", 5))
    elif t == BUY and fa.entity_target is not None:
        kind = _set(raw["shop_cards"][fa.entity_target])
        if kind == "Joker":
            v["joker_buys"] += 1
        elif kind == "Planet":
            v["planet_buys"] += 1
    elif t == PICK and fa.entity_target is not None and _set(raw["pack_cards"][fa.entity_target]) == "Joker":
        v["pack_picks"] += 1
    elif t == OPEN:
        v["packs_opened"] += 1


def _build_game_row(seed: int, info: dict, steps: int, masked_taken: int, hand_decisions: int, hand_over_8: int,
                    cards_over_8: int, table_full: int, visits: list[dict], interest: list, rw, centers: dict,
                    rs3) -> dict:
    jokers = [item_from_dict(j, centers)[0] for j in rs3.snapshot_of(rw.cache).d["areas"]["jokers"]]
    return {"seed": seed, "blinds": int(info.get("run/blinds_beaten", 0)), "ante": int(info.get("run/ante", 1)),
            "won": int(bool(info.get("run/won", False))), "steps": steps, "dead_end": int("run/dead_end" in info),
            "masked_taken": masked_taken, "hand_decisions": hand_decisions, "hand_size_over_8": hand_over_8,
            "hand_cards_over_8": cards_over_8, "hand_table_full": table_full, "jokers_at_end": " ".join(jokers),
            "n_jokers_at_end": len(jokers), "shop_visits": len(visits),
            "dollars_at_shops": " ".join(str(v["dollars_in"]) for v in visits),
            "interest": " ".join(map(str, interest)),
            **{f"score_{k}": int(info.get(f"score/{k}", 0)) for k in SCORE_CHECK},
            "visits": visits}


def play_game(env, model, seed: int, events: list, trace: list | None = None, actor=None) -> dict:
    """One greedy game on `env` (a `reader_stack` env): its row; shop-phase rows go to `events`, and with `trace` a
    (step, action, state hash after the step) per step."""
    from jackdaw.env import ActionType

    import rust_shop_state as rs3
    from native_eval import run_of
    from v3_shapes import V3_HAND
    rw = run_of(env)
    centers = rs3._centers()  # noqa: SLF001
    obs, info = env.reset(seed=seed)
    visits: list[dict] = []
    interest: list = []
    last_phase = None
    done = False
    steps = masked_taken = hand_decisions = hand_over_8 = cards_over_8 = table_full = 0
    while not done:
        phase = rw._phase()  # noqa: SLF001
        table = rw.action_table
        d = rs3.snapshot_of(rw.cache).d if phase in SHOP_PHASES else None
        if phase == "shop" and last_phase not in SHOP_PHASES:
            visits.append({**VISIT, "ante": int(d["round_resets"]["ante"]), "dollars_in": int(d["game"].get("dollars", 0))})
        last_phase = phase
        mask = env.action_masks()
        if actor is not None:
            a = actor.predict_one(obs, mask)
        else:
            a = int(model.predict(obs, action_masks=mask, deterministic=True)[0])
        masked_taken += int(not mask[a])
        is_substep = (
            ("pending" in obs and float(obs["pending"][0]) <= 0.5)
            or ("hand_pending" in obs and float(obs["hand_pending"][0]) <= 0.5)
            or ("tarot_pending" in obs and float(obs["tarot_pending"][0]) > 0.5)
        )
        if phase == "selecting_hand" and not is_substep:
            size = round(float(obs["global"][15]) * 15)
            hand_decisions += 1
            hand_over_8 += int(size > 8)
            if size <= 8:
                if "v3" in obs:
                    cards_over_8 += int(round(float(obs["v3"][V3_HAND]) * 16) > 8)
                else:
                    cards_over_8 += int(len(rs3.snapshot_of(rw.cache).d["areas"]["hand"]) > 8)
            table_full += int(len(table) >= len(mask))
        fa = rw.committed_action(a) if ("tarot_pending" in obs or "hand_pending" in obs) else (table[a] if a < len(table) else None)
        if fa is not None:
            if d is not None:
                if not ("pending" in obs and int(fa.action_type) == 15) and not ("hand_pending" in obs and int(fa.action_type) == 17):
                    ev_row = _event_from_dict(d, phase, fa, seed, centers, ActionType)
                    if "tarot_pending" in obs and fa.card_target is not None:
                        ev_row["targets"] = list(fa.card_target)
                    events.append(ev_row)
                    _count_action_from_dict(d, phase, fa, visits, interest, centers)
            elif phase == "round_eval" and int(fa.action_type) == CASH_OUT:
                d = rs3.snapshot_of(rw.cache).d
                _count_action_from_dict(d, phase, fa, visits, interest, centers)
        obs, _, term, trunc, info = env.step(a)
        if trace is not None:
            trace.append((steps, a, rw.cache.game.state_hash()))
        steps += 1
        done = term or trunc
    return _build_game_row(seed, info, steps, masked_taken, hand_decisions, hand_over_8, cards_over_8, table_full,
                           visits, interest, rw, centers, rs3)


def _play_games_batched(make_slot_env, actor, seeds: list[int], ckpt_path: Path | None, ident: dict,
                        batch_size: int, fast_amx: bool = False) -> dict[int, dict]:
    """Play `seeds` across `min(batch_size, len(seeds))` in-flight envs with batched AMX greedy inference.
    Returns `{seed: {"row": ..., "events": ..., "hand_events": ..., **got}}`; writes each finished game to `ckpt_path`."""
    from jackdaw.env import ActionType

    import rust_shop_state as rs3
    from native_eval import run_of
    from v3_shapes import V3_HAND

    centers = rs3._centers()  # noqa: SLF001
    n_slots = min(max(1, int(batch_size)), len(seeds))
    seed_iter = iter(seeds)

    def _init_slot(env, rec, mech, jo, rw, seed: int) -> dict:
        env.events = []
        obs, _ = env.reset(seed=seed)
        return {"env": env, "rec": rec, "mech": mech, "jo": jo, "rw": rw, "seed": seed, "obs": obs,
                "visits": [], "interest": [], "last_phase": None, "steps": 0, "masked_taken": 0,
                "hand_decisions": 0, "hand_over_8": 0, "cards_over_8": 0, "table_full": 0,
                "events": []}

    last_ckpt_t = time.perf_counter()
    slots: list[dict] = []
    for _ in range(n_slots):
        env, rec, mech, jo = make_slot_env()
        rw = run_of(env)
        slots.append(_init_slot(env, rec, mech, jo, rw, next(seed_iter)))

    finished: dict[int, dict] = {}
    ckpt_f = open(ckpt_path, "a") if ckpt_path is not None else None
    try:
        while slots:
            obs_list = [s["obs"] for s in slots]
            masks_list = [s["env"].action_masks() for s in slots]
            actions = actor.predict_batch(obs_list, masks_list)
            next_slots: list[dict] = []
            for s, mask, a in zip(slots, masks_list, actions):
                env, rw, obs, seed = s["env"], s["rw"], s["obs"], s["seed"]
                phase = rw._phase()  # noqa: SLF001
                table = rw.action_table
                d = rs3.snapshot_of(rw.cache).d if phase in SHOP_PHASES else None
                if phase == "shop" and s["last_phase"] not in SHOP_PHASES:
                    s["visits"].append({**VISIT, "ante": int(d["round_resets"]["ante"]),
                                        "dollars_in": int(d["game"].get("dollars", 0))})
                s["last_phase"] = phase
                s["masked_taken"] += int(not mask[a])
                is_substep = (
                    ("pending" in obs and float(obs["pending"][0]) <= 0.5)
                    or ("hand_pending" in obs and float(obs["hand_pending"][0]) <= 0.5)
                    or ("tarot_pending" in obs and float(obs["tarot_pending"][0]) > 0.5)
                )
                if phase == "selecting_hand" and not is_substep:
                    size = round(float(obs["global"][15]) * 15)
                    s["hand_decisions"] += 1
                    s["hand_over_8"] += int(size > 8)
                    if size <= 8:
                        if "v3" in obs:
                            s["cards_over_8"] += int(round(float(obs["v3"][V3_HAND]) * 16) > 8)
                        else:
                            s["cards_over_8"] += int(len(rs3.snapshot_of(rw.cache).d["areas"]["hand"]) > 8)
                    s["table_full"] += int(len(table) >= len(mask))
                fa = rw.committed_action(a) if ("tarot_pending" in obs or "hand_pending" in obs) else (table[a] if a < len(table) else None)
                if fa is not None:
                    if d is not None:
                        if not ("pending" in obs and int(fa.action_type) == 15) and not ("hand_pending" in obs and int(fa.action_type) == 17):
                            ev_row = _event_from_dict(d, phase, fa, seed, centers, ActionType)
                            if "tarot_pending" in obs and fa.card_target is not None:
                                ev_row["targets"] = list(fa.card_target)
                            s["events"].append(ev_row)
                            _count_action_from_dict(d, phase, fa, s["visits"], s["interest"], centers)
                    elif phase == "round_eval" and int(fa.action_type) == CASH_OUT:
                        d = rs3.snapshot_of(rw.cache).d
                        _count_action_from_dict(d, phase, fa, s["visits"], s["interest"], centers)
                next_obs, _, term, trunc, info = env.step(a)
                s["steps"] += 1
                if term or trunc:
                    row = _build_game_row(seed, info, s["steps"], s["masked_taken"], s["hand_decisions"],
                                          s["hand_over_8"], s["cards_over_8"], s["table_full"], s["visits"],
                                          s["interest"], rw, centers, rs3)
                    jo = s["jo"]
                    got = {**s["rec"].streams(), "af_changes": [], "af_sales": [], "mech": [s["mech"].game_row(seed)],
                           "joker_order": [] if jo is None else list(jo.rows)}
                    if env.offer_log:
                        got["offers"] = list(env.offers)
                    ev = s["events"]
                    hand_ev = list(env.events)
                    finished[seed] = {"row": row, "events": ev, "hand_events": hand_ev, **got}
                    if ckpt_f is not None:
                        now = time.perf_counter()
                        rec_line = {"thresholds": THRESHOLDS, "identity": ident, "row": row, "events": ev,
                                    "hand_events": hand_ev, **got, "seconds": now - last_ckpt_t}
                        if fast_amx:
                            rec_line["fast_amx"] = True
                        ckpt_f.write(json.dumps(rec_line) + "\n")
                        ckpt_f.flush()
                        last_ckpt_t = now
                    nxt = next(seed_iter, None)
                    if nxt is not None:
                        next_slots.append(_init_slot(env, s["rec"], s["mech"], jo, rw, nxt))
                else:
                    s["obs"] = next_obs
                    next_slots.append(s)
            slots = next_slots
    finally:
        if ckpt_f is not None:
            ckpt_f.close()
    return finished


class HandEventWrapper(gym.Wrapper):
    """Logs SellJoker and UseConsumable taken in `selecting_hand` into `self.events` (a list the caller resets per
    game) and, with `offer_log`, what the shop showed into `self.offers` (reset per game here); every call passes
    through unchanged."""

    def __init__(self, env: gym.Env, offer_log: bool = False) -> None:
        super().__init__(env)
        self.events: list[dict] = []
        self.offer_log = offer_log
        self.offers: list[dict] = []
        self._shown: dict[int, dict] = {}          # sort_id -> the logged card
        self.seed = None
        self._rw_cache = None

    def action_masks(self):
        return self.env.action_masks()

    def reset(self, **kw):
        self.seed = kw.get("seed")
        self.offers, self._shown = [], {}
        return self.env.reset(**kw)

    def _offer(self, rw, phase: str, action: int) -> None:
        """Before the step: a row with the cards not shown before in this game (a new visit, a reroll, an opened pack, a
        slot added by a voucher), so each card is logged once. A card becomes `affordable` when the game would let the
        agent pay for it at any decision while it is on show (debt limit included; a pick from an open pack is free),
        and `taken` when this action buys or picks it."""
        import blind_recorder as br
        import rust_shop_state as rs3
        d = rs3.snapshot_of(rw.cache).d
        cards = d["areas"][OFFER_AREA[phase]]
        new = []
        for c in cards:
            cost = (c.get("costs") or {}).get("cost")
            if c["sort_id"] not in self._shown:
                key, kind = item_from_dict(c, rs3._centers())  # noqa: SLF001
                self._shown[c["sort_id"]] = {"key": key, "set": kind, "cost": cost, "affordable": False, "taken": False,
                                             "edition": br._edition(c.get("edition"))}  # noqa: SLF001
                new.append(self._shown[c["sort_id"]])
            if phase == "pack_opening" or rs3.can_afford(d["game"], cost):
                self._shown[c["sort_id"]]["affordable"] = True
        if new:
            self.offers.append({"seed": self.seed, "ante": int(d["round_resets"]["ante"]), "phase": phase,
                                "dollars": int(d["game"]["dollars"]), "jokers": len(d["areas"]["jokers"]),
                                "joker_slots": int(d["game"]["joker_slots"]), "cards": new})
        fa = rw.committed_action(action)
        if fa is not None and TAKES.get(int(fa.action_type)) == phase and fa.entity_target is not None:
            self._shown[cards[fa.entity_target]["sort_id"]]["taken"] = True

    def step(self, action):
        rw = self._rw_cache
        if rw is None:
            from native_eval import run_of
            rw = self._rw_cache = run_of(self.env)
        phase = rw._phase()  # noqa: SLF001
        if self.offer_log and phase in OFFER_AREA:
            self._offer(rw, phase, int(action))
        if phase == "selecting_hand":
            is_tarot = bool(getattr(getattr(rw, "native", None), "tarot_steps", False))
            if is_tarot:
                fa = rw.committed_action(int(action))
            else:
                table = rw.action_table
                fa = table[int(action)] if int(action) < len(table) else None
            t = int(fa.action_type) if fa is not None else -1
            if t in HAND_PHASE_TYPES:
                ev = {"seed": self.seed, **hand_event(rw, t, fa.entity_target)}
                if is_tarot and fa.card_target is not None:
                    ev["targets"] = list(fa.card_target)
                self.events.append(ev)
        return self.env.step(action)


def hand_event(rw, t: int, e: int | None) -> dict:
    """A hand-phase sale or use, read from the decision's snapshot: the card's `center` and edition type."""
    import blind_recorder as br
    import rust_shop_state as rs3
    d = rs3.snapshot_of(rw.cache).d
    pool = d["areas"]["jokers"] if t == SELL_JOKER else d["areas"]["consumables"]
    card = pool[e] if e is not None and e < len(pool) else {}
    return {"ante": int(d["round_resets"]["ante"]), "phase": "selecting_hand", "action": HAND_PHASE_TYPES[t],
            "key": str(card.get("center") or ""), "edition": br._edition(card.get("edition")),  # noqa: SLF001
            "dollars": int(d["game"]["dollars"]), "boss": bool((d.get("blind") or {}).get("boss", False))}


def reader_stack(base_env: gym.Env, source: str, joker_order: bool = True, offer_log: bool = False) -> tuple:
    """(env, BlindRecorder, MechanicsWrapper, JokerOrderRecorder or None) over a native face."""
    from blind_recorder import BlindRecorder
    from crash_capture import CrashCaptureWrapper
    from v3_eval import MechanicsWrapper
    inner = CrashCaptureWrapper(base_env, source=source)
    jo = None
    if joker_order:
        import joker_order_check as joc
        inner = jo = joc.JokerOrderRecorder(inner)
    rec = BlindRecorder(inner)
    mech = MechanicsWrapper(rec)
    return HandEventWrapper(mech, offer_log), rec, mech, jo


# ------------------------------------------------------------------------------------------------------- per copy
def training_run_dir(model_path: str, root: Path | None = None) -> Path:
    """The training run folder of a model path: the zip's folder, or its parent for a `ckpt/` milestone checkpoint."""
    p = Path(ROOT if root is None else root) / model_path
    return p.parent.parent if p.parent.name == "ckpt" else p.parent


def manifest_obs_version(model_path: str, root: Path | None = None) -> str:
    """The obs version the training manifest beside the model records: `args.obs_version` (v1 by absence) and
    `engine.obs_version` (v1 by absence) must agree in the launch and in every recovery entry, on one version; a
    missing or unreadable manifest refuses (SystemExit)."""
    mp = training_run_dir(model_path, root) / "manifest.json"
    if not mp.exists():
        raise SystemExit(f"{model_path}: no training manifest {mp}")
    try:
        m = json.loads(mp.read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise SystemExit(f"{model_path}: training manifest {mp} unreadable ({e})") from None
    seen = set()
    for i, entry in enumerate([m, *(m.get("recoveries") or [])]):
        a = (entry.get("args") or {}).get("obs_version", "v1")
        e = (entry.get("engine") or {}).get("obs_version", "v1")
        if a != e:
            raise SystemExit(f"{model_path}: training manifest {'launch' if i == 0 else f'recovery {i}'} records "
                             f"args.obs_version {a!r} but engine.obs_version {e!r}")
        seen.add(a)
    if len(seen) != 1:
        raise SystemExit(f"{model_path}: training manifest records several obs versions {sorted(seen)}")
    return seen.pop()


def identity(model_path: str, flags: dict, trained: str, joker_order: bool = True) -> dict:
    """What a cached game depends on besides its deal and the thresholds: the model's sha256, the native engine block,
    the env flags, the crate's bell guard, the scoring code's sha256s (`native_eval.code_pins`), the joker-order
    check's setting and configuration, the mechanics row's version, the blind recorder's configuration and the obs
    versions with this checkout's v2 digest."""
    import balatro_native as bn
    import blind_recorder as br
    import joker_order_check as joc
    import native_eval as ne
    import public_view as pv
    import v3_eval as ve
    return {"model_sha256": hashlib.sha256((ROOT / model_path).read_bytes()).hexdigest(),
            "engine": ne.engine_block(), "flags": dict(sorted(flags.items())),
            "bell_guard": int(bn.BELL_GUARD_VERSION), "code": ne.code_pins(),
            "joker_order": {"on": bool(joker_order), **joc.config()}, "mech": {"version": ve.MECH_VERSION},
            "recorder": br.CONFIG,
            "obs": {"eval_obs_version": flags["obs_version"], "trained_obs_version": trained,
                    "v2_digest": pv.digest(), "exposure": False}}


def refuse_scripted_policy(model, where: str) -> None:
    """The network plays its own greedy choice everywhere: a loaded policy with a sell rule
    (`shop_head.ShopHeadPolicy.sell_rule`) is refused before any game is played or any cached row is used."""
    rule = getattr(model.policy, "sell_rule", None)
    if rule is not None:
        raise SystemExit(f"{where}: arm {ARM} plays the network's own choices; this policy has sell_rule {rule!r}")


def cached_games(path: Path, ident: dict, fast_amx: bool = False) -> dict[int, dict]:
    """The reusable lines of a checkpoint file, by deal (a repeated deal keeps its last line)."""
    done: dict[int, dict] = {}
    if not path.exists():
        return done
    want_fast = bool(fast_amx)
    for i, line in enumerate(open(path)):
        if not line.strip():
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError as e:
            raise SystemExit(f"{path} line {i + 1} is not a whole JSON line ({e}); the cell cannot be resumed: restart "
                             f"the whole --out from its deal list into a new --out") from None
        if d.get("thresholds") == THRESHOLDS and d.get("identity") == ident:
            if d.get("fast_amx", False) is not want_fast:
                raise SystemExit(f"{path}: cached games from another inference mode "
                                 f"(fast_amx={d.get('fast_amx', False)!r} != {want_fast!r}); use a new --out")
            if any(k not in d for k in GAME_STREAMS):
                raise SystemExit(f"{path}: cached games without the recorder streams; use a new --out")
            done[d["row"]["seed"]] = d
        elif d.get("thresholds") == THRESHOLDS:
            raise SystemExit(f"{path}: cached games from another model, engine, flags or thresholds; use a new --out")
    return done


_MODEL_CACHE: dict[tuple[str, int, int, bool], tuple] = {}


def _load_model_cached(model_path: str, fast_amx: bool = False):
    """Load `(model, AMXEvalActor | None)` with a small process-local cache when `MaskablePPO.load` is unpatched."""
    from sb3_contrib import MaskablePPO
    import v3_eval_amx as eval_amx

    full = (ROOT / model_path).resolve()
    unpatched = isinstance(MaskablePPO.__dict__.get("load"), classmethod)
    key = None
    if unpatched:
        try:
            st = full.stat()
            key = (str(full), st.st_mtime_ns, st.st_size, bool(fast_amx))
            cached = _MODEL_CACHE.get(key)
            if cached is not None:
                return cached
        except OSError:
            key = None
    model = MaskablePPO.load(str(ROOT / model_path), device="cpu")
    actor = eval_amx.AMXEvalActor(model, fast_amx=bool(fast_amx)) if eval_amx.can_use_eval_amx(model) else None
    if key is not None:
        if len(_MODEL_CACHE) >= 2:
            _MODEL_CACHE.clear()
        _MODEL_CACHE[key] = (model, actor)
    return model, actor


def run_job(job: tuple, ckpt: str | None, tag: str, source: dict) -> dict:
    """One copy over a deal range, in order, on one or more in-flight envs. `job` is (agent, n, offset); `source`
    gives the model path, the env flags, the trained obs version, the joker-order setting and optional `batch_size` and
    `offer_log` (part of the identity only when on, so older checkpoints still resume).
    With `ckpt`, each finished game is appended to <ckpt>/<agent>_V3<tag>.jsonl and a restart skips deals already there."""
    import v3_eval_amx as eval_amx
    agent, n, offset = job
    model_path, flags = source["model"], dict(source["flags"])
    if flags.get("obs_version") != "v3":
        raise SystemExit(f"{agent}: the native route scores obs v3 copies only (obs {flags.get('obs_version', 'v1')})")
    joker_order = bool(source.get("joker_order", True))
    batch_size = max(1, int(source.get("batch_size", 1)))
    fast_amx = bool(source.get("fast_amx", False))
    offer_log = bool(source.get("offer_log", False))
    ident = identity(model_path, flags, source["trained_obs_version"], joker_order)
    if offer_log:
        ident["offer_log"] = True
    path = None if not ckpt else Path(ckpt) / f"{agent}_{ARM}{tag}.jsonl"
    done: dict[int, dict] = {}
    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        done = cached_games(path, ident, fast_amx=fast_amx)
    model, actor = _load_model_cached(model_path, fast_amx=fast_amx)
    refuse_scripted_policy(model, f"{agent} {ARM} {model_path}")
    seeds = list(range(offset, offset + n))
    remaining = [s for s in seeds if s not in done]
    t0 = time.perf_counter()
    seconds = sum(d.get("seconds", 0.0) for d in done.values())

    played: dict[int, dict] = {}
    if remaining:
        make_slot = lambda: reader_stack(eval_amx.make_fast_env(**flags), f"v3_play {agent} {ARM}", joker_order, offer_log)  # noqa: E731
        if actor is not None and batch_size > 1 and len(remaining) > 1:
            played = _play_games_batched(make_slot, actor, remaining, path, ident, batch_size, fast_amx=fast_amx)
        else:
            env, rec, mech, jo = make_slot()
            ckpt_f = open(path, "a") if path is not None else None
            try:
                for seed in remaining:
                    t1, ev = time.perf_counter(), []
                    env.events = []
                    row = play_game(env, model, seed, ev, actor=actor)
                    got = {**rec.streams(), "af_changes": [], "af_sales": [], "mech": [mech.game_row(seed)],
                           "joker_order": [] if jo is None else list(jo.rows)}
                    if env.offer_log:
                        got["offers"] = list(env.offers)
                    hand_ev = list(env.events)
                    played[seed] = {"row": row, "events": ev, "hand_events": hand_ev, **got}
                    if ckpt_f is not None:
                        rec_line = {"thresholds": THRESHOLDS, "identity": ident, "row": row, "events": ev,
                                    "hand_events": hand_ev, **got, "seconds": time.perf_counter() - t1}
                        if fast_amx:
                            rec_line["fast_amx"] = True
                        ckpt_f.write(json.dumps(rec_line) + "\n")
                        ckpt_f.flush()
            finally:
                if ckpt_f is not None:
                    ckpt_f.close()

    rows, events, hand_events = [], [], []
    extra: dict[str, list] = {k: [] for k in ("offers", *GAME_STREAMS)}
    for seed in seeds:
        d = done[seed] if seed in done else played[seed]
        rows.append(d["row"])
        events += d["events"]
        hand_events += d.get("hand_events", [])
        for k in extra:
            extra[k] += d[k] if k != "offers" or offer_log else []
    return {"agent": agent, "arm": ARM, "model": model_path, "identity": ident, "rows": rows, "events": events,
            "hand_events": hand_events, "offer_log": offer_log, "ao_log": [], "lh_log": [], **extra,
            "seconds": seconds + time.perf_counter() - t0}


def _run_job_ckpt(args: tuple) -> dict:
    return run_job(*args)


def chunk_jobs(jobs: list[tuple], chunks: int) -> list[tuple[tuple, str]]:
    """(job, tag) pairs: each (agent, n, offset) split into `chunks` contiguous deal ranges (larger first); 1 keeps it
    whole and untagged."""
    out = []
    for agent, n, offset in jobs:
        k = max(1, min(chunks, n))
        if k == 1:
            out.append(((agent, n, offset), ""))
            continue
        start = 0
        for c in range(k):
            size = n // k + (1 if c < n % k else 0)
            out.append(((agent, size, offset + start), f"_part{c}of{k}"))
            start += size
    return out


def merge_chunks(results: list[dict]) -> list[dict]:
    """One result per copy, in first-seen order: rows sorted by deal, each stream in its games' deal order (stable)."""
    merged: dict[str, dict] = {}
    for r in results:
        if r["agent"] not in merged:
            merged[r["agent"]] = {**r, "rows": list(r["rows"]), **{k: list(r.get(k, [])) for k in STREAMS}}
            continue
        m = merged[r["agent"]]
        if m["identity"] != r["identity"]:
            raise SystemExit(f"{r['agent']}: chunks played by different models, engines or flags")
        m["rows"] += r["rows"]
        for k in STREAMS:
            m[k] += r.get(k, [])
        m["seconds"] += r["seconds"]
    for m in merged.values():
        order = {x["seed"]: i for i, x in enumerate(sorted(m["rows"], key=lambda x: x["seed"]))}
        m["rows"].sort(key=lambda x: x["seed"])
        for k in STREAMS:
            m[k].sort(key=lambda e: order.get(e["seed"], 0))
    return list(merged.values())
