"""Round 30 Stage F, F1: the no-play voucher list of a deal, Antes 1-8 (facts_plan.md section 2, F1 "Content").

Ante k's voucher is the one in the shop during Ante k when no voucher is redeemed, no blind is skipped and no Voucher
Tag fires. Two independent methods, as for the boss list (`scripts/boss_list.py`):

- **engine**: jackdaw's own draw (`pools.rs` `get_next_voucher_key`, the `Voucher<ante>` key and its numbered
  `_resample` keys) in one continuous stepped game per deal: `Game.new` draws Ante 1's voucher at reset
  (`run.rs:325`); every blind is selected and won by one played card after the round score is set past the target
  (`debug_set("chips")`, no agent, no hand choice), so each Boss win runs `end_round_final` (`round.rs:197`), which
  draws the next ante's voucher; every shop is entered (CashOut) and left (NextRound) for real, so the shop's card
  creation and removal (the `used_jokers` marks, `pools.rs:338`, `cards.rs:241`) happen as in a game. At each of the
  24 shop visit entries the voucher in `areas.shop_vouchers` must equal `current_round.voucher`.
- **replica**: from the seed string alone: `pseudohash`, the per-key stream advance, LuaJIT TW223 seeding and
  `pseudorandom_element` over `G.P_CENTER_POOLS.Voucher` (game.lua:592-624, sorted by `order`, game.lua:831), with
  `get_current_pool`'s voucher filter (common_events.lua:1987-2005): not redeemed, every `requires` redeemed, not
  already in the shop (`pools.rs:238-244`), and not in `used_jokers` without Showman. In the no-play game nothing is
  redeemed, so each tier-2 voucher is UNAVAILABLE; at both draw points the shop is closed (the start: no shop yet;
  `end_round_final`: `toggle_shop`'s `G.shop:remove()` already set `G.shop_vouchers.cards` to nil, cardarea.lua:657-659,
  and `Card:remove` cleared the voucher's `used_jokers` mark, card.lua:4741-4748), so the exclusion sets are empty.
  The engine assumes a fully unlocked profile (`pools.rs` `in_pool` doc), so the replica ignores `unlocked`.

    python scripts/round30_voucher_list.py --deals 932000-932299 --out list.tsv [--workers 6]
"""
from __future__ import annotations

import argparse
import json
import sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from boss_list import advance, pseudohash, tw223_random_n  # noqa: E402

ANTES = 8
DC = "v_directors_cut"

# G.P_CENTER_POOLS.Voucher of Balatro 1.0.1o (game.lua:592-624), in `order` (game.lua:831): key, requires.
VOUCHERS = (
    ("v_overstock_norm", None), ("v_overstock_plus", "v_overstock_norm"),
    ("v_clearance_sale", None), ("v_liquidation", "v_clearance_sale"),
    ("v_hone", None), ("v_glow_up", "v_hone"),
    ("v_reroll_surplus", None), ("v_reroll_glut", "v_reroll_surplus"),
    ("v_crystal_ball", None), ("v_omen_globe", "v_crystal_ball"),
    ("v_telescope", None), ("v_observatory", "v_telescope"),
    ("v_grabber", None), ("v_nacho_tong", "v_grabber"),
    ("v_wasteful", None), ("v_recyclomancy", "v_wasteful"),
    ("v_tarot_merchant", None), ("v_tarot_tycoon", "v_tarot_merchant"),
    ("v_planet_merchant", None), ("v_planet_tycoon", "v_planet_merchant"),
    ("v_seed_money", None), ("v_money_tree", "v_seed_money"),
    ("v_blank", None), ("v_antimatter", "v_blank"),
    ("v_magic_trick", None), ("v_illusion", "v_magic_trick"),
    ("v_hieroglyph", None), ("v_petroglyph", "v_hieroglyph"),
    ("v_directors_cut", None), ("v_retcon", "v_directors_cut"),
    ("v_paint_brush", None), ("v_palette", "v_paint_brush"),
)


def available(key: str, requires: str | None, used: frozenset, in_shop: frozenset, used_jokers: frozenset,
              showman: bool) -> bool:
    """get_current_pool's voucher filter (common_events.lua:1987-2005)."""
    if key in used_jokers and not showman:
        return False
    return key not in used and (requires is None or requires in used) and key not in in_shop


def draw(seed: str, ante: int, used=frozenset(), in_shop=frozenset(), used_jokers=frozenset(), showman=False) -> str:
    """get_next_voucher_key() (common_events.lua:1901-1911) at round_resets.ante == ante, with fresh streams for the
    `Voucher<ante>` key and its `_resample<it>` keys (no earlier draw in the game uses them)."""
    hashed = pseudohash(seed)
    pool = [k if available(k, r, used, in_shop, used_jokers, showman) else "UNAVAILABLE" for k, r in VOUCHERS]
    key = f"Voucher{ante}"
    it = 1
    while True:
        state = advance(pseudohash(key + seed))
        pick = pool[tw223_random_n((state + hashed) / 2, len(pool)) - 1]
        if pick != "UNAVAILABLE":
            return pick
        it += 1
        key = f"Voucher{ante}_resample{it}"


