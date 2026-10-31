"""How many sampled hands does shop C's joker valuation need? A decision-stability check.

Plays run07 + shop C games on pilot seeds (offset 200000, never the panel) exactly as the panel
does (32 sampled hands drive every decision). At each shop decision, shadow controllers that
value with 16, 64, 128 and 256 hands decide on the same state without acting; their bookkeeping
follows the real game. The 256-hand decision is the reference. Reported: how often each sample
size agrees with the reference, overall and on contested decisions (where the sizes disagree),
by decision type. Changes nothing in the shop.

Usage:
    .balatro/bin/python scripts/shop_sample_size.py --seeds 30 --workers 12
Writes data/jackdaw_<installed commit>/shop_sample_size/decisions.csv and summary.txt.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scripted_shop as ss  # noqa: E402
from reevaluate import data_dir  # noqa: E402
from evaluate import make_env  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = data_dir() / "shop_sample_size"
SIZES = (16, 32, 64, 128, 256)
REF = 256


class SizedController(ss.ShopController):
    """Shop C with a different number of sampled hands per valuation; nothing else differs."""

    def __init__(self, arm: str, thresholds=None, n_hands: int = ss.N_HANDS) -> None:
        super().__init__(arm, thresholds)
        self.n_hands = n_hands

    def start(self, seed: int) -> None:
        n = self.n_hands
        super().start(seed)
        self.n_hands = n

    def _valuation(self, raw):
        key = (len(self.visits), len(raw.get("deck", [])) + len(raw.get("hand", [])) + len(raw.get("discard_pile", [])))
        if self._val is None or self._val_key != key:
            self._val = ss.Valuation(raw, seed=self.episode_seed * 100 + len(self.visits), n_hands=self.n_hands, stage=self.stage)
            self._val_key = key
        self._val.raw = raw
        return self._val


def label(table, a: int, rule: str) -> str:
    from jackdaw.env import ActionType
    fa = table[a]
    return f"{rule}:{ActionType(fa.action_type).name}:{fa.entity_target}"


def play(agent: str, model, seed: int) -> list[dict]:
    env = make_env(honest_menu=True)
    real = ss.ShopController("C")
    shadows = {n: SizedController("C", n_hands=n) for n in SIZES if n != ss.N_HANDS}
    obs, info = env.reset(seed=seed)
    real.start(seed)
    for c in shadows.values():
        c.start(seed)
    rows, done = [], False
    while not done:
        raw, phase = env.raw_state, env._phase()  # noqa: SLF001
        for c in (real, *shadows.values()):
            c.observe(raw, phase)
        mask, table = env.action_masks(), env.action_table
        pending = real._pending  # noqa: SLF001
        if phase in ss.SHOP_PHASES:
            decided = {}
            for n, c in shadows.items():
                c._pending = pending  # noqa: SLF001  (a pending step is a mechanical follow-up, not a decision)
                decided[n] = c.act(raw, phase, mask, table)
            a, rule = real.act(raw, phase, mask, table)
            decided[ss.N_HANDS] = (a, rule)
            if pending is None:
                rows.append({"agent": agent, "seed": seed, "visit": len(real.visits), "ante": int(raw["round_resets"]["ante"]),
                             "phase": phase, "n_jokers": len(raw.get("jokers") or []),
                             **{f"n{n}": label(table, *decided[n]) for n in SIZES}})
        else:
            a = int(model.predict(obs, action_masks=mask, deterministic=True)[0])
            rule = ""
        fa = table[int(a)]
        for c in (real, *shadows.values()):
            c.record_action(raw, phase, fa, rule)
        for c in shadows.values():
            c._pending = real._pending  # noqa: SLF001
        obs, _, term, trunc, info = env.step(int(a))
        done = term or trunc
    return rows


def run_job(job: tuple) -> list[dict]:
    agent, path, seeds = job
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(str(ROOT / path), device="cpu")
    return [r for s in seeds for r in play(agent, model, s)]


def summary(rows: list[dict]) -> list[str]:
    kind = lambda s: s.split(":")[0]  # noqa: E731
    contested = [r for r in rows if len({r[f"n{n}"] for n in SIZES}) > 1]
    lines = [f"decisions {len(rows)} (pending follow-ups excluded) in {len({(r['agent'], r['seed']) for r in rows})} games; "
             f"contested (sizes disagree) {len(contested)} ({len(contested) / max(1, len(rows)):.1%})"]
    for n in SIZES[:-1]:
        agree = sum(r[f"n{n}"] == r[f"n{REF}"] for r in rows)
        agree_c = sum(r[f"n{n}"] == r[f"n{REF}"] for r in contested)
        lines.append(f"  {n:>3} hands: agrees with {REF} on {agree / len(rows):.1%} of decisions, {agree_c / max(1, len(contested)):.0%} of contested")
    by = defaultdict(list)
    for r in rows:
        by[kind(r[f"n{REF}"])].append(r)
    lines.append(f"by the {REF}-hand decision (n, then agreement of 16 / 32 / 64 / 128):")
    for k, rs in sorted(by.items(), key=lambda kv: -len(kv[1])):
        lines.append(f"  {k:<10} {len(rs):>5}  " + " / ".join(f"{sum(r[f'n{n}'] == r[f'n{REF}'] for r in rs) / len(rs):.0%}" for n in SIZES[:-1]))
    swaps = Counter((kind(r["n32"]), kind(r[f"n{REF}"])) for r in rows if r["n32"] != r[f"n{REF}"])
    lines.append("32 vs 256 disagreements (32 chose -> 256 chose): " + ", ".join(f"{a}->{b} {c}" for (a, b), c in swaps.most_common(10)))
    visits = defaultdict(list)
    for r in rows:
        visits[(r["agent"], r["seed"], r["visit"])].append(r)
    for n in SIZES[:-1]:
        same = sum(all(r[f"n{n}"] == r[f"n{REF}"] for r in rs) for rs in visits.values())
        lines.append(f"  visits where every {n}-hand decision matches {REF}: {same / len(visits):.1%} of {len(visits)}")
    return lines


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, default=30)
    p.add_argument("--seed-offset", type=int, default=200_000)
    p.add_argument("--workers", type=int, default=None, help="processes (default: scripts/machine.py recommendation)")
    p.add_argument("--chunk", type=int, default=3)
    args = p.parse_args()
    from machine import resolve_workers
    args.workers = resolve_workers(args.workers)
    assert args.seed_offset >= 200_000, "pilot seeds only: tuning-style checks never read the panel"
    seeds = list(range(args.seed_offset, args.seed_offset + args.seeds))
    jobs = [(a, path, seeds[i:i + args.chunk]) for a, path in ss.MODELS for i in range(0, len(seeds), args.chunk)]
    rows: list[dict] = []
    with ProcessPoolExecutor(args.workers) as ex:
        for res in ex.map(run_job, jobs):
            rows += res
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "decisions.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    text = "\n".join(summary(rows))
    print(text)
    (OUT / "summary.txt").write_text(text + "\n")


if __name__ == "__main__":
    main()
