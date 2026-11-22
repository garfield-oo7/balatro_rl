"""Round 30 Stage F, F1 validity checks 1-3 and the candidate-block share (facts_plan.md section 2, F1).

1. Engine and replica agree on every (deal, ante) of the three blocks (the list TSVs of round30_voucher_list.py).
2. The shop19 money-facts probe records (36 files, 900 games; copied from the Mac by explicit list, sha256 checked
   against the Mac listing and notes/decisions/disk/step5_manifest.tsv.gz): every recorded shop visit's voucher at
   visit entry (the visit's first probe row, phase shop, offers in `shop_vouchers`) equals the list for its
   (deal, ante). The entry row's ante and cash are cross-checked against `rows[].visits[]` (ante, dollars_in).
3. Round 29 Stage B records (archive/round29/out, each results file's sha256 the one readoutB.json binds): exactly the
   3,000 control keys of control_lists/ and the 1,282 treatment keys of lists/; each game with readable row, blind,
   shop-event and game-end streams; the blind sequence complete from Ante 1 Small to the terminal fight and reconciled
   to the outcome (round29_check's progression and blind-row checks, the row's blinds count, the game-end record);
   zero skipped blinds and zero RedeemVoucher events.

Share: candidate-block deals with Director's Cut at some Ante 1-8.

    python scripts/round30_f1_validity.py --lists DIR --candidate 983000-985999 --shop19 DIR
"""
from __future__ import annotations

import argparse
import collections
import csv
import gzip
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
OUT = ROOT / "notes" / "decisions" / "rust_port" / "round30" / "facts"
SB = ROOT / "notes" / "decisions" / "rust_port" / "round29" / "stageB"
ARCHIVE = Path("~/personal_projects/balatro_rl/archive/round29/out").expanduser()
STEP5 = ROOT / "notes" / "decisions" / "disk" / "step5_manifest.tsv.gz"
DC = "v_directors_cut"
ANTES = range(1, 9)
VALIDATION, SPENT = (932000, 932299), (980000, 980999)
AGENTS = {"shop13c_s1+ov2": 1, "shop13c_s2+ov2": 2, "shop13c_s3+ov2": 3}


def read_list(path: Path, lo: int, hi: int) -> tuple[dict[tuple[int, int], str], list[str]]:
    """(deal, ante) -> voucher from a list TSV, and its check-1 failures (a disagreement, a missing or extra cell)."""
    out, bad = {}, []
    with open(path) as f:
        for r in csv.DictReader(f, delimiter="\t"):
            d, a = int(r["deal"]), int(r["ante"])
            if (d, a) in out:
                bad.append(f"{path.name}: ({d}, {a}) twice")
            if r["engine"] != r["replica"] or r["agree"] != "1":
                bad.append(f"{path.name}: ({d}, {a}) engine {r['engine']} != replica {r['replica']}")
            out[(d, a)] = r["engine"]
    want = {(d, a) for d in range(lo, hi + 1) for a in ANTES}
    if set(out) != want:
        bad.append(f"{path.name}: cells {len(out)}, missing {len(want - set(out))}, extra {len(set(out) - want)}")
    return out, bad


