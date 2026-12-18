"""The offline Balatro University teacher (bu_bc_ppo, `notes/decisions/v3/bu_bc_ppo/prereg.md`).

A rule player that labels demonstration games for behaviour cloning. It never runs at test time, in training or in
evaluation: `train_ppo_baseline.py` and `v3_eval.py` do not import it (`tests/test_bu_teacher.py` checks).

Data flow, one decision:

    snapshot JSON --public_state()--> Public --+
    table + mask  --legal_actions()--> [Act]  --+--> Teacher.act() --> (action index, rule name)
    obs["menu*"]  (the agent's own score menus) +

`public_state` is the only reader of the snapshot. It keeps what a player sees on screen and drops the rest: the draw
pile becomes a sorted multiset (never its order), and `rng`, `sim`, `orbital_choices`, `sets` (except owned
vouchers) and `pending_*` never leave it. The teacher reads `Public`, the legal actions and the menus, nothing else.

Rules come from the reconciled Balatro University brief (prereg section 3): survival first, then the $25 interest
floor, econ jokers early and ×Mult late, the $20 Arcana gate, Standard packs for seals only, tier-1 vouchers, capped
rerolls, never skip a blind, Director's Cut boss rerolls, Verdant Leaf sell, single-hand dig with discards.
Joker order is purchase order (no moves on this checkout), so a buy is valued in the rightmost slot.
"""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field

import numpy as np

# action types (jackdaw.env.ActionType)
PLAY, DISCARD, SELECT, SKIP, CASH_OUT, REROLL, NEXT_ROUND, SKIP_PACK, BUY, SELL_J, SELL_C, USE, REDEEM, OPEN, PICK = range(15)
REROLL_BOSS, BUY_USE = 21, 22

TEACHER_VERSION = 8

# ------------------------------------------------------------------------------------------------ public state
RANKS = {"2": 2, "3": 3, "4": 4, "5": 5, "6": 6, "7": 7, "8": 8, "9": 9, "10": 10, "Jack": 11, "Queen": 12,
         "King": 13, "Ace": 14}


@dataclass(frozen=True)
class Card:
    rank: int            # 2..14, 0 for a Stone or face-down card
    suit: str            # "" for a Stone or face-down card
    enh: str             # center key: c_base, m_glass, m_steel, ...
    edition: str         # "", foil, holo, polychrome, negative
    seal: str            # "", Red, Blue, Gold, Purple
    debuff: bool


@dataclass(frozen=True)
class Item:
    key: str
    cost: int
    sell: int
    edition: str
    ability: tuple       # (mult, x_mult, t_chips, t_mult, extra) as public numbers on the card


@dataclass
class Public:
    phase: str
    ante: int
    round: int
    blind_on_deck: str
    dollars: int
    interest_cap: int
    hands_left: int
    discards_left: int
    hand_size: int
    joker_slots: int
    consumable_slots: int
    reroll_cost: int
    base_reroll_cost: int
    free_rerolls: int
    blind_key: str
    blind_disabled: bool
    blind_target: float
    chips_scored: float
    boss_choice: str
    blind_tags: dict
    boss_rerolled: bool
    hand_levels: dict    # hand name -> (level, played, visible)
    jokers: list
    consumables: list
    shop: list           # shop_jokers area: jokers, planets, tarots, spectrals
    vouchers: list
    boosters: list
    pack_kind: str
    pack_cards: list     # Item for consumables and jokers, Card for playing cards
    pack_choices: int
    hand: list
    deck_counts: Counter  # public multiset of the draw pile (rank, suit, enh)
    vouchers_owned: frozenset
    jokers_face_down: bool


def _edition(e) -> str:
    if not e:
        return ""
    if isinstance(e, str):
        return e.lower()
    if isinstance(e, dict):
        for k in ("type", "key", "name"):
            if isinstance(e.get(k), str):
                return e[k].lower().replace("e_", "")
        for k, v in e.items():
            if v is True:
                return k.lower()
    return str(e).lower()


def _card(c: dict) -> Card:
    if c.get("facing") == "back":
        return Card(0, "", "?", "", "", bool(c.get("debuff")))
    enh = c.get("center") or "c_base"
    b = c.get("base") or {}
    stone = enh == "m_stone"
    return Card(0 if stone else RANKS.get(str(b.get("value")), 0), "" if stone else str(b.get("suit", "")),
                enh, _edition(c.get("edition")), str(c.get("seal") or ""), bool(c.get("debuff")))


def _item(c: dict) -> Item:
    a = c.get("ability") or {}
    costs = c.get("costs") or {}
    extra = a.get("extra")
    return Item(str(c.get("center")), int(costs.get("cost", 0)), int(costs.get("sell_cost", 0)),
                _edition(c.get("edition")),
                (a.get("mult", 0), a.get("x_mult", 1), a.get("t_chips", 0), a.get("t_mult", 0),
                 extra if isinstance(extra, (int, float)) else 0))


