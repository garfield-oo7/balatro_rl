"""obs v2: the observation computed from what a player can see (shop09 plan, `notes/decisions/shop09_plan.md` section 2).

obs v1 (the default, every earlier agent) is untouched: nothing here runs unless `obs_version="v2"` is passed down the
wrapper stack (`evaluate.make_env(obs_version=...)`). The native route mirrors this module (`native/crates/balatro_native/
src/public.rs`); tests/test_shop09_*.py hold both to the same outputs.

Gates, read from the live state at each settled observation (no per-card memory):
- **F (face-down deals):** the live blind key is The Wheel, The House, The Mark or The Fish, disabled or not, including
  the terminal observation of a loss. While F is on: rank/suit tallies `hand_summary[28:45]`, draw proximity
  `global[227:229]`, outs `global[230:232]` and the discard histogram `global[159:211]` are zero, and the discard menu
  is off. Pile sizes and the interest bracket `global[229]` stay.
- **J (hidden jokers):** any joker is face down (Amber Acorn). Every score-derived channel is off (hand_summary score
  fields, `menu`, `menu_high`, discard channels); gaps, tallies and `menu_hidden` stay.
- **Fail closed:** a face-down hand card while F is off raises `FaceDownOutsideGate`.

Card fields:
- **One public card key** (`public_key`): rank and suit (absent for a Stone), enhancement, edition, seal, debuff, exact
  bonus + perma_bonus. Never sort_id, times_played, original-base metadata, raw ability dicts or pile position. The
  discard simulator samples from the draw pile sorted by this key (L1).
- **Stone** is rankless and suitless at every public boundary (L5): card rows (rank, suit, nominal chips, face flag
  zeroed; column 13 of an all-Stone area marks the first visible Stone), tallies, draw gaps, proximity and outs, the
  histogram, candidate combos and keep sets, the discard seed.
- **Score suppression:** score channels (and the discard menu) are off when any playing card the player owns is a Stone
  and the board holds a member of `STONE_SUPPRESS` (build decision 1: the whole card set, not hand or draw pile), and
  under gate F with a face-down hand card when the board holds a member of `TALLY_SUPPRESS` (L7: the honest board drops
  face-down hand cards, so full-deck tallies would read their hidden enhancements).
- **times_played** is zero in every card row (L6).
- **S9:** the table generator gets `S9_SEED` at every reset (`compat_env.CompatGymEnv`), independent of the deal.
"""
from __future__ import annotations

import zlib
from collections import defaultdict
from typing import Any

import numpy as np

from rust_view import RANK_ID, RANK_NOMINAL, adapt

#: v3 (notes/decisions/v3/build_plan.md) builds on v2's public processing; its shapes are in scripts/v3_shapes.py
OBS_VERSIONS = ("v1", "v2", "v3")
GATED_BOSSES = frozenset({"bl_wheel", "bl_house", "bl_mark", "bl_fish"})
STONE = "m_stone"
#: jokers whose effect can expose a Stone's hidden base inside a previewed play (plan section 2; the static audit
#: notes/decisions/rust_port/shop09/stone_audit.md confirmed this set, B1/B2)
STONE_SUPPRESS = frozenset({"j_vampire", "j_midas_mask"})
#: jokers that score from a full-deck tally of enhancements (jackdaw-core cards.rs:324-332, joker/api.rs:205-218)
TALLY_SUPPRESS = frozenset({"j_steel_joker", "j_stone", "j_drivers_license"})
#: the table generator's seed at every v2 reset (S9): a constant, not derived from the deal, time or worker
S9_SEED = 909_309

HIST = slice(159, 211)
PROXIMITY = slice(227, 229)
OUTS = slice(230, 232)
TALLIES = slice(28, 45)
SUITS_ENC = {"Hearts": 0, "Diamonds": 1, "Clubs": 2, "Spades": 3}      # jackdaw-env observation.rs suit_index
STONE_ROW_COLS = (0, 1, 2, 8)          # rank id, suit, rank chips, face flag (observation.rs encode_playing_cards)
TIMES_PLAYED_COL = 11
SCORING_COL = 13
FACE_DOWN_COL = 7


class FaceDownOutsideGate(RuntimeError):
    """A face-down hand card while gate F is off: outside the supported recipe or a missed case (plan section 2)."""


