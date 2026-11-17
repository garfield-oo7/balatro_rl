"""Stage 3 steps 8-9 data, 42404f6 side (py-42404f6, frozen checkout, one core): hand-player decisions with the
lookahead's node trace (2.2), and every shop / pack state with `shop_view.describe` (step 9). Builder B.

Plays the frozen drivers unedited; every hook below only reads and records, except the `--inject` scenarios, which edit
the live state at named points before it is exported (so both engines see the edit; the scenario is in the record).

Modes (seeds 793001-793999 only, builder B's sub-block of decision 9; sub-ranges in MANIFEST_B.json):
  look  FIRST N OUT            `lookahead_shop_panel.play_game(ScriptedHandModel("lookahead"), make_env(), C, seed)`:
                               the 2.2 driver (draws 8, depth 2, `np.random.default_rng(seed)` per game).
  nodefix FIRST N OUT          `look` with the `nodefix_inject` edit (Blue Joker held, the deck cut to the safe
                               size + 0, 2 or 4 before the first searched decision with 2-3 hands and a discard left): node
                               hands shorter than the live hand (tag look_nodefix).
  cli   KIND FIRST N W OUT     `baselines.play_seeds` (the CLI path: `ScriptedPlayer(kind, 6, 2, seed=chunk[0])` once
                               per worker chunk, chunks `seeds[i::W]`, `RunWrapper(make_base_env(seed_prefix="BASE"))`).
  shop  SCEN FIRST N OUT       greedy + C (`ScriptedHandModel("greedy")`, the 2.1 driver) with an injection scenario
                               (SCENARIOS below) for the step 9 rows.

Records, one gzip JSONL per game `<OUT>/<tag>/s<seed>.jsonl.gz` and, for traced games, `<OUT>/<tag>/s<seed>.npz`:
- "hand": every `ScriptedPlayer.hand_action` call: the converted state (with `next_action`, O15), `obs_record`,
  `sids` (42404f6 sort_ids in rank order; snapshot sort_id = index + 1), the table, the mask, the forced card, the
  decision index, `kind`, the lookahead's RNG state before the decision (`rng`), `last_options`, the node trace's
  slice in the npz (`trace`: offsets), and `evals`: 42404f6's `evaluate_hand(played)` on every PlayHand combo of the
  table (combo, detected hand, scoring cards as positions in the combo).
- "shop": every step taken in a shop phase (shop, pack_opening): the converted state (with `next_action`), the table,
  the mask, `describe` with cap = max(32, len(table)) (the first 32 rows are the capped rows), per consumable row
  42404f6's `consumable_block_reason`, the stored ability of every Throwback / Joker Stencil / Swashbuckler in the
  card areas (42404f6's encoder reads it; the converter writes the per-frame value instead), `raw["splash"]`.
- "end": the game's row (play_seed or play_seeds form).

Node trace (npz `S` int64, `F` float64; one stream per game, decisions slice it). Events in call order, each
`[code, n, payload...]` in S (n = payload length); floats go to F in event order. Card ids are snapshot sort_ids; a
combo is a bit mask over hand positions. Codes:
  1 H  hand_action entry   [kind, need, hands_left, discards_left, forced|-1, nh, hand..., nd, deck...]
  2 B  best_play           [nh, hand..., nc, masks..., scores..., best_mask, best_score]
  3 D  draw                [len(deck), k, n, idx...]
  4 V  value entry         [hands_left, discards_left, need, depth, nh, hand..., nd, deck...]
  5 v  value exit          []                                          F: value
  6 G  greedy_playout in   [hands_left, need, nh, hand..., nd, deck...]
  7 g  greedy_playout out  []                                          F: value
  8 O  options entry       [hands_left, discards_left, need, depth, best_mask, s, nh, hand..., nd, deck...]
  9 o  options exit        [n, (0 play | 1 discard, mask)...]          F: n values
 10 K  keep_sets           [best_mask, n, masks...]
 11 h  hand_action exit    [chosen index]
`kind` codes: greedy 0, greedy-discard 1, lookahead 2, menu-argmax 3. Every int must fit int64 (asserted).

Usage: players_py.py look 793001 4 /tmp/jru/stage3_players
       players_py.py cli greedy 793101 30 1 /tmp/jru/stage3_players
       players_py.py shop aura 793601 4 /tmp/jru/stage3_players
       players_py.py cli greedy-discard 793501 10 1 /tmp/jru/stage3_players --inject evalfix
       players_py.py evalfix 793900 5000 /tmp/jru/stage3_players      (one seed: the numpy generator's)
"""
from __future__ import annotations