def public_state(s: dict) -> Public:
    """The player's view of a snapshot (module docstring). The only function that reads the snapshot."""
    g, cr, rr, bl, ar = s["game"], s["current_round"], s["round_resets"], s["blind"], s["areas"]
    pack = s.get("pack") or {}
    deck = Counter()
    for c in ar.get("deck", []):
        k = _card(c)
        deck[(k.rank, k.suit, k.enh)] += 1
    pack_cards = [(_item(c) if str(c.get("center", "")).startswith(("c_", "j_")) else _card(c))
                  for c in ar.get("pack_cards", [])]
    return Public(
        phase=str(s["phase"]), ante=int(rr.get("ante", 1)), round=int(g.get("round", 0)),
        blind_on_deck=str(g.get("blind_on_deck") or ""), dollars=int(g.get("dollars", 0)),
        interest_cap=int(g.get("interest_cap", 25)), hands_left=int(cr.get("hands_left", 0)),
        discards_left=int(cr.get("discards_left", 0)), hand_size=int(g.get("hand_size", 8)),
        joker_slots=int(g.get("joker_slots", 5)), consumable_slots=int(g.get("consumable_slots", 2)),
        reroll_cost=int(cr.get("reroll_cost", 5)), base_reroll_cost=int(g.get("base_reroll_cost", 5)),
        free_rerolls=int(cr.get("free_rerolls", 0)),
        blind_key=str(bl.get("key") or ""), blind_disabled=bool(bl.get("disabled")), blind_target=float(bl.get("chips") or 0),
        chips_scored=float(g.get("chips") or 0), boss_choice=str((rr.get("blind_choices") or {}).get("Boss", "")),
        blind_tags=dict(rr.get("blind_tags") or {}), boss_rerolled=bool(rr.get("boss_rerolled")),
        hand_levels={k: (int(v.get("level", 1)), int(v.get("played", 0)), bool(v.get("visible", True)))
                     for k, v in s["hands"].items()},
        jokers=[_item(c) if c.get("facing") != "back" else HIDDEN for c in ar.get("jokers", [])],
        consumables=[_item(c) for c in ar.get("consumables", [])],
        shop=[_item(c) for c in ar.get("shop_jokers", [])],
        vouchers=[_item(c) for c in ar.get("shop_vouchers", [])],
        boosters=[_item(c) for c in ar.get("shop_booster", [])],
        pack_kind=str(pack.get("kind") or ""), pack_cards=pack_cards,
        pack_choices=int(pack.get("choices_remaining") or 0),
        hand=[_card(c) for c in ar.get("hand", [])], deck_counts=deck,
        vouchers_owned=frozenset((s.get("sets") or {}).get("used_vouchers") or ()),
        jokers_face_down=any(c.get("facing") == "back" for c in ar.get("jokers", [])),
    )


#: a face-down joker (Amber Acorn): the player sees only that a joker is there
HIDDEN = Item("?", 0, 0, "", (0, 1, 0, 0, 0))


@dataclass(frozen=True)
class Act:
    index: int
    type: int
    entity: int | None
    cards: tuple


def legal_actions(table: list, mask: np.ndarray) -> list[Act]:
    return [Act(int(i), int(table[i][0]), table[i][1], tuple(table[i][2] or ()))
            for i in np.flatnonzero(mask)]


# ------------------------------------------------------------------------------------------------ game knowledge
#: White Stake base chips per ante (Ante 1..8); blind multipliers Small 1, Big 1.5, Boss 2 (exceptions below)
ANTE_BASE = (300, 800, 2000, 5000, 11000, 20000, 35000, 50000)
BOSS_MULT = {"bl_wall": 4.0, "bl_final_vessel": 6.0, "bl_needle": 1.0}

