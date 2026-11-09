"""Stage 2, `saved` (Mr. Bones) fixtures, the 42404f6 side (py-42404f6, one core); brief ../helper_brief_saved.md.

Each fixture is a fresh run of the run10 recipe env on its own seed (block 770001-770999; no panel or pilot seed,
asserted), built with fixtures_py.Fx's edits and recorded in its format (legacy answers, honest low / high answers with
every ScoreResult field, `saved` included). A few fixtures also take the real play through 42404f6's env (`real`):
the combo, the phase after it, `won`, the jokers left and 42404f6's own last ScoreResult.saved.

42404f6's rule (py:engine/scoring.py:1000-1020; debuffed hand :575-591; jokers.py:2591-2604): the play is the last
hand (the scoring view's hands_left == 0), the round chips with this play stay below the blind, and the first
non-debuffed joker answering the game-over context is Mr. Bones with round chips / blind >= 0.25.

Two-pass fixtures (exact 0.25, the bounds straddle) first record the state at round chips 0, read 42404f6's own
honest answers, then set the round chips from them and record again; no number is guessed.
Usage: saved_py.py OUT.jsonl.gz"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[4] / "tests" / "parity"), str(HERE)]
import exporter as X  # noqa: E402
import fixtures_py as F  # noqa: E402
from jackdaw.engine import card as card_module  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402

SEEDS = iter(range(770001, 771000))
BLIND = 10000                  # divisible by 4: a quarter is 2500 exactly


class FxS(F.Fx):
    """fixtures_py.Fx on this build's seed block."""

    def __init__(self, seed):
        assert 770001 <= seed <= 770999 and not X.forbidden(seed)
        card_module.reset_sort_id_counter()
        self.env = F.make_env(discard_menu=True, actions=F.SIZE)
        self.tracker = X.Tracker()
        self.original = X.hook_wrapper_step(type(self.env), lambda e: self.tracker)
        self.env.reset(seed=seed)
        self.tracker.observe(self.raw)
        self.seed, self.notes = seed, []

    def extra(self, joker_index, value):
        self.raw["jokers"][joker_index].ability["extra"] = value
        return self

    def ability(self, joker_index, **kv):
        self.raw["jokers"][joker_index].ability.update(kv)
        return self

    def chips(self, v):
        self.raw["chips"] = v
        self.notes.append(f"round chips {v}, blind {self.raw['blind'].chips}")
        return self

    def real_play(self, combo):
        """The real play through the env after the record: what 42404f6's game does with this state."""
        type(self.env).step = self.original
        tab = self.env.action_table
        i = next(i for i, a in enumerate(tab) if a.action_type == ActionType.PlayHand and tuple(a.card_target) == tuple(combo))
        jokers_before = [j.center_key for j in self.raw["jokers"]]
        self.env.step(i)
        r = self.raw.get("last_score_result")
        return {"combo": list(combo), "phase": X.phase(self.raw), "won": bool(self.raw.get("won", False)),
                "jokers_before": jokers_before, "jokers_after": [j.center_key for j in self.raw["jokers"]],
                "saved": None if r is None else bool(r.saved), "total": None if r is None else int(r.total)}


def last(f, ratio=None, hands_left=1, blind=BLIND):
    f.set(hands_left=hands_left, blind_chips=blind)
    if ratio is not None:
        f.chips(int(blind * ratio))
    return f


def bones(f, **kw):
    return f.joker("j_mr_bones", **kw)


def record(fid, note, build, real=None):
    f = build(FxS(next(SEEDS)))
    rec = f.record(fid, "saved", note)
    if real is not None:
        rec["real"] = f.real_play(real)
    return rec


def two_pass(fid, note, build, pick):
    """Record at round chips 0, then `pick(honest_combos)` gives the round chips for the real fixture (same seed)."""
    seed = next(SEEDS)
    f0 = build(FxS(seed))
    f0.chips(0)
    probe = f0.record(fid + "_probe", "saved", note)
    chips, why = pick(probe["honest"]["combos"])
    f = build(FxS(seed))
    f.chips(chips)
    f.notes.append(why)
    return f.record(fid, "saved", note)


def exact_pick(combos):
    """Round chips so that the first combo with a positive total lands exactly on a quarter of the blind."""
    cb = next(c for c in combos if int(c["low"]["total"]) > 0)
    t = int(cb["low"]["total"])
    return BLIND // 4 - t, f"combo {cb['view_combo']} total {t}: round chips + total = {BLIND // 4} exactly"


