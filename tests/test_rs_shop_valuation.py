"""Stage 3 step 4 on jackdaw 0.2.3 (py-rust023): shop C's stage-1 `Valuation` on the pad route
(`scripts/rust_scripted_shop.py`, `rust_score.ShopBoard`) against 42404f6's recorded boards.

42404f6's answers come from the step 2.1 records (tests/s3_records.py; no 42404f6 import). For every recorded
`Valuation`: the pool (42404f6 sort_ids, deck + hand + discard order), the draws, `max_size`, `seed_base`, the boss
target and the neutral Small Blind's chips. For every recorded board (an `_eval` cache miss): the sampled-hand size,
then `best` per sample, then `dollars` (0 in stage 1), the NOPEEK seed per sample, and that the port also misses its
cache there. A sample that differs on a board holding Bull or Bootstraps is re-scored with every in-hand dollar source
switched off (stage0.md (i), (iii); plan:117-125): equal to 42404f6's `best` there is the `dollar_buffer` rule fix,
anything else is unexplained and fails. `pack_estimates` (the Buffoon-pack estimate over `Valuation.add`) are compared
call by call. Each check has a negative control: a plausible wrong pad-route edit that must fail on the same data.

JRU_S3_EVERY=n (default 1) takes every n-th game file per arm, for quick local runs; the gate uses every file.
"""
from __future__ import annotations

import copy
import os
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s3_records as R  # noqa: E402

import rust_score as rs  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
import rust_shop_state as rs3  # noqa: E402
from jackdaw.core import Game  # noqa: E402

need_visits = pytest.mark.skipif(not R.have_visits(), reason=f"step 2.1 data missing in {R.VISITS}")
EVERY = int(os.environ.get("JRU_S3_EVERY", "1"))
DOLLAR_JOKERS = {"j_bull", "j_bootstraps"}


def _games(tags=R.STAGE1_TAGS):
    for t in tags:
        files = sorted((R.VISITS / t).glob("s*.jsonl.gz"))
        for p in files[::EVERY]:
            yield R.GameRecords(p)


def _jokers(b):
    return [rs3.card(d) for d in b["joker_cards"]]


def classify_sample(val, b, hands, k, centers) -> str | None:
    """The named class of a differing sample, by its switched-off board (stage3.md decision 6: the control runs on that
    sample's own board): `dollar_buffer` (Bull / Bootstraps with every in-hand dollar source off; plan:117-125) or G21
    (Seeing Double with 42404f6's suits, Smeared Joker held; rust_score.ShopBoard.best_g21_off). None: unexplained."""
    routes = []
    if centers & DOLLAR_JOKERS:
        routes.append("dollar_buffer")
    if {"j_seeing_double", "j_smeared"} <= centers:
        routes.append("g21")
    for route in routes:
        if val.sample_best(_jokers(b), rs3.HandLevels(hands), b["hand_size"], b["probs"], k, route=route) == b["best"][k]:
            return route
    return None