import argparse
import copy
import json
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
import baselines as BL  # noqa: E402
import pure_score  # noqa: E402
import scripted_shop as ss  # noqa: E402
import shop_view as SV  # noqa: E402
from evaluate import make_env  # noqa: E402
from jackdaw.engine import card as card_module  # noqa: E402
from jackdaw.engine.card import Card  # noqa: E402
from jackdaw.engine.card_factory import create_consumable, create_joker  # noqa: E402
from jackdaw.engine.consumables import consumable_block_reason  # noqa: E402
from jackdaw.engine.hand_eval import evaluate_hand  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402

SEED_BLOCK = (793001, 793999)
KIND_CODE = {"greedy": 0, "greedy-discard": 1, "lookahead": 2, "menu-argmax": 3}
PER_FRAME = ("Throwback", "Joker Stencil", "Swashbuckler")
I64 = 2 ** 63


def jl(v):
    return json.loads(json.dumps(canon.to_json_compatible(v)))


def sids_of(raw) -> list[int]:
    ids = {c.sort_id for a, _ in CV.AREAS for c in raw.get(a) or []}
    ids |= {c.sort_id for c in raw.get("pending_deck_bottom") or []}
    return sorted(ids)


def mask_of(combo) -> int:
    m = 0
    for i in combo:
        m |= 1 << int(i)
    return m


# ------------------------------------------------------------------------------------------------ the recorder
class Rec:
    def __init__(self, path: Path, traced: bool):
        self.f = X.gz_writer(path)
        self.npz = path.with_suffix("").with_suffix(".npz") if traced else None
        self.S: list[int] = []
        self.F: list[float] = []
        self.tracker = X.Tracker()
        self.step = 0
        self.pending = None          # a hand record waiting for its step
        self.idmap: dict[int, int] = {}
        self.on = False              # trace switch: on inside hand_action only

    def write(self, d):
        self.f.write(json.dumps(d) + "\n")

    def ev(self, code: int, payload: list[int], floats: list[float] = ()):
        if not self.on:
            return
        for x in payload:
            assert -I64 <= int(x) < I64, (code, x)
        self.S.extend([code, len(payload), *map(int, payload)])
        self.F.extend(float(v) for v in floats)

    def ids(self, cards) -> list[int]:
        return [self.idmap[c.sort_id] for c in cards]

    def close(self):
        self.f.close()
        if self.npz is not None:
            np.savez_compressed(self.npz, S=np.asarray(self.S, dtype=np.int64), F=np.asarray(self.F, dtype=np.float64))


R: Rec | None = None


def _cards(hand, deck) -> list[int]:
    h, d = R.ids(hand), R.ids(deck)
    return [len(h), *h, len(d), *d]


# ------------------------------------------------------------------------------------------------ node-trace hooks
_orig_value, _orig_options, _orig_greedy = BL.Lookahead.value, BL.Lookahead.options, BL.Lookahead.greedy_playout
_orig_keep, _orig_hand_action = BL.keep_sets, BL.ScriptedPlayer.hand_action


def best_play(gs, hand, combos):
    """baselines.best_play (baselines.py:59-66), the same loop, with every combo's score kept for the trace."""
    best, best_s = combos[0], -1
    scorer = BL.Scorer(gs, hand)
    scores = []
    for c in combos:
        s = scorer.total(c)
        scores.append(s)
        if s > best_s:
            best, best_s = c, s
    if R is not None and R.on:
        h = R.ids(hand)
        R.ev(2, [len(h), *h, len(combos), *[mask_of(c) for c in combos], *scores, mask_of(best), best_s])
    return best, best_s


def draw(self, deck, k):
    """Lookahead.draw (baselines.py:118-122), the same body, with the drawn indices kept for the trace."""
    idx = self.rng.choice(len(deck), size=min(k, len(deck)), replace=False)
    chosen = [deck[i] for i in idx]
    rest = [d for j, d in enumerate(deck) if j not in set(idx.tolist())]
    if R is not None and R.on:
        R.ev(3, [len(deck), k, len(idx), *[int(i) for i in idx]])
    return chosen, rest


