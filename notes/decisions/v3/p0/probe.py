"""P0 table-size probe (v3 build plan 4.0): constructed worst cases for the action table and shop rows.

Usage: nice python notes/decisions/v3/p0/probe.py > notes/decisions/v3/p0/probe_out.txt
Env: make_native_env(honest_menu, discard_menu, shop_actions, obs_version v2). Full (unsubsampled) table lengths come
from an env built with actions=4096; every case is re-run on actions=640 to show the subsample. Types 21/22 are read
from jackdaw's own mask (`_core.Game.action_mask`, the vanilla mask the table is built from) on the same snapshot.
Read-only on the code; edits only snapshots (JSON or jackdaw debug setters on a scratch game)."""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
from jackdaw import _core  # noqa: E402
from native_env import make_native_env  # noqa: E402

SEED = 789001
ROWS_CAP = 192


def env(a: int):
    return make_native_env("P0", honest_menu=True, discard_menu=True, actions=a, shop_actions=True, obs_version="v2")


def snap(e) -> dict:
    return json.loads(e.native.snapshot())


def scratch(s: dict, fn) -> dict:
    g = _core.Game.from_snapshot(json.dumps(s))
    fn(g)
    return json.loads(g.snapshot())


def jd_mask(s: dict) -> tuple[list, dict]:
    data, n_hand, ents, *_ = _core.Game.from_snapshot(json.dumps(s)).action_mask()
    data = bytes(data)
    types = [bool(b) for b in data[:23]]
    em = {t: [bool(b) for b in data[o:o + n]] for t, o, n in ents}
    return types, em


def measure(e, label: str, s: dict | None = None) -> dict:
    s = s or snap(e)
    tt = e.table_tuples()
    types, em = jd_mask(s)
    r21 = int(types[21])
    r22 = sum(em.get(22, []))
    c = Counter(t[0] for t in tt)
    row = dict(label=label, phase=e.native.phase, hand=len(s["areas"]["hand"]), cons=len(s["areas"]["consumables"]),
               jokers=len(s["areas"]["jokers"]), table=len(tt), plus_21_22=len(tt) + r21 + r22, rr21=r21, bu22=r22,
               by_type=dict(sorted(c.items())))
    print(json.dumps(row))
    return row


def to_select_hand(e, seed=SEED):
    e.reset(seed=seed)
    a = [k for k, t in enumerate(e.table_tuples()) if t[0] == 2][0]
    e.step(a)
    assert e.native.phase == "selecting_hand", e.native.phase


def to_pack(e, tag="tag_charm", seed=SEED):
    """Small blind's tag set to `tag`; SkipBlind opens its free pack (Charm: Mega Arcana 5 choose 2)."""
    e.reset(seed=seed)
    s = snap(e)
    s["round_resets"]["blind_tags"]["Small"] = tag
    e.inject_snapshot(json.dumps(s))
    a = [k for k, t in enumerate(e.table_tuples()) if t[0] == 3][0]
    e.step(a)
    assert e.native.phase == "pack_opening", e.native.phase


def to_shop(e, seed=SEED):
    to_select_hand(e, seed)
    s = snap(e)
    s["game"]["chips"] = s["blind"]["chips"]
    e.inject_snapshot(json.dumps(s))
    a = [k for k, t in enumerate(e.table_tuples()) if t[0] == 0][0]
    e.step(a)
    assert e.native.phase == "round_eval", e.native.phase
    a = [k for k, t in enumerate(e.table_tuples()) if t[0] == 4][0]
    e.step(a)
    assert e.native.phase == "shop", e.native.phase


def new_cards(s: dict, keys: list[str], **kw) -> list[dict]:
    """Card JSON for `keys` (made by debug_add on a scratch game; taken from its consumables or jokers)."""
    out = []
    for k in keys:
        s2 = scratch(s, lambda g: g.debug_add(k, **kw))
        area = "jokers" if k.startswith("j_") else "consumables"
        out.append(s2["areas"][area][-1])
    return out


def set_pack(s: dict, keys: list[str]) -> dict:
    pc = s["areas"]["pack_cards"]
    cards = new_cards(s, keys)
    for i, c in enumerate(cards):
        c["sort_id"] = pc[i]["sort_id"]
        pc[i] = c
    del pc[len(keys):]
    return s


def add(s: dict, keys: list[str], **kw) -> dict:
    def fn(g):
        for k in keys:
            g.debug_add(k, **kw)
    return scratch(s, fn)


def hand_to(s: dict, n: int) -> dict:
    s["game"]["hand_size"] = n
    hand, deck = s["areas"]["hand"], s["areas"]["deck"]
    while len(hand) < n:
        c = deck.pop()
        hand.append(c)
        if s.get("pack") and isinstance(s["pack"].get("dealt"), list):
            s["pack"]["dealt"].append(c["sort_id"])
    return s


def case(e, label, s):
    e.inject_snapshot(json.dumps(s))
    return measure(e, label, s)


JOKERS5 = ["j_joker", "j_greedy_joker", "j_lusty_joker", "j_wrathful_joker", "j_gluttenous_joker"]
W = "c_world"


