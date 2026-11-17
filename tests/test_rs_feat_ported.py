"""Stage 2 step 6 on jackdaw 0.2.3 (py-rust023): the behaviour tests of the legacy pass, ported from 42404f6's
test_hand_features.py, test_scored_menu.py and test_pure_score.py (guard, lockstep, score check, Observatory). The
42404f6 files stay unchanged as the record (they run in the frozen checkout). Game seeds from this build's block
757101-757399 instead of the panel seeds the originals used; the exhaustive diagnostic scorer
(diagnose_hand_play.score_combo, Stage 3) is `rust_score.Scorer(game, view="legacy")` over every combo, which is what
score_combo computes (pure_score on scoring_view of a deep copy, the legacy view). State edits go through
test_rs_feat_support (to_dict -> edit -> replace_state, then the Stage 1 test-only install_game)."""
from __future__ import annotations

import os
import subprocess
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

import numpy as np
import pytest

import test_rs_feat_support as F

ROOT = Path(__file__).resolve().parent.parent
rs, hf, bw = F.rs, F.hf, F.bw
from hand_features import HAND_TYPES, MENU_SIZE, N_FEATURES, HandSummaryWrapper, compute_features  # noqa: E402,F401
from jackdaw.core import Game, GameBuilder  # noqa: E402
from jackdaw.engine.actions import PlayHand  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402

RUNS = Path(os.environ.get("JRU_RUNS", os.path.expanduser("~/personal_projects/balatro_rl/runs")))


def _hand_env(seed: int, prefix: str = "FEAT", **kw):
    env = HandSummaryWrapper(bw.RunWrapper(bw.make_base_env(seed_prefix=prefix)), **kw)
    env.reset(seed=seed)
    obs = F.to_hand(env)
    return env, obs


def _exhaustive(game) -> tuple[int, int]:
    """(best total over every combo of 1-5 cards, chips needed) by the legacy-view scorer."""
    sc = rs.Scorer(game, view="legacy")
    n = len(sc.hand)
    best = max(sc.total(c) for k in range(1, 6) for c in combinations(range(n), k))
    return best, int(game.blind.chips) - int(game.chips)


# ------------------------------------------------------------------------------------------------ test_hand_features
def test_best_score_and_clears_match_exhaustive_scorer():
    for seed in range(757101, 757107):
        env, _ = _hand_env(seed)
        f = compute_features(env.cache, env.cache.phase)
        best, need = _exhaustive(env.cache.game)
        assert abs(f[0] - min(3.0, best / need)) < 1e-5, (seed, f[0], best, need)
        assert f[1] == float(best >= need)
        assert f[2:14].sum() == 1.0
        assert f[14:26].max() == f[0]


def test_deck_summary_counts_the_draw_pile_only():
    env, _ = _hand_env(757102)
    f = compute_features(env.cache, env.cache.phase)
    n = len(env.cache.game.deck)
    assert abs(f[28:41].sum() * 4 - n) < 1e-4
    assert abs(f[41:45].sum() * 13 - n) < 1e-4
    assert abs(f[45] * 52 - n) < 1e-4
    assert f[28:41].max() <= 1.0 + 1e-6


def test_wrapper_adds_the_key_and_zeroes_hand_part_outside_hand_play():
    env = HandSummaryWrapper(bw.RunWrapper(bw.make_base_env(seed_prefix="FEAT")))
    obs, _ = env.reset(seed=757102)                      # blind_select phase
    assert obs["hand_summary"].shape == (N_FEATURES,)
    assert obs["hand_summary"][:28].sum() == 0.0
    assert env.observation_space.contains(obs)
    assert env.action_masks().shape == (500,)