def replica(deal: int, antes: int = ANTES) -> list[str]:
    """The no-play list: nothing redeemed, the shop closed at every draw."""
    return [draw(str(int(deal)), k) for k in range(1, antes + 1)]


def _snap(g) -> dict:
    return json.loads(g.snapshot())


def _shop_voucher(s: dict) -> list[str]:
    return [c["center"] for c in s["areas"]["shop_vouchers"]]


def engine(deal: int, antes: int = ANTES) -> list[str]:
    """One stepped no-play game: every blind won by one played card after the score is set past the target; every
    shop entered and left. Returns the voucher of Antes 1..antes; checks it at every shop visit entry."""
    import jackdaw._core as jd
    g = jd.Game.new("b_red", 1, str(int(deal)))
    s = _snap(g)
    out = [s["current_round"]["voucher"]]
    for ante in range(1, antes + 1):
        for slot in ("Small", "Big", "Boss"):
            if s["phase"] != "blind_select" or s["game"]["blind_on_deck"] != slot or s["round_resets"]["ante"] != ante:
                raise RuntimeError(f"deal {deal}: expected blind select of Ante {ante} {slot}, got {s['phase']} "
                                   f"{s['game']['blind_on_deck']} Ante {s['round_resets']['ante']}")
            if ante == antes and slot == "Boss":
                return out
            g.step(json.dumps(["SelectBlind"]))
            g.debug_set("chips", 1e300)
            g.step(json.dumps(["PlayHand", [0]]))
            s = _snap(g)
            nxt = ante + 1 if slot == "Boss" else ante
            if s["phase"] != "round_eval" or s["round_resets"]["ante"] != nxt:
                raise RuntimeError(f"deal {deal}: Ante {ante} {slot} did not end in round_eval at Ante {nxt}")
            if slot == "Boss":
                out.append(s["current_round"]["voucher"])
            if s["sets"].get("used_vouchers"):
                raise RuntimeError(f"deal {deal}: a voucher is redeemed")
            g.step(json.dumps(["CashOut"]))
            s = _snap(g)
            if s["phase"] != "shop" or _shop_voucher(s) != [out[nxt - 1]] or s["current_round"]["voucher"] != out[nxt - 1]:
                raise RuntimeError(f"deal {deal}: shop entry after Ante {ante} {slot} shows {_shop_voucher(s)}, "
                                   f"current {s['current_round']['voucher']}, list {out[nxt - 1]}")
            g.step(json.dumps(["NextRound"]))
            s = _snap(g)
    return out


def both(deal: int) -> tuple[int, list[str], list[str]]:
    return deal, engine(deal), replica(deal)


def lists(lo: int, hi: int, workers: int = 1) -> dict[int, tuple[list[str], list[str]]]:
    deals = range(lo, hi + 1)
    if workers > 1:
        with Pool(workers) as p:
            res = p.map(both, deals, chunksize=25)
    else:
        res = [both(d) for d in deals]
    return {d: (e, r) for d, e, r in res}


def provenance() -> dict:
    import hashlib

    import jackdaw._core as jd
    from balatro_wrappers import engine_provenance
    here = Path(__file__).resolve()
    return {"engine": {**engine_provenance(), "build": jd._build_info(),
                       "crate": "jackdaw v0.2.3 tag, commit cb8bb1b; jackdaw-core and jackdaw-env sources cited here "
                                "(pools, round, run, shop, cards, select, legal, action, vouchers, mask) are unchanged "
                                "in the score-api-023 checkout cb107f4 whose line numbers the citations use "
                                "(git diff --stat v0.2.3 HEAD: only jackdaw-py/src/lib.rs differs)"},
            "replica": {"source": "Balatro 1.0.1o game.lua:592-624 and common_events.lua:1901-2005, from Balatro.exe "
                                  "sha256 0d75fe164accf3312734d4b37ac98788dd15f0b8e4f9bb8b7f90c4e59de93f47",
                        "script_sha256": hashlib.sha256(here.read_bytes()).hexdigest(),
                        "boss_list_sha256": hashlib.sha256((here.parent / "boss_list.py").read_bytes()).hexdigest()}}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--deals", required=True, help="LO-HI (inclusive)")
    p.add_argument("--out", required=True, help="TSV: deal, ante, engine, replica, agree")
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    lo, hi = (int(x) for x in a.deals.split("-"))
    L = lists(lo, hi, a.workers)
    bad = 0
    with open(a.out, "w") as f:
        f.write("deal\tante\tengine\treplica\tagree\n")
        for d in sorted(L):
            e, r = L[d]
            for k in range(ANTES):
                ok = e[k] == r[k]
                bad += not ok
                f.write(f"{d}\t{k + 1}\t{e[k]}\t{r[k]}\t{int(ok)}\n")
    print(json.dumps({"deals": f"{lo}-{hi}", "n_deals": len(L), "cells": len(L) * ANTES, "disagree": bad,
                      "provenance": provenance()}, indent=1))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
