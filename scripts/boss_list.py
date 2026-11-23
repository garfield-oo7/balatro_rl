"""The no-play boss list of a deal, Antes 1-8 (round29_plan.md section 6: a diagnostic only; it supplies no admission,
eligibility or zero fill). Two independent methods from the Round 29 engine facts probe (engine_facts.md C9,
`round29/facts/engine_probe.py`):

- **engine**: jackdaw's own `reset_blinds -> get_new_boss` on the real 'boss' stream: a fresh `Game.new` snapshot edited
  to "boss just defeated, ante k" and stepped `CashOut` for k = 2..8. No hand is played.
- **replica**: pseudohash, the stream advance, LuaJIT TW223 seeding and `pseudorandom_element` from the seed string.

The list is exact for a game in which the network never skips a blind and never redeems Hieroglyph or Petroglyph
(engine facts C8); the checker reports a boss-key mismatch only and gates the actual blind progression separately.

    python scripts/boss_list.py --deals 966000-966599 [--check DATA_DIR] [--out boss_list.tsv]
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import struct
import sys
from pathlib import Path

ANTES = 8
GATED = ("bl_wheel", "bl_house", "bl_mark", "bl_fish")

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

M64 = (1 << 64) - 1
_PARAMS = ((63, 31, 18), (58, 19, 28), (55, 24, 7), (47, 21, 8))


def _gen(z: int, k: int, q: int, s: int) -> int:
    return ((((z << q) & M64) ^ z) >> (k - s)) ^ (((z & ((M64 << (64 - k)) & M64)) << s) & M64)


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
            b = _gen(b, *_PARAMS[i])
        u.append(b)
    x = 0
    for i in range(4):
        u[i] = _gen(u[i], *_PARAMS[i])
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


def replica(deal: int, antes: int = ANTES, win_ante: int = 8) -> list[str]:
    """get_new_boss (common_events.lua:2338-2383) at Antes 1..antes with no reroll and no ante change."""
    seed = str(int(deal))
    hashed = pseudohash(seed)
    state = None
    used = dict.fromkeys(BOSSES, 0)
    out = []
    for ante in range(1, antes + 1):
        a = max(1, ante)
        elig = [k for k, (mn, sd) in BOSSES.items()
                if (sd and ante % win_ante == 0 and ante >= 2) or (not sd and mn <= a and (a % win_ante != 0 or ante < 2))]
        lo = min(used[k] for k in elig)
        elig = sorted(k for k in elig if used[k] <= lo)
        state = advance(pseudohash("boss" + seed) if state is None else state)
        pick = elig[tw223_random_n((state + hashed) / 2, len(elig)) - 1]
        used[pick] += 1
        out.append(pick)
    return out


def engine(deal: int, antes: int = ANTES) -> list[str]:
    """jackdaw's own boss picks: the Ante 1 boss of Game.new, then CashOut from an edited 'boss defeated' snapshot."""
    import jackdaw._core as jd
    g = jd.Game.new("b_red", 1, str(int(deal)))
    s = json.loads(g.snapshot())
    out = [s["round_resets"]["blind_choices"]["Boss"]]
    for k in range(2, antes + 1):
        s["phase"] = "round_eval"
        s["round_resets"]["ante"] = k
        s["round_resets"]["blind_states"] = {"Small": "Defeated", "Big": "Defeated", "Boss": "Defeated"}
        g = jd.Game.from_snapshot(json.dumps(s))
        g.step(json.dumps(["CashOut"]))
        s = json.loads(g.snapshot())
        if s["round_resets"]["ante"] != k:
            raise RuntimeError(f"deal {deal}: the engine chain left ante {k}")
        out.append(s["round_resets"]["blind_choices"]["Boss"])
    return out


def boss_list(deal: int) -> list[str]:
    """Both methods; they must agree (else RuntimeError)."""
    e, r = engine(deal), replica(deal)
    if e != r:
        raise RuntimeError(f"deal {deal}: engine {e} != replica {r}")
    return e


ROOT = Path(__file__).resolve().parents[1]
ROUND30_LIST = ROOT / "notes" / "decisions" / "rust_port" / "round30" / "boss_list_983000_985999.tsv"
ROUND30_RANGE = (983000, 985999)
ROUND30_LIST_SHA256 = "c2986f764575d000828b075ab52cc55ce771706be8b23b19deaeb6b8ba740b3f"  # round30_plan.md section 6


