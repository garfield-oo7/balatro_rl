"""Learner side: with 8 subproc envs, how long is a rollout (env + inference + IPC) vs the PPO update?"""
def main():
    import sys, time, os
    sys.path.insert(0, "/home/lostcase/personal_projects/balatro_rl/scripts")
    import torch
    threads = int(sys.argv[1]); torch.set_num_threads(threads)
    from train_ppo_baseline import make_env, preload_forkserver
    from stable_baselines3.common.vec_env import SubprocVecEnv
    from sb3_contrib import MaskablePPO
    from scored_menu import ScoredMenuPolicy
    preload_forkserver()
    env = SubprocVecEnv([make_env(i, True, 600, True, honest_menu=True) for i in range(8)])
    model = MaskablePPO(ScoredMenuPolicy, env, n_steps=512, batch_size=1024, learning_rate=3e-4, ent_coef=0.01, gamma=0.99, seed=0, verbose=0)
    tc = tt = 0.0; nc = 0
    orig_c, orig_t = model.collect_rollouts, model.train
    def c(*a, **k):
        nonlocal tc, nc; t0 = time.perf_counter(); r = orig_c(*a, **k); tc += time.perf_counter() - t0; nc += 1; return r
    def t(*a, **k):
        nonlocal tt; t0 = time.perf_counter(); r = orig_t(*a, **k); tt += time.perf_counter() - t0; return r
    model.collect_rollouts, model.train = c, t
    model.learn(total_timesteps=4096 * 4)
    # drop the first rollout (startup) by measuring a second batch
    tc = tt = 0.0; nc = 0
    t0 = time.perf_counter(); model.learn(total_timesteps=4096 * 4, reset_num_timesteps=False); tot = time.perf_counter() - t0
    print(f"threads={threads}: per rollout of 4096 steps: collect {tc/nc:.2f}s, train {tt/nc:.2f}s, total {tot/nc:.2f}s -> {4096*nc/tot:.0f} steps/s")
    # inference cost alone: one vector forward with the real obs
    obs = env.reset(); masks = env.env_method("action_masks")
    import numpy as np
    m = np.stack(masks)
    t0 = time.perf_counter()
    for _ in range(200): model.predict(obs, action_masks=m, deterministic=False)
    print(f"  policy.predict batch 8: {1e3*(time.perf_counter()-t0)/200:.2f} ms per vector step")
    t0 = time.perf_counter()
    for _ in range(200): env.step_wait() if False else None
    env.close()


if __name__ == '__main__':
    main()