#: joker key -> (role, value in Antes 1-2, value in Antes 7-8). Roles: m +Mult, c +Chips, x ×Mult, s additive
#: scaler, sx ×Mult scaler, e econ, f fading, u utility, cp copy. Values are 0..10 (Balatro University tiers,
#: Red Deck White Stake; prereg section 3, H3-H4).
JOKERS = {
    "j_joker": ("m", 3, 1), "j_greedy_joker": ("m", 3, 1), "j_lusty_joker": ("m", 3, 1),
    "j_wrathful_joker": ("m", 3, 1), "j_gluttenous_joker": ("m", 3, 1), "j_jolly": ("m", 4, 1),
    "j_zany": ("m", 4, 2), "j_mad": ("m", 4, 2), "j_crazy": ("m", 4, 2), "j_droll": ("m", 4, 2),
    "j_sly": ("c", 3, 1), "j_wily": ("c", 3, 1), "j_clever": ("c", 3, 1), "j_devious": ("c", 3, 1),
    "j_crafty": ("c", 3, 1), "j_half": ("m", 5, 2), "j_stencil": ("x", 5, 6), "j_four_fingers": ("u", 3, 3),
    "j_mime": ("u", 3, 4), "j_credit_card": ("u", 0, 0), "j_ceremonial": ("s", 5, 4), "j_banner": ("c", 4, 1),
    "j_mystic_summit": ("m", 4, 1), "j_marble": ("u", 1, 0), "j_loyalty_card": ("x", 4, 5), "j_8_ball": ("u", 2, 0),
    "j_misprint": ("m", 4, 1), "j_dusk": ("u", 3, 3), "j_raised_fist": ("m", 4, 2), "j_chaos": ("u", 2, 1),
    "j_fibonacci": ("m", 5, 3), "j_steel_joker": ("x", 2, 3), "j_scary_face": ("c", 3, 1), "j_abstract": ("m", 5, 3),
    "j_delayed_grat": ("e", 5, 1), "j_hack": ("u", 3, 2), "j_pareidolia": ("u", 2, 2), "j_gros_michel": ("f", 6, 1),
    "j_even_steven": ("m", 4, 2), "j_odd_todd": ("c", 4, 2), "j_scholar": ("m", 3, 1), "j_business": ("e", 3, 1),
    "j_supernova": ("s", 6, 3), "j_ride_the_bus": ("s", 6, 2), "j_space": ("u", 3, 1), "j_egg": ("e", 3, 1),
    "j_burglar": ("u", 4, 2), "j_blackboard": ("x", 4, 5), "j_runner": ("s", 5, 2), "j_ice_cream": ("f", 5, 1),
    "j_dna": ("u", 4, 2), "j_splash": ("u", 2, 1), "j_blue_joker": ("c", 5, 3), "j_sixth_sense": ("u", 1, 0),
    "j_constellation": ("sx", 7, 5), "j_hiker": ("s", 4, 2), "j_faceless": ("e", 3, 1), "j_green_joker": ("s", 5, 2),
    "j_superposition": ("u", 1, 0), "j_todo_list": ("e", 3, 1), "j_cavendish": ("x", 7, 6), "j_card_sharp": ("x", 6, 6),
    "j_red_card": ("s", 4, 1), "j_madness": ("sx", 5, 4), "j_square": ("s", 5, 2), "j_seance": ("u", 1, 0),
    "j_riff_raff": ("u", 3, 1), "j_vampire": ("sx", 5, 5), "j_shortcut": ("u", 3, 2), "j_hologram": ("sx", 6, 6),
    "j_vagabond": ("u", 3, 1), "j_baron": ("x", 4, 5), "j_cloud_9": ("e", 5, 2), "j_rocket": ("e", 6, 1),
    "j_obelisk": ("sx", 5, 5), "j_midas_mask": ("u", 3, 3), "j_luchador": ("u", 2, 3), "j_photograph": ("x", 5, 4),
    "j_gift": ("e", 2, 1), "j_turtle_bean": ("u", 2, 0), "j_erosion": ("m", 3, 2), "j_reserved_parking": ("e", 3, 1),
    "j_mail": ("e", 6, 1), "j_to_the_moon": ("e", 3, 1), "j_hallucination": ("u", 1, 0), "j_fortune_teller": ("s", 3, 2),
    "j_juggler": ("u", 3, 1), "j_drunkard": ("u", 3, 1), "j_stone": ("c", 1, 1), "j_golden": ("e", 6, 1),
    "j_lucky_cat": ("sx", 3, 3), "j_baseball": ("x", 5, 6), "j_bull": ("c", 4, 2), "j_diet_cola": ("u", 3, 1),
    "j_trading": ("e", 6, 1), "j_flash": ("s", 5, 3), "j_popcorn": ("f", 6, 1), "j_trousers": ("s", 5, 2),
    "j_ancient": ("x", 5, 5), "j_ramen": ("f", 6, 3), "j_walkie_talkie": ("m", 3, 1), "j_selzer": ("f", 4, 1),
    "j_castle": ("s", 4, 2), "j_smiley": ("m", 4, 2), "j_campfire": ("sx", 6, 6), "j_ticket": ("e", 1, 0),
    "j_mr_bones": ("u", 3, 2), "j_acrobat": ("x", 4, 5), "j_sock_and_buskin": ("u", 3, 3), "j_swashbuckler": ("m", 4, 3),
    "j_troubadour": ("u", 2, 0), "j_certificate": ("u", 2, 1), "j_smeared": ("u", 2, 2), "j_throwback": ("sx", 3, 3),
    "j_hanging_chad": ("u", 4, 3), "j_rough_gem": ("e", 3, 1), "j_bloodstone": ("x", 4, 5), "j_arrowhead": ("c", 3, 2),
    "j_onyx_agate": ("m", 3, 2), "j_glass": ("sx", 2, 2), "j_ring_master": ("u", 1, 1), "j_flower_pot": ("x", 5, 5),
    "j_blueprint": ("cp", 8, 9), "j_wee": ("s", 5, 3), "j_merry_andy": ("u", 3, 1), "j_oops": ("u", 2, 2),
    "j_idol": ("x", 5, 6), "j_seeing_double": ("x", 4, 4), "j_matador": ("e", 2, 2), "j_hit_the_road": ("sx", 4, 4),
    "j_duo": ("x", 6, 7), "j_trio": ("x", 6, 7), "j_family": ("x", 6, 7), "j_order": ("x", 6, 7), "j_tribe": ("x", 6, 7),
    "j_stuntman": ("c", 6, 4), "j_invisible": ("u", 3, 2), "j_brainstorm": ("cp", 7, 9), "j_satellite": ("e", 3, 1),
    "j_shoot_the_moon": ("m", 2, 1), "j_drivers_license": ("x", 2, 3), "j_cartomancer": ("u", 3, 1),
    "j_astronomer": ("u", 2, 1), "j_burnt": ("u", 4, 2), "j_bootstraps": ("m", 4, 3), "j_caino": ("sx", 9, 9),
    "j_triboulet": ("x", 9, 9), "j_yorick": ("sx", 9, 9), "j_chicot": ("u", 9, 9), "j_perkeo": ("u", 7, 7),
}
#: hand-type jokers: they pay only when the played hand contains this type
HAND_JOKERS = {"j_jolly": "Pair", "j_zany": "Three of a Kind", "j_mad": "Two Pair", "j_crazy": "Straight",
               "j_droll": "Flush", "j_sly": "Pair", "j_wily": "Three of a Kind", "j_clever": "Two Pair",
               "j_devious": "Straight", "j_crafty": "Flush", "j_duo": "Pair", "j_trio": "Three of a Kind",
               "j_family": "Four of a Kind", "j_order": "Straight", "j_tribe": "Flush", "j_runner": "Straight",
               "j_trousers": "Two Pair", "j_square": "Four cards", "j_half": "Small hand"}
CONTAINS = {"Pair": {"Pair", "Two Pair", "Three of a Kind", "Full House", "Four of a Kind", "Five of a Kind",
                     "Flush House", "Flush Five"},
            "Three of a Kind": {"Three of a Kind", "Full House", "Four of a Kind", "Five of a Kind", "Flush House",
                                "Flush Five"},
            "Two Pair": {"Two Pair", "Full House", "Flush House"},
            "Four of a Kind": {"Four of a Kind", "Five of a Kind", "Flush Five"},
            "Straight": {"Straight", "Straight Flush"},
            "Flush": {"Flush", "Straight Flush", "Flush House", "Flush Five"}}
EDITION_BONUS = {"foil": 1.0, "holo": 1.5, "polychrome": 3.0, "negative": 3.0}
PLANET_HAND = {"c_pluto": "High Card", "c_mercury": "Pair", "c_uranus": "Two Pair", "c_venus": "Three of a Kind",
               "c_saturn": "Straight", "c_jupiter": "Flush", "c_earth": "Full House", "c_mars": "Four of a Kind",
               "c_neptune": "Straight Flush", "c_planet_x": "Five of a Kind", "c_ceres": "Flush House",
               "c_eris": "Flush Five"}
#: vouchers: key -> (priority 0..10, earliest ante, latest ante)
VOUCHERS = {"v_overstock_norm": (9, 1, 8), "v_grabber": (9, 1, 7), "v_paint_brush": (8, 1, 7),
            "v_directors_cut": (6, 1, 7), "v_antimatter": (9, 1, 8), "v_nacho_tong": (8, 1, 7),
            "v_palette": (7, 1, 7), "v_overstock_plus": (7, 1, 8), "v_seed_money": (7, 2, 5),
            "v_money_tree": (6, 2, 5), "v_wasteful": (5, 1, 6), "v_recyclomancy": (4, 1, 6),
            "v_clearance_sale": (5, 1, 6), "v_liquidation": (4, 1, 6), "v_reroll_surplus": (5, 1, 7),
            "v_reroll_glut": (4, 1, 7), "v_hone": (3, 1, 5), "v_glow_up": (3, 1, 5)}
