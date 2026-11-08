"""Where does one env step go? Single process, run07's env stack (honest menu), random legal actions."""
import cProfile, pstats, sys, time, io
sys.path.insert(0, "/home/lostcase/personal_projects/balatro_rl/scripts")
import numpy as np
from train_ppo_baseline import make_env
env = make_env(0, True, 600, wrapped=True, honest_menu=True)()
rng = np.random.default_rng(0)
obs, _ = env.reset(seed=123)
# warm up
for _ in range(300):
    m = env.action_masks(); obs, r, t, tr, _ = env.step(int(rng.choice(np.flatnonzero(m))))
    if t or tr: obs, _ = env.reset()
N = 3000
t_mask = t_step = 0.0; steps = 0
pr = cProfile.Profile(); pr.enable()
t0 = time.perf_counter()
for _ in range(N):
    a = time.perf_counter(); m = env.action_masks(); b = time.perf_counter()
    obs, r, t, tr, _ = env.step(int(rng.choice(np.flatnonzero(m)))); c = time.perf_counter()
    t_mask += b - a; t_step += c - b; steps += 1
    if t or tr: obs, _ = env.reset()
pr.disable()
tot = time.perf_counter() - t0
print(f"env stack: {steps/tot:.0f} steps/s single process; per step {1e3*tot/steps:.3f} ms = action_masks {1e3*t_mask/steps:.3f} + step {1e3*t_step/steps:.3f}")
s = io.StringIO(); pstats.Stats(pr, stream=s).sort_stats("tottime").print_stats(22); print(s.getvalue()[:6000])