def test_feature_cost_is_small():
    env, _ = _hand_env(757103)
    import time
    # CPU time, not wall time, and a sanity bound only: this is not a parity check, and the speed table
    # (stage2/build/notes_11_13.md) is the measurement. On a loaded box the frozen 5 ms wall bound failed for reasons
    # unrelated to parity (Stage 2 council round 1, Opus R5: 39.6-40.7 ms wall, 19.9 ms CPU at about 1.4 GHz).
    t0 = time.process_time()
    for _ in range(200):
        compute_features(env.cache, env.cache.phase)
    per_call_ms = (time.process_time() - t0) / 200 * 1e3
    assert per_call_ms < 50.0, per_call_ms


# ------------------------------------------------------------------------------------------------ test_scored_menu
def test_menu_slots_match_the_exhaustive_scorer_and_argmax_is_the_best_play():
    for seed in range(757111, 757117):
        env, obs = _hand_env(seed, "MENU", scored_menu=True)
        menu, table, game = obs["menu"], env.action_table, env.cache.game
        sc = rs.Scorer(game, view="legacy")
        need = int(game.blind.chips) - int(game.chips)
        nonzero = np.flatnonzero(menu)
        assert len(nonzero) >= 2, seed
        for i in nonzero:
            fa = table[i]
            assert fa.action_type == ActionType.PlayHand
            assert abs(menu[i] - min(3.0, sc.total(tuple(fa.card_target)) / need)) < 1e-5, (seed, i)
        best, _ = _exhaustive(game)
        assert abs(menu.max() - min(3.0, best / need)) < 1e-5, (seed, menu.max(), best, need)


def test_menu_is_zero_outside_hand_play_and_in_the_observation_space():
    env = HandSummaryWrapper(bw.RunWrapper(bw.make_base_env(seed_prefix="MENU")), scored_menu=True)
    obs, _ = env.reset(seed=757112)
    assert obs["menu"].shape == (MENU_SIZE,) and obs["menu"].sum() == 0.0
    assert env.observation_space.contains(obs)


def test_menu_wrapper_leaves_the_game_unchanged():
    def trace(menu: bool):
        base = bw.RunWrapper(bw.make_base_env(seed_prefix="LOCK"))
        env = HandSummaryWrapper(base, scored_menu=True) if menu else base
        rng = np.random.default_rng(757113)
        env.reset(seed=757113)
        out = []
        for _ in range(120):
            a = int(rng.choice(np.flatnonzero(env.action_masks())))
            _, r, term, trunc, _ = env.step(a)
            g = base.cache.game
            out.append((a, r, base._phase(), g.chips, g.dollars, len(base.cache.hand), g.state_hash()))  # noqa: SLF001
            if term or trunc:
                break
        return out
    assert trace(False) == trace(True)


SAVE_LOAD = r"""
import sys, numpy as np
sys.path.insert(0, sys.argv[1])
from sb3_contrib import MaskablePPO
from evaluate import make_env
env = make_env(scored_menu=True)
model = MaskablePPO.load(sys.argv[2], device="cpu")
obs, _ = env.reset(seed=757114)
acts = []
for _ in range(40):
    a, _ = model.predict(obs, action_masks=env.action_masks(), deterministic=True)
    acts.append(int(a)); obs, _, te, tr, _ = env.step(int(a))
    if te or tr: break
print(",".join(map(str, acts)), float(model.policy.menu_weight))
"""


def test_policy_trains_the_menu_weight_and_survives_save_load(tmp_path):
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import DummyVecEnv

    from evaluate import make_env
    from scored_menu import ScoredMenuPolicy

    env = DummyVecEnv([lambda: make_env(scored_menu=True)])
    model = MaskablePPO(ScoredMenuPolicy, env, n_steps=64, batch_size=64, n_epochs=1, seed=0, verbose=0)
    assert any(p is model.policy.menu_weight for g in model.policy.optimizer.param_groups for p in g["params"])
    w0 = float(model.policy.menu_weight)
    model.learn(128)
    assert float(model.policy.menu_weight) != w0
    path = tmp_path / "m.zip"
    model.save(str(path))
    script = tmp_path / "load.py"
    script.write_text(SAVE_LOAD)
    runs = [subprocess.run([sys.executable, str(script), str(ROOT / "scripts"), str(path)], capture_output=True, text=True,
                           check=True).stdout for _ in range(2)]
    assert runs[0] == runs[1]
    assert abs(float(runs[0].split()[-1]) - float(model.policy.menu_weight)) < 1e-6


