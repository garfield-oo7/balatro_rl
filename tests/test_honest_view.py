"""run07's honest observation (scripts/honest_view.py): the engine's real score always falls inside
the bounds, deterministic plays are predicted exactly (hands left as the engine sees it), and no
property of a face-down card reaches the observation (notes/decisions/run07_honest_observation.tsv)."""
from __future__ import annotations

import pytest  # noqa: E402

pytest.importorskip("jackdaw.engine.card", reason="needs the retired Python engine (jackdaw 42404f6/ca0c061); "
                    "rebuild recipe: notes/decisions/disk/python_engine/README.md")

import copy
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402
from hand_features import HandSummaryWrapper  # noqa: E402
from honest_view import N_HONEST, score_bounds  # noqa: E402
from jackdaw.engine.card_factory import create_joker  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402

# Every joker whose effect on a play is random (Misprint, Bloodstone, Space Joker) or that rolls
# during scoring without changing the total (8 Ball, Business Card, Reserved Parking, Glass
# Joker with Glass cards), plus the two that read hands left (Acrobat, Dusk).
JOKER_SETS = [["j_misprint"], ["j_bloodstone"], ["j_space"], ["j_acrobat"], ["j_dusk"], ["j_8_ball", "j_business"],
              ["j_reserved_parking", "j_glass"], ["j_misprint", "j_bloodstone", "j_space"], ["j_acrobat", "j_misprint"],
              ["j_dusk", "j_bloodstone"], []]


def _honest_env(seed: int, prefix: str = "BOUND"):
    env = HandSummaryWrapper(RunWrapper(make_base_env(seed_prefix=prefix)), scored_menu=True, honest=True)
    obs, _ = env.reset(seed=seed)
    sel = next(i for i, a in enumerate(env.action_table) if a.action_type == ActionType.SelectBlind)
    obs, *_ = env.step(sel)
    return env, obs


def _rig(raw: dict, k: int) -> None:
    raw["jokers"] = [create_joker(key) for key in JOKER_SETS[k % len(JOKER_SETS)]]
    raw.setdefault("probabilities", {})["normal"] = 2 ** (k % 4)             # 0-3 copies of Oops! All 6s
    for i, c in enumerate(raw.get("hand") or []):
        if (i + k) % 3 == 0:
            c.set_ability("m_lucky")
        elif (i + k) % 5 == 0:
            c.set_ability("m_glass")


def _play(env, combo) -> int:
    a = next(i for i, fa in enumerate(env.action_table) if fa.action_type == ActionType.PlayHand and tuple(fa.card_target) == combo)
    env.step(a)
    return int(env.raw_state["last_score_result"].total)


def test_engine_score_is_always_inside_the_bounds_and_exact_when_nothing_is_random():
    checks = random_plays = exact = 0
    for k in range(120):
        env, _ = _honest_env(100000 + k)
        _rig(env.raw_state, k)
        while env._phase() == "selecting_hand" and env.raw_state["current_round"]["hands_left"] > 0:  # noqa: SLF001
            _, combos = score_bounds(env.raw_state, env._phase())  # noqa: SLF001
            combo, low, high, _ = max(combos, key=lambda t: (t[2] if k % 2 else t[1]))   # alternate: best upper / best lower
            actual = _play(env, combo)
            checks += 1
            assert low <= actual <= high, (k, combo, low, actual, high, JOKER_SETS[k % len(JOKER_SETS)])
            if low == high:
                exact += 1
                assert actual == low
            else:
                random_plays += 1
    assert checks >= 150 and random_plays >= 40 and exact >= 40, (checks, random_plays, exact)


def test_acrobat_on_the_final_hand_is_predicted_exactly():
    """Acrobat gives x3 on the final hand; the engine sees hands_left == 0 when it scores it."""
    env, _ = _honest_env(100007)
    env.raw_state["jokers"] = [create_joker("j_acrobat")]
    env.raw_state["current_round"]["hands_left"] = 1
    _, combos = score_bounds(env.raw_state, env._phase())  # noqa: SLF001
    combo, low, high, _ = max(combos, key=lambda t: t[1])
    assert low == high == _play(env, combo)


def _all_obs(env) -> dict[str, np.ndarray]:
    """The full observation the policy would get for the current state: jackdaw's, as the gym env
    builds it, then the honest wrapper's."""
    from jackdaw.env.observation import encode_observation
    base = env.unwrapped._build_obs(encode_observation(env.raw_state).to_game_observation())  # noqa: SLF001
    return {k: np.array(v, copy=True) for k, v in env._augment(base).items()}  # noqa: SLF001


def _variants(card, donor):
    """The face-down card changed in every property a player cannot see."""
    other = copy.deepcopy(donor)
    other.facing = "back"
    yield "rank and suit", other
    for name, change in (("enhancement", lambda c: c.set_ability("m_steel")), ("edition", lambda c: c.set_edition({"polychrome": True})),
                         ("seal", lambda c: c.set_seal("Red"))):
        c = copy.deepcopy(card)
        change(c)
        yield name, c


