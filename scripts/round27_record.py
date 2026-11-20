"""Round 27: record Stage B's six cells into data/round27_rr78_966000/ (AGENTS.md "After every training run").

Usage: python scripts/round27_record.py [--schedule chunks.tsv] [--sizing sizing.json] [--readout readoutB.json]
                                        [--build-head SHA] [--data-out DIR]

Cells: shop13c_s1-s3+ov2 x {LH2RRAOa4 (control), LH2RR78AOa4 (treatment)} on deals 966000-966599.

Before anything is written, the frozen checker's Stage B gates run again (round27_check.check_chunk on every counted row
of the schedule, the build head of the readout), the counted chunks must tile 966000 + N (N from the sizing record), and
P rebuilt from the gated games must equal readoutB.json. readoutB.json declares no Stage B file hashes, so the gates are
rerun rather than matched by hash. Every results file is hashed before the gates and again after recording; a file
read for recording must have the hash taken before the gates.

Zero fill (plan section 3): the treatment played only the listed pairs. The treatment cell is the checker's filled world
(round27_check.filled): the treatment game where it was played, else the control game, so every unplayed pair has a
difference of exactly 0. per_seed.csv therefore reproduces P exactly. fill.csv in each treatment folder names the source
of every game. One copy is recorded at a time (`rust_shop_panel.record`) to bound memory; blinds.csv is gzipped. Never
overwrites: an existing --data-out refuses.
"""
from __future__ import annotations

import argparse
import csv
import collections
import gzip
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import round27_check as r27  # noqa: E402

RD = ROOT / "notes" / "decisions" / "rust_port" / "round27"
HEAD = "2342c2b9f3bdd293b2734e12015aa1ec6eb0c200"
CTRL, TREAT = r27.CTRL, r27.TREAT
ARMS = (CTRL, TREAT)
FIRST = r27.STAGE_B.start
TOL = 1e-12
ENTRY = ("Round 27 RR78: LH2RR78AOa4 (RR at Antes 4-8) vs LH2RRAOa4 (RR at Antes 4-6), shop13c finals, 966000-966599, "
         "Mac wheel, build 2342c2b9f; LH2RR78AOa4 rows are the zero-filled world: games played on the listed pairs, "
         "the control game on every other pair (difference 0 by design, plan section 3; fill.csv)")


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def refuse(msg: str) -> int:
    print(f"REFUSED {msg}\nrecord: nothing recorded")
    return 1


def results_path(out: str) -> Path:
    res, _ = r27.c22._out_files(r27.resolve(out))  # noqa: SLF001
    if res is None:
        raise SystemExit(f"{out}: no results file")
    return res


def gate_pass(rows: list[dict], head: str) -> tuple[dict, dict, dict[tuple[int, int], str], list[str]]:
    """(control {(copy, deal): (blinds, won)}, treatment same, {(copy, deal): chunk} of played treatment games,
    gate failures) from the frozen checker, one chunk at a time; the games themselves are dropped after each chunk."""
    ctrl, treat, played, bad = {}, {}, {}, []
    for r in rows:
        c, t, g = r27.check_chunk(r, head, collections.Counter())
        bad += [f"chunk {r['chunk']} [{x}] {m}" for x in r27.GATES for m in g[x]]
        ctrl.update({k: (int(v["row"]["blinds"]), int(v["row"]["won"])) for k, v in c.items()})
        treat.update({k: (int(v["row"]["blinds"]), int(v["row"]["won"])) for k, v in t.items()})
        played.update({k: r["chunk"] for k in t})
        print(f"gates {r['chunk']}: control {len(c)}, treatment {len(t)}, failures {sum(len(g[x]) for x in r27.GATES)}")
        del c, t
    return ctrl, treat, played, bad


def primary(ctrl: dict, world: dict, deals: list[int]) -> dict:
    xs = [[float(world[(k, d)][0]) for d in deals] for k in r27.COPIES]
    ys = [[float(ctrl[(k, d)][0]) for d in deals] for k in r27.COPIES]
    P = r27.s20.primary(xs, ys)
    d = np.mean([np.asarray(x) - np.asarray(y) for x, y in zip(xs, ys)], axis=0)
    P["nonzero_deals"] = int((d != 0).sum())
    return P


