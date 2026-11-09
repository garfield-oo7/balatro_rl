"""Stage 2 follow-up 3 (council round 1, Sol objection 2), 42404f6 side (py-42404f6, one core): the obs_compat
installed-state record (`exporter.obs_record`, 42404f6 state fields) for every 2.1 golden record, as a sidecar.

The golden files are left as they are (other tests pin them through manifest.tsv). This replays golden_py.py's run 2
exactly (its `golden_walk`, env factories, the exporter's observe-only step hook, the SWAP states) without the Python
answers (which run under a fingerprint guard and restore the sort-id counter, so they change nothing), and per
recorded state checks that the converted snapshot and every observation key equal the golden record's, then writes
{seed, step, phase, obs_record}. One file per seed (s<seed>.jsonl.gz), in golden order.
Usage: golden_obsrec_py.py GOLDENDIR OUTDIR MODE [N_SEEDS]     MODE legacy | honest"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import golden_py as G  # noqa: E402  (puts the exporter and the frozen scripts on sys.path)

X = G.X


def main():
    golden, outdir, mode = sys.argv[1], sys.argv[2], sys.argv[3]
    n = int(sys.argv[4]) if len(sys.argv) > 4 else 120
    assert G.pure_score.rng_mode() == "copy"
    os.makedirs(os.path.join(outdir, mode), exist_ok=True)
    want: dict[int, list] = {}
    files: dict[int, object] = {}
    trackers: dict[int, X.Tracker] = {}
    stats = {"records": 0, "with_blind": 0}

    def tracker_of(env):
        return trackers.setdefault(id(env), X.Tracker())

    def record(seed, step, env, obs):
        assert not X.forbidden(seed)
        raw, phase = env.raw_state, env._phase()  # noqa: SLF001
        tr = tracker_of(env)
        tr.observe(raw)
        with X.Guard(raw):
            snap = X.snap(raw, tr.hist)
            orec = X.obs_record(raw)
        if seed not in want:
            want[seed] = list(X.lines(os.path.join(golden, mode, f"s{seed}.jsonl.gz")))
        g = want[seed].pop(0)
        assert (g["seed"], g["step"], g["phase"]) == (seed, step, phase), (seed, step)
        assert g["snap"] == snap, (seed, step)
        assert g["obs"] == {k: np.asarray(v, dtype=np.float32).ravel().tolist() for k, v in sorted(obs.items())}
        if seed not in files:
            files[seed] = X.gz_writer(os.path.join(outdir, mode, f"s{seed}.jsonl.gz"))
        files[seed].write(json.dumps({"seed": seed, "step": step, "phase": phase, "obs_record": orec}) + "\n")
        stats["records"] += 1
        stats["with_blind"] += orec["blind"] is not None

    G.card_module.reset_sort_id_counter()
    original = X.hook_wrapper_step(G.HandSummaryWrapper, tracker_of)
    try:
        G.golden_walk(n, 200, record, env_factory=G.legacy_env if mode == "legacy" else G.honest_env,
                      seed_offset=G.GOLD_OFFSET)
        if mode == "honest":
            for seed in G.SWAP_SEEDS:
                env, _ = G._honest_env(seed, "SWAP")
                for pos in (0, 3):
                    env.raw_state["hand"][pos].facing = "back"
                record(seed, -1, env, G._all_obs(env))
    finally:
        G.HandSummaryWrapper.step = original
        for f in files.values():
            f.close()
    assert all(not v for v in want.values()), "golden records left over"
    stats.update(mode=mode, seeds=len(files))
    print(json.dumps(stats), flush=True)


if __name__ == "__main__":
    main()