#: Tarots that need no target (used at once)
FREE_TAROTS = {"c_hermit", "c_temperance", "c_judgement", "c_high_priestess", "c_emperor", "c_wheel_of_fortune",
               "c_fool"}
ENH_TAROT = {"c_chariot": "m_steel", "c_justice": "m_glass", "c_magician": "m_lucky", "c_empress": "m_mult",
             "c_heirophant": "m_bonus", "c_devil": "m_gold", "c_lovers": "m_wild"}
SUIT_TAROT = {"c_star": "Diamonds", "c_moon": "Clubs", "c_sun": "Hearts", "c_world": "Spades"}
TAROT_MAX = {"c_chariot": 1, "c_justice": 1, "c_magician": 2, "c_empress": 2, "c_heirophant": 2, "c_devil": 1,
             "c_lovers": 1, "c_star": 3, "c_moon": 3, "c_sun": 3, "c_world": 3, "c_strength": 2, "c_hanged_man": 2,
             "c_death": 2}
#: Boss blinds worth a Director's Cut reroll
BAD_BOSSES = {"bl_needle", "bl_wall", "bl_flint", "bl_psychic", "bl_eye", "bl_mouth", "bl_arm", "bl_ox", "bl_water",
              "bl_plant", "bl_manacle", "bl_tooth"}


def blind_target(ante: int, which: str, boss_key: str = "") -> float:
    base = ANTE_BASE[min(max(ante, 1), 8) - 1] if ante <= 8 else ANTE_BASE[-1] * (ante - 7) * 2
    return base * {"Small": 1.0, "Big": 1.5}.get(which, BOSS_MULT.get(boss_key, 2.0))


def joker_value(key: str, ante: int, main_hand: str, edition: str = "") -> float:
    role, early, late = JOKERS.get(key, ("u", 2, 1))
    t = min(max((ante - 2) / 5.0, 0.0), 1.0)
    v = early + (late - early) * t
    need = HAND_JOKERS.get(key)
    if need in CONTAINS:
        v += 1.5 if main_hand in CONTAINS[need] else -1.5
    return v + EDITION_BONUS.get(edition, 0.0)


def main_hand(p: Public) -> str:
    """The hand type the run is built around (BU: commit to one hand): times played, levels and the hand-type
    jokers held that pay on it. Ties go to the more common hand (BASE_ORDER)."""
    support = Counter()
    for j in p.jokers:
        need = HAND_JOKERS.get(j.key)
        for h in CONTAINS.get(need, ()):
            support[h] += 1
    best, key = "Pair", (-1.0, 0)
    for i, (h, (lvl, played, vis)) in enumerate(p.hand_levels.items()):
        if not vis or h not in BASE_ORDER:
            continue
        k = (played + 4 * (lvl - 1) + 6 * support[h] + BASE_ORDER[h], 0)
        if k > key:
            best, key = h, k
    return best


#: prior for the main hand before the run has played anything (common hands first)
BASE_ORDER = {"Pair": 3.0, "Two Pair": 2.5, "Flush": 2.0, "Three of a Kind": 1.5, "Straight": 1.0,
              "Full House": 1.0, "High Card": 0.0, "Four of a Kind": 0.5, "Straight Flush": 0.0}


# ------------------------------------------------------------------------------------------------ hypothetical scoring
class Scorer:
    """H4's marginal ratio: the best PlayHand score the agent's own score menu (`menu`, the honest lower bound) gives
    on a hand the player held recently, with a changed joker set or hand levels. Each query injects a copy of that
    hand-play snapshot into a scratch env (`NativeEnv.inject_snapshot`) and reads the menu: the live game is never
    touched, and the menu reads only what the player sees (never the draw order or the RNG)."""

    def __init__(self, make_env, keep: int = 4):
        self.env = make_env("SCRATCH")
        self.env.reset(seed=1)
        sel = next(i for i, x in enumerate(self.env.table_tuples()) if x[0] == SELECT and self.env.action_masks()[i])
        self.env.step(sel)
        self.keep = keep
        self.refs: list[dict] = []
        self.cache: dict = {}
        self.queries = 0

    def observe(self, snap: dict) -> None:
        """Keep a face-up hand-play snapshot as a reference hand (the newest `keep`)."""
        hand = snap["areas"]["hand"]
        if not hand or any(c.get("facing") == "back" for c in hand + snap["areas"]["jokers"]):
            return
        s = json.loads(json.dumps(snap))
        s["blind"].update({"key": "bl_small", "boss": False, "disabled": False, "chips": SCORE_TARGET, "mult": 1,
                           "triggered": False})
        s["game"]["chips"] = 0
        for c in s["areas"]["hand"]:
            c["debuff"] = False
        s["_id"] = len(self.refs) and self.refs[-1]["_id"] + 1
        self.refs = (self.refs + [s])[-self.keep:]
        self.cache.clear()

    def best(self, ref: dict, jokers: list, hands: dict) -> float:
        key = (ref["_id"], json.dumps(jokers, sort_keys=True), json.dumps(hands, sort_keys=True))
        v = self.cache.get(key)
        if v is None:
            s = dict(ref)
            s["areas"] = dict(ref["areas"], jokers=jokers)
            s["hands"] = hands
            s["sim"] = dict(ref["sim"], next_sort_id=max([ref["sim"]["next_sort_id"]] + [j["sort_id"] + 1 for j in jokers]))
            s = {k: v for k, v in s.items() if k != "_id"}
            o = self.env.inject_snapshot(json.dumps(s))
            m, tt = self.env.action_masks(), self.env.table_tuples()
            v = max([float(o["menu"][i]) for i in np.flatnonzero(m) if tt[i][0] == PLAY] + [0.0]) * SCORE_TARGET
            self.cache[key] = v = max(v, 1.0)
            self.queries += 1
        return v

    def best_now(self, snap: dict, drop: int | None = None) -> float:
        """Best play score on the live hand as it is (debuffs kept), or with joker `drop` sold and the blind disabled
        (Verdant Leaf: a sale lifts the debuff, jackdaw shop.rs:347). Same honest menu, on the scratch env."""
        s = json.loads(json.dumps(snap))
        s["blind"].update(chips=SCORE_TARGET)
        s["game"]["chips"] = 0
        if drop is not None:
            s["areas"]["jokers"] = [j for k, j in enumerate(s["areas"]["jokers"]) if k != drop]
            s["blind"]["disabled"] = True
            for c in s["areas"]["hand"]:
                c["debuff"] = False
        o = self.env.inject_snapshot(json.dumps(s))
        m, tt = self.env.action_masks(), self.env.table_tuples()
        return max([float(o["menu"][i]) for i in np.flatnonzero(m) if tt[i][0] == PLAY] + [0.0]) * SCORE_TARGET

    def gain(self, jokers_before: list, jokers_after: list, hands_before: dict, hands_after: dict | None = None) -> float:
        """Mean log2 score ratio after/before over the reference hands (0 when there is none)."""
        if not self.refs:
            return 0.0
        ha = hands_after if hands_after is not None else hands_before
        return float(np.mean([np.log2(self.best(r, jokers_after, ha) / self.best(r, jokers_before, hands_before))
                              for r in self.refs]))

    def power(self, jokers: list, hands: dict) -> float:
        """Mean best single-hand score over the reference hands."""
        return float(np.mean([self.best(r, jokers, hands) for r in self.refs])) if self.refs else 0.0