def check_version(v: str) -> str:
    if v not in OBS_VERSIONS:
        raise ValueError(f"obs_version must be one of {OBS_VERSIONS}, got {v!r}")
    return v


def is_public(v: str) -> bool:
    """The public view (gates, scatters, S9) is on: v2 and v3 (v3 builds on v2's public processing)."""
    return v in ("v2", "v3")


# ------------------------------------------------------------------------------------------------- card fields
def _key(c) -> str:
    return getattr(c, "key", None) or getattr(c, "center_key", None) or (c.get("center") if isinstance(c, dict) else "")


def is_stone(c) -> bool:
    return _key(c) == STONE


def is_face_down(c) -> bool:
    if hasattr(c, "face_down"):
        return bool(c.face_down)
    if isinstance(c, dict):
        return c.get("facing") == "back"
    return getattr(c, "facing", "front") == "back"


def _edition_name(e) -> str:
    if e is None:
        return ""
    if isinstance(e, str):
        return e
    if isinstance(e, dict):
        for k in ("type", "kind", "key", "name"):
            if e.get(k):
                return str(e[k])
        return "|".join(f"{k}={e[k]}" for k in sorted(e) if isinstance(e[k], (bool, int, float, str)))
    return str(e)


def _rank_suit(c) -> tuple[int, str]:
    """(rank id, suit) of a CardView, an adapted card or a snapshot dict."""
    if isinstance(c, dict):
        return int(c["base"]["id"]), str(c["base"]["suit"])
    if hasattr(c, "rank") and not hasattr(c, "center_key"):
        return RANK_ID[c.rank], str(c.suit)
    return int(c.base.id), str(getattr(c.base.suit, "value", c.base.suit))


def _ability(c) -> dict:
    a = c.get("ability") if isinstance(c, dict) else getattr(c, "ability", None)
    return dict(a or {})


def public_key(c) -> tuple:
    """The shared public card key (plan section 2), a totally ordered tuple. Rank and suit are absent for a Stone."""
    a = _ability(c)
    stone = is_stone(c)
    rank, suit = (-1, "") if stone else _rank_suit(c)
    seal = (c.get("seal") if isinstance(c, dict) else getattr(c, "seal", None)) or ""
    debuff = bool(c.get("debuff") if isinstance(c, dict) else getattr(c, "debuff", False))
    edition = c.get("edition") if isinstance(c, dict) else getattr(c, "edition", None)
    return (rank, suit, _key(c), _edition_name(edition), str(seal), debuff,
            float(a.get("bonus", 0) or 0) + float(a.get("perma_bonus", 0) or 0))


def _nominal(c) -> float:
    """The public nominal of a non-Stone card (rank chips)."""
    if isinstance(c, dict):
        return float(c["base"]["nominal"])
    if hasattr(c, "rank") and not hasattr(c, "center_key"):
        return float(RANK_NOMINAL[c.rank])
    return float(c.base.nominal)


# ------------------------------------------------------------------------------------------------- gates
def gate_f(game) -> bool:
    b = game.blind
    return b is not None and str(b.key) in GATED_BOSSES


def gate_j(game) -> bool:
    return any(is_face_down(j) for j in game.jokers)


def check_fail_closed(game, hand, f_on: bool) -> None:
    if f_on:
        return
    down = [i for i, c in enumerate(hand) if is_face_down(c)]
    if down:
        b = game.blind
        raise FaceDownOutsideGate(f"face-down hand cards at {down} with gate F off (blind {b.key if b else None!r}, "
                                  f"disabled {b.disabled if b else None}, phase {getattr(game, 'phase', '?')})")


def _play_area(game) -> list:
    """The play area's cards (jackdaw Game._view; native reads areas.play()). No fallback: a failed read raises."""
    return list(game._view("play") or [])  # noqa: SLF001


def owns_stone(game, hand) -> bool:
    """Any playing card the player owns is a Stone: deck, hand, discard pile, play area (public: the deck view)."""
    return any(is_stone(c) for area in (game.deck, hand, game.discard_pile, _play_area(game)) for c in area)


def joker_keys(game) -> set[str]:
    return {str(j.key) for j in game.jokers}


