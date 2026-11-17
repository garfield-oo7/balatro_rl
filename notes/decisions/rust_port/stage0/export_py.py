"""Export a 42404f6 state (fresh env reset, then optional select_blind) as JSON. Usage: export_py.py SEED OUT [select]"""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "upstream_0ca1802"))
import convert, canon
from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter
env = BalatroGymnasiumEnv(adapter_factory=DirectAdapter); env.reset(seed=int(sys.argv[1]))
ad = env._inner._adapter
if len(sys.argv) > 3:
    from jackdaw.engine.actions import SelectBlind
    ad._gs = __import__("jackdaw.engine.game", fromlist=["step"]).step(ad._gs, SelectBlind()) if False else ad._gs
gs = ad._gs
print("seed str", gs["rng"]._state["seed"], "phase", gs["phase"])
json.dump(canon.to_json_compatible(convert.py_state_to_snapshot(gs)), open(sys.argv[2], "w"))
