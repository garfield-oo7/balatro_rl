"""Hypothetical scoring (scripts/pure_score.py) must never write to the live game, must give the
same numbers the fixed scorer of commit 62577d8 gave (the run05r / run06 models were trained on
them), and the game must be identical with and without the hand summary (notebook entry 19)."""
from __future__ import annotations

import pytest  # noqa: E402

pytest.importorskip("jackdaw.engine.card", reason="needs the retired Python engine (jackdaw 42404f6/ca0c061); "
                    "rebuild recipe: notes/decisions/disk/python_engine/README.md")

import os
import subprocess
import sys
from collections import Counter
from enum import Enum
from itertools import combinations
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402
from hand_features import HandSummaryWrapper  # noqa: E402
from jackdaw.engine.blind import Blind  # noqa: E402
from jackdaw.engine.card import Card  # noqa: E402
from jackdaw.engine.card_factory import create_joker  # noqa: E402
from jackdaw.engine.hand_levels import HandLevels  # noqa: E402
from jackdaw.engine.rng import PseudoRandom  # noqa: E402
from jackdaw.engine.scoring import ScoreResult  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402
from pure_score import ScoreGuardError, score_guard, scoring_view, set_guard  # noqa: E402

sys.path.insert(0, str(ROOT / "tests"))
from golden import golden_path, require  # noqa: E402

GOLDEN = golden_path("legacy")     # e66de78/: recorded with commit 8c3d3c4's scorer; ca0c061/: recorded 2026-10-16 after the upgrade

# Jokers that write during scoring (Midas Mask, Vampire, Space, Supernova, Hiker, Square, Ice
# Cream, Popcorn, Obelisk, Card Sharp), draw from the rng (Misprint, Bloodstone, 8 Ball, Business
# Card, Reserved Parking, Space), create cards (DNA, 8 Ball, Sixth Sense), change detection (Four
# Fingers, Shortcut, Smeared, Pareidolia, Splash) or read the snapshot (Acrobat, Matador).
JOKER_POOL = ["j_midas_mask", "j_vampire", "j_space", "j_supernova", "j_hiker", "j_misprint", "j_dna",
              "j_8_ball", "j_bloodstone", "j_lucky_cat", "j_glass", "j_ice_cream", "j_popcorn", "j_square",
              "j_obelisk", "j_card_sharp", "j_matador", "j_acrobat", "j_splash", "j_sixth_sense",
              "j_business", "j_reserved_parking", "j_raised_fist", "j_smeared", "j_four_fingers",
              "j_shortcut", "j_pareidolia", "j_baron", "j_steel_joker", "j_scholar"]
ENHANCEMENTS = {0: "m_lucky", 3: "m_glass", 5: "m_steel", 8: "m_gold", 11: "m_mult", 13: "m_bonus", 17: "m_wild"}
BOSSES = ["bl_arm", "bl_flint", "bl_psychic", "bl_eye", "bl_mouth", "bl_ox", "bl_hook", "bl_club", "bl_wall"]


def jokers_for(seed_index: int, k: int = 3) -> list[str]:
    return [JOKER_POOL[(seed_index * k + j) % len(JOKER_POOL)] for j in range(k)]


def inject(raw: dict, seed_index: int) -> None:
    """Give a fresh run jokers and enhanced, sealed, editioned deck cards (deterministic per seed)."""
    raw["jokers"] = [create_joker(key) for key in jokers_for(seed_index)]
    for i, c in enumerate(raw.get("deck") or []):
        enh = ENHANCEMENTS.get(i % 19)
        if enh:
            c.set_ability(enh)
        if i % 23 == 2:
            c.set_seal("Red")
        if i % 29 == 4:
            c.set_edition({"foil": True})


