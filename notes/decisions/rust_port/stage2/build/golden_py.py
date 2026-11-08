"""Stage 2 step 2.1: the golden walks regenerated on non-panel seeds, 42404f6 side (py-42404f6, one core).

The walk loops are copies of the frozen tests' `golden_walk` / `collect_obs` (tests/test_pure_score.py:65-87) and
`collect_honest_obs` (tests/test_honest_view.py:147-165) in the frozen checkout, with the seed offset as a parameter
(the copy is between the COPY markers; the textual diff against the frozen functions is in notes_12.md). Everything
else is the frozen tests' own: `inject`, `_honest_env`, `_all_obs`, HONEST_KEYS, prefix GOLD, default_rng(2026),
200 steps; seeds 751001 + k (k < 120) and the four SWAP face-down states on 751201-751204.

Two runs per mode:
  1. the copied collect_obs / collect_honest_obs as the frozen tests run them: arrays to MODE_arrays.npz;
  2. the copied golden_walk with an exporting `record` callback and the exporter's observe-only step hook; one record
     per recorded state, one file per seed (s<seed>.jsonl.gz), holding: the converted state (Stage 2 converter with the
     run history), the action table, the discards_left memo, last_score_result.total, every observation key, and the
     Python answers of facts.md section 5 (need, structural combos, every ScoreResult field of the legacy score / of
     the honest low and high per combo, mismatch_reasons per combo, honest_mismatch_reasons). Run 2's observation keys
     are checked bit-equal to run 1's arrays (the hooks change nothing); every extra scoring call runs under a
     fingerprint guard of the live state and restores the process-wide sort_id counter.
Usage: golden_py.py OUTDIR MODE [N_SEEDS]      MODE legacy | honest; N_SEEDS default 120 (the cross-check uses 5)"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PORT = HERE.parents[4]
sys.path.insert(0, str(PORT / "tests" / "parity"))
import exporter as X  # noqa: E402  (puts the frozen scripts on sys.path)

ROOT = X.FROZEN
sys.path.insert(0, str(ROOT / "tests"))
from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402
from hand_features import HandSummaryWrapper, score_structural, structural_combos  # noqa: E402
import pure_score  # noqa: E402
from pure_score import Scorer, mismatch_reasons, scoring_view  # noqa: E402
import honest_view as hv  # noqa: E402
from test_pure_score import inject  # noqa: E402
from test_honest_view import HONEST_KEYS, _all_obs, _honest_env  # noqa: E402
from jackdaw.engine import card as card_module  # noqa: E402

GOLD_OFFSET, SWAP_SEEDS = 751_001, (751201, 751202, 751203, 751204)


# ---- COPY of the frozen golden_walk / collect_obs (tests/test_pure_score.py:65-87) ---------------------------------
def golden_walk(seeds: int = 120, steps: int = 200, record=None, env_factory=None, seed_offset: int = 100_000):
    """Random legal actions on panel seeds with injected jokers; `record(seed, step, env, obs)` per step."""
    rng = np.random.default_rng(2026)
    for k in range(seeds):
        env = env_factory() if env_factory else HandSummaryWrapper(RunWrapper(make_base_env(seed_prefix="GOLD")), scored_menu=True)
        obs, _ = env.reset(seed=seed_offset + k)
        inject(env.raw_state, k)
        for step in range(steps):
            a = int(rng.choice(np.flatnonzero(env.action_masks())))
            obs, _, term, trunc, _ = env.step(a)
            if record is not None:
                record(seed_offset + k, step, env, obs)
            if term or trunc:
                break


def collect_obs(seeds: int = 120, steps: int = 200, seed_offset: int = 100_000) -> dict[str, np.ndarray]:
    seed_l, step_l, hs, menu = [], [], [], []

    def rec(seed, step, env, obs):
        seed_l.append(seed); step_l.append(step); hs.append(obs["hand_summary"].copy()); menu.append(obs["menu"].copy())
    golden_walk(seeds, steps, rec, seed_offset=seed_offset)
    return {"seed": np.array(seed_l), "step": np.array(step_l), "hand_summary": np.stack(hs), "menu": np.stack(menu)}
# ---- END COPY ------------------------------------------------------------------------------------------------------


# ---- COPY of the frozen collect_honest_obs (tests/test_honest_view.py:147-165) -------------------------------------
def collect_honest_obs(seeds: int = 120, steps: int = 200, seed_offset: int = 100_000, swap_seeds=(100001, 100002, 100003, 100004)) -> dict[str, np.ndarray]:
    """The legacy golden walk (random legal actions, injected jokers) in honest mode, plus four
    states with forced face-down cards (the walk rarely reaches The Wheel, House, Mark or Fish)."""
    sys.path.insert(0, str(ROOT / "tests"))
    rows: dict[str, list] = {k: [] for k in ("seed", "step", *HONEST_KEYS)}

    def rec(seed, step, env, obs):
        rows["seed"].append(seed)
        rows["step"].append(step)
        for k in HONEST_KEYS:
            rows[k].append(np.array(obs[k], copy=True))
    golden_walk(seeds, steps, rec, env_factory=lambda: HandSummaryWrapper(RunWrapper(make_base_env(seed_prefix="GOLD")), scored_menu=True, honest=True), seed_offset=seed_offset)
    for seed in swap_seeds:
        env, _ = _honest_env(seed, "SWAP")
        for pos in (0, 3):
            env.raw_state["hand"][pos].facing = "back"
        rec(seed, -1, env, _all_obs(env))
    return {k: np.array(v) if k in ("seed", "step") else np.stack(v) for k, v in rows.items()}
# ---- END COPY ------------------------------------------------------------------------------------------------------


def legacy_env():
    return HandSummaryWrapper(RunWrapper(make_base_env(seed_prefix="GOLD")), scored_menu=True)


def honest_env():
    return HandSummaryWrapper(RunWrapper(make_base_env(seed_prefix="GOLD")), scored_menu=True, honest=True)


def legacy_answers(raw, phase):
    """need, the structural combos and per combo the full ScoreResult of the legacy score (score_structural's own
    Scorer on scoring_view) and mismatch_reasons (as _pending_check calls it, on the raw state)."""
    ref = score_structural(raw, phase)
    if ref is None:
        return None
    hand = raw.get("hand") or []
    gs = scoring_view(raw)
    scorer = Scorer(gs, hand)
    combos = []
    for (combo, total, htype), c2 in zip(ref[1], structural_combos(hand)):
        assert tuple(combo) == tuple(c2)
        r = scorer.score(combo)
        assert int(r.total) == total and str(r.hand_type) == htype
        combos.append({"combo": list(combo), "score": X.score_json(r, hand, gs.get("jokers") or []),
                       "mismatch_reasons": mismatch_reasons(raw, [hand[i] for i in combo])})
    return {"need": ref[0], "combos": combos}


def honest_answers(raw, phase):
    """need and per combo (full-hand indices) the low and high ScoreResults of score_bounds (a copy of its loop that
    keeps the whole results; checked equal to score_bounds), plus honest_mismatch_reasons and the view's indices."""
    ref = hv.score_bounds(raw, phase)
    if ref is None:
        return None
    view, visible = hv.player_view(raw)
    gs = hv.honest_scoring_view(view)
    need = max(1, int(gs["blind"].chips) - int(gs.get("chips", 0)))
    assert need == ref[0]
    out = {"need": need, "visible": list(visible), "honest_mismatch_reasons": hv.honest_mismatch_reasons(raw), "combos": []}
    if not visible:
        assert ref[1] == []
        return out
    scorer = Scorer(gs, view["hand"])
    blind = gs["blind"]
    tooth = getattr(blind, "name", "") == "The Tooth" and not getattr(blind, "disabled", False)
    for combo, (rc, rlo, rhi, rht) in zip(structural_combos(view["hand"]), ref[1]):
        patch = None
        if tooth:
            money = gs.get("dollars", 0) - len(combo)
            patch = {"dollars": money, "money": money}
        low, high = scorer.bounds(combo, patch)
        assert (tuple(visible[i] for i in combo), int(low.total), int(high.total), str(low.hand_type)) == (rc, rlo, rhi, rht)
        out["combos"].append({"combo": list(rc), "view_combo": list(combo), "tooth_patch": patch,
                              "low": X.score_json(low, view["hand"], gs.get("jokers") or []),
                              "high": X.score_json(high, view["hand"], gs.get("jokers") or []),
                              "high_is_low": high is low})
    return out


