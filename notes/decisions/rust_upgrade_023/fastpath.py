from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter
import jackdaw.env.game_interface as gi
e = BalatroGymnasiumEnv(adapter_factory=DirectAdapter)
obs, info = e.reset(seed=987654)   # not a panel/pilot seed
print("_inner", e._inner, "_core", type(e._core).__name__, "table", type(e._action_table).__name__, "info keys", list(info))
obs, r, te, tr, info = e.step(0)
print("step info keys", list(info)); print("game", type(e.game).__name__, e.game.phase, len(e.game.hand))
print("adapters", [n for n in dir(gi) if n.endswith("Adapter")])
