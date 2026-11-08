"""Stage 1 step 1 test-data helpers, 42404f6 side (py-42404f6 + the frozen checkout's scripts).

Shared by cases_py.py (1.2) and fixtures_py.py (1.3): paths, seed guard, deterministic gzip, the converter call
(stage0/convert.py, pinned by sha256 in report.md), the Stage 0 (vi) table builder, and the state injections.
Every injection works on a deep copy and reaches the target phase through py_step where the engine has a path
(blind select, booster opening, scoring), so the engine sets boss effects, pack contents and dealt hands itself."""
import copy, dataclasses, gzip, io, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
S0 = os.path.join(os.path.dirname(os.path.dirname(HERE)), "stage0")
sys.path[:0] = [S0, os.path.join(S0, "upstream_0ca1802"), os.path.expanduser("~/.t3/worktrees/balatro_rl/pre-rust-port/scripts")]
import numpy as np
import convert, canon
import balatro_wrappers as bw
from baselines import best_play, all_combos           # frozen checkout's greedy rule, a state-building policy only
from diagnose_hand_play import prepare_state
from jackdaw.env.balatro_env import _action_mask_to_game
from jackdaw.env.action_space import get_consumable_target_info
from jackdaw.engine.game import step as py_step, forced_card_index
from jackdaw.engine import actions as A
from jackdaw.engine.blind import Blind
from jackdaw.engine import card as card_module
from jackdaw.engine.card import Card
from jackdaw.engine.card_factory import create_joker, create_consumable
from jackdaw.engine.data.prototypes import TAROTS, SPECTRALS, PLANETS, BLINDS

CFGS = [("b218_a500", True, 500), ("b218_a640", True, 640), ("b200_a500", False, 500), ("b200_a640", False, 640)]
SHOWDOWN = sorted(k for k, v in BLINDS.items() if (v.boss or {}).get("showdown"))   # the 5 Ante 8 bosses
CONS = sorted(TAROTS) + sorted(SPECTRALS) + sorted(PLANETS)
TARGETED = sorted(TAROTS) + sorted(SPECTRALS)
EDITIONS = [{"foil": True}, {"holo": True}, {"polychrome": True}]


def forbidden(s):
    return 100000 <= s <= 100299 or 200000 <= s <= 200029


def gz_writer(path):
    return io.TextIOWrapper(gzip.GzipFile(filename="", mode="wb", fileobj=open(path, "wb"), mtime=0), encoding="utf-8")


def gz_lines(path):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt") as f:
        return [json.loads(l) for l in f]


def act(t):
    name, *vals = t; cls = getattr(A, name)
    kw = {f.name: (tuple(v) if isinstance(v, list) else v) for f, v in zip(dataclasses.fields(cls), vals)}
    return cls(**kw)


def tape(a):
    vals = [list(v) if isinstance(v, tuple) else (v.value if hasattr(v, "value") else v) for v in
            (getattr(a, f.name) for f in dataclasses.fields(a))]
    return [type(a).__name__, *vals]


def ph(gs):
    p = gs.get("phase"); return p.value if hasattr(p, "value") else str(p)


def snap_of(gs):
    return json.loads(json.dumps(canon.to_json_compatible(convert.py_state_to_snapshot(gs))))


def fa(a):
    return [int(a.action_type), a.entity_target, list(a.card_target) if a.card_target is not None else None]


_env42 = None


def env42():
    global _env42
    if _env42 is None:
        _env42 = bw.make_base_env()   # installs the full card table (Bell filter off); budgets/slots set per call
    return _env42


def tables(gs, kbase):
    """42404f6's table under each config with default_rng(K), K = kbase*4 + config index (Stage 0 (vi) rule)."""
    e = env42()
    mask = e._inner._action_mask(gs); gm = _action_mask_to_game(mask)
    res = {}
    for i, (name, full, slots) in enumerate(CFGS):
        bw.set_combo_budget(full); bw.set_action_space(slots)
        K = kbase * 4 + i
        e._rng = np.random.default_rng(K)
        tab = e._enumerate_actions(gm, {"raw_state": gs})
        res[name] = {"K": K, "table": [fa(a) for a in tab], "rng_after": str(e._rng.bit_generator.state["state"]["state"])}
    m = {"type_mask": [bool(x) for x in gm.type_mask], "card_mask": [bool(x) for x in gm.card_mask],
         "entity_masks": {str(int(k)): [bool(x) for x in v] for k, v in gm.entity_masks.items()},
         "min": int(gm.min_card_select), "max": int(gm.max_card_select), "forced": gm.forced_card}
    cti = []
    for area in ("consumables", "pack_cards"):
        for j, c in enumerate(gs.get(area) or []):
            if getattr(c, "ability", {}).get("set") in ("Tarot", "Spectral", "Planet"):
                cti.append([area, j, c.center_key, list(get_consumable_target_info(c))])
    return res, m, cti


