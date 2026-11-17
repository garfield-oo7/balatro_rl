"""Shop C3's deck-change valuation on jackdaw 0.2.3 (Rust): the port of 42404f6's `scripts/deck_value.py` (Stage 3
step 7; plan_draft step 7; facts O1-O3; stage0.md (iv) and owner decision 3).

`deck_value.py` stays the 42404f6 record in the frozen checkout. Names, constants and the numpy draws are kept; what
changed:

- `apply_tarot` uses Rust's own `UseConsumable` (O1, A8 native route): a scratch board whose hand is the target pool
  cards (in target order) and whose only consumable is the Tarot; the after-Tarot dicts are the engine's, the destroyed
  targets are the ones missing after the step. Only card dicts are taken from the step, so Fortune Teller's Tarot count
  and the consumables area never reach a scoring board (the after-Tarot boards are built from the pool dicts). Fields
  Rust writes differently from 42404f6 on the changed cards: `hands_played_at_create` (Lua's `G.GAME.hands_played`
  stamp; read only by Loyalty Card, a joker), `base.original_value` (no reader), a Death copy's `costs` (no playing-card
  reader), and `base.suit_nominal_original`, which Rust keeps from the first suit as Lua does (card.rs:228-244) and
  which breaks High Card ties (`get_nominal`, scoring.rs:139): G50, admitted in Stage 1.
- `_score` builds 42404f6's frozen view as pad-route boards (rust_score.ShopBoard's board, stage 1): hand = the
  permutation's first `size` cards of the (after-Tarot) pool, destroyed ones skipped; deck = the other live pool cards
  plus pads to 42404f6's deck length, re-centred (route F, rust_score._fix_deck) to the pre-Tarot counts 42404f6 froze
  (Steel, Stone, enhanced); `starting_deck_size` so that Erosion reads 42404f6's count. Sample k's RNG is
  `NOPEEK{seed_base + k}` (42404f6 resets the independent seed counter per `_score` call).
- Where the pads cannot make Rust's count Python's (a hand holding more Steel / Stone cards than the frozen count, with
  Steel Joker / Stone Joker held; License crossing 16), the joker-parameter route: the reader's `extra` set so Rust's
  formula on its count gives Python's value (Steel `1 + x * rc`, Stone `x * rc`; License `extra` 1), the float searched
  for a bit-exact result per board (stage0.md (iv)). Where no float is exact, owner decision 3: a stand-in joker with a
  fixed effect set to Python's exact value in the reader's slot (Stone Joker -> Castle's chips, Steel Joker ->
  Hologram's x_mult; both uncommon as the readers, with the reader's edition and costs), where its check passes (no
  reader of that joker's identity on the board, STAND_IN_BLOCKERS); otherwise the joker-parameter output (the nearest
  `extra`, never the plain derived-tally board). Every route taken is counted in `routes` (decision 3's log).

Tests: tests/test_rs_deck_value.py.
"""
from __future__ import annotations

import copy
import json
import math
from collections import Counter
from typing import Any, Callable

import numpy as np

import rust_score as rs
import rust_shop_state as rs3
from hand_combos import structural_combos

N_CANDIDATES = 4
PACK_DRAWS = 2000
MAX_TRIES = 10_000
TAROT_TEMPLATE = {"sort_id": 0, "center": "c_fool", "front": None, "base": None,
                  "ability": {"mult": 0, "h_mult": 0, "h_x_mult": 0, "h_dollars": 0, "p_dollars": 0, "t_mult": 0,
                              "t_chips": 0, "x_mult": 1, "h_size": 0, "d_size": 0, "extra": None, "extra_value": 0,
                              "forced_selection": None, "perma_bonus": 0, "bonus": 0, "hands_played_at_create": 0},
                  "edition": None, "seal": None, "debuff": False, "added_to_deck": False, "facing": "front",
                  "costs": {"base_cost": 3, "extra_cost": 0, "cost": 3, "sell_cost": 1},
                  "stickers": {"eternal": False, "perishable": False, "perish_tally": None, "rental": False,
                               "pinned": False}}