SCORE_TARGET = 1e8          # the injected blind's chips: menu = score / chips stays below its clip of 3
#: horizon bonus (log2 units) by role and ante: what the score now misses (H3 econ early, H4 scalers early,
#: xMult scalers all game, fading jokers late, copy jokers in purchase order)
def role_bonus(key: str, ante: int) -> float:
    role = JOKERS.get(key, ("u", 2, 1))[0]
    early = ante <= 3
    return {"e": 0.6 if early else 0.3 if ante == 4 else 0.0, "s": 0.5 if early else 0.2 if ante == 4 else 0.0,
            "sx": 0.6 if ante <= 5 else 0.3, "f": 0.0 if early else -0.3, "cp": 0.5, "u": 0.15}.get(role, 0.0)


def level_up(hands: dict, h: str) -> dict:
    out = json.loads(json.dumps(hands))
    c, m = LEVEL_UP[h]
    out[h]["level"] += 1
    out[h]["chips"] += c
    out[h]["mult"] += m
    return out


# ------------------------------------------------------------------------------------------------ the teacher
@dataclass
class Teacher:
    """One game's teacher. Memory is public only: the best single-hand score seen this ante and the visit's action
    count (both visible to a player)."""
    power: float = 0.0               # best single-hand score the player has seen in the last round (from the menu)
    round_best: float = 0.0
    visit_actions: int = 0
    rerolls_this_shop: int = 0
    last_phase: str = ""
    counts: Counter = field(default_factory=Counter)
    scorer: Scorer | None = None
    snap: dict | None = None
    verdant: str = "judge"           # Verdant Leaf: "judge" (default: sell only if a sale scores more now), "never", "if_needed", "always"

    # ---- dispatch
    def act(self, p: Public, legal: list[Act], obs: dict, snap: dict | None = None) -> tuple[int, str]:
        """One decision. `snap` (the raw snapshot) reaches only the Scorer, which reads it through the score menu."""
        self.snap = snap
        if not legal:       # an empty table (e.g. a pack of targeted Tarots, tests/test_v3_stuck_pack.py): step action 0
            self.counts["no_legal_action"] += 1      # so the env ends the game and records the dead end
            return 0, "no_legal_action"
        if self.scorer is not None and snap is not None and p.phase == "selecting_hand":
            self.scorer.observe(snap)
        if p.phase not in ("shop", "pack_opening"):
            self.visit_actions = 0
        if p.phase == "shop" and self.last_phase not in ("shop", "pack_opening"):
            self.rerolls_this_shop = 0
        self.last_phase = p.phase
        by_type: dict[int, list[Act]] = {}
        for a in legal:
            by_type.setdefault(a.type, []).append(a)
        fn = {"blind_select": self.blind_select, "selecting_hand": self.hand, "shop": self.shop,
              "pack_opening": self.pack, "round_eval": self.round_eval}.get(p.phase, self.fallback)
        a, why = fn(p, by_type, obs)
        if p.phase in ("shop", "pack_opening"):
            self.visit_actions += 1
            if a.type == REROLL:
                self.rerolls_this_shop += 1
        self.counts[why] += 1
        return a.index, why

    def fallback(self, p, by_type, obs):
        return next(iter(by_type.values()))[0], "fallback"

    def round_eval(self, p, by_type, obs):
        if CASH_OUT in by_type:
            return by_type[CASH_OUT][0], "cash_out"
        return self.fallback(p, by_type, obs)

    # ---- blind select
    def blind_select(self, p, by_type, obs):
        if (REROLL_BOSS in by_type and p.boss_choice in BAD_BOSSES and p.dollars >= 10):
            return by_type[REROLL_BOSS][0], "reroll_boss"
        if SELECT in by_type:
            return by_type[SELECT][0], "select_blind"
        return self.fallback(p, by_type, obs)

    # ---- hand play
    def hand(self, p, by_type, obs):
        menu, plays = obs["menu"], by_type.get(PLAY, [])
        if p.blind_key == "bl_final_leaf" and not p.blind_disabled and SELL_J in by_type and p.jokers \
                and self._verdant_sell(p, by_type, obs):
            weakest = min(range(len(p.jokers)), key=lambda i: self._keep_value(p, p.jokers[i]))
            if self.verdant == "judge" and self.scorer is not None and self.snap is not None:
                weakest = max(range(len(p.jokers)), key=lambda i: self.scorer.best_now(self.snap, i))
            return next(a for a in by_type[SELL_J] if a.entity == weakest), "verdant_sell"
        for a in by_type.get(USE, []):          # planets held: use them now
            if not a.cards and p.consumables[a.entity].key in PLANET_HAND:
                return a, "use_planet"
        if not plays:
            return self.fallback(p, by_type, obs)
        scores = np.array([menu[a.index] for a in plays])
        if scores.max() <= 0:                    # score menus off (Amber Acorn, Stone suppression): own estimate
            scores = np.array([self._base_score(p, a.cards) for a in plays])
            needed = max(p.blind_target - p.chips_scored, 1.0)
            scores = scores / needed
        else:
            needed = max(p.blind_target - p.chips_scored, 1.0)
            self.round_best = max(self.round_best, float(scores.max()) * needed)
        best = plays[int(np.argmax(scores))]
        top = float(scores.max())
        discards = by_type.get(DISCARD, [])
        hidden = tuple(i for i, c in enumerate(p.hand) if c.enh == "?")[:5]
        if hidden and top < 1.0 and p.discards_left > 0:       # face-down cards (House, Mark, Fish): draw past them
            for a in discards:
                if a.cards == hidden:
                    return a, "discard_face_down"
        if top >= 1.0 or not discards or p.discards_left <= 0:
            return best, "play_best"
        dp = np.array([obs["menu_discard"][a.index] for a in discards])
        dr = np.array([obs["menu_discard_ratio"][a.index] for a in discards])
        if p.hands_left <= 1:
            if dp.max() > 0 or dr.max() > top:
                return discards[int(np.argmax(dp * 10 + dr))], "dig_last_hand"
            return best, "play_best"
        if dp.max() >= 0.5:
            return discards[int(np.argmax(dp * 10 + dr))], "discard_to_clear"
        if top * p.hands_left >= 1.2:
            return best, "chip_away"
        if dr.max() > 0:
            return discards[int(np.argmax(dr + dp))], "discard_to_improve"
        keep = set(best.cards)
        bad = tuple(i for i in sorted(range(len(p.hand)), key=lambda i: p.hand[i].rank) if i not in keep)[:5]
        for a in discards:
            if a.cards == bad:
                return a, "discard_unused"
        return best, "play_best"

    def _verdant_sell(self, p: Public, by_type, obs) -> bool:
        """Verdant Leaf debuffs every playing card until a joker is sold (jackdaw blind.rs:250, shop.rs:347). The base
        hand and the jokers still score, so selling is a trade: "if_needed" sells only when the best play on the menu
        (which scores the debuffed cards as they are) times the hands left cannot reach the chips still needed."""
        if self.verdant == "never":
            return False
        if self.verdant == "judge":            # sell only if some sale scores more on this hand than keeping all
            sc, snap = self.scorer, self.snap
            if sc is None or snap is None or p.jokers_face_down:
                return False
            keep = sc.best_now(snap)
            return max(sc.best_now(snap, i) for i in range(len(p.jokers))) > keep
        if self.verdant == "always":
            return p.chips_scored == 0 and p.hands_left == 4 + ("v_grabber" in p.vouchers_owned) \
                + ("v_nacho_tong" in p.vouchers_owned)
        top = max([float(obs["menu"][a.index]) for a in by_type.get(PLAY, [])] + [0.0])
        return top * max(p.hands_left, 1) < 1.0

    def _base_score(self, p: Public, cards: tuple) -> float:
        """Score of a play from hand levels and card chips only (used when the menus are off)."""
        cs = [p.hand[i] for i in cards if i < len(p.hand)]
        ht = poker_hand(cs)
        lvl = p.hand_levels.get(ht, (1, 0, True))[0]
        chips, mult = BASE_HAND[ht]
        chips += LEVEL_UP[ht][0] * (lvl - 1)
        mult += LEVEL_UP[ht][1] * (lvl - 1)
        chips += sum(min(c.rank, 10) if c.rank < 14 else 11 for c in cs)
        return float(chips * mult) * (1.0 + 0.5 * len(p.jokers))

    def _keep_value(self, p: Public, j: Item) -> float:
        return joker_value(j.key, p.ante, main_hand(p), j.edition)

    def _planet_gain(self, p: Public, key: str, mh: str) -> float:
        """log2 score gain of one level on the planet's hand over recent hands; without a scorer, main hand only."""
        h = PLANET_HAND[key]
        sc, snap = self.scorer, self.snap
        if sc is None or not sc.refs or snap is None or h not in snap["hands"]:
            return 0.3 if h == mh else 0.0
        js, hs = snap["areas"]["jokers"], snap["hands"]
        return sc.gain(js, js, hs, level_up(hs, h)) if h in LEVEL_UP else 0.0

    # ---- shop
    def _floor(self, p: Public) -> int:
        """Cash to keep at shop exit: $0 in the run's last shops, else the interest cap (H1, H5)."""
        if p.ante >= 8 and p.blind_on_deck == "Big":       # in the shop, blind_on_deck names the blind just beaten
            return 0
        return min(p.interest_cap, 25 + (25 if "v_seed_money" in p.vouchers_owned and p.ante >= 3 else 0))

    def _safe(self, p: Public) -> bool:
        """The board's projected round (best hand x hands per round) beats this ante's boss by a quarter and the next
        ante's Big Blind (H2: proj_4hand >= 1.25x upcoming boss)."""
        boss = blind_target(p.ante, "Boss", p.boss_choice)
        nxt_big = blind_target(p.ante + 1, "Big")
        power = self.power
        if self.scorer is not None and self.scorer.refs and self.snap is not None:
            power = self.scorer.power(self.snap["areas"]["jokers"], self.snap["hands"])
        return len(p.jokers) >= 2 and power * 4 >= max(1.25 * boss, nxt_big)

    def _joker_values(self, p: Public, by_type) -> tuple[list, list]:
        """(offers, owned): offers as (value, shop index) best first; owned as (value, index) weakest first. Value is the
        mean log2 score ratio on recent hands (H4) plus the role's horizon bonus; static table without a scorer."""
        # every joker on the shelf, legal to buy or not: with full slots BuyCard is masked until a sale frees one
        shelf = [i for i, it in enumerate(p.shop) if it.key.startswith("j_")]
        sc, snap = self.scorer, self.snap
        if sc is None or not sc.refs or snap is None:
            mh = main_hand(p)
            offers = [(joker_value(p.shop[i].key, p.ante, mh, p.shop[i].edition) / 10, i) for i in shelf]
            owned = [(self._keep_value(p, j) / 10, i) for i, j in enumerate(p.jokers)]
        else:
            js, hs = snap["areas"]["jokers"], snap["hands"]
            offers = []
            for i in shelf:
                c = dict(snap["areas"]["shop_jokers"][i], added_to_deck=True)
                offers.append((sc.gain(js, js + [c], hs) + role_bonus(c["center"], p.ante), i))
            owned = [(sc.gain([x for k, x in enumerate(js) if k != i], js, hs) + role_bonus(j.key, p.ante), i)
                     for i, j in enumerate(p.jokers)]
        offers.sort(key=lambda t: -t[0])
        owned.sort(key=lambda t: t[0])
        return offers, owned

    def shop(self, p, by_type, obs):
        if self.visit_actions == 0:
            self.power, self.round_best = max(self.round_best, self.power * 0.5), 0.0
        exit_ = by_type[NEXT_ROUND][0] if NEXT_ROUND in by_type else None
        if self.visit_actions >= 24 and exit_ is not None:
            return exit_, "visit_cap_exit"
        mh, floor, safe = main_hand(p), self._floor(p), self._safe(p)
        free_slots = p.joker_slots - sum(1 for j in p.jokers if j.edition != "negative")
        # 1. consumables held that need no target
        for a in by_type.get(USE, []):
            k = p.consumables[a.entity].key
            if not a.cards and (k in PLANET_HAND or k in ("c_hermit", "c_temperance", "c_black_hole")
                                or (k == "c_judgement" and free_slots > 0)):
                return a, "use_held"
        # 2. tier-1 vouchers
        for a in sorted(by_type.get(REDEEM, []), key=lambda a: -VOUCHERS.get(p.vouchers[a.entity].key, (0,))[0]):
            v = p.vouchers[a.entity]
            pri, lo, hi = VOUCHERS.get(v.key, (0, 1, 0))
            slack = 10 if pri >= 8 else 5 if pri >= 6 else 0
            if pri >= 6 and lo <= p.ante <= hi and p.dollars - v.cost >= max(floor - slack, 0):
                return a, "voucher"
        # 3. jokers: buy the best, or sell the weakest to make room (values in log2 score units)
        offers, owned = self._joker_values(p, by_type)
        buy_of = {a.entity: a for a in by_type.get(BUY, [])}
        for val, i in offers:
            it, a = p.shop[i], buy_of.get(i)
            room = free_slots > 0 or it.edition == "negative"
            left = p.dollars - it.cost
            if room and a is not None and left >= 0 and (
                    (len(p.jokers) < 3 and val >= 0.1)                  # survival: fill the board first (H2)
                    or (not safe and val >= 0.2)
                    or (val >= 0.4 and left >= floor)
                    or (val >= 0.8 and left >= floor - 10)):
                return a, "buy_joker"
            if not room and owned and val >= owned[0][0] + (0.2 if not safe else 0.4) and SELL_J in by_type:
                sell_val = p.jokers[owned[0][1]].sell
                if p.dollars + sell_val - it.cost >= (0 if not safe else min(floor, p.dollars)):
                    return next(x for x in by_type[SELL_J] if x.entity == owned[0][1]), "sell_for_upgrade"
        # 4. planets for the main hand
        for a in by_type.get(BUY_USE, []):
            it = p.shop[a.entity]
            if it.key in PLANET_HAND and self._planet_gain(p, it.key, mh) >= 0.1 \
                    and p.dollars - it.cost >= (floor if safe else min(floor, 5)):
                return a, "buy_planet"
            if it.key in ("c_hermit", "c_temperance") and p.dollars - it.cost >= 0 \
                    and (it.key != "c_hermit" or p.dollars - it.cost >= 6):
                return a, "buy_use_tarot"
        # 5. packs
        for a in by_type.get(OPEN, []):
            b = p.boosters[a.entity]
            kind = b.key.split("_")[1]
            left = p.dollars - b.cost
            if kind == "buffoon" and free_slots > 0 and (left >= floor or not safe):
                return a, "open_buffoon"
            if kind == "arcana" and left >= 20 and (p.ante <= 4 or left >= floor):
                return a, "open_arcana"
            if kind == "standard" and p.ante <= 4 and left >= max(floor, 20):
                return a, "open_standard"
            if kind == "celestial" and (left >= floor or (not safe and left >= 10)):
                return a, "open_celestial"
            if kind == "spectral" and left >= floor:
                return a, "open_spectral"
        # 6. rerolls: surplus above the floor only, capped per shop and by price (H5)
        cap = 1 if p.ante <= 3 else 2 if p.ante <= 6 else 4
        price_cap = 8 if p.ante <= 6 else 10
        if REROLL in by_type and self.rerolls_this_shop < cap and (p.free_rerolls > 0 or (
                p.reroll_cost <= price_cap and p.dollars - p.reroll_cost >= floor + 5)):
            return by_type[REROLL][0], "reroll"
        if REROLL in by_type and not safe and p.ante >= 3 and self.rerolls_this_shop < cap + 1 \
                and p.reroll_cost <= price_cap and p.dollars - p.reroll_cost >= 15:
            return by_type[REROLL][0], "reroll_unsafe"           # dying with cash is the worst outcome (H5)
        if exit_ is not None:
            return exit_, "next_round"
        return self.fallback(p, by_type, obs)

    # ---- packs
    def pack(self, p, by_type, obs):
        picks = by_type.get(PICK, [])
        skip = by_type[SKIP_PACK][0] if SKIP_PACK in by_type else None
        if self.visit_actions >= 26 and skip is not None:
            return skip, "visit_cap_skip"
        mh = main_hand(p)
        best, best_v, why = None, 0.0, "skip_pack"
        for a in picks:
            c = p.pack_cards[a.entity]
            v, w = self._pick_value(p, c, a.cards, mh)
            if v > best_v:
                best, best_v, why = a, v, w
        if best is not None:
            return best, why
        return (skip, "skip_pack") if skip is not None else self.fallback(p, by_type, obs)

    def _pick_value(self, p: Public, c, cards: tuple, mh: str) -> tuple[float, str]:
        if isinstance(c, Card):                                    # Standard pack
            v = {"Blue": 5, "Purple": 4, "Gold": 3.5, "Red": 3}.get(c.seal, 0) + \
                {"polychrome": 4, "holo": 2}.get(c.edition, 0) + (3 if c.enh == "m_gold" else 0)
            return v, "pick_card"
        k = c.key
        if k.startswith("j_"):
            free = p.joker_slots - sum(1 for j in p.jokers if j.edition != "negative")
            v = joker_value(k, p.ante, mh, c.edition)
            sc, snap = self.scorer, self.snap
            if sc is not None and sc.refs and snap is not None:
                raw = next((x for x in snap["areas"]["pack_cards"] if x.get("center") == k), None)
                if raw is not None:
                    js = snap["areas"]["jokers"]
                    v = 2.0 + 10 * (sc.gain(js, js + [dict(raw, added_to_deck=True)], snap["hands"]) + role_bonus(k, p.ante))
            return (v if (free > 0 or c.edition == "negative") else 0.0), "pick_joker"
        if k in PLANET_HAND:
            g = self._planet_gain(p, k, mh)
            return (2.0 + 10 * g if g >= 0.05 else 0.0), "pick_planet"
        if k == "c_black_hole":
            return 8.0, "pick_black_hole"
        if k == "c_soul":
            free = p.joker_slots - len(p.jokers)
            return (9.0 if free > 0 else 0.0), "pick_soul"
        if k == "c_hermit":
            return min(p.dollars, 20) / 3.0, "pick_hermit"
        if k == "c_temperance":
            return min(sum(j.sell for j in p.jokers), 50) / 4.0, "pick_temperance"
        if k == "c_judgement":
            return (4.0 if p.joker_slots > len(p.jokers) else 0.0), "pick_judgement"
        if not cards:
            return 0.0, "skip_pack"
        hand = p.hand
        sel = [hand[i] for i in cards if i < len(hand)]
        if k == "c_hanged_man":                                  # destroy low cards (thin the deck)
            return (4.0 - sum(c.rank for c in sel) / 6.0 if all(c.enh == "c_base" and not c.seal and c.rank <= 6
                                                                for c in sel) and len(sel) == 2 else 0.0), "pick_hanged_man"
        if k == "c_death":                                       # left card becomes the right card
            if len(sel) == 2 and self._card_value(sel[1], mh) > self._card_value(sel[0], mh) + 2:
                return 3.0 + (self._card_value(sel[1], mh) - self._card_value(sel[0], mh)) / 4, "pick_death"
            return 0.0, "skip_pack"
        if k == "c_strength":
            return (2.5 + sum(c.rank for c in sel) / 20 if len(sel) == 2 and all(c.rank and c.rank < 14 for c in sel)
                    else 0.0), "pick_strength"
        if k in ENH_TAROT:
            n = TAROT_MAX.get(k, 1)
            if len(sel) != n or any(c.enh != "c_base" or not c.rank for c in sel):
                return 0.0, "skip_pack"
            base = {"m_steel": 4.5, "m_glass": 4.5, "m_lucky": 3.0, "m_mult": 3.0, "m_bonus": 2.0, "m_gold": 3.0,
                    "m_wild": 2.5 if mh in ("Flush", "Straight Flush", "Flush House", "Flush Five") else 0}[ENH_TAROT[k]]
            return base + sum(c.rank for c in sel) / 30, f"pick_{k[2:]}"
        if k in SUIT_TAROT:
            flushy = mh in ("Flush", "Straight Flush", "Flush House", "Flush Five")
            if not flushy or len(sel) != 3 or any(c.suit == SUIT_TAROT[k] or not c.suit for c in sel):
                return 0.0, "skip_pack"
            return 3.0, "pick_suit"
        return 0.0, "skip_pack"

    @staticmethod
    def _card_value(c: Card, mh: str) -> float:
        return c.rank + {"m_steel": 6, "m_glass": 6, "m_lucky": 4, "m_mult": 4, "m_gold": 3, "m_bonus": 2}.get(c.enh, 0) \
            + {"polychrome": 6, "holo": 3, "foil": 2}.get(c.edition, 0) + (4 if c.seal else 0)