def scores_allowed(game, hand, f_on: bool, j_on: bool) -> bool:
    if j_on:
        return False
    jk = joker_keys(game)
    if jk & STONE_SUPPRESS and owns_stone(game, hand):
        return False
    if f_on and jk & TALLY_SUPPRESS and any(is_face_down(c) for c in hand):
        return False
    return True


# ------------------------------------------------------------------------------------------------- hand helpers (v2)
def _split(hand: list) -> tuple[list[int], list[int]]:
    ns = [i for i, c in enumerate(hand) if not is_stone(c)]
    st = [i for i, c in enumerate(hand) if is_stone(c)]
    return ns, st


def structural_combos_v2(hand: list) -> list[tuple[int, ...]]:
    """The frozen Stone candidate policy (plan section 2): v1's structural combos over the non-Stone cards (equal to v1
    when the hand holds no Stone), each kept unfilled and also filled with Stones in visible order up to five cards;
    one all-Stone candidate (up to five, visible order) when Stones exist; sorted, deduplicated, in hand indices."""
    from hand_combos import structural_combos
    ns, st = _split(hand)
    if not st:
        return structural_combos(hand)
    base = [tuple(ns[i] for i in combo) for combo in structural_combos([hand[i] for i in ns])] if ns else []
    out: set[tuple[int, ...]] = set()
    for combo in base:
        out.add(tuple(sorted(combo)))
        room = 5 - len(combo)
        if room > 0:
            out.add(tuple(sorted(combo + tuple(st[:room]))))
    out.add(tuple(st[:5]))
    return sorted(out)


def draw_gaps_v2(hand: list) -> tuple[int, int]:
    """v1's draw_gaps over the non-Stone cards."""
    from hand_combos import draw_gaps
    return draw_gaps([c for c in hand if not is_stone(c)])


def keep_priority(hand: list) -> list[int]:
    """Indices from most to least worth keeping: non-Stones by public nominal (descending, visible order on ties), then
    Stones in visible order. Without Stones this is v1's `top` order."""
    return sorted(range(len(hand)), key=lambda i: (is_stone(hand[i]), 0.0 if is_stone(hand[i]) else -_nominal(hand[i]), i))


def keep_sets_v2(hand: list, best: tuple[int, ...]) -> list[tuple[int, ...]]:
    """v1's keep_sets with the Stone rules (plan section 2): grouping maps and draws exclude Stones; Stones rank below
    every non-Stone in the keep priority; when a keep candidate would discard more than five cards, the highest-priority
    remaining cards join the KEEP set until the discard has five. Equal to v1 when the hand holds no Stone."""
    from hand_combos import MAX_DISCARD, keep_sets
    if not any(is_stone(c) for c in hand):
        return keep_sets(hand, best)
    n = len(hand)
    by_rank: dict[int, list[int]] = defaultdict(list)
    by_suit: dict[Any, list[int]] = defaultdict(list)
    for i, c in enumerate(hand):
        if is_stone(c):
            continue
        r, s = _rank_suit(c)
        by_rank[r].append(i)
        by_suit[s].append(i)
    nominal = lambda i: _nominal(hand[i])  # noqa: E731
    cands: set[tuple[int, ...]] = set()
    if len(best) >= 2:
        cands.add(tuple(sorted(best)))
    paired = [i for idx in by_rank.values() if len(idx) >= 2 for i in idx]
    if paired:
        cands.add(tuple(sorted(paired)))
    ranks = {r: sorted(idx, key=lambda i: -nominal(i))[0] for r, idx in by_rank.items()}
    if 14 in ranks:
        ranks[1] = ranks[14]
    for low in range(1, 11):
        have = [ranks[r] for r in range(low, low + 5) if r in ranks]
        if len(have) >= 4:
            cands.add(tuple(sorted(set(have))))
    for idx in by_suit.values():
        if len(idx) >= 4:
            cands.add(tuple(sorted(sorted(idx, key=lambda i: -nominal(i))[:5])))
    top = keep_priority(hand)
    cands.add(tuple(sorted(top[: max(3, n - MAX_DISCARD)])))
    out = []
    for k in cands:
        if n - len(k) < 1:
            continue
        if n - len(k) > MAX_DISCARD:
            extra = [i for i in top if i not in k][: n - len(k) - MAX_DISCARD]
            k = tuple(sorted(set(k) | set(extra)))
        out.append(k)
    return sorted(set(out))


