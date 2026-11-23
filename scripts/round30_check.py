"""Round 30 (notes/decisions/rust_port/round30_plan.md v4, frozen, sha256 8484b832, as amended by A1, sha256 33b514f4):
rule DC (dc_rule.py), arm LHF2RR78DCAOa4 against its control LHF2RR78AOa4 on the fixed shop13c finals (+ov2). The
reference world and lists, the smoke, Stage A's evidence gates, measures, stop rules and sizing record, Stage B's
schedule, lists, chunk checks and readout, the panel's validity gate, and the gate receipts rust_shop_panel's Round 30
route needs. Plays nothing, never calls git, not on the play path. Built on round29_check.

    round30_check.py lists       --out-dir DIR [--archive DIR]          (pairs.tsv, smoke and Stage A lists)
    round30_check.py smoke       --list FILE [..] --treatment OUT [..] --build-head SHA --out SMOKE.json
                                 [--linux OUT [..]] [--archive DIR]
    round30_check.py stage-a     --treatment OUT [..] --skip OUT [..] --rerun OUT [..] --build-head SHA
                                 --out READOUT.json --sizing-out SIZING.json [--archive DIR]
    round30_check.py schedule    --sizing FILE --sizing-sha256 SHA --machines mac,linux,... --out chunks.tsv
                                 [--amendment FILE --amendment-sha256 SHA --list2 F1.tsv]
    round30_check.py lists-b     --control OUT --chunk I --schedule chunks.tsv --schedule-sha256 SHA --sizing FILE
                                 --sizing-sha256 SHA [--approval-sha256 SHA] [--amendment-sha256 SHA]
                                 [--reassignment FILE --reassignment-sha256 SHA] --build-head SHA --out LIST.txt
    round30_check.py chunk       --control OUT --treatment OUT|- --list FILE --receipt FILE --receipt-sha256 SHA
                                 --chunk I (+ the lists-b inputs)
    round30_check.py stage-b     --chunks CHUNKS.tsv --schedule chunks.tsv --schedule-sha256 SHA --sizing FILE
                                 --sizing-sha256 SHA --build-head SHA --out READOUT.json [--approval ..] [--amendment ..]
    round30_check.py panel       --panel OUT --verdict FILE --verdict-sha256 SHA --build-head SHA --out PANEL.json

**Reference world (7.1-7.2).** The Round 29 LHF world on 980000-980999 (`round29_record.load` on the archive, each
results file's sha256 the one Round 29's pinned readoutB.json binds): the played LHF2RR78AOa4 game where Round 29 played
one, else the LH2RR78AOa4 control (Round 29's validated zero fill). The F1 list gives each (deal, ante)'s voucher.

**Purchase-qualified pair (5.1).** `dc_rule.qualifies` at each visit entry in order: Stage A from the archive (the slot
from the F1 list, the cash the archived `dollars_in`, the index legal, not owned; valid because the archived game
skipped no blind and redeemed no voucher, asserted per game), Stage B from the control's live `dc_entries`. **Offered
deal**: the F1 list shows Director's Cut at some ante. **F4 reroll-qualified**: a purchase-qualified pair whose Ante 8
Boss row is Violet Vessel, Amber Acorn or Crimson Heart with `entry_dollars` >= 20 (F4's definition).

**Lists (hash rules; h(tag, copy, deal) = hex sha256 of '<tag>:<copy>:<deal>', copy 1-3, ranked ascending: Round
29's convention, `round27_check.h`).** Smoke (7.1): per copy the first 3 F4 reroll-qualified pairs, the first 3
purchase-qualified non-reroll pairs and the first 2 offered non-qualified pairs by r30smoke; the extension: the next 2
reroll-qualified pairs per copy. Stage A (7.2): the treatment list is every purchase-qualified pair (pairs.tsv); the
control rerun per copy by r30rerunA the first 4 purchase-qualified, then the first 4 played-LHF and the first 4 fill
references not already selected; the skip check per copy the first 10 non-qualified pairs with archived blinds >= 15 by
r30skipA.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import dc_rule as dcr  # noqa: E402
import round27_check as rc  # noqa: E402
import round29_check as r29  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
import rust_shop_panel as rsp  # noqa: E402

CTRL, TREAT, R29_CTRL = "LHF2RR78AOa4", "LHF2RR78DCAOa4", "LH2RR78AOa4"
COPIES = (1, 2, 3)
SPENT = range(980_000, 981_000)
BLOCK_B = range(983_000, 986_000)
BLOCK_2 = range(953_000, 956_000)
PANEL = range(100_000, 100_300)
ARCHIVE = Path("~/personal_projects/balatro_rl/archive/round29/out").expanduser()
R30 = ROOT / "notes" / "decisions" / "rust_port" / "round30"
F1_SPENT = R30 / "facts" / "voucher_list_980000_980999.tsv"
F1_B = R30 / "facts" / "voucher_list_983000_985999.tsv"
F1_SHA = {F1_SPENT.name: "8530e06160dfd1f123183dbc8627e1f948c529bc8a0fdf8d3b4c76394a7feb68",
          F1_B.name: "b4e751e95d2fa3b07d1c7d523902364099c5a6144a6534fc2871588d9d2019ec"}
PAIRS_CSV = ROOT / "data" / "round29_lhf_980000" / "pairs.csv"
PAIRS_CSV_SHA = "3dd18b896bdea2e4253a5b5f4c574381485676934ff31686971e89f23af732a2"
PAIRS_TSV = R30 / "stageA" / "pairs.tsv"
LIST_DIR = R30 / "lists"
DC, LISTED = dcr.DC, dcr.LISTED
REROLL_AT = 20                                          # F4's reroll definition (entry_dollars at the Ante 8 Boss)
SMOKE_RR, SMOKE_BUY, SMOKE_OFF, SMOKE_EXT = 3, 3, 2, 2
RERUN_EACH, SKIP_A_EACH, SKIP_MIN_BLINDS = 4, 10, 15
WIN_BLINDS = 24
Refused = r29.Refused
h, agent, copy_of, list_text, parse_list, keyset = rc.h, rc.agent, rc.copy_of, rc.list_text, rc.parse_list, rc.keyset
canonical, _i = r29.canonical, r29._i  # noqa: SLF001


# ------------------------------------------------------------------------------------------------ inputs
def sha256_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def f1_list(path: Path = F1_SPENT) -> dict[tuple[int, int], str]:
    """{(deal, ante): voucher} of a pinned F1 list (engine and replica agree on every row)."""
    if sha256_file(path) != F1_SHA[path.name]:
        raise Refused(f"{path}: sha256 is not the pinned F1 list")
    out = {}
    for r in csv.DictReader(open(path), delimiter="\t"):
        if r["engine"] != r["replica"] or r["agree"] != "1":
            raise Refused(f"{path}: engine and replica disagree at deal {r['deal']} Ante {r['ante']}")
        out[(int(r["deal"]), int(r["ante"]))] = r["engine"]
    return out


def offered(deal: int, L: dict) -> bool:
    return any(L.get((deal, a)) == DC for a in range(1, 9))


def world(archive: Path = ARCHIVE) -> tuple[dict, dict]:
    """(games, provenance) of the Round 29 LHF world on 980000-980999: {(copy, deal): game}, {(copy, deal):
    'played' | 'fill'}; every pair once, matched to data/round29_lhf_980000/pairs.csv."""
    import round29_record as rr
    if sha256_file(PAIRS_CSV) != PAIRS_CSV_SHA:
        raise Refused(f"{PAIRS_CSV}: sha256 is not the pinned pairs.csv")
    ctrl, treat, _ = rr.load(archive, rr.readout())
    W = {k: treat.get(k, c) for k, c in ctrl.items()}
    pairs = {(int(r["copy"]), int(r["deal"])): r for r in csv.DictReader(open(PAIRS_CSV))}
    if set(W) != set(pairs) or set(W) != {(k, d) for k in COPIES for d in SPENT}:
        raise Refused("the LHF world is not the 3,000 pairs of pairs.csv")
    prov = {}
    for key, g in W.items():
        p = pairs[key]
        if (int(g["row"]["blinds"]), int(g["row"]["won"])) != (int(p["world_blinds"]), int(p["world_won"])) or \
                (p["source"] == "control_fill") != (key not in treat):
            raise Refused(f"{key}: the world game does not match pairs.csv")
        prov[key] = "fill" if key not in treat else "played"
    return W, prov


# ------------------------------------------------------------------------------------------------ eligibility (5.1)
def archive_validity(game: dict) -> list[str]:
    """F1 validity 3 per archived game: no skipped blind (the complete Small / Big / Boss progression) and no voucher
    redemption, so the F1 list is the live slot at every visit."""
    bad = [x for x in r29.progression_failures("", game) if "progression" in x]
    if any(e.get("action") == "RedeemVoucher" for e in game.get("events", [])):
        bad.append("a voucher redemption")
    return bad


def purchase_archive(game: dict, L: dict) -> tuple[int, int] | None:
    """The first qualifying visit entry (ante, visit number) of an archived game (5.1, Stage A), or None."""
    d = int(game["row"]["seed"])
    visits = game["row"].get("visits")
    if not isinstance(visits, list) or len(visits) != int(game["row"]["shop_visits"]):
        raise Refused(f"deal {d}: no complete visit record")
    for i, v in enumerate(visits, 1):
        p = dcr.qualifies([(L[(d, int(v["ante"]))], True)], int(v["dollars_in"]), False)
        if p.gate_failure:
            raise Refused(f"deal {d} visit {i}: an eligibility-gate failure in an archived game")
        if p.qualifies:
            return int(v["ante"]), i
    return None


def purchase_live(game: dict) -> tuple[int, int, int] | None:
    """The first qualifying visit entry (ante, visit, pre-action step) from a game's live `dc_entries` (5.1, Stage B),
    with ownership read from the game's own redemptions before that entry."""
    owned = False
    for e in game.get("dc_entries", []):
        p = dcr.qualifies([(x[0], bool(x[3])) for x in e["vouchers"]], int(e["dollars_in"]), owned)
        if p.qualifies:
            return int(e["ante"]), int(e["visit"]), int(e["step"])
        if p.gate_failure:
            return None
    return None


