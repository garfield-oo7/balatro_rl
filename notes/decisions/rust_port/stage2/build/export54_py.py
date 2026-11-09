"""Stage 2 steps 5 and 4, the 42404f6 side (py-42404f6, one core): names, rank changes and the step-4 fixtures.

Seeds: 755001 upward (this build's block 755001-756999); no panel or pilot seed (asserted).
Three outputs in OUTDIR:
  names54.json        every center key in 42404f6's centers.json with the `ability["name"]` 42404f6's own
                      `Card.set_ability(key)` writes, and every blind key with `Blind.create(key, 1).name`;
  ranks54.jsonl.gz    Strength and Death used through 42404f6's engine step on a hand-play state (plus Stone and Wild
                      cards): the converted state before the use (`pre`), the action (`use`), and after it the converted
                      state (`snap`) and 42404f6's own `base.id / base.suit / base.nominal / base.value` per hand card;
  fixtures54.jsonl.gz the step-4 fixtures, in fixtures_py.py's record format (legacy answers, honest answers, discard
                      menu intermediates): Glass at normal 1 and 4, Glass + Lucky at normal 4, Lucky with retriggers at
                      normal 8, joker removal (Ice Cream, Seltzer, Mr. Bones on the last hand), card creation (Sixth
                      Sense, DNA, 8 Ball with free and full slots, Vagabond), plays that clear the blind with round-end
                      jokers (Gros Michel, Popcorn), and Bull / Bootstraps with Gold seals (the dollar_buffer gate).
Usage: export54_py.py OUTDIR"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[4] / "tests" / "parity"), str(HERE)]
import exporter as X  # noqa: E402
import fixtures_py as F  # noqa: E402
from jackdaw.engine import actions as A  # noqa: E402
from jackdaw.engine import card as card_module  # noqa: E402
from jackdaw.engine.blind import Blind  # noqa: E402
from jackdaw.engine.card import Card  # noqa: E402
from jackdaw.engine.game import step as py_step  # noqa: E402

SEEDS = iter(range(755001, 757000))


class Fx54(F.Fx):
    """fixtures_py.Fx on this build's seed block (Fx asserts its own block 751501-751999)."""

    def __init__(self, seed):
        assert 755001 <= seed <= 756999 and not X.forbidden(seed)
        card_module.reset_sort_id_counter()
        self.env = F.make_env(discard_menu=True, actions=F.SIZE)
        self.tracker = X.Tracker()
        self.original = X.hook_wrapper_step(type(self.env), lambda e: self.tracker)
        self.env.reset(seed=seed)
        self.tracker.observe(self.raw)
        self.seed, self.notes = seed, []

    def ability(self, joker_index, **kv):
        self.raw["jokers"][joker_index].ability.update(kv)
        return self

    def extra(self, joker_index, value):
        self.raw["jokers"][joker_index].ability["extra"] = value
        return self


def names():
    data = json.load(open(Path(card_module.__file__).parent / "data" / "centers.json"))
    centers = {}
    for key in sorted(data):
        c = Card()
        try:
            c.set_ability(key)
        except Exception as e:  # noqa: BLE001   recorded, not hidden
            centers[key] = {"error": f"{type(e).__name__}: {e}"}
            continue
        centers[key] = {"name": c.ability.get("name"), "set": c.ability.get("set")}
    bdata = json.load(open(Path(card_module.__file__).parent / "data" / "blinds.json"))
    blinds = {key: Blind.create(key, 1).name for key in sorted(bdata)}
    return {"centers": centers, "blinds": blinds}


def base_of(c):
    b = c.base
    return {"id": int(b.id), "suit": str(b.suit), "nominal": b.nominal, "value": str(b.rank),
            "front": c.card_key, "center": c.center_key, "sort_id": c.sort_id}


