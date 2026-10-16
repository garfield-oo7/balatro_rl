"""Hypothetical scoring (scripts/pure_score.py) must never write to the live game, must give the
same numbers the fixed scorer of commit 62577d8 gave (the run05r / run06 models were trained on
them), and the game must be identical with and without the hand summary (notebook entry 19)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402
from hand_features import HandSummaryWrapper  # noqa: E402
from jackdaw.engine.card_factory import create_joker  # noqa: E402

GOLDEN = ROOT / "tests" / "fixtures" / "obs_golden_8c3d3c4.npz"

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


def test_observations_are_bit_identical_to_the_fixed_scorer_of_62577d8():
    """The fixture was recorded with commit 8c3d3c4's hand_features.score_cards (deepcopy per call)."""
    gold = np.load(GOLDEN)
    now = collect_obs(int(gold["seeds"]), int(gold["steps"]))
    assert now["seed"].tolist() == gold["seed"].tolist() and now["step"].tolist() == gold["step"].tolist()
    n_scored = int((gold["menu"].sum(axis=1) > 0).sum())
    assert n_scored >= 800, n_scored                      # the walk reaches many hand-play states
    assert now["hand_summary"].tobytes() == gold["hand_summary"].tobytes()
    assert now["menu"].tobytes() == gold["menu"].tobytes()


if __name__ == "__main__":                                 # regenerate the fixture: only from the reference commit
    seeds, steps = 120, 200
    out = collect_obs(seeds, steps)
    GOLDEN.parent.mkdir(exist_ok=True)
    np.savez_compressed(GOLDEN, seeds=seeds, steps=steps, **out)
    print(f"wrote {GOLDEN}: {len(out['seed'])} steps, {(out['menu'].sum(axis=1) > 0).sum()} with a scored menu")