def value(self, gs, hand, deck, hands_left, discards_left, need, depth):
    if R is not None and R.on:
        R.ev(4, [hands_left, discards_left, need, depth, *_cards(hand, deck)])
    v = _orig_value(self, gs, hand, deck, hands_left, discards_left, need, depth)
    if R is not None and R.on:
        R.ev(5, [], [v])
    return v


def greedy_playout(self, gs, hand, deck, hands_left, need):
    if R is not None and R.on:
        R.ev(6, [hands_left, need, *_cards(hand, deck)])
    v = _orig_greedy(self, gs, hand, deck, hands_left, need)
    if R is not None and R.on:
        R.ev(7, [], [v])
    return v


def options(self, gs, hand, deck, hands_left, discards_left, need, depth, best, s):
    if R is not None and R.on:
        R.ev(8, [hands_left, discards_left, need, depth, mask_of(best), s, *_cards(hand, deck)])
    acts = _orig_options(self, gs, hand, deck, hands_left, discards_left, need, depth, best, s)
    if R is not None and R.on:
        flat = []
        for (kind, target), _ in acts:
            flat += [0 if kind == "play" else 1, mask_of(target)]
        R.ev(9, [len(acts), *flat], [v for _, v in acts])
    return acts


def keep_sets(hand, best):
    out = _orig_keep(hand, best)
    if R is not None and R.on:
        R.ev(10, [mask_of(best), len(out), *[mask_of(k) for k in out]])
    return out


def nodefix_inject(self, raw, table) -> dict | None:
    """`nodefix` mode: before the game's first searched lookahead decision with 2 or 3 hands and a discard left, Blue Joker
    is held and the deck is cut (the rest moved to the discard pile, so deck + hand + discard is unchanged): the
    lookahead's draws run the local deck dry and its node hands come out shorter than the live hand.
    The cut keeps D = 5*(hands_left - 1 + min(discards_left, depth)) - 7 + R.nodefix cards (R.nodefix in 0, 2, 4):
    a search path uses at most 5 cards per play or discard, so every node hand keeps at least one card. A smaller cut
    (a flat 3-card cut at 4 hands left, the first try) crashes 42404f6 itself: a playout empties the hand and `best_play` indexes combos[0] of
    an empty list (baselines.py:60); that is a latent 42404f6 crash on short decks, outside the port."""
    cr = raw.get("current_round", {})
    if R is None or R.nodefix is None or R.nodefix_done or self.look is None:
        return None
    if int(cr.get("hands_left", 0)) not in (2, 3) or int(cr.get("discards_left", 0)) < 1:
        return None
    hl, dl = int(cr["hands_left"]), int(cr["discards_left"])
    keep = 5 * (hl - 1 + min(dl, self.look.depth)) - 7 + R.nodefix
    if keep >= len(raw["deck"]):
        return None
    slots = raw.get("joker_slots")
    raw["jokers"].append(create_joker("j_blue_joker"))
    raw["jokers"][-1].set_cost()
    over = len(raw["jokers"]) - int(raw.get("joker_slots", 5))
    if over > 0:
        raw["joker_slots"] = int(raw.get("joker_slots", 5)) + over
    deck = raw["deck"]
    moved = deck[keep:]
    del deck[keep:]
    raw["discard_pile"].extend(moved)
    # Only a decision the lookahead will search (hand_action: best < need with a discard left) keeps the edit:
    # 42404f6's own best_play on the edited state (copy mode, no side effect; the trace is off here) decides.
    gs = BL.prepare_state(raw)
    plays = [tuple(t.card_target) for t in table if t.action_type == ActionType.PlayHand]
    _, s = BL.best_play(gs, gs["hand"], plays)
    if s >= int(gs["blind"].chips) - int(gs.get("chips", 0)):
        del raw["discard_pile"][len(raw["discard_pile"]) - len(moved):]
        deck.extend(moved)
        raw["jokers"].pop()
        if slots is None:
            raw.pop("joker_slots", None)
        else:
            raw["joker_slots"] = slots
        return None
    R.nodefix_done = True
    return {"deck_left": len(deck), "moved": len(moved), "joker": "j_blue_joker", "hands_left": hl,
            "discards_left": dl}