def test_a_face_down_cards_properties_never_reach_the_observation():
    leaks: dict[str, set[str]] = {}
    for seed in (100001, 100002, 100003, 100004):
        env, _ = _honest_env(seed, "SWAP")
        hand, deck = env.raw_state["hand"], env.raw_state["deck"]
        env.raw_state["jokers"] = [create_joker("j_steel_joker"), create_joker("j_baron")]   # read held cards and the deck tally
        for pos in (0, 3):
            hand[pos].facing = "back"
        ref = _all_obs(env)
        assert ref["hand_summary"].shape == (N_HONEST,) and ref["hand_summary"][60] == 2 / 8
        hidden_slots = np.flatnonzero(ref["menu_hidden"])
        assert len(hidden_slots) > 0 and not ref["menu"][hidden_slots].any() and not ref["menu_high"][hidden_slots].any()
        for donor in deck[:6]:
            for name, variant in _variants(hand[0], donor):
                saved, hand[0] = hand[0], variant
                got = _all_obs(env)
                hand[0] = saved
                for key in ref:
                    if not np.array_equal(ref[key], got[key]):
                        leaks.setdefault(key, set()).add(name)
    assert not leaks, leaks


def test_the_tooth_takes_its_money_before_bootstraps_reads_it():
    """Found by bounds_field_check on run06_s2 (seed 100065): The Tooth charges $1 per played card
    before scoring, so Bootstraps (+2 mult per $5) sees the lower balance."""
    from jackdaw.engine.blind import Blind
    for seed in (100000, 100001, 100002):
        env, _ = _honest_env(seed, "TOOTH")
        raw = env.raw_state
        raw["blind"] = Blind.create("bl_tooth", ante=1)
        raw["jokers"] = [create_joker("j_bootstraps")]
        raw["dollars"] = 12                                  # 12 -> 7 after five cards: one fewer +2 mult step
        _, combos = score_bounds(raw, env._phase())  # noqa: SLF001
        combo, low, high, _ = max(combos, key=lambda t: (len(t[0]), t[1]))
        assert low == high == _play(env, combo), seed


# --- golden fixture: freezes the observation run07 trains on ----------------------------------
sys.path.insert(0, str(ROOT / "tests"))
from golden import golden_path, require  # noqa: E402

HONEST_GOLDEN = golden_path("honest")
HONEST_KEYS = ("hand_summary", "menu", "menu_high", "menu_hidden", "global", "hand_card")


def collect_honest_obs(seeds: int = 120, steps: int = 200) -> dict[str, np.ndarray]:
    """The legacy golden walk (random legal actions, injected jokers) in honest mode, plus four
    states with forced face-down cards (the walk rarely reaches The Wheel, House, Mark or Fish)."""
    sys.path.insert(0, str(ROOT / "tests"))
    from test_pure_score import golden_walk
    rows: dict[str, list] = {k: [] for k in ("seed", "step", *HONEST_KEYS)}

    def rec(seed, step, env, obs):
        rows["seed"].append(seed)
        rows["step"].append(step)
        for k in HONEST_KEYS:
            rows[k].append(np.array(obs[k], copy=True))
    golden_walk(seeds, steps, rec, env_factory=lambda: HandSummaryWrapper(RunWrapper(make_base_env(seed_prefix="GOLD")), scored_menu=True, honest=True))
    for seed in (100001, 100002, 100003, 100004):
        env, _ = _honest_env(seed, "SWAP")
        for pos in (0, 3):
            env.raw_state["hand"][pos].facing = "back"
        rec(seed, -1, env, _all_obs(env))
    return {k: np.array(v) if k in ("seed", "step") else np.stack(v) for k, v in rows.items()}


def test_honest_observations_are_bit_identical_to_the_fixture():
    gold = np.load(require(HONEST_GOLDEN))
    now = collect_honest_obs(int(gold["seeds"]), int(gold["steps"]))
    assert now["seed"].tolist() == gold["seed"].tolist() and now["step"].tolist() == gold["step"].tolist()
    assert int((gold["menu_high"] > gold["menu"]).any(axis=1).sum()) >= 50          # bounds that differ are in it
    assert int(gold["menu_hidden"].any(axis=1).sum()) >= 4                           # and face-down states
    for k in HONEST_KEYS:
        assert now[k].tobytes() == gold[k].tobytes(), k


if __name__ == "__main__":                                 # regenerate only when the honest observation changes on purpose
    out = collect_honest_obs()
    HONEST_GOLDEN.parent.mkdir(exist_ok=True)
    np.savez_compressed(HONEST_GOLDEN, seeds=120, steps=200, **out)
    print(f"wrote {HONEST_GOLDEN}: {len(out['seed'])} states, {(out['menu_high'] > out['menu']).any(axis=1).sum()} with differing bounds, "
          f"{out['menu_hidden'].any(axis=1).sum()} with face-down cards")
