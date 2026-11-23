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




# ------------------------------------------------------------------------------------------------ one game (6, 3.5, 3.6)
import numpy as np  # noqa: E402

import round28_check as r28  # noqa: E402
import shop25_check as c25  # noqa: E402

GATES = ("complete", "streams", "pins", "prefix", "end_to_end", "accounting", "honesty", "dc")
INVALID, PASS = "INVALID EVIDENCE", "PASS"
HELPS, HURTS, HARM, NMR, NEX = "HELPS", "HURTS", "HARM", "NO MEASURED READING", "INSUFFICIENT EXPOSURE"
R30_STREAMS = ("dc_entries", "dc_exec")
GLYPHS = r29.GLYPHS
STEP_STREAMS = ("lh_log", "ao_log", "rr_log", "hand_events", "lhf_exec")
strip_timing = c25.strip_timing


def new_gates() -> dict[str, list[str]]:
    return {g: [] for g in GATES}


def status_of(gates: dict) -> str:
    return PASS if not any(gates.values()) else INVALID


def gate_lines(gates: dict) -> list[str]:
    out = []
    for g in GATES:
        xs = gates[g]
        out += [f"FAIL [{g}] {x}" for x in xs[:20]] + ([f"... {len(xs) - 20} more [{g}]"] if len(xs) > 20 else [])
    return out + ["gates: " + ", ".join(f"{g} {'PASS' if not gates[g] else 'FAIL'}" for g in GATES)]


def games_of(jobs: list[tuple[str, dict]], arm: str) -> tuple[dict, list[str]]:
    """round29_check.games_of plus each game's Round 30 streams (dc_entries, dc_exec, dc_log) by seed."""
    games, dup = r29.games_of(jobs, arm)
    for f, j in jobs:
        if j.get("arm") != arm:
            continue
        per = {s: r29.by_seed(j[s]) for s in (*R30_STREAMS, "dc_log") if isinstance(j.get(s), list)}
        for r in j.get("rows", []):
            g = games.get((copy_of(j["agent"]), int(r["seed"])))
            if g is not None and g["file"] == f:
                g.update({s: v.get(int(r["seed"]), []) for s, v in per.items()})
    return games, dup


def stream_failures(jobs: list[tuple[str, dict]]) -> list[str]:
    """Every declared stream (round28's) and the Round 30 streams (both arms; dc_log in the DC arm) are lists."""
    bad = r28.stream_failures("streams", jobs)
    for f, j in jobs:
        want = (*R30_STREAMS, *(("dc_log",) if j.get("arm") == TREAT else ()))
        if miss := [s for s in want if not isinstance(j.get(s), list)]:
            bad.append(f"{f}: {j.get('agent')} {j.get('arm')} lacks the Round 30 streams {miss}")
    return bad


def s_star(game: dict) -> int | None:
    """The treatment's DC purchase step (5.2), else None."""
    dc = (game.get("row") or {}).get("dc") or {}
    return dc.get("buy_step") if dc.get("bought") else None


def exec_redemptions(game: dict) -> list[dict]:
    return [e for e in game.get("dc_exec", []) if _i(e.get("type")) == dcr.REDEEM]


def boss_list_key(d: int, ante: int = 8) -> str | None:
    """The no-play boss list's Ante `ante` entry of deal `d` (the committed list for 983000-985999, else computed)."""
    import boss_list as bl
    return bl.cached(d)[ante - 1]


def accounting_failures(lab: str, game: dict, k: int, d: int) -> list[str]:
    """Gate `accounting` for one game of either Round 30 arm: Round 29's game_failures (RR78 accounting with the DC
    steps taken out of the step count, loopholes, exits, LH scope, progression, termination, blind rows) and the 3.5
    row invariant (Sol r2 B1, verbatim): steps == engine_steps == agent_steps + rule_swaps + rr_steps + dc_steps, dc_steps
    0 in the control and == bought + rerolled; the executed-action stream one row per step, DC rows == dc_steps."""
    r = game["row"]
    dc = r.get("dc") or {}
    n_dc = _i(dc.get("dc_steps"), -1)
    bad = []
    try:
        if not (int(r["steps"]) == int(r["engine_steps"]) == int(r["agent_steps"]) + int(r["rule_swaps"]) +
                int(r["rr_steps"]) + n_dc == _i(dc.get("inner_steps"), -1)) or _i(r.get("dc_steps"), -2) != n_dc:
            bad.append(f"{lab}: row invariant: steps {r['steps']} engine {r.get('engine_steps')} agent "
                       f"{r.get('agent_steps')} AO {r.get('rule_swaps')} RR {r.get('rr_steps')} DC {n_dc} inner "
                       f"{dc.get('inner_steps')}")
        if n_dc != _i(dc.get("bought"), 0) + _i(dc.get("rerolled"), 0) or (game["arm"] == CTRL and n_dc != 0):
            bad.append(f"{lab}: dc_steps {n_dc} with bought {dc.get('bought')} rerolled {dc.get('rerolled')}")
        ex = game.get("dc_exec", [])
        if [_i(e.get("step")) for e in ex] != list(range(int(r["steps"]))):
            bad.append(f"{lab}: the executed-action stream is not one row per step 0..{int(r['steps']) - 1}")
        rows = {**game, "row": {**r, "steps": int(r["steps"]) - n_dc, "engine_steps": int(r["engine_steps"]) - n_dc}}
        g29 = {**rows, "arm": r29.TREAT}
        bad += [x for x in r29.game_failures(lab, g29, k, d) if "blind step intervals" not in x]
        bad += r29.blind_row_failures(lab, {**game, "arm": r29.TREAT})
        if any(_i(e.get("type")) == 3 for e in ex):
            bad.append(f"{lab}: a SkipBlind (section 6)")
        if g := sorted({str(e.get("key")) for e in exec_redemptions(game)} & set(GLYPHS)):
            bad.append(f"{lab}: a glyph redemption {g}")
    except (KeyError, TypeError, ValueError, AttributeError, Refused) as e:
        bad = [f"{lab}: malformed game ({e!r})"]
    return bad


def honesty_failures(lab: str, game: dict) -> list[str]:
    """Round 29's LHF honesty gate on both arms (each is an LHF arm)."""
    return r29.honesty_failures(lab, {**game, "arm": r29.TREAT})


def redemption_report(game: dict) -> dict:
    """Section 6: the treatment's redemptions after S* other than Retcon or a glyph (reported as post-purchase effects)."""
    cut = s_star(game)
    return collections.Counter(str(e.get("key")) for e in exec_redemptions(game)
                               if cut is not None and _i(e.get("step")) > cut and e.get("rule") != dcr.RULE)