def golden_walk(seeds: int = 120, steps: int = 200, record=None, env_factory=None):
    """Random legal actions on panel seeds with injected jokers; `record(seed, step, env, obs)` per step."""
    rng = np.random.default_rng(2026)
    for k in range(seeds):
        env = env_factory() if env_factory else HandSummaryWrapper(RunWrapper(make_base_env(seed_prefix="GOLD")), scored_menu=True)
        obs, _ = env.reset(seed=100_000 + k)
        inject(env.raw_state, k)
        for step in range(steps):
            a = int(rng.choice(np.flatnonzero(env.action_masks())))
            obs, _, term, trunc, _ = env.step(a)
            if record is not None:
                record(100_000 + k, step, env, obs)
            if term or trunc:
                break


def collect_obs(seeds: int = 120, steps: int = 200) -> dict[str, np.ndarray]:
    seed_l, step_l, hs, menu = [], [], [], []

    def rec(seed, step, env, obs):
        seed_l.append(seed); step_l.append(step); hs.append(obs["hand_summary"].copy()); menu.append(obs["menu"].copy())
    golden_walk(seeds, steps, rec)
    return {"seed": np.array(seed_l), "step": np.array(step_l), "hand_summary": np.stack(hs), "menu": np.stack(menu)}


def test_legacy_observations_are_bit_identical_to_the_fixture():
    """The legacy observation (run05r, run06) frozen per jackdaw version. e66de78's fixture was
    recorded with commit 8c3d3c4's hand_features.score_cards (deepcopy per call), so passing there
    also proves pure_score gives the numbers run05r and run06 were trained on."""
    gold = np.load(require(GOLDEN))
    now = collect_obs(int(gold["seeds"]), int(gold["steps"]))
    assert now["seed"].tolist() == gold["seed"].tolist() and now["step"].tolist() == gold["step"].tolist()
    n_scored = int((gold["menu"].sum(axis=1) > 0).sum())
    assert n_scored >= 800, n_scored                      # the walk reaches many hand-play states
    assert now["hand_summary"].tobytes() == gold["hand_summary"].tobytes()
    assert now["menu"].tobytes() == gold["menu"].tobytes()


# --- helpers ---------------------------------------------------------------------------------
def _table(env) -> list:
    return env.action_table if hasattr(env, "action_table") else env.env._action_table  # noqa: SLF001


def _to_hand(env):
    return env.step(next(i for i, a in enumerate(_table(env)) if a.action_type == ActionType.SelectBlind))


def _enhance(cards: list) -> None:
    for i, c in enumerate(cards):
        enh = ("m_lucky", "m_glass", "m_steel", "m_gold", "m_mult", "c_base", "m_bonus", "m_wild")[i % 8]
        if enh != "c_base":
            c.set_ability(enh)
        if i % 3 == 1:
            c.set_seal(("Red", "Gold", "Blue")[i % 3])
        if i % 4 == 2:
            c.set_edition({"holo": True})


def signature(x, _depth: int = 0):
    """Plain-data view of a game state for equality: every field of every object reachable, minus
    card sort ids (a process-wide counter, so they differ between two env instances)."""
    if _depth > 40:
        return "<deep>"
    if isinstance(x, Enum):
        return x.value
    if isinstance(x, (str, int, float, bool, bytes)) or x is None:
        return x
    if isinstance(x, dict):
        return {str(k): signature(v, _depth + 1) for k, v in x.items() if k != "sort_id"}
    if isinstance(x, (list, tuple, set, frozenset)):
        return [signature(v, _depth + 1) for v in x]
    if isinstance(x, Card):
        return {k: signature(v, _depth + 1) for k, v in vars(x).items() if k != "sort_id"}
    if isinstance(x, HandLevels):
        return {ht.value: signature(vars(h), _depth + 1) for ht, h in x._hands.items()}  # noqa: SLF001
    if isinstance(x, PseudoRandom):
        return dict(x.state)
    if isinstance(x, ScoreResult):
        return {"total": x.total, "hand_type": x.hand_type, "chips": x.chips, "mult": x.mult}
    if hasattr(x, "__dict__"):
        return {k: signature(v, _depth + 1) for k, v in vars(x).items()}
    return repr(x)