def hand_action(self, table):
    raw = self.env.raw_state
    rec = None
    fix = nodefix_inject(self, raw, table)
    if fix is not None:
        # The table was built before the edit (Blue Joker adds sell entries): rebuild it from the edited state, as
        # the shop scenarios do, and play from that one. A subsampled rebuild moves the table generator, so the
        # record keeps its state before the rebuild (`table_rng`); the Rust replay starts this record's table there
        # (tests/test_rs_players_support.hand_records), the pre-edit table having no record.
        fix["table_rng"] = jl(self.env.env._rng.bit_generator.state)  # noqa: SLF001
        retable(self.env)
        table = self.env.action_table
    if R is not None:
        R.idmap = {sid: i + 1 for i, sid in enumerate(sids_of(raw))}
        rec = {"kind": "hand", "player": self.kind, "seed": R.seed, "step": R.step, "phase": X.phase(raw),
               "table": [X.fa(a) for a in table], "mask": [bool(x) for x in self.env.action_masks()],
               "forced": self.env.forced_card_index(), "s_off": len(R.S), "f_off": len(R.F),
               "rng": None if self.look is None else jl(self.look.rng.bit_generator.state), "nodefix": fix}
        cr = raw.get("current_round", {})
        R.on = True
        R.ev(1, [KIND_CODE[self.kind], int(raw["blind"].chips) - int(raw.get("chips", 0)), int(cr.get("hands_left", 0)),
                 int(cr.get("discards_left", 0)), -1 if rec["forced"] is None else int(rec["forced"]),
                 *_cards(raw["hand"], raw.get("deck", []))])
    try:
        with X.Guard(raw):
            a = _orig_hand_action(self, table)
    finally:
        if R is not None:
            R.ev(11, [int(a)] if "a" in locals() else [-1])
            R.on = False
    if rec is not None:
        rec["decision"] = int(a)
        rec["s_len"], rec["f_len"] = len(R.S) - rec["s_off"], len(R.F) - rec["f_off"]
        lo = getattr(self, "last_options", None)
        rec["last_options"] = None if lo is None else [[k, list(map(int, t)), float(v)] for (k, t), v in lo]
        rec["evals"] = evals(raw, table)
        R.pending = rec
    return a


def evals(raw, table) -> list:
    """42404f6's evaluate_hand(played) on every PlayHand combo of the table (the plain evaluator's oracle)."""
    hand = raw["hand"]
    out = []
    for fa in table:
        if int(fa.action_type) != int(ActionType.PlayHand):
            continue
        combo = tuple(fa.card_target)
        played = [hand[i] for i in combo]
        ev = evaluate_hand(played)
        pos = {id(c): k for k, c in enumerate(played)}
        out.append([list(combo), ev.detected_hand, [pos[id(c)] for c in ev.scoring_cards]])
    return out


BL.best_play, BL.Lookahead.draw, BL.Lookahead.value = best_play, draw, value
BL.Lookahead.greedy_playout, BL.Lookahead.options, BL.keep_sets = greedy_playout, options, keep_sets
BL.ScriptedPlayer.hand_action = hand_action


# ------------------------------------------------------------------------------------------------ shop records
def per_frame_cards(raw) -> list:
    out = []
    for a, _ in CV.AREAS:
        for i, c in enumerate(raw.get(a) or []):
            if (c.ability or {}).get("name") in PER_FRAME:
                out.append({"area": a, "index": i, "name": c.ability["name"], "mult": jl(c.ability.get("mult")),
                            "x_mult": jl(c.ability.get("x_mult")), "per_frame": jl(CV._per_frame(c, raw))})  # noqa: SLF001
    return out


def shop_record(raw, phase, table, mask) -> dict:
    cap = max(SV.N_ROWS, len(table))
    rows = SV.describe(raw, phase, table, cap)
    block = []
    for i, fa in enumerate(table):
        t, e = int(fa.action_type), fa.entity_target
        lst = SV.TARGET_LISTS.get(t)
        pool = (raw.get(lst) or []) if lst else []
        card = pool[e] if e is not None and e < len(pool) else None
        if card is not None and SV._set(card) in SV.CONSUMABLE_SETS:  # noqa: SLF001
            block.append([i, consumable_block_reason(card, raw)])
    return {"kind": "shop", "seed": R.seed, "step": R.step, "phase": phase, "table": [X.fa(a) for a in table],
            "mask": [bool(x) for x in mask], "rows": [[float(x) for x in r] for r in rows], "block": block,
            "per_frame": per_frame_cards(raw), "splash": jl(raw.get("splash")), "dollars": raw.get("dollars"),
            "bankrupt_at": raw.get("bankrupt_at"), "scenario": R.scenario}