def check_boards(games, edit=None, limit_boards=None) -> tuple[Counter, list]:
    """Replay every recorded stage-1 board on the port; returns (counts, unexplained examples). `edit` is a control:
    a function applied to every board dict before `from_dict` (rust_score.ShopBoard's `_control` hook)."""
    n, bad = Counter(), []
    for g in games:
        vals: dict[int, rss.Valuation] = {}
        for r in g.decisions():
            snap = rs3.ShopSnapshot(r["nsnap"])
            for v in r.get("valuations") or []:
                val = rss.Valuation(snap, seed=v["seed"], n_hands=v["n_hands"], stage=v["stage"])
                n["valuations"] += 1
                checks = {"pool": [c.sort_id for c in val.cards] == v["pool"], "max_size": val.max_size == v["max_size"],
                          "seed_base": val.seed_base == v["seed_base"], "target": val.target == v["target"],
                          "bl_small": val.blind_chips == v["bl_small"],
                          "draws": [d.tolist() for d in val.draws] == v["draws"] if v["stage"] == 1 else
                          [[d.tolist() for d in s] for s in val.draws] == v["draws"]}
                for k, ok in checks.items():
                    n[f"valuation {k} equal"] += ok
                    if not ok:
                        bad.append((g.name, r["step"], "valuation", k))
                vals[v["token"]] = val
            for b in r.get("boards") or []:
                if limit_boards is not None and n["boards"] >= limit_boards:
                    return n, bad
                val = vals[b["token"]]
                val.snap = snap                       # ShopController._valuation: the Valuation reads the current state
                hands, why = R.hands_for_levels(r["nsnap"]["hands"], b["levels"], rs3.level_up)
                if hands is None:
                    bad.append((g.name, r["step"], "levels", why))
                    continue
                n["boards"] += 1
                n[f"boards with levels {why.split()[0]}"] += 1
                before = val.n_boards
                val._control = edit
                best, dollars = val._eval(_jokers(b), rs3.HandLevels(hands), b["hand_size"], b["probs"])
                val._control = None
                if val.n_boards != before + 1:
                    bad.append((g.name, r["step"], "port cache hit where 42404f6 missed", b["jokers"]))
                    continue
                if val.last_size != b["size"]:
                    bad.append((g.name, r["step"], "size", val.last_size, b["size"]))
                    continue
                n["sizes equal"] += 1
                seeds_ok = val.last_seeds == [f"NOPEEK{val.seed_base + k}" for k in range(len(val.draws))]
                n["seeds call for call"] += seeds_ok
                if not seeds_ok:
                    bad.append((g.name, r["step"], "seeds", val.last_seeds[:3]))
                n["dollars equal"] += list(dollars) == b["dollars"]
                diff = [k for k in range(len(best)) if float(best[k]) != b["best"][k]]
                n["samples"] += len(best)
                n["samples equal"] += len(best) - len(diff)
                if not diff:
                    n["boards equal"] += 1
                    continue
                centers = {j["center"] for j in b["joker_cards"]}
                for k in diff:
                    cls = classify_sample(val, b, hands, k, centers)
                    if cls is not None:
                        n[f"samples {cls} (switched off: equal)"] += 1
                        n[f"boards with a {cls} sample"] += 0 if k != diff[0] else 1
                        continue
                    bad.append((g.name, r["step"], "best", k, float(best[k]), b["best"][k], sorted(centers)))
    return n, bad


@need_visits
def test_every_recorded_stage1_board():
    n, bad = check_boards(_games())
    print(dict(n))
    for e in bad[:20]:
        print("  UNEXPLAINED", e)
    assert n["boards"] >= (8000 if EVERY == 1 else 1)
    assert n["valuations"] > 0 and all(n[f"valuation {k} equal"] == n["valuations"] for k in
                                       ("pool", "max_size", "seed_base", "target", "bl_small", "draws"))
    assert not bad, f"{len(bad)} unexplained, e.g. {bad[:3]}"
    assert n["sizes equal"] == n["boards"] == n["seeds call for call"] == n["dollars equal"]
    assert n["samples equal"] + n["samples dollar_buffer (switched off: equal)"] + n["samples g21 (switched off: equal)"] \
        == n["samples"]


def _ctrl(name):
    """Pad-route controls: each is one plausible wrong edit of the board dict (rust_score.ShopBoard docstring)."""
    def no_pads(d, info):                      # deck = the rest only: Blue Joker reads a shorter deck
        d["areas"]["deck"] = d["areas"]["deck"][: len(d["areas"]["deck"]) - info["pads"]]
        d["game"]["starting_deck_size"] -= info["pads"]

    def no_start_size(d, info):                # the starting_deck_size correction counted twice: Erosion reads 4 x pads.
        d["game"]["starting_deck_size"] += info["pads"]   # (2.1 never thins the pool, so dropping the correction is
        #                                                    invisible here: max(0, negative) = 0; stage0.md (iii) "thin")

    def seed_shift(d, info):                   # NOPEEK seed of the next sample: random jokers roll other values
        s = f"NOPEEK{int(d['rng']['seed'][6:]) + 1}"
        d["rng"] = rs.fresh_rng(s)
        d["run"]["seed"] = s

    def counters_live(d, info):                # the live hands_left (not the start of a round): Acrobat, Dusk
        d["current_round"]["hands_left"] = 1
    return {"no_pads": no_pads, "no_start_size": no_start_size, "seed_shift": seed_shift,
            "counters_live": counters_live}[name]


