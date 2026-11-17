"""Stage 2 steps 6-8 follow-up 1, 42404f6 side (py-42404f6, one core): face-down cards in hand outside hand play.

42404f6's honest summary counts face-down hand cards ([60]) in every phase. The natural case is a game over under a
face-down boss (step 11's 760014 dm t=75, The Fish). This script makes more: it reruns the 2.1 honest golden walk
(golden_py.golden_walk, seeds 751001 + k, prefix GOLD, default_rng(2026), the frozen `inject`) with the exporter's
step hook, and at every recorded state outside hand play that holds a hand (pack_opening, game_over; round_eval, shop
and blind_select hold none in either engine, counted) it turns hand positions 0 and 3 face down (`facing = "back"`,
as the frozen SWAP states do), records the converted state and 42404f6's full observation (the frozen test helper
`_all_obs`), and turns them back before the walk's next step. The walk itself is checked unchanged: the walk's own
observations equal honest_arrays_120.npz. Follow-up 3 (council round 1): each record also holds `obs_record`
(exporter.obs_record, the source state's fields), which the Rust side passes to `install_game`.

Usage: facedown_phases_py.py DATA_DIR OUT.jsonl.gz      (DATA_DIR = the 2.1 data, holding honest_arrays_120.npz)
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import golden_py as G  # noqa: E402  (puts the frozen scripts and tests on sys.path)
import exporter as X  # noqa: E402
from hand_features import HandSummaryWrapper  # noqa: E402
from jackdaw.engine import card as card_module  # noqa: E402

PHASES_WITH_HAND = ("pack_opening", "game_over")
OUT_OF_HAND_PLAY = ("pack_opening", "game_over", "round_eval", "shop", "blind_select")


def main() -> None:
    data, out = Path(sys.argv[1]), sys.argv[2]
    arrays = np.load(data / "honest_arrays_120.npz")
    trackers: dict[int, X.Tracker] = {}
    tracker_of = lambda env: trackers.setdefault(id(env), X.Tracker())  # noqa: E731
    counts, rows, walk_obs = collections.Counter(), [], []

    def record(seed, t, env, obs):
        assert not X.forbidden(seed)
        walk_obs.append({k: np.array(obs[k], copy=True) for k in G.HONEST_KEYS})
        raw, phase = env.raw_state, env._phase()  # noqa: SLF001
        tr = tracker_of(env)
        tr.observe(raw)
        hand = raw.get("hand") or []
        if phase not in OUT_OF_HAND_PLAY:
            return
        counts[f"{phase}|hand" if hand else f"{phase}|no_hand"] += 1
        if phase not in PHASES_WITH_HAND or not hand:
            return
        pos = [p for p in (0, 3) if p < len(hand)]
        with X.Guard(raw):
            for p in pos:
                hand[p].facing = "back"
            try:
                o = G._all_obs(env)  # noqa: SLF001
                snap = X.snap(raw, tr.hist)
                memo = X.memo(raw)
                orec = X.obs_record(raw)        # Follow-up 3: the obs_compat installed-state record (state fields)
            finally:
                for p in pos:
                    hand[p].facing = "front"
        rows.append({"id": f"fd_{phase}_{seed}_{t}", "seed": seed, "step": t, "phase": phase, "facedown": pos,
                     "snap": snap, "obs_record": orec, "table": X.table(env), "memo_discards_left": memo,
                     "obs": {k: np.asarray(v, dtype=np.float32).ravel().tolist() for k, v in sorted(o.items())},
                     "obs_shapes": {k: list(np.asarray(v).shape) for k, v in sorted(o.items())}})
        counts[f"{phase}|recorded"] += 1

    card_module.reset_sort_id_counter()
    original = X.hook_wrapper_step(HandSummaryWrapper, tracker_of)
    try:
        G.golden_walk(120, 200, record, env_factory=G.honest_env, seed_offset=G.GOLD_OFFSET)
    finally:
        HandSummaryWrapper.step = original
    n = len(walk_obs)
    for k in G.HONEST_KEYS:                       # the walk is the 2.1 walk, unchanged by the flips
        assert np.stack([o[k] for o in walk_obs]).tobytes() == arrays[k][:n].tobytes(), k
    with X.gz_writer(out) as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(json.dumps({"walk_states": n, "counts": dict(sorted(counts.items()))}), flush=True)


if __name__ == "__main__":
    main()