def _changed(a: dict, b: dict) -> list[str]:
    return [k for k in a if a[k] != b.get(k)] + [k for k in b if k not in a]


# --- the guard -------------------------------------------------------------------------------
def test_guard_is_clean_for_writing_jokers_bosses_and_enhanced_cards():
    """Every joker in the pool, each boss that writes during scoring, and lucky / glass / steel /
    gold / sealed / holo cards in hand: scoring through the wrapper's own path and the exhaustive
    diagnostic path leaves the guard quiet, and a full-state signature is equal afterwards."""
    from diagnose_hand_play import score_combo
    from hand_features import compute_features, compute_menu, score_structural
    prev = set_guard(True)
    try:
        chunks = [JOKER_POOL[i:i + 6] for i in range(0, len(JOKER_POOL), 6)]
        for k, boss in enumerate(BOSSES):
            env = HandSummaryWrapper(RunWrapper(make_base_env(seed_prefix="GUARD")), scored_menu=True)
            env.reset(seed=100_010 + k)
            _to_hand(env)
            raw = env.raw_state
            raw["jokers"] = [create_joker(key) for key in chunks[k % len(chunks)]]
            _enhance(raw["hand"])
            raw["blind"] = Blind.create(boss, ante=1)
            before = signature(raw)
            for _ in range(2):
                sc = score_structural(raw, env._phase())  # noqa: SLF001
                assert sc and len(sc[1]) >= 2
                compute_features(raw, env._phase(), sc)  # noqa: SLF001
                compute_menu(env.action_table, sc)
            view = scoring_view(raw)                                  # live objects, exhaustive combos
            hand_n = len(raw["hand"])
            for combo in [c for n in (1, 2, 5) for c in combinations(range(hand_n), n)][:60]:
                score_combo(view, combo)
            after = signature(raw)
            assert after == before, (boss, _changed(before, after))
    finally:
        set_guard(prev)


def test_guard_fires_when_the_scorer_sees_live_objects():
    from jackdaw.engine.scoring import score_hand
    env = HandSummaryWrapper(RunWrapper(make_base_env(seed_prefix="GUARD")), scored_menu=True)
    env.reset(seed=100_020)
    _to_hand(env)
    raw = env.raw_state
    raw["jokers"] = [create_joker("j_supernova"), create_joker("j_midas_mask")]
    view = scoring_view(raw)
    hand = raw["hand"]
    with pytest.raises(ScoreGuardError) as e:
        with score_guard(view):                                       # the bug of entry 19, verbatim
            score_hand(played_cards=hand[:5], held_cards=hand[5:], jokers=view["jokers"], hand_levels=view["hand_levels"],
                       blind=view["blind"], rng=view["rng"], game_state=dict(view), blind_chips=view["blind"].chips)
    assert "hand_levels" in str(e.value)
    # the environment variable is the switch for training and smoke runs
    out = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import pure_score; print(pure_score.guard_enabled())",
                          str(ROOT / "scripts")], capture_output=True, text=True, env={**os.environ, "BALATRO_SCORE_GUARD": "1"}, check=True)
    assert out.stdout.strip() == "True"


# --- lockstep with jokers --------------------------------------------------------------------
def _greedy_action(env) -> int:
    """Play the best structural combo in hand play (masks respected), else the first legal
    non-idle action. Decided from the env's own state, which must be identical in both envs."""
    from diagnose_hand_play import prepare_state, score_combo
    from hand_features import structural_combos
    mask, table, raw = env.action_masks(), _table(env), env.raw_state
    plays = {tuple(fa.card_target): i for i, fa in enumerate(table) if fa.action_type == ActionType.PlayHand and mask[i]}
    if plays:
        gs = prepare_state(raw)
        best = max((c for c in structural_combos(raw["hand"]) if c in plays), key=lambda c: (score_combo(gs, c), c), default=None)
        if best is not None:
            return plays[best]
    return int(np.flatnonzero(mask)[0])