def check2(shop19: Path, L: dict) -> dict:
    """F1.2 on the shop19 probe records."""
    bad = []
    listing = {}
    for line in (shop19 / "mac_sha256.txt").read_text().splitlines():
        h, p = line.split()
        listing[p] = h
    manifest = {}
    with gzip.open(STEP5, "rt") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r["path_under_~/jru"].startswith("shop19_work/money/full2/games/"):
                manifest[r["path_under_~/jru"].replace("shop19_work/money/full2/", "")] = r["sha256"]
    if listing != manifest or len(listing) != 36:
        bad.append(f"the Mac listing ({len(listing)} files) is not the step5 manifest's ({len(manifest)})")
    keys = collections.Counter()
    cells, visits_per_ante, cells_dc = collections.Counter(), collections.Counter(), collections.Counter()
    deal_cells = collections.defaultdict(set)
    checked_visits = end_rows = end_uv = 0
    for p, h in sorted(listing.items()):
        f = shop19 / p
        try:
            raw = f.read_bytes()
            if hashlib.sha256(raw).hexdigest() != h:
                bad.append(f"{p}: sha256 differs from the listing")
                continue
            d = json.loads(gzip.decompress(raw))
        except (OSError, ValueError) as e:
            bad.append(f"{p}: unreadable ({e!r})")
            continue
        k = AGENTS.get(d.get("agent"))
        if k is None or d.get("arm") != "AO":
            bad.append(f"{p}: agent {d.get('agent')} arm {d.get('arm')}")
            continue
        rows = {int(r["seed"]): r for r in d["rows"]}
        if set(rows) != {int(s) for s in d["probe"]} or len(rows) != len(d["rows"]):
            bad.append(f"{p}: rows and probe hold different games")
        for seed, steps in d["probe"].items():
            deal = int(seed)
            keys[(k, deal)] += 1
            row = rows.get(deal)
            if row is None:
                continue
            entry = {}
            for s in steps:
                if s.get("ph") == "end":          # the game's last probe row (no visit), with the owned vouchers
                    end_rows += 1
                    end_uv += bool(s.get("uv"))
                    continue
                # a visit's rows are its shop and pack rows with v > 0 (shop19_money_facts.py:340, the recorder's own
                # grouping); v = 0 marks a probe row outside the shop (a sale during a blind)
                if s["ph"] in ("shop", "pack_opening") and s.get("v", 0) > 0 and s["v"] not in entry:
                    entry[s["v"]] = s
            if sorted(entry) != list(range(1, len(row["visits"]) + 1)) or len(row["visits"]) != row["shop_visits"]:
                bad.append(f"{p} {deal}: probe visits {sorted(entry)[:3]}.. vs {row['shop_visits']} recorded visits")
                continue
            for v, s in sorted(entry.items()):
                rv = row["visits"][v - 1]
                vs = [o["k"] for o in s.get("off", []) if o.get("ar") == "shop_vouchers"]
                a = int(s["ante"])
                checked_visits += 1
                if s["ph"] != "shop" or a != int(rv["ante"]) or int(s["$"]) != int(rv["dollars_in"]):
                    bad.append(f"{p} {deal} visit {v}: entry row ({s['ph']}, Ante {a}, ${s['$']}) vs recorded "
                               f"(Ante {rv['ante']}, ${rv['dollars_in']})")
                want = L.get((deal, a))
                if vs != [want]:
                    bad.append(f"{p} {deal} visit {v} Ante {a}: voucher {vs}, list {want}")
                visits_per_ante[a] += 1
                cells[(k, deal, a)] += 1
                deal_cells[a].add(deal)
                cells_dc[a] += want == DC
    want_keys = {(k, d) for k in (1, 2, 3) for d in range(VALIDATION[0], VALIDATION[1] + 1)}
    if set(keys) != want_keys or any(n != 1 for n in keys.values()):
        bad.append(f"game keys {len(keys)} (want 900), missing {len(want_keys - set(keys))}, "
                   f"duplicated {sum(1 for n in keys.values() if n > 1)}")
    per_ante = {a: {"visits": visits_per_ante[a], "copy_deal_cells": sum(1 for c in cells if c[2] == a),
                    "deal_cells": len(deal_cells[a]),
                    "dc_copy_deal_cells": sum(1 for c in cells if c[2] == a and L.get((c[1], a)) == DC)}
                for a in ANTES}
    return {"pass": not bad, "games": sum(keys.values()), "visits_checked": checked_visits, "per_ante": per_ante,
            "end_rows": end_rows, "end_rows_with_owned_vouchers": end_uv,
            "failures": bad[:50], "n_failures": len(bad)}