# ------------------------------------------------------------------------------------------------- base-obs scatter
def _draws_public(hand: list):
    """jackdaw-env analysis.rs `analyze_draws` over the face-up hand with Stones read as cards without a base."""
    seen: list[str] = []
    counts: dict[str, int] = {}
    ranks = 0
    any_up = False
    for c in hand:
        if is_face_down(c):
            continue
        any_up = True
        if is_stone(c):
            continue
        r, s = _rank_suit(c)
        if counts.get(s, 0) == 0:
            seen.append(s)
        counts[s] = counts.get(s, 0) + 1
        ranks |= 1 << r
    if not any_up:
        return 0.0, 0.0, None, 0, 0
    best_suit, best_count = None, 0
    for s in seen:
        if best_suit is None or counts[s] > best_count:
            best_suit, best_count = s, counts[s]
    flush_prox = min(best_count / 5.0, 1.0)
    if ranks & (1 << 14):
        ranks |= 1 << 1
    best_run, best_start, rest = 0, 0, ranks
    while rest:
        start = (rest & -rest).bit_length() - 1
        length = 0
        while rest & (1 << (start + length)):
            length += 1
        if length > best_run:
            best_run, best_start = length, start
        rest &= ~(((1 << length) - 1) << start)
    straight_prox = min(best_run / 5.0, 1.0)
    gaps = 0
    if best_run >= 3:
        run_end = best_start + best_run - 1
        for r in list(range(best_start - 1, max(best_start - 3, 0), -1)) + list(range(run_end + 1, min(run_end + 3, 15))):
            if 2 <= r <= 14 and not ranks & (1 << r):
                gaps |= 1 << r
    return flush_prox, straight_prox, best_suit, best_count, gaps


def scatter_global(g: np.ndarray, game, hand: list, f_on: bool) -> None:
    """In place on a float32 copy of obs["global"]: gate F zeroing, and the Stone recomputation outside it."""
    if f_on:
        g[HIST] = 0.0
        g[PROXIMITY] = 0.0
        g[OUTS] = 0.0
        return
    discard = list(game.discard_pile)
    if any(is_stone(c) for c in discard):
        g[HIST] = 0.0
        for c in discard:
            if not is_stone(c):
                r, s = _rank_suit(c)
                g[HIST.start + SUITS_ENC[s] * 13 + (r - 2)] = 1.0
    deck = list(game.deck)
    if any(is_stone(c) for c in deck) or any(is_stone(c) and not is_face_down(c) for c in hand):
        fp, sp, suit, count, gaps = _draws_public(hand)
        g[PROXIMITY.start], g[PROXIMITY.start + 1] = fp, sp
        g[OUTS] = 0.0
        if deck:
            n = float(len(deck))
            if suit is not None and count < 5:
                g[OUTS.start] = sum(1 for c in deck if not is_stone(c) and _rank_suit(c)[1] == suit) / n
            if gaps:
                g[OUTS.start + 1] = sum(1 for c in deck if not is_stone(c) and gaps & (1 << _rank_suit(c)[0])) / n


def scrub_card_rows(rows: np.ndarray, cards: list) -> np.ndarray:
    """A copy of a hand_card / pack_card block with L5 and L6 applied (rows follow `cards` in order, capped)."""
    out = np.array(rows, dtype=np.float32, copy=True)
    n = min(len(cards), out.shape[0])
    out[:, TIMES_PLAYED_COL] = 0.0
    up = [i for i in range(n) if not is_face_down(cards[i])]
    for i in up:
        if is_stone(cards[i]):
            out[i, list(STONE_ROW_COLS)] = 0.0
    all_up = [i for i in range(len(cards)) if not is_face_down(cards[i])]
    if all_up and all(is_stone(cards[i]) for i in all_up):     # all-Stone area: High Card marks the first visible Stone
        out[:n, SCORING_COL] = 0.0
        if all_up[0] < n:
            out[all_up[0], SCORING_COL] = 1.0
    return out


