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


def test_table_built_under_the_bell_keeps_every_combo_in_order():
    """jackdaw 42404f6 (issue #31) drops combos without the forced card from the action table itself, which moves every
    later index; our networks and the slot head read index k as the k-th combo of the hand. The wrapper keeps the full
    table (install_full_card_table) and leaves legality to the mask. The table is rebuilt from the engine's mask with
    the flag set (a SortHandRank step), the path a real Bell round takes."""
    from itertools import combinations
    env = RunWrapper(make_base_env(seed_prefix="BELL"))
    env.reset(seed=100001)
    base = env.env
    base.step(next(i for i, a in enumerate(base._action_table) if a.action_type == ActionType.SelectBlind))  # noqa: SLF001
    assert len(env.raw_state["hand"]) == 8
    env.raw_state["hand"][3].ability["forced_selection"] = True
    _, _, term, trunc, _ = base.step(next(i for i, a in enumerate(base._action_table)  # noqa: SLF001
                                          if a.action_type == ActionType.SortHandRank))
    assert not (term or trunc)
    forced = env.forced_card_index()
    assert forced is not None
    every = [c for k in range(1, 6) for c in combinations(range(8), k)]
    table = base._action_table  # noqa: SLF001
    for t in (ActionType.PlayHand, ActionType.Discard):
        assert [tuple(a.card_target) for a in table if a.action_type == t] == every     # 218, index k = k-th combo
    mask = env.action_masks()
    legal = [a for i, a in enumerate(table) if mask[i] and a.action_type in (ActionType.PlayHand, ActionType.Discard)]
    assert len(legal) == 2 * 99 and all(forced in tuple(a.card_target) for a in legal)
    env.step(next(i for i, a in enumerate(table) if mask[i] and a.action_type == ActionType.PlayHand))