def use_record(fid, tarot, targets, prep=None):
    """A hand-play state, `tarot` added to the consumables and used on hand `targets` by 42404f6's engine step."""
    f = Fx54(next(SEEDS)).select()
    if prep:
        prep(f)
    f.consumable(tarot)
    k = len(f.raw["consumables"]) - 1
    pre = X.snap(f.raw, f.tracker.hist)
    before = [base_of(c) for c in f.raw["hand"]]
    py_step(f.raw, A.UseConsumable(card_index=k, target_indices=tuple(targets)))
    assert X.phase(f.raw) == "selecting_hand"
    rec = f.record(fid, "ranks", f"{tarot} on hand {list(targets)}")
    rec.update(pre=pre, use=[k, list(targets)], base_before=before, base_after=[base_of(c) for c in f.raw["hand"]])
    return rec


def rank_records():
    out = []
    # Strength: +1 rank on up to 2 cards; an Ace wraps to 2, a King becomes an Ace (fixture hands are dealt, so the
    # ranks come from the deal; the prep sets them through 42404f6's own set_base where a wrap is wanted)
    def kings_aces(f):
        from jackdaw.engine.data.enums import Rank
        _set_rank(f.raw["hand"][0], Rank.KING)
        _set_rank(f.raw["hand"][1], Rank.ACE)
        _set_rank(f.raw["hand"][2], Rank.TEN)
    out.append(use_record("rk_strength_king_ace", "c_strength", (0, 1), kings_aces))
    out.append(use_record("rk_strength_ten", "c_strength", (2,), kings_aces))
    out.append(use_record("rk_strength_plain", "c_strength", (3, 4)))
    # Death: the left card becomes a copy of the right one (rank, suit, enhancement)
    def stone_wild(f):
        f.raw["hand"][5].set_ability("m_stone")
        f.raw["hand"][6].set_ability("m_wild")
    out.append(use_record("rk_death", "c_death", (0, 1)))
    out.append(use_record("rk_death_to_stone", "c_death", (4, 5), stone_wild))
    out.append(use_record("rk_death_to_wild", "c_death", (2, 6), stone_wild))
    return out


def lucky_all(i, c):
    c.set_ability("m_lucky")


