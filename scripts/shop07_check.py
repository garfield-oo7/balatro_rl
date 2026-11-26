"""shop07 gates and readouts (notes/decisions/shop07_plan.md sections 4-5). Reads results.json files written by
`rust_shop_panel.py --out DIR` and recorded shop_baseline folders; plays nothing, writes only its report.

    shop07_check.py g0       --results G0/results.json [--baseline data/jackdaw_0.2.3/shop_baseline]
    shop07_check.py validity --arm AO --results AO/results.json [--seeds 300 --seed-offset 100000]
    shop07_check.py validity --arm LH --results LH/results.json --control G0/results.json
    shop07_check.py exposure --results AO/results.json
    shop07_check.py readout-ao --results AO/results.json --control G0/results.json
    shop07_check.py readout-lh --results LH/results.json --control G0/results.json

**g0** (decision procedure step 1): each copy's arm A replay, written with the recording code (`rust_shop_panel.record`,
into a temporary folder), equals its recorded games. Gating: every copy's runs.csv matches deal for deal on
G0_RUN_COLUMNS (blinds, outcome = ante/won/dead_end, steps, wins), and copy 1 equals the G1 folder
(`shop04c_s1+ownshopG1`) byte for byte in runs.csv, events.csv, hand_events.csv, blinds.csv, hands.csv and game_end.csv
(none holds a timing column). Not gating (Sol freeze r1.1): copies 2-3 against `shop04c_sK+ownshop` byte for byte in
runs.csv, events.csv, hand_events.csv and visits.csv, printed as DIAG lines. Exit 1 on a gating difference.

**Every command first requires exactly one job of the intended arm for each of shop04c_s1-s3 and nothing else
(missing, duplicate, unknown or other-arm jobs fail: INVALID RUN), for the treatment and for the G0 control.

**validity** (step 2, arm AO or LH): exactly the panel deals once each per copy; masked_taken 0; dead ends 0; no game
truncated by a step cap (game_end outcome); per game engine steps = agent steps + rule swaps, rule swaps = AO's swap
count, firings = firing-log rows; every logged firing in scope (Antes 3-8), its swaps = 0 for a no-op. Refused swaps
and rule assertion failures stop the run (no results.json), so a complete results.json has none. Exit 1 on failure.

**exposure** (step 3): per copy, distinct deals with at least one firing that changed the board's relative order; >= 30 per
copy, else INADEQUATE EXPOSURE.

**readout-ao / readout-lh**: the secondary readouts (descriptive; plan sections 4 and 5).
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import math
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import raw_files as rf  # noqa: E402

EXPOSURE_MIN = 30
# G0 (plan section 4 step 1). Gating: every copy's recorded runs.csv rows match deal for deal on G0_RUN_COLUMNS
# (blinds, outcome = ante/won/dead_end, steps, wins), and copy 1's six G1 files are byte-identical (no timing columns
# exist in them, so byte identity = every non-timing column). Not gating (Sol freeze r1.1): the byte comparison of
# copies 2-3's other recorded files, printed as DIAG lines only.
G0_RUN_COLUMNS = ("seed", "blinds", "ante", "won", "steps", "dead_end")
G0_FILES = {"shop04c_s1": ("+ownshopG1", ("runs.csv", "events.csv", "hand_events.csv", "blinds.csv", "hands.csv", "game_end.csv")),
            "shop04c_s2": ("+ownshop", ()),
            "shop04c_s3": ("+ownshop", ())}
G0_DIAG_FILES = {"shop04c_s1": (), "shop04c_s2": ("runs.csv", "events.csv", "hand_events.csv", "visits.csv"),
                 "shop04c_s3": ("runs.csv", "events.csv", "hand_events.csv", "visits.csv")}


def load(path: str) -> dict:
    return json.load(open(path))


def jobs(res: dict, arm: str | None = None) -> list[dict]:
    return [j for j in res["results"] if arm is None or j["arm"] == arm]


COPIES = ("shop04c_s1", "shop04c_s2", "shop04c_s3")


def copy_set(res: dict, arm: str) -> tuple[dict[str, dict], list[str]]:
    """The jobs of `res` as {agent: job} when they are exactly one job of `arm` for each of COPIES and nothing else (Sol
    code r1.2: no missing, duplicate, unknown or other-arm job); else ({}, the reasons)."""
    bad = []
    other = sorted({j["arm"] for j in res["results"]} - {arm})
    if other:
        bad.append(f"jobs of other arms present: {other}")
    agents = [j["agent"] for j in res["results"] if j["arm"] == arm]
    dup = sorted({x for x in agents if agents.count(x) > 1})
    if dup:
        bad.append(f"duplicate {arm} jobs: {dup}")
    if sorted(set(agents)) != sorted(COPIES):
        bad.append(f"{arm} copies {sorted(set(agents))}, expected exactly {list(COPIES)}")
    return ({} if bad else {j["agent"]: j for j in res["results"]}), bad


def fail_set(what: str, bad: list[str]) -> int:
    print("\n".join(f"FAIL {what}: {b}" for b in bad) + f"\n{what}: FAIL (incomplete or mixed results; INVALID RUN)")
    return 1


def by_seed(rows: list[dict]) -> dict[int, list[dict]]:
    d: dict[int, list[dict]] = collections.defaultdict(list)
    for r in rows:
        d[int(r["seed"])].append(r)
    return d


def ci(x) -> tuple[float, float]:
    x = np.asarray(x, dtype=float)
    return float(x.mean()), 1.96 * float(x.std(ddof=1)) / math.sqrt(len(x)) if len(x) > 1 else 0.0


# ------------------------------------------------------------------------------------------------ g0
def cmd_g0(a) -> int:
    import rust_shop_panel as panel
    res = load(a.results)
    js, bad = copy_set(res, "A")
    if bad:
        return fail_set("G0", bad)
    base = Path(a.baseline)
    lines, diag = [], []

    def compare(mine: Path, ref: Path, f: str) -> str | None:
        """None when byte-identical (logs the line), else the difference."""
        x, y = rf.read_bytes(mine / f), rf.read_bytes(ref / f)
        if x == y:
            lines.append(f"{mine.name} {f}: identical ({len(x.splitlines()) - 1} rows) to {ref.name}")
            return None
        xl, yl = x.decode().splitlines(), y.decode().splitlines()
        first = next((i for i in range(min(len(xl), len(yl))) if xl[i] != yl[i]), min(len(xl), len(yl)))
        return (f"{mine.name} {f}: DIFFERS from {ref.name} (rows {len(xl) - 1} vs {len(yl) - 1}; first differing line "
                f"{first}: {xl[first][:160] if first < len(xl) else '<end>'!r} vs "
                f"{yl[first][:160] if first < len(yl) else '<end>'!r})")

    def run_cols(path: Path) -> dict[str, tuple]:
        return {r["seed"]: tuple(r[c] for c in G0_RUN_COLUMNS) for r in csv.DictReader(rf.open_text(path))}

    with tempfile.TemporaryDirectory() as tmp:
        for agent in COPIES:
            suffix, files = G0_FILES[agent]
            out = Path(tmp) / agent
            panel.record([js[agent]], res["thresholds"], "G0", out=out, ownshop="+ownshopG0")
            mine = out / "shop_baseline" / f"{agent}+ownshopG0"
            ref = base / f"{agent}{suffix}"
            x, y = run_cols(mine / "runs.csv"), run_cols(ref / "runs.csv")
            off = sorted(set(x) ^ set(y)) + sorted(s for s in set(x) & set(y) if x[s] != y[s])
            if off:
                s = off[0]
                bad.append(f"{agent} runs.csv {'/'.join(G0_RUN_COLUMNS[1:])}: {len(off)} deals differ from {ref.name} "
                           f"(deals {len(x)} vs {len(y)}; first {s}: {x.get(s)} vs {y.get(s)})")
            else:
                lines.append(f"{agent} runs.csv {'/'.join(G0_RUN_COLUMNS[1:])}: all {len(x)} deals match {ref.name}")
            bad += [d for f in files if (d := compare(mine, ref, f))]
            diag += [d for f in G0_DIAG_FILES[agent] if (d := compare(mine, ref, f))]
    print("\n".join(lines + [f"DIAG (not gating) {d}" for d in diag] + [f"FAIL {b}" for b in bad]
                    + [f"G0: {'PASS' if not bad else 'FAIL (INVALID RUN)'}"]))
    return 1 if bad else 0


def cmd_same(a) -> int:
    """Two results.json of the same jobs (e.g. the pre-shop07 code and this code, arm A on non-panel deals): every
    CSV the recording code writes is byte-identical."""
    import rust_shop_panel as panel
    x, y = load(a.results), load(a.other)
    bad, n = [], 0
    with tempfile.TemporaryDirectory() as tmp:
        for res, tag in ((x, "x"), (y, "y")):
            panel.record(res["results"], res["thresholds"], "same", out=Path(tmp) / tag, ownshop="+ownshop")
        for f in rf.csv_tree(Path(tmp) / "x"):          # logical <name>.csv paths, plain or .csv.gz (data_csv_gz)
            g = Path(tmp) / "y" / f.relative_to(Path(tmp) / "x")
            n += 1
            if not rf.exists(g) or rf.read_bytes(f) != rf.read_bytes(g):
                bad.append(str(f.relative_to(Path(tmp) / "x")))
        extra = {str(p.relative_to(Path(tmp) / "y")) for p in rf.csv_tree(Path(tmp) / "y")} - \
                {str(p.relative_to(Path(tmp) / "x")) for p in rf.csv_tree(Path(tmp) / "x")}
        bad += [f"only in --other: {e}" for e in sorted(extra)]
    print(f"{n} CSV files compared; {'all identical' if not bad else 'DIFFER: ' + ', '.join(bad)}")
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ validity
def validity(job: dict, seeds: range) -> list[str]:
    bad: list[str] = []
    name = f"{job['agent']}/{job['arm']}"
    got = [int(r["seed"]) for r in job["rows"]]
    if sorted(got) != list(seeds) or len(set(got)) != len(got):
        bad.append(f"{name}: deals are not exactly {seeds.start}..{seeds.stop - 1} once each")
    ends = by_seed(job["game_end"])
    fir = by_seed(job.get("ao_log", []))
    for r in job["rows"]:
        s = int(r["seed"])
        fail = lambda m: bad.append(f"{name} deal {s}: {m}")  # noqa: E731
        if r["masked_taken"]:
            fail(f"masked_taken {r['masked_taken']}")
        if r["dead_end"]:
            fail("dead end")
        e = ends.get(s, [])
        if len(e) != 1:
            fail(f"{len(e)} game_end rows")
        elif e[0]["outcome"] == "truncated":
            fail("truncated by a step cap")
        if job["arm"] == "AO":
            if r["engine_steps"] != r["steps"] or r["steps"] != r["agent_steps"] + r["rule_swaps"]:
                fail(f"steps {r['steps']} engine {r['engine_steps']} agent {r['agent_steps']} swaps {r['rule_swaps']}")
            if r["rule_swaps"] != r["ao_swaps"] or r["ao_firings"] != len(fir.get(s, [])):
                fail("AO counters disagree with the firing log")
            for f in fir.get(s, []):
                if not 3 <= int(f["ante"]) <= 8 or (f["reason"] and int(f["swaps"])):
                    fail(f"firing out of scope or a no-op with swaps: {f}")
        if job["arm"] == "LH" and r["agent_steps"] != r["steps"]:
            fail(f"LH agent steps {r['agent_steps']} != steps {r['steps']}")
    return bad


def cmd_validity(a) -> int:
    res = load(a.results)
    seeds = range(a.seed_offset, a.seed_offset + a.seeds)
    js, bad = copy_set(res, a.arm)
    if bad:
        return fail_set("validity", bad)
    ctl = {}
    if a.arm == "LH":                                    # plan section 5 LH0: Antes 1-4 identical to arm A's
        if not a.control:
            return fail_set("validity", ["--control (G0 results) is required for LH"])
        ctl, cbad = copy_set(load(a.control), "A")
        if cbad:
            return fail_set("validity (control)", cbad)
    for agent in COPIES:
        job = js[agent]
        b = validity(job, seeds)
        if a.arm == "LH":
            mine, theirs = by_seed(job["blinds"]), by_seed(ctl[agent]["blinds"])
            early = lambda rows: [r for r in rows if int(r["ante"]) <= 4]  # noqa: E731
            diff = [s for s in mine if early(mine[s]) != early(theirs.get(s, []))]
            print(f"{agent}/LH: Antes 1-4 blind rows equal to G0's on {len(mine) - len(diff)} of {len(mine)} deals")
            b += [f"{agent}/LH deal {s}: Ante 1-4 blind rows differ from G0's" for s in diff]
        print(f"{agent}/{a.arm}: {'valid' if not b else f'{len(b)} failures'}; games {len(job['rows'])}, "
              f"masked_taken {sum(r['masked_taken'] for r in job['rows'])}, dead ends {sum(r['dead_end'] for r in job['rows'])}, "
              f"truncated {sum(1 for g in job['game_end'] if g['outcome'] == 'truncated')}")
        bad += b
    print("\n".join(f"FAIL {b}" for b in bad[:40]))
    print(f"validity: {'PASS' if not bad else 'FAIL (INVALID RUN)'}")
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ exposure
def cmd_exposure(a) -> int:
    js, bad = copy_set(load(a.results), "AO")
    if bad:
        return fail_set("exposure", bad)
    ok = True
    for agent in COPIES:
        job = js[agent]
        n = len({int(r["seed"]) for r in job["rows"] if r["ao_changing_firings"] > 0})   # distinct deals
        tot = collections.Counter()
        for r in job["rows"]:
            for k, v in r.items():
                if k.startswith("ao_") and isinstance(v, int):
                    tot[k] += v
        ok &= n >= EXPOSURE_MIN
        print(f"{agent}: exposed games {n} of {len(job['rows'])} ({'MET' if n >= EXPOSURE_MIN else 'BELOW'} {EXPOSURE_MIN}); "
              + ", ".join(f"{k} {v}" for k, v in sorted(tot.items())))
    print(f"exposure: {'MET on every copy' if ok else 'INADEQUATE EXPOSURE'}")
    return 0 if ok else 2


# ------------------------------------------------------------------------------------------------ readouts
def pass_rates(job: dict) -> dict[int, tuple[int, int]]:
    c = collections.defaultdict(lambda: [0, 0])
    for b in job["blinds"]:
        c[int(b["ante"])][0] += 1
        c[int(b["ante"])][1] += int(b["outcome"] == "beaten")
    return {k: tuple(v) for k, v in sorted(c.items())}


def ratio(b: dict) -> float:
    t = float(b["target"] or 0)
    return float(b["chips"]) / t if t else float("nan")


def paired(job: dict, ctl: dict) -> list[str]:
    a = {int(r["seed"]): r for r in ctl["rows"]}
    t = {int(r["seed"]): r for r in job["rows"]}
    d = np.array([t[s]["blinds"] - a[s]["blinds"] for s in sorted(t)])
    m, h = ci(d)
    wins_t = sorted(s for s in t if t[s]["won"])
    wins_a = sorted(s for s in a if a[s]["won"])
    return [f"{job['agent']}: {job['arm']} minus A {m:+.3f} +/- {h:.3f} (CI {m - h:+.3f} to {m + h:+.3f}); games changed "
            f"{int((d != 0).sum())}, better {int((d > 0).sum())}, worse {int((d < 0).sum())}; wins {job['arm']} {wins_t} "
            f"vs A {wins_a}"]


def cmd_readout_ao(a) -> int:
    (js, bad), (ctl, cbad) = copy_set(load(a.results), "AO"), copy_set(load(a.control), "A")
    if bad or cbad:
        return fail_set("readout", bad + cbad)
    out = []
    for job in (js[x] for x in COPIES):
        c = ctl[job["agent"]]
        out += paired(job, c)
        log = job["ao_log"]
        by_ante = collections.defaultdict(lambda: collections.Counter())
        for f in log:
            k = by_ante[int(f["ante"])]
            k["firings"] += 1
            k["swaps"] += int(f["swaps"])
            k["changed"] += int(f["changed"])
            k[f"noop_{f['reason']}" if f["reason"] else "ran"] += 1
            if f["s_before"]:
                k["s_up"] += int(Fraction(f["s_after"]) > Fraction(f["s_before"]))
        reached = collections.Counter()                  # games with a shop exit in scope at each ante
        for s, fs in by_seed(log).items():
            for ante in {int(f["ante"]) for f in fs}:
                reached[ante] += 1
        for ante, k in sorted(by_ante.items()):
            out.append(f"  ante {ante}: " + ", ".join(f"{x} {v}" for x, v in sorted(k.items()))
                       + f"; per game with a firing at this ante ({reached[ante]}): firings {k['firings'] / reached[ante]:.2f}, "
                       f"swaps {k['swaps'] / reached[ante]:.2f}")
        trans = collections.Counter((f["copies_before"], f["copies_after"]) for f in log if f["copies_before"] and int(f["changed"]))
        for (b, x), n in trans.most_common(10):
            out.append(f"  copy targets changed ({n}x): {b}  =>  {x}")
        ran = [f for f in log if not f["reason"] and f["s_before"]]
        if ran:
            gain = [float(Fraction(f["s_after"]) / Fraction(f["s_before"])) for f in ran if Fraction(f["s_before"]) > 0]
            out.append(f"  surrogate after / before over {len(ran)} firings that ran: mean {np.mean(gain):.3f}, "
                       f"median {np.median(gain):.3f}, share raised {np.mean([g > 1 for g in gain]):.3f}")
        copies = [(f["copies_before"], f["copies_after"]) for f in log if f["copies_before"]]
        nothing = lambda s: sum(1 for x in s.split() if x.endswith("->-"))  # noqa: E731
        out.append(f"  copy jokers: {len(copies)} firings with one; copying nothing before {sum(nothing(b) for b, _ in copies)}, "
                   f"after {sum(nothing(x) for _, x in copies)}")
        pr_t, pr_a = pass_rates(job), pass_rates(c)
        out.append("  pass rate per blind entered, ante: AO vs A: " + "; ".join(
            f"{k} {pr_t[k][1]}/{pr_t[k][0]} vs {pr_a.get(k, (0, 0))[1]}/{pr_a.get(k, (0, 0))[0]}" for k in pr_t))
        # first blind after a changing firing, paired with arm A's blind of the same index on the same deal
        bt, ba = by_seed(job["blinds"]), by_seed(c["blinds"])
        pairs = []
        for f in log:
            if not int(f["changed"]):
                continue
            s = int(f["seed"])
            nxt = next((b for b in bt.get(s, []) if int(b["entry_step"]) > int(f["step"])), None)
            if nxt is None:
                continue
            twin = next((b for b in ba.get(s, []) if b["blind_index"] == nxt["blind_index"]), None)
            pairs.append((ratio(nxt), ratio(twin) if twin else float("nan"), nxt["outcome"], twin["outcome"] if twin else "not reached"))
        if pairs:
            r = np.array([p[0] for p in pairs])
            q = np.array([p[1] for p in pairs])
            both = ~np.isnan(q)
            out.append(f"  first blind after a changing firing: {len(pairs)}; AO chips/target median {np.median(r):.3f}, beaten "
                       f"{sum(p[2] == 'beaten' for p in pairs)}; same blind in A reached {int(both.sum())}, median "
                       f"{np.median(q[both]) if both.any() else float('nan'):.3f}, beaten {sum(p[3] == 'beaten' for p in pairs)}")
    print("\n".join(out))
    if a.out:
        Path(a.out).write_text("\n".join(out) + "\n")
    return 0


def cmd_readout_lh(a) -> int:
    (js, bad), (ctl, cbad) = copy_set(load(a.results), "LH"), copy_set(load(a.control), "A")
    if bad or cbad:
        return fail_set("readout", bad + cbad)
    out, diffs = [], []
    for job in (js[x] for x in COPIES):
        c = ctl[job["agent"]]
        out += paired(job, c)
        t = {int(r["seed"]): r["blinds"] for r in job["rows"]}
        diffs.append([t[s] - x["blinds"] for s, x in sorted((int(x["seed"]), x) for x in c["rows"])])
        # rescue: arm A's losing Ante 5-8 blinds at >= 0.80 of the target, matched by deal and blind index
        bt = by_seed(job["blinds"])
        won = {int(r["seed"]) for r in job["rows"] if r["won"]}
        cnt, deals = collections.Counter(), set()
        for b in c["blinds"]:
            if int(b["ante"]) >= 5 and b["outcome"] == "lost" and ratio(b) >= 0.80:
                s = int(b["seed"])
                deals.add(s)
                twin = next((x for x in bt.get(s, []) if x["blind_index"] == b["blind_index"]), None)
                cnt["never reached" if twin is None else "cleared" if twin["outcome"] == "beaten" else "lost"] += 1
        out.append(f"  rescue: arm A's close late losses {sum(cnt.values())}: " + ", ".join(f"{k} {v}" for k, v in sorted(cnt.items()))
                   + f"; LH wins {len(deals & won)} of those {len(deals)} deals")
        for name, j in (("LH", job), ("A", c)):
            late = [b for b in j["blinds"] if int(b["ante"]) >= 5]
            out.append(f"  {name}: discards used per Ante 5-8 blind {np.mean([int(b['discards_used']) for b in late]):.2f} "
                       f"over {len(late)} blinds")
        rows = job["rows"]
        secs = [float(x["seconds"]) for x in job["lh_log"]]
        out.append(f"  LH decisions {sum(r['lh_decisions'] for r in rows)}, replaced {sum(r['lh_replaced'] for r in rows)}, "
                   f"changed {sum(r['lh_changed'] for r in rows)}, decisions with a face-down card {sum(r['lh_face_down'] for r in rows)}; "
                   f"seconds per replaced decision mean {np.mean(secs) if secs else 0:.2f}")
    if len(diffs) == 3:
        m, h = ci(np.mean(np.array(diffs), axis=0))
        out.append(f"copies-mean LH minus A {m:+.3f} +/- {h:.3f} (CI {m - h:+.3f} to {m + h:+.3f}); descriptive")
    print("\n".join(out))
    if a.out:
        Path(a.out).write_text("\n".join(out) + "\n")
    return 0


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("g0")
    g.add_argument("--results", required=True)
    g.add_argument("--baseline", default=str(ROOT / "data" / "jackdaw_0.2.3" / "shop_baseline"))
    s = sub.add_parser("same")
    s.add_argument("--results", required=True)
    s.add_argument("--other", required=True)
    v = sub.add_parser("validity")
    v.add_argument("--results", required=True)
    v.add_argument("--seeds", type=int, default=300)
    v.add_argument("--seed-offset", type=int, default=100_000)
    v.add_argument("--control", default=None, help="G0 results.json (required for LH: the Antes 1-4 check)")
    v.add_argument("--arm", required=True, choices=("AO", "LH"))
    e = sub.add_parser("exposure")
    e.add_argument("--results", required=True)
    for name in ("readout-ao", "readout-lh"):
        r = sub.add_parser(name)
        r.add_argument("--results", required=True)
        r.add_argument("--control", required=True)
        r.add_argument("--out", default=None)
    a = p.parse_args()
    fn = {"g0": cmd_g0, "same": cmd_same, "validity": cmd_validity, "exposure": cmd_exposure, "readout-ao": cmd_readout_ao,
          "readout-lh": cmd_readout_lh}[a.cmd]
    raise SystemExit(fn(a))


if __name__ == "__main__":
    main()