def snap_with(raw, nxt_fa) -> dict:
    from jackdaw.env.action_space import factored_to_engine_action
    nxt = factored_to_engine_action(nxt_fa, raw) if nxt_fa is not None else None
    if nxt is None:
        return X.snap(raw, R.tracker.hist)
    return jl(CV.convert(raw, R.tracker.hist, next_action=nxt))


def step_hook():
    from jackdaw.env.action_space import factored_to_engine_action
    orig = bw.RunWrapper.step

    def step(self, action):
        raw, table = self.raw_state, self.action_table
        action = R.override(self, raw, table, int(action)) if R is not None and R.override else int(action)
        if R is not None:
            fa = table[action] if action < len(table) else None
            with X.Guard(raw):
                if R.pending is not None:
                    rec, R.pending = R.pending, None
                    assert rec["decision"] == action, (rec["decision"], action)
                    rec["snap"], rec["sids"], rec["obs_record"] = snap_with(raw, fa), sids_of(raw), X.obs_record(raw)
                    R.write(rec)
                ph = X.phase(raw)
                if ph in SV.SHOP_PHASES:
                    rec = shop_record(raw, ph, table, self.action_masks())
                    rec["action"] = action
                    rec["snap"], rec["sids"], rec["obs_record"] = snap_with(raw, fa), sids_of(raw), X.obs_record(raw)
                    R.write(rec)
            if fa is not None:
                if R.inject_before is not None:
                    R.inject_before(self, raw, fa)
                R.tracker.before(raw, factored_to_engine_action(fa, raw))
                out = orig(self, action)
                R.tracker.after(self.raw_state)
                if R.inject_after is not None:
                    R.inject_after(self, self.raw_state, fa)
            else:
                out = orig(self, action)
            R.tracker.observe(self.raw_state)
            R.step += 1
            return out
        return orig(self, action)
    bw.RunWrapper.step = step


step_hook()


def retable(rw) -> None:
    """Rebuild the base env's action table from the (edited) live state, as its step does (gymnasium_wrapper.py:283)."""
    from jackdaw.env.balatro_env import _action_mask_to_game
    base = rw.env
    inner = base._inner  # noqa: SLF001
    gs = inner._adapter.raw_state  # noqa: SLF001
    base._action_table = base._enumerate_actions(_action_mask_to_game(inner._action_mask(gs)), {"raw_state": gs})  # noqa: SLF001


# ------------------------------------------------------------------------------------------------ injections (shop mode)
def _priced(c, raw):
    c.set_cost(inflation=raw.get("inflation", 0), discount_percent=raw.get("discount_percent", 0),
               ante=raw.get("round_resets", {}).get("ante", 1))
    return c


def _booster(key, raw):
    c = Card()
    c.set_ability(key)
    return _priced(c, raw)


def _hold(raw, cards):
    for c in cards:
        c.set_cost()
        c.add_to_deck(raw)
        raw["jokers"].append(c)
    over = len(raw["jokers"]) - int(raw.get("joker_slots", 5))
    if over > 0:
        raw["joker_slots"] = int(raw.get("joker_slots", 5)) + over


PACKS = ("p_standard_normal_1", "p_arcana_normal_1", "p_celestial_normal_1", "p_spectral_normal_1",
         "p_buffoon_normal_1", "p_standard_jumbo_1", "p_arcana_mega_1", "p_spectral_jumbo_1")


