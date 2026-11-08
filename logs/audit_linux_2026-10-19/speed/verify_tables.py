import sys, os, subprocess, json
sys.path.insert(0, "/home/lostcase/personal_projects/balatro_rl/scripts")
import numpy as np
from train_ppo_baseline import make_env
def run(n=3000):
    env = make_env(0, True, 600, True, honest_menu=True)()
    rng = np.random.default_rng(0); env.reset(seed=123); tables = []
    import time; t0 = time.perf_counter()
    for _ in range(n):
        m = env.action_masks(); tables.append([(fa.action_type, fa.card_target, fa.entity_target) for fa in env.unwrapped._action_table])
        _, _, t, tr, _ = env.step(int(rng.choice(np.flatnonzero(m))))
        if t or tr: env.reset()
    return n / (time.perf_counter() - t0), tables
if __name__ == "__main__":
    sps, tabs = run()
    import pickle; open(sys.argv[1], "wb").write(pickle.dumps(tabs)); print(f"{os.environ.get('BALATRO_FAST_ENUM','1')}: {sps:.0f} steps/s, {len(tabs)} tables")