def hand_refs_v31(table: list, phase: str) -> tuple[np.ndarray, bool]:
    """v3.1 `hand_refs` (`hand_cap=16`, `v3_shapes.HAND_REFS_V3`) and whether a selected card was past the 16 hand rows.
    Row i is `[kind, c1..c5]` for table entry i: kind 1 PlayHand, 2 Discard, 0 anything else; c the one-based hand
    positions of its cards in ascending order, 0 = absent; all zero outside hand play. A card past `HAND_ROWS_V31` (no
    visible row) is written as `HAND_REF_SENTINEL` (17), so the card count and order stay right, and the flag is set
    (`hand/ref_overflow`). A play/discard entry at
    index 436 or later raises (the table rule keeps them first). Native twin: table.rs `hand_refs_v31`."""
    from v3_shapes import HAND_REF_SENTINEL, HAND_REFS_V3, HAND_ROWS_V31
    refs = np.zeros(HAND_REFS_V3, dtype=np.float32)
    overflow = False
    if phase != "selecting_hand":
        return refs, overflow
    for i, fa in enumerate(table):
        t = int(fa.action_type)
        if t > 1:
            continue
        if i >= HAND_REFS_V3[0]:
            raise RuntimeError(f"hand_refs: play/discard entry at index {i} (rows {HAND_REFS_V3[0]})")
        cards = sorted(fa.card_target or ())
        overflow |= any(k >= HAND_ROWS_V31 for k in cards)
        refs[i, 0] = t + 1
        refs[i, 1:1 + len(cards)] = [k + 1 if k < HAND_ROWS_V31 else HAND_REF_SENTINEL for k in cards]
    return refs, overflow


def scrub_shop_card(v: np.ndarray, card) -> np.ndarray:
    """rust_shop_view.encode_playing_card's 15 numbers with L5 and L6 applied."""
    v = np.array(v, dtype=np.float32, copy=True)
    v[TIMES_PLAYED_COL] = 0.0
    if is_stone(card) and not is_face_down(card):
        v[list(STONE_ROW_COLS)] = 0.0
    return v


def deck_tallies(f: np.ndarray, deck: list, f_on: bool) -> None:
    """hand_summary [28:46]: tallies over the draw pile with Stones excluded from the numerators (zero under F); the
    pile size always."""
    if not f_on:
        for c in deck:
            if is_stone(c):
                continue
            r, s = _rank_suit(c)
            if 0 <= r - 2 < 13:
                f[28 + r - 2] += 0.25
            if s in ("Spades", "Hearts", "Clubs", "Diamonds"):
                f[41 + ("Spades", "Hearts", "Clubs", "Diamonds").index(s)] += 1 / 13
    f[45] = len(deck) / 52


# ------------------------------------------------------------------------------------------------- the discard menu (v2)
def state_seed_v2(hand: list, deck_len: int, need: int, gs: dict[str, Any]) -> int:
    key = repr(([public_key(c) for c in hand], deck_len, need, int(gs.get("hands_left", 0)), int(gs.get("discards_left", 0))))
    return zlib.crc32(key.encode())


def public_pool(deck: list) -> list:
    """The draw pile sorted by the public key (stable: identical-looking cards keep pile order, which the
    interchangeability rule makes irrelevant). sort_ids stay only as private handles for the trial boards."""
    return sorted(deck, key=public_key)


def compute_discard_menu_v2(live, phase: str, bounds, table: list, size: int, draws: int, *, memo=None):
    from discard_menu import DISCARD_TYPE, _memo_value, best_low_v2
    from hand_features import PLAYING_PHASE, _game, live_hand
    p, ratio = np.zeros(size, dtype=np.float32), np.zeros(size, dtype=np.float32)
    if phase != PLAYING_PHASE or bounds is None or not bounds[1] or _memo_value(memo) <= 0:
        return p, ratio
    views = live_hand(live)
    if any(is_face_down(c) for c in views):
        return p, ratio
    hand = [adapt(c) for c in views]
    need, combos = bounds
    best, best_s = max(((c, lo) for c, lo, _, _ in combos), key=lambda x: x[1])
    if best_s >= need:
        return p, ratio
    game = _game(live)
    gs = {"hands_left": max(0, int(game.hands_left) - 1), "discards_left": int(game.discards_left)}
    deck = public_pool(list(game.deck))
    if not deck:
        return p, ratio
    slots = {tuple(fa.card_target): i for i, fa in enumerate(table[:size]) if int(fa.action_type) == DISCARD_TYPE}
    rng = np.random.default_rng(state_seed_v2(views, len(deck), need, gs))
    n = len(hand)
    for keep in keep_sets_v2(hand, best):
        disc = tuple(i for i in range(n) if i not in keep)
        i = slots.get(disc)
        if i is None or not disc:
            continue
        kept = [hand[j] for j in keep]
        hits, total = 0, 0.0
        for _ in range(draws):
            idx = rng.choice(len(deck), size=min(len(disc), len(deck)), replace=False)
            s = best_low_v2(live, kept + [deck[j] for j in idx])
            hits += int(s >= need)
            total += min(3.0, s / need)
        p[i], ratio[i] = hits / draws, total / draws
    return p, ratio


