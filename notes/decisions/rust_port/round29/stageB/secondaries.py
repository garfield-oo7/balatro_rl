"""Round 29 Stage B: the three declared secondaries the readout left out (round29_plan.md section 8, "Secondaries
(declared now, descriptive)"): seconds per game, the boss-list agreement count (section 6) and the Obelisk line (the
standing rule, handoff.md "Standing item"; code scripts/shop16_check.py obelisk_stats). Descriptive only: no number
here changes the verdict, and readoutB.json (sha256 d99bef1c, bound in the HELPS receipt) is read, never written.

Reads the raw Stage B outs named in progress.tsv (results.json.gz and ckpt/*.jsonl.gz) with the checker's own readers
(round27_check.read_out, round29_check.games_of, round29_check.ckpt_timings), plays no game, edits nothing in scripts/.
The boss list is boss_list.boss_list (jackdaw's CashOut on edited snapshots plus the replica; no hand is played).

    nice -n 19 taskset -c 0-1 ~/.cache/jdvenvs/py-rust023/bin/python \\
        notes/decisions/rust_port/round29/stageB/secondaries.py [--out secondaries.json]
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(ROOT / "scripts"))

import boss_list as bl  # noqa: E402
import round29_check as r29  # noqa: E402
import shop16_check as s16  # noqa: E402

CTRL, TREAT, COPIES = r29.CTRL, r29.TREAT, r29.COPIES
DEALS = range(980000, 981000)
READOUT_SHA = "d99bef1c4e95df8baaf93343b2233f1ddc2964935b025fd83351fcff89ba7e8f"
PAUSED = {"11", "16"}       # chunks whose control job was stopped and resumed (campaign log 2026-11-22 04:19Z, 12:43Z)

# The Sol council note's figures (advisor/round29_verdict_sol_r1.md, "Seconds per game" and "Obelisk"), checked below.
SOL = {
    "seconds": {"control_mean_3000": 97.04, "treatment_mean_1282": 118.64, "control_mean_same_1282": 104.66,
                "paired_diff": 13.98},
    "boss_pairs": 6314,
    "obelisk": {
        "games_by_copy": {CTRL: [7, 5, 11], TREAT: [7, 5, 11], "treatment_played_only": [3, 1, 5]},
        "top_hand_holding": {CTRL: [108, 472], TREAT: [113, 471]},
        "top_hand_without": {CTRL: [40952, 103900], TREAT: [40024, 101963]},
        "lead6": {CTRL: 6, TREAT: 7}, "lead6_antes_6plus": {CTRL: 0, TREAT: 0}, "lead10": {CTRL: 0, TREAT: 0},
        "xmult": {CTRL: [1.65, 462], TREAT: [1.58, 456]},
    },
}


# ------------------------------------------------------------------------------------------------ loading
def chunk_rows() -> list[dict]:
    rows = list(csv.DictReader(open(HERE / "progress.tsv"), delimiter="\t"))
    assert [int(r["start"]) for r in rows] == list(range(980000, 981000, 50)), "progress.tsv does not tile 980000+1000"
    assert all(r["status"] == "done" for r in rows)
    return rows


def load(rows: list[dict]) -> dict:
    """Per arm {(copy, deal): game}, the chunk of each game, and the checkpoint files of each out."""
    games = {CTRL: {}, TREAT: {}}
    chunk_of, ckpt, results_sha = {}, {CTRL: [], TREAT: []}, {}
    for r in rows:
        for arm, col in ((CTRL, "control_out"), (TREAT, "treatment_out")):
            if r[col] == "-":
                continue
            o = r29.read_out(r[col])
            results_sha[Path(r[col]).name] = o["sha256"]
            got, dup = r29.games_of(r29.out_jobs([o]), arm)
            assert not dup, dup
            assert not set(got) & set(games[arm]), f"{r[col]}: a game seen in another chunk"
            games[arm].update(got)
            chunk_of.update({(arm, k, d): r["chunk"] for k, d in got})
            ckpt[arm] += list(o["ckpt"])
    assert len(games[CTRL]) == 3000 and set(games[CTRL]) == {(k, d) for k in COPIES for d in DEALS}
    assert len(games[TREAT]) == 1282, len(games[TREAT])
    return {"games": games, "chunk_of": chunk_of, "ckpt": ckpt, "results_sha256": results_sha}


def blinds_of(g: dict) -> int:
    return sum(b.get("outcome") == "beaten" for b in g.get("blinds", []))


def check_world(ctrl: dict, world: dict) -> float:
    """The zero-filled treatment world reproduces the readout's P (the verdict's own world)."""
    per = [np.mean([blinds_of(world[(k, d)]) - blinds_of(ctrl[(k, d)]) for k in COPIES]) for d in DEALS]
    p = float(np.mean(per))
    readout = json.loads((HERE / "readoutB.json").read_text())["measures"]["P"]["P"]
    assert abs(p - readout) < 1e-12, (p, readout)
    return p


# ------------------------------------------------------------------------------------------------ 1. seconds per game
def stats(xs: list[float]) -> dict:
    a = np.asarray(xs, dtype=float)
    if not len(a):
        return {"n": 0}
    return {"n": int(len(a)), "mean": float(a.mean()), "median": float(np.median(a)),
            "p90": float(np.percentile(a, 90)), "min": float(a.min()), "max": float(a.max())}


def seconds(L: dict) -> dict:
    """Per-game worker seconds from the checkpoint lines (round29_check.ckpt_timings: one line per game, positive
    finite seconds, the line's row and identity equal to the checked merged game's, no line outside the set)."""
    secs = {}
    for arm in (CTRL, TREAT):
        keyed = {(k, arm, d): g for (k, d), g in L["games"][arm].items()}
        got, bad = r29.ckpt_timings(L["ckpt"][arm], set(keyed), keyed, True)
        assert not bad, bad[:5]
        secs[arm] = {(k, d): s for (k, _, d), s in got.items()}
    paused = {arm: {kd for kd in secs[arm] if L["chunk_of"][(arm, *kd)] in PAUSED} for arm in secs}

    def block(exclude_paused: bool) -> dict:
        out = {}
        for arm in (CTRL, TREAT):
            # The pauses stopped control jobs only; with exclusion, both arms drop chunks 11 and 16 so the arms match.
            keep = {kd: s for kd, s in secs[arm].items() if not (exclude_paused and L["chunk_of"][(arm, *kd)] in PAUSED)}
            out[arm] = {"all_copies": stats(list(keep.values())),
                        "by_copy": {str(k): stats([s for (c, _), s in keep.items() if c == k]) for k in COPIES}}
        pairs = sorted(kd for kd in secs[TREAT] if not (exclude_paused and L["chunk_of"][(TREAT, *kd)] in PAUSED))
        diff = [secs[TREAT][kd] - secs[CTRL][kd] for kd in pairs]
        out["paired_on_played_treatment"] = {
            "pairs": len(pairs), "control": stats([secs[CTRL][kd] for kd in pairs]),
            "treatment": stats([secs[TREAT][kd] for kd in pairs]), "treatment_minus_control": stats(diff),
            "by_copy": {str(k): stats([secs[TREAT][kd] - secs[CTRL][kd] for kd in pairs if kd[0] == k]) for k in COPIES}}
        return out

    full, clean = block(False), block(True)
    sol = SOL["seconds"]
    check = {"control_mean_3000": round(full[CTRL]["all_copies"]["mean"], 2) == sol["control_mean_3000"],
             "treatment_mean_1282": round(full[TREAT]["all_copies"]["mean"], 2) == sol["treatment_mean_1282"],
             "control_mean_same_1282": round(full["paired_on_played_treatment"]["control"]["mean"], 2)
             == sol["control_mean_same_1282"],
             "paired_diff": round(full["paired_on_played_treatment"]["treatment_minus_control"]["mean"], 2)
             == sol["paired_diff"]}
    return {"source": "checkpoint line `seconds` per game (perf_counter around one game in one worker, Mac, W=12 per "
                      "stageB_mac.sh line 33); not job elapsed time",
            "p90": "numpy.percentile(x, 90), linear interpolation",
            "paused_chunks": sorted(f"B{c:0>2}" for c in PAUSED),
            "paused_games": {arm: len(v) for arm, v in paused.items()},
            "paused_chunks_only": {arm: stats([secs[arm][kd] for kd in paused[arm]]) for arm in secs},
            "headline": "excluding_paused_chunks",
            "excluding_paused_chunks": clean, "all_chunks": full,
            "sol_check": {"sol": sol, "match": check}}


# ------------------------------------------------------------------------------------------------ 2. boss list
def recorded(games: dict, tmp: Path, tag: str) -> dict:
    """The adapter: each game's raw `blinds` rows written as <tmp>/<tag>_<copy>/blinds.csv with the four fields
    boss_list.recorded_bosses reads (seed, ante, slot, blind_key), then the tool's own reader on them."""
    paths = []
    for k in COPIES:
        p = tmp / f"{tag}_{k}" / "blinds.csv"
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=("seed", "ante", "slot", "blind_key"))
            w.writeheader()
            for (c, d), g in sorted(games.items()):
                if c == k:
                    for b in g.get("blinds", []):
                        assert int(b["seed"]) == d
                        w.writerow({x: b[x] for x in ("seed", "ante", "slot", "blind_key")})
        paths.append(p)
    return bl.recorded_bosses(paths)