def pack_cases(e, rows):
    print("## Q1 pack_opening")
    to_pack(e)
    base = snap(e)
    rows.append(measure(e, "natural Mega Arcana seed 789001 (World,Chariot,Strength,Devil,Wheel)", base))
    for pack in (["c_world"] * 5, ["c_star", "c_moon", "c_sun", "c_world", "c_death"],
                 ["c_strength", "c_hanged_man", "c_magician", "c_empress", "c_heirophant"]):
        s = set_pack(json.loads(json.dumps(base)), pack)
        rows.append(case(e, f"Mega Arcana {pack} hand 8", s))
    for held in range(0, 6):
        for hs in (8, 9, 10, 12):
            s = set_pack(json.loads(json.dumps(base)), [W] * 5)
            s = hand_to(s, hs)
            s = add(s, JOKERS5)
            if held:
                s = add(s, [W] * held)
            rows.append(case(e, f"Mega Arcana 5xWorld, hand {hs}, 5 jokers, {held} held World", s))
    # Spectral pack (Ethereal tag: Spectral normal), worst spectral contents in a 5-card pack
    to_pack(e, "tag_ethereal")
    sb = snap(e)
    rows.append(measure(e, "natural Spectral pack seed 789001", sb))
    s = set_pack(json.loads(json.dumps(base)), ["c_aura", "c_talisman", "c_deja_vu", "c_trance", "c_cryptid"])
    s = add(s, JOKERS5)
    rows.append(case(e, "5-card pack of Aura,Talisman,DejaVu,Trance,Cryptid, hand 8, 5 jokers", s))


def hand_cases(e, rows):
    print("## Q2 selecting_hand")
    to_select_hand(e)
    base = snap(e)
    rows.append(measure(e, "natural hand play seed 789001 (no jokers)", base))
    for key in ("c_world", "c_strength", "c_death", "c_chariot"):
        for k in range(0, 6):
            for hs in (8, 10):
                s = hand_to(json.loads(json.dumps(base)), hs)
                s = add(s, JOKERS5)
                if k:
                    s = add(s, [key] * k)
                rows.append(case(e, f"hand {hs}, 5 jokers, {k} held {key}", s))


def shop_cases(e, rows):
    print("## Q1/Q3 shop")
    to_shop(e)
    base = snap(e)
    rows.append(measure(e, "natural shop seed 789001", base))
    s = json.loads(json.dumps(base))
    s["game"]["dollars"] = 500
    s["sets"]["used_vouchers"] = sorted(set(s["sets"]["used_vouchers"]) | {"v_overstock_norm", "v_overstock_plus",
                                                                              "v_crystal_ball"})
    s["game"]["consumable_slots"] = 3
    # shop cards (Overstock + Overstock Plus: 4 slots): 2 targeting Tarots, 2 non-targeting (planet, Hermit)
    shop = s["areas"]["shop_jokers"]
    cards = new_cards(s, ["c_star", "c_death", "c_jupiter", "c_hermit"])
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
    s = add(s, JOKERS5 + ["j_joker"] * 5, edition="negative")
    s = add(s, ["c_world", "c_jupiter", "c_hermit"])
    rows.append(case(e, "shop: 4 cards (Star,Death,Jupiter,Hermit), $500, 10 jokers, 3 held (World,Jupiter,Hermit)", s))
    types, em = jd_mask(s)
    print("Q3 BuyAndUse entity mask (shop_jokers order):", [c["center"] for c in s["areas"]["shop_jokers"]], em.get(22))
    print("Q3 UseConsumable entity mask (held):", [c["center"] for c in s["areas"]["consumables"]], em.get(11))
    print("Q3 hand in shop:", len(s["areas"]["hand"]))


def reroll_cases(e, rows):
    print("## Q4 RerollBoss at blind_select")
    e.reset(seed=SEED)
    base = snap(e)
    for label, vouchers, dollars, rerolled in (("no voucher, $100", [], 100, False),
                                               ("Director's Cut, $100", ["v_directors_cut"], 100, False),
                                               ("Director's Cut, $100, already rerolled", ["v_directors_cut"], 100, True),
                                               ("Director's Cut, $9", ["v_directors_cut"], 9, False),
                                               ("Retcon (+DC), $100, already rerolled", ["v_directors_cut", "v_retcon"], 100, True)):
        s = json.loads(json.dumps(base))
        s["sets"]["used_vouchers"] = sorted(vouchers)
        s["game"]["dollars"] = dollars
        s["round_resets"]["boss_rerolled"] = rerolled
        s = add(s, JOKERS5[:3] + ["c_jupiter", "c_world"])
        r = case(e, f"blind_select (Small): {label}; 3 jokers, Jupiter+World held", s)
        r["used_vouchers"] = s["sets"]["used_vouchers"]
        print("   used_vouchers", s["sets"]["used_vouchers"], "table", e.table_tuples())
        rows.append(r)


def main():
    rows = []
    big, small = env(4096), env(640)
    for fn in (pack_cases, hand_cases, shop_cases, reroll_cases):
        fn(big, rows)
    print("## 640 env check (the same constructed states; table len, over_cap counts)")
    to_select_hand(small)
    s = hand_to(snap(small), 8)
    s = add(add(s, JOKERS5), [W] * 2)
    small.inject_snapshot(json.dumps(s))
    tt = small.table_tuples()
    print(json.dumps(dict(label="A=640: hand 8, 5 jokers, 2 held World", table=len(tt),
                          first_non_play=next(i for i, t in enumerate(tt) if t[0] != 0),
                          n_play=sum(t[0] == 0 for t in tt), n_discard=sum(t[0] == 1 for t in tt))))
    to_pack(small)
    s = add(hand_to(set_pack(snap(small), [W] * 5), 8), JOKERS5)
    s = add(s, [W] * 2)
    small.inject_snapshot(json.dumps(s))
    print(json.dumps(dict(label="A=640: Mega Arcana 5xWorld, 2 held World", table=len(small.table_tuples()),
                          over_cap=small.native.over_cap_counts())))
    Path(__file__).with_name("probe_rows.json").write_text(json.dumps(rows, indent=1))


if __name__ == "__main__":
    main()