# ------------------------------------------------------------------------------------------------- obs v3 (S2)
# Build plan 2.1 (the `v3` key) and 2.3 (the public-information fixes); the native twin is public.rs's v3 section.
# Everything here runs only under obs v3 and reads one snapshot dict `d` (`Game.to_dict()`, the step's
# `rust_shop_state.snapshot_of(cache).d`).

#: the 28 boss keys in jackdaw's blind order (jackdaw_data::BLINDS minus bl_small, bl_big; public.rs BOSS_KEYS)
BOSS_KEYS = ("bl_hook", "bl_ox", "bl_house", "bl_wall", "bl_wheel", "bl_arm", "bl_club", "bl_fish", "bl_psychic",
             "bl_goad", "bl_water", "bl_window", "bl_manacle", "bl_eye", "bl_mouth", "bl_plant", "bl_serpent",
             "bl_pillar", "bl_needle", "bl_head", "bl_tooth", "bl_flint", "bl_mark", "bl_final_acorn", "bl_final_leaf",
             "bl_final_vessel", "bl_final_heart", "bl_final_bell")
#: the 24 tag keys, sorted (jackdaw-env observation.rs TAG_KEYS)
TAG_KEYS = ("tag_boss", "tag_buffoon", "tag_charm", "tag_coupon", "tag_d_six", "tag_double", "tag_economy",
            "tag_ethereal", "tag_foil", "tag_garbage", "tag_handy", "tag_holo", "tag_investment", "tag_juggle",
            "tag_meteor", "tag_negative", "tag_orbital", "tag_polychrome", "tag_rare", "tag_skip", "tag_standard",
            "tag_top_up", "tag_uncommon", "tag_voucher")
V3_ENHANCEMENTS = ("m_bonus", "m_mult", "m_wild", "m_glass", "m_steel", "m_stone", "m_gold", "m_lucky")
V3_EDITIONS = ("foil", "holo", "polychrome")
V3_SEALS = ("Gold", "Red", "Blue", "Purple")
#: the `v3` key's slices (build plan 2.1)
V3_SLICES = {"boss": slice(0, 28), "active_boss": slice(28, 56), "tag_small": slice(56, 80), "tag_big": slice(80, 104),
             "enhancement": slice(104, 112), "edition": slice(112, 115), "seal": slice(115, 119), "pool": slice(119, 120),
             "fool": slice(120, 121), "obelisk": slice(121, 133), "obelisk_lead": slice(133, 134),
             "mail": slice(134, 147), "castle": slice(147, 151), "ancient": slice(151, 155), "idol_rank": slice(155, 168),
             "idol_suit": slice(168, 172), "todo": slice(172, 184), "hand_len": slice(184, 185)}
OPEN, POOL, CONCEALED = "open", "pool", "concealed"
_HAND_TYPES = ("High Card", "Pair", "Two Pair", "Three of a Kind", "Straight", "Flush", "Full House", "Four of a Kind",
               "Straight Flush", "Five of a Kind", "Flush House", "Flush Five")      # hand_features.HAND_TYPES