def ante8_boss(game: dict) -> dict | None:
    xs = [b for b in game.get("blinds", []) if _i(b.get("ante")) == 8 and b.get("slot") == "Boss"]
    if len(xs) > 1:
        raise Refused(f"two Ante 8 Boss rows in deal {game['row']['seed']}")
    return xs[0] if xs else None


def f4_reroll(game: dict, buy) -> bool:
    b8 = ante8_boss(game)
    return buy is not None and b8 is not None and b8["blind_key"] in LISTED and int(b8["entry_dollars"]) >= REROLL_AT


def eligibility(W: dict, L: dict) -> tuple[dict, list[str]]:
    """{(copy, deal): {"buy": (ante, visit) | None, "offered", "reroll", "blinds"}} over the world, and the validity
    failures (each must be empty)."""
    out, bad = {}, []
    for (k, d), g in sorted(W.items()):
        if v := archive_validity(g):
            bad += [f"copy {k} deal {d}: {x}" for x in v]
        buy = purchase_archive(g, L)
        out[(k, d)] = {"buy": buy, "offered": offered(d, L), "reroll": f4_reroll(g, buy),
                       "blinds": int(g["row"]["blinds"])}
    return out, bad


def summary(E: dict) -> dict:
    buy = [x for x, e in E.items() if e["buy"]]
    return {"games": len(E), "offered_games": sum(e["offered"] for e in E.values()),
            "offered_deals": len({d for (k, d), e in E.items() if e["offered"]}),
            "purchase_qualified": len(buy), "purchase_by_copy": {k: sum(1 for x in buy if x[0] == k) for k in COPIES},
            "reroll_qualified": sum(e["reroll"] for e in E.values()),
            "reroll_by_copy": {k: sum(1 for x, e in E.items() if x[0] == k and e["reroll"]) for k in COPIES}}