def dc_failures(lab: str, game: dict, d: int, list_key=boss_list_key) -> list[str]:
    """Gate `dc`: the dc block, its event stream and the executed DC steps reconcile (3.6); no live gate failure; the
    redemption rules (section 6: none in the control, none but DC's own before S*, never Retcon); every reroll a
    verified substitution (fail-closed: the reroll row, the engine's returned boss and the selected blind row agree,
    the original is the boss list's Ante 8 entry, the live target the selected boss's normal target, D4-D7b live)."""
    r, bad = game["row"], []
    dc, log = r.get("dc") or {}, game.get("dc_log", [])
    missing = [k for k in dcr.BLOCK_KEYS if k not in dc]
    if missing:
        return [f"{lab}: the dc block lacks {missing}"]
    ex_dc = [e for e in game.get("dc_exec", []) if e.get("rule") == dcr.RULE]
    reds = exec_redemptions(game)
    if game["arm"] == CTRL:
        if ex_dc or log or dc["bought"] or dc["rerolled"]:
            bad.append(f"{lab}: DC steps, events or counters in the control")
        if reds:
            bad.append(f"{lab}: a redemption in the control {[e.get('key') for e in reds]} (section 6)")
        return bad
    kinds = collections.Counter(e.get("kind") for e in log)
    if kinds.get("gate_failure") or _i(dc.get("gate_failures"), -1) != 0:
        bad.append(f"{lab}: live DC gate failures {[e.get('what') for e in log if e.get('kind') == 'gate_failure']}")
    buys = [e for e in log if e.get("kind") == "purchase"]
    rolls = [e for e in log if e.get("kind") == "reroll"]
    want_ex = [(b["step"], dcr.REDEEM) for b in buys] + [(x["step"], dcr.REROLL_BOSS) for x in rolls]
    if sorted((_i(e["step"]), _i(e["type"])) for e in ex_dc) != sorted(want_ex) or len(buys) != dc["bought"] or \
            len(rolls) != dc["rerolled"] or len(buys) > 1 or len(rolls) > 1:
        bad.append(f"{lab}: DC steps {[(e['step'], e['type']) for e in ex_dc]} do not reconcile with the events "
                   f"{want_ex} and the block (bought {dc['bought']}, rerolled {dc['rerolled']})")
    for b in buys:
        if (b.get("cost"), b.get("dollars_after")) != (dcr.PRICE, _i(b.get("dollars_before"), 0) - dcr.PRICE) or \
                b.get("step") != dc["buy_step"] or (b.get("ante"), b.get("visit")) != (dc["buy_ante"], dc["buy_visit"]):
            bad.append(f"{lab}: the purchase is not one $10 debit at the block's visit ({b})")
        if not any(_i(e.get("step")) == b["step"] for e in game.get("dc_entries", [])):
            bad.append(f"{lab}: the purchase at step {b['step']} is not at a visit entry")
        if not any(_i(e.get("step")) == b["step"] and e.get("key") == DC for e in ex_dc):
            bad.append(f"{lab}: the purchase's executed row is not a RedeemVoucher of {DC}")
    cut = s_star(game)
    for e in reds:
        if e.get("rule") == dcr.RULE:
            continue
        if cut is None or _i(e.get("step")) < cut:
            bad.append(f"{lab}: a redemption {e.get('key')} before the DC purchase (section 6)")
        elif e.get("key") == dcr.RETCON:
            bad.append(f"{lab}: a Retcon redemption (3.3)")
    for x in rolls:
        b8 = ante8_boss(game)
        ok = (b8 is not None and x.get("boss_original") == list_key(d) and x.get("boss_returned") == b8["blind_key"]
              and x.get("boss_returned") != x.get("boss_original") and float(b8.get("target", -1)) ==
              float(x.get("target_want", -2)) and x.get("dollars_after") == _i(x.get("dollars_before"), 0) - dcr.PRICE
              and x.get("boss_rerolled") == 1 and x.get("boss_original") in LISTED
              and dc["boss_original"] == x.get("boss_original") and dc["boss_selected"] == b8["blind_key"]
              and all(x.get(k) == [] for k in ("d6", "d7b_compat", "counters", "d7b_fixed")))
        d4 = [e for e in log if e.get("kind") == "reroll_d4"]
        if not (ok and len(d4) == 1 and all(d4[0].get(k) == 1 for k in ("d4_select", "d4_hand", "d4_row"))):
            bad.append(f"{lab}: the reroll is not a verified substitution (original {x.get('boss_original')}, list "
                       f"{list_key(d)}, returned {x.get('boss_returned')}, selected "
                       f"{None if b8 is None else b8.get('blind_key')}, D4 {d4})")
    if not rolls and dc["boss_original"] != dc["boss_selected"]:
        bad.append(f"{lab}: original {dc['boss_original']} != selected {dc['boss_selected']} without a reroll")
    return bad


def d7b_other(games: dict) -> list:
    """D7b's other differences on live rerolls (reported to the thread before the smoke, never silent)."""
    return [(k, d, x["d7b_other"]) for (k, d), g in sorted(games.items()) for x in g.get("dc_log", [])
            if x.get("kind") == "reroll" and x.get("d7b_other")]


# ------------------------------------------------------------------------------------------------ prefix (5.3)
def visit_groups(events: list[dict]) -> list[list[dict]]:
    """The ordered shop and pack stream split after each executed NextRound (one group per completed visit)."""
    out, cur = [], []
    for e in events:
        cur.append(e)
        if e.get("phase") == "shop" and e.get("action") == "NextRound":
            out.append(cur)
            cur = []
    return out + ([cur] if cur else [])


def _same(lab: str, what: str, xs, ys, out: list[str]) -> None:
    if canonical(strip_timing(xs)) != canonical(strip_timing(ys)):
        out.append(f"{lab}: {what} differ")


def cut_rows(rows: list[dict], cut: int, key: str = "step", incl: bool = False) -> list[dict]:
    return [x for x in rows if _i(x.get(key), cut + 1) is not None and (_i(x.get(key)) <= cut if incl else
                                                                        _i(x.get(key)) < cut)]


