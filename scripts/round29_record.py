"""Round 29: record Stage B as one row per (copy, deal) pair in data/round29_lhf_980000/pairs.csv, and check that the
record reproduces the committed readout (notes/decisions/rust_port/round29/stageB/readoutB.json).

    round29_record.py build [--raw DIR] [--data-out DIR]
    round29_record.py check [--data-out DIR]

`build` reads the 40 raw Stage B outs named in progress.tsv, resolved by folder name under --raw (default
jobs/round29/out; archive/round29/out holds the same bytes), through round29_check's own readers. It refuses unless
readoutB.json is the HELPS readout bound in the HELPS receipt (sha256 d99bef1c), progress.tsv is the chunks table the
readout read (inputs.chunks_tsv_sha256), and every results file's sha256 equals the one the readout binds for its chunk
(readoutB.json `chunks`). The gates are therefore not rerun: the bytes are the gated bytes. The treatment world is the
checker's: the played treatment game where there is one, else the control game (zero fill, plan section 8). It never
overwrites pairs.csv, then runs `check`.

`check` reads only pairs.csv and the readout (no raw files), so it still runs after the raw outs leave jobs/. Through
round29_check's own measure functions it recomputes P (pooled and per copy, sd, interval, non-zero deals), the paired
win difference with its interval and the wins gained and lost per copy, Delta1, the exposure per copy, the first F
fight by boss in both arms and the pair counts, and requires each to equal the readout to 1e-12.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import round29_check as r29  # noqa: E402

SB = ROOT / "notes" / "decisions" / "rust_port" / "round29" / "stageB"
READOUT, PROGRESS = SB / "readoutB.json", SB / "progress.tsv"
READOUT_SHA = "d99bef1c4e95df8baaf93343b2233f1ddc2964935b025fd83351fcff89ba7e8f"
DATA = ROOT / "data" / "round29_lhf_980000"
RAW = Path("~/personal_projects/balatro_rl/jobs/round29/out").expanduser()
CTRL, TREAT, COPIES = r29.CTRL, r29.TREAT, r29.COPIES
TOL = 1e-12
SOURCES = ("played_eligible", "played_skip", "control_fill")
END = ("end_ante", "end_slot", "end_key")
FF = ("f_ante", "f_boss", "f_lost")
FIELDS = ("copy", "deal", "chunk", "source", "eligible", "exposed",
          "control_blinds", "control_won", *(f"control_{x}" for x in END), *(f"control_{x}" for x in FF),
          "world_blinds", "world_won", *(f"world_{x}" for x in END), *(f"world_{x}" for x in FF))


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def readout() -> dict:
    if sha(READOUT) != READOUT_SHA:
        raise SystemExit(f"REFUSED {READOUT}: sha256 {sha(READOUT)} is not the HELPS readout {READOUT_SHA}")
    R = json.loads(READOUT.read_text())
    if (R.get("tool"), R.get("status"), R.get("verdict")) != (r29.VERDICT_TOOL, r29.PASS, r29.HELPS):
        raise SystemExit(f"REFUSED readout {R.get('tool')} {R.get('status')} {R.get('verdict')}")
    return R


def end_of(game: dict) -> dict:
    """Where the game ended: its last blind row (ante, slot, key); a win ends on the Ante 8 Boss, beaten."""
    b = max(game.get("blinds", []), key=lambda x: int(x["blind_no"]))
    return {"end_ante": int(b["ante"]), "end_slot": b["slot"], "end_key": b["blind_key"]}


def ff_of(game: dict) -> dict:
    b = r29.first_f(game)
    if b is None:
        return {"f_ante": "", "f_boss": "", "f_lost": ""}
    return {"f_ante": int(b["ante"]), "f_boss": b["blind_key"], "f_lost": int(b.get("outcome") != "beaten")}


def load(raw: Path, R: dict) -> tuple[dict, dict, dict]:
    rows = list(csv.DictReader(open(PROGRESS), delimiter="\t"))
    if sha(PROGRESS) != R["inputs"]["chunks_tsv_sha256"]:
        raise SystemExit("REFUSED progress.tsv is not the chunks table the readout read")
    bound = {int(c["start"]): c for c in R["chunks"]}
    ctrl, treat, chunk_of = {}, {}, {}
    for r in rows:
        b = bound[int(r["start"])]
        for arm, col, key, into in ((CTRL, "control_out", "control_results_sha256", ctrl),
                                    (TREAT, "treatment_out", "treatment_results_sha256", treat)):
            if r[col] == "-":
                if b[key]:
                    raise SystemExit(f"REFUSED chunk {r['chunk']}: no {arm} out, but the readout binds one")
                continue
            o = r29.read_out(str(raw / Path(r[col]).name))
            if o["sha256"] != b[key]:
                raise SystemExit(f"REFUSED {o['path']}: results sha256 {o['sha256']} != readout {b[key]}")
            got, dup = r29.games_of(r29.out_jobs([o]), arm)
            if dup or set(got) & set(into):
                raise SystemExit(f"REFUSED {o['path']}: a game seen twice")
            into.update(got)
            chunk_of.update({key_: r["chunk"] for key_ in got})
            print(f"read {Path(r[col]).name}: {len(got)} games, sha256 {o['sha256'][:8]} = readout")
            del o
    return ctrl, treat, chunk_of


def pair_rows(ctrl: dict, treat: dict, chunk_of: dict, deals: range) -> list[dict]:
    out = []
    for k in COPIES:
        for d in deals:
            c = ctrl[(k, d)]
            t = treat.get((k, d))
            w = t if t is not None else c
            src = "control_fill" if t is None else "played_eligible" if r29.eligible(c) else "played_skip"
            out.append({"copy": k, "deal": d, "chunk": chunk_of[(k, d)], "source": src,
                        "eligible": int(r29.eligible(c)), "exposed": int(t is not None and r29.exposed(t)),
                        "control_blinds": int(c["row"]["blinds"]), "control_won": int(c["row"]["won"]),
                        **{f"control_{x}": v for x, v in end_of(c).items()},
                        **{f"control_{x}": v for x, v in ff_of(c).items()},
                        "world_blinds": int(w["row"]["blinds"]), "world_won": int(w["row"]["won"]),
                        **{f"world_{x}": v for x, v in end_of(w).items()},
                        **{f"world_{x}": v for x, v in ff_of(w).items()}})
    return out


def csv_text(rows: list[dict]) -> str:
    f = io.StringIO()
    w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return f.getvalue()


# ------------------------------------------------------------------------------------------------ check
def stub(row: dict, side: str) -> dict:
    """A game the checker's measure functions accept: its run row and, for an eligible game, its first F fight."""
    g = {"row": {"blinds": int(row[f"{side}_blinds"]), "won": int(row[f"{side}_won"])}, "blinds": []}
    if row[f"{side}_f_boss"]:
        g["blinds"] = [{"slot": "Boss", "ante": int(row[f"{side}_f_ante"]), "blind_key": row[f"{side}_f_boss"],
                        "blind_no": 0, "outcome": "lost" if int(row[f"{side}_f_lost"]) else "beaten"}]
    return g