def read_list(path) -> dict[int, list[str]]:
    """{deal: [Ante 1-8 boss]} of a list TSV written by --out (deal, ante, boss, gated)."""
    out: dict[int, list[str]] = {}
    for r in csv.DictReader(open(path), delimiter="\t"):
        out.setdefault(int(r["deal"]), []).append(r["boss"])
    return out


_CACHE: dict[int, list[str]] = {}


def cached(deal: int) -> list[str]:
    """The Round 30 boss list of `deal`: the committed, pinned 983000-985999 list (round30_plan.md section 6) for that
    block, else both methods once per process. A list file that is not the pin raises (fail closed)."""
    import hashlib
    d = int(deal)
    if d not in _CACHE:
        if ROUND30_RANGE[0] <= d <= ROUND30_RANGE[1]:
            got = hashlib.sha256(ROUND30_LIST.read_bytes()).hexdigest()
            if not ROUND30_LIST_SHA256 or got != ROUND30_LIST_SHA256:
                raise RuntimeError(f"{ROUND30_LIST}: sha256 {got} is not the pinned {ROUND30_LIST_SHA256!r}")
            _CACHE.update(read_list(ROUND30_LIST))
        else:
            _CACHE[d] = boss_list(d)
    return _CACHE[d]


def recorded_bosses(paths) -> dict[tuple[int, int], set[str]]:
    """(deal, ante) -> the Boss keys recorded in blinds.csv(.gz) files (game-state slot and ante)."""
    rec: dict[tuple[int, int], set[str]] = {}
    for p in paths:
        p = Path(p)
        op = gzip.open if p.suffix == ".gz" else open
        with op(p, "rt") as h:
            for row in csv.DictReader(h):
                if row["slot"] == "Boss":
                    rec.setdefault((int(row["seed"]), int(row["ante"])), set()).add(row["blind_key"])
    return rec


def agreement(lists: dict[int, list[str]], rec: dict[tuple[int, int], set[str]],
              substitutions: dict[tuple[int, int], tuple[str, str]] | None = None) -> dict[str, int]:
    """Recorded (deal, ante) Boss pairs that agree with the list, disagree, or carry two keys (report only).
    `substitutions` (Round 30, section 6): {(deal, ante): (original, selected)} of verified DC rerolls; a recorded
    Boss equal to a verified substitution's selected boss whose original is the list's entry counts as `substituted`,
    not as a disagreement (the key appears only when substitutions are given)."""
    out = {"pairs": 0, "agree": 0, "disagree": 0, "multi": 0, "unlisted": 0}
    if substitutions is not None:
        out["substituted"] = 0
    for (d, a), keys in rec.items():
        out["pairs"] += 1
        out["multi"] += len(keys) > 1
        sub = (substitutions or {}).get((d, a))
        if d not in lists or not 1 <= a <= len(lists[d]):
            out["unlisted"] += 1
        elif keys == {lists[d][a - 1]}:
            out["agree"] += 1
        elif sub is not None and sub[0] == lists[d][a - 1] and keys == {sub[1]}:
            out["substituted"] += 1
        else:
            out["disagree"] += 1
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--deals", required=True, help="LO-HI (inclusive)")
    p.add_argument("--check", default=None, help="a folder whose */blinds.csv(.gz) recorded Boss rows are compared")
    p.add_argument("--out", default=None, help="TSV: deal, ante, boss, gated")
    a = p.parse_args()
    lo, hi = (int(x) for x in a.deals.split("-"))
    lists = {d: boss_list(d) for d in range(lo, hi + 1)}
    if a.out:
        with open(a.out, "w") as f:
            f.write("deal\tante\tboss\tgated\n")
            for d, bl in lists.items():
                for i, k in enumerate(bl, 1):
                    f.write(f"{d}\t{i}\t{k}\t{int(k in GATED)}\n")
    n_f = sum(any(bl[x - 1] in GATED for x in range(4, 8)) for bl in lists.values())
    print(f"{len(lists)} deals {lo}-{hi}: engine == replica on all; {n_f} with a face-down boss at Antes 4-7")
    if a.check:
        files = sorted(Path(a.check).glob("*/blinds.csv*"))
        print(json.dumps(agreement(lists, recorded_bosses(files))))


if __name__ == "__main__":
    sys.exit(main())