def purchase_gate(lab: str, buy, t: dict) -> list[str]:
    """5.3: a qualified pair buys exactly once at its first qualifying ante and visit with the index legal; a pair not
    qualified never buys."""
    dc = (t.get("row") or {}).get("dc") or {}
    if buy is None:
        return [f"{lab}: a purchase in a pair that is not purchase-qualified"] if dc.get("bought") else []
    if not dc.get("bought") or (dc.get("buy_ante"), dc.get("buy_visit")) != tuple(buy[:2]):
        return [f"{lab}: purchase gate: qualified at {tuple(buy[:2])}, bought {dc.get('bought')} at "
                f"{(dc.get('buy_ante'), dc.get('buy_visit'))}"]
    if len(buy) > 2 and dc.get("buy_step") != buy[2]:
        return [f"{lab}: purchase gate: the control's entry step {buy[2]} is not the purchase step {dc.get('buy_step')}"]
    return []


def prefix_failures(lab: str, c: dict, t: dict, buy, L: dict | None) -> list[str]:
    """5.3 up to S* (the treatment's purchase step), against an archived reference (`L` the F1 list: Stage A, the
    smoke) or the live control (`L` None: Stage B). Visit groups before the cut visit; the cut visit's entry (archive:
    its ante, cash and F1 voucher; live: the control's entry row); completed blind rows; scored hand rows through S*;
    the other step streams before S*; rr_track by Round 28's rule; live: executed actions and entry rows before S*."""
    bad = purchase_gate(lab, buy, t)
    cut, dc = s_star(t), t["row"].get("dc") or {}
    if bad or cut is None:
        return bad
    visit = int(dc["buy_visit"])
    gc, gt = visit_groups(c.get("events", [])), visit_groups(t.get("events", []))
    if L is not None:
        nr = sum(1 for e in c.get("events", []) if e.get("phase") == "shop" and e.get("action") == "NextRound")
        if nr not in (int(c["row"]["shop_visits"]), int(c["row"]["shop_visits"]) - 1):
            bad.append(f"{lab}: archived NextRound events {nr} do not reconcile with {c['row']['shop_visits']} visits")
    _same(lab, f"visit groups 1..{visit - 1}", gc[:visit - 1], gt[:visit - 1], bad)
    entry = next((e for e in t.get("dc_entries", []) if _i(e.get("visit")) == visit), None)
    if entry is None or _i(entry.get("step")) != cut:
        bad.append(f"{lab}: no treatment entry row at visit {visit}, step {cut}")
    elif L is not None:
        v = (c["row"].get("visits") or [])[visit - 1]
        if (int(v["ante"]), int(v["dollars_in"]), L[(int(c["row"]["seed"]), int(v["ante"]))]) != \
                (entry["ante"], entry["dollars_in"], (entry["vouchers"] or [[None]])[0][0]):
            bad.append(f"{lab}: the cut visit's archived ante, cash and F1 voucher are not the treatment's entry")
    else:
        _same(lab, "entry rows through S*", cut_rows(c.get("dc_entries", []), cut, incl=True),
              cut_rows(t.get("dc_entries", []), cut, incl=True), bad)
        _same(lab, "executed actions before S*", cut_rows(c.get("dc_exec", []), cut), cut_rows(t.get("dc_exec", []), cut),
              bad)
    bc = [b for b in c.get("blinds", []) if _i(b.get("end_step"), cut + 1) <= cut]
    bt = [b for b in t.get("blinds", []) if _i(b.get("end_step"), cut + 1) <= cut]
    _same(lab, "completed blind rows before S*", bc, bt, bad)
    _same(lab, "scored hand rows through S*", cut_rows(c.get("hands", []), cut, incl=True),
          cut_rows(t.get("hands", []), cut, incl=True), bad)
    for s in STEP_STREAMS:
        if s in c or s in t:
            _same(lab, f"{s} before S*", cut_rows(c.get(s, []), cut), cut_rows(t.get(s, []), cut), bad)
    _same(lab, "rr_track before S*", r29.track_prefix(c.get("rr_track", []), cut),
          r29.track_prefix(t.get("rr_track", []), cut), bad)
    return bad


def end_to_end_failures(lab: str, a: dict, b: dict, archive: bool) -> list[str]:
    """Round 29's end-to-end equality (row and every declared stream, timing removed, lhf_* fields out, the hand-event
    step out against an archive); two live games also compare the Round 30 streams. The dc block and dc_steps are
    validated separately against an archive (absent there)."""
    a2, b2 = ({**g, "row": {k: v for k, v in g["row"].items() if k not in ("dc", "dc_steps")}} for g in (a, b))
    bad = r29.end_to_end_failures(lab, a2, b2, archive)
    if not archive:
        for s in R30_STREAMS:
            _same(lab, f"{s} rows", a.get(s, []), b.get(s, []), bad)
        if (a["row"].get("dc") or {}).get("bought") or (b["row"].get("dc") or {}).get("bought"):
            bad.append(f"{lab}: a purchase in an end-to-end pair")
    elif (b["row"].get("dc") or {}).get("bought"):
        bad.append(f"{lab}: a purchase in an end-to-end pair")
    return bad


# ------------------------------------------------------------------------------------------------ pins and manifests
def want_identity(k: int, arm: str) -> dict:
    """The control's gameplay identity is Round 29's recorded LHF2RR78AOa4 identity; the treatment adds the dc block."""
    rec = r29.want_identity(k, r29.TREAT)
    return rec if arm == CTRL else {**rec, "dc": dcr.config()}


def pin_failures(games: dict, platform_of, thresholds_of) -> list[str]:
    bad, seen = [], set()
    for (k, d), g in sorted(games.items()):
        key = (k, g["arm"], g["file"], canonical(g["identity"]))
        if key in seen:
            continue
        seen.add(key)
        got, lab = g["identity"] or {}, f"copy {k} {g['arm']} ({g['file']})"
        want = want_identity(k, g["arm"])
        if canonical(r29.gameplay(got)) != canonical(want):
            bad.append(f"{lab}: gameplay identity differs in {r29.sc.differing_keys(r29.gameplay(got), want)}")
        if got.get("model_sha256") != r29.PINS[k]:
            bad.append(f"{lab}: model sha256 is not the pin")
        plat = platform_of(g["file"])
        if plat not in r29.PLATFORM_ENGINES or canonical(got.get("engine")) != canonical(r29.PLATFORM_ENGINES[plat]):
            bad.append(f"{lab}: engine {got.get('engine')} is not the {plat} wheel")
        if canonical(thresholds_of(g["file"])) != canonical(r28.recorded_identity(k).get("thresholds")):
            bad.append(f"{lab}: thresholds are not the recorded ones")
    return bad


