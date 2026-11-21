"""Round 29 engine facts probe (read-only; no full games, no panels).

Usage (Linux, nice 19, one core):
    nice -n 19 ~/.cache/jdvenvs/py-rust023/bin/python \
        notes/decisions/rust_port/round29/facts/engine_probe.py > notes/decisions/rust_port/round29/facts/engine_probe.out

Parts:
  1. Boss list per deal (Antes 1-8) two ways, on the spent deals 966000-966599 only:
     (a) engine chain: jackdaw's own get_new_boss, reached by editing a fresh Game.new snapshot to "boss just defeated,
         ante k" and stepping CashOut (reset_blinds -> get_new_boss, select.rs:147-201). No hand is played.
     (b) a pure-Python replica of pseudohash / pseudoseed / LuaJIT TW223 / get_new_boss from the seed string alone.
     Both are checked against the Game.new snapshot (hashed_seed, 'boss' stream, Ante 1 boss) and against every
     recorded Boss row of data/round27_rr78_966000 (all six cells).
  2. Escape events in the recorded games: SkipBlind (slot continuity of blinds.csv.gz) and RedeemVoucher (events.csv),
     over distinct played games (control folders: all; treatment folders: fill.csv source == played).
  3. Face-down-card bosses (The Wheel, House, Mark, Fish) at Antes 4-7 on the spent deals (screen sizing only).
  4. Face-down mechanics in jackdaw on three spent deals with a forced Ante 1 boss (debug force_boss): facing in hand,
     facing of a discarded face-down card in the snapshot, the hand sort order with face-down cards, The Mark's pattern.
  5. The network's mask on the panel's env stack (evaluate.make_env with the Round 27 identity flags): SkipBlind at
     blind_select after reset, and RedeemVoucher in the first shop (one Small blind forced won by setting its target
     to 1 chip, then $50 set in the shop and a Reroll so the table is enumerated again). Three spent deals.
"""

from __future__ import annotations

import collections
import csv
import gzip
import json
import math
import struct
import sys
from pathlib import Path

import jackdaw._core as jd

REPO = Path(__file__).resolve().parents[5]
DATA = REPO / "data/round27_rr78_966000/shop_baseline"
DEALS = range(966000, 966600)          # spent Round 27 deals only
FACE_DOWN = ("bl_wheel", "bl_house", "bl_mark", "bl_fish")

# Boss table of Balatro 1.0.1o game.lua P_BLINDS (vanilla lines 266-294): key -> (min ante, showdown).
BOSSES = {
    "bl_arm": (2, False), "bl_club": (1, False), "bl_eye": (3, False), "bl_final_acorn": (10, True),
    "bl_final_bell": (10, True), "bl_final_heart": (10, True), "bl_final_leaf": (10, True),
    "bl_final_vessel": (10, True), "bl_fish": (2, False), "bl_flint": (2, False), "bl_goad": (1, False),
    "bl_head": (1, False), "bl_hook": (1, False), "bl_house": (2, False), "bl_manacle": (1, False),
    "bl_mark": (2, False), "bl_mouth": (2, False), "bl_needle": (2, False), "bl_ox": (6, False),
    "bl_pillar": (1, False), "bl_plant": (4, False), "bl_psychic": (1, False), "bl_serpent": (5, False),
    "bl_tooth": (3, False), "bl_wall": (2, False), "bl_water": (2, False), "bl_wheel": (2, False),
    "bl_window": (1, False),
}

# ------------------------------------------------------------------------------------------------ replica
M64 = (1 << 64) - 1


def _gen(z: int, k: int, q: int, s: int) -> int:
    return ((((z << q) & M64) ^ z) >> (k - s)) ^ (((z & ((M64 << (64 - k)) & M64)) << s) & M64)


_PARAMS = ((63, 31, 18), (58, 19, 28), (55, 24, 7), (47, 21, 8))


def _step(z: int, w: int) -> int:
    return _gen(z, *_PARAMS[w])


def _bits(d: float) -> int:
    return struct.unpack("<Q", struct.pack("<d", d))[0]