class Scenario:
    """Edits for the step 9 fixtures. `cashout(raw)` runs just before the first CashOut (as c3_inject_py.py);
    `shop(rw, raw)` on entering each shop (after the CashOut step, then the table is rebuilt); `pack(rw, raw)` on
    entering each pack; `force(rw, raw, table)` may replace the controller's first action of a visit."""

    def __init__(self, name):
        self.name, self.visit, self.done_cashout = name, 0, False

    def cashout(self, raw):
        n = self.name
        if n == "stickers":
            jok = [create_joker("j_joker", eternal=True), create_joker("j_egg", perishable=True),
                   create_joker("j_gros_michel", rental=True), create_joker("j_blueprint", {"negative": True}),
                   create_joker("j_ice_cream", {"foil": True}, perishable=True)]
            jok[1].perish_tally = 3
            _hold(raw, jok)
        elif n == "credit":
            _hold(raw, [create_joker("j_credit_card")])
            raw["dollars"] = -14
        elif n == "perframe":
            _hold(raw, [create_joker("j_swashbuckler"), create_joker("j_stencil"), create_joker("j_throwback"),
                        create_joker("j_egg")])
        elif n in ("aura", "packs"):
            raw["dollars"] = int(raw.get("dollars", 0)) + 60
        if n == "aura":
            c = create_consumable("c_aura")
            c.set_cost()
            raw["consumables"].append(c)

    def shop(self, rw, raw):
        self.visit += 1
        n, v = self.name, self.visit
        if n == "stickers":
            raw["shop_cards"][:1] = [_priced(create_joker("j_baron", {"negative": True}, eternal=True), raw)]
            raw["shop_cards"].append(_priced(create_joker("j_mime", perishable=True), raw))
            raw["shop_cards"].append(_priced(create_joker("j_hiker", {"holo": True}, rental=True), raw))
        elif n == "perframe":
            raw["shop_cards"][:1] = [_priced(create_joker("j_swashbuckler"), raw)]
        elif n == "aura":
            raw["shop_cards"][:1] = [_priced(create_consumable("c_aura"), raw)]
            raw["shop_boosters"][:1] = [_booster("p_spectral_normal_1", raw)]
            raw["dollars"] = max(int(raw.get("dollars", 0)), 20)
        elif n == "packs":
            raw["shop_boosters"][:2] = [_booster(PACKS[(2 * v) % len(PACKS)], raw), _booster(PACKS[(2 * v + 1) % len(PACKS)], raw)]
            raw["dollars"] = max(int(raw.get("dollars", 0)), 25)
        else:
            return
        retable(rw)

    def pack(self, rw, raw):
        if self.name == "aura" and raw.get("pack_cards"):
            c = create_consumable("c_aura")
            raw["pack_cards"][0] = c
            retable(rw)

    def force(self, rw, raw, table, action):
        if self.name in ("aura", "packs") and X.phase(raw) == "shop" and not self.forced_visit == self.visit:
            self.forced_visit = self.visit
            for i, fa in enumerate(table):
                if int(fa.action_type) == int(ActionType.OpenBooster) and fa.entity_target == 0:
                    return i
        return action

    forced_visit = -1


def install_scenario(rec: Rec, scen: Scenario, ctrl):
    def before(rw, raw, fa):
        if int(fa.action_type) == int(ActionType.CashOut) and not scen.done_cashout:
            scen.done_cashout = True
            scen.cashout(raw)

    def after(rw, raw, fa):
        ph = X.phase(raw)
        if int(fa.action_type) == int(ActionType.CashOut) and ph == "shop":
            scen.shop(rw, raw)
        elif int(fa.action_type) == int(ActionType.OpenBooster) and ph == "pack_opening":
            scen.pack(rw, raw)

    def override(rw, raw, table, action):
        a = scen.force(rw, raw, table, action)
        if a != action:
            rec.forced.append([rec.step, action, a])
        return a
    rec.inject_before, rec.inject_after, rec.override = before, after, override


# ------------------------------------------------------------------------------------------------ drivers
def new_rec(path, seed, traced, scenario=None) -> Rec:
    global R
    card_module.reset_sort_id_counter()
    R = Rec(path, traced)
    R.seed, R.scenario, R.forced = seed, scenario, []
    R.inject_before = R.inject_after = R.override = None
    R.nodefix, R.nodefix_done = None, False
    return R


def with_tracker(env):
    orig_reset = env.reset

    def reset(*a, **kw):
        out = orig_reset(*a, **kw)
        R.tracker = X.Tracker()
        R.tracker.observe(bw.run_wrapper_of(env).raw_state)
        return out
    env.reset = reset
    return orig_reset


