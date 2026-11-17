"""Stage 1 step 3: RunWrapper on the StateCache (jackdaw 0.2.3, py-rust023). Ported from test_forced_card.py,
test_full_combo_table.py, test_run_wrapper_dead_end.py, test_win_terminates.py and test_wrapper_terminals.py (those
files stay unchanged as the 42404f6 record, green in the frozen checkout), with game seeds moved to 710001 upwards.

M1 idle never legal; M2 Cerulean Bell keeps the combos with the forced card (real Bell fixtures); M3 no all-false mask
and the dead-end path; M5 the idle fallback (Q-R2 reading); R1-R7 rewards and terminals, including the Ante 8 boss win
and the Ante 8 boss loss (not a win although raw Game.won is True, G260); K1 cache rebuilt after reset and every step,
scripted ones included; K2 at most one Game.hand read per step, none outside hand play; the dead-end record."""
from __future__ import annotations

import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_support as S  # noqa: E402
import balatro_wrappers as bw  # noqa: E402
from balatro_wrappers import IDLE_ACTION_TYPES, RunWrapper, make_base_env, make_env, run_wrapper_of  # noqa: E402
from jackdaw.core import Game  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402
from jackdaw.env.game_interface import game_state  # noqa: E402


def _select_blind(env):
    table = env.unwrapped._action_table  # noqa: SLF001
    env.step(next(i for i, a in enumerate(table) if a.action_type == ActionType.SelectBlind))


def _random_episode(env, rng, seed):
    obs, _ = env.reset(seed=seed)
    rewards, done, term, trunc, info = [], False, False, False, {}
    while not done:
        obs, r, term, trunc, info = env.step(int(rng.choice(np.flatnonzero(env.action_masks()))))
        rewards.append(r)
        done = term or trunc
    return rewards, term, trunc, info


# ---------------------------------------------------------------- M1, M2
def test_m1_idle_never_legal_in_random_play():
    env = RunWrapper(make_base_env())
    rng = np.random.default_rng(710101)
    seen_idle = 0
    for seed in range(710101, 710111):
        env.reset(seed=seed)
        done = False
        while not done:
            m = env.action_masks()
            table = env.action_table
            seen_idle += sum(1 for a in table if a.action_type in IDLE_ACTION_TYPES)
            assert not any(m[i] for i, a in enumerate(table) if a.action_type in IDLE_ACTION_TYPES)
            _, _, term, trunc, _ = env.step(int(rng.choice(np.flatnonzero(m))))
            done = term or trunc
    assert seen_idle > 0          # the table does hold idle entries (edit (b)); the mask removes them


@pytest.mark.parametrize("fid", ["bell_8", "bell_10", "bell_12"])
def test_m2_bell_keeps_only_combos_with_the_forced_card(fid):
    fx = S.fixtures()[fid]
    env = RunWrapper(make_base_env())
    env.reset(seed=710002)
    # py_result's counts come from fixtures_py.py `C.tables(g, 1)`: K = 1 * 4 + 0 for b218_a500 (the stored table, with
    # its own K, is compared in test_rs_tables.test_fixture_tables)
    env.unwrapped._np_rng = np.random.default_rng(4)  # noqa: SLF001
    S.install_game(env, S.game_from_snap(fx["snap"]))
    forced = env.forced_card_index()
    assert forced == fx["py_result"]["forced"]
    table = env.action_table
    cards = [a for a in table if a.action_type in (ActionType.PlayHand, ActionType.Discard)]
    assert len(cards) == fx["py_result"]["card_entries_b218_a500"]           # the unfiltered table (436 = 2 x 218)
    if fx["n_hand"] == 8:
        every = [c for k in range(1, 6) for c in combinations(range(8), k)]
        for t in (ActionType.PlayHand, ActionType.Discard):
            assert [tuple(a.card_target) for a in table if a.action_type == t] == every   # index k = k-th combo
    mask = env.action_masks()
    legal = [a for i, a in enumerate(table) if mask[i] and a.action_type in (ActionType.PlayHand, ActionType.Discard)]
    assert len(legal) == fx["py_result"]["with_forced_b218_a500"]           # 198 = 99 + 99 on 8 cards
    assert all(forced in tuple(a.card_target) for a in legal)
    if fx["n_hand"] == 8:
        assert sum(1 for a in legal if a.action_type == ActionType.PlayHand) == 99
    env.step(next(i for i, a in enumerate(table) if mask[i] and a.action_type == ActionType.PlayHand))  # no refusal


