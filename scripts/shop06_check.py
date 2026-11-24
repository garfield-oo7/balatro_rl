"""shop06 checks and readouts (notes/decisions/shop06_plan.md sections 2-3). Reads results.json files written by
`rust_shop_panel.py --out DIR` (or recorded shop_baseline folders); plays nothing, writes only its report.

    shop06_check.py gates    --results DIR/results.json [--seeds 300 --seed-offset 100000]
    shop06_check.py exposure --baseline data/jackdaw_0.2.3/shop_baseline --agents shop04c_s1 shop04c_s2 shop04c_s3
    shop06_check.py readout  --results DIR/results.json [--pair-with G1DIR/results.json] [--out FILE]

**gates** (G1 gates 2 and 3; gate 1 is `panel_compare.py`, gate 4 the acceptance tests), per job, per game:
- deals: exactly the range, one row each;
- completeness: blind rows numbered 1..n; every row but the last is "beaten"; beaten rows = the row's `blinds`
  (RunWrapper's count); the game_end outcome agrees with the row (won / dead_end) and with the last blind row
  (lost -> the last row is "lost" and ended on the game's last step; truncated / dead_end in a blind -> the last row
  says so; a game cut in a shop -> its last row is "beaten"); a win's last row is blind 24, beaten; blind_index in
  1..24 and the boss flag equals slot "Boss"; each hand row lies inside one blind row of its game;
- keys (gate 3): game_end `keys` equals runs `jokers_at_end` (keys only; editions and values not checked).
Exit 1 on any failure; the report lists the first failures.

**exposure** (plan section 3): per copy, the games of `<agent>+shopAF/runs.csv` with `af_changed > 0`; a copy is
exposed at >= 30 of its 300 games; any copy below 30 makes the G2 verdict INADEQUATE EXPOSURE. Also the totals of
removed, changed, step-asides, dead ends, prior sales and invariant violations.

**readout** (descriptive; decides nothing): for the blind that ends each game (a lost / truncated / dead-end blind
row), chips / target by ante and Boss vs not, hands and discards left, jokers held; the same for blinds beaten
narrowly (chips / target below NARROW = 1.25, a descriptive cut); the played-hand mix by ante; board composition (jokers, xMult, copy jokers) at
blind entry by ante, with board_facts.py's labels; per-ante pass rates, money at shop entry by ante, wins; for AF,
what the AF choice was on changed decisions (replacements). `--pair-with` (s1 only, plan section 3 secondary): the same deals
in arm A (G1) beside AF.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import raw_files as rf  # noqa: E402

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FACTS = ROOT / "notes" / "decisions" / "rust_port" / "shop06" / "facts" / "board_facts.py"
SLOTS = {"Small": 1, "Big": 2, "Boss": 3}
NARROW = 1.25                # "passed narrowly" (plan section 2 readout): a descriptive cut, chosen before any G1 row


def labels() -> tuple[set, set]:
    """XMULT and COPY from board_facts.py (the facts' labels), read without running that script."""
    import ast
    tree = ast.parse(FACTS.read_text())
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and getattr(node.targets[0], "id", "") in ("XMULT", "COPY"):
            out[node.targets[0].id] = set(ast.literal_eval(node.value))
    return out["XMULT"], out["COPY"]


def by_seed(rows: list[dict]) -> dict[int, list[dict]]:
    d: dict[int, list[dict]] = collections.defaultdict(list)
    for r in rows:
        d[int(r["seed"])].append(r)
    return d


def gates(job: dict, seeds: range) -> list[str]:
    bad: list[str] = []
    name = f"{job['agent']}/{job['arm']}"
    got = [int(r["seed"]) for r in job["rows"]]
    if sorted(got) != list(seeds) or len(set(got)) != len(got):
        bad.append(f"{name}: deals are not exactly {seeds.start}..{seeds.stop - 1} once each")
    blinds, hands, ends = by_seed(job["blinds"]), by_seed(job["hands"]), by_seed(job["game_end"])
    for row in job["rows"]:
        s = int(row["seed"])
        b, h, e = blinds.get(s, []), hands.get(s, []), ends.get(s, [])
        fail = lambda msg: bad.append(f"{name} deal {s}: {msg}")  # noqa: E731
        if len(e) != 1:
            fail(f"{len(e)} game_end rows")
            continue
        e = e[0]
        if e["keys"] != row["jokers_at_end"]:
            fail(f"game_end keys {e['keys']!r} != jokers_at_end {row['jokers_at_end']!r}")
        if [r["blind_no"] for r in b] != list(range(1, len(b) + 1)):
            fail("blind rows not numbered 1..n")
        if any(r["outcome"] != "beaten" for r in b[:-1]):
            fail("a blind before the last is not beaten")
        if sum(r["outcome"] == "beaten" for r in b) != int(row["blinds"]):
            fail(f"beaten rows {sum(r['outcome'] == 'beaten' for r in b)} != blinds {row['blinds']}")
        for r in b:
            if not (1 <= int(r["blind_index"]) <= 24) or bool(r["boss"]) != (r["slot"] == "Boss") \
                    or int(r["blind_index"]) != 3 * (int(r["ante"]) - 1) + SLOTS.get(r["slot"], 99):
                fail(f"blind {r['blind_no']}: identity {r['ante']}/{r['slot']}/{r['blind_index']}/boss={r['boss']}")
        last = b[-1] if b else None
        won, dead = bool(int(row["won"])), bool(int(row["dead_end"]))
        if won != (e["outcome"] == "won") or (not won and dead != (e["outcome"] == "dead_end")):
            fail(f"game_end outcome {e['outcome']} vs row won={row['won']} dead_end={row['dead_end']}")
        if won and (last is None or last["outcome"] != "beaten" or int(last["blind_index"]) != 24):
            fail("a win whose last blind row is not blind 24 beaten")
        if e["outcome"] in ("lost", "truncated", "dead_end"):
            ended_in_blind = last is not None and last["outcome"] != "beaten"
            if e["outcome"] == "lost" and not (ended_in_blind and last["outcome"] == "lost" and last["end_step"] == e["steps"]):
                fail("lost game without a final 'lost' blind row on its last step")
            if e["outcome"] in ("truncated", "dead_end") and ended_in_blind and last["outcome"] != e["outcome"]:
                fail(f"{e['outcome']} game whose open blind row says {last['outcome']}")
            if int(e["blind_open"]) != int(ended_in_blind):
                fail(f"game_end blind_open {e['blind_open']} vs the last blind row")
        for x in h:
            if not any(r["blind_no"] == x["blind_no"] and r["entry_step"] < x["step"] <= r["end_step"] for r in b):
                fail(f"hand row at step {x['step']} outside its blind")
    return bad


def load(path: str) -> list[dict]:
    return json.load(open(path))["results"]


def cmd_gates(a) -> int:
    seeds = range(a.seed_offset, a.seed_offset + a.seeds)
    bad = []
    for job in load(a.results):
        b = gates(job, seeds)
        print(f"{job['agent']}/{job['arm']}: {len(job['rows'])} games, {len(job['blinds'])} blind rows, "
              f"{len(job['hands'])} hand rows: {'PASS' if not b else f'FAIL ({len(b)})'}")
        bad += b
    for x in bad[:40]:
        print("  ", x)
    return 1 if bad else 0


EXPOSURE_GAMES = 30          # pre-registration / plan section 3: a copy is exposed at >= 30 of its 300 games


def cmd_exposure(a) -> int:
    """Exit 0 when every copy is exposed, 1 otherwise (INADEQUATE EXPOSURE), 2 when a copy's row is incomplete."""
    import fading_ban_rule as fbr
    keys = fbr.Tracker.COLUMNS
    verdict_ok = True
    seeds = set(range(a.seed_offset, a.seed_offset + a.seeds))
    for agent in a.agents:
        f = Path(a.baseline) / f"{agent}+shopAF" / "runs.csv"
        rows = list(csv.DictReader(rf.open_text(f))) if rf.exists(f) else []
        if sorted(int(r["seed"]) for r in rows) != sorted(seeds):
            print(f"{agent}+shopAF: {len(rows)} rows, not exactly the {len(seeds)} panel deals: no exposure reading")
            return 2
        n = sum(int(r["af_changed"]) > 0 for r in rows)
        tot = {k: sum(int(r[f"af_{k}"]) for r in rows) for k in keys}
        ok = n >= EXPOSURE_GAMES
        verdict_ok &= ok
        print(f"{agent}+shopAF: games with a changed decision {n}/{len(rows)} ({'exposed' if ok else 'BELOW 30'}); "
              + ", ".join(f"{k} {v}" for k, v in tot.items()))
    print("exposure gate:", "MET on every copy" if verdict_ok else "NOT MET -> G2 verdict INADEQUATE EXPOSURE")
    return 0 if verdict_ok else 1


def _ratio(r) -> float:
    t = float(r["target"] or 0)
    return float(r["chips"]) / t if t > 0 else float("nan")


def readout(job: dict, xm: set, cp: set) -> list[str]:
    out = [f"== {job['agent']} arm {job['arm']}: {len(job['rows'])} games"]
    blinds = by_seed(job["blinds"])
    final = [b[-1] for b in blinds.values() if b and b[-1]["outcome"] != "beaten"]
    out.append(f"games ending inside a blind: {len(final)} (lost {sum(r['outcome'] == 'lost' for r in final)}, "
               f"truncated {sum(r['outcome'] == 'truncated' for r in final)}, dead end {sum(r['outcome'] == 'dead_end' for r in final)})")
    out.append("final blind by ante and Boss: n, chips/target median [p25, p75], hands left, discards left, jokers")
    grp = collections.defaultdict(list)
    for r in final:
        grp[(int(r["ante"]), bool(r["boss"]))].append(r)
    for (ante, boss), rs in sorted(grp.items()):
        q = np.nanpercentile([_ratio(r) for r in rs], [25, 50, 75])
        out.append(f"  ante {ante} {'Boss' if boss else 'S/B '}  n {len(rs):4d}  {q[1]:.2f} [{q[0]:.2f}, {q[2]:.2f}]  "
                   f"hands {np.mean([float(r['hands_left']) for r in rs]):.2f}  discards {np.mean([float(r['discards_left']) for r in rs]):.2f}  "
                   f"jokers {np.mean([int(r['n_jokers_end']) for r in rs]):.2f}")
    narrow = [r for r in job["blinds"] if r["outcome"] == "beaten" and _ratio(r) < NARROW]
    out.append(f"blinds beaten narrowly (chips/target < {NARROW}, a descriptive cut): {len(narrow)} of "
               f"{sum(r['outcome'] == 'beaten' for r in job['blinds'])}; below 1 (a joker saved the run): "
               f"{sum(_ratio(r) < 1 for r in narrow)}")
    if narrow:
        out.append(f"  narrow: hands left {np.mean([float(r['hands_left']) for r in narrow]):.2f}, discards left "
                   f"{np.mean([float(r['discards_left']) for r in narrow]):.2f}, jokers {np.mean([int(r['n_jokers_end']) for r in narrow]):.2f}, "
                   f"xMult {np.mean([sum(x['key'] in xm for x in json.loads(r['end_board'])) for r in narrow]):.2f}")
    out.append("per-ante pass rates (blind rows entered, beaten) and money at shop entry by ante (visits):")
    ent_b = collections.Counter((int(r["ante"]), r["outcome"] == "beaten") for r in job["blinds"])
    money = collections.defaultdict(list)
    for row in job["rows"]:
        for v in row.get("visits", []):
            money[int(v["ante"])].append(int(v["dollars_in"]))
    for ante in sorted({k[0] for k in ent_b}):
        n_in, n_ok = ent_b[(ante, True)] + ent_b[(ante, False)], ent_b[(ante, True)]
        m = money.get(ante, [])
        out.append(f"  ante {ante}: entered {n_in}, beaten {n_ok} ({n_ok / max(1, n_in):.1%}); "
                   f"$ at shop entry {np.mean(m) if m else float('nan'):.1f} over {len(m)} visits")
    out.append(f"wins {sum(int(r['won']) for r in job['rows'])}")
    mix = collections.defaultdict(collections.Counter)
    for h in job["hands"]:
        mix[h["ante"]][h["hand_type"] or "(none)"] += 1
    out.append("played-hand mix by ante (share of hands):")
    for ante in sorted(mix, key=lambda x: int(x or 0)):
        c = mix[ante]
        n = sum(c.values())
        out.append(f"  ante {ante}: n {n}  " + ", ".join(f"{k} {v / n:.0%}" for k, v in c.most_common(5)))
    out.append("board at blind entry by ante: jokers, xMult, copy (means)")
    ent = collections.defaultdict(list)
    for r in job["blinds"]:
        keys = [x["key"] for x in json.loads(r["entry_board"])]
        ent[int(r["ante"])].append((len(keys), sum(k in xm for k in keys), sum(k in cp for k in keys)))
    for ante, v in sorted(ent.items()):
        v = np.array(v)
        out.append(f"  ante {ante}: n {len(v)}  jokers {v[:, 0].mean():.2f}  xMult {v[:, 1].mean():.2f}  copy {v[:, 2].mean():.2f}")
    return out


def cmd_readout(a) -> int:
    xm, cp = labels()
    lines = []
    for job in load(a.results):
        lines += readout(job, xm, cp)
    if a.pair_with:
        base = {(j["agent"]): j for j in load(a.pair_with) if j["arm"] == "A"}
        for job in load(a.results):
            g1 = base.get(job["agent"])
            if g1 is None or job["arm"] == "A":
                continue
            fa, fb = by_seed(g1["blinds"]), by_seed(job["blinds"])
            both = [s for s in fa if s in fb]
            dif = [sum(r["outcome"] == "beaten" for r in fb[s]) - sum(r["outcome"] == "beaten" for r in fa[s]) for s in both]
            lines.append(f"== paired {job['agent']}: AF minus A blinds per deal over {len(both)} deals: mean {np.mean(dif):+.3f}; "
                         f"deals changed {sum(d != 0 for d in dif)}")
            short = [(s, fa[s][-1], fb[s][-1]) for s in both if fa[s] and fb[s] and fa[s][-1]["outcome"] != "beaten"
                     and fb[s][-1]["outcome"] != "beaten"]
            lines.append(f"   deals ending inside a blind in both arms: {len(short)}; final chips/target median A "
                         f"{np.nanmedian([_ratio(x[1]) for x in short]) if short else float('nan'):.2f}, AF "
                         f"{np.nanmedian([_ratio(x[2]) for x in short]) if short else float('nan'):.2f}; same final blind index "
                         f"{sum(x[1]['blind_index'] == x[2]['blind_index'] for x in short)}")
    if any(j["arm"] == "AF" for j in load(a.results)):
        lines.append("== AF replacements: the AF choice on changed decisions (key or action type), per copy")
        for job in load(a.results):
            if job["arm"] != "AF":
                continue
            c = collections.Counter(x["af_key"] or f"type {x['af_type']}" for x in job["af_changes"])
            lines.append(f"  {job['agent']}: {sum(c.values())} changed; " + ", ".join(f"{k} {v}" for k, v in c.most_common(10)))
    text = "\n".join(lines)
    print(text)
    if a.out:
        Path(a.out).write_text(text + "\n")
    return 0


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gates")
    g.add_argument("--results", required=True)
    g.add_argument("--seeds", type=int, default=300)
    g.add_argument("--seed-offset", type=int, default=100_000)
    e = sub.add_parser("exposure")
    e.add_argument("--baseline", default=str(ROOT / "data" / "jackdaw_0.2.3" / "shop_baseline"))
    e.add_argument("--agents", nargs="+", default=["shop04c_s1", "shop04c_s2", "shop04c_s3"])
    e.add_argument("--seeds", type=int, default=300)
    e.add_argument("--seed-offset", type=int, default=100_000)
    r = sub.add_parser("readout")
    r.add_argument("--results", required=True)
    r.add_argument("--pair-with", default=None)
    r.add_argument("--out", default=None)
    a = p.parse_args()
    sys.exit({"gates": cmd_gates, "exposure": cmd_exposure, "readout": cmd_readout}[a.cmd](a))


if __name__ == "__main__":
    main()