READER = {"j_steel_joker": "steel", "j_stone": "stone", "j_drivers_license": "enh"}
STAND_IN = {"j_stone": "j_castle", "j_steel_joker": "j_hologram"}
# jokers whose effect reads another joker's identity (center or rarity) on a scoring board: the stand-in is not used
# when one is held (Baseball Card reads rarity: equal here, kept for safety; Blueprint / Brainstorm copy the joker to
# their right / leftmost, whose effect the stand-in reproduces, but identity caveat per owner decision 3)
STAND_IN_BLOCKERS = frozenset({"j_baseball", "j_blueprint", "j_brainstorm"})
CONTROLS = ("no_pads", "plain_route", "no_stand_in", "seed_shift", "creating_snap")      # tests' negative controls
SUIT_NOMINAL_ORIGINAL = {"Spades": 0.004, "Hearts": 0.003, "Clubs": 0.002, "Diamonds": 0.001}   # card.lua set_base


def tarot_keys() -> list[str]:
    return list(rs3.tarot_keys())


def tarot_dict(key: str, sort_id: int = 0) -> dict[str, Any]:
    return dict(copy.deepcopy(TAROT_TEMPLATE), center=key, sort_id=int(sort_id))


def target_size(key: str) -> tuple[int, bool]:
    return rs3.target_size(key)


def apply_tarot(key: str, pool: list[dict[str, Any]], target_idx: list[int], base: dict[str, Any]
                ) -> tuple[list[dict[str, Any]], list[int]] | None:
    """(pool after, destroyed pool indices) of using Tarot `key` on pool cards `target_idx` (a new list; the changed
    cards are the engine's dicts, the rest shared); None if the step fails (42404f6's handler raising)."""
    from jackdaw.engine.actions import UseConsumable
    hand = [dict(pool[i], debuff=False, facing="front") for i in target_idx]
    nid = int(base["sim"]["next_sort_id"])
    d = dict(base)
    d["phase"], d["pack"] = "selecting_hand", None
    d["areas"] = dict(base["areas"], hand=hand, deck=[], discard=[], play=[], consumables=[tarot_dict(key, nid)],
                      pack_cards=[], shop_jokers=[], shop_vouchers=[], shop_booster=[])
    d["sim"] = dict(base["sim"], next_sort_id=nid + 1)
    d["game"] = dict(base["game"], consumable_slots=max(2, int(base["game"]["consumable_slots"])))
    try:
        g = rs.game_from_dict(d)
        g.step(UseConsumable(0, tuple(range(len(hand)))))
    except Exception:  # noqa: BLE001 (42404f6: a handler needing more state than the scratch is not valued)
        return None
    a = rs.game_to_dict(g)
    where = {c["sort_id"]: c for ar in a["areas"].values() for c in ar or []}
    out = list(pool)
    destroyed = []
    for i, c in zip(target_idx, hand):
        if c["sort_id"] in where:
            out[i] = where[c["sort_id"]]
        else:
            destroyed.append(i)
    return out, sorted(destroyed)


def _exact_extra(e: float, pc: int, rc: int, kind: str) -> float | None:
    """The float x with Rust's formula on count rc bit-equal to Python's on count pc (stage0.md (iv) `nudge`)."""
    f = (lambda x: 1.0 + x * rc) if kind == "steel" else (lambda x: x * rc)
    target = (1 + e * pc) if kind == "steel" else e * pc
    x0 = e * pc / rc if rc else 0.0
    lo = hi = x0
    cands = [x0]
    for _ in range(64):
        lo, hi = math.nextafter(lo, -math.inf), math.nextafter(hi, math.inf)
        cands += [hi, lo]
    return next((x for x in cands if f(x) == target), None)


