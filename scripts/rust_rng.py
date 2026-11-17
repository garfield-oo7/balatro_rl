"""Balatro's pseudorandom streams, computed offline (Stage 2 step 4: choosing and auditing stream states for the bounds
boards in rust_score).

Copied from jackdaw 42404f6 `jackdaw/engine/rng.py` (the pure-Python port of misc_functions.lua:279-315 and LuaJIT
2.1's TW223 `math.random`): `pseudohash`, the pseudoseed step and `_luajit_seed` / `_luajit_random`, unchanged except
that the warm-up runs as 10 plain steps instead of 42404f6's precomputed tables (same arithmetic, bit for bit;
tests/test_rs_score_cards.py checks the rolls against Rust's own play). Nothing here reads or writes a game.

A stream is one float in the snapshot's `rng.streams[key]`; a stream the run has never used starts at
`pseudohash(key + seed)` (rng.py `seed`, Lua `G.GAME.pseudorandom[key] or pseudohash(key..seed)`). Each roll first
advances the stream (`advance`) and then draws `luajit_random(luajit_seed((state + hashed_seed) / 2))`.
"""
from __future__ import annotations

import math
import struct
from collections.abc import Iterator

_MASK64 = (1 << 64) - 1
_HMASK0 = 0xFFFF_FFFF_FFFF_FFFE
_HMASK1 = 0xFFFF_FFFF_FFFF_FFC0
_HMASK2 = 0xFFFF_FFFF_FFFF_FE00
_HMASK3 = 0xFFFF_FFFF_FFFE_0000
_MIN = (1 << 1, 1 << 6, 1 << 9, 1 << 17)
_PI = 3.14159265358979323846
_E = 2.7182818284590452354
_PACK_D = struct.Struct("<d")
_PACK_Q = struct.Struct("<Q")


def pseudohash(s: str) -> float:
    """Balatro's pseudohash (misc_functions.lua:279), as 42404f6 `rng.py:269-290`."""
    num = 1.0
    for i in range(len(s), 0, -1):
        byte = ord(s[i - 1])
        try:
            q = 1.1239285023 / num
        except ZeroDivisionError:
            q = math.copysign(math.inf, num)
        num = (q * byte * math.pi + math.pi * i) % 1
    return num


def _tw223_step(state: list[int]) -> int:
    M = _MASK64
    z = state[0]
    z = ((((z << 31) & M) ^ z) >> 45) ^ (((z & _HMASK0) << 18) & M)
    r = z
    state[0] = z
    z = state[1]
    z = ((((z << 19) & M) ^ z) >> 30) ^ (((z & _HMASK1) << 28) & M)
    r ^= z
    state[1] = z
    z = state[2]
    z = ((((z << 24) & M) ^ z) >> 48) ^ (((z & _HMASK2) << 7) & M)
    r ^= z
    state[2] = z
    z = state[3]
    z = ((((z << 21) & M) ^ z) >> 39) ^ (((z & _HMASK3) << 8) & M)
    r ^= z
    state[3] = z
    return r & M


def _luajit_seed(seed_double: float) -> list[int]:
    """LuaJIT `random_seed` (lib_math.c): four words from `d = d * pi + e`, minimum bits, 10 warm-up steps."""
    d = seed_double
    words = []
    for m in _MIN:
        d = d * _PI + _E
        u = _PACK_Q.unpack(_PACK_D.pack(d))[0]
        if u < m:
            u += m
        words.append(u)
    for _ in range(10):
        _tw223_step(words)
    return words


def _luajit_random(state: list[int]) -> float:
    r = _tw223_step(state)
    u64 = (r & 0x000F_FFFF_FFFF_FFFF) | 0x3FF0_0000_0000_0000
    return _PACK_D.unpack(_PACK_Q.pack(u64))[0] - 1.0


def advance(state: float) -> float:
    """One pseudoseed step of a stream (rng.py `seed`): abs(truncate_13((2.134453429141 + s * 1.72431234) % 1))."""
    return abs(float(f"{(2.134453429141 + state * 1.72431234) % 1:.13f}"))


def roll_of(advanced: float, hashed_seed: float) -> float:
    """The roll a stream gives once it stands at `advanced` (already advanced for this roll)."""
    return _luajit_random(_luajit_seed((advanced + hashed_seed) / 2))


def stream_start(key: str, value: float | None, seed: str) -> float:
    """A stream's state before its next roll: the snapshot value, or pseudohash(key + seed) for an unused stream."""
    return pseudohash(key + seed) if value is None else float(value)


def rolls(start: float, hashed_seed: float, n: int) -> Iterator[float]:
    """The next n rolls of a stream standing at `start`."""
    s = start
    for _ in range(n):
        s = advance(s)
        yield roll_of(s, hashed_seed)


def count_advances(start: float, end: float, cap: int) -> int | None:
    """How many rolls took a stream from `start` to `end`; None if more than `cap` (fail closed)."""
    s = start
    for k in range(cap + 1):
        if s == end:
            return k
        s = advance(s)
    return None
