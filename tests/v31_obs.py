"""Test and benchmark inputs for V31Policy before the native hand_cap option lands (v3.1 build plan, Track P).

`hand_cap16` turns real obs v3 observations (hand_cap 8) into the hand_cap 16 contract of build plan section 2:
hand_card padded to 16 rows, entity_counts' hand high 16, and hand_refs (436, 6) rebuilt from slot_head.layout_tables
(H1 says the native key equals it for hands of at most 8 cards); hand_refs is zero outside hand play and wherever
slot_head turns its head off (a hand-size setting or a hand above 8 cards). `play` collects real observations from
the native env with a mixed scripted player.
"""
from __future__ import annotations

import gymnasium as gym
import numpy as np
import torch as th

from slot_head import N_SLOTS, slot_layout

CAP = 16
REF_WIDTH = 6


def v31_space(v3_space: gym.spaces.Dict, rows: int = CAP) -> gym.spaces.Dict:
    """The obs v3 space with hand_card (rows, 15), entity_counts' hand high `rows` and hand_refs Box(0, rows + 1,
    (436, 6)) (rows + 1: a selected card past the last row)."""
    sp = dict(v3_space.spaces)
    sp["hand_card"] = gym.spaces.Box(-np.inf, np.inf, (rows, sp["hand_card"].shape[1]), np.float32)
    high = sp["entity_counts"].high.copy()
    high[0] = rows
    sp["entity_counts"] = gym.spaces.Box(0, high, high.shape, np.float32)
    sp["hand_refs"] = gym.spaces.Box(0, rows + 1, (N_SLOTS, REF_WIDTH), np.float32)
    return gym.spaces.Dict(sp)


def refs_of(obs: dict[str, np.ndarray]) -> np.ndarray:
    """(B, 436, 6) hand_refs of a batch of 8-row obs v3 observations (module docstring)."""
    kind, sel, on = slot_layout({k: th.as_tensor(obs[k]) for k in ("global", "entity_counts", "v3")})
    pos = sel.numpy() * np.arange(1, sel.shape[2] + 1)            # one-based positions, 0 where not selected
    pos = np.sort(np.where(pos > 0, pos, 99), axis=2)[..., :5]
    refs = np.concatenate([kind.numpy()[..., None], np.where(pos == 99, 0, pos)], 2).astype(np.float32)
    return refs * on.numpy()[:, None, None]


def hand_cap16(obs: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    out = dict(obs)
    hc = obs["hand_card"]
    out["hand_card"] = np.concatenate([hc, np.zeros((hc.shape[0], CAP - hc.shape[1], hc.shape[2]), hc.dtype)], 1)
    out["hand_refs"] = refs_of(obs)
    return out


def play(n: int, prefix: str = "V31OBS", seed: int = 0) -> tuple[dict[str, np.ndarray], np.ndarray]:
    """n consecutive decisions of one native obs v3 env (v3 reward, visit cap 30) and their masks. The player takes the
    best menu play 3 times in 4 in hand play (so games reach shops), else a uniform legal action."""
    from native_vec_env import NativeVecEnv
    from v3_shapes import ACTIONS_V3
    env = NativeVecEnv([prefix], honest_menu=True, discard_menu=True, actions=ACTIONS_V3, max_steps=1000, threads=1,
                       shop_actions=True, obs_version="v3", reward_mode="v3", shop_visit_cap=30)
    g = np.random.default_rng(seed)
    o = env.reset()
    rows, masks = [], []
    for _ in range(n):
        m = env.action_masks()[0]
        rows.append({k: v[0].copy() for k, v in o.items()})
        masks.append(m)
        legal = np.flatnonzero(m)
        best = legal[np.argmax(o["menu"][0][legal])]
        hand = o["global"][0][1] > 0.5 and o["menu"][0][best] > 0
        a = int(best) if hand and g.random() < 0.75 else int(g.choice(legal))
        o, _r, _d, _ = env.step(np.array([a]))
    env.close()
    return {k: np.stack([r[k] for r in rows]) for k in rows[0]}, np.stack(masks)