# ------------------------------------------------------------------------------------------------ lists (7.1, 7.2)
def smoke_lists(E: dict) -> tuple[dict[int, list[int]], dict[int, list[int]]]:
    first, ext = {}, {}
    for k in COPIES:
        ranked = sorted(SPENT, key=lambda d: h("r30smoke", k, d))
        rr = [d for d in ranked if E[(k, d)]["reroll"]]
        buy = [d for d in ranked if E[(k, d)]["buy"] and not E[(k, d)]["reroll"]]
        off = [d for d in ranked if E[(k, d)]["offered"] and not E[(k, d)]["buy"]]
        first[k] = sorted(rr[:SMOKE_RR] + buy[:SMOKE_BUY] + off[:SMOKE_OFF])
        ext[k] = sorted(rr[SMOKE_RR:SMOKE_RR + SMOKE_EXT])
    return first, ext


def stage_a_lists(E: dict, prov: dict) -> tuple[dict, dict, dict]:
    """(treatment, skip check, control rerun) lists of Stage A."""
    treat = {k: [d for d in SPENT if E[(k, d)]["buy"]] for k in COPIES}
    skip, rerun = {}, {}
    for k in COPIES:
        non = [d for d in SPENT if not E[(k, d)]["buy"] and E[(k, d)]["blinds"] >= SKIP_MIN_BLINDS]
        skip[k] = sorted(sorted(non, key=lambda d: h("r30skipA", k, d))[:SKIP_A_EACH])
        ranked = sorted(SPENT, key=lambda d: h("r30rerunA", k, d))
        a = [d for d in ranked if E[(k, d)]["buy"]][:RERUN_EACH]
        b = [d for d in ranked if prov[(k, d)] == "played" and d not in a][:RERUN_EACH]
        c = [d for d in ranked if prov[(k, d)] == "fill" and d not in a and d not in b][:RERUN_EACH]
        rerun[k] = sorted(a + b + c)
    return treat, skip, rerun