# ------------------------------------------------------------------------------------------------ hand evaluation
BASE_HAND = {"High Card": (5, 1), "Pair": (10, 2), "Two Pair": (20, 2), "Three of a Kind": (30, 3),
             "Straight": (30, 4), "Flush": (35, 4), "Full House": (40, 4), "Four of a Kind": (60, 7),
             "Straight Flush": (100, 8), "Five of a Kind": (120, 12), "Flush House": (140, 14), "Flush Five": (160, 16)}
LEVEL_UP = {"High Card": (10, 1), "Pair": (15, 1), "Two Pair": (20, 1), "Three of a Kind": (20, 2),
            "Straight": (30, 3), "Flush": (15, 2), "Full House": (25, 2), "Four of a Kind": (30, 3),
            "Straight Flush": (40, 4), "Five of a Kind": (35, 3), "Flush House": (40, 4), "Flush Five": (50, 3)}


def poker_hand(cards: list[Card]) -> str:
    ranks = Counter(c.rank for c in cards if c.rank)
    suits = Counter(c.suit for c in cards if c.suit)
    counts = sorted(ranks.values(), reverse=True) + [0, 0]
    flush = len(cards) == 5 and suits and max(suits.values()) == 5
    rs = sorted(ranks)
    straight = len(cards) == 5 and len(rs) == 5 and (rs[-1] - rs[0] == 4 or rs == [2, 3, 4, 5, 14])
    if counts[0] == 5:
        return "Flush Five" if flush else "Five of a Kind"
    if flush and counts[0] == 3 and counts[1] == 2:
        return "Flush House"
    if straight and flush:
        return "Straight Flush"
    if counts[0] == 4:
        return "Four of a Kind"
    if counts[0] == 3 and counts[1] == 2:
        return "Full House"
    if flush:
        return "Flush"
    if straight:
        return "Straight"
    if counts[0] == 3:
        return "Three of a Kind"
    if counts[0] == 2 and counts[1] == 2:
        return "Two Pair"
    if counts[0] == 2:
        return "Pair"
    return "High Card"
