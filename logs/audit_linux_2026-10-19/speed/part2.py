"""(1) quiet re-measure: baseline vs combo cache vs cached FactoredAction lists, identity checked;
(2) subproc round-trip costs: step vs env_method('action_masks'); (3) policy input size."""
def main():
    import sys, time, functools
    sys.path.insert(0, "/home/lostcase/personal_projects/balatro_rl/scripts")
    import numpy as np
    import jackdaw.env.gymnasium_wrapper as _jw
    from jackdaw.env.game_spec import FactoredAction
    from train_ppo_baseline import make_env, preload_forkserver

    def run(n=3000):
        env = make_env(0, True, 600, True, honest_menu=True)()
        rng = np.random.default_rng(0); env.reset(seed=123); tables = []
        t0 = time.perf_counter()
        for _ in range(n):
            m = env.action_masks(); tables.append([(fa.action_type, fa.card_target, fa.entity_target) for fa in env.unwrapped._action_table])
            _, _, t, tr, _ = env.step(int(rng.choice(np.flatnonzero(m))))
            if t or tr: env.reset()
        return n / (time.perf_counter() - t0), tables

    orig_combos, orig_enum = _jw._card_combos, _jw.BalatroGymnasiumEnv._enumerate_actions
    b_sps, b_tab = run()
    @functools.lru_cache(maxsize=4096)
    def _cc(legal, lo, hi): return orig_combos(np.array(legal, dtype=np.int64), lo, hi)
    _jw._card_combos = lambda legal_cards, lo, hi: _cc(tuple(int(c) for c in legal_cards), int(lo), int(hi))
    v1_sps, v1_tab = run()
    # v2: also cache the FactoredAction lists for the card-only block (frozen dataclass -> shareable)
    @functools.lru_cache(maxsize=4096)
    def _fa_list(t, legal, lo, hi): return [FactoredAction(action_type=t, card_target=c) for c in _cc(legal, lo, hi)]
    def enum_v2(self, mask, info):
        if len(_jw._CARD_ONLY_TYPES & {t for t in range(len(mask.type_mask)) if mask.type_mask[t]}) and _jw.CARD_COMBO_BUDGET >= 218:
            pass
        actions = []; tm = mask.type_mask
        for t in range(len(tm)):
            if not tm[t]: continue
            if t in _jw._CARD_ONLY_TYPES:
                legal = tuple(int(c) for c in np.nonzero(mask.card_mask)[0])
                combos = _fa_list(t, legal, int(mask.min_card_select), int(mask.max_card_select))
                if len(combos) > _jw.CARD_COMBO_BUDGET:
                    combos = _jw._subsample(combos, _jw.CARD_COMBO_BUDGET, self._rng)
                actions.extend(combos)
            else:
                # everything else: fall back to the original for just this type by masking the others
                sub = type(mask)(**{**mask.__dict__, "type_mask": np.array([i == t for i in range(len(tm))])}) if hasattr(mask, "__dict__") else None
                actions.extend(orig_enum(self, sub, info) if sub is not None else [])
        if len(actions) > _jw.MAX_ACTIONS: actions = _jw._subsample(actions, _jw.MAX_ACTIONS, self._rng)
        return actions
    try:
        _jw.BalatroGymnasiumEnv._enumerate_actions = enum_v2
        v2_sps, v2_tab = run(); v2_ok = v2_tab == b_tab
    except Exception as e:
        v2_sps, v2_ok = 0, f"failed: {e!r}"
    _jw.BalatroGymnasiumEnv._enumerate_actions = orig_enum
    print(f"single process: baseline {b_sps:.0f} | combo cache {v1_sps:.0f} (identical {v1_tab == b_tab}) | + FactoredAction cache {v2_sps:.0f} (identical {v2_ok})")
    _jw._card_combos = orig_combos

    from stable_baselines3.common.vec_env import SubprocVecEnv
    preload_forkserver()
    venv = SubprocVecEnv([make_env(i, True, 600, True, honest_menu=True) for i in range(8)])
    obs = venv.reset()
    import pickle
    print("obs bytes per env (pickled):", len(pickle.dumps({k: v[0] for k, v in obs.items()})), "| keys:", {k: v.shape[1:] for k, v in obs.items()})
    rng = np.random.default_rng(0)
    t_step = t_mask = 0.0
    for i in range(300):
        a = time.perf_counter(); masks = np.stack(venv.env_method("action_masks")); b = time.perf_counter()
        acts = [int(rng.choice(np.flatnonzero(m))) for m in masks]
        venv.step(np.array(acts)); c = time.perf_counter()
        t_mask += b - a; t_step += c - b
    print(f"subproc 8 envs, per vector step: env_method(action_masks) {1e3*t_mask/300:.2f} ms, step {1e3*t_step/300:.2f} ms")
    venv.close()


if __name__ == '__main__':
    main()