def straddle_pick(combos):
    """Round chips so that a chance combo's high reaches a quarter of the blind exactly and its low stays below."""
    cb = max((c for c in combos if int(c["high"]["total"]) > int(c["low"]["total"])),
             key=lambda c: int(c["high"]["total"]) - int(c["low"]["total"]))
    lo, hi = int(cb["low"]["total"]), int(cb["high"]["total"])
    return BLIND // 4 - hi, f"combo {cb['view_combo']} low {lo} high {hi}: high on the quarter, low below"


def lucky_all(i, c):
    c.set_ability("m_lucky")


def records():
    out = []
    # 1. last hand, ratio >= 0.25
    out.append(record("sv01_last_ratio40", "Mr. Bones, last hand, round chips 40% of the blind",
                      lambda f: last(bones(f.select()), 0.4)))
    # 2. last hand, ratio < 0.25
    out.append(record("sv02_last_ratio10", "Mr. Bones, last hand, round chips 10% of the blind",
                      lambda f: last(bones(f.select()), 0.1)))
    # 3. exactly 0.25: a debuffed hand (total 0) at chips = blind / 4, and a scored hand landing on it
    out.append(record("sv03_psychic_exact", "Mr. Bones under The Psychic, last hand, round chips exactly 25%",
                      lambda f: last(bones(f.boss("bl_psychic").select()), 0.25)))
    out.append(record("sv03_psychic_below", "Mr. Bones under The Psychic, last hand, round chips 25% minus 1",
                      lambda f: last(bones(f.boss("bl_psychic").select())).chips(BLIND // 4 - 1)))
    out.append(two_pass("sv03_scored_exact", "Mr. Bones, last hand, one combo lands exactly on 25%",
                        lambda f: last(bones(f.select())), exact_pick))
    # 4. not the last hand
    out.append(record("sv04_not_last", "Mr. Bones, two hands left, round chips 40%",
                      lambda f: last(bones(f.select()), 0.4, hands_left=2)))
    # 5. debuffed hand on the last hand (The Psychic: fewer than 5 cards; The Eye: a repeated hand type)
    out.append(record("sv05_psychic_above", "Mr. Bones under The Psychic, last hand, round chips 40%",
                      lambda f: last(bones(f.boss("bl_psychic").select()), 0.4)))
    out.append(record("sv05_psychic_below", "Mr. Bones under The Psychic, last hand, round chips 10%",
                      lambda f: last(bones(f.boss("bl_psychic").select()), 0.1)))
    out.append(record("sv05_eye_above", "Mr. Bones under The Eye after one High Card play, last hand, round chips 40%",
                      lambda f: last(bones(f.boss("bl_eye").select().play((0,))), 0.4)))
    out.append(record("sv05_eye_below", "Mr. Bones under The Eye after one High Card play, last hand, round chips 10%",
                      lambda f: last(bones(f.boss("bl_eye").select().play((0,))), 0.1)))
    # 6. Mr. Bones debuffed (owner's case): Crimson Heart picks the only joker; ratio 50%, blind not beaten
    out.append(record("sv06_crimson_bones_debuffed", "Crimson Heart debuffs Mr. Bones (the only joker), last hand, 50%",
                      lambda f: last(bones(f.boss("bl_final_heart", ante=8)).select(), 0.5), real=(0,)))

    def control(f):
        last(bones(f.boss("bl_final_heart", ante=8)).select(), 0.5)
        for j in f.raw["jokers"]:
            j.debuff = False
        f.notes.append("Mr. Bones' debuff cleared by hand (the control)")
        return f
    out.append(record("sv06_crimson_bones_control", "the same with Mr. Bones' debuff cleared, last hand, 50%", control,
                      real=(0,)))
    out.append(record("sv06_hand_debuffed", "Mr. Bones debuffed by hand (Small Blind), last hand, 50%",
                      lambda f: last(bones(f.select(), debuff=True), 0.5), real=(0,)))
    out.append(record("sv06_hand_control", "Mr. Bones not debuffed (Small Blind), last hand, 50%",
                      lambda f: last(bones(f.select()), 0.5), real=(0,)))
    # 7. plays that clear the blind (last hand, round chips 95% of a 1000 blind: some combos clear, some do not)
    out.append(record("sv07_clears", "Mr. Bones, last hand, round chips 950 of 1000",
                      lambda f: last(bones(f.select()), 0.95, blind=1000)))
    # 8. low and high straddling 0.25 (Misprint; Lucky cards)
    out.append(two_pass("sv08_misprint_straddle", "Mr. Bones + Misprint, last hand, high on 25%, low below",
                        lambda f: last(bones(f.select()).joker("j_misprint")), straddle_pick))
    out.append(two_pass("sv08_lucky_straddle", "Mr. Bones, Lucky cards, last hand, high on 25%, low below",
                        lambda f: last(bones(f.select()).hand(lucky_all)), straddle_pick))
    # probes: a save runs Rust's round end; jokers and held cards that act there
    out.append(record("sv10_bones_gros_michel", "Mr. Bones + Gros Michel, last hand, 40% (round-end extinction roll)",
                      lambda f: last(bones(f.select()).joker("j_gros_michel"), 0.4)))
    def gros_certain(f):
        last(bones(f.select()).joker("j_gros_michel"), 0.4)
        f.raw["jokers"][-1].ability["extra"]["odds"] = 1
        f.notes.append("Gros Michel odds 1 (the round-end extinction roll is certain)")
        return f
    out.append(record("sv10_bones_gros_michel_certain", "Mr. Bones + Gros Michel at odds 1, last hand, 40%",
                      gros_certain))
    out.append(record("sv10_bones_blue_seal", "Mr. Bones, Blue seals on hand cards, last hand, 40%",
                      lambda f: last(bones(f.select()).hand(lambda i, c: c.set_seal("Blue")), 0.4)))
    out.append(record("sv10_bones_popcorn", "Mr. Bones + Popcorn, last hand, 40%",
                      lambda f: last(bones(f.select()).joker("j_popcorn"), 0.4)))
    # last-hand readers (Acrobat x3, Dusk's retrigger): the effect clone must stay on the last hand (council r1)
    out.append(record("sv11_bones_acrobat", "Mr. Bones + Acrobat, last hand, 40%",
                      lambda f: last(bones(f.select()).joker("j_acrobat"), 0.4)))
    # follow-up 1 (council r1), seeds 770023 on: Dusk; round-end jokers; scoring-time effects on a saved last hand
    out.append(record("sv12_bones_dusk", "Mr. Bones + Dusk, last hand, 40%",
                      lambda f: last(bones(f.select()).joker("j_dusk"), 0.4)))
    out.append(record("sv12_bones_dusk_glass", "Mr. Bones + Dusk, Glass cards, two Oops (breaks certain), last hand, 40%",
                      lambda f: last(bones(f.select()).joker("j_dusk").joker("j_oops").joker("j_oops")
                                     .hand(lambda i, c: c.set_ability("m_glass") if i % 2 == 0 else None), 0.4)))
    out.append(record("sv13_bones_turtle_bean", "Mr. Bones + Turtle Bean, last hand, 40% (round-end h_size decay)",
                      lambda f: last(bones(f.select()).joker("j_turtle_bean"), 0.4)))
    out.append(record("sv13_bones_all_round_end", "Mr. Bones + Gros Michel (odds 1) + Popcorn + Turtle Bean, Blue seals",
                      lambda f: gros_odds1(last(bones(f.select()).joker("j_gros_michel").joker("j_popcorn")
                                                .joker("j_turtle_bean").hand(lambda i, c: c.set_seal("Blue")), 0.4))))
    out.append(record("sv14_bones_ice_cream", "Mr. Bones + Ice Cream at 5 chips (melts), last hand, 40%",
                      lambda f: last(bones(f.select()).joker("j_ice_cream").extra(-1, {"chips": 5, "chip_mod": 5}), 0.4)))
    out.append(record("sv14_bones_seltzer", "Mr. Bones + Seltzer with 1 use left, last hand, 40%",
                      lambda f: last(bones(f.select()).joker("j_selzer").extra(-1, 1), 0.4)))
    out.append(record("sv14_bones_sixth_sense", "Mr. Bones + Sixth Sense, first and last hand, a 6 in hand, 40%",
                      lambda f: last(bones(f.select()).joker("j_sixth_sense")
                                     .hand(lambda i, c: F_rank6(c) if i == 0 else None), 0.4)))
    out.append(record("sv14_bones_dna", "Mr. Bones + DNA, first and last hand, 40%",
                      lambda f: last(bones(f.select()).joker("j_dna"), 0.4)))
    out.append(record("sv14_bones_8ball", "Mr. Bones + 8 Ball + two Oops (certain), 8s in hand, last hand, 40%",
                      lambda f: last(bones(f.select()).joker("j_8_ball").joker("j_oops").joker("j_oops")
                                     .hand(lambda i, c: F_rank8(c) if i < 3 else None), 0.4)))
    out.append(record("sv14_bones_before_ice_cream", "Mr. Bones left of Ice Cream (melts), last hand, 40%: removal order",
                      lambda f: last(bones(f.select()).joker("j_ice_cream").extra(-1, {"chips": 5, "chip_mod": 5}), 0.4)))
    out.append(record("sv14_ice_cream_before_bones", "Ice Cream (melts) left of Mr. Bones, last hand, 40%: removal order",
                      lambda f: last(bones(f.select().joker("j_ice_cream").extra(-1, {"chips": 5, "chip_mod": 5})), 0.4)))
    # round-end self-destructions due this round: Popcorn at 4 mult (4 - 4 = 0), Turtle Bean at h_size 1
    out.append(record("sv15_bones_popcorn_last", "Mr. Bones + Popcorn at 4 mult (destroyed at this round end), 40%",
                      lambda f: last(bones(f.select()).joker("j_popcorn").ability(-1, mult=4), 0.4)))
    out.append(record("sv15_bones_turtle_last", "Mr. Bones + Turtle Bean at h_size 1 (destroyed at this round end), 40%",
                      lambda f: last(bones(f.select()).joker("j_turtle_bean").extra(-1, {"h_size": 1, "h_mod": 1}), 0.4)))
    # follow-up 1, issue 9a (seeds 770036 on): the play empties the hand, the deck is empty, hands are left
    out.append(empty_record("sv16_empty_bones", "Mr. Bones, deck empty, 5-card hand played whole, 3 hands left, 40%",
                            True))
    out.append(empty_record("sv16_empty_no_bones", "no joker, deck empty, 5-card hand played whole, 3 hands left, 40%",
                            False))
    return out


def empty_build(f, with_bones):
    f.select()
    if with_bones:
        bones(f)
    raw = f.raw
    raw.setdefault("discard_pile", []).extend(raw["deck"])
    raw["deck"].clear()
    raw["discard_pile"].extend(raw["hand"][5:])
    del raw["hand"][5:]
    f.notes.append("deck moved to the discard pile, hand cut to 5 (rest to the discard pile)")
    return last(f, 0.4, hands_left=3)


def empty_record(fid, note, with_bones):
    """Record, then 42404f6's honest preview of the whole-hand combo (not always a structural combo), then the real
    play of the whole hand through the env."""
    import honest_view as hv
    from hand_features import PLAYING_PHASE  # noqa: F401
    from pure_score import Scorer
    f = empty_build(FxS(next(SEEDS)), with_bones)
    rec = f.record(fid, "saved", note)
    raw = f.raw
    with X.Guard(raw):
        view, visible = hv.player_view(raw)
        gs = hv.honest_scoring_view(view)
        combo = tuple(range(len(view["hand"])))
        lo, hi = Scorer(gs, view["hand"]).bounds(combo)
        rec["whole_hand"] = {"view_combo": list(combo), "low": X.score_json(lo, view["hand"], gs.get("jokers") or []),
                             "high": X.score_json(hi, view["hand"], gs.get("jokers") or [])}
    rec["real"] = f.real_play(combo)
    rec["real"].update(hand_after=len(raw["hand"]), deck_after=len(raw["deck"]),
                       hands_left_after=raw["current_round"]["hands_left"], chips_after=raw.get("chips"))
    return rec


def gros_odds1(f):
    for j in f.raw["jokers"]:
        if j.center_key == "j_gros_michel":
            j.ability["extra"]["odds"] = 1
    f.notes.append("Gros Michel odds 1")
    return f


def F_rank6(c):
    _set_rank(c, 6)


def F_rank8(c):
    _set_rank(c, 8)


def _set_rank(c, r):
    from jackdaw.engine.card_factory import _card_key
    from jackdaw.engine.data.enums import Rank
    rank = {6: Rank.SIX, 8: Rank.EIGHT}[r]
    c.set_base(_card_key(c.base.suit, rank), c.base.suit, rank)


def main():
    rows = records()
    with X.gz_writer(sys.argv[1]) as fh:
        for r in rows:
            assert not X.forbidden(r["seed"])
            fh.write(json.dumps(r) + "\n")
    for r in rows:
        low = [c["low"]["saved"] for c in r["honest"]["combos"]] if r["honest"] else []
        high = [c["high"]["saved"] for c in r["honest"]["combos"]] if r["honest"] else []
        leg = [c["score"]["saved"] for c in r["legacy"]["combos"]] if r["legacy"] else []
        print(json.dumps({"id": r["id"], "seed": r["seed"], "blind": r["snap"]["blind"]["key"], "notes": r["notes"],
                          "debuffed": r["debuffed_jokers"], "legacy_saved": sum(leg), "low_saved": sum(low),
                          "high_saved": sum(high), "combos": len(low), "real": r.get("real")}))


if __name__ == "__main__":
    main()