# the controls run on the boards holding the reader they target (found in the data), not on everything
CONTROL_READERS = {"no_pads": "j_blue_joker", "no_start_size": "j_erosion", "seed_shift": "j_misprint",
                   "counters_live": "j_acrobat"}


@need_visits
@pytest.mark.parametrize("name", sorted(CONTROL_READERS))
def test_pad_route_controls_fail(name):
    reader = CONTROL_READERS[name]
    hit = Counter()
    for g in R.games(R.STAGE1_TAGS):                # every file: the readers are rare (Erosion: 31 boards in 2.1)
        if not any(c["center"] == reader for r in g.recs if r["kind"] == "decision"
                   for b in r.get("boards") or [] for c in b["joker_cards"]):
            continue
        n, bad = check_boards([g], edit=_ctrl(name))
        hit["games"] += 1
        hit["unexplained"] += len(bad)
        if hit["unexplained"] >= 5:
            break
    print(name, dict(hit))
    assert hit["games"] > 0, f"no recorded board holds {reader}"
    assert hit["unexplained"] > 0, f"control {name} passed: the check cannot see it"


# ---------------------------------------------------------------------------------------------- O7: the cache key
@need_visits
def test_cache_key_ignores_played_counts():
    """O7 (stage0.md, Opus r2 ref 6): Valuation's board key holds each hand type's (chips, mult) only, as 42404f6's
    (`levels.get(ht)`), so two `hands` sections that differ only in `played` counts (Card Sharp, Supernova read them)
    give one cached board. Control: a key with the played counts gives two."""
    found, r = {}, None
    for g in R.games(R.STAGE1_TAGS):
        for d in g.decisions():
            if r is None and d.get("valuations"):
                r = d
            for b in d.get("boards") or []:
                for c in b["joker_cards"]:
                    if c["center"] in ("j_card_sharp", "j_supernova"):
                        found.setdefault(c["center"], c)
        if r is not None and len(found) == 2:
            break
    assert r is not None and len(found) == 2
    snap = rs3.ShopSnapshot(r["nsnap"])
    v = r["valuations"][0]
    val = rss.Valuation(snap, seed=v["seed"], n_hands=4, stage=1)
    sharp, nova = copy.deepcopy(found["j_card_sharp"]), copy.deepcopy(found["j_supernova"])
    nova["sort_id"] = sharp["sort_id"] + 10_000
    jokers = [rs3.card(sharp), rs3.card(nova)]
    h1 = copy.deepcopy(snap.d["hands"])
    h2 = copy.deepcopy(h1)
    for ht in ("Pair", "High Card", "Two Pair"):
        h2[ht]["played"] += 7
        h2[ht]["played_this_round"] += 1
    a = val._eval(jokers, rs3.HandLevels(h1))
    b = val._eval(jokers, rs3.HandLevels(h2))
    assert val.n_boards == 1 and a is b
    ctl = rss.Valuation(snap, seed=v["seed"], n_hands=4, stage=1)
    ctl._key_with_played = True
    c1 = ctl._eval(jokers, rs3.HandLevels(h1))
    c2 = ctl._eval(jokers, rs3.HandLevels(h2))
    assert ctl.n_boards == 2
    assert not np.array_equal(c1[0], c2[0])        # the played counts change the scores: the key choice is visible
    assert np.array_equal(c1[0], a[0])


