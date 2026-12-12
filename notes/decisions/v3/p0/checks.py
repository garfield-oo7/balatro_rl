"""P0 follow-up checks (advisor round 1): (1) the hand after an Arcana pack opened from the shop returns to the shop,
with the BuyAndUse (22) and UseConsumable (11) masks there; (2) a full shop with BuyCard rows; (3) the hand-play
threshold for 2 held suit Tarots at 0-2 jokers.

Usage: nice python notes/decisions/v3/p0/checks.py --nodup > notes/decisions/v3/p0/checks_out.txt (--nodup adds (4):
the largest pack without Showman, i.e. no duplicate centers)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from probe import JOKERS5, add, env, hand_to, jd_mask, measure, new_cards, snap, to_select_hand, to_shop  # noqa: E402


def put_shop(s, keys):
    shop = s["areas"]["shop_jokers"]
    cards = new_cards(s, keys)
    nxt = s["sim"]["next_sort_id"]
    for i, c in enumerate(cards):
        if i < len(shop):
            c["sort_id"] = shop[i]["sort_id"]
            shop[i] = c
        else:
            c["sort_id"] = nxt
            nxt += 1
            shop.append(c)
    s["sim"]["next_sort_id"] = nxt
    return s


def shop_after_pack(e, finish):
    to_shop(e)
    s = snap(e)
    s["game"]["dollars"] = 500
    s = add(s, ["p_arcana_mega_1", "c_world"])
    print("boosters:", [c["center"] for c in s["areas"]["shop_booster"]])
    s = put_shop(s, ["c_star", "c_jupiter"])
    e.inject_snapshot(json.dumps(s))
    tt = e.table_tuples()
    nb = len(s["areas"]["shop_booster"])
    a = [k for k, t in enumerate(tt) if t[0] == 13 and t[1] == nb - 1][0]
    e.step(a)
    s = snap(e)
    print("after OpenBooster:", e.native.phase, s["pack"]["kind"] if s.get("pack") else None, "hand", len(s["areas"]["hand"]))
    for _ in range(3):
        if e.native.phase != "pack_opening":
            break
        tt = e.table_tuples()
        a = finish(tt)
        e.step(a)
    s = snap(e)
    types, em = jd_mask(s)
    print(json.dumps(dict(check="shop after pack", finish=finish.__name__, phase=e.native.phase,
                          hand=len(s["areas"]["hand"]), shop=[c["center"] for c in s["areas"]["shop_jokers"]],
                          held=[c["center"] for c in s["areas"]["consumables"]], buyuse22=em.get(22), use11=em.get(11),
                          table=len(e.table_tuples()))))


def skip(tt):
    return [k for k, t in enumerate(tt) if t[0] == 7][0]


def pick_planetless(tt):
    """Pick the first pack card that is not a targeting pick (or a targeting pick on its first combo)."""
    return [k for k, t in enumerate(tt) if t[0] == 14][0]


def full_shop(e):
    to_shop(e)
    s = snap(e)
    s["game"]["dollars"] = 500
    s["game"]["joker_slots"] = 7
    s["game"]["consumable_slots"] = 3
    s["sets"]["used_vouchers"] = sorted({"v_overstock_norm", "v_overstock_plus", "v_crystal_ball", "v_antimatter"})
    s = put_shop(s, ["j_joker", "j_jolly", "c_jupiter", "c_hermit"])
    s = add(s, JOKERS5 + ["j_joker"])
    s = add(s, ["c_jupiter", "c_hermit"])
    e.inject_snapshot(json.dumps(s))
    measure(e, "full shop: 4 cards (2 jokers, Jupiter, Hermit), 6/7 jokers, 2/3 held (Jupiter, Hermit), $500", s)


def q2_threshold(e):
    for j in range(0, 6):
        to_select_hand(e)
        s = hand_to(snap(e), 8)
        if j:
            s = add(s, JOKERS5[:j])
        s = add(s, ["c_world", "c_world"])
        e.inject_snapshot(json.dumps(s))
        measure(e, f"hand 8, {j} jokers, 2 held World", s)


if __name__ == "__main__":
    e = env(4096)
    shop_after_pack(e, skip)
    shop_after_pack(e, pick_planetless)
    full_shop(e)
    q2_threshold(e)


def no_dup_pack(e):
    """Without Showman no center appears twice among live cards (`pools.rs:228-234`, `mark_used` `pools.rs:336`):
    the largest pack then holds the 4 suit Tarots + one 2-target Tarot, and held cards are other 2-target Tarots."""
    from probe import set_pack, to_pack
    to_pack(e)
    base = snap(e)
    held_sets = ([], ["c_magician", "c_empress"], ["c_magician", "c_empress", "c_heirophant"])
    for held in held_sets:
        s = set_pack(json.loads(json.dumps(base)), ["c_star", "c_moon", "c_sun", "c_world", "c_strength"])
        s = add(hand_to(s, 8), JOKERS5)
        if held:
            s = add(s, held)
        e.inject_snapshot(json.dumps(s))
        measure(e, f"no-dup Mega Arcana Star,Moon,Sun,World,Strength, hand 8, 5 jokers, held {held}", s)


if __name__ == "__main__" and "--nodup" in sys.argv:
    no_dup_pack(env(4096))