def near(lab: str, got, want, bad: list[str]) -> None:
    if isinstance(want, dict):
        for k in want:
            near(f"{lab}.{k}", got.get(k) if isinstance(got, dict) else None, want[k], bad)
    elif isinstance(want, list):
        if not isinstance(got, list) or len(got) != len(want):
            bad.append(f"{lab}: {got!r} != {want!r}")
        else:
            for i, (g, w) in enumerate(zip(got, want)):
                near(f"{lab}[{i}]", g, w, bad)
    elif isinstance(want, float):
        if got is None or abs(float(got) - want) > TOL:
            bad.append(f"{lab}: {got!r} != {want!r}")
    elif got != want:
        bad.append(f"{lab}: {got!r} != {want!r}")


def check(data: Path) -> int:
    R = readout()
    rows = list(csv.DictReader(open(data / "pairs.csv")))
    n = int(R["N"])
    deals = list(range(r29.STAGE_B.start, r29.STAGE_B.start + n))
    bad = []
    if [(int(r["copy"]), int(r["deal"])) for r in rows] != [(k, d) for k in COPIES for d in deals]:
        bad.append("pairs.csv does not hold every (copy, deal) of the block once, in order")
    if any(r["source"] not in SOURCES for r in rows):
        bad.append("a source outside played_eligible / played_skip / control_fill")
    for r in rows:
        if r["source"] == "control_fill" and any(r[f"control_{x}"] != r[f"world_{x}"] for x in
                                                 ("blinds", "won", *END, *FF)):
            bad.append(f"copy {r['copy']} deal {r['deal']}: a filled pair differs from its control")
        if (r["source"] == "played_eligible") != (r["eligible"] == "1"):
            bad.append(f"copy {r['copy']} deal {r['deal']}: source and eligibility disagree")
        if int(r["world_won"]) and int(r["world_blinds"]) != r29.WIN_BLINDS:
            bad.append(f"copy {r['copy']} deal {r['deal']}: a win without 24 blinds")
    ref = {(int(r["copy"]), int(r["deal"])): stub(r, "control") for r in rows}
    world = {(int(r["copy"]), int(r["deal"])): stub(r, "world") for r in rows}
    M = R["measures"]
    near("P", r29.deal_diff(ref, world, COPIES, deals), M["P"], bad)
    near("wins", r29.win_diff(ref, world, COPIES, deals), M["wins"], bad)
    near("delta1", r29.delta1(ref, world, COPIES, deals), M["delta1"], bad)
    near("first_f_by_boss", {"reference": r29.first_f_by_boss(ref), "treatment": r29.first_f_by_boss(world)},
         M["first_f_by_boss"], bad)
    expo = {str(k): {"eligible": sum(1 for r in rows if int(r["copy"]) == k and r["eligible"] == "1"),
                     "exposed": sum(1 for r in rows if int(r["copy"]) == k and r["exposed"] == "1")} for k in COPIES}
    near("exposure", expo, M["exposure"], bad)
    played = [r for r in rows if r["source"] != "control_fill"]
    stats = {"exposed": sum(1 for r in played if r["exposed"] == "1"),
             "no_change": sum(1 for r in played if r["source"] == "played_eligible" and r["exposed"] == "0"),
             "skip_checked": sum(1 for r in played if r["source"] == "played_skip")}
    near("pair_stats", stats, R["pair_stats"], bad)
    if any(r["exposed"] == "1" and r["source"] != "played_eligible" for r in rows):
        bad.append("an exposed pair that is not a played eligible pair")
    for b in bad:
        print(f"MISMATCH {b}")
    P, W = M["P"], M["wins"]
    print(f"pairs.csv {len(rows)} rows, {len(played)} played treatment games ({stats}), sha256 "
          f"{sha(data / 'pairs.csv')}")
    print(f"P {P['P']:+.6f} [{P['lower']:+.6f}, {P['upper']:+.6f}], sd {P['sd']:.6f}, {P['nonzero_deals']} non-zero "
          f"deals; per copy " + " / ".join(f"{c['P']:+.3f}" for c in P["copies"]))
    print(f"wins {W['P']:+.6f} [{W['lower']:+.6f}, {W['upper']:+.6f}]; gained/lost per copy "
          + ", ".join(f"{v['gained']}/{v['lost']}" for v in W["per_copy"].values())
          + f"; Delta1 {M['delta1']['delta1']:+.6f}; exposure {M['exposure']}")
    print("check: PASS (equal to readoutB.json)" if not bad else f"check: FAIL ({len(bad)} mismatches)")
    return 0 if not bad else 1


README = """# data/round29_lhf_980000

Round 29 (LHF) Stage B, one row per (copy, deal) pair, recorded by `scripts/round29_record.py build` from the 40 raw
outs of `notes/decisions/rust_port/round29/stageB/progress.tsv`. Lab-notebook entry 68 (`round29-lhf-face-down-bosses`).

**Cells.** The three fixed shop13c finals (`shop13c_s1+ov2`, `s2`, `s3`), greedy, obs v2, on the {n:,} fresh deals
{first}-{last}, all played on the Mac at build e1bb69cf9:

- `LH2RR78AOa4`, the control (Round 27's reference). Every game was played: {nc:,}.
- `LHF2RR78AOa4`, the treatment: the same, except that the hand player LH v2 also decides at The Wheel, The House,
  The Mark and The Fish at Antes 4-7 (the F fights) from public information, instead of stepping aside.

**Zero fill.** The treatment played only the pairs on the committed lists: every eligible pair (the control game met
an F fight) and a hash-chosen skip check of other pairs. That is {played:,} games ({elig:,} eligible, {skip} skip
checks). Every other pair counts the control game as the treatment game (difference 0 by design, plan section 8).
The `world_*` columns hold this filled world; `source` says which game each row's world came from.

**Columns.** `chunk` (Stage B chunk 0-19); `source` (`played_eligible`, `played_skip`, `control_fill`); `eligible`
(the control met an F fight); `exposed` (the treatment changed at least one F decision, section 5); per side
(`control_*`, `world_*`): `blinds`, `won`, where the game ended (`end_ante`, `end_slot`, `end_key`: its last blind
row) and its first F fight (`f_ante`, `f_boss`, `f_lost`; empty when the game met none).

**Result reproduced.** `round29_record.py check` reads only pairs.csv and the readout and recomputes, with the checker's
own functions: P = LHF2RR78AOa4 - LH2RR78AOa4, per deal the mean over the three copies, then the mean over {n:,} deals:
{P:+.4f} blinds, 95% CI [{lower:+.4f}, {upper:+.4f}] (sd {sd:.4f}, {nonzero} non-zero deals; per copy {copies}).
Wins did not move: paired win difference {wP:+.4f} [{wlo:+.4f}, {whi:+.4f}] per game, {gained} wins gained and {lost}
lost. Also Delta1, exposure per copy, the first F fight by boss and the pair counts. All equal `readoutB.json`
(sha256 d99bef1c) to 1e-12.

**Binding.** `build` refuses unless each results file's sha256 equals the one `readoutB.json` binds for its chunk and
`progress.tsv` is the table the readout read (sha256 a8f804d3). The raw outs are kept in `archive/round29/out` on
both machines (`notes/decisions/rust_port/round29/retention.md`).

pairs.csv sha256 {pairs_sha}.

Not recorded here: Stage A (spent deals 966000-966599, sizing only), the smoke, the per-game streams (the raw outs
hold them), and the descriptive panel row (data/jackdaw_0.2.3/, rows `shop13c_s{{1,2,3}}+ov2+shopLHF2RR78AOa4`).
"""


def build(raw: Path, data: Path) -> int:
    R = readout()
    if (data / "pairs.csv").exists():
        print(f"REFUSED {data / 'pairs.csv'} exists; recording never overwrites")
        return 1
    n = int(R["N"])
    deals = range(r29.STAGE_B.start, r29.STAGE_B.start + n)
    ctrl, treat, chunk_of = load(raw, R)
    if set(ctrl) != {(k, d) for k in COPIES for d in deals} or not set(treat) <= set(ctrl):
        print("REFUSED the control games do not cover the block once each, or a treatment game lies outside it")
        return 1
    rows = pair_rows(ctrl, treat, chunk_of, deals)
    del ctrl, treat
    data.mkdir(parents=True, exist_ok=True)
    (data / "pairs.csv").write_text(csv_text(rows))
    M = R["measures"]
    P, W = M["P"], M["wins"]
    src = {s: sum(1 for r in rows if r["source"] == s) for s in SOURCES}
    (data / "README.md").write_text(README.format(
        n=n, first=deals.start, last=deals.stop - 1, nc=len(rows), played=src["played_eligible"] + src["played_skip"],
        elig=src["played_eligible"], skip=src["played_skip"], P=P["P"], lower=P["lower"], upper=P["upper"],
        sd=P["sd"], nonzero=P["nonzero_deals"], copies=" / ".join(f"{c['P']:+.3f}" for c in P["copies"]),
        wP=W["P"], wlo=W["lower"], whi=W["upper"], gained=sum(v["gained"] for v in W["per_copy"].values()),
        lost=sum(v["lost"] for v in W["per_copy"].values()), pairs_sha=sha(data / "pairs.csv")))
    print(f"wrote {data / 'pairs.csv'} ({len(rows)} rows, {src})")
    return check(data)


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--raw", default=str(RAW))
    b.add_argument("--data-out", default=str(DATA))
    c = sub.add_parser("check")
    c.add_argument("--data-out", default=str(DATA))
    a = ap.parse_args()
    if a.cmd == "build":
        return build(Path(a.raw).expanduser(), Path(a.data_out))
    return check(Path(a.data_out))


if __name__ == "__main__":
    sys.exit(main())