# ---------------------------------------------------------------------------------------------- the pack estimate
@need_visits
def test_every_recorded_pack_estimate():
    """`_pack_estimate` call by call (stage-1 arms): the seen jokers as 42404f6's live objects were at the call (the
    record), valued by the port's `Valuation.add` on the decision's board, then the numpy draws."""
    n, bad = Counter(), []
    for g in _games():
        vals = {}
        for r in g.decisions():
            snap = rs3.ShopSnapshot(r["nsnap"])
            for v in r.get("valuations") or []:
                vals[v["token"]] = rss.Valuation(snap, seed=v["seed"], n_hands=v["n_hands"], stage=v["stage"])
            for pe in r.get("pack_estimates") or []:
                val = vals[max(vals)]                  # the visit's Valuation: the latest one created so far
                val.snap = snap
                seen = [rs3.card(d) for _, d, _ in pe["seen"]]
                est = rss.pack_estimate(val, pe["key"], seen, pe["free"], r["seed"] * 100 + r["visit"])
                n["estimates"] += 1
                if est == pe["estimate"]:
                    n["equal"] += 1
                    continue
                # the gate on the estimate: every board re-scored with the named classes switched off (a fresh
                # Valuation, same pool and draws); equal = the difference is the boards' named class
                sw = val.fresh_copy()
                sw.snap, sw.switched = snap, ("dollar_buffer", "g21")
                est2 = rss.pack_estimate(sw, pe["key"], seen, pe["free"], r["seed"] * 100 + r["visit"])
                if est2 == pe["estimate"]:
                    n["equal with dollar_buffer / g21 switched off"] += 1
                else:
                    bad.append((g.name, r["step"], est, est2, pe["estimate"]))
    print(dict(n), bad[:5])
    assert n["estimates"] >= (100 if EVERY == 1 else 1)
    assert not bad


@need_visits
def test_pack_estimate_control_fails():
    """Control: the estimate's numpy draws seeded by the visit index alone (not episode_seed x 100 + visit) differ."""
    for g in _games(("C",)):
        vals = {}
        for r in g.decisions():
            snap = rs3.ShopSnapshot(r["nsnap"])
            for v in r.get("valuations") or []:
                vals[v["token"]] = rss.Valuation(snap, seed=v["seed"], n_hands=v["n_hands"], stage=v["stage"])
            for pe in r.get("pack_estimates") or []:
                val = vals[max(vals)]
                val.snap = snap
                seen = [rs3.card(d) for _, d, _ in pe["seen"]]
                est = rss.pack_estimate(val, pe["key"], seen, pe["free"], r["visit"])
                if est is not None and pe["estimate"] is not None:
                    assert est != pe["estimate"]
                    return
    pytest.fail("no pack estimate recorded")


# ---------------------------------------------------------------------------------------------- the live game
@need_visits
def test_live_game_and_snapshot_unchanged():
    """Valuations read a snapshot dict and build their own boards: the live game's state hash and the caller's
    snapshot dict are unchanged after every board of a visit."""
    checked = 0
    for g in _games(("C",)):
        for r in g.decisions():
            if not r.get("valuations") or not r.get("boards"):
                continue
            live = Game.from_dict(r["nsnap"])
            h0 = live.state_hash()
            snap = rs3.ShopSnapshot(live)
            d0 = copy.deepcopy(snap.d)
            v = r["valuations"][0]
            val = rss.Valuation(snap, seed=v["seed"], n_hands=4, stage=1)
            with rs.score_guard(live):
                for b in r["boards"][:2]:
                    hands, _ = R.hands_for_levels(snap.d["hands"], b["levels"], rs3.level_up)
                    val._eval(_jokers(b), rs3.HandLevels(hands), b["hand_size"], b["probs"])
                held = [rs3.card(j) for j in snap.d["areas"]["jokers"]]
                for c in snap.raw["shop_cards"]:
                    if c.ability.get("set") == "Joker":
                        val.add(c)
                for i in range(len(held)):
                    val.remove(i)
            assert live.state_hash() == h0 and snap.d == d0
            checked += 1
            if checked >= 12:
                return
    assert checked > 0


SEQFIX = R.FIX / "seqfix"
need_seqfix = pytest.mark.skipif(not any(SEQFIX.glob("s*.jsonl.gz")) if SEQFIX.is_dir() else True,
                                 reason=f"{SEQFIX} missing (stage3/regen/seq_fixtures_py.py)")