class Exporter:
    def __init__(self, outdir, mode):
        self.outdir, self.mode = outdir, mode
        self.trackers: dict[int, X.Tracker] = {}
        self.files: dict[int, object] = {}
        self.obs_rows: list = []
        self.counter_moved = 0

    def tracker_of(self, env):
        return self.trackers.setdefault(id(env), X.Tracker())

    def record(self, seed, step, env, obs):
        assert not X.forbidden(seed)
        raw, phase = env.raw_state, env._phase()  # noqa: SLF001
        tr = self.tracker_of(env)
        tr.observe(raw)
        with X.Guard(raw) as g:
            answers = legacy_answers(raw, phase) if self.mode == "legacy" else honest_answers(raw, phase)
            snap = X.snap(raw, tr.hist)
        self.counter_moved += g.moved
        rec = {"seed": seed, "step": step, "mode": self.mode, "phase": phase, "snap": snap, "table": X.table(env),
               "memo_discards_left": X.memo(raw), "last_score_total": X.last_total(raw),
               "obs": {k: np.asarray(v, dtype=np.float32).ravel().tolist() for k, v in sorted(obs.items())},
               "obs_shapes": {k: list(np.asarray(v).shape) for k, v in sorted(obs.items())},
               "answers": answers}
        if seed not in self.files:
            self.files[seed] = X.gz_writer(os.path.join(self.outdir, f"s{seed}.jsonl.gz"))
        self.files[seed].write(json.dumps(rec) + "\n")
        keys = ("hand_summary", "menu") if self.mode == "legacy" else HONEST_KEYS
        self.obs_rows.append((seed, step, {k: np.array(obs[k], copy=True) for k in keys}))

    def close(self):
        for f in self.files.values():
            f.close()


