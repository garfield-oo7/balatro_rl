import json, os, sys, dataclasses
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); S0 = os.path.dirname(HERE)
sys.path[:0] = [S0, os.path.join(S0, "upstream_0ca1802"), os.path.expanduser("~/.t3/worktrees/balatro_rl/pre-rust-port/scripts")]
import convert, canon, balatro_wrappers as bw
from jackdaw.engine.game import step as py_step
from jackdaw.engine import actions as A
def act(t):
    name, *vals = t; cls = getattr(A, name)
    return cls(**{f.name: (tuple(v) if isinstance(v, list) else v) for f, v in zip(dataclasses.fields(cls), vals)})
seed=int(sys.argv[1]); rows=[json.loads(l) for l in open(f"/tmp/jru/wb/w{seed}.jsonl")]
env = bw.BalatroGymnasiumEnv(adapter_factory=bw.DirectAdapter); env.reset(seed=seed); gs = env._inner._adapter._gs
for r in rows[:3]:
    a = json.loads(json.dumps(canon.to_json_compatible(convert.py_state_to_snapshot(gs))))
    print(r["t"], canon.diff(a, r["snap"], limit=8))
    if r["action"] is None: break
    gs = py_step(gs, act(r["action"]))