@need_seqfix
def test_cache_key_pair_on_both_engines():
    """O7 against 42404f6's record (regen/seq_fixtures_py.py `o7_record`): Card Sharp + Supernova, the live levels then
    the same levels with 7 more plays of three hand types. 42404f6 caches one board (n_boards 1, the second call
    returns the first's values); the port does the same with equal values; the second board scored alone (a fresh
    Valuation, what a played-aware key would give) is equal on both engines and differs from the cached one."""
    recs = [r for p in sorted(SEQFIX.glob("s*.jsonl.gz")) for r in R.lines(p) if r["kind"] == "o7"]
    assert recs
    for rec in recs:
        nsnap = R.native(R.canon.from_json_compatible(rec["snap"]), rec["sids"])
        snap = rs3.ShopSnapshot(nsnap)
        jokers = [rs3.card(d) for d in rec["jokers"]]
        h2 = rs3.HandLevels(R.canon.from_json_compatible(rec["hands2"]))
        val = rss.Valuation(snap, seed=rec["seed_val"], n_hands=4, stage=1)
        a = val._eval(jokers, rs3.HandLevels(snap.d["hands"]))[0]
        b = val._eval(jokers, h2)[0]
        assert val.n_boards == rec["n_boards"] == 1
        assert a.tolist() == rec["best1"] and b.tolist() == rec["best2"]
        fresh = rss.Valuation(snap, seed=rec["seed_val"], n_hands=4, stage=1)
        alone = fresh._eval(jokers, h2)[0].tolist()
        assert alone == rec["best2_alone"] and alone != rec["best2"]


def _boards_with(centers_all, centers_none=(), limit=4):
    out = []
    for g in R.games(R.STAGE1_TAGS):
        vals = {}
        for r in g.decisions():
            snap = rs3.ShopSnapshot(r["nsnap"])
            for v in r.get("valuations") or []:
                vals[v["token"]] = (v, r)
            for b in r.get("boards") or []:
                cs = {j["center"] for j in b["joker_cards"]}
                if set(centers_all) <= cs and not cs & set(centers_none):
                    v, rv0 = vals[b["token"]]
                    val = rss.Valuation(rs3.ShopSnapshot(rv0["nsnap"]), seed=v["seed"], n_hands=v["n_hands"], stage=1)
                    val.snap = snap
                    hands, _ = R.hands_for_levels(r["nsnap"]["hands"], b["levels"], rs3.level_up)
                    out.append((g.name, r["step"], val, b, hands))
                    if len(out) >= limit:
                        return out
    return out


@need_visits
def test_g21_seeing_double_reads_smeared_reproducer():
    """Rule-fix candidate G21 (upstream 11580aa docs/parity/gaps.md G21, listed `fixed` in 0.2.3): Seeing Double reads
    Smeared Joker. Rust v0.2.3 `joker/batch_b.rs:252-283` (`is_suit(.., smeared)`), Lua 1.0.1o card.lua (Seeing Double
    in joker_main; `Card:is_suit` 4064-4088 checks `find_joker('Smeared Joker')`); 42404f6 `jokers.py:1156-1183` calls
    `is_suit(s)` with `smeared=False` (card.py:515-563). Reproducer: the two recorded shop boards that hold both (2.1,
    C3_inject s794201 step 57, run07_s1_C s790523 step 51), transferred: Rust's best differs on 24 samples, each by
    Seeing Double's X2. Switched-off control on each sample's own board: Seeing Double's X mult set to 1 on every combo
    42404f6's base-suit test does not fire on gives 42404f6's best on all 32 samples of both boards. Control of the
    control: on boards with Seeing Double and no Smeared Joker, the switched-off route equals the plain board."""
    hits = _boards_with(("j_seeing_double", "j_smeared"))
    assert len(hits) == 2
    differ = 0
    for name, step, val, b, hands in hits:
        lv = rs3.HandLevels(hands)
        args = (_jokers(b), lv, b["hand_size"], b["probs"])
        plain = val._eval(*args)[0]
        differ += sum(float(plain[k]) != b["best"][k] for k in range(len(plain)))
        assert [val.sample_best(*args, k, route="g21") for k in range(len(plain))] == b["best"]
    assert differ == 24
    for name, step, val, b, hands in _boards_with(("j_seeing_double",), ("j_smeared",), limit=2):
        lv = rs3.HandLevels(hands)
        args = (_jokers(b), lv, b["hand_size"], b["probs"])
        for k in range(0, 32, 8):
            assert val.sample_best(*args, k, route="g21") == val.sample_best(*args, k) == b["best"][k]
