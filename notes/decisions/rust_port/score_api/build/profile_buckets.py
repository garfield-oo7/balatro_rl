"""Headline cumulative times from profile_step.py's .pstats files (A5 step 3). The rows overlap (a function's
cumulative time includes its callees'), so they are read as "time under X", not as shares that add up to 100%.
Usage: profile_buckets.py FILE.pstats...   (prints one JSON line per file)"""
from __future__ import annotations

import json
import pstats
import sys

ROWS = {  # label: (filename suffix, function name)
    "policy predict": ("ppo_mask/ppo_mask.py", "predict"),
    "env.step (wrapper stack)": ("scripts/hand_features.py", "step"),
    "env.action_masks": ("scripts/balatro_wrappers.py", "action_masks"),
    "honest features (obs)": ("scripts/honest_view.py", "compute_honest_features"),
    "what-if boards: score_bounds": ("scripts/honest_view.py", "score_bounds"),
    "what-if boards: Scorer build": ("scripts/rust_score.py", "__init__"),
    "card views: Game._cards (Rust wrapper)": ("jackdaw/core/game.py", "_cards"),
    "of which deck": ("jackdaw/core/game.py", "deck"),
    "json view decode: Game._view": ("jackdaw/core/game.py", "_view"),
    "Game.to_dict": ("jackdaw/core/game.py", "to_dict"),
    "Game.replace_state": ("jackdaw/core/game.py", "replace_state"),
    "engine: Rust Game.step (wrapper call)": ("jackdaw/core/game.py", "step"),
    "engine: Python engine step": ("jackdaw/engine/game.py", "step"),
    "obs_compat.apply": ("scripts/obs_compat.py", "apply"),
    "compat_env.step": ("scripts/compat_env.py", "step"),
    "deepcopy": ("lib/python3.13/copy.py", "deepcopy"),
}

for path in sys.argv[1:]:
    st = pstats.Stats(path)
    total = max(v[3] for v in st.stats.values())
    row = {"file": path.rsplit("/", 1)[-1], "total_s": round(total, 2)}
    for label, (suffix, fn) in ROWS.items():
        cum = [v[3] for (f, _, name), v in st.stats.items() if f.endswith(suffix) and name == fn]
        if cum:
            row[label] = f"{max(cum):.2f}s {100 * max(cum) / total:.0f}%"
    print(json.dumps(row))