def admission_sha256(m: dict) -> str | None:
    deals, arms = m.get("deals") or {}, m.get("arms") or []
    if len(arms) != 1 or not m.get("round30"):
        return None
    try:
        per = deals["lists"] if isinstance(deals.get("lists"), dict) else \
            {a: list(range(int(deals["offset"]), int(deals["offset"]) + int(deals["n"]))) for a in m.get("agents") or []}
        doc = rsp.round30_admission_doc(m["round30"], arms[0], per, (m.get("inputs") or {}).get("amendment_sha256", ""))
    except (KeyError, TypeError, ValueError):
        return None
    return hashlib.sha256(json.dumps(doc, sort_keys=True).encode()).hexdigest()


def manifest_failures(outs: list[dict], head: str, route: str, inputs: dict | None = None) -> list[str]:
    """The strict Round 30 manifest: build head, route, admission hash, no scorer override, a platform wheel, one
    dependency set, the identities the games', the DC module and v2 digests, and the input hashes."""
    import public_view as pv
    bad, deps = [], set()
    dc_sha = sha256_file(ROOT / "scripts" / "dc_rule.py")
    for o in outs:
        m, lab = o["manifest"], o["path"]
        if m.get("git") != head:
            bad.append(f"{lab}: manifest git {m.get('git')} is not the build head {head}")
        if m.get("round30") != route or any(t in m for t in ("round27", "round28", "round29")):
            bad.append(f"{lab}: manifest route {m.get('round30')!r}, expected {route!r} (no other round's tag)")
        if m.get("admission_sha256") != admission_sha256(m):
            bad.append(f"{lab}: manifest admission_sha256 is not the admission its route, arm and deals give")
        if m.get("scorer_overrides") != []:
            bad.append(f"{lab}: scorer overrides {m.get('scorer_overrides')}")
        if r29.out_platform(o) is None:
            bad.append(f"{lab}: manifest engine {m.get('engine')} is not a platform wheel")
        code = m.get("code") or {}
        if code.get("dc_rule_sha256") != dc_sha or code.get("v2_digest") != pv.digest():
            bad.append(f"{lab}: manifest code digests {code} are not this checker's dc_rule and obs v2")
        for kk, v in (inputs or {}).items():
            if (m.get("inputs") or {}).get(kk) != v:
                bad.append(f"{lab}: launched with {kk} {(m.get('inputs') or {}).get(kk)!r}, not {v!r}")
        deps.add(canonical(m.get("deps")))
        for j in o["doc"]["results"]:
            key = f"{j['agent']}|{j['arm']}"
            got = hashlib.sha256(json.dumps(j.get("identity"), sort_keys=True).encode()).hexdigest()
            if (m.get("identities") or {}).get(key) != got:
                bad.append(f"{lab}: {key} identity is not the one its manifest pinned")
    if len(deps) > 1:
        bad.append(f"the outs carry {len(deps)} different dependency sets")
    return bad


def arm_checks(outs: list[dict], arm: str, want: set, head: str, route: str, gates: dict,
               inputs: dict | None = None, platform: str | None = None, list_key=boss_list_key) -> dict:
    """complete, streams, pins and each game's accounting, honesty and dc gates for one arm's outs against the expected
    (copy, deal) set `want`; returns {(copy, deal): game}."""
    jobs = r29.out_jobs(outs)
    games, dup = games_of(jobs, arm)
    gates["complete"] += dup + r28.other_arm_failures(outs, arm)
    for o in outs:
        gates["complete"] += r29.out_complete_failures(o)
        if platform is not None and r29.out_platform(o) != platform:
            gates["pins"].append(f"{o['path']}: ran on {r29.out_platform(o)}, scheduled on {platform}")
    gates["complete"] += r29.set_failures(f"{arm} games played vs the expected pairs", want, set(games))
    gates["streams"] += stream_failures(jobs)
    plat = {o["path"]: r29.out_platform(o) for o in outs}
    gates["pins"] += pin_failures(games, plat.get, r28.thresholds_map(outs).get) + \
        manifest_failures(outs, head, route, inputs)
    if not gates["streams"]:
        for (k, d) in sorted(want & set(games)):
            lab = f"copy {k} {arm} deal {d}"
            g = games[(k, d)]
            gates["accounting"] += accounting_failures(lab, g, k, d) + rsp.round29_hand_step_failures(lab, g)
            gates["honesty"] += honesty_failures(lab, g)
            gates["dc"] += dc_failures(lab, g, d, list_key)
    return games


# ------------------------------------------------------------------------------------------------ receipts and documents
def write_doc(path, doc: dict) -> Path:
    return r29.write_doc(path, doc)


def write_receipt(gate: str, report, head: str, binds: dict, outs: list[dict], inputs: dict) -> Path:
    """The gate's receipt (only on PASS, created once beside the report): what rust_shop_panel.round30_receipt reads."""
    rp, rep = r29.receipt_path(report), r29.resolve(report)
    doc = {"tool": rsp.ROUND30_RECEIPT_TOOL, "gate": gate, "status": PASS, "build_head": head, "binds": binds,
           "outs": [o["path"] for o in outs], "inputs": {**inputs, "outs": [o["sha256"] for o in outs]},
           "report": r29.rel(rep), "report_sha256": sha256_file(rep)}
    with open(rp, "x") as f:
        f.write(r29.s10.text_json(doc))
    print(f"receipt {gate} -> {r29.rel(rp)} sha256 {sha256_file(rp)}")
    return rp


def read_outs(paths) -> list[dict]:
    return [r29.read_out(p) for p in paths or []]


def list_files(paths) -> dict[str, dict[int, list[int]]]:
    out = {}
    for p in paths:
        parsed, sha = parse_list(p)
        out[sha] = parsed
    return out


# ------------------------------------------------------------------------------------------------ the smoke (7.1)
def frozen_lists(route: str) -> dict[str, str]:
    return {n: rsp.ROUND30_LISTS[route][n] for n in rsp.ROUND30_LISTS[route]}


def ckpt_secs(outs: list[dict]) -> dict:
    return r29.ckpt_seconds([ck for o in outs for ck in o["ckpt"]])


def crash_failures(dirs) -> list[str]:
    """A1.6: each smoke run's own BALATRO_CRASH_DIR exists and holds no capture file."""
    bad = []
    for d in dirs or []:
        p = Path(d)
        if not p.is_dir():
            bad.append(f"crash dir {d} is missing")
        elif files := sorted(x.name for x in p.iterdir()):
            bad.append(f"crash dir {d} holds {files[:3]}")
    return bad


def coverage(games: dict) -> dict:
    """Per copy: real purchases and real rerolls (7.1: at least one of each per copy)."""
    return {k: {"purchases": sum(int((g["row"].get("dc") or {}).get("bought", 0)) for (kk, _), g in games.items()
                                 if kk == k),
                "rerolls": sum(int((g["row"].get("dc") or {}).get("rerolled", 0)) for (kk, _), g in games.items()
                               if kk == k)} for k in COPIES}