def test_bias_head_makes_a_dominant_weight_play_the_menu_argmax():
    import torch as th
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import DummyVecEnv

    from evaluate import make_env
    from scored_menu import ScoredMenuPolicy

    model = MaskablePPO(ScoredMenuPolicy, DummyVecEnv([lambda: make_env(scored_menu=True)]), seed=0, verbose=0)
    with th.no_grad():
        model.policy.menu_weight.fill_(1000.0)
    env, obs = _hand_env(757115, "MENU", scored_menu=True)
    a, _ = model.predict(obs, action_masks=env.action_masks(), deterministic=True)
    assert int(a) == int(np.argmax(obs["menu"]))


def test_scoring_for_the_observation_never_writes_to_the_live_game():
    """Entry 19's writers (record_play, The Arm, Space Joker, blind.triggered, Vampire, Midas Mask): the live state
    hash is unchanged after three scoring passes, with and without the writing jokers."""
    for jokers in ([], ["j_midas_mask", "j_vampire", "j_space", "j_supernova"]):
        env, _ = _hand_env(757116, "MENU", scored_menu=True)
        F.edit_live(env, lambda d: F.set_jokers(d, jokers))
        before = env.cache.game.state_hash()
        for _ in range(3):
            sc = hf.score_structural(env.cache, env.cache.phase)
            hf.compute_features(env.cache, env.cache.phase, sc)
            hf.compute_menu(env.action_table, sc)
        assert env.cache.game.state_hash() == before, jokers


def test_exhaustive_scores_do_not_depend_on_scoring_order():
    env, _ = _hand_env(757117, "MENU", scored_menu=True)
    F.edit_live(env, lambda d: F.set_jokers(d, ["j_supernova"]))
    game = env.cache.game
    hand = list(game.hand)
    assert len({rs.score_total(game, hand[:5], hand[5:])[0] for _ in range(4)}) == 1


def test_honest_policy_starts_at_run06_scale_trains_all_three_weights_and_reloads(tmp_path):
    import torch as th
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import DummyVecEnv

    from evaluate import make_env
    from scored_menu import ScoredMenuPolicy

    model = MaskablePPO(ScoredMenuPolicy, DummyVecEnv([lambda: make_env(honest_menu=True)]), n_steps=64, batch_size=64,
                        n_epochs=1, seed=0, verbose=0)
    w0 = model.policy.menu_weights.detach().clone()
    assert w0.tolist() == [0.5, 0.5, 0.0] and not hasattr(model.policy, "menu_weight")
    assert any(p is model.policy.menu_weights for g in model.policy.optimizer.param_groups for p in g["params"])
    model.learn(128)
    assert (model.policy.menu_weights.detach()[:2] != w0[:2]).all()
    honest_env = make_env(honest_menu=True)
    honest_env.reset(seed=757118)
    obs = F.to_hand(honest_env)
    slot = int(np.flatnonzero(honest_env.action_masks())[0])
    obs["menu_hidden"][slot] = 1.0
    t, _ = model.policy.obs_to_tensor(obs)
    model.policy.zero_grad()
    _, logp, _ = model.policy.evaluate_actions(t, th.tensor([slot]), action_masks=honest_env.action_masks()[None])
    logp.sum().backward()
    assert model.policy.menu_weights.grad[2] != 0
    model.save(str(tmp_path / "h.zip"))
    loaded = MaskablePPO.load(str(tmp_path / "h.zip"), device="cpu")
    assert loaded.policy.menu_weights.detach().tolist() == model.policy.menu_weights.detach().tolist()