class DeckValuation:
    """Deck-change values on one board (deck_value.DeckValuation). `base` is C's Valuation for the visit (its pool
    dicts, draws, hand size, target, seed_base); `snap` the decision's snapshot (the live view 42404f6 froze)."""

    def __init__(self, base, snap: rs3.ShopSnapshot, seed: int, control: str = "", log: list | None = None,
                 switched=()) -> None:
        if control and control not in CONTROLS:
            raise ValueError(control)
        self.base, self.snap, self.seed, self.control, self.log = base, snap, seed, control, log
        self.switched = tuple(switched)       # gates: "g50" gives the changed cards 42404f6's suit_nominal_original
        raw = snap.raw
        self.raw = raw
        self.jokers = list(raw.get("jokers") or [])
        self.n = len(base.cards)
        self.size = max(1, min(base._size_of(self.jokers), base.max_size))
        self._before: dict[tuple, np.ndarray] = {}
        self._draws: dict[tuple, list] = {}
        self.boards = 0
        self.routes: Counter = Counter()
        self._live_of = None
        self.joker_dicts = [j.source for j in self.jokers]
        self.hands = raw["hand_levels"].hands
        self.normal = (raw.get("probabilities") or {"normal": 1}).get("normal", 1)
        self._pad = rs.pad_card(base.card_dicts[0]) if base.card_dicts else None

    def _live(self) -> dict[str, Any]:
        """The live view the boards are built on: the Valuation's current snapshot (the controller sets it every
        decision), as 42404f6's cached DeckValuation scores through `base._view` -> `scoring_view(base.raw)` and the
        controller sets `base.raw` every decision (scripted_shop.py:481): money, round counters, the deck length and the
        Steel / Stone / enhanced tallies are the decision's, not the creating decision's. The Tarot's own effect reads
        this object's `snap` (42404f6: `apply_tarot(..., self.raw)`)."""
        b = self.snap.d if self.control == "creating_snap" else self.base.snap.d
        if self._live_of is None or self._live_of[0] is not b:
            live = [c for a in ("deck", "hand", "discard") for c in b["areas"][a]]
            self._live_of = (b, {"frozen": rs.seq_counts(live), "n_deck": len(b["areas"]["deck"]), "pool_n": len(live)})
        return self._live_of[1]

    @property
    def frozen(self) -> dict[str, int]:
        return self._live()["frozen"]

    @property
    def n_deck(self) -> int:
        return self._live()["n_deck"]

    @property
    def pool_n(self) -> int:
        return self._live()["pool_n"]

    def p_hit(self, affected: tuple[int, ...]) -> float:
        n, k, s = self.n, len(affected), self.size
        if k == 0 or s <= 0:
            return 0.0
        if n - k < s:
            return 1.0
        return 1.0 - math.comb(n - k, s) / math.comb(n, s)

    def draws(self, affected: tuple[int, ...]) -> list[np.ndarray]:
        if affected not in self._draws:
            rng = np.random.default_rng([self.seed, *affected])
            aff, out = set(affected), []
            for _ in range(len(self.base.draws)):
                for _try in range(MAX_TRIES):
                    perm = rng.permutation(self.n)
                    if aff.intersection(perm[:self.size].tolist()):
                        break
                out.append(perm)
            self._draws[affected] = out
        return self._draws[affected]

    # ---- the boards
    def board_dict(self, cards: list[dict[str, Any]], idx: list[int], removed: set[int], k: int,
                   joker_extra: dict[int, Any] | None = None, stand_in: dict[int, dict] | None = None) -> tuple[dict, dict]:
        """42404f6's frozen view for one permutation as a board dict, and the route info (rc counts, infeasible)."""
        b = self.snap.d if self.control == "creating_snap" else self.base.snap.d     # the live view (`_live`)
        ids = set(idx)
        hand = [dict(cards[i], debuff=False, facing="front") for i in idx]
        rest = [dict(c, debuff=False, facing="front") for i, c in enumerate(cards) if i not in ids and i not in removed]
        n_pads = self.n_deck - len(rest)
        while n_pads < 0:              # more live pool cards outside the hand than the live deck: drop plain ones
            j = next(i for i in range(len(rest) - 1, -1, -1) if not rs._seq_enh(rest[i]))
            del rest[j]
            n_pads += 1
        nid = int(b["sim"]["next_sort_id"])
        pads = [dict(self._pad, sort_id=nid + i) for i in range(n_pads)]
        deck = rest + pads
        hc = rs.seq_counts(hand)
        want = {cat: self.frozen[cat] - hc[cat] for cat in hc}
        held = {READER[j["center"]] for j in self.joker_dicts if j["center"] in READER}
        infeasible = [cat for cat in ("steel", "stone") if want[cat] < 0 and cat in held]
        if "enh" in held and want["enh"] < 0 and (hc["enh"] >= 16) != (self.frozen["enh"] >= 16):
            infeasible.append("enh")
        if self.control != "no_pads":
            want_c = {cat: max(0, v) for cat, v in want.items()}
            want_c["enh"] = max(want_c["enh"], want_c["steel"] + want_c["stone"])
            deck = [dict(c) for c in deck]
            if not rs._fix_deck(deck, want_c, stone_safe=False):
                raise rs.PadRouteError(f"deck cannot hold the frozen counts {want_c}")
        rc = {cat: hc[cat] + rs.seq_counts(deck)[cat] for cat in hc}
        jk = []
        for i, j in enumerate(self.joker_dicts):
            j = dict(j, sort_id=nid + n_pads + i, added_to_deck=True)
            if stand_in and i in stand_in:
                j = stand_in[i] | {"sort_id": j["sort_id"], "added_to_deck": True}
            elif joker_extra and i in joker_extra:
                j = dict(j, ability=dict(j["ability"], extra=joker_extra[i]))
            jk.append(j)
        d = dict(b)
        d["phase"], d["pack"] = "selecting_hand", None
        d["areas"] = dict(b["areas"], hand=hand, deck=deck, jokers=jk, **{a: [] for a in rs.SHOP_CLEARED_AREAS})
        d["sim"] = dict(b["sim"], next_sort_id=nid + n_pads + len(jk))
        d["game"] = dict(b["game"], hand_size=int(self.size), probabilities_normal=self.normal, chips=0,
                         blind_on_deck="Small",
                         starting_deck_size=int(b["game"]["starting_deck_size"]) - self.pool_n + len(deck) + len(hand))
        d["hands"] = self.hands
        rr = b["round_resets"]
        d["current_round"] = dict(b["current_round"], hands_left=rr["hands"], discards_left=rr["discards"],
                                  hands_played=0, discards_used=0)
        d["blind"] = rs.small_blind_dict(self.base.blind_chips)
        seed = f"NOPEEK{self.base.seed_base + k + (1 if self.control == 'seed_shift' else 0)}"
        d["rng"] = rs.fresh_rng(seed)
        d["run"] = dict(b["run"], seed=seed)
        return d, {"rc": rc, "infeasible": infeasible}

    def _best(self, d: dict, combos) -> int:
        route = rs.seq_switched_route(d["areas"]["jokers"], self.switched) if self.switched else None
        if route is not None:           # gates only (`switched` empty in play): the class's switched-off board per combo
            edit = rs.dollars_off_edit if route == "dollar_buffer" else rs.g21_edit
            return max(int(rs.game_from_dict(edit(d, c)).preview_play(tuple(c)).total) for c in combos)
        g = rs.game_from_dict(d)
        return max(int(g.preview_play(tuple(c)).total) for c in combos)

    def _sample(self, cards, idx, removed, k) -> int:
        combos = structural_combos([rs3.card(cards[i]) for i in idx])
        return self._best(self.route_board(cards, idx, removed, k), combos)

    def route_board(self, cards, idx, removed, k) -> dict:
        """The board dict of the route this sample takes (pads; joker-parameter; decision 3), counted in `routes`."""
        d, info = self.board_dict(cards, idx, removed, k)
        if not info["infeasible"] or self.control == "plain_route":
            if info["infeasible"]:
                self.routes["plain (control)"] += 1
            return d
        # the joker-parameter route, then owner decision 3
        extra, stand, exact = {}, {}, True
        for i, j in enumerate(self.joker_dicts):
            cat = READER.get(j["center"])
            if cat is None or cat not in info["infeasible"]:
                continue
            if cat == "enh":
                extra[i] = 1
                continue
            pc, rc, e = self.frozen[cat], info["rc"][cat], float(j["ability"]["extra"])
            x = _exact_extra(e, pc, rc, cat)
            if x is not None:
                extra[i] = x
                continue
            exact = False
            extra[i] = e * pc / rc
            target = (1 + e * pc) if cat == "steel" else e * pc
            stand[i] = self._stand_in(j, target)
        if exact:
            self.routes["joker-parameter (exact float)"] += 1
            return self.board_dict(cards, idx, removed, k, joker_extra=extra)[0]
        blocked = {j["center"] for j in self.joker_dicts} & STAND_IN_BLOCKERS
        if self.control != "no_stand_in" and not blocked:
            self.routes["decision 3: stand-in"] += 1
            return self.board_dict(cards, idx, removed, k, joker_extra=extra, stand_in=stand)[0]
        self.routes["decision 3: joker-parameter output (Rust's value)"] += 1
        return self.board_dict(cards, idx, removed, k, joker_extra=extra)[0]

    @staticmethod
    def _stand_in(j: dict, target: float) -> dict:
        """The reader's stand-in: same edition, costs and stickers; the fixed effect at Python's exact value."""
        s = copy.deepcopy(j)
        s["center"] = STAND_IN[j["center"]]
        if s["center"] == "j_castle":
            s["ability"] = dict(s["ability"], extra={"chips": target, "chip_mod": 3})
        else:
            s["ability"] = dict(s["ability"], x_mult=target, extra=0.25)
        return s

    def _score(self, cards: list[dict[str, Any]], perms: list[np.ndarray], removed: set[int]) -> np.ndarray:
        best = np.empty(len(perms))
        for k, perm in enumerate(perms):
            idx = [int(i) for i in perm if i not in removed][:self.size] if removed else [int(i) for i in perm[:self.size]]
            best[k] = self._sample(cards, idx, removed, k)
        self.boards += 1
        if self.log is not None:
            self.log.append({"op": "score", "removed": sorted(int(i) for i in removed), "size": self.size,
                             "best": [float(x) for x in best]})
        return best

    def value(self, change: Callable[[list], tuple[list, list[int]] | None], affected: tuple[int, ...]) -> float | None:
        affected = tuple(sorted(set(affected)))
        if not affected:
            return None
        out = change(self.base.card_dicts)
        if out is None:
            return None
        after_pool, destroyed = out
        perms = self.draws(affected)
        if affected not in self._before:
            self._before[affected] = self._score(self.base.card_dicts, perms, set())
        after = self._score(after_pool, perms, set(destroyed))
        gain = float(np.mean(after - self._before[affected]))
        v = self.p_hit(affected) * gain / max(1.0, self.base.target)
        if self.log is not None:
            self.log.append({"op": "value", "affected": list(affected), "p_hit": self.p_hit(affected), "value": v})
        return v

    def apply(self, key: str, tgt: list[int]):
        """The change function for Tarot `key` on pool targets `tgt` (logged as 42404f6's `apply_tarot` record)."""
        def change(pool):
            out = apply_tarot(key, pool, tgt, self.snap.d)
            if out is not None and "g50" in self.switched:     # G50 switched off (gate only): 42404f6's set_base value
                after = list(out[0])
                for i in tgt:
                    if i not in out[1] and after[i].get("base"):
                        b = after[i]["base"]
                        after[i] = dict(after[i], base=dict(b, suit_nominal_original=SUIT_NOMINAL_ORIGINAL[b["suit"]]))
                out = (after, out[1])
            if self.log is not None:
                self.log.append({"op": "apply_tarot", "key": key, "targets": list(tgt),
                                 "result": None if out is None else {"destroyed": out[1],
                                                                     "changed": [[i, out[0][i]] for i in tgt
                                                                                 if i not in out[1]]}})
            return out
        return change

    def tarot(self, key: str, hand_idx: list[int], rng: np.random.Generator,
              candidates: list[list[int]] | None = None) -> tuple[float, list[int]] | None:
        k, needs = target_size(key)
        if not needs:
            return None
        cands = candidates if candidates is not None else self.candidates(hand_idx, k, rng)
        best = None
        for tgt in cands:
            v = self.value(self.apply(key, list(tgt)), tuple(tgt))
            if v is not None and (best is None or v > best[0]):
                best = (v, list(tgt))
        return best

    def candidates(self, hand_idx: list[int], k: int, rng: np.random.Generator) -> list[list[int]]:
        k = min(k, len(hand_idx))
        if k <= 0:
            return []
        nominal = lambda i: getattr(getattr(self.base.cards[i], "base", None), "nominal", 0) or 0  # noqa: E731
        by = sorted(hand_idx, key=lambda i: (nominal(i), i))
        out = [sorted(by[-k:]), sorted(by[:k])]
        for _ in range(N_CANDIDATES - 2):
            out.append(sorted(rng.choice(hand_idx, size=k, replace=False).tolist()))
        uniq = []
        for c in out:
            if c not in uniq:
                uniq.append(c)
        return uniq

    def arcana_estimate(self, booster_key: str, free_choices: int | None = None) -> float:
        rng = np.random.default_rng([self.seed, 7])
        hand_idx = sorted(rng.choice(self.n, size=min(self.n, int(self.raw.get("hand_size", 8))), replace=False).tolist())
        values, cands = [], {}
        for key in tarot_keys():
            k, needs = target_size(key)
            if needs and k not in cands:
                cands[k] = self.candidates(hand_idx, k, rng)
            r = self.tarot(key, hand_idx, rng, cands.get(k)) if needs else None
            values.append(max(0.0, r[0]) if r is not None else 0.0)
        cfg = rs3.booster_config(booster_key)
        extra, choose = int(cfg.get("extra", 3)), int(cfg.get("choose", 1))
        if free_choices is not None:
            choose = min(choose, free_choices)
        draws = np.sort(rng.choice(np.array(values), size=(PACK_DRAWS, extra)), axis=1)[:, ::-1]
        v = float(draws[:, :choose].sum(axis=1).mean())
        if self.log is not None:
            self.log.append({"op": "arcana_estimate", "key": booster_key, "free_choices": free_choices, "value": v})
        return v