def covered(cov: dict) -> bool:
    return all(v["purchases"] >= 1 and v["rerolls"] >= 1 for v in cov.values())


def cmd_smoke(a) -> int:
    """7.1 at the final code: the 24 smoke games on the Mac and on Linux (and the predeclared extension if coverage was
    missing). Gates: the purchase gate and prefix comparison on purchase-qualified pairs, the non-qualified pairs equal
    to the archive end to end, the Mac and Linux outs equal on every stream (timing removed), each purchase and reroll
    as 3.1 / 3.2 and D4-D7b live, coverage, finalization and compressed read-back, empty crash dirs. Measures: seconds
    per game by machine. On PASS a `smoke` receipt (or, on missing coverage, a `smoke-extension` receipt)."""
    r29.no_receipt_yet(a.out)
    L = f1_list()
    W, prov = world(Path(a.archive))
    E, bad = eligibility(W, L)
    if bad:
        raise Refused(f"{len(bad)} archived games break F1 validity 3")
    first, ext = smoke_lists(E)
    names = frozen_lists("smoke")
    files = list_files(a.list)
    if set(files) - set(names.values()) or names["smoke.txt"] not in files:
        raise Refused("--list must be the frozen smoke list (and, after its receipt, the frozen extension)")
    if files[names["smoke.txt"]] != {k: first[k] for k in COPIES} or \
            (names["smoke_ext.txt"] in files and files[names["smoke_ext.txt"]] != {k: ext[k] for k in COPIES}):
        raise Refused("the frozen smoke lists are not what the hash rules give on the pinned archive")
    want = keyset(first) | (keyset(ext) if names["smoke_ext.txt"] in files else set())
    gates = new_gates()
    mac, lin = read_outs(a.treatment), read_outs(a.linux)
    for o in mac + lin:
        gates["complete"] += r29.list_binding_failures([o], files, "frozen smoke lists") + r29.finalized_failures(o)
    gm = arm_checks(mac, TREAT, want, a.build_head, "smoke", gates, platform="mac")
    gl = arm_checks(lin, TREAT, want, a.build_head, "smoke", gates, platform="linux") if lin else {}
    if not lin:
        gates["complete"].append("no Linux smoke outs (7.1: Mac and Linux)")
    stats = collections.Counter()
    if not gates["streams"]:
        for key in sorted(want):
            k, d = key
            lab = f"copy {k} deal {d}"
            t = gm.get(key)
            if t is None:
                continue
            if E[key]["buy"]:
                gates["prefix"] += prefix_failures(lab, W[key], t, E[key]["buy"], L)
                stats["purchase_qualified"] += 1
            else:
                gates["end_to_end"] += end_to_end_failures(f"{lab} (not qualified)", W[key], t, archive=True)
                stats["not_qualified"] += 1
            if key in gl:
                gates["end_to_end"] += end_to_end_failures(f"{lab} (Mac vs Linux)", t, gl[key], archive=False)
                _same(lab, "dc_log (Mac vs Linux)", t.get("dc_log", []), gl[key].get("dc_log", []),
                      gates["end_to_end"])
    gates["dc"] += crash_failures(a.crash_dir) + [f"copy {k} deal {d}: D7b other differences {x}"
                                                  for k, d, x in d7b_other(gm) + d7b_other(gl)]
    cov = coverage(gm)
    ok_cov = covered(cov)
    secs = {"mac": ckpt_secs(mac), "linux": ckpt_secs(lin)}
    status = status_of(gates)
    rep = {"tool": "round30_check smoke", "status": status, "build_head": a.build_head, "coverage": cov,
           "covered": ok_cov, "extension_played": names["smoke_ext.txt"] in files, "stats": dict(stats),
           "diagnostic": {str(k): {"decisions": sum(_i((g["row"].get("dc") or {}).get("diag_decisions"), 0)
                                                    for (kk, _), g in gm.items() if kk == k),
                                   "changed": sum(_i((g["row"].get("dc") or {}).get("diag_changed"), 0)
                                                  for (kk, _), g in gm.items() if kk == k)} for k in COPIES},
           "seconds_per_game": {m: r29.q(list(v.values())) for m, v in secs.items()},
           "gates": {g: len(v) for g, v in gates.items()}, "failures": {g: v[:50] for g, v in gates.items() if v},
           "inputs": {"lists": sorted(files), "outs": [o["sha256"] for o in mac + lin]}}
    write_doc(a.out, rep)
    print("\n".join(gate_lines(gates)))
    print(json.dumps({"status": status, "coverage": cov, "covered": ok_cov}))
    if status != PASS:
        return 1
    if ok_cov:
        write_receipt("smoke", a.out, a.build_head, {"list_sha256": names["smoke.txt"],
                                                     "extension_sha256": names["smoke_ext.txt"]
                                                     if names["smoke_ext.txt"] in files else ""},
                      mac + lin, rep["inputs"])
        return 0
    if names["smoke_ext.txt"] in files:
        print("STOP: coverage still missing after the predeclared extension (7.1): diagnosis")
        return 1
    write_receipt("smoke-extension", a.out, a.build_head, {"list_sha256": names["smoke.txt"],
                                                           "extension_sha256": names["smoke_ext.txt"],
                                                           "initial_results": [o["sha256"] for o in mac + lin]},
                  mac + lin, rep["inputs"])
    return 0


# ------------------------------------------------------------------------------------------------ Stage A (7.2-7.6)
F4_PRED = {1: 13, 2: 13, 3: 25}                         # F4's predicted rerolls per copy on these deals (S1)
S3_HOURS, LAUNCH_HOURS, COUNCIL_HOURS = 4.0, 16.0, 30.0
G_F4 = 0.003955527192395819                            # F4's unrounded gate in win-rate units (7.6)
P0 = 1220 / 3000                                       # the fresh block's offer share
DELTA = min(0.005, G_F4) / P0
S_MARGIN, N_COEF, F_MIN, WORKERS = 1.10, 7.85, 1.42, 12
N_STEP, N_MIN, N_LAUNCH, N_MAX = rsp.ROUND30_N_STEP, rsp.ROUND30_N_MIN, rsp.ROUND30_N_LAUNCH, rsp.ROUND30_N_MAX
SKIP_B_MOD, SCREEN_MOD, SCREEN_FLOOR = 10, 40, 20
Z95 = 1.96