# ---------------------------------------------------------------- M3, M5, R5, dead-end record
def test_m3_empty_action_table_truncates_with_honest_metrics():
    env = make_env(seed_prefix="TEST")
    obs, _ = env.reset(seed=710001)
    env.env._action_table = []            # the state run03 hit at 3.19M steps
    assert not env.action_masks().any()   # all-false mask: the dead-end path takes over
    obs2, reward, terminated, truncated, info = env.step(437)
    assert truncated and not terminated
    assert reward == env.r_step
    assert info["run/blinds_beaten"] == 0 and info["run/ante"] == 1 and info["run/won"] is False
    rec = info["run/dead_end"]
    assert rec["action"] == 437 and rec["table_len"] == 0 and rec["phase"] == "blind_select"
    assert set(rec) == {"action", "table_len", "phase", "ante", "blind_on_deck", "blind", "dollars", "hand",
                        "hand_size", "jokers", "consumables", "shop", "seed_prefix", "episode_count", "step_count"}
    assert rec["ante"] == 1 and rec["blind_on_deck"] == "Small" and rec["dollars"] == 4 and rec["hand_size"] == 8
    assert rec["seed_prefix"] == "TEST" and rec["episode_count"] == 1 and rec["step_count"] == 0
    assert all(np.array_equal(obs[k], obs2[k]) for k in obs)   # last observation is returned again
    env.reset(seed=710002)
    assert env.action_masks().any()


def test_normal_step_unchanged():
    env = make_env(seed_prefix="TEST")
    env.reset(seed=710001)
    _, reward, terminated, truncated, info = env.step(int(np.flatnonzero(env.action_masks())[0]))
    assert reward == env.r_step and not terminated and not truncated and "run/dead_end" not in info


def test_m5_idle_fallback_restores_the_base_mask_and_the_bell_filter_still_applies():
    """Q-R2 reading: 21/22 and round-eval sells are never in the table (M4, T7), so the fallback (bw RunWrapper
    action_masks) can only restore idle entries, and the Bell filter runs after it. One-to-one with 42404f6: the
    fallback stays; this shows when it is reached (a table of idle entries only)."""
    fx = S.fixtures()["bell_8"]
    env = RunWrapper(make_base_env())
    env.reset(seed=710002)
    S.install_game(env, S.game_from_snap(fx["snap"]))
    table = env.action_table
    idle = [a for a in table if a.action_type in IDLE_ACTION_TYPES]
    some_plays = [a for a in table if a.action_type == ActionType.PlayHand][:3]   # (0,), (1,), (2,): forced card 2
    env.unwrapped._action_table = idle + some_plays  # noqa: SLF001
    m = env.action_masks()
    assert m[:len(idle)].sum() == 0 and m[len(idle):len(idle) + 3].tolist() == [False, False, True]
    env.unwrapped._action_table = idle  # noqa: SLF001
    m = env.action_masks()
    assert m[:len(idle)].all() and m.sum() == len(idle)          # fallback: the base mask, idle included


# ---------------------------------------------------------------- R1-R7
def test_r1_r4_step_cap_truncation_is_not_a_loss_and_a_game_over_is():
    rng = np.random.default_rng(3)
    capped = RunWrapper(make_base_env(max_steps=3, seed_prefix="TEST"))
    rewards, term, trunc, info = _random_episode(capped, rng, 710201)
    assert trunc and not term and len(rewards) == 3
    extra = rewards[-1] - capped.r_step
    assert extra >= -1e-9 and abs(extra - round(extra)) < 1e-9
    assert info["run/agent_steps"] == 3 and sum(info["run/action_counts"].values()) == 3
    lost = RunWrapper(make_base_env(max_steps=600, seed_prefix="TEST"))
    rewards, term, trunc, info = _random_episode(lost, rng, 710202)
    assert term and not trunc
    assert rewards[-1] == pytest.approx(lost.r_step + lost.r_loss)
    assert info["run/won"] is False and set(info["run/action_counts"]).isdisjoint({"SortHandRank", "SwapHandLeft"})


