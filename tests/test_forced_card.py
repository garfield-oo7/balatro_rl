"""Wrapper note 6: under Cerulean Bell every legal play/discard includes the forced card."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402


def test_mask_keeps_only_combos_with_the_forced_card():
    env = RunWrapper(make_base_env(seed_prefix="BELL"))
    env.reset(seed=100001)
    table = env.env._action_table  # noqa: SLF001
    env.step(next(i for i, a in enumerate(table) if a.action_type == ActionType.SelectBlind))
    hand = env.raw_state["hand"]
    hand[3].ability["forced_selection"] = True          # what the engine does under Cerulean Bell
    assert env.forced_card_index() == 3
    mask = env.action_masks()
    table = env.env._action_table  # noqa: SLF001
    legal = [table[i] for i in range(len(table)) if mask[i]]
    assert legal and all(3 in tuple(a.card_target) for a in legal if a.action_type in (ActionType.PlayHand, ActionType.Discard))
    assert sum(1 for a in legal if a.action_type == ActionType.PlayHand) == 99   # combos of 8 containing one fixed card, sizes 1..5
    # and stepping a legal one does not raise
    env.step(next(i for i in range(len(table)) if mask[i] and table[i].action_type == ActionType.PlayHand))