def interval(v) -> dict:
    v = np.asarray(v, dtype=float)
    m = float(v.mean())
    hw = Z95 * float(v.std(ddof=1)) / math.sqrt(len(v)) if len(v) > 1 else float("nan")
    return {"n": int(len(v)), "mean": m, "sd": float(v.std(ddof=1)) if len(v) > 1 else None, "half_width": hw,
            "lower": m - hw, "upper": m + hw}


def pre_boss(g: dict) -> int:
    return min(int(g["row"]["blinds"]), 23)


def paired(ref: dict, world: dict, deals, f) -> np.ndarray:
    """[copy][deal] of f(treatment world) - f(reference)."""
    return np.array([[float(f(world[(k, d)])) - float(f(ref[(k, d)])) for d in deals] for k in COPIES])


def boss_table(ref: dict, world: dict, keys) -> dict:
    """Wins by original and selected Ante 8 boss and arm, rerolled games apart (honesty condition 4)."""
    out = collections.defaultdict(lambda: collections.Counter())
    for key in keys:
        t = world[key]
        dc = t["row"].get("dc") or {}
        rr = "rerolled" if dc.get("rerolled") else "kept"
        for arm, g in (("control", ref[key]), ("treatment", t)):
            b8 = ante8_boss(g)
            if b8 is None:
                continue
            orig = dc.get("boss_original") if arm == "treatment" and dc.get("boss_original") else b8["blind_key"]
            out[f"{arm}|{rr}|{orig}|{b8['blind_key']}"]["arrivals"] += 1
            out[f"{arm}|{rr}|{orig}|{b8['blind_key']}"]["wins"] += int(g["row"]["won"])
    return {k: dict(v) for k, v in sorted(out.items())}


def purchase_cost(ref: dict, treat: dict) -> dict:
    """7.4: cash at the Ante 8 Boss entry by arm in buyer games, interest after the purchase, RR rerolls and buys after
    the purchase by arm, and the share of buyer games whose blinds or win differ."""
    buyers = [key for key, t in treat.items() if (t["row"].get("dc") or {}).get("bought")]
    cash = {"control": [], "treatment": []}
    rr_after = collections.Counter()
    diff = 0
    for key in buyers:
        t, c = treat[key], ref[key]
        cut = s_star(t)
        for arm, g in (("control", c), ("treatment", t)):
            b8 = ante8_boss(g)
            if b8 is not None and b8.get("entry_dollars") is not None:
                cash[arm].append(float(b8["entry_dollars"]))
            for x in g.get("rr_log", []):
                if _i(x.get("step"), -1) > cut:
                    rr_after[f"{arm}|{x.get('kind')}"] += 1
        diff += int((int(t["row"]["blinds"]), int(t["row"]["won"])) != (int(c["row"]["blinds"]), int(c["row"]["won"])))
    return {"buyers": len(buyers), "ante8_entry_cash": {k: r29.q(v) for k, v in cash.items()},
            "interest_after_purchase": sum(sum((treat[k]["row"].get("dc") or {}).get("interest_after") or [])
                                           for k in buyers),
            "rr_after_purchase": dict(rr_after), "share_differ": diff / len(buyers) if buyers else None}


def measures_a(W: dict, treat: dict, E: dict, secs: dict, wall: float) -> dict:
    """7.4 (descriptive, once): R_c, purchases, H_A, W_A (in-sample, never evidence for DC), s_A over the offered deals,
    the summed-difference distribution, purchase cost, timing and the obs-bit diagnostic."""
    world = {key: treat.get(key, g) for key, g in W.items()}
    deals = list(SPENT)
    H = paired(W, world, deals, pre_boss)
    Wd = paired(W, world, deals, lambda g: int(g["row"]["won"]))
    off = [i for i, d in enumerate(deals) if E[(1, d)]["offered"]]
    s_off = Wd.mean(axis=0)[off]
    summed = Wd.sum(axis=0)[off]
    R = {k: sum(int((t["row"].get("dc") or {}).get("rerolled", 0)) for (kk, _), t in treat.items() if kk == k)
         for k in COPIES}
    buys = [(k, (t["row"].get("dc") or {}).get("buy_ante")) for (k, _), t in treat.items()
            if (t["row"].get("dc") or {}).get("bought")]
    diag = {k: [sum(_i((t["row"].get("dc") or {}).get(x), 0) for (kk, _), t in treat.items() if kk == k)
                for x in ("diag_changed", "diag_decisions")] for k in COPIES}
    tot = sum(sum(v.values()) for v in secs.values())
    return {"R_c": R, "purchases": {str(k): sum(1 for kk, _ in buys if kk == k) for k in COPIES},
            "purchases_by_ante": dict(sorted(collections.Counter(str(a) for _, a in buys).items())),
            "H_A": {**interval(H.mean(axis=0)), "per_copy": {str(k): float(H[i].mean()) for i, k in enumerate(COPIES)}},
            "W_A": {**interval(Wd.mean(axis=0)), "in_sample": True,
                    "per_copy": {str(k): {"gained": int((Wd[i] > 0).sum()), "lost": int((Wd[i] < 0).sum())}
                                 for i, k in enumerate(COPIES)},
                    "by_boss": boss_table(W, world, sorted(treat))},
            "s_A": float(np.std(s_off, ddof=1)), "offered_deals": len(off),
            "summed_distribution": {str(v): int((summed == v).sum()) for v in range(-3, 4)},
            "nonzero_deals": int((summed != 0).sum()), "purchase_cost": purchase_cost(W, treat),
            "timing": {s: r29.q(list(v.values())) for s, v in secs.items()},
            "wall_seconds": wall, "wall_factor": wall * WORKERS / tot if tot else None,
            "obs_bit_change_rate": {str(k): (c / n if n else None) for k, (c, n) in diag.items()}}


def screen_deals(block: range, first: int, last: int, L: dict) -> list[int]:
    """8.3: within one block, the screened-out deals from its first to its last scheduled offered deal with
    int(sha256('r30screenB:<deal>'), 16) % 40 == 0, at least 20 (the remaining in-range screened-out deals with the
    lowest full hashes added); fewer than 20 in range: SystemExit-free empty marker (the caller stops under S3)."""
    pool = [d for d in range(first, last + 1) if d in block and not offered(d, L)]
    hx = {d: int(hashlib.sha256(f"r30screenB:{d}".encode()).hexdigest(), 16) for d in pool}
    hit = [d for d in pool if hx[d] % SCREEN_MOD == 0]
    if len(pool) < SCREEN_FLOOR:
        return []
    if len(hit) < SCREEN_FLOOR:
        rest = sorted((d for d in pool if d not in hit), key=lambda d: hx[d])
        hit += rest[:SCREEN_FLOOR - len(hit)]
    return sorted(hit)


