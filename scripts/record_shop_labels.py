"""Record shop C's shop decisions as labels for the shop head (shop01 P4, notes/decisions/advisor/shop01_plan.md).

The student network plays every phase. In the shop phases (shop, pack_opening) shop C's choice is computed first,
from the same state, and recorded as the label; C's choice is then taken with probability beta per decision, the
student's greedy choice otherwise (DAgger). C shadows every action actually taken through `record_action`, so its
per-visit state (the visit's reroll, offers seen) follows the game played. Only shop-phase decisions are recorded.

Per decision: every observation key (`obs_<key>`, shop_actions included), `mask`, `label` (C's index), `acted`,
`student` (the student's greedy index), `label_type` / `acted_type` (jackdaw ActionType), `phase`, `ante`, `rule` (C's
rule string; a pending two-step plan shows as swap_buy, swap_pick or planet_use), `table_len`, and `c_value` (N_ROWS,):
C's valuation gain for each legal Buy or Pick of a joker (`Valuation.add` on C's board for this visit; NaN elsewhere),
for the offline value-as-feature readout. Valuations are deterministic and never write to the game.

Deals: an explicit seed deals str(seed) whatever the prefix (jackdaw 42404f6, campaign log 1 Nov), so label games are
kept off the evaluation panel and the pilot range by seed range: seeds 100000-100299 and 200000-200029 are refused.
The prefix SHOP<round> goes into config.json for train_bc's EVAL refusal. One file per game (`game_<seed>.npz` and
`.json`); a restarted run skips finished games.

Usage:
    .balatro/bin/python scripts/record_shop_labels.py --student runs/ft01_s1/ckpt/ppo_1000000_steps.zip --beta 1 \\
        --round 0 --games 3000 --first-seed 0 --workers 6 --out runs/shop01_labels_r0
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN = (range(100_000, 100_300), range(200_000, 200_030))     # the panel and the pilot seeds
ENV_FLAGS = dict(honest_menu=True, discard_menu=True, actions=640, shop_actions=True)


def check_seeds(seeds) -> None:
    bad = [s for s in seeds if any(s in r for r in FORBIDDEN)]
    if bad:
        raise SystemExit(f"seeds {bad[:5]}... are panel or pilot deals (100000-100299, 200000-200029): never label data")


def predict(model, obs: dict, mask: np.ndarray) -> int:
    """Greedy action of `model` on the observation keys its own space has (ft01 has no shop_actions)."""
    keys = model.observation_space.spaces
    return int(model.predict({k: v for k, v in obs.items() if k in keys}, action_masks=mask, deterministic=True)[0])


def c_values(ctrl, raw: dict, table: list, mask: np.ndarray, n_rows: int) -> np.ndarray:
    import scripted_shop as ss
    out = np.full(n_rows, np.nan, dtype=np.float32)
    jobs = []
    for i, fa in enumerate(table[:n_rows]):
        t = int(fa.action_type)
        if mask[i] and fa.entity_target is not None and t in (ss.BUY, ss.PICK):
            card = (raw.get("shop_cards" if t == ss.BUY else "pack_cards") or [])[fa.entity_target]
            if ss._set(card) == "Joker":
                jobs.append((i, card))
    if jobs:
        val = ctrl._valuation(raw)  # noqa: SLF001 (C's own board for this visit)
        for i, card in jobs:
            out[i] = val.add(card)
    return out


def play_and_label(env, student, ctrl, seed: int, beta: float, n_rows: int) -> dict:
    """One game; returns {"arrays": per-decision arrays, "summary": the game's row}."""
    import scripted_shop as ss
    rng = np.random.default_rng(seed)
    obs, info = env.reset(seed=seed)
    ctrl.start(seed)
    rec: dict[str, list] = {k: [] for k in ("mask", "label", "acted", "student", "label_type", "acted_type", "phase", "ante",
                                            "rule", "table_len", "c_value")}
    obs_keys = sorted(obs)
    for k in obs_keys:
        rec["obs_" + k] = []
    done, steps, illegal = False, 0, 0
    while not done:
        raw, phase = env.raw_state, env._phase()  # noqa: SLF001
        ctrl.observe(raw, phase)
        mask, table = env.action_masks(), env.action_table
        if phase in ss.SHOP_PHASES:
            label, rule = ctrl.act(raw, phase, mask, table)
            illegal += int(not mask[label])
            cv = c_values(ctrl, raw, table, mask, n_rows)
            stu = predict(student, obs, mask)
            a = label if rng.random() < beta else stu
            for k in obs_keys:
                rec["obs_" + k].append(np.array(obs[k], copy=True))
            for k, v in (("mask", mask.copy()), ("label", label), ("acted", a), ("student", stu),
                         ("label_type", int(table[label].action_type)), ("acted_type", int(table[a].action_type)), ("phase", phase),
                         ("ante", int(raw["round_resets"]["ante"])), ("rule", rule), ("table_len", len(table)), ("c_value", cv)):
                rec[k].append(v)
            rule_used = rule if a == label else ""
        else:
            a, rule_used = predict(student, obs, mask), ""
        if a < len(table):
            ctrl.record_action(raw, phase, table[a], rule_used)
        obs, _, term, trunc, info = env.step(int(a))
        steps += 1
        done = term or trunc
    n = len(rec["label"])
    arrays = {k: np.stack(v) for k, v in rec.items() if k.startswith("obs_")} if n else {}
    if n:
        arrays.update(mask=np.array(rec["mask"], dtype=bool), c_value=np.stack(rec["c_value"]),
                      **{k: np.array(rec[k], dtype=np.int64) for k in ("label", "acted", "student", "label_type", "acted_type", "ante", "table_len")},
                      phase=np.array(rec["phase"]), rule=np.array(rec["rule"]))
    label, acted = np.array(rec["label"], dtype=int), np.array(rec["acted"], dtype=int)
    jokers = [ss.item(j)[0] for j in env.raw_state.get("jokers") or []]
    summary = {"seed": seed, "decisions": n, "steps": steps, "blinds": int(info.get("run/blinds_beaten", 0)),
               "ante": int(info.get("run/ante", 1)), "won": int(bool(info.get("run/won", False))),
               "dead_end": int("run/dead_end" in info), "jokers_at_end": " ".join(jokers), "illegal_labels": illegal,
               "student_moves": int((acted != label).sum()), "label_over_cap": int((label >= n_rows).sum()),
               "acted_over_cap": int((acted >= n_rows).sum()),
               **{k.replace("/", "_"): int(v) for k, v in info.items() if k.startswith("shop/table_over_cap")}}
    return {"arrays": arrays, "summary": summary}


_MODELS: dict[str, object] = {}


def _job(args: tuple) -> dict:
    seed, out, student_path, beta, prefix = args
    path, meta = Path(out) / f"game_{seed}.npz", Path(out) / f"game_{seed}.json"
    if path.exists() and meta.exists():
        return json.loads(meta.read_text())
    import scripted_shop as ss
    from evaluate import make_env
    from shop_view import N_ROWS
    if student_path not in _MODELS:                      # one load per worker process
        from sb3_contrib import MaskablePPO
        _MODELS[student_path] = MaskablePPO.load(str(ROOT / student_path), device="cpu")
    env = make_env(seed_prefix=prefix, **ENV_FLAGS)
    t0 = time.perf_counter()
    res = play_and_label(env, _MODELS[student_path], ss.ShopController("C"), seed, beta, N_ROWS)
    res["summary"]["seconds"] = round(time.perf_counter() - t0, 2)
    tmp = path.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, **res["arrays"])
    tmp.rename(path)
    meta.write_text(json.dumps(res["summary"]))
    return res["summary"]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--student", required=True, help="MaskablePPO zip that plays every phase (round 0: ft01_s1@1M)")
    p.add_argument("--beta", type=float, required=True, help="probability that C's label is the action taken in the shop")
    p.add_argument("--round", type=int, required=True, help="DAgger round; the prefix is SHOP<round>")
    p.add_argument("--games", type=int, required=True)
    p.add_argument("--first-seed", type=int, required=True)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    seeds = list(range(args.first_seed, args.first_seed + args.games))
    check_seeds(seeds)
    prefix = f"SHOP{args.round}"
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "config.json").write_text(json.dumps({**vars(args), "prefix": prefix, "env": ENV_FLAGS, "shop": "C"}, indent=2))
    t0 = time.perf_counter()
    with ProcessPoolExecutor(args.workers) as pool:
        rows = list(pool.map(_job, [(s, args.out, args.student, args.beta, prefix) for s in seeds], chunksize=4))
    n = sum(r["decisions"] for r in rows)
    print(f"{len(rows)} games, {n} shop decisions, {sum(r['illegal_labels'] for r in rows)} illegal labels, "
          f"{sum(r['student_moves'] for r in rows)} student moves, labels over the cap {sum(r['label_over_cap'] for r in rows)}, "
          f"dead ends {sum(r['dead_end'] for r in rows)}; blinds {np.mean([r['blinds'] for r in rows]):.2f}; "
          f"wall {time.perf_counter() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