def specs():
    S = []
    add = lambda fid, fam, note, b: S.append((fid, fam, note, b))  # noqa: E731
    # ---- Glass and Lucky at the Oops bands (low pass: Glass breaks only when certain, normal >= 4)
    add("g54_glass_normal1", "bands", "Glass cards, normal 1", lambda f: f.select()
        .hand(lambda i, c: c.set_ability("m_glass") if i % 2 == 0 else None))
    add("g54_glass_normal4", "bands", "Glass cards, two Oops (normal 4)", lambda f: f.select().joker("j_oops").joker("j_oops")
        .hand(lambda i, c: c.set_ability("m_glass") if i % 2 == 0 else None))
    add("g54_glass_lucky_normal4", "bands", "Glass and Lucky cards, two Oops (normal 4)", lambda f: f.select()
        .joker("j_oops").joker("j_oops")
        .hand(lambda i, c: c.set_ability("m_glass" if i % 2 == 0 else "m_lucky") if i < 6 else None))
    add("g54_glass_lucky_normal8", "bands", "Glass and Lucky cards, three Oops (normal 8)", lambda f: f.select()
        .joker("j_oops").joker("j_oops").joker("j_oops")
        .hand(lambda i, c: c.set_ability("m_glass" if i % 2 == 0 else "m_lucky") if i < 6 else None))
    add("g54_lucky_retrig_normal8", "bands", "Lucky + Red seal + Hack + Sock and Buskin, three Oops (normal 8)",
        lambda f: f.select().joker("j_oops").joker("j_oops").joker("j_oops").joker("j_hack")
        .hand(lambda i, c: (c.set_ability("m_lucky"), c.set_seal("Red") if i % 2 == 0 else None)))
    add("g54_lucky_bull_normal8", "bands", "Lucky + Bull, three Oops (normal 8): the dollar_buffer gate at the low pass",
        lambda f: f.select().joker("j_oops").joker("j_oops").joker("j_oops").joker("j_bull").set(dollars=20)
        .hand(lambda i, c: c.set_ability("m_lucky") if i < 4 else None))
    # ---- joker removal during scoring
    add("e54_ice_cream_melts", "effects", "Ice Cream at 5 chips (melts after the hand)",
        lambda f: f.select().joker("j_ice_cream").extra(-1, {"chips": 5, "chip_mod": 5}))
    add("e54_seltzer_last_use", "effects", "Seltzer with 1 use left", lambda f: f.select().joker("j_selzer").extra(-1, 1))
    add("e54_mr_bones_last_hand", "effects", "Mr. Bones, last hand, round chips at 40% of the blind",
        lambda f: f.select().joker("j_mr_bones").set(hands_left=1)._chips(0.4))
    # ---- card creation and destruction
    add("e54_sixth_sense", "effects", "Sixth Sense, first hand, a 6 in hand",
        lambda f: f.select().joker("j_sixth_sense").hand(lambda i, c: _rank(c, 6) if i == 0 else None))
    add("e54_dna_first_hand", "effects", "DNA, first hand", lambda f: f.select().joker("j_dna"))
    add("e54_8ball_normal4_free", "effects", "8 Ball, two Oops (certain), consumable slots free",
        lambda f: f.select().joker("j_8_ball").joker("j_oops").joker("j_oops")
        .hand(lambda i, c: _rank(c, 8) if i < 3 else None))
    add("e54_8ball_normal4_full", "effects", "8 Ball, two Oops (certain), consumable slots full",
        lambda f: f.select().joker("j_8_ball").joker("j_oops").joker("j_oops").consumable("c_fool").consumable("c_moon")
        .hand(lambda i, c: _rank(c, 8) if i < 3 else None))
    add("e54_vagabond", "effects", "Vagabond, $2", lambda f: f.select().joker("j_vagabond").set(dollars=2))
    # ---- plays that clear the blind: Python's score_hand runs no round end
    add("e54_gros_michel_clear", "effects", "Gros Michel, blind at 1 chip (every play clears)",
        lambda f: f.select().joker("j_gros_michel").set(blind_chips=1))
    add("e54_popcorn_clear", "effects", "Popcorn at 4 mult, blind at 1 chip", lambda f: f.select().joker("j_popcorn")
        .ability(-1, mult=4).set(blind_chips=1))
    # ---- Bull / Bootstraps with in-hand dollar sources
    add("e54_bull_gold_seal", "effects", "Bull + Bootstraps, Gold seals in hand",
        lambda f: f.select().joker("j_bull").joker("j_bootstraps").set(dollars=17)
        .hand(lambda i, c: c.set_seal("Gold") if i < 3 else None))
    # ---- times_played (no scoring reader): cards with a play count
    add("e54_times_played", "effects", "hand cards with times_played 3..10", lambda f: f.select()
        .hand(lambda i, c: setattr(c.base, "times_played", 3 + i)))
    return S


def _set_rank(c, rank):
    """42404f6's own set_base with the card's suit and a new rank (as a Tarot's rank change does)."""
    from jackdaw.engine.card_factory import _card_key
    c.set_base(_card_key(c.base.suit, rank), c.base.suit, rank)


def _rank(c, r):
    from jackdaw.engine.data.enums import Rank
    _set_rank(c, {6: Rank.SIX, 8: Rank.EIGHT}[r])


def _chips(self, share):
    self.raw["chips"] = int(self.raw["blind"].chips * share)
    return self


Fx54._chips = _chips


def fixture_records():
    out = []
    for fid, fam, note, build in specs():
        f = build(Fx54(next(SEEDS)))
        out.append(f.record(fid, fam, note))
    return out


def main():
    outdir = sys.argv[1]
    os.makedirs(outdir, exist_ok=True)
    json.dump(names(), open(os.path.join(outdir, "names54.json"), "w"), indent=0, sort_keys=True)
    for name, rows in (("ranks54", rank_records()), ("fixtures54", fixture_records())):
        with X.gz_writer(os.path.join(outdir, f"{name}.jsonl.gz")) as f:
            for r in rows:
                assert not X.forbidden(r["seed"])
                f.write(json.dumps(r) + "\n")
        for r in rows:
            print(json.dumps({"id": r["id"], "seed": r["seed"], "blind": r["snap"]["blind"]["key"],
                              "hand": [c["front"] + ":" + c["center"] for c in r["snap"]["areas"]["hand"]],
                              "counter_moved": r["counter_moved"]}))


if __name__ == "__main__":
    main()
