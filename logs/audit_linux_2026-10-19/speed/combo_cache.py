"""Cache jackdaw's card-combo enumeration: same tables, fewer Python loops. Measures and verifies."""
import sys, time, functools
sys.path.insert(0, "/home/lostcase/personal_projects/balatro_rl/scripts")
import numpy as np
import jackdaw.env.gymnasium_wrapper as _jw
from jackdaw.env.game_spec import FactoredAction
from train_ppo_baseline import make_env

def run(n=3000, variant="base"):
    env = make_env(0, True, 600, True, honest_menu=True)()
    rng = np.random.default_rng(0)
    obs, _ = env.reset(seed=123)
    tables = []
    t0 = time.perf_counter()
    for _ in range(n):
        m = env.action_masks()
        table = env.unwrapped._action_table
        tables.append([(fa.action_type, fa.card_target, fa.entity_target) for fa in table])
        obs, r, t, tr, _ = env.step(int(rng.choice(np.flatnonzero(m))))
        if t or tr: obs, _ = env.reset()
    dt = time.perf_counter() - t0
    env.close()
    return n / dt, tables

orig = _jw._card_combos
base_sps, base_tables = run()

# variant 1: cache the combo tuples per (legal cards, min, max)
@functools.lru_cache(maxsize=4096)
def _combos_cached(legal: tuple, lo: int, hi: int):
    return orig(np.array(legal, dtype=np.int64), lo, hi)
def card_combos_v1(legal_cards, min_select, max_select):
    return _combos_cached(tuple(int(c) for c in legal_cards), int(min_select), int(max_select))
_jw._card_combos = card_combos_v1
v1_sps, v1_tables = run()
print(f"baseline {base_sps:.0f} steps/s; combo cache {v1_sps:.0f} steps/s; tables identical: {v1_tables == base_tables}; cache {_combos_cached.cache_info()}")
_jw._card_combos = orig