def test_run06_still_loads_with_the_single_weight_head():
    from sb3_contrib import MaskablePPO
    path = RUNS / "run06_s1" / "final.zip"
    assert path.exists(), f"{path} (JRU_RUNS: the main checkout's runs/)"
    model = MaskablePPO.load(str(path), device="cpu")
    assert not model.policy.honest and abs(float(model.policy.menu_weight) - 8.4) < 1.0


# ------------------------------------------------------------------------------------------------ test_pure_score
JOKER_POOL = ["j_midas_mask", "j_vampire", "j_space", "j_supernova", "j_hiker", "j_misprint", "j_dna",
              "j_8_ball", "j_bloodstone", "j_lucky_cat", "j_glass", "j_ice_cream", "j_popcorn", "j_square",
              "j_obelisk", "j_card_sharp", "j_matador", "j_acrobat", "j_splash", "j_sixth_sense",
              "j_business", "j_reserved_parking", "j_raised_fist", "j_smeared", "j_four_fingers",
              "j_shortcut", "j_pareidolia", "j_baron", "j_steel_joker", "j_scholar"]
ENHANCEMENTS = {0: "m_lucky", 3: "m_glass", 5: "m_steel", 8: "m_gold", 11: "m_mult", 13: "m_bonus", 17: "m_wild"}
BOSSES = ["bl_arm", "bl_flint", "bl_psychic", "bl_eye", "bl_mouth", "bl_ox", "bl_hook", "bl_club", "bl_wall"]


def jokers_for(seed_index: int, k: int = 3) -> list[str]:
    return [JOKER_POOL[(seed_index * k + j) % len(JOKER_POOL)] for j in range(k)]


def inject(d: dict, seed_index: int) -> None:
    """42404f6's `inject` (tests/test_pure_score.py:52-62) on a snapshot: jokers, enhanced and sealed deck cards."""
    F.set_jokers(d, jokers_for(seed_index))
    for i, c in enumerate(d["areas"]["deck"]):
        enh = ENHANCEMENTS.get(i % 19)
        if enh:
            F.enhance(c, enh)
        if i % 23 == 2:
            c["seal"] = "Red"


def _enhance_hand(d: dict) -> None:
    """test_pure_score._enhance on the hand: lucky, glass, steel, gold, sealed, holo cards."""
    keys = ["m_lucky", "m_glass", "m_steel", "m_gold"]
    for i, c in enumerate(d["areas"]["hand"]):
        if i < len(keys):
            F.enhance(c, keys[i])
        elif i == 4:
            c["seal"] = "Gold"
        elif i == 5:
            c["edition"] = {"holo": True, "mult": 10, "type": "holo"}      # as Game.debug_add writes it


def test_guard_is_clean_for_writing_jokers_bosses_and_enhanced_cards():
    """Every joker in the pool, each boss that writes during scoring, lucky / glass / steel / gold / sealed / holo
    cards in hand: the wrapper's scoring path and the exhaustive path leave the guard quiet and the state hash equal."""
    prev = rs.set_guard(True)
    try:
        chunks = [JOKER_POOL[i:i + 6] for i in range(0, len(JOKER_POOL), 6)]
        for k, boss in enumerate(BOSSES):
            env = HandSummaryWrapper(bw.RunWrapper(bw.make_base_env(seed_prefix="GUARD")), scored_menu=True)
            env.reset(seed=757121 + k)
            game = GameBuilder(seed=f"GUARD{757121 + k}").boss(boss).select_blind().build()
            F.install(env, game)

            def edit(d, k=k):
                F.set_jokers(d, chunks[k % len(chunks)])
                _enhance_hand(d)
            F.edit_live(env, edit)
            before = game.state_hash()
            for _ in range(2):
                sc = hf.score_structural(env.cache, env.cache.phase)
                assert sc and len(sc[1]) >= 2
                hf.compute_features(env.cache, env.cache.phase, sc)
                hf.compute_menu(env.action_table, sc)
            scorer = rs.Scorer(game, view="legacy")
            n = len(scorer.hand)
            for combo in [c for m in (1, 2, 5) for c in combinations(range(n), m)][:60]:
                scorer.total(combo)
            assert game.state_hash() == before, boss
    finally:
        rs.set_guard(prev)


