"""Probe 2 (seed SPECPROBE1): targeted UseConsumable in the Rust Gym table; Aura's target info."""
from jackdaw.core import GameBuilder
from jackdaw.env.action_space import get_consumable_target_info
h = GameBuilder(seed="SPECPROBE1").select_blind().consumable("c_talisman").consumable("c_aura").build()
for i, c in enumerate(h.consumables): print(c.key, "target info (min,max,needs)", get_consumable_target_info(h, "consumables", i))
print([a for a in h.legal_actions() if type(a).__name__ == "UseConsumable"])
from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter, ActionType
e = BalatroGymnasiumEnv(adapter_factory=DirectAdapter); e.reset(seed=987654)
t = e._action_table; print(type(t).__name__, len(t), t[0], hasattr(t, "__getitem__"))