# ---------------------------------------------------------------- state edits (all on copies)

def holding(raw, card):
    r = copy.deepcopy(raw); r["jokers"] = list(r["jokers"]) + [card]; card.add_to_deck(r); return r


def bigger_hand(gs, jokers, n_extra):
    r = gs
    for k in jokers: r = holding(r, create_joker(k))
    r = copy.deepcopy(r) if not jokers else r
    for _ in range(n_extra):
        if r["deck"]: r["hand"].append(r["deck"].pop())
    return r


def with_bell(gs, k):
    r = copy.deepcopy(gs); ante = r["round_resets"]["ante"]
    r["blind"] = Blind.create("bl_final_bell", ante)
    for c in r["hand"]: c.ability["forced_selection"] = None
    r["hand"][k % len(r["hand"])].ability["forced_selection"] = True
    return r


def booster_card(key, gs):
    c = Card(); c.set_ability(key)
    c.set_cost(inflation=gs.get("inflation", 0), discount_percent=gs.get("discount_percent", 0),
               ante=gs.get("round_resets", {}).get("ante", 1), booster_ante_scaling=gs.get("booster_ante_scaling", False))
    return c


def open_pack(shop_gs, key, held=()):
    """A real pack: the booster is put in shop slot 0 and opened by the engine (generate_pack_cards, dealt hand)."""
    g = copy.deepcopy(shop_gs); g["dollars"] = max(int(g.get("dollars", 0)), 100)
    g["shop_boosters"] = [booster_card(key, g)] + list(g.get("shop_boosters") or [])[1:]
    if held: g["consumables"] = [create_consumable(h) for h in held]
    return py_step(g, A.OpenBooster(card_index=0))


def at_ante8(bs_gs, boss, on_deck="Boss"):
    """A blind-select state moved to Ante 8 with `boss` as the Boss choice and `on_deck` up."""
    g = copy.deepcopy(bs_gs); rr = g["round_resets"]
    rr["ante"] = 8; rr["blind_ante"] = 8; rr["blind_choices"]["Boss"] = boss
    rr["blind_states"] = ({"Small": "Defeated", "Big": "Defeated", "Boss": "Select"} if on_deck == "Boss"
                         else {"Small": "Select", "Big": "Upcoming", "Boss": "Upcoming"})
    g["blind_on_deck"] = on_deck
    return g


def greedy_indices(gs):
    g = prepare_state(gs); best, _ = best_play(g, g["hand"], all_combos(len(gs["hand"])))
    best = tuple(sorted(best)); f = forced_card_index(gs["hand"])
    if f is not None and f not in best:
        best = tuple(sorted(set(best[:4]) | {f}))
    return best


def play(gs, idx):
    return py_step(copy.deepcopy(gs), A.PlayHand(card_indices=tuple(idx)))


def set_target(gs, chips, hands_left=None):
    g = copy.deepcopy(gs); g["blind"].chips = chips
    if hands_left is not None: g["current_round"]["hands_left"] = hands_left
    return g


def editioned_hand(gs, which="all"):
    g = copy.deepcopy(gs)
    for i, c in enumerate(g["hand"]):
        if which == "all" or (which == "first" and i == 0):
            c.set_edition(EDITIONS[i % 3])
    return g


def full_jokers(gs, key="j_joker"):
    r = gs
    while len(r["jokers"]) < r.get("joker_slots", 5):
        r = holding(r, create_joker(key))
    return r if r is not gs else copy.deepcopy(gs)


def shop_joker(gs, card, slot=0):
    g = copy.deepcopy(gs); g["dollars"] = max(int(g.get("dollars", 0)), 100)
    card.set_cost(inflation=g.get("inflation", 0), discount_percent=g.get("discount_percent", 0),
                  ante=g.get("round_resets", {}).get("ante", 1))
    cards = list(g.get("shop_cards") or [])
    if cards: cards[slot % len(cards)] = card
    else: cards = [card]
    g["shop_cards"] = cards
    return g


def stickered(gs):
    g = copy.deepcopy(gs)
    js = [create_joker("j_joker", eternal=True), create_joker("j_greedy_joker", perishable=True),
          create_joker("j_lusty_joker", rental=True), create_joker("j_wrathful_joker", eternal=True, rental=True)]
    for j in js: j.add_to_deck(g)
    g["jokers"] = js
    return g