def check3() -> dict:
    """F1.3 on the Round 29 Stage B records."""
    import round27_check as rc
    import round29_check as r29
    import round29_record as rr
    bad = []
    R = rr.readout()
    want = {}
    for arm, folder in ((r29.CTRL, "control_lists"), (r29.TREAT, "lists")):
        s = set()
        for p in sorted((SB / folder).glob("B[0-9][0-9].txt")):
            lists, _ = rc.parse_list(p)
            for k, ds in lists.items():
                for d in ds:
                    if (k, d) in s:
                        bad.append(f"{folder}/{p.name}: ({k}, {d}) listed twice")
                    s.add((k, d))
        want[arm] = s
    pairs = list(csv.DictReader(open(ROOT / "data" / "round29_lhf_980000" / "pairs.csv")))
    played = {(int(r["copy"]), int(r["deal"])) for r in pairs if r["source"] != "control_fill"}
    if played != want[r29.TREAT]:
        bad.append("pairs.csv played pairs differ from the treatment lists")
    if want[r29.CTRL] != {(k, d) for k in (1, 2, 3) for d in range(SPENT[0], SPENT[1] + 1)}:
        bad.append("control lists are not the 3,000 keys of 980000-980999")
    rows = list(csv.DictReader(open(SB / "progress.tsv"), delimiter="\t"))
    if rr.sha(SB / "progress.tsv") != R["inputs"]["chunks_tsv_sha256"]:
        bad.append("progress.tsv is not the chunks table the readout read")
    bound = {int(c["start"]): c for c in R["chunks"]}
    got = {r29.CTRL: collections.Counter(), r29.TREAT: collections.Counter()}
    games = {}
    for r in rows:
        b = bound[int(r["start"])]
        for arm, col, key in ((r29.CTRL, "control_out", "control_results_sha256"),
                              (r29.TREAT, "treatment_out", "treatment_results_sha256")):
            if r[col] == "-":
                if b[key]:
                    bad.append(f"chunk {r['chunk']}: no {arm} out but the readout binds one")
                continue
            try:
                o = r29.read_out(str(ARCHIVE / Path(r[col]).name))
            except Exception as e:  # noqa: BLE001 - any unreadable out fails F1.3
                bad.append(f"{r[col]}: unreadable ({e!r})")
                continue
            if o["sha256"] != b[key]:
                bad.append(f"{o['path']}: results sha256 {o['sha256'][:12]} is not the bound {b[key][:12]}")
            g, dup = r29.games_of(r29.out_jobs([o]), arm)
            bad += [f"{o['path']}: {x}" for x in dup]
            for kk, gm in g.items():
                got[arm][kk] += 1
                games[(arm, kk)] = gm
            del o
    stats = collections.Counter()
    for arm in (r29.CTRL, r29.TREAT):
        if set(got[arm]) != want[arm] or any(n != 1 for n in got[arm].values()):
            bad.append(f"{arm}: keys {len(got[arm])} (want {len(want[arm])}), missing {len(want[arm] - set(got[arm]))},"
                       f" extra {len(set(got[arm]) - want[arm])}, duplicated {sum(n > 1 for n in got[arm].values())}")
    for (arm, (k, d)), g in sorted(games.items()):
        lab = f"{arm} copy {k} deal {d}"
        stats[arm] += 1
        row = g.get("row") or {}
        bl = g.get("blinds")
        ev = g.get("events")
        ge = g.get("game_end") or []
        if not isinstance(bl, list) or not bl or not isinstance(ev, list) or len(ge) != 1 or not row:
            bad.append(f"{lab}: a missing stream (blinds {type(bl).__name__}, events {type(ev).__name__}, "
                       f"game_end {len(ge)})")
            continue
        if any(int(x.get("seed", d)) != d for x in bl + ev + ge):
            bad.append(f"{lab}: a stream row of another deal")
        bad += r29.progression_failures(lab, g)
        bad += r29.blind_row_failures(lab, g)
        won = int(row["won"])
        beaten = sum(1 for b in bl if b.get("outcome") == "beaten")
        last = max(bl, key=lambda b: int(b["blind_no"]))
        if beaten != int(row["blinds"]):
            bad.append(f"{lab}: {beaten} beaten blind rows, the row says {row['blinds']}")
        if won and (int(last["ante"]), last["slot"]) != (8, "Boss"):
            bad.append(f"{lab}: won, but the last blind is Ante {last['ante']} {last['slot']}")
        if (ge[0].get("outcome") == "won") != bool(won) or int(ge[0].get("ante", -1)) != int(last["ante"]) + won:
            bad.append(f"{lab}: game_end ({ge[0].get('outcome')}, Ante {ge[0].get('ante')}) vs row won {won}, last "
                       f"blind Ante {last['ante']} (a win ends at Ante 9: the Boss win raises the ante)")
        skips = [b for b in bl if b.get("outcome") not in ("beaten", "lost")]
        if skips:
            bad.append(f"{lab}: blind outcomes {[b.get('outcome') for b in skips]}")
            stats["skipped"] += len(skips)
        redeem = [e for e in ev + (g.get("hand_events") or []) if e.get("action") == "RedeemVoucher"]
        stats["redeem"] += len(redeem)
        if redeem:
            bad.append(f"{lab}: {len(redeem)} RedeemVoucher events")
        visits = row.get("visits") or []
        nr = sum(1 for e in ev if e.get("action") == "NextRound")
        stats["visits"] += len(visits)
        if len(visits) != int(row["shop_visits"]) or nr != len(visits):
            bad.append(f"{lab}: shop visits {len(visits)} rows / {row['shop_visits']} recorded / {nr} NextRound events")
        stats["blinds"] += len(bl)
    return {"pass": not bad, "games": dict(stats), "want": {a: len(v) for a, v in want.items()},
            "failures": bad[:50], "n_failures": len(bad)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lists", required=True)
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--shop19", required=True)
    a = ap.parse_args()
    clo, chi = (int(x) for x in a.candidate.split("-"))
    L, c1 = {}, []
    blocks = {"validation": VALIDATION, "spent": SPENT, "candidate": (clo, chi)}
    for name, (lo, hi) in blocks.items():
        part, bad = read_list(Path(a.lists) / f"voucher_list_{lo}_{hi}.tsv", lo, hi)
        L.update(part)
        c1 += bad
    res = {"check1": {"pass": not c1, "cells": len(L), "failures": c1[:50], "n_failures": len(c1)}}
    res["check2"] = check2(Path(a.shop19), L)
    res["check3"] = check3()
    cand = range(clo, chi + 1)
    dc_deals = [d for d in cand if any(L[(d, k)] == DC for k in ANTES)]
    per_ante = {k: sum(L[(d, k)] == DC for d in cand) for k in ANTES}
    first = collections.Counter(min(k for k in ANTES if L[(d, k)] == DC) for d in dc_deals)
    share = len(dc_deals) / len(cand)
    res["share"] = {"block": a.candidate, "deals": len(cand), "dc_deals": len(dc_deals), "share": share,
                    "threshold": 0.25, "pass": share >= 0.25, "dc_cells_by_ante": per_ante,
                    "first_dc_ante": dict(sorted(first.items())),
                    "dc_cell_rate": sum(per_ante.values()) / (8 * len(cand)),
                    "reference_1_minus_15_16_pow_8": 1 - (15 / 16) ** 8}
    for name, (lo, hi) in blocks.items():
        ds = range(lo, hi + 1)
        res.setdefault("dc_by_block", {})[name] = {
            "deals": len(ds), "dc_deals": sum(any(L[(d, k)] == DC for k in ANTES) for d in ds),
            "dc_cells_by_ante": {k: sum(L[(d, k)] == DC for d in ds) for k in ANTES}}
    res["f1_valid"] = all(res[c]["pass"] for c in ("check1", "check2", "check3"))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "f1.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