def boss_agreement(ctrl: dict, treat: dict) -> dict:
    lists = {d: bl.boss_list(d) for d in DEALS}             # engine == replica asserted per deal
    out = {"deals": [DEALS.start, DEALS.stop - 1], "lists_engine_equals_replica": True,
           "lists_sha256": hashlib.sha256(json.dumps(lists, sort_keys=True).encode()).hexdigest()}
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        rc_ = recorded(ctrl, tmp, "control")
        rt = recorded(treat, tmp, "treatment")
        both = {kk: rc_.get(kk, set()) | rt.get(kk, set()) for kk in set(rc_) | set(rt)}
        out["control"] = bl.agreement(lists, rc_)
        out["treatment_played"] = bl.agreement(lists, rt)
        out["both_arms_pooled"] = bl.agreement(lists, both)
    # The same comparison per game (copy, deal, ante) Boss row, control games only, for the record.
    per = collections.Counter()
    for (k, d), g in ctrl.items():
        for b in g.get("blinds", []):
            if b.get("slot") == "Boss":
                per["rows"] += 1
                per["agree"] += b["blind_key"] == lists[d][int(b["ante"]) - 1]
    out["control_per_game_boss_rows"] = dict(per)
    out["sol_pairs_6314_equals"] = [x for x in ("control", "treatment_played", "both_arms_pooled")
                                    if out[x]["pairs"] == SOL["boss_pairs"]]
    return out