def offered_list(block: range, L: dict) -> list[int]:
    return [d for d in block if offered(d, L)]


def schedule_blocks(n_off: int, L1: dict, L2: dict | None) -> list[dict]:
    """The scheduled offered deals and screen deals per block (8.2, 8.3): the first N_off offered deals of 983000-985999,
    then (7.6 (ii)) of 953000-955999 ascending."""
    off1 = offered_list(BLOCK_B, L1)
    blocks = [(BLOCK_B, off1[:n_off], L1)]
    if n_off > len(off1):
        if L2 is None:
            raise Refused(f"N_off {n_off} needs the second block's F1 list (7.6 (ii))")
        off2 = offered_list(BLOCK_2, L2)
        if len(off2) < n_off - len(off1):
            raise Refused(f"the second block offers {len(off2)} deals, fewer than N_off - {len(off1)}")
        blocks.append((BLOCK_2, off2[:n_off - len(off1)], L2))
    out = []
    for blk, offs, L in blocks:
        out.append({"block": blk.start, "offered": offs, "screen": screen_deals(blk, offs[0], offs[-1], L),
                    "range": [offs[0], offs[-1]]})
    return out


def exact_m(n_off: int, L1: dict, L2: dict | None) -> int | None:
    """M(N): the exact screen-check count of the schedule (None: a block fails the floor of 20, S3)."""
    bl = schedule_blocks(n_off, L1, L2)
    return None if any(not b["screen"] for b in bl) else sum(len(b["screen"]) for b in bl)


def hours(n: int, m: int, inp: dict) -> float:
    """7.6: T(N) = [3 N c + N q_buy t + N q_skip u + 6 M c0] x f / (12 x 3600)."""
    return (3 * n * inp["c"] + n * inp["q_buy"] * inp["t"] + n * inp["q_skip"] * inp["u"] + 6 * m * inp["c0"]) * \
        inp["f"] / (WORKERS * 3600)