def _from_bits(b: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", b))[0]


def tw223_random_n(seed: float, n: int) -> int:
    """math.randomseed(seed); math.random(n) on LuaJIT 2.1 (lj_prng.c; jackdaw rng.rs Tw223)."""
    d, r, u = seed, 0x11090601, []
    for i in range(4):
        m = 1 << (r & 0xFF)
        r >>= 8
        d = d * math.pi + math.e
        b = _bits(d)
        if b < m:
            b += m
        for _ in range(10):
            b = _step(b, i)
        u.append(b)
    x = 0
    for i in range(4):
        u[i] = _step(u[i], i)
        x ^= u[i]
    f = _from_bits((x & 0x000FFFFFFFFFFFFF) | 0x3FF0000000000000) - 1.0
    return math.floor(f * n) + 1


def pseudohash(s: str) -> float:
    num = 1.0
    for i in range(len(s), 0, -1):
        num = ((1.1239285023 / num) * ord(s[i - 1]) * math.pi + math.pi * i) % 1
    return num


def advance(state: float) -> float:
    return abs(float("%.13f" % ((2.134453429141 + state * 1.72431234) % 1)))


def replica_bosses(seed: str, antes: int = 8, win_ante: int = 8) -> tuple[list[str], float, float]:
    """get_new_boss (common_events.lua:2338-2383) at Antes 1..antes with no reroll and no ante change."""
    hashed = pseudohash(seed)
    state = None
    used = dict.fromkeys(BOSSES, 0)
    out, first_state = [], None
    for ante in range(1, antes + 1):
        a = max(1, ante)
        elig = [k for k, (mn, sd) in BOSSES.items()
                if (sd and ante % win_ante == 0 and ante >= 2) or (not sd and mn <= a and (a % win_ante != 0 or ante < 2))]
        lo = min(used[k] for k in elig)
        elig = sorted(k for k in elig if used[k] <= lo)
        state = advance(pseudohash("boss" + seed) if state is None else state)
        if first_state is None:
            first_state = state
        pick = elig[tw223_random_n((state + hashed) / 2, len(elig)) - 1]
        used[pick] += 1
        out.append(pick)
    return out, hashed, first_state


# ------------------------------------------------------------------------------------------------ engine chain
def engine_bosses(seed: str, antes: int = 8) -> tuple[list[str], dict]:
    g = jd.Game.new("b_red", 1, seed)
    s0 = json.loads(g.snapshot())
    s = s0
    out = [s["round_resets"]["blind_choices"]["Boss"]]
    for k in range(2, antes + 1):
        s["phase"] = "round_eval"
        s["round_resets"]["ante"] = k
        s["round_resets"]["blind_states"] = {"Small": "Defeated", "Big": "Defeated", "Boss": "Defeated"}
        g = jd.Game.from_snapshot(json.dumps(s))
        g.step(json.dumps(["CashOut"]))
        s = json.loads(g.snapshot())
        assert s["round_resets"]["ante"] == k
        out.append(s["round_resets"]["blind_choices"]["Boss"])
    return out, s0


# ------------------------------------------------------------------------------------------------ records
def cells():
    return sorted(p for p in DATA.iterdir() if p.is_dir())


def played_seeds(cell: Path) -> set[int] | None:
    f = cell / "fill.csv"
    if not f.exists():
        return None
    with f.open() as h:
        return {int(r["seed"]) for r in csv.DictReader(h) if r["source"] == "played"}


def part1() -> dict[int, list[str]]:
    print("== Part 1: boss list per deal, engine chain vs replica vs snapshot vs records (deals 966000-966599)")
    eng, n_hash, n_state, n_a1, n_rep = {}, 0, 0, 0, 0
    for d in DEALS:
        e, s0 = engine_bosses(str(d))
        r, hashed, st = replica_bosses(str(d))
        eng[d] = e
        n_hash += hashed == s0["rng"]["hashed_seed"]
        n_state += st == s0["rng"]["streams"]["boss"]
        n_a1 += r[0] == s0["round_resets"]["blind_choices"]["Boss"]
        n_rep += r == e
    n = len(DEALS)
    print(f"replica hashed_seed == snapshot: {n_hash}/{n}; replica 'boss' stream after pick 1 == snapshot: {n_state}/{n}")
    print(f"replica Ante 1 boss == snapshot blind_choices.Boss: {n_a1}/{n}; replica Antes 1-8 == engine chain: {n_rep}/{n}")
    for d in range(966000, 966005):
        print(f"  {d}: {' '.join(eng[d])}")
    rec = collections.defaultdict(set)          # (deal, ante) -> recorded keys over all cells and copies
    rows_by_ante = collections.Counter()
    for cell in cells():
        with gzip.open(cell / "blinds.csv.gz", "rt") as h:
            for row in csv.DictReader(h):
                if row["slot"] == "Boss":
                    rec[(int(row["seed"]), int(row["ante"]))].add(row["blind_key"])
                    rows_by_ante[int(row["ante"])] += 1
    agree, conflict, multi = collections.Counter(), collections.Counter(), collections.Counter()
    for (d, a), keys in rec.items():
        multi[a] += len(keys) > 1
        if a <= 8 and keys == {eng[d][a - 1]}:
            agree[a] += 1
        else:
            conflict[a] += 1
    print("per ante: distinct (deal, ante) Boss pairs recorded | agree with engine | disagree | pairs with >1 recorded key"
          " | Boss rows")
    for a in sorted(set(agree) | set(conflict)):
        print(f"  ante {a}: {agree[a] + conflict[a]:4d} | {agree[a]:4d} | {conflict[a]:3d} | {multi[a]:3d} | {rows_by_ante[a]}")
    print(f"  total: {sum(agree.values()) + sum(conflict.values())} pairs, {sum(conflict.values())} disagree")
    return eng


def part2() -> None:
    print("\n== Part 2: escape events in recorded games (distinct played games only)")
    games = skips = redeems = 0
    redeem_keys = collections.Counter()
    for cell in cells():
        keep = played_seeds(cell)
        per_seed = collections.defaultdict(list)
        with gzip.open(cell / "blinds.csv.gz", "rt") as h:
            for row in csv.DictReader(h):
                per_seed[int(row["seed"])].append(row)
        cell_games = cell_skips = 0
        for seed, rows in per_seed.items():
            if keep is not None and seed not in keep:
                continue
            cell_games += 1
            rows.sort(key=lambda x: int(x["blind_no"]))
            for i, x in enumerate(rows):
                # a skipped Small or Big blind would leave no row and shift the Small/Big/Boss cycle
                if int(x["blind_no"]) != i + 1 or x["slot"] != ("Small", "Big", "Boss")[i % 3] or int(x["ante"]) != i // 3 + 1:
                    cell_skips += 1
                    break
        cell_redeems = 0
        with (cell / "events.csv").open() as h:
            for row in csv.DictReader(h):
                if keep is not None and int(row["seed"]) not in keep:
                    continue
                if row["action"] == "RedeemVoucher":     # events.csv logs shop-phase actions only
                    cell_redeems += 1
                    redeem_keys[(row["action"], row["key"])] += 1
        print(f"  {cell.name}: played games {cell_games}, games with a slot gap (skip) {cell_skips}, "
              f"RedeemVoucher events {cell_redeems}")
        games, skips, redeems = games + cell_games, skips + cell_skips, redeems + cell_redeems
    print(f"  total: {games} distinct played games, {skips} with a skipped blind or an ante change, {redeems} RedeemVoucher events "
          f"{dict(redeem_keys) or ''}")


def part3(eng: dict[int, list[str]]) -> None:
    print("\n== Part 3: face-down-card bosses at Antes 4-7 on deals 966000-966599 (engine chain)")
    by_ante = collections.Counter()
    n_any, n_count = 0, collections.Counter()
    for d, bl in eng.items():
        hits = [a for a in range(4, 8) if bl[a - 1] in FACE_DOWN]
        for a in hits:
            by_ante[(a, bl[a - 1])] += 1
        n_any += bool(hits)
        n_count[len(hits)] += 1
    print(f"  deals with >=1 face-down boss at Antes 4-7: {n_any}/{len(eng)}; by count {dict(sorted(n_count.items()))}")
    for a in range(4, 8):
        print(f"  ante {a}: " + ", ".join(f"{k} {by_ante[(a, k)]}" for k in FACE_DOWN))


# ------------------------------------------------------------------------------------------------ mechanics
RANK = {"2": 2, "3": 3, "4": 4, "5": 5, "6": 6, "7": 7, "8": 8, "9": 9, "10": 10, "Jack": 11, "Queen": 12, "King": 13,
        "Ace": 14}


def _card(c: dict) -> str:
    b = c.get("base") or {}
    return f"{b.get('value', '?')}{(b.get('suit') or '?')[0]}:{c['facing'][0]}"


def _rank(c: dict) -> int:
    return RANK.get((c.get("base") or {}).get("value"), 0)


def part4() -> None:
    print("\n== Part 4: face-down mechanics in jackdaw (forced Ante 1 boss on spent deals; debug force_boss)")
    for seed, boss in (("966000", "bl_house"), ("966001", "bl_mark"), ("966002", "bl_house")):
        g = jd.Game.new("b_red", 1, seed)
        g.apply_setup(json.dumps({"op": "force_boss", "key": boss}))
        g.step(json.dumps(["SelectBlind"]))
        s = json.loads(g.snapshot())
        hand = s["areas"]["hand"]
        print(f"  {seed} {boss} first hand: {' '.join(_card(c) for c in hand)}")
        if boss == "bl_mark":
            fd = [c for c in hand if c["facing"] == "back"]
            print(f"    Mark: face-down are all J/Q/K: {all(_rank(c) in (11, 12, 13) for c in fd)}; "
                  f"face-up contain no J/Q/K: {all(_rank(c) not in (11, 12, 13) for c in hand if c['facing'] == 'front')}")
            continue
        down = [i for i, c in enumerate(hand) if c["facing"] == "back"]
        ids = {c["sort_id"] for c in hand[:2]}
        g.step(json.dumps(["Discard", [0, 1]]))
        s = json.loads(g.snapshot())
        hand, disc = s["areas"]["hand"], s["areas"]["discard"]
        print(f"    discarded {len(ids)} face-down cards; in snapshot discard: "
              f"{' '.join(_card(c) for c in disc if c['sort_id'] in ids)} (facing written as front; no per-card flag: "
              f"ability keys {sorted(k for k in disc[0]['ability'] if 'flip' in k) or 'none with flip'})")
        print(f"    hand after the discard draw: {' '.join(_card(c) for c in hand)}")
        ranks = [_rank(c) for c in hand]
        print(f"    hand order is rank-descending across face-up and face-down cards: "
              f"{all(ranks[i] >= ranks[i + 1] for i in range(len(ranks) - 1))}; face-down kept: "
              f"{sum(c['facing'] == 'back' for c in hand)} of {len(down) - 2} remaining")


def part5() -> None:
    print("\n== Part 5: SkipBlind and RedeemVoucher in the network's mask (panel env stack, Round 27 identity flags)")
    sys.path.insert(0, str(REPO / "scripts"))
    from balatro_wrappers import run_wrapper_of
    from evaluate import make_env

    def first(rw, m, t):
        return next(i for i, fa in enumerate(rw.action_table) if int(fa.action_type) == t and m[i])

    for deal in (966000, 966001, 966002):
        env = make_env(actions=640, discard_menu=True, honest_menu=True, obs_version="v2", shop_actions=True)
        env.reset(seed=deal)
        rw = run_wrapper_of(env)
        g = env.unwrapped.live_game._g
        m = env.action_masks()
        sel = [(int(fa.action_type), bool(m[i])) for i, fa in enumerate(rw.action_table)]
        env.step(first(rw, m, 2))                                        # SelectBlind (Small)
        s = json.loads(g.snapshot())
        s["blind"]["chips"] = 1
        g.replace_state(json.dumps(s))                                   # any hand beats it
        env.step(first(rw, env.action_masks(), 0))                       # PlayHand
        env.step(first(rw, env.action_masks(), 4))                       # CashOut -> shop
        s = json.loads(g.snapshot())
        s["game"]["dollars"] = 50
        g.replace_state(json.dumps(s))
        env.step(first(rw, env.action_masks(), 5))                       # Reroll ($5): the table is enumerated again
        m = env.action_masks()
        red = [(fa.entity_target, bool(m[i])) for i, fa in enumerate(rw.action_table) if int(fa.action_type) == 12]
        sv = [c.get("center") for c in json.loads(g.snapshot())["areas"]["shop_vouchers"]]
        print(f"  {deal}: blind_select (type, mask) {sel}; shop {rw._phase()}, vouchers {sv}, RedeemVoucher (target, mask) {red}")


def main() -> None:
    print(f"jackdaw {jd.__name__} from {jd.__file__}")
    eng = part1()
    part2()
    part3(eng)
    part4()
    part5()


if __name__ == "__main__":
    sys.exit(main())