def run_look(first, n, out, nodefix=None):
    from lookahead_shop_panel import ScriptedHandModel, play_game
    od = Path(out) / ("look" if nodefix is None else "look_nodefix")
    od.mkdir(parents=True, exist_ok=True)
    env = make_env()
    model = ScriptedHandModel("lookahead")
    model.bind(env)
    ctrl = ss.ShopController("C")
    for seed in range(first, first + n):
        rec = new_rec(od / f"s{seed}.jsonl.gz", seed, True)
        rec.nodefix = None if nodefix is None else 2 * ((seed - first) % 3)
        orig = with_tracker(env)
        t0 = time.perf_counter()
        row = play_game(model, env, ctrl, seed)
        env.reset = orig
        rec.write({"kind": "end", "seed": seed, "mode": "look", "row": jl(row), "seconds": time.perf_counter() - t0,
                   "draws": model.player.look.draws, "depth": model.player.look.depth})
        rec.close()
        print(json.dumps({"seed": seed, "blinds": row["blinds"], "s": round(time.perf_counter() - t0, 1),
                          "events": len(rec.S)}), flush=True)


EVAL_JOKERS = ("j_splash", "j_four_fingers", "j_shortcut", "j_smeared")


def evalfix_inject(rec: Rec):
    """Before the game's first SelectBlind: the four detection jokers held, and deck cards 0-3 made Stone, 4-7 Wild,
    8-9 Wild and debuffed (the plain evaluator must ignore the jokers, as 42404f6's evaluate_hand(played) did)."""
    state = {"done": False}

    def before(rw, raw, fa):
        if state["done"] or int(fa.action_type) != int(ActionType.SelectBlind):
            return
        state["done"] = True
        _hold(raw, [create_joker(k) for k in EVAL_JOKERS])
        deck = raw["deck"]
        for i, c in enumerate(deck[:10]):
            c.set_ability("m_stone" if i < 4 else "m_wild")
            if i >= 8:
                c.debuff = True
    rec.inject_before = before


def run_cli(kind, first, n, workers, out, draws=6, depth=2, inject=None):
    """baselines.play_seeds per chunk (baselines.py:240-256, unedited loop below is its copy with the recorder)."""
    od = Path(out) / (f"cli_{kind}" + (f"_{inject}" if inject else ""))
    od.mkdir(parents=True, exist_ok=True)
    seeds = list(range(first, first + n))
    chunks = [seeds[i::workers] for i in range(workers)]
    for chunk in chunks:
        if not chunk:
            continue
        player = BL.ScriptedPlayer(kind, draws, depth, seed=chunk[0])     # baselines.py:251, once per chunk
        env = bw.RunWrapper(bw.make_base_env(seed_prefix="BASE"))
        player.env = env
        for sd in chunk:
            rec = new_rec(od / f"s{sd}.jsonl.gz", sd, True, inject)
            rec.chunk = chunk
            if inject == "evalfix":
                evalfix_inject(rec)
            env.reset(seed=sd)
            R.tracker = X.Tracker()
            R.tracker.observe(env.raw_state)
            done, steps, t0 = False, 0, time.perf_counter()
            while not done:
                _, _, term, trunc, info = env.step(player.act())
                steps += 1
                done = term or trunc
            row = {"seed": sd, "blinds": int(info.get("run/blinds_beaten", 0)), "ante": int(info.get("run/ante", 1)),
                   "won": bool(info.get("run/won", False)), "steps": steps, "dead_end": "run/dead_end" in info}
            rec.write({"kind": "end", "seed": sd, "mode": "cli", "player": kind, "chunk": chunk, "workers": workers,
                       "inject": inject,
                       "draws": draws, "depth": depth, "row": row, "seconds": time.perf_counter() - t0})
            rec.close()
            print(json.dumps({"seed": sd, "kind": kind, **row, "s": round(time.perf_counter() - t0, 1)}), flush=True)


def run_shop(scen_name, first, n, out):
    from lookahead_shop_panel import ScriptedHandModel, play_game
    od = Path(out) / f"shop_{scen_name}"
    od.mkdir(parents=True, exist_ok=True)
    env = make_env()
    model = ScriptedHandModel("greedy")
    model.bind(env)
    ctrl = ss.ShopController("C")
    for seed in range(first, first + n):
        scen = Scenario(scen_name)
        rec = new_rec(od / f"s{seed}.jsonl.gz", seed, True, scen_name)
        install_scenario(rec, scen, ctrl)
        orig = with_tracker(env)
        t0 = time.perf_counter()
        row = play_game(model, env, ctrl, seed)
        env.reset = orig
        rec.write({"kind": "end", "seed": seed, "mode": "shop", "scenario": scen_name, "row": jl(row),
                   "forced": rec.forced, "seconds": time.perf_counter() - t0})
        rec.close()
        print(json.dumps({"seed": seed, "scenario": scen_name, "blinds": row["blinds"],
                          "visits": row["shop_visits"], "s": round(time.perf_counter() - t0, 1)}), flush=True)