def test_guard_fires_when_the_scorer_sees_the_live_game():
    """The bug of entry 19 on Rust: a play on the live game inside the guard raises; the env variable is the switch."""
    game = GameBuilder(seed="757130").joker("j_supernova").joker("j_midas_mask").select_blind().build()
    with pytest.raises(rs.ScoreGuardError):
        with rs.score_guard(game):
            game.step(PlayHand(card_indices=(0, 1, 2, 3, 4)))
    out = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import rust_score; "
                          "print(rust_score.guard_enabled())", str(ROOT / "scripts")], capture_output=True, text=True,
                         env={**os.environ, "BALATRO_SCORE_GUARD": "1"}, check=True)
    assert out.stdout.strip() == "True"


def _greedy_action(env) -> int:
    """The best structural combo in hand play (masks respected), else the first legal non-idle action; decided from
    the env's own state (equal in both envs)."""
    mask, table = env.action_masks(), env.action_table
    plays = {tuple(fa.card_target): i for i, fa in enumerate(table) if fa.action_type == ActionType.PlayHand and mask[i]}
    cache = bw.run_wrapper_of(env).cache
    if plays:
        sc = rs.Scorer(cache.game, view="legacy")
        best = max((c for c in hf.structural_combos(sc.hand) if c in plays), key=lambda c: (sc.total(c), c), default=None)
        if best is not None:
            return plays[best]
    return int(np.flatnonzero(mask)[0])


def test_game_is_identical_with_and_without_the_summary_under_jokers():
    """Lockstep (entry 19): the same actions in a bare env and a HandSummaryWrapper env, writing jokers held from the
    start, greedy play; the state hash is equal after every step; the guard is on throughout."""
    prev = rs.set_guard(True)
    try:
        decisions, plays = 0, 0
        for k in range(6):
            bare = bw.RunWrapper(bw.make_base_env(seed_prefix="LOCK"))
            wrapped = HandSummaryWrapper(bw.RunWrapper(bw.make_base_env(seed_prefix="LOCK")), scored_menu=True)
            for env in (bare, wrapped):
                env.reset(seed=757131 + k)
                game = bw.run_wrapper_of(env).cache.game
                d = game.to_dict()
                F.set_jokers(d, jokers_for(k, 4))
                for c in d["areas"]["deck"][:16]:
                    F.enhance(c, "m_lucky")
                game.replace_state(d)
                o = F.S.install_game(bw.run_wrapper_of(env), game)
                if env is wrapped:
                    env._augment(o)  # noqa: SLF001
            gb, gw = bare.cache.game, wrapped.cache.game
            assert gb.state_hash() == gw.state_hash()
            for _ in range(300):
                a = _greedy_action(bare)
                assert a == _greedy_action(wrapped)
                outs = [bare.step(a), wrapped.step(a)]
                decisions += 1
                assert bare.cache.game.state_hash() == wrapped.cache.game.state_hash(), (k, decisions)
                assert outs[0][1] == outs[1][1] and outs[0][2:4] == outs[1][2:4]
                if outs[0][2] or outs[0][3]:
                    break
            plays += int(bare.cache.game.to_dict()["game"]["hands_played"])
        assert decisions >= 150 and plays >= 30, (decisions, plays)
    finally:
        rs.set_guard(prev)


