"""Stage 2 step 7 on jackdaw 0.2.3 (py-rust023): 42404f6's test_honest_view.py behaviour tests, ported. The real
score always falls inside the bounds and deterministic plays are predicted exactly (hands left as the engine sees it,
Acrobat on the final hand, The Tooth before Bootstraps), and no property of a face-down card reaches the observation.
Game seeds 757401-757599 (the originals used panel seeds). State edits through test_rs_feat_support."""
from __future__ import annotations

import copy

import numpy as np

import test_rs_feat_support as F

rs, bw = F.rs, F.bw
from hand_features import HandSummaryWrapper  # noqa: E402
from honest_view import N_HONEST, score_bounds  # noqa: E402
from jackdaw.core import GameBuilder  # noqa: E402

JOKER_SETS = [["j_misprint"], ["j_bloodstone"], ["j_space"], ["j_acrobat"], ["j_dusk"], ["j_8_ball", "j_business"],
              ["j_reserved_parking", "j_glass"], ["j_misprint", "j_bloodstone", "j_space"], ["j_acrobat", "j_misprint"],
              ["j_dusk", "j_bloodstone"], []]


def _honest_env(seed: int, prefix: str = "BOUND"):
    env = HandSummaryWrapper(bw.RunWrapper(bw.make_base_env(seed_prefix=prefix)), scored_menu=True, honest=True)
    env.reset(seed=seed)
    return env, F.to_hand(env)


def _rig(d: dict, k: int) -> None:
    F.set_jokers(d, JOKER_SETS[k % len(JOKER_SETS)])
    d["game"]["probabilities_normal"] = float(2 ** (k % 4))             # 0-3 copies of Oops! All 6s
    for i, c in enumerate(d["areas"]["hand"]):
        if (i + k) % 3 == 0:
            F.enhance(c, "m_lucky")
        elif (i + k) % 5 == 0:
            F.enhance(c, "m_glass")


def test_engine_score_is_always_inside_the_bounds_and_exact_when_nothing_is_random():
    checks = random_plays = exact = 0
    for k in range(120):
        env, _ = _honest_env(757401 + k)
        F.edit_live(env, lambda d, k=k: _rig(d, k))
        while env.cache.phase == "selecting_hand" and env.cache.game.hands_left > 0:
            _, combos = score_bounds(env.cache, env.cache.phase)
            combo, low, high, _ = max(combos, key=lambda t: (t[2] if k % 2 else t[1]))
            actual = F.play(env, combo)
            checks += 1
            assert low <= actual <= high, (k, combo, low, actual, high, JOKER_SETS[k % len(JOKER_SETS)])
            if low == high:
                exact += 1
                assert actual == low
            else:
                random_plays += 1
    assert checks >= 150 and random_plays >= 40 and exact >= 40, (checks, random_plays, exact)


def test_acrobat_on_the_final_hand_is_predicted_exactly():
    env, _ = _honest_env(757407)
    F.edit_live(env, lambda d: (F.set_jokers(d, ["j_acrobat"]), d["current_round"].__setitem__("hands_left", 1)))
    assert env.cache.game.hands_left == 1
    _, combos = score_bounds(env.cache, env.cache.phase)
    combo, low, high, _ = max(combos, key=lambda t: t[1])
    assert low == high == F.play(env, combo)


def _variants(card: dict, donor: dict):
    """The face-down card changed in every property a player cannot see (its sort id kept: Rust refuses two cards
    with one id, where 42404f6's test deep-copied a deck card into the hand)."""
    other = copy.deepcopy(card)
    for k in ("base", "front"):
        other[k] = copy.deepcopy(donor[k])
    yield "rank and suit", other
    for name, change in (("enhancement", lambda c: F.enhance(c, "m_steel")),
                         ("edition", lambda c: c.__setitem__("edition", {"polychrome": True, "x_mult": 1.5, "type": "polychrome"})),
                         ("seal", lambda c: c.__setitem__("seal", "Red"))):
        c = copy.deepcopy(card)
        change(c)
        yield name, c


def test_a_face_down_cards_properties_never_reach_the_observation():
    leaks: dict[str, set[str]] = {}
    n = 0
    for seed in (757501, 757502, 757503, 757504):
        env, _ = _honest_env(seed, "SWAP")

        def hide(d):
            F.set_jokers(d, ["j_steel_joker", "j_baron"])         # read held cards and the deck tally
            for pos in (0, 3):
                d["areas"]["hand"][pos]["facing"] = "back"
        ref = F.edit_live(env, hide)
        assert ref["hand_summary"].shape == (N_HONEST,) and ref["hand_summary"][60] == 2 / 8
        hidden_slots = np.flatnonzero(ref["menu_hidden"])
        assert len(hidden_slots) > 0 and not ref["menu"][hidden_slots].any() and not ref["menu_high"][hidden_slots].any()
        base = env.cache.game.to_dict()
        for donor in base["areas"]["deck"][:6]:
            for name, variant in _variants(base["areas"]["hand"][0], donor):
                def swap(d, variant=variant):
                    d["areas"]["hand"][0] = copy.deepcopy(variant)
                got = F.edit_live(env, swap)
                F.edit_live(env, lambda d: d.update(copy.deepcopy(base)))
                n += 1
                for key in ref:
                    if not np.array_equal(ref[key], got[key]):
                        leaks.setdefault(key, set()).add(name)
    assert n == 4 * 6 * 4
    assert not leaks, leaks


def test_the_tooth_takes_its_money_before_bootstraps_reads_it():
    """The Tooth charges $1 per played card before scoring, so Bootstraps (+2 mult per $5) sees the lower balance."""
    for seed in (757511, 757512, 757513):
        env = HandSummaryWrapper(bw.RunWrapper(bw.make_base_env(seed_prefix="TOOTH")), scored_menu=True, honest=True)
        env.reset(seed=seed)
        game = GameBuilder(seed=f"TOOTH{seed}").boss("bl_tooth").joker("j_bootstraps").money(12).select_blind().build()
        F.install(env, game)
        assert env.cache.game.blind.key == "bl_tooth" and int(env.cache.game.dollars) == 12
        _, combos = score_bounds(env.cache, env.cache.phase)
        combo, low, high, _ = max(combos, key=lambda t: (len(t[0]), t[1]))
        assert len(combo) == 5
        assert low == high == F.play(env, combo), seed


def test_tooth_control_without_the_charge_the_prediction_is_higher():
    """Control: the legacy view (no charge before scoring) predicts a higher Bootstraps total on the same board."""
    game = GameBuilder(seed="TOOTH757511").boss("bl_tooth").joker("j_bootstraps").money(12).select_blind().build()
    honest, legacy = rs.Scorer(game, view="honest"), rs.Scorer(game, view="legacy")
    combo = tuple(range(5))
    assert legacy.total(combo) > honest.bounds(combo, {"dollars": 7, "money": 7})[0].total