# ------------------------------------------------------------------------------------------------ 3. Obelisk line
def obelisk(world: dict, arm: str) -> dict:
    """shop16_check.obelisk_stats once per copy (its hand counter is keyed by seed alone), hands in stream order;
    counts from its (ante, held, reset, lead) tuples; 'same antes without' uses the ante set pooled over copies, as
    shop16_check.obelisk_lines does."""
    per = {}
    for k in COPIES:
        gs = [g for (c, d), g in sorted(world.items()) if c == k]
        per[k] = s16.obelisk_stats([b for g in gs for b in g.get("blinds", [])],
                                   [h for g in gs for h in g.get("hands", [])])
    allh = [h for k in COPIES for h in per[k]["hands"]]
    held = [h for h in allh if h[1]]
    antes = {a for a, *_ in held if 1 <= a <= 8}
    hn = [h for h in held if 1 <= h[0] <= 8]
    without = [h for h in allh if not h[1] and h[0] in antes]
    xm = [x for k in COPIES for x in per[k]["xmult"]]

    def band(hs):
        return {"hands": len(hs), "top_hand": sum(h[2] for h in hs), "lead6": sum(h[3] >= 6 for h in hs),
                "lead10": sum(h[3] >= 10 for h in hs)}

    by_copy = {str(k): {"games_holding": per[k]["games"],
                        "antes_1_5": band([h for h in per[k]["hands"] if h[1] and h[0] <= 5]),
                        "antes_6_plus": band([h for h in per[k]["hands"] if h[1] and h[0] >= 6])} for k in COPIES}
    pooled, lines = s16.obelisk_lines(arm, {k: per[k] for k in COPIES}, label=lambda k: f"{arm} copy {k}")
    return {"games_holding_by_copy": [per[k]["games"] for k in COPIES],
            "top_hand_holding": [sum(h[2] for h in hn), len(hn)],
            "top_hand_without_same_antes": [sum(h[2] for h in without), len(without)],
            "same_antes": sorted(antes),
            "lead6": {"antes_1_5": sum(h[3] >= 6 for h in held if h[0] <= 5),
                      "antes_6_plus": sum(h[3] >= 6 for h in held if h[0] >= 6)},
            "lead10": {"antes_1_5": sum(h[3] >= 10 for h in held if h[0] <= 5),
                       "antes_6_plus": sum(h[3] >= 10 for h in held if h[0] >= 6)},
            "xmult": {"n_readings": len(xm), "mean": float(np.mean(xm)) if xm else None,
                      "share_ge_2": (sum(x >= 2 for x in xm) / len(xm)) if xm else None},
            "by_copy": by_copy,
            "shop16_lines": pooled + lines}