def decide_tarot(ctrl, snap: rs3.ShopSnapshot, legal, first) -> tuple[int, str]:
    """ShopController._decide_tarot (scripted_shop.py:658-683): inside an Arcana pack, the Tarot and target with the best
    deck value above 0 (the price is sunk)."""
    import rust_scripted_shop as rss
    raw = snap.raw
    val = rss.Valuation(snap, seed=ctrl.episode_seed * 100 + len(ctrl.visits), stage=ctrl.stage)
    val.switched = ctrl.switched
    dv = DeckValuation(val, snap, seed=ctrl.episode_seed * 100 + len(ctrl.visits), log=getattr(ctrl, "deck_log", None),
                       control=getattr(ctrl, "deck_control", ""), switched=ctrl.switched)
    ctrl.last_deck_valuation = dv
    n_deck = len(raw.get("deck", []))
    hand = list(range(len(raw.get("hand") or [])))
    rng = np.random.default_rng(ctrl.episode_seed * 100 + len(ctrl.visits))
    best = None
    for k, c in enumerate(raw.get("pack_cards") or []):
        if rss._set(c) != "Tarot":
            continue
        size, needs = target_size(c.center_key)
        if not needs:
            continue
        for tgt in dv.candidates([n_deck + i for i in hand], size, rng):
            hand_t = tuple(sorted(i - n_deck for i in tgt))
            idx = ctrl._pick_index.get((k, hand_t))
            if idx is None:
                continue
            v = dv.value(dv.apply(c.center_key, list(tgt)), tuple(tgt))
            if v is not None and v > 0 and (best is None or v > best[0]):
                best = (v, idx)
    if best is not None:
        return best[1], "tarot_pick"
    return first(rss.SKIP_PACK), "skip_pack"