def hidden_mode(d: dict) -> str:
    """How hidden hand cards shape the deck-derived features under v3 (public.rs `HiddenMode`).

    The real game's unseen pool (its "remaining" deck view) is the draw pile, the face-down hand cards and the cards
    discarded face down this round under a live gated boss (Lua `ability.wheel_flipped`; notes/decisions/rust_port/
    round29/facts/engine_facts.md A1-A3). jackdaw keeps no such flag, so: CONCEALED (v2's gate-F zeroing) when a live,
    not disabled, gated boss has seen a discard this round and the discard pile is not empty; else POOL (draw pile plus
    face-down hand cards) when a hand card is face down; else OPEN (the draw pile, v2's F-off path)."""
    b = d.get("blind")
    live_gate = bool(b) and not b.get("disabled") and str(b.get("key")) in GATED_BOSSES
    if live_gate and float(d["current_round"]["discards_used"]) > 0 and d["areas"]["discard"]:
        return CONCEALED
    return POOL if any(is_face_down(c) for c in d["areas"]["hand"]) else OPEN


def unseen_pool(d: dict, mode: str) -> list:
    """The draw pile, then (POOL) the face-down hand cards in hand order, as snapshot dicts; empty when CONCEALED."""
    if mode == CONCEALED:
        return []
    deck = list(d["areas"]["deck"])
    if mode == OPEN:
        return deck
    return deck + [c for c in d["areas"]["hand"] if is_face_down(c)]


def scatter_global_v3(g: np.ndarray, game, hand: list, d: dict, mode: str) -> None:
    """OPEN: v2's F-off path; CONCEALED: v2's F-on zeroing; POOL: HIST and proximity zero, outs over the unseen pool
    (Stones out of the numerators)."""
    if mode != POOL:
        scatter_global(g, game, hand, mode == CONCEALED)
        return
    g[HIST] = 0.0
    g[PROXIMITY] = 0.0
    g[OUTS] = 0.0
    _, _, suit, count, gaps = _draws_public(hand)
    pool = unseen_pool(d, mode)
    if not pool:
        return
    n = float(len(pool))
    if suit is not None and count < 5:
        g[OUTS.start] = sum(1 for c in pool if not is_stone(c) and _rank_suit(c)[1] == suit) / n
    if gaps:
        g[OUTS.start + 1] = sum(1 for c in pool if not is_stone(c) and gaps & (1 << _rank_suit(c)[0])) / n


def tallies_v3(f: np.ndarray, game, d: dict, mode: str) -> None:
    """hand_summary[28:46] rewritten: OPEN v2's tallies over the draw pile; POOL the same over the unseen pool ([45] its
    size / 52); CONCEALED v2's gate-F tallies."""
    f[28:46] = 0.0
    if mode == POOL:
        deck_tallies(f, unseen_pool(d, mode), False)
    else:
        deck_tallies(f, list(game.deck), mode == CONCEALED)


def _offered(state) -> bool:
    return state in ("Select", "Upcoming")


