"""shop09 H3 on model-driven games (evaluation route): at every decision outside gates F and J with no Stone owned, the
obs v2 observation equals the shadow v1 of the same state (the v1 stack's own observation: tests/test_shop09_versioning
`test_shadow_v1_equals_v1_stack_on_the_same_state`) except the frozen column map: the discard channels and column 11 of
card rows and shop CARD rows.

    python -I h3_model.py ROOT MODEL DEAL0 N OUT.json
Deals S9M DEAL0..DEAL0+N-1 (non-panel), the model greedy on obs v2. Prints and writes counts; exit 1 on any violation."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT, MODEL, DEAL0, N, OUT = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5])
sys.path.insert(0, str(ROOT / "scripts"))

EXEMPT = {"menu_discard", "menu_discard_ratio"}


def core_equal(a: dict, b: dict) -> list[str]:
    bad = []
    for k in a:
        x, y = np.asarray(a[k]).copy(), np.asarray(b[k]).copy()
        if k in EXEMPT:
            continue
        if k in ("hand_card", "pack_card"):
            x[:, 11] = y[:, 11] = 0
        if k == "shop_actions":
            x[:, 54] = y[:, 54] = 0
        if x.shape != y.shape or x.tobytes() != y.tobytes():
            bad.append(k)
    return bad


def main() -> None:
    import public_view as pv
    from evaluate import make_env
    from hand_features import any_phase_hand
    from obs_exposure import ExposureWrapper
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(MODEL, device="cpu")
    env = ExposureWrapper(make_env(seed_prefix="S9M", honest_menu=True, discard_menu=True, actions=640, shop_actions=True,
                                   obs_version="v2"), shadow=False)
    counts = {"decisions": 0, "clean": 0, "clean_equal": 0, "gated_or_stone": 0, "violations": []}
    for deal in range(DEAL0, DEAL0 + N):
        obs, _ = env.reset(seed=deal)
        for t in range(2000):
            cache = env.cache
            game = cache.game
            hand = list(any_phase_hand(cache))
            counts["decisions"] += 1
            if pv.gate_f(game) or pv.gate_j(game) or pv.owns_stone(game, hand):
                counts["gated_or_stone"] += 1
            else:
                counts["clean"] += 1
                bad = core_equal(obs, env.shadow_v1())
                if bad:
                    counts["violations"].append({"deal": deal, "t": t, "keys": bad})
                else:
                    counts["clean_equal"] += 1
            m = env.action_masks()
            a = int(model.predict(obs, action_masks=m, deterministic=True)[0])
            obs, _, term, trunc, _ = env.step(a)
            if term or trunc:
                break
    OUT.write_text(json.dumps(counts, indent=1))
    print(json.dumps({k: (v if k != "violations" else len(v)) for k, v in counts.items()}))
    sys.exit(1 if counts["violations"] else 0)


if __name__ == "__main__":
    main()