def test_r6_agent_step_cap_counts_only_agent_steps():
    env = RunWrapper(make_base_env(max_steps=600, seed_prefix="TEST"), max_agent_steps=5)
    rewards, term, trunc, info = _random_episode(env, np.random.default_rng(4), 710203)
    assert trunc and not term                                  # game seed 710203 is still alive after 5 agent steps
    assert info["run/agent_steps"] == 5 and len(rewards) == 5


def test_r7_scripted_steps_cost_nothing_and_are_not_agent_steps():
    env = make_env(seed_prefix="TEST")
    env.reset(seed=710007)
    rw = run_wrapper_of(env)
    a = int(np.flatnonzero(env.action_masks())[0])             # SelectBlind
    rw.scripted = True
    _, r, _, _, _ = env.step(a)
    rw.scripted = False
    assert r == 0.0 and rw._agent_steps == 0 and not rw._action_counts  # noqa: SLF001
    assert rw._phase() == "selecting_hand"                      # K1: the cache was rebuilt after the scripted step  # noqa: SLF001
    a = int(np.flatnonzero(env.action_masks())[0])
    _, r, _, _, _ = env.step(a)
    assert r == pytest.approx(rw.r_step) and rw._agent_steps == 1 and sum(rw._action_counts.values()) == 1  # noqa: SLF001


def _play_fixture(fid):
    fx = S.fixtures()[fid]
    env = RunWrapper(make_base_env())
    env.reset(seed=710002)
    S.install_game(env, S.game_from_snap(fx["snap"]))
    want = tuple(fx["actions"][0][1])
    idx = next(i for i, a in enumerate(env.action_table) if a.action_type == ActionType.PlayHand
               and tuple(a.card_target) == want)
    assert env.action_masks()[idx]
    return fx, env, env.step(idx)


@pytest.mark.parametrize("boss", ["bl_final_acorn", "bl_final_bell", "bl_final_heart", "bl_final_leaf", "bl_final_vessel"])
def test_r2_win_at_the_ante8_boss(boss):
    """42404f6 (fixture py_result): round eval, won True, ante 9. Its RunWrapper on the same installed state: the blind
    (+1), the new ante 9 (+1), the win (+10), the step cost; run/ante 9."""
    fx, env, (_, reward, term, trunc, info) = _play_fixture(f"ante8_win_{boss}")
    after = fx["py_result"]["after"]
    st = game_state(env.unwrapped.live_game)
    assert (st.phase.value, st.won, st.ante) == (after["phase"], after["won"], after["ante"]) == ("round_eval", True, 9)
    assert term and not trunc
    assert info["run/won"] is True and info["run/ante"] == 9 and info["run/blinds_beaten"] == 1
    assert reward == pytest.approx(env.r_step + env.r_blind + env.r_ante + env.r_win)


@pytest.mark.parametrize("fid", ["ante8_loss", "ante8_loss_low_target"])
def test_r3_loss_at_the_ante8_boss_is_not_a_win(fid):
    fx, env, (_, reward, term, trunc, info) = _play_fixture(fid)
    after = fx["py_result"]["after"]
    game = env.unwrapped.live_game
    st = game_state(game)
    assert (st.phase.value, st.won, st.ante) == (after["phase"], after["won"], after["ante"]) == ("game_over", False, 8)
    assert game.won is True                     # the raw flag (G260): what the wrapper must not read
    assert term and not trunc
    assert info["run/won"] is False and info["run/ante"] == 8 and info["run/blinds_beaten"] == 0
    assert reward == pytest.approx(env.r_step + env.r_loss)


# ---------------------------------------------------------------- K1, K2
def test_k1_cache_follows_reset_and_every_step():
    env = RunWrapper(make_base_env())
    env.reset(seed=710301)
    g1 = env.cache.game
    assert env._phase() == "blind_select"  # noqa: SLF001
    _select_blind(env)
    assert env._phase() == "selecting_hand" and env.cache.game is env.unwrapped.live_game  # noqa: SLF001
    env.reset(seed=710302)
    assert env.cache.game is not g1 and env._phase() == "blind_select" and env._ante() == 1  # noqa: SLF001
    # a step taken on the base env behind the wrapper's back (as a scripted controller may) is seen after invalidate
    env.unwrapped.step(next(i for i, a in enumerate(env.action_table) if a.action_type == ActionType.SelectBlind))
    env.cache.invalidate()
    assert env._phase() == "selecting_hand"  # noqa: SLF001