def v3_key(d: dict, mode: str) -> np.ndarray:
    """The `v3` key (build plan 2.1) from one snapshot dict; every value public, zero when not applicable."""
    from jackdaw.env.observation import NUM_CENTER_KEYS, center_key_id
    v = np.zeros(V3_SLICES["hand_len"].stop, dtype=np.float32)
    rr = d["round_resets"]
    boss = (rr.get("blind_choices") or {}).get("Boss")
    if boss in BOSS_KEYS:
        v[BOSS_KEYS.index(boss)] = 1.0
    b = d.get("blind")
    if d["phase"] in ("selecting_hand", "round_eval") and b and b.get("key") in BOSS_KEYS:
        v[28 + BOSS_KEYS.index(b["key"])] = 1.0
    tags = rr.get("blind_tags")
    if tags:
        for slot, off in (("Small", 56), ("Big", 80)):
            t = tags.get(slot)
            if _offered(rr["blind_states"][slot]) and t in TAG_KEYS:
                v[off + TAG_KEYS.index(t)] = 1.0
    if mode != CONCEALED:
        pool = unseen_pool(d, mode)
        enh, edi, seal = [0] * 8, [0] * 3, [0] * 4
        for c in pool:
            if c.get("center") in V3_ENHANCEMENTS:
                enh[V3_ENHANCEMENTS.index(c["center"])] += 1
            e = c.get("edition")
            if e and e.get("type") in V3_EDITIONS:
                edi[V3_EDITIONS.index(e["type"])] += 1
            if c.get("seal") in V3_SEALS:
                seal[V3_SEALS.index(c["seal"])] += 1
        for off, counts in ((104, enh), (112, edi), (115, seal)):
            for i, n in enumerate(counts):
                v[off + i] = n / 52
        v[119] = len(pool) / 52
    ltp = d["game"].get("last_tarot_planet")
    if ltp:
        v[120] = center_key_id(ltp) / NUM_CENTER_KEYS
    played = [float(d["hands"][h]["played"]) for h in _HAND_TYPES]
    ranked = sorted(played, reverse=True)
    if ranked[0] > 0:
        for i, p in enumerate(played):
            if p == ranked[0]:
                v[121 + i] = 1.0
        v[133] = (ranked[0] - ranked[1]) / 10
    cr = d["current_round"]
    held = {c["center"] for c in d["areas"]["jokers"]}
    if "j_mail" in held:
        v[134 + int(cr["mail_card"]["id"]) - 2] = 1.0
    if "j_castle" in held:
        v[147 + SUITS_ENC[cr["castle_card"]["suit"]]] = 1.0
    if "j_ancient" in held and cr["ancient_card"]["suit"] is not None:
        v[151 + SUITS_ENC[cr["ancient_card"]["suit"]]] = 1.0
    if "j_idol" in held:
        v[155 + int(cr["idol_card"]["id"]) - 2] = 1.0
        v[168 + SUITS_ENC[cr["idol_card"]["suit"]]] = 1.0
    for c in d["areas"]["jokers"]:
        h = (c.get("ability") or {}).get("to_do_poker_hand") if c["center"] == "j_todo_list" else None
        if h in _HAND_TYPES:
            v[172 + _HAND_TYPES.index(h)] = 1.0
    v[184] = min(len(d["areas"]["hand"]), 16) / 16
    return v


__all__ = ["FaceDownOutsideGate", "GATED_BOSSES", "OBS_VERSIONS", "S9_SEED", "STONE_SUPPRESS", "TALLY_SUPPRESS",
           "check_fail_closed", "check_version", "is_public", "compute_discard_menu_v2", "deck_tallies", "draw_gaps_v2", "gate_f",
           "gate_j", "keep_priority", "keep_sets_v2", "owns_stone", "public_key", "public_pool", "scatter_global",
           "scores_allowed", "scrub_card_rows", "scrub_shop_card", "state_seed_v2", "structural_combos_v2",
           "BOSS_KEYS", "TAG_KEYS", "V3_SLICES", "hidden_mode", "scatter_global_v3", "tallies_v3", "unseen_pool", "v3_key"]


#: the files whose code defines obs v2 on the evaluation route (plan section 5: the v2 digest enters the panel cache
#: identity; a change to any of them after the freeze gives a new digest, so cached games are refused)
V2_SOURCES = ("public_view.py", "hand_features.py", "honest_view.py", "discard_menu.py", "hand_combos.py", "compat_env.py",
              "rust_shop_view.py", "obs_exposure.py", "evaluate.py", "balatro_wrappers.py", "rust_score.py", "rust_view.py")
#: the native route's crate sources (the training mirror, native/crates/balatro_native/src/*.rs, sorted): one digest binds both
#: routes, so a native-trained v2 model and its Python-route evaluation name the same v2 implementation
NATIVE_SRC = "native/crates/balatro_native/src"


def digest() -> str:
    """sha256 over the v2 source files (name and bytes: V2_SOURCES in order, then the native crate sources sorted) and
    the v2 constants."""
    import hashlib
    from pathlib import Path
    here = Path(__file__).resolve().parent
    h = hashlib.sha256()
    for name in V2_SOURCES:
        h.update(name.encode() + b"\0" + (here / name).read_bytes() + b"\0")
    rs = sorted((here.parent / NATIVE_SRC).glob("*.rs"))
    if not rs:
        raise FileNotFoundError(f"v2 digest: no native sources under {here.parent / NATIVE_SRC}")
    for p in rs:
        h.update(f"{NATIVE_SRC}/{p.name}".encode() + b"\0" + p.read_bytes() + b"\0")
    h.update(repr((sorted(GATED_BOSSES), sorted(STONE_SUPPRESS), sorted(TALLY_SUPPRESS), S9_SEED)).encode())
    return h.hexdigest()