def test_score_check_counts_played_combos_and_explains_every_mismatch():
    """Half the hand plays take the menu's argmax (a scored combo), the rest are random; every mismatch between the
    summary's score and the engine's has a known reason."""
    rng = np.random.default_rng(757140)
    totals, lasts = Counter(), []
    for k in range(60):
        env = HandSummaryWrapper(bw.RunWrapper(bw.make_base_env(seed_prefix="GOLD")), scored_menu=True)
        env.reset(seed=757141 + k)
        obs = F.edit_live(env, lambda d, k=k: inject(d, k))
        for _ in range(200):
            mask = env.action_masks()
            a = int(np.argmax(obs["menu"])) if obs["menu"].any() and rng.random() < 0.5 else int(rng.choice(np.flatnonzero(mask)))
            obs, _, term, trunc, info = env.step(a)
            if "score/last" in info and info["score/last"][0] != info["score/last"][1]:
                lasts.append((757141 + k, jokers_for(k), info["score/last"]))
            if term or trunc:
                break
        totals.update(env.score_check)
    assert totals["checks"] >= 100, totals
    assert totals["matches"] >= 0.8 * totals["checks"], (totals, lasts)
    assert totals["mismatch_unexplained"] == 0, (totals, lasts)


def test_score_check_lands_in_info_and_not_in_the_observation():
    env, obs = _hand_env(757142, "GOLD", scored_menu=True)
    obs, _, _, _, info = env.step(int(np.argmax(obs["menu"])))
    assert info["score/checks"] == 1 and info["score/matches"] == 1, info["score/last"]
    assert set(obs) == set(env.observation_space.spaces)
    assert env.score_check["checks"] == 1


def _misprint_predictions(mode: str, seeds=range(757301, 757321)) -> list[tuple[int, int]]:
    """(predicted, actual) for the best structural combo with Misprint held, under rng `mode`."""
    prev = rs.set_rng_mode(mode)
    out = []
    try:
        for seed in seeds:
            env, _ = _hand_env(seed, "PEEK", scored_menu=True)
            F.edit_live(env, lambda d: F.set_jokers(d, ["j_misprint"]))
            _, scored = hf.score_structural(env.cache, env.cache.phase)
            # the played combo is chosen without the prediction (42404f6 took the predicted argmax, which a Misprint
            # roll can move between modes; then the real plays differ for that reason alone, seed 757311 here)
            combo, predicted, _ = max(scored, key=lambda t: (len(t[0]), t[0]))
            out.append((predicted, F.play(env, combo)))
    finally:
        rs.set_rng_mode(prev)
    return out


def test_copy_mode_sees_the_roll_and_independent_mode_does_not():
    copy_pairs = _misprint_predictions("copy")
    indep_pairs = _misprint_predictions("independent")
    assert all(p == a for p, a in copy_pairs)
    assert [a for _, a in copy_pairs] == [a for _, a in indep_pairs]
    assert sum(p == a for p, a in indep_pairs) <= 5


def test_independent_mode_is_reproducible():
    """42404f6's test also counted `roll_counts` (absent on Rust, notes_3.md open issue 2): the reproducibility part."""
    first = _misprint_predictions("independent", range(757301, 757306))
    assert first == _misprint_predictions("independent", range(757301, 757306))
    assert rs.rng_mode() == "copy"


def test_observatory_held_planet_is_in_the_prediction():
    """A held Planet for the played hand type with Observatory redeemed gives X1.5; the prediction includes it and
    equals the engine's total."""
    env, _ = _hand_env(757143, "OBS", scored_menu=True)
    _, scored = hf.score_structural(env.cache, env.cache.phase)
    combo, before, htype = max(scored, key=lambda t: t[1])
    planet = {"High Card": "c_pluto", "Pair": "c_mercury", "Two Pair": "c_uranus", "Three of a Kind": "c_venus",
              "Straight": "c_saturn", "Flush": "c_jupiter", "Full House": "c_earth", "Four of a Kind": "c_mars"}[htype]
    game = env.cache.game
    game.debug_add(planet)                       # a held Planet (debug_add does not redeem a voucher in hand play)
    F.edit_live(env, lambda d: d["sets"]["used_vouchers"].append("v_observatory"))
    _, scored = hf.score_structural(env.cache, env.cache.phase)
    predicted = dict((c, s) for c, s, _ in scored)[combo]
    assert predicted > before
    assert F.play(env, combo) == predicted