def run_evalfix(seed, n, out):
    """Synthetic played hands (1-5 cards) for the plain evaluator: ranks and suits drawn with numpy
    default_rng(seed), Stone / Wild / debuffed Wild / duplicate cards mixed in; 42404f6's evaluate_hand(played) on
    each. One record per hand: the exported cards (converter card form) and the answer (detected hand, scoring
    positions)."""
    from jackdaw.engine.card_factory import create_playing_card
    from jackdaw.engine.data.enums import Rank, Suit
    od = Path(out) / "evalfix"
    od.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    ranks, suits = list(Rank), list(Suit)
    card_module.reset_sort_id_counter()
    f = X.gz_writer(od / f"s{seed}.jsonl.gz")
    for k in range(n):
        size = int(rng.integers(1, 6))
        shape = int(rng.integers(0, 4))          # 0 random, 1 one rank-heavy, 2 one suit, 3 a run
        cards = []
        r0, s0 = int(rng.integers(0, 13)), int(rng.integers(0, 4))
        for i in range(size):
            if shape == 1 and rng.random() < 0.7:
                r, su = r0, int(rng.integers(0, 4))
            elif shape == 2:
                r, su = int(rng.integers(0, 13)), s0
            elif shape == 3:
                r, su = (r0 + i) % 13, int(rng.integers(0, 4))
            else:
                r, su = int(rng.integers(0, 13)), int(rng.integers(0, 4))
            u = rng.random()
            enh = "m_stone" if u < 0.12 else ("m_wild" if u < 0.3 else "c_base")
            c = create_playing_card(suits[su], ranks[r], enhancement=enh)
            if enh == "m_wild" and rng.random() < 0.3:
                c.debuff = True
            elif rng.random() < 0.05:
                c.debuff = True
            cards.append(c)
        ev = evaluate_hand(cards)
        pos = {id(c): j for j, c in enumerate(cards)}
        f.write(json.dumps({"kind": "evalfix", "seed": seed, "k": k, "cards": [jl(CV.export_card(c)) for c in cards],
                            "detected": ev.detected_hand, "scoring": [pos[id(c)] for c in ev.scoring_cards]}) + "\n")
    f.close()
    print(json.dumps({"evalfix": n, "seed": seed}), flush=True)


SCENARIOS = ("plain", "stickers", "credit", "perframe", "aura", "packs")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("look", "nodefix", "cli", "shop", "evalfix"))
    ap.add_argument("args", nargs="+")
    ap.add_argument("--inject", default=None, choices=(None, "evalfix"))
    a = ap.parse_args()
    assert pure_score.rng_mode() == "copy"
    if a.mode in ("look", "nodefix"):
        first, n, out = int(a.args[0]), int(a.args[1]), a.args[2]
        seeds = range(first, first + n)
    elif a.mode == "cli":
        kind, first, n, workers, out = a.args[0], int(a.args[1]), int(a.args[2]), int(a.args[3]), a.args[4]
        assert kind in KIND_CODE, kind
        seeds = range(first, first + n)
    elif a.mode == "evalfix":
        first, n, out = int(a.args[0]), int(a.args[1]), a.args[2]
        seeds = [first]
    else:
        scen, first, n, out = a.args[0], int(a.args[1]), int(a.args[2]), a.args[3]
        assert scen in SCENARIOS, scen
        seeds = range(first, first + n)
    assert all(SEED_BLOCK[0] <= s <= SEED_BLOCK[1] and not X.forbidden(s) for s in seeds), list(seeds)
    if a.mode == "look":
        run_look(first, n, out)
    elif a.mode == "nodefix":
        run_look(first, n, out, nodefix=True)
    elif a.mode == "cli":
        run_cli(kind, first, n, workers, out, inject=a.inject)
    elif a.mode == "evalfix":
        run_evalfix(first, n, out)
    else:
        run_shop(scen, first, n, out)


if __name__ == "__main__":
    main()