def test_game_is_identical_with_and_without_the_summary_under_jokers():
    """Lockstep (entry 19): the same actions in a bare env and a HandSummaryWrapper env, jokers that
    write during scoring held from the start, greedy play so blinds fall and shops and bosses are
    reached; the full state signature (cards, hand levels with play counts, jokers, blind, rng
    streams, dollars, chips, phase) is equal after every step. The guard is on throughout."""
    prev = set_guard(True)
    try:
        decisions, plays = 0, 0
        for k in range(6):
            bare = RunWrapper(make_base_env(seed_prefix="LOCK"))
            wrapped = HandSummaryWrapper(RunWrapper(make_base_env(seed_prefix="LOCK")), scored_menu=True)
            for env in (bare, wrapped):
                env.reset(seed=100_030 + k)
                env.raw_state["jokers"] = [create_joker(key) for key in jokers_for(k, 4)]
                _enhance(env.raw_state["deck"][:16])
            assert signature(bare.raw_state) == signature(wrapped.raw_state)
            for _ in range(300):
                a = _greedy_action(bare)
                assert a == _greedy_action(wrapped)
                outs = [bare.step(a), wrapped.step(a)]
                decisions += 1
                sb, sw = signature(bare.raw_state), signature(wrapped.raw_state)
                assert sb == sw, (k, _changed(sb, sw))
                assert outs[0][1] == outs[1][1] and outs[0][2:4] == outs[1][2:4]
                if outs[0][2] or outs[0][3]:
                    break
            plays += int(bare.raw_state["hands_played"])
        assert decisions >= 150 and plays >= 30, (decisions, plays)
    finally:
        set_guard(prev)


# --- the score check -------------------------------------------------------------------------
def test_score_check_counts_played_combos_and_explains_every_mismatch():
    """Half the hand plays take the menu's argmax (a scored combo), the rest are random; every
    mismatch between the summary's score and the engine's must have a known reason."""
    rng = np.random.default_rng(19)
    totals, lasts = Counter(), []
    for k in range(60):
        env = HandSummaryWrapper(RunWrapper(make_base_env(seed_prefix="GOLD")), scored_menu=True)
        obs, _ = env.reset(seed=100_000 + k)
        inject(env.raw_state, k)
        for _ in range(200):
            mask = env.action_masks()
            a = int(np.argmax(obs["menu"])) if obs["menu"].any() and rng.random() < 0.5 else int(rng.choice(np.flatnonzero(mask)))
            obs, _, term, trunc, info = env.step(a)
            if "score/last" in info and info["score/last"][0] != info["score/last"][1]:
                lasts.append((100_000 + k, jokers_for(k), info["score/last"]))
            if term or trunc:
                break
        totals.update(env.score_check)
    assert totals["checks"] >= 100, totals
    assert totals["matches"] >= 0.8 * totals["checks"], (totals, lasts)
    assert totals["mismatch_unexplained"] == 0, (totals, lasts)


def test_score_check_lands_in_info_and_not_in_the_observation():
    env = HandSummaryWrapper(RunWrapper(make_base_env(seed_prefix="GOLD")), scored_menu=True)
    env.reset(seed=100_001)
    obs, *_ = _to_hand(env)
    obs, _, _, _, info = env.step(int(np.argmax(obs["menu"])))         # a scored slot
    assert info["score/checks"] == 1 and info["score/matches"] == 1, info["score/last"]
    assert set(obs) == set(env.observation_space.spaces)
    assert env.score_check["checks"] == 1