def obelisk_check(ob: dict) -> dict:
    s, m = SOL["obelisk"], {}
    for arm in (CTRL, TREAT):
        o = ob[arm]
        m[arm] = {"games_by_copy": o["games_holding_by_copy"] == s["games_by_copy"][arm],
                  "top_hand_holding": o["top_hand_holding"] == s["top_hand_holding"][arm],
                  "top_hand_without": o["top_hand_without_same_antes"] == s["top_hand_without"][arm],
                  "lead6": o["lead6"]["antes_1_5"] + o["lead6"]["antes_6_plus"] == s["lead6"][arm],
                  "lead6_antes_6plus": o["lead6"]["antes_6_plus"] == s["lead6_antes_6plus"][arm],
                  "lead10": o["lead10"]["antes_1_5"] + o["lead10"]["antes_6_plus"] == s["lead10"][arm],
                  "xmult": [round(o["xmult"]["mean"], 2), o["xmult"]["n_readings"]] == s["xmult"][arm]}
    m["treatment_played_only"] = ob["treatment_played_only"]["games_holding_by_copy"] == \
        s["games_by_copy"]["treatment_played_only"]
    return {"sol": s, "match": m}


# ------------------------------------------------------------------------------------------------ main
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", default=str(HERE / "secondaries.json"))
    a = ap.parse_args()
    assert hashlib.sha256((HERE / "readoutB.json").read_bytes()).hexdigest() == READOUT_SHA
    rows = chunk_rows()
    L = load(rows)
    ctrl, treat = L["games"][CTRL], L["games"][TREAT]
    world = {kd: treat.get(kd, g) for kd, g in ctrl.items()}      # the zero-filled treatment world (section 8)
    p = check_world(ctrl, world)
    ob = {CTRL: obelisk(ctrl, CTRL), TREAT: obelisk(world, TREAT + " (zero-filled)"),
          "treatment_played_only": obelisk(treat, TREAT + " (played only)")}
    doc = {"tool": "round29/stageB/secondaries.py", "descriptive": True,
           "plan": "notes/decisions/rust_port/round29_plan.md section 8 Secondaries; section 6 boss list",
           "inputs": {"progress_tsv_sha256": hashlib.sha256((HERE / "progress.tsv").read_bytes()).hexdigest(),
                      "readoutB_sha256": READOUT_SHA, "results_sha256": L["results_sha256"]},
           "games": {"control": len(ctrl), "treatment_played": len(treat),
                     "treatment_world_P_reproduced": p},
           "seconds_per_game": seconds(L),
           "boss_list": boss_agreement(ctrl, treat),
           "obelisk": {"world": "control: all 3,000 control games; treatment: the zero-filled world (the played "
                                "treatment game where played, else the control game); treatment_played_only: the "
                                "1,282 played treatment games",
                       "top_hand": "shop16_check's `reset` flag: the hand type played was already tied for or the "
                                   "most-played type of the game before this hand",
                       "xmult_n": "Obelisk x_mult readings on the entry and end boards of each blind row, not games",
                       CTRL: ob[CTRL], TREAT: ob[TREAT], "treatment_played_only": ob["treatment_played_only"]}}
    doc["obelisk"]["sol_check"] = obelisk_check(ob)
    Path(a.out).write_text(json.dumps(doc, indent=1, sort_keys=False) + "\n")
    print(json.dumps({"seconds_headline": {arm: doc["seconds_per_game"]["excluding_paused_chunks"][arm]["all_copies"]
                                           for arm in (CTRL, TREAT)},
                      "seconds_sol_match": doc["seconds_per_game"]["sol_check"]["match"],
                      "boss": {x: doc["boss_list"][x] for x in ("control", "treatment_played", "both_arms_pooled",
                                                                 "control_per_game_boss_rows", "sol_pairs_6314_equals")},
                      "obelisk_match": doc["obelisk"]["sol_check"]["match"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
