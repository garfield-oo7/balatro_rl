"""Play deals with the offline teacher (`bu_teacher.py`): gate statistics and demonstration traces.

Usage:
    .venvs/py-j130/bin/python scripts/bu_teacher_run.py --deals 1450000:1450050 --out runs/bu_teacher/dev_v1
    .venvs/py-j130/bin/python scripts/bu_teacher_run.py --prefix BC_DEMO1x --games 0:2000 --workers 4 --out runs/bu_demo/s1

`--deals A:B` plays numeric game seeds A..B-1 (a seeded reset, as `v3_eval` plays its blocks). `--prefix P --games A:B`
plays the named deals `P0_A .. P0_{B-1}`, the way a training env plays `TRAIN<k>x<i>_<n>` (unseeded resets with the
episode counter set). The env is built with the exact flags of the No-AO training recipe
(`notes/decisions/v3/noao_baseline/env.sh`): obs v3, 2,304 actions, discard menu, shop actions, reward v3,
shop-visit cap 30, max steps 1,000, hand cap 8.

Writes `OUT/games.jsonl` (one line per game: outcome, counters, the action list and the final state hash, so a
game replays exactly) and `OUT/summary.json` (the gate statistics of prereg section 4).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ENV_FLAGS = dict(discard_menu=True, actions=2304, max_steps=1000, shop_actions=True, obs_version="v3",
                 reward_mode="v3", shop_visit_cap=30, hand_cap=8)
SCORER = True
GATE = {"win_rate": 0.30, "skips_per_game": 1.5, "arcana_per_game": 1.5}


def make_env(prefix: str):
    from native_env import make_native_env
    return make_native_env(seed_prefix=prefix, **ENV_FLAGS)


def play(env, deal, named: bool, scorer=None) -> dict:
    """One game. `deal` is an int (seeded reset) or an episode number under the env's prefix (named deal)."""
    import bu_teacher as bt
    if named:
        env.episode_count = int(deal)
        obs, info = env.reset()
    else:
        obs, info = env.reset(seed=int(deal))
    teacher = bt.Teacher(scorer=scorer)
    actions, kinds = [], Counter()
    blinds = skips = 0
    ret = 0.0
    t0 = time.time()
    term = trunc = False
    while True:
        n = env.native
        snap = json.loads(n.snapshot())
        p = bt.public_state(snap)
        legal = bt.legal_actions(env.table_tuples(), env.action_masks())
        a, why = teacher.act(p, legal, obs, snap)
        act = next(x for x in legal if x.index == a)
        if act.type == bt.SKIP:
            skips += 1
        if act.type == bt.OPEN:
            kinds["pack_" + p.boosters[act.entity].key.split("_")[1]] += 1
        if act.type == bt.REDEEM:
            kinds["voucher"] += 1
            kinds["v:" + p.vouchers[act.entity].key] += 1
        if act.type == bt.REROLL_BOSS:
            kinds["reroll_boss"] += 1
        if act.type in (bt.BUY, bt.BUY_USE):
            kinds["buy_" + p.shop[act.entity].key.split("_")[0]] += 1
        actions.append(a)
        before = p.phase
        obs, r, term, trunc, info = env.step(a)
        ret += r
        if before == "selecting_hand" and env.native.phase == "round_eval":
            blinds += 1
        if term or trunc:
            break
    final = json.loads(env.native.snapshot())
    fp = bt.public_state(final)
    mh = bt.main_hand(fp)
    end = {"jokers": [j.key for j in fp.jokers], "dollars": fp.dollars, "blind": fp.blind_key,
           "main_hand": mh, "main_level": fp.hand_levels[mh][0], "needed": fp.blind_target - fp.chips_scored,
           "target": fp.blind_target}
    # outcome from the env's info, as v3_play and blind_recorder read it (never the snapshot's raw run.won flag)
    return {"end": end, "deal": deal, "won": bool(info.get("run/won", False)),
            "blinds": int(info.get("run/blinds_beaten", blinds)), "blinds_seen": blinds,
            "ante": int(final["round_resets"]["ante"]), "skips": skips, "steps": len(actions), "return": ret,
            "terminated": bool(term), "truncated": bool(trunc), "dead_end": "run/dead_end" in info,
            "forced_exits": int(info.get("run/forced_exits", 0)), "ref_overflow": int(info.get("shop/ref_overflow", 0)),
            "subsampled": int(info.get("table/subsampled", 0)),
            "over_cap": int(sum(env.native.over_cap_counts())), "v3_counts": list(env.native.v3_counts()),
            "kinds": dict(kinds), "rules": dict(teacher.counts), "seconds": round(time.time() - t0, 3),
            "hash": env.native.state_hash(), "actions": actions}