def same_p(got: dict, want: dict) -> list[str]:
    bad = [f"{k} {got[k]!r} != readout {want[k]!r}" for k in ("P", "sd", "lower", "upper", "h")
           if abs(got[k] - want[k]) > TOL]
    bad += [f"nonzero_deals {got['nonzero_deals']} != {want['nonzero_deals']}"] if got["nonzero_deals"] != want["nonzero_deals"] else []
    for g, w in zip(got["copies"], want["copies"]):
        bad += [f"copy {w['copy']} {k} {g[k]!r} != {w[k]!r}" for k in ("d", "h", "mean_x", "mean_y") if abs(g[k] - w[k]) > TOL]
        bad += [f"copy {w['copy']} {k} {g[k]} != {w[k]}" for k in ("better", "worse", "same") if g[k] != w[k]]
    return bad


def job_of(doc: dict, k: int, arm: str) -> dict:
    (j,) = [x for x in doc["results"] if (x["agent"], x["arm"]) == (r27.agent(k), arm)]
    return j


def take(job: dict, keep) -> dict:
    """The job restricted to the games whose seed passes `keep`: rows and every list stream, by each element's seed."""
    out = {}
    for key, v in job.items():
        if isinstance(v, list):
            if any("seed" not in e for e in v):
                raise SystemExit(f"{job['agent']} {job['arm']}: stream {key} has an element without a seed")
            out[key] = [e for e in v if keep(int(e["seed"]))]
        else:
            out[key] = v
    return out


def append(m: dict | None, j: dict, name: str) -> dict:
    """shop25_record.merge_cell's merge: the first chunk's job, then every list stream concatenated; identity, model,
    offer_log and the key set must agree across chunks."""
    if m is None:
        m = {k: (list(v) if isinstance(v, list) else v) for k, v in j.items()}
        m["seconds"] = float(j.get("seconds") or 0.0)
        return m
    for k in ("agent", "arm", "model", "offer_log", "identity"):
        if j.get(k) != m.get(k):
            raise SystemExit(f"{m['agent']} {m['arm']}: {name} has another {k}")
    if set(j) != set(m):
        raise SystemExit(f"{m['agent']} {m['arm']}: {name} keys {sorted(set(j) ^ set(m))} differ")
    for k, v in j.items():
        if isinstance(v, list):
            m[k] += v
    m["seconds"] += float(j.get("seconds") or 0.0)
    return m


def finish(m: dict, deals: list[int], engines: list[dict]) -> dict:
    order = {s: i for i, s in enumerate(sorted(int(x["seed"]) for x in m["rows"]))}
    for k, v in m.items():
        if isinstance(v, list):
            v.sort(key=lambda e: order[int(e["seed"])])
    if [int(x["seed"]) for x in m["rows"]] != deals:
        raise SystemExit(f"{m['agent']} {m['arm']}: rows do not cover {deals[0]}..{deals[-1]} once each")
    m["identity"] = {**m["identity"], "engine_by_chunk": engines}
    return m


def copy_cells(rows: list[dict], k: int, played: dict, hashes: dict, deals: list[int]) -> tuple[dict, dict, dict, list]:
    """(thresholds, control cell, filled treatment cell, fill rows) of copy k, each results file hashed as it is read."""
    th, mc, mt, fill, eng = None, None, None, [], []

    def load(out: str) -> dict:
        p = results_path(out)
        doc, raw = r27.c22.read_results_file(p)
        if hashlib.sha256(raw).hexdigest() != hashes[str(p)]:
            raise SystemExit(f"{p}: changed since the gates ran")
        nonlocal th
        if th is None:
            th = doc["thresholds"]
        elif doc["thresholds"] != th:
            raise SystemExit(f"{p}: thresholds {doc['thresholds']} differ from {th}")
        return doc

    for r in rows:
        cdoc, tdoc = load(r["control_out"]), load(r["treatment_out"])
        cj, tj = job_of(cdoc, k, CTRL), job_of(tdoc, k, TREAT)
        mine = {d for (kk, d), ch in played.items() if kk == k and ch == r["chunk"]}
        if {int(x["seed"]) for x in tj["rows"]} != mine:
            raise SystemExit(f"copy {k} {r['chunk']}: treatment rows are not the gated played set")
        eng.append({"chunk": r["chunk"], "deals": [int(r["start"]), int(r["start"]) + int(r["n"])],
                    "engine": cj["identity"].get("engine"), "treatment_engine": tj["identity"].get("engine")})
        fillj = take(cj, lambda s: s not in mine)
        t = {key: (v + fillj[key] if isinstance(v, list) else v) for key, v in tj.items()}
        mc, mt = append(mc, cj, r["chunk"]), append(mt, t, r["chunk"])
        fill += [{"seed": s, "source": "played" if s in mine else "control_fill", "chunk": r["chunk"]}
                 for s in range(int(r["start"]), int(r["start"]) + int(r["n"]))]
        del cdoc, tdoc, cj, tj, fillj, t
    ce = [{"chunk": e["chunk"], "deals": e["deals"], "engine": e["engine"]} for e in eng]
    te = [{"chunk": e["chunk"], "deals": e["deals"], "engine": e["treatment_engine"]} for e in eng]
    return th, finish(mc, deals, ce), finish(mt, deals, te), fill