def main():
    outdir, mode = sys.argv[1], sys.argv[2]
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 120
    assert pure_score.rng_mode() == "copy"
    os.makedirs(os.path.join(outdir, mode), exist_ok=True)
    # 1. the frozen tests' collection, on the Stage 2 seeds
    card_module.reset_sort_id_counter()
    arrays = (collect_obs(n, 200, seed_offset=GOLD_OFFSET) if mode == "legacy" else
              collect_honest_obs(n, 200, seed_offset=GOLD_OFFSET, swap_seeds=SWAP_SEEDS))
    np.savez(os.path.join(outdir, f"{mode}_arrays_{n}.npz"), **arrays)
    # 2. the same walk exporting every state
    card_module.reset_sort_id_counter()
    ex = Exporter(os.path.join(outdir, mode), mode)
    original = X.hook_wrapper_step(HandSummaryWrapper, ex.tracker_of)
    try:
        golden_walk(n, 200, ex.record, env_factory=legacy_env if mode == "legacy" else honest_env, seed_offset=GOLD_OFFSET)
        if mode == "honest":
            for seed in SWAP_SEEDS:
                env, _ = _honest_env(seed, "SWAP")
                for pos in (0, 3):
                    env.raw_state["hand"][pos].facing = "back"
                ex.record(seed, -1, env, _all_obs(env))
    finally:
        HandSummaryWrapper.step = original
        ex.close()
    # the hooks and the export changed nothing: run 2's observations equal run 1's arrays
    assert [s for s, _, _ in ex.obs_rows] == arrays["seed"].tolist()
    assert [t for _, t, _ in ex.obs_rows] == arrays["step"].tolist()
    for k in (("hand_summary", "menu") if mode == "legacy" else HONEST_KEYS):
        assert np.stack([o[k] for _, _, o in ex.obs_rows]).tobytes() == arrays[k].tobytes(), k
    menu = arrays["menu"]
    summary = {"mode": mode, "seeds": n, "states": len(ex.obs_rows), "scored_states": int((menu.sum(axis=1) > 0).sum()),
               "counter_moved_in_export": ex.counter_moved}
    if mode == "honest":
        summary["bounds_differ_states"] = int((arrays["menu_high"] > arrays["menu"]).any(axis=1).sum())
        summary["menu_hidden_states"] = int(arrays["menu_hidden"].any(axis=1).sum())
    print(json.dumps(summary), flush=True)
    json.dump(summary, open(os.path.join(outdir, f"{mode}_summary_{n}.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