if __name__ == "__main__":                                 # record the fixture for the installed jackdaw (tests/golden.py)
    seeds, steps = 120, 200
    out = collect_obs(seeds, steps)
    GOLDEN.parent.mkdir(exist_ok=True)
    np.savez_compressed(GOLDEN, seeds=seeds, steps=steps, **out)
    print(f"wrote {GOLDEN}: {len(out['seed'])} steps, {(out['menu'].sum(axis=1) > 0).sum()} with a scored menu")


def _misprint_predictions(mode: str, seeds=range(100000, 100020)) -> list[tuple[int, int]]:
    """(predicted, actual) for the best structural combo with Misprint held, under rng `mode`."""
    import pure_score
    from hand_features import score_structural
    prev = pure_score.set_rng_mode(mode)
    out = []
    try:
        for seed in seeds:
            env = HandSummaryWrapper(RunWrapper(make_base_env(seed_prefix="PEEK")), scored_menu=True)
            env.reset(seed=seed)
            env.step(next(i for i, a in enumerate(env.action_table) if a.action_type == ActionType.SelectBlind))
            env.raw_state["jokers"] = [create_joker("j_misprint")]
            _, scored = score_structural(env.raw_state, env._phase())  # noqa: SLF001
            combo, predicted, _ = max(scored, key=lambda t: t[1])
            a = next(i for i, fa in enumerate(env.action_table)
                     if fa.action_type == ActionType.PlayHand and tuple(fa.card_target) == combo)
            env.step(a)
            out.append((predicted, int(env.raw_state["last_score_result"].total)))
    finally:
        pure_score.set_rng_mode(prev)
    return out


def test_copy_mode_sees_the_roll_and_independent_mode_does_not():
    """Entry 20: copying the game's rng puts the real Misprint roll into the prediction. The
    independent rng (no-peek check) must not, while leaving the real game's roll alone."""
    copy_pairs = _misprint_predictions("copy")
    indep_pairs = _misprint_predictions("independent")
    assert all(p == a for p, a in copy_pairs)
    assert [a for _, a in copy_pairs] == [a for _, a in indep_pairs]        # the real game is the same
    assert sum(p == a for p, a in indep_pairs) <= 5                         # Misprint has 24 outcomes


def test_independent_mode_is_reproducible_and_counts_score_rolls():
    import pure_score
    pure_score.roll_counts.clear()
    first = _misprint_predictions("independent", range(100000, 100005))
    assert pure_score.roll_counts["misprint"] > 0
    assert first == _misprint_predictions("independent", range(100000, 100005))
    assert pure_score.rng_mode() == "copy"


def test_observatory_held_planet_is_in_the_prediction():
    """jackdaw ca0c061 scores held consumables after the jokers: with Observatory, a held Planet
    for the played hand type gives X1.5. The view must pass them to score_hand like game.py does."""
    from jackdaw.engine.card_factory import create_consumable
    from hand_features import score_structural
    env = HandSummaryWrapper(RunWrapper(make_base_env(seed_prefix="OBS")), scored_menu=True)
    env.reset(seed=100003)
    _to_hand(env)
    raw = env.raw_state
    _, scored = score_structural(raw, env._phase())  # noqa: SLF001
    combo, before, htype = max(scored, key=lambda t: t[1])
    planet = {"High Card": "c_pluto", "Pair": "c_mercury", "Two Pair": "c_uranus", "Three of a Kind": "c_venus",
              "Straight": "c_saturn", "Flush": "c_jupiter", "Full House": "c_earth", "Four of a Kind": "c_mars"}[htype]
    raw.setdefault("used_vouchers", {})["v_observatory"] = True
    raw["consumables"] = [create_consumable(planet)]
    _, scored = score_structural(raw, env._phase())  # noqa: SLF001
    predicted = dict((c, s) for c, s, _ in scored)[combo]
    assert predicted > before
    a = next(i for i, fa in enumerate(_table(env)) if fa.action_type == ActionType.PlayHand and tuple(fa.card_target) == combo)
    env.step(a)
    assert int(raw["last_score_result"].total) == predicted
