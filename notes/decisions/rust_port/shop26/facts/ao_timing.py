import sys, time, itertools, random, json
from fractions import Fraction
WT = "/home/lostcase/.t3/worktrees/balatro_rl/joker-order-training-pl-959a930212052f25"
sys.path[:0] = [WT + "/scripts", "/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/native/python"]
import joker_order_rule as jor
from native_vec_env import NativeVecEnv
# 1) target() on synthetic boards of n jokers (mix of plus / x / copy / neutral)
kinds = [("j_joker","plus",Fraction(4),Fraction(1)),("j_cavendish","x",Fraction(0),Fraction(3)),("j_blueprint","copy",0,1),
         ("j_brainstorm","copy",0,1),("j_duo","x",0,Fraction(2)),("j_jolly","plus",Fraction(8),1),("j_egg","",0,1)]
for n in (2,3,4,5,6):
    rng = random.Random(n); ts=[]
    for rep in range(30):
        b = []
        for s in range(n):
            k = rng.choice(kinds); b.append(jor.Joker(sid=s, key=k[0], kind=k[1], plus=Fraction(k[2]), x=Fraction(k[3]),
                                                  edition=rng.choice(["","","holo","polychrome"])))
        t=time.perf_counter(); jor.target(b); ts.append(time.perf_counter()-t)
    ts.sort(); print(f"target n={n}: median {ts[len(ts)//2]*1e3:.2f} ms, max {ts[-1]*1e3:.2f} ms")
# 2) env calls: snapshot_of / table_of / mask_of / step_one cost
import native_vec_env as nve
from balatro_native import _native
class V(nve.NativeVecEnv):
    def __init__(self):
        self._vec = _native.NativeVecEnv(["TIMEx0"], 640, 600, True, True, 6, 1, None, True, 32)
        self._n_actions=640
        self.envs=[type("E",(),{"_shapes":None})()]
v = V()
import balatro_native as bn
shapes=None
raw,_=v._vec.reset([None])
import numpy as np
rng = np.random.default_rng(0)
snap, tab, steps, phases = [], [], [], {}
for k in range(400):
    t=time.perf_counter(); d = v.snapshot_of(0); snap.append(time.perf_counter()-t)
    t=time.perf_counter(); tb = v.table_of(0); m = v.mask_of(0); tab.append(time.perf_counter()-t)
    ph = v.phase_of(0); phases[ph]=phases.get(ph,0)+1
    legal = np.flatnonzero(np.frombuffer(v._vec.action_masks_one(0),dtype=np.uint8))
    a = int(rng.choice(legal))
    t=time.perf_counter(); o,r,term,trunc,info = v._vec.step_one(0, a); steps.append(time.perf_counter()-t)
    if term or trunc: v._vec.reset_one(0, None)
    if k==0: print("snapshot json bytes:", len(json.dumps(d)))
med=lambda x: sorted(x)[len(x)//2]*1e3
print(f"snapshot_of median {med(snap):.2f} ms; table+mask {med(tab):.2f} ms; step_one_arrays median {med(steps):.2f} ms; phases {phases}")
# 3) board_ctx + classify on a real snapshot
t=time.perf_counter()
for _ in range(100): ctx = jor.board_ctx(d); [jor.classify(c, ctx) for c in d['areas']['jokers']]
print(f"board_ctx+classify {(time.perf_counter()-t)*10:.3f} ms")
