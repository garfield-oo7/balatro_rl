"""RunWrapper must end the episode (truncated) instead of crashing when jackdaw has no legal action."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from balatro_wrappers import make_env  # noqa: E402


def test_empty_action_table_truncates_with_honest_metrics():
    env = make_env(seed_prefix="TEST")
    obs, _ = env.reset(seed=1)
    env.env._action_table = []            # the state run03 hit at 3.19M steps
    assert not env.action_masks().any()   # all-false mask: sb3-contrib would sample any index
    obs2, reward, terminated, truncated, info = env.step(437)
    assert truncated and not terminated
    assert reward == env.r_step           # no win bonus, no loss penalty
    assert info["run/blinds_beaten"] == 0 and info["run/ante"] == 1 and info["run/won"] is False
    rec = info["run/dead_end"]
    assert rec["action"] == 437 and rec["table_len"] == 0 and rec["phase"] == "blind_select"
    assert all(np.array_equal(obs[k], obs2[k]) for k in obs)   # last observation is returned again
    # the env is still usable
    obs3, _ = env.reset(seed=2)
    assert env.action_masks().any()


def test_normal_step_unchanged():
    env = make_env(seed_prefix="TEST")
    env.reset(seed=1)
    mask = env.action_masks()
    _, reward, terminated, truncated, info = env.step(int(np.flatnonzero(mask)[0]))
    assert reward == env.r_step and not terminated and not truncated and "run/dead_end" not in info
