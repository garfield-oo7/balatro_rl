"""Real lockstep measurement: SubprocVecEnv (non-daemon workers) x n_envs, a scratch ScriptedShopWrapper
running shop C inside env.step, run07_s1 greedy as the agent. Prints agent steps/s.
usage: loop_bench.py <cfg: orig|pool4pf|pool8pf> <n_envs> <seconds> [dummy]"""
import multiprocessing as mp, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, "/Users/garfield007/personal_projects/balatro_rl/scripts")
import gymnasium as gym
import numpy as np


class ScriptedShopWrapper(gym.Wrapper):
    def __init__(self, env, index, cfg):
        super().__init__(env)
        import scripted_shop as ss
        self.ss, self.index, self.cfg, self.n_ep = ss, index, cfg, 0
        pf = cfg.endswith("pf"); self.h = int(cfg.rstrip("pf")[4:]) if cfg.startswith("pool") else 0
        if cfg != "orig":
            import fastval
            ss.Valuation = fastval.FastValuation
            self.fastval = fastval
            self.ctrl = (fastval.PrefetchController if pf else ss.ShopController)("C")
        else:
            self.ctrl = ss.ShopController("C")
        self.scripted_steps = 0

    def _ensure_pool(self):
        if self.h and self.fastval.FastValuation.pool is None:
            self.fastval.FastValuation.pool = self.fastval.HandPool(self.h, ctx="spawn")

    def action_masks(self):
        return self.env.action_masks()

    def reset(self, *, seed=None, options=None):
        obs, info = self.env.reset(seed=seed, options=options)
        self.n_ep += 1
        self.ctrl.start(seed if isinstance(seed, int) else self.index * 10_000_000 + self.n_ep)
        return obs, info

    def step(self, a):
        env, ctrl = self.env, self.ctrl
        raw, phase = env.raw_state, env._phase()
        ctrl.observe(raw, phase)
        table = env.action_table
        if int(a) < len(table):
            ctrl.record_action(raw, phase, table[int(a)])
        obs, r, term, trunc, info = env.step(int(a))
        total = float(r)
        while not (term or trunc):
            raw, phase = env.raw_state, env._phase()
            ctrl.observe(raw, phase)
            if phase not in self.ss.SHOP_PHASES:
                break
            self._ensure_pool()
            mask, table = env.action_masks(), env.action_table
            a2, rule = ctrl.act(raw, phase, mask, table)
            ctrl.record_action(raw, phase, table[a2], rule)
            obs, r, term, trunc, info = env.step(int(a2))
            total += float(r); self.scripted_steps += 1
        return obs, total, term, trunc, info


def make(index, cfg):
    def _init():
        from evaluate import make_env
        return ScriptedShopWrapper(make_env(honest_menu=True), index, cfg)
    return _init


if __name__ == "__main__":
    from stable_baselines3.common.vec_env import SubprocVecEnv, DummyVecEnv
    from stable_baselines3.common.vec_env.subproc_vec_env import _worker, CloudpickleWrapper
    from sb3_contrib import MaskablePPO
    from sb3_contrib.common.maskable.utils import get_action_masks

    class NonDaemonSubprocVecEnv(SubprocVecEnv):
        """SB3's SubprocVecEnv with daemon=False workers, so a worker may own a helper pool."""
        def __init__(self, env_fns, start_method="forkserver"):
            self.waiting = self.closed = False
            ctx = mp.get_context(start_method)
            self.remotes, self.work_remotes = zip(*[ctx.Pipe() for _ in env_fns], strict=True)
            self.processes = []
            for work_remote, remote, env_fn in zip(self.work_remotes, self.remotes, env_fns, strict=True):
                p = ctx.Process(target=_worker, args=(work_remote, remote, CloudpickleWrapper(env_fn)), daemon=False)
                p.start(); self.processes.append(p); work_remote.close()
            self.remotes[0].send(("get_spaces", None))
            observation_space, action_space = self.remotes[0].recv()
            from stable_baselines3.common.vec_env.base_vec_env import VecEnv
            VecEnv.__init__(self, len(env_fns), observation_space, action_space)

    cfg, n_envs, seconds = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
    dummy = len(sys.argv) > 4 and sys.argv[4] == "dummy"
    fns = [make(i, cfg) for i in range(n_envs)]
    vec = DummyVecEnv(fns) if dummy else NonDaemonSubprocVecEnv(fns)
    model = MaskablePPO.load("/Users/garfield007/personal_projects/balatro_rl/runs/run07_s1/final.zip", device="cpu")
    obs = vec.reset()
    t0 = time.perf_counter(); steps = 0; eps = 0; warm = None; warm_steps = 0
    while True:
        masks = get_action_masks(vec)
        actions, _ = model.predict(obs, action_masks=masks, deterministic=True)
        obs, rew, dones, infos = vec.step(actions)
        steps += n_envs; eps += int(dones.sum())
        now = time.perf_counter() - t0
        if warm is None and now > 15:          # pools are started lazily; measure after warm-up
            warm, warm_steps = now, steps
        if now > seconds:
            break
    rate = (steps - warm_steps) / (now - warm)
    print(f"{'Dummy' if dummy else 'Subproc'}VecEnv n_envs={n_envs} cfg={cfg}: {rate:.0f} agent steps/s over {now-warm:.0f}s "
          f"({(now-warm)/((steps-warm_steps)/n_envs)*1e3:.0f} ms per vector step), episodes done {eps}, 5M steps = {5e6/rate/3600:.1f} h", flush=True)
    vec.close()
