"""Stage 0 PROTOTYPE of rust_score.Board edits (plan section 3), Rust 0.2.3 side. Not the Stage 2 module."""
import copy
from jackdaw.core import Game, GameBuilder

_HASH = {}

def hashed_seed(seed: str) -> float:
    """Rust's own pseudohash of a seed string (read from a fresh run; item (ii) compares it with Python's)."""
    if seed not in _HASH:
        _HASH[seed] = GameBuilder(seed=seed).build().to_dict()["rng"]["hashed_seed"]
    return _HASH[seed]

def seeded_rng(d: dict, seed: str) -> None:
    """Independent / sequence mode: the rng section is built from the seed alone (no live value copied)."""
    d["run"]["seed"] = seed
    d["rng"] = {"seed": seed, "hashed_seed": hashed_seed(seed), "streams": {}}

def _new_ids(d: dict, cards: list) -> None:
    for c in cards:
        c["sort_id"] = d["sim"]["next_sort_id"]; d["sim"]["next_sort_id"] += 1

def pad_card(template: dict) -> dict:
    """An inert pad: base card, unenhanced, no edition or seal, 2 of Spades (not Stone, not a 9, not a face)."""
    p = copy.deepcopy(template)
    p.update(center="c_base", edition=None, seal=None, debuff=False, facing="front", front="S_2", added_to_deck=False)
    p["base"].update(suit="Spades", value="2", original_value="2", id=2, nominal=2, face_nominal=0.0,
                     suit_nominal=0.04, suit_nominal_original=0.004, times_played=0)
    for k in ("bonus", "perma_bonus", "mult", "h_mult", "p_dollars", "h_dollars", "t_mult", "t_chips"):
        p["ability"][k] = 0
    p["ability"]["x_mult"] = 1; p["ability"]["h_x_mult"] = 0; p["ability"]["extra"] = None
    return p

def shop_board(base: dict, spec: dict, ids: list, k: int) -> Game:
    """Shop C stage-1 board for sample k (pad route)."""
    d = copy.deepcopy(base)
    pool = {c["sort_id"]: c for a in ("deck", "hand", "discard") for c in d["areas"][a]}
    hand = [copy.deepcopy(pool[i]) for i in ids]
    for c in hand: c["debuff"] = False; c["facing"] = "front"
    rest = [copy.deepcopy(c) for sid, c in pool.items() if sid not in set(ids)]
    for c in rest: c["debuff"] = False; c["facing"] = "front"
    pads = [pad_card(hand[0]) for _ in hand]; _new_ids(d, pads)
    jokers = copy.deepcopy(spec["jokers"]); _new_ids(d, jokers)
    for j in jokers: j["added_to_deck"] = True
    d["phase"] = "selecting_hand"; d["pack"] = None
    for a in ("shop_jokers", "shop_vouchers", "shop_booster", "pack_cards", "play", "discard"): d["areas"][a] = []
    d["areas"]["hand"] = hand; d["areas"]["deck"] = rest + pads; d["areas"]["jokers"] = jokers
    d["game"]["starting_deck_size"] += len(pads)
    d["game"]["hand_size"] = spec["hand_size"]; d["game"]["probabilities_normal"] = spec["normal"]; d["game"]["chips"] = 0
    d["hands"] = copy.deepcopy(spec["hands"])
    rr = d["round_resets"]; cr = d["current_round"]
    cr.update(hands_left=rr["hands"], discards_left=rr["discards"], hands_played=0, discards_used=0)
    d["blind"] = {"key": "bl_small", "chips": spec["blind_chips"], "mult": 1, "dollars": 3, "boss": False, "disabled": False,
                  "triggered": False, "prepped": False, "eye_hands": [], "mouth_hand": None, "discards_sub": None, "hands_sub": None}
    d["game"]["blind_on_deck"] = "Small"
    seeded_rng(d, f"NOPEEK{spec['seed_base'] + k}")
    return Game.from_dict(d)

def swap_board(live: dict, node_ids: list, extra_hands_left: int = 1) -> Game:
    """Swap route (plan section 3, lookahead): hand = the node hand; deck = (live deck + live hand) minus the node hand,
    so the deck length and the deck-plus-hand multiset are the live ones; counters fixed at live hands_left + 1; the
    live rng (copy mode); The Hook disabled; Cerulean Bell's forced selection cleared."""
    d = copy.deepcopy(live)
    pool = {c["sort_id"]: c for a in ("deck", "hand") for c in d["areas"][a]}
    ids = set(node_ids)
    d["areas"]["hand"] = [pool[i] for i in node_ids]
    d["areas"]["deck"] = [c for c in d["areas"]["deck"] + live["areas"]["hand"] if c["sort_id"] not in ids]
    d["areas"]["deck"] = [pool[c["sort_id"]] for c in d["areas"]["deck"]]
    d["current_round"]["hands_left"] += extra_hands_left
    if d["blind"]["key"] == "bl_hook": d["blind"]["disabled"] = True
    if d["blind"]["key"] == "bl_final_bell":
        for c in d["areas"]["hand"]: c["ability"]["forced_selection"] = None
    return Game.from_dict(d)