def test_k2_at_most_one_hand_read_per_step_none_outside_hand_play(monkeypatch):
    reads = []
    orig = Game.hand

    def counting(self):
        reads.append(1)
        return orig.fget(self)

    monkeypatch.setattr(Game, "hand", property(counting))
    env = RunWrapper(make_base_env())
    rng = np.random.default_rng(710401)
    per_step, outside, steps = [], 0, 0
    for seed in range(710401, 710411):
        reads.clear()
        env.reset(seed=seed)
        done = False
        while not done:
            for _ in range(3):                        # three readers in one step (RunWrapper, HandSummary, a policy)
                env.cache.hand
            env.action_masks()
            phase = env._phase()  # noqa: SLF001
            per_step.append(len(reads))
            if phase != "selecting_hand":
                outside += len(reads)
            reads.clear()
            _, _, term, trunc, _ = env.step(int(rng.choice(np.flatnonzero(env.action_masks()))))
            steps += 1
            done = term or trunc
    assert steps > 50 and max(per_step) <= 1 and outside == 0
    assert sum(per_step) > 0


def test_k2_aura_and_cache_share_one_read(monkeypatch):
    """With an Aura held in hand play the expansion and the cache read the hand once between them."""
    reads = []
    orig = Game.hand
    monkeypatch.setattr(Game, "hand", property(lambda self: (reads.append(1), orig.fget(self))[1]))
    for c in S.lines(S.case_files()[0] if S.case_files() else S.require("")):
        if c["variant"].startswith("held_aura_hand9") or c["variant"] == "held:c_aura":
            if c["phase"] != "selecting_hand":
                continue
            env = RunWrapper(make_base_env())
            env.reset(seed=710002)
            reads.clear()
            S.install_game(env, S.game_from_snap(S.case_snap(c)))
            assert any(a.action_type == 11 and a.card_target for a in env.action_table)   # Aura expanded
            env.cache.hand
            env.cache.hand
            assert len(reads) == 1
            return
    pytest.skip("no Aura hand-play case in the first case file")


_RANK = {"2": 2, "3": 3, "4": 4, "5": 5, "6": 6, "7": 7, "8": 8, "9": 9, "10": 10, "Jack": 10, "Queen": 10, "King": 10,
         "Ace": 11}   # 42404f6 Card.get_nominal for an undebuffed card (base nominal)


def test_game_outcome_identical_under_both_tables():
    """test_full_combo_table.py lockstep on 0.2.3 (seeds 710001-710004): the same card choices under the full and the
    legacy table give the same chips, dollars and phases; the change touches only the enumeration."""
    for seed in (710001, 710002, 710003, 710004):
        envs = [RunWrapper(make_base_env(seed_prefix="T", full_combos=f)) for f in (True, False)]
        for e in envs:
            e.reset(seed=seed)
        decisions = 0
        for _ in range(40):
            bw.set_combo_budget(True)
            tables = [e.action_table for e in envs]
            if not all(tables):
                break
            plays = [{tuple(a.card_target): i for i, a in enumerate(t) if a.action_type == ActionType.PlayHand} for t in tables]
            if plays[0]:
                hand = envs[0].cache.hand
                want = tuple(sorted(sorted(range(len(hand)), key=lambda k: -_RANK[hand[k].rank])[:5]))
                if want not in plays[1]:
                    want = next(c for c in plays[0] if c in plays[1])
                idx = [plays[0][want], plays[1][want]]
                decisions += 1
            else:
                idx = [next(i for i, a in enumerate(t) if a.action_type not in IDLE_ACTION_TYPES) for t in tables]
            outs = []
            for e, i, full in zip(envs, idx, (True, False)):
                bw.set_combo_budget(full)                 # process-wide: each env enumerates under its own budget
                outs.append(e.step(i))
            states = [(e.cache.state.chips, e.cache.dollars, e._phase()) for e in envs]  # noqa: SLF001
            assert states[0] == states[1], (seed, states)
            if any(o[2] or o[3] for o in outs):
                break
        assert decisions >= 3
    bw.make_base_env()