def n_sized(s_a: float) -> dict:
    s_plan = S_MARGIN * s_a
    raw = math.ceil(N_COEF * s_plan ** 2 / DELTA ** 2 - 1e-9)
    return {"s_A": s_a, "s_plan": s_plan, "delta": DELTA, "n_raw": raw, "N_sized": max(N_MIN, -(-raw // N_STEP) * N_STEP)}


def classify(nz: dict, inp: dict, L1: dict, L2: dict | None, two_block_ok: bool | None) -> dict:
    """7.6's regions on exact M (Sol r3 B1): launch (N_sized <= 1,200 and T <= 16 h: N_off = max(N_sized, min(1,200,
    the largest multiple of 50 with T <= 16 h))), council (N_sized <= 2,440 and T <= 30 h; above 1,220 only after the
    two-block checks pass), else stop."""
    n = nz["N_sized"]
    m = exact_m(min(n, rsp.ROUND30_BLOCK_OFFERED), L1, None) if n <= rsp.ROUND30_BLOCK_OFFERED else \
        (exact_m(n, L1, L2) if L2 is not None else None)
    out = {"N_sized": n, "M": m}
    if n > N_MAX:
        return {**out, "region": "stop", "reason": "N_sized above 2,440"}
    if n > rsp.ROUND30_BLOCK_OFFERED and not two_block_ok:
        return {**out, "region": "pending" if two_block_ok is None else "stop",
                "reason": "the two-block checks of 7.6 (ii) at N_off = N_sized" +
                          (" are not done" if two_block_ok is None else " failed")}
    if m is None:
        return {**out, "region": "stop", "reason": "a scheduled block holds fewer than 20 screened-out deals"}
    t = hours(n, m, inp)
    out["T"] = t
    if n <= N_LAUNCH and t <= LAUNCH_HOURS:
        fill = n
        for x in range(N_STEP, N_LAUNCH + 1, N_STEP):
            mx = exact_m(x, L1, None)
            if mx is not None and hours(x, mx, inp) <= LAUNCH_HOURS:
                fill = max(fill, x)
        n_off = max(n, min(N_LAUNCH, fill))
        m_off = exact_m(n_off, L1, None)
        return {**out, "region": "launch", "N_off": n_off, "M_off": m_off, "T_off": hours(n_off, m_off, inp)}
    if n <= N_MAX and t <= COUNCIL_HOURS:
        return {**out, "region": "council", "N_off": n, "M_off": m, "T_off": t}
    return {**out, "region": "stop", "reason": f"T {t:.2f} h outside the launch and council regions"}


def exposure_floor(r_c: int, n_off: int, n_offered_a: int) -> int:
    return math.ceil(0.5 * r_c * n_off / n_offered_a - 1e-12)


def archive_c(W: dict, prov: dict, E: dict, archive: Path) -> dict:
    """c and c0 (7.6): the mean per-game checkpoint seconds of the archived Mac LHF-world games on offered and on
    non-offered deals of 980000-980999 (each world game read from the out that played it)."""
    import round28_check as r28_
    known = r28_.archive_list(archive.parent)
    by = {}
    for f in sorted(archive.glob("B*_*/ckpt/*.jsonl*")):
        p = f.relative_to(archive.parent).as_posix()
        if known.get(p, known.get(f"./{p}")) != sha256_file(f):
            raise Refused(f"{f}: not the archive's recorded sha256")
        m = json.loads((f.parent.parent / "manifest.json").read_text())
        plat = r29.c22.engine_platform(m.get("engine"))
        for key, sec in r29.ckpt_seconds([f]).items():
            by[key] = (sec, plat)
    off, non = [], []
    for (k, d) in W:
        arm = CTRL if prov[(k, d)] == "played" else R29_CTRL
        sec, plat = by.get((k, arm, d), (None, None))
        if sec is None:
            raise Refused(f"no archived checkpoint seconds for copy {k} {arm} deal {d}")
        if plat == "mac":
            (off if E[(k, d)]["offered"] else non).append(sec)
    return {"c": float(np.mean(off)), "c0": float(np.mean(non)), "n_offered": len(off), "n_other": len(non),
            "by": {(k, a, d): s for (k, a, d), (s, p) in by.items() if p == "mac"}}


def cmd_stage_a(a) -> int:
    """7.2-7.6: the evidence gates on every Stage A game, then (valid evidence only) the measures, stop rules and the
    sizing record, computed once."""
    for p in (a.out, a.sizing_out):
        if r29.resolve(p).exists():
            raise Refused(f"{p} exists: Stage A's readout is computed once")
    L = f1_list()
    W, prov = world(Path(a.archive))
    E, bad = eligibility(W, L)
    if bad:
        raise Refused(f"{len(bad)} archived games break F1 validity 3")
    treat_l, skip_l, rerun_l = stage_a_lists(E, prov)
    names = frozen_lists("A")
    gates = new_gates()
    sets = {}
    for arg, name, lists, arm in ((a.treatment, "stageA_treatment.txt", treat_l, TREAT),
                                  (a.skip, "stageA_skip.txt", skip_l, TREAT),
                                  (a.rerun, "stageA_rerun.txt", rerun_l, CTRL)):
        outs = read_outs(arg)
        gates["complete"] += r29.list_binding_failures(outs, {names[name]: {k: lists[k] for k in COPIES}}, name)
        sets[name] = (outs, arm_checks(outs, arm, keyset(lists), a.build_head, "A", gates,
                                       inputs={"list_sha256": names[name]}, platform=rsp.ROUND30_STAGE_A_MACHINE))
    treat, skip, rerun = (sets[n][1] for n in ("stageA_treatment.txt", "stageA_skip.txt", "stageA_rerun.txt"))
    if set(treat) & set(skip):
        gates["complete"].append("a pair in both the treatment and the skip list")
    stats = collections.Counter()
    if not gates["streams"]:
        for key in sorted(treat):
            gates["prefix"] += prefix_failures(f"copy {key[0]} deal {key[1]}", W[key], treat[key], E[key]["buy"], L)
            stats["purchase_qualified"] += 1
        for key in sorted(skip):
            gates["end_to_end"] += end_to_end_failures(f"copy {key[0]} deal {key[1]} (skip check)", W[key], skip[key],
                                                       archive=True)
        for key in sorted(rerun):
            gates["end_to_end"] += end_to_end_failures(f"copy {key[0]} deal {key[1]} (control rerun)", W[key],
                                                       rerun[key], archive=True)
    status = status_of(gates)
    print("\n".join(gate_lines(gates)))
    outs_all = [o for v in sets.values() for o in v[0]]
    secs = {n: ckpt_secs(v[0]) for n, v in sets.items()}
    rep = {"tool": "round30_check stage-a", "status": status, "build_head": a.build_head,
           "gates": {g: len(v) for g, v in gates.items()}, "failures": {g: v[:50] for g, v in gates.items() if v},
           "inputs": {"lists": names, "outs": [o["sha256"] for o in outs_all]}}
    if status != PASS:
        write_doc(a.out, rep)
        print("INVALID EVIDENCE: no Stage B; diagnosis to the council")
        return 1
    M = measures_a(W, treat, E, secs, float(a.wall_seconds))
    ca = archive_c(W, prov, E, Path(a.archive))
    ratio_games = [(k, CTRL if prov[(k, d)] == "played" else R29_CTRL, d, (k, CTRL, d)) for k, d in rerun]
    old = [ca["by"].get(x[:3]) for x in ratio_games]
    new = [secs["stageA_rerun.txt"].get(x[3]) for x in ratio_games]
    pairs_ = [(o, n) for o, n in zip(old, new) if o and n]
    ratio = (sum(n for _, n in pairs_) / sum(o for o, _ in pairs_)) if pairs_ else 1.0
    scale = max(1.0, ratio)
    n_off_a = M["offered_deals"]
    q_skip = (1 / SKIP_B_MOD) * sum(1 for (k, d), e in E.items() if e["offered"] and not e["buy"]
                                       and e["blinds"] >= SKIP_MIN_BLINDS) / n_off_a
    inp = {"c": ca["c"] * scale, "c0": ca["c0"] * scale, "t": float(np.mean(list(secs["stageA_treatment.txt"].values()))),
           "u": float(np.mean(list(secs["stageA_skip.txt"].values()))), "q_buy": len(treat) / n_off_a,
           "q_skip": q_skip, "f": max(F_MIN, M["wall_factor"] or 0.0), "rerun_ratio": ratio,
           "archive": {k: v for k, v in ca.items() if k != "by"}}
    nz = n_sized(M["s_A"])
    L2 = f1_list_any(a.list2) if a.list2 else None
    two_ok = None
    if a.amendment:
        am = r29.logged_doc(a.amendment, a.amendment_sha256, "7.6 (ii) amendment")
        two_ok = bool(am.get("checks_pass")) and am.get("N_off") == nz["N_sized"]
    cls = classify(nz, inp, f1_list(F1_B), L2, two_ok)
    S1 = {str(k): {"R_c": M["R_c"][k], "half": F4_PRED[k] / 2, "fired": M["R_c"][k] < F4_PRED[k] / 2 or
                   M["R_c"][k] == 0} for k in COPIES}
    rules = {"S1": any(v["fired"] for v in S1.values()), "S2": M["H_A"]["upper"] < 0,
             "S3": float(a.active_hours) > S3_HOURS or cls["region"] == "stop"}
    go = not any(rules.values()) and cls["region"] in rsp.ROUND30_REGIONS
    n_off = cls.get("N_off")
    rep.update({"measures": M, "stop_rules": {"S1": S1, "S2": {"upper": M["H_A"]["upper"]},
                                              "S3": {"active_hours": float(a.active_hours), "region": cls}}})
    write_doc(a.out, rep)
    sz = {"tool": rsp.ROUND30_SIZING_TOOL, "status": PASS, "go": go, "build_head": a.build_head,
          "stop_rules": rules, "region": cls["region"], "N_off": n_off, "classification": cls, **nz,
          "inputs": inp, "R_c": {str(k): v for k, v in M["R_c"].items()},
          "exposure_floor": {str(k): exposure_floor(M["R_c"][k], n_off, n_off_a) for k in COPIES} if n_off else None,
          "readout_sha256": sha256_file(r29.resolve(a.out)),
          **({"amendment_sha256": a.amendment_sha256} if a.amendment else {})}
    write_doc(a.sizing_out, sz)
    print(json.dumps({"status": status, "stop_rules": rules, "region": cls["region"], "N_off": n_off, "go": go}))
    return 0


def f1_list_any(path) -> dict[tuple[int, int], str]:
    """An F1 list without a pin (the second block's, bound by the dated amendment's hash instead)."""
    out = {}
    for r in csv.DictReader(open(path), delimiter="\t"):
        if r["engine"] != r["replica"]:
            raise Refused(f"{path}: engine and replica disagree at deal {r['deal']} Ante {r['ante']}")
        out[(int(r["deal"]), int(r["ante"]))] = r["engine"]
    return out