def _job(job) -> list[dict]:
    prefix, deals, named = job
    import bu_teacher as bt
    env = make_env(prefix)
    out = []
    for d in deals:
        scorer = bt.Scorer(make_env) if SCORER else None
        out.append(play(env, d, named, scorer))
        out[-1]["scorer_queries"] = scorer.queries if scorer else 0
    return out


def summarize(games: list[dict]) -> dict:
    n = len(games)
    tot = Counter()
    for g in games:
        tot.update(g["kinds"])
    wins = sum(g["won"] for g in games)
    s = {"games": n, "wins": wins, "win_rate": wins / n if n else 0.0,
         "blinds_mean": sum(g["blinds"] for g in games) / n, "skips_per_game": sum(g["skips"] for g in games) / n,
         "arcana_per_game": tot["pack_arcana"] / n, "dead_ends": sum(g["dead_end"] for g in games),
         "truncations": sum(g["truncated"] for g in games), "over_cap": sum(max(g["over_cap"], 0) for g in games),
         "forced_exits": sum(g["forced_exits"] for g in games), "ref_overflow": sum(g["ref_overflow"] for g in games),
         "subsampled": sum(g["subsampled"] for g in games),
         "steps_mean": sum(g["steps"] for g in games) / n, "seconds": sum(g["seconds"] for g in games),
         "ante_hist": dict(sorted(Counter(g["ante"] for g in games).items())),
         "blinds_hist": dict(sorted(Counter(g["blinds"] for g in games).items())),
         "per_game": {k: round(v / n, 3) for k, v in sorted(tot.items())}}
    s["gate"] = {k: (s[k] >= v if k != "skips_per_game" else s[k] <= v) for k, v in GATE.items()}
    s["gate"]["clean"] = s["dead_ends"] == 0 and s["truncations"] == 0 and s["forced_exits"] == 0
    return s


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--deals", help="A:B numeric game seeds")
    ap.add_argument("--prefix", help="named deals: env prefix, e.g. BC_DEMO1x")
    ap.add_argument("--games", help="A:B episode numbers under --prefix")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    named = a.prefix is not None
    lo, hi = map(int, (a.games if named else a.deals).split(":"))
    deals = list(range(lo, hi))
    if named:
        if not a.prefix.startswith("BC_DEMO"):
            raise SystemExit("named deals must use a BC_DEMO prefix (disjoint from TRAIN*, prereg section 5)")
        prefixes = [f"{a.prefix}{w}" for w in range(a.workers)]
        jobs = [(prefixes[w], deals[w::a.workers], True) for w in range(a.workers)]
    else:
        for blk in (100000, 1100000, 1200000, 1300000, 1400000):   # panel, V3 evaluation and V3_SMOKE blocks
            if any(blk <= d < blk + (300 if blk == 100000 else 1000) for d in deals):
                raise SystemExit(f"deal range overlaps the evaluation block starting {blk}")
        jobs = [("TEACH", deals[w::a.workers], False) for w in range(a.workers)]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    if a.workers == 1:
        games = _job(jobs[0])
    else:
        with get_context("spawn").Pool(a.workers) as pool:
            games = [g for part in pool.map(_job, jobs) for g in part]
    with open(out / "games.jsonl", "w") as f:
        for g in games:
            f.write(json.dumps(g) + "\n")
    import bu_teacher as bt
    s = summarize(games)
    s.update({"teacher_version": bt.TEACHER_VERSION, "env_flags": ENV_FLAGS, "deals": a.deals, "prefix": a.prefix,
              "games_range": a.games, "workers": a.workers, "wall_seconds": round(time.time() - t0, 1)})
    (out / "summary.json").write_text(json.dumps(s, indent=2))
    print(json.dumps({k: v for k, v in s.items() if k not in ("per_game",)}, indent=1))
    print(json.dumps(s["per_game"]))


if __name__ == "__main__":
    main()