def pairs_tsv_text(E: dict, prov: dict) -> str:
    rows = sorted(x for x, e in E.items() if e["buy"])
    return "copy\tdeal\tbuy_ante\tbuy_visit\treference\tf4_reroll\n" + "".join(
        f"{k}\t{d}\t{E[(k, d)]['buy'][0]}\t{E[(k, d)]['buy'][1]}\t{prov[(k, d)]}\t{int(E[(k, d)]['reroll'])}\n"
        for k, d in rows)


LIST_FILES = ("smoke.txt", "smoke_ext.txt", "stageA_treatment.txt", "stageA_skip.txt", "stageA_rerun.txt")


def all_lists(E: dict, prov: dict) -> dict[str, str]:
    first, ext = smoke_lists(E)
    treat, skip, rerun = stage_a_lists(E, prov)
    return dict(zip(LIST_FILES, (list_text(x) for x in (first, ext, treat, skip, rerun))))


def cmd_lists(a) -> int:
    L = f1_list()
    W, prov = world(Path(a.archive))
    E, bad = eligibility(W, L)
    if bad:
        print("\n".join(bad[:20]))
        print(f"REFUSED {len(bad)} archived games break F1 validity 3")
        return 1
    s = summary(E)
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    texts = all_lists(E, prov)
    for name, text in texts.items():
        (out / name).write_text(text)
    PAIRS_TSV.parent.mkdir(parents=True, exist_ok=True)
    tsv = Path(a.pairs) if a.pairs else PAIRS_TSV
    tsv.write_text(pairs_tsv_text(E, prov))
    print(json.dumps({**s, "lists": {n: {"pairs": t.count("\n"), "sha256": hashlib.sha256(t.encode()).hexdigest()}
                                     for n, t in texts.items()},
                      "pairs_tsv_sha256": sha256_file(tsv)}, indent=1))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    x = sub.add_parser("lists")
    x.add_argument("--out-dir", default=str(LIST_DIR))
    x.add_argument("--pairs", default=None)
    x.add_argument("--archive", default=str(ARCHIVE))
    a = ap.parse_args(argv)
    try:
        return {"lists": cmd_lists}[a.cmd](a)
    except Refused as e:
        print(f"REFUSED {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