def from_per_seed(per_seed: Path, deals: list[int]) -> dict:
    b = {(r["agent"], int(r["seed"])): (int(r["blinds"]), 0) for r in csv.DictReader(open(per_seed))}
    ctrl = {(k, d): b[(f"{r27.agent(k)}+shop{CTRL}", d)] for k in r27.COPIES for d in deals}
    world = {(k, d): b[(f"{r27.agent(k)}+shop{TREAT}", d)] for k in r27.COPIES for d in deals}
    return primary(ctrl, world, deals)


README = """# data/round27_rr78_966000

Round 27 (RR78) Stage B, recorded by `scripts/round27_record.py` from the 12 counted chunks of
`notes/decisions/rust_port/round27/stageB/chunks.tsv`. Lab-notebook entry 66 (`round27-rr78-late-rerolls`).

**Cells.** The three fixed shop13c finals (`shop13c_s1+ov2`, `s2`, `s3`) under two scripted shop arms, greedy, obs v2,
on the 600 fresh deals 966000-966599, all played on the Mac wheel at build 2342c2b9f:

- `LH2RRAOa4`, the control: shop25's rule RR at Antes 4-6. Every game was played.
- `LH2RR78AOa4`, the treatment: the same rule with its scope widened to Antes 4-8 (RR78).

**Zero fill.** The treatment arm played only the pairs on the committed lists
(`notes/decisions/rust_port/round27/stageB/lists/`): the pairs whose control game reached an agent shop exit at Ante 7
or 8, plus a hash-chosen sample of other pairs as a check. That is {played} games ({played_by_copy} by copy). On every
other pair the game ends before RR78 can act, so the frozen plan (section 3) sets the difference to 0 and the checker
counts the control game as the treatment game. The 48 sampled checks were identical to their controls end to end.

The `LH2RR78AOa4` folders, `per_seed.csv`, `eval_summary.csv` and `eval_histogram.csv` hold this filled world: the
{played} played games plus {filled} control games copied in. `fill.csv` in each treatment folder gives the source of
each game (`played` or `control_fill`) and its chunk. A mean over a treatment folder is the treatment-world mean the
readout uses, not a mean over played games only.

**Result reproduced from `per_seed.csv`.** P = LH2RR78AOa4 - LH2RRAOa4, per deal the mean over the three copies, then
the mean over 600 deals: {P:+.4f} blinds, 95% CI [{lower:+.4f}, {upper:+.4f}] (sd {sd:.4f}, ddof 1), {nonzero} deals
with a non-zero difference. This equals `readoutB.json`.

**Files.** `shop_baseline/<agent>+shop<arm>/`: `runs.csv` (one row per game), `visits.csv`, `events.csv`,
`blinds.csv.gz`, `hands.csv`, `game_end.csv`, `ao_firings.csv`, `lh_decisions.csv`, `rr_log.csv`, `rr_track.csv`,
`identity.json` (gameplay identity, the thresholds and the engine of each chunk), and `fill.csv` for the treatment.

Not recorded here: Stage A (spent deals 964000-965249, sizing only) and the unused Linux identity games.
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--schedule", default=str(RD / "stageB" / "chunks.tsv"))
    ap.add_argument("--sizing", default=str(RD / "stageA" / "sizing.json"))
    ap.add_argument("--readout", default=str(RD / "stageB" / "readoutB.json"))
    ap.add_argument("--build-head", default=HEAD)
    ap.add_argument("--data-out", default=str(ROOT / "data" / "round27_rr78_966000"))
    a = ap.parse_args()
    R = json.loads(Path(a.readout).read_text())
    if (R.get("tool"), R.get("status"), R.get("verdict")) != ("round27_check stage-b", "PASS", "HELPS") \
            or not all(R.get("gates", {}).get(g) is True for g in r27.GATES):
        return refuse(f"readout {R.get('tool')} {R.get('status')} {R.get('verdict')} gates {R.get('gates')}")
    sz = json.loads(Path(a.sizing).read_text())
    if sz != R["sizing"] or sz.get("status") != r27.SIZED:
        return refuse("the sizing record is not the one the readout carries, or not SIZED")
    deals = list(range(FIRST, FIRST + int(sz["N"])))
    out = Path(a.data_out)
    if out.exists():
        return refuse(f"{out} exists; recording never overwrites")
    rows = sorted(r27.read_schedule(a.schedule), key=lambda r: int(r["start"]))
    tiles = [d for r in rows for d in range(int(r["start"]), int(r["start"]) + int(r["n"]))]
    if tiles != deals or any(r["treatment_out"] == "-" for r in rows):
        return refuse(f"counted chunks tile {len(tiles)} deals, not {FIRST}+{len(deals)} once each")
    paths = [results_path(r[c]) for r in rows for c in ("control_out", "treatment_out")]
    hashes = {str(p): sha(p) for p in paths}

    ctrl, treat, played, bad = gate_pass(rows, a.build_head)
    if bad:
        return refuse(f"{len(bad)} gate failures, first: {bad[:3]}")
    P = primary(ctrl, r27.filled(ctrl, treat), deals)
    if diff := same_p(P, R["measures"]["P"]):
        return refuse(f"P from the gated games differs from the readout: {diff[:4]}")
    print(f"gates PASS on {len(rows)} chunks; P {P['P']:+.6f} [{P['lower']:+.6f}, {P['upper']:+.6f}] = readout")
    by_copy = collections.Counter(k for k, _ in played)

    import rust_shop_panel as rsp
    fills = {}
    for k in r27.COPIES:
        th, mc, mt, fill = copy_cells(rows, k, played, hashes, deals)
        for cell in (mc, mt):
            rsp.record([cell], th, ENTRY, out=out, export_a=False)
            print(f"recorded {cell['agent']} {cell['arm']}: {len(cell['rows'])} games, "
                  f"{sum(int(x['blinds']) for x in cell['rows'])} blinds, {sum(int(x['won']) for x in cell['rows'])} wins")
        fills[k] = fill
        del mc, mt
    for k, fill in fills.items():
        with open(rsp.baseline_folder(out, r27.agent(k), TREAT) / "fill.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["seed", "source", "chunk"])
            w.writeheader()
            w.writerows(fill)
    for d in sorted((out / "shop_baseline").iterdir()):
        b = d / "blinds.csv"
        b.with_suffix(".csv.gz").write_bytes(gzip.compress(b.read_bytes(), mtime=0))
        b.unlink()
    if {str(p): sha(p) for p in paths} != hashes:
        print("ERROR a results file changed while recording")
        return 1

    got = from_per_seed(out / "per_seed.csv", deals)
    if diff := same_p(got, R["measures"]["P"]):
        print(f"ERROR P from per_seed.csv differs from the readout: {diff[:4]}")
        return 1
    n_played = sum(by_copy.values())
    n_fill = sum(1 for f in fills.values() for x in f if x["source"] == "control_fill")
    if n_played + n_fill != len(r27.COPIES) * len(deals):
        print(f"ERROR played {n_played} + filled {n_fill} != {len(r27.COPIES) * len(deals)}")
        return 1
    (out / "README.md").write_text(README.format(
        played=f"{n_played:,}", filled=f"{n_fill:,}", played_by_copy=" / ".join(str(by_copy[k]) for k in r27.COPIES),
        P=got["P"], lower=got["lower"], upper=got["upper"], sd=got["sd"], nonzero=got["nonzero_deals"]))
    print(f"treatment played {n_played} ({dict(sorted(by_copy.items()))}), zero-filled from the control {n_fill}")
    print(f"P from per_seed.csv: {got['P']:+.6f}, sd {got['sd']:.6f}, CI {got['lower']:+.6f} to {got['upper']:+.6f}, "
          f"{got['nonzero_deals']} non-zero deals; per copy "
          + ", ".join(f"{c['d']:+.4f} +/- {c['h']:.4f}" for c in got["copies"]) + " = readout")
    print(f"recorded 6 cells into {out}; {len(paths)} results files unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
