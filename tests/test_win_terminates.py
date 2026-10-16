"""Wrapper note 7: beating the Ante 8 boss ends the episode as a win, even though jackdaw keeps playing."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402


def test_won_flag_ends_the_episode_with_the_win_reward():
    env = RunWrapper(make_base_env(seed_prefix="WIN"))
    env.reset(seed=100001)
    table = env.env._action_table  # noqa: SLF001
    env.step(next(i for i, a in enumerate(table) if a.action_type == ActionType.SelectBlind))
    env.raw_state["won"] = True                      # what the engine does when the Ante 8 boss falls
    table = env.env._action_table  # noqa: SLF001
    idx = next(i for i, a in enumerate(table) if a.action_type == ActionType.PlayHand)
    _, reward, terminated, truncated, info = env.step(idx)
    assert terminated and not truncated
    assert info["run/won"] is True
    assert reward >= env.r_win - 1                   # +10 minus the step cost (and whatever the hand earned)
