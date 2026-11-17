import importlib.metadata as m
from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter, ActionType
e = BalatroGymnasiumEnv(adapter_factory=DirectAdapter)
print(m.version("jackdaw"), {k: v.shape for k, v in e.observation_space.spaces.items()}, e.action_space)
print(len(ActionType), [a.name for a in ActionType])
