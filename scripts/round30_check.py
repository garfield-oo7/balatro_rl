"""Round 30 (notes/decisions/rust_port/round30_plan.md v4, frozen, sha256 8484b832, as amended by A1, sha256 33b514f4):
rule DC (dc_rule.py), arm LHF2RR78DCAOa4 against its control LHF2RR78AOa4 on the fixed shop13c finals (+ov2). The
reference world and lists, the smoke, Stage A's evidence gates, measures, stop rules and sizing record, Stage B's
schedule, lists, chunk checks and readout, the panel's validity gate, and the gate receipts rust_shop_panel's Round 30
route needs. Plays nothing, never calls git, not on the play path. Built on round29_check.

    round30_check.py lists       --out-dir DIR [--archive DIR]          (pairs.tsv, smoke and Stage A lists)
    round30_check.py smoke       --list FILE [..] --treatment OUT [..] --linux OUT [..] --crash-dir DIR [..]
                                 [--extension-admission RECEIPT] --build-head SHA --out SMOKE.json [--archive DIR]
    round30_check.py stage-a     --treatment OUT [..] --skip OUT [..] --rerun OUT [..] --build-head SHA
                                 --out READOUT.json --sizing-out SIZING.json --wall-seconds S --active-hours H
                                 --smoke-receipt FILE --timing FILE --timing-sha256 SHA --status FILE
                                 --status-sha256 SHA [--archive DIR]          (A2: the launcher's timing and status)
    round30_check.py sizing      --pending FILE --pending-sha256 SHA --amendment FILE --amendment-sha256 SHA
                                 --list2 F1.tsv --build-head SHA --out SIZING.json     (7.6 (ii) only)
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
import rust_shop_panel as rsp  # noqa: E402
from round30_schedule import (F1_B, F1_SPENT, chunk_rows, exact_m, f1_list, hours, offered,  # noqa: E402,F401
                              offered_list, schedule_blocks, schedule_failures, screen_deals)
import round30_schedule as rs30  # noqa: E402

CTRL, TREAT, R29_CTRL = "LHF2RR78AOa4", "LHF2RR78DCAOa4", "LH2RR78AOa4"
COPIES = (1, 2, 3)
SPENT = range(980_000, 981_000)
BLOCK_B, BLOCK_2 = rs30.BLOCK_B, rs30.BLOCK_2
PANEL = range(100_000, 100_300)
ARCHIVE = Path("~/personal_projects/balatro_rl/archive/round29/out").expanduser()
R30 = ROOT / "notes" / "decisions" / "rust_port" / "round30"
PAIRS_CSV = ROOT / "data" / "round29_lhf_980000" / "pairs.csv"
PAIRS_CSV_SHA = "3dd18b896bdea2e4253a5b5f4c574381485676934ff31686971e89f23af732a2"
PAIRS_TSV = R30 / "stageA" / "pairs.tsv"
LIST_DIR = R30 / "lists"
DC, LISTED = dcr.DC, dcr.LISTED
REROLL_AT = 20                                          # F4's reroll definition (entry_dollars at the Ante 8 Boss)
SMOKE_RR, SMOKE_BUY, SMOKE_OFF, SMOKE_EXT = 3, 3, 2, 2
RERUN_EACH, SKIP_A_EACH, SKIP_MIN_BLINDS = 4, 10, 15
WIN_BLINDS = 24
SELECT_BLIND = 2
Refused = r29.Refused
h, agent, copy_of, list_text, parse_list, keyset = rc.h, rc.agent, rc.copy_of, rc.list_text, rc.parse_list, rc.keyset
canonical, _i = r29.canonical, r29._i  # noqa: SLF001


# ------------------------------------------------------------------------------------------------ inputs
sha256_file = rs30.sha256_file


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


def entry_predicate(e: dict, owned: bool = False) -> "dcr.Purchase":
    """dc_rule.qualifies (3.1) on one live visit-entry row: its voucher slot (key, legal), its dollars_in."""
    return dcr.qualifies([(x[0], bool(x[3])) for x in e["vouchers"]], int(e["dollars_in"]), owned)


def purchase_live(game: dict) -> tuple[int, int, int] | None:
    """The first qualifying visit entry (ante, visit, pre-action step) from a game's live `dc_entries` (5.1, Stage B;
    a control game owns nothing). An eligibility-gate failure before it raises Refused (3.1: never an ordinary
    non-qualified pair); `entry_failures` gates it, and the reconciled entries, before any list is derived."""
    for e in game.get("dc_entries", []):
        p = entry_predicate(e)
        if p.gate_failure:
            raise Refused(f"deal {game['row']['seed']} visit {e.get('visit')}: an eligibility-gate failure (3.1)")
        if p.qualifies:
            return int(e["ante"]), int(e["visit"]), int(e["step"])
    return None


def entry_failures(lab: str, game: dict) -> list[str]:
    """Review r1 finding 1, every Round 30 game: the visit-entry rows are the game's visits, one per recorded visit in
    order (visit number, ante and dollars_in equal `row.visits`), each at its pre-action step, which is a shop step of
    the executed stream right after a round_eval step, and those steps are exactly the stream's cash-out-to-shop
    transitions; and no entry before the game owns Director's Cut (the treatment's purchase entry included) is an
    eligibility-gate failure (3.1)."""
    r, es, ex = game["row"], game.get("dc_entries", []), game.get("dc_exec", [])
    visits = r.get("visits") if isinstance(r.get("visits"), list) else []
    bad = []
    try:
        if not (len(es) == len(visits) == int(r["shop_visits"])):
            bad.append(f"{lab}: {len(es)} entry rows for {len(visits)} recorded visits ({r['shop_visits']} shop visits)")
        for i, (e, v) in enumerate(zip(es, visits), 1):
            if (_i(e.get("visit")), _i(e.get("ante")), _i(e.get("dollars_in"))) != (i, int(v["ante"]),
                                                                                    int(v["dollars_in"])):
                bad.append(f"{lab}: entry row {i} (visit {e.get('visit')}, Ante {e.get('ante')}, ${e.get('dollars_in')}) "
                           f"is not visit {i} (Ante {v['ante']}, ${v['dollars_in']})")
        phase = {_i(x.get("step")): x.get("phase") for x in ex}
        moves = [st for st in sorted(phase) if phase[st] == "shop" and phase.get(st - 1) == "round_eval"]
        if [_i(e.get("step")) for e in es] != moves:
            bad.append(f"{lab}: entry steps {[e.get('step') for e in es]} are not the executed stream's first shop "
                       f"steps after a cash-out {moves}")
        buy = (r.get("dc") or {}).get("buy_step") if (r.get("dc") or {}).get("bought") else None
        for e in es:
            if entry_predicate(e).gate_failure:
                bad.append(f"{lab}: visit {e.get('visit')}: Director's Cut in the slot with ${e.get('dollars_in')} and "
                           f"its redeem index masked (an eligibility-gate failure, 3.1)")
            if buy is not None and _i(e.get("step")) >= buy:
                break
    except (KeyError, TypeError, ValueError, IndexError) as x:
        bad = [f"{lab}: malformed entry rows ({x!r})"]
    return bad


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


def gate_lines(gates: dict, redact: bool = False) -> list[str]:
    """The console's gate lines; `redact` (the per-chunk interim commands, 8.8 no interim looks): each failure reduced
    to its game key or gate prefix (Round 28's rule), the details kept for the invalid-evidence review."""
    out = []
    for g in GATES:
        xs = sorted({r28._redact(x) for x in gates[g]}) if redact else gates[g]  # noqa: SLF001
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


def boss_list_of(d: int) -> list[str]:
    """The no-play boss list of deal `d` (Ante 1-8): the committed list for 983000-985999, else computed. The held
    block 953000-955999 has no default: only the dated amendment's committed list (`b_context`) is read there."""
    import boss_list as bl
    if int(d) in BLOCK_2:
        raise Refused(f"deal {d}: the second block's boss list is read only from the dated 7.6 (ii) amendment")
    return bl.cached(d)


def boss_list_key(d: int, ante: int = 8) -> str | None:
    """The no-play boss list's Ante `ante` entry of deal `d` (`boss_list_of`)."""
    return boss_list_of(d)[ante - 1]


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
    ex21 = [e for e in game.get("dc_exec", []) if _i(e.get("type")) == dcr.REROLL_BOSS]   # labelled or not
    reds = exec_redemptions(game)
    if game["arm"] == CTRL:
        if ex_dc or log or dc["bought"] or dc["rerolled"]:
            bad.append(f"{lab}: DC steps, events or counters in the control")
        if ex21:
            bad.append(f"{lab}: an executed RerollBoss in the control at steps {[e.get('step') for e in ex21]}")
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
    b8 = ante8_boss(game)
    if [(_i(e.get("step")), e.get("rule"), _i(e.get("scripted")), e.get("phase")) for e in ex21] != \
            [(_i(x.get("step")), dcr.RULE, 1, "blind_select") for x in rolls]:
        bad.append(f"{lab}: executed RerollBoss steps {[(e.get('step'), e.get('rule')) for e in ex21]} are not the one "
                   f"scripted DC reroll {[x.get('step') for x in rolls]} (rule DC, scripted, at blind select)")
    for x in rolls:
        step = _i(x.get("step"), -1)
        if not dc["bought"] or not buys or step <= _i(buys[0].get("step"), step):
            bad.append(f"{lab}: the reroll at step {x.get('step')} does not follow a valid DC purchase")
        if x.get("engine_flag") != 1:
            bad.append(f"{lab}: the reroll at step {x.get('step')} was sent without a true engine flag "
                       f"({x.get('engine_flag')!r}, A1.1)")
        rows = boss_select_rows(game, step, b8)
        if b8 is None or not rows or [_i(e.get("step")) for e in rows] != list(range(step, _i(b8.get("entry_step"), -1))) or \
                any(e.get("phase") != "blind_select" for e in rows) or _i(rows[-1].get("type")) != SELECT_BLIND:
            bad.append(f"{lab}: the reroll at step {x.get('step')} is not in the Ante 8 Boss's select interval (rows "
                       f"{[(e.get('step'), e.get('phase'), e.get('type')) for e in rows]} before the Boss entry)")
        if (dc.get("reroll_step"), dc.get("boss_returned"), dc.get("reroll_dollars_before"),
                dc.get("reroll_dollars_after")) != (x.get("step"), x.get("boss_returned"), x.get("dollars_before"),
                                                    x.get("dollars_after")) or \
                b8 is None or not step < _i(b8.get("entry_step"), -1) or \
                (quiet_select(game, step, b8) and _i(b8.get("entry_dollars"), -1) != _i(x.get("dollars_after"), -2)):
            bad.append(f"{lab}: the dc block, the reroll event (step {x.get('step')}) and the Ante 8 Boss row (entry "
                       f"{None if b8 is None else (b8.get('entry_step'), b8.get('entry_dollars'))}) do not reconcile")
        normal = normal_target(str(x.get("boss_returned")))
        if b8 is None or float(b8.get("target", -1)) != normal or float(x.get("target_want", -2)) != normal:
            bad.append(f"{lab}: the replacement {x.get('boss_returned')}'s target is not its normal {normal}")
        ok = (b8 is not None and x.get("boss_original") == list_key(d) and x.get("boss_returned") == b8["blind_key"]
              and x.get("boss_returned") != x.get("boss_original") and float(b8.get("target", -1)) ==
              float(x.get("target_want", -2)) and x.get("dollars_after") == _i(x.get("dollars_before"), 0) - dcr.PRICE
              and x.get("boss_rerolled") == 1 and x.get("boss_original") in LISTED
              and dc["boss_original"] == x.get("boss_original") and dc["boss_selected"] == b8["blind_key"]
              and all(x.get(k) == [] for k in ("d6", "d7b_compat", "counters", "d7b_fixed")))
        d4 = [e for e in log if e.get("kind") == "reroll_d4"]
        if not (ok and len(d4) == 1 and all(d4[0].get(k) == 1 for k in ("d4_select", "d4_hand", "d4_row")) and
                d4[0].get("boss_selected_live") == b8["blind_key"]):
            bad.append(f"{lab}: the reroll is not a verified substitution (original {x.get('boss_original')}, list "
                       f"{list_key(d)}, returned {x.get('boss_returned')}, selected "
                       f"{None if b8 is None else b8.get('blind_key')}, D4 {d4})")
    if not rolls and dc["boss_original"] != dc["boss_selected"]:
        bad.append(f"{lab}: original {dc['boss_original']} != selected {dc['boss_selected']} without a reroll")
    bad += precheck_failures(lab, dc, log, b8, game)
    return bad


def boss_select_rows(game: dict, step: int, b8: dict | None) -> list[dict]:
    """The executed rows from `step` up to the Ante 8 Boss row's entry (the recorder's entry step counts the
    SelectBlind step, so the last row is SelectBlind)."""
    end = -1 if b8 is None else _i(b8.get("entry_step"), -1)
    return [e for e in game.get("dc_exec", []) if step <= _i(e.get("step"), -1) < end]


def quiet_select(game: dict, step: int, b8: dict) -> bool:
    """Only SelectBlind (and the DC reroll) ran from the pre-check step to the Ante 8 Boss entry, so the cash recorded
    at the pre-check is the Boss row's entry cash. Selling a joker or a consumable and using a consumable are legal at
    blind select too (jackdaw-env mask.rs:157-169) and change the cash; then the cash is not compared."""
    return all(_i(e.get("type")) == SELECT_BLIND or (_i(e.get("type")) == dcr.REROLL_BOSS and e.get("rule") == dcr.RULE)
               for e in boss_select_rows(game, step, b8))


def precheck_failures(lab: str, dc: dict, log: list[dict], b8: dict | None, game: dict) -> list[str]:
    """Review r1 finding 2 (3.2): the once-per-game pre-check record of a bought game that reached the Ante 8 Boss
    after its purchase, before that Boss row; its boss shown agrees with the recorder's Boss row, and its cash too when
    nothing but SelectBlind ran in between (`quiet_select`); its `due`
    flag is the 3.2 predicate recomputed from them (listed boss, $10 or more; owned, first check); a due reroll was
    made. No pre-check record without a purchase."""
    xs = [e for e in log if e.get("kind") in ("boss_select", "reroll")]
    if not dc["bought"]:
        return [f"{lab}: an Ante 8 Boss pre-check record without a DC purchase"] if xs else []
    if len(xs) > 1:
        return [f"{lab}: {len(xs)} Ante 8 Boss pre-check records (once per game)"]
    if b8 is None or _i(dc.get("buy_step"), 0) >= _i(b8.get("entry_step"), 0):
        return []
    if not xs or _i(xs[0].get("step"), 1 << 30) >= _i(b8.get("entry_step"), 0):
        return [f"{lab}: a bought game reached the Ante 8 Boss (entry step {b8.get('entry_step')}) without the 3.2 "
                f"pre-check record"]
    x, bad = xs[0], []
    shown, cash = x.get("boss_original"), _i(x.get("dollars_before"), -1)
    due = shown in LISTED and cash - dcr.PRICE >= 0
    if x["kind"] == "boss_select" and (shown != b8.get("blind_key") or (quiet_select(game, _i(x.get("step")), b8) and
                                                                       cash != _i(b8.get("entry_dollars"), -2))):
        bad.append(f"{lab}: the pre-check record ({shown}, ${cash}) is not the Ante 8 Boss row "
                   f"({b8.get('blind_key')}, ${b8.get('entry_dollars')})")
    if int(due) != _i(x.get("due"), -1):
        bad.append(f"{lab}: the pre-check's due flag {x.get('due')} is not the 3.2 predicate on {shown}, ${cash}")
    if due and x["kind"] != "reroll":
        bad.append(f"{lab}: a reroll was due at the Ante 8 Boss ({shown}, ${cash}) and none was made")
    return bad


def normal_target(key: str, ante: int = 8) -> float:
    """The blind's normal target on the Red Deck, White Stake (scaling 1, ante scaling 1): the ante's base amount x the
    blind's mult (rust_shop_state.blind_chips, the engine's table)."""
    import rust_shop_state as rs3
    return float(rs3.blind_chips(key, ante))


def target_failures(lab: str, game: dict) -> list[str]:
    """Section 6 (review r1 finding 2), both arms: a win ends on a beaten Ante 8 Boss row at that boss's normal
    target, computed from its key."""
    if not _i(game["row"].get("won"), 0):
        return []
    b8 = ante8_boss(game)
    if b8 is None or b8.get("outcome") != "beaten" or float(b8.get("target", -1)) != normal_target(str(b8["blind_key"])):
        return [f"{lab}: a win whose Ante 8 Boss row {None if b8 is None else (b8.get('blind_key'), b8.get('target'))} "
                f"is not beaten at its normal target"]
    return []


EXIT_RULES = ("AO", "RR", "RAO")                      # rules that step at a shop exit after the network chose NextRound


def diag_reconciliation(games: dict) -> dict:
    """Review r1 should-fix (3.4 diagnostic coverage, report only): per bought treatment game, the diagnostic's
    per-decision steps against the network decisions after S* (unscripted executed rows; the frozen arms have no pack,
    voucher or scripted-shop route). A decision's step is its executed row's step less the exit-rule steps (AO, RR,
    R's swaps) stepped between the decision and its action. Returns the games checked and those that differ."""
    off = []
    n = 0
    for (k, d), g in sorted(games.items()):
        dc = g["row"].get("dc") or {}
        if not dc.get("bought"):
            continue
        n += 1
        ex, want = g.get("dc_exec", []), []
        for i, e in enumerate(ex):
            if _i(e.get("scripted"), 0):
                continue
            j = i
            while j > 0 and _i(ex[j - 1].get("scripted"), 0) and ex[j - 1].get("rule") in EXIT_RULES:
                j -= 1
            if _i(e.get("step")) - (i - j) > _i(dc.get("buy_step")):
                want.append(_i(e.get("step")) - (i - j))
        if dc.get("diag_steps") != want or _i(dc.get("diag_decisions"), -1) != len(want):
            off.append([k, d])
    return {"games": n, "differ": off}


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
    elif not entry_predicate(entry).qualifies:
        bad.append(f"{lab}: the treatment's entry at S* does not satisfy the purchase predicate (3.1)")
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
    if archive:                     # the Round 29 archive carries no Round 30 stream: nothing to compare them with
        a2 = {**a2, **{s: b2.get(s, []) for s in (*R30_STREAMS, "dc_log")}}
    bad = r29.end_to_end_failures(lab, a2, b2, archive)
    if not archive:
        live_lhf_fields(lab, a, b, bad)
        for s in R30_STREAMS:
            _same(lab, f"{s} rows", a.get(s, []), b.get(s, []), bad)
        if (a["row"].get("dc") or {}).get("bought") or (b["row"].get("dc") or {}).get("bought"):
            bad.append(f"{lab}: a purchase in an end-to-end pair")
    elif (b["row"].get("dc") or {}).get("bought"):
        bad.append(f"{lab}: a purchase in an end-to-end pair")
    return bad


def live_lhf_fields(lab: str, a: dict, b: dict, bad: list[str]) -> None:
    """Review r1 should-fix: two live games (Mac vs Linux, skip and screen checks) compare the LHF summary fields too;
    Round 29's normalization strips them only for archive fills."""
    _same(lab, "LHF row fields", [a["row"].get(k) for k in r29.LHF_FIELDS], [b["row"].get(k) for k in r29.LHF_FIELDS],
          bad)


def machine_failures(lab: str, a: dict, b: dict) -> list[str]:
    """7.1: the Mac and Linux copies of one treatment game equal on the row (the dc block and dc_steps included) and
    every stream (the declared ones, the Round 30 streams and dc_log), timing removed; purchases and rerolls allowed."""
    a2, b2 = ({**g, "row": {k: v for k, v in g["row"].items() if k not in ("dc", "dc_steps")}} for g in (a, b))
    bad = r29.end_to_end_failures(lab, a2, b2, False)
    live_lhf_fields(lab, a, b, bad)
    _same(lab, "dc block and dc_steps", [a["row"].get("dc"), a["row"].get("dc_steps")],
          [b["row"].get("dc"), b["row"].get("dc_steps")], bad)
    for s in (*R30_STREAMS, "dc_log"):
        _same(lab, f"{s} rows", a.get(s, []), b.get(s, []), bad)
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
    import blind_recorder as br
    import public_view as pv
    bad, deps = [], set()
    dc_sha = sha256_file(ROOT / "scripts" / "dc_rule.py")
    recorder = hashlib.sha256(json.dumps(br.CONFIG, sort_keys=True).encode()).hexdigest()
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
        if code.get("dc_rule_sha256") != dc_sha or code.get("v2_digest") != pv.digest() or \
                code.get("recorder") != recorder:
            bad.append(f"{lab}: manifest code digests {code} are not this checker's dc_rule, recorder and obs v2")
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
            gates["accounting"] += accounting_failures(lab, g, k, d) + rsp.round29_hand_step_failures(lab, g) + \
                target_failures(lab, g)
            gates["honesty"] += honesty_failures(lab, g)
            gates["dc"] += entry_failures(lab, g) + dc_failures(lab, g, d, list_key)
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


def crash_failures(dirs, outs: list[dict]) -> list[str]:
    """A1.6 (review r1 finding 6): every smoke out names its own crash-dir marker (`crash_marker_sha256`, written by
    rust_shop_panel.round30_crash_marker at launch), distinct across outs; every given dir holds exactly one launched
    out's marker and no other file (no capture); one dir per out."""
    bad, marks, seen = [], {}, {}
    for o in outs:
        m = (o["manifest"].get("crash_marker_sha256") or "")
        if not m:
            bad.append(f"{o['path']}: launched without its own BALATRO_CRASH_DIR marker (A1.6)")
        elif m in marks:
            bad.append(f"{o['path']} and {marks[m]} name the same crash dir")
        else:
            marks[m] = o["path"]
    for d in dirs or []:
        p = Path(d)
        if not p.is_dir():
            bad.append(f"crash dir {d} is missing")
            continue
        files = sorted(x.name for x in p.iterdir())
        if files != [rsp.ROUND30_CRASH_MARKER]:
            bad.append(f"crash dir {d} holds {[x for x in files if x != rsp.ROUND30_CRASH_MARKER][:3] or 'no marker'}")
            continue
        m = sha256_file(p / rsp.ROUND30_CRASH_MARKER)
        if m not in marks:
            bad.append(f"crash dir {d} is not the dir any given out launched with")
        elif m in seen:
            bad.append(f"crash dirs {seen[m]} and {d} are the same run's")
        else:
            seen[m] = d
    if missing := sorted(marks[m] for m in set(marks) - set(seen)):
        bad.append(f"no crash dir given for {missing}")
    return bad


def extension_failures(path, head: str, init_outs: list[dict], ext_outs: list[dict]) -> list[str]:
    """Review r1 finding 6 (as round29_check.extension_admission_failures): extension outs count only with the PASS
    smoke-extension receipt at the build head binding the frozen smoke and extension lists and exactly the initial
    outs' results, named (its sha256) by every extension out's manifest."""
    if not path:
        return ["the ranked extension was played without its smoke-extension receipt (--extension-admission)"]
    try:
        raw = r29.resolve(path).read_bytes()
        doc, sha = json.loads(raw), hashlib.sha256(raw).hexdigest()
    except (OSError, ValueError) as e:
        return [f"extension receipt {path}: unreadable ({e})"]
    names, b = rsp.ROUND30_LISTS["smoke"], doc.get("binds") or {}
    want = {"list_sha256": names["smoke.txt"], "extension_sha256": names["smoke_ext.txt"],
            "initial_results": sorted(o["sha256"] for o in init_outs)}
    bad = []
    if doc.get("tool") != rsp.ROUND30_RECEIPT_TOOL or doc.get("gate") != "smoke-extension" or \
            doc.get("status") != PASS or doc.get("build_head") != head or any(b.get(k) != v for k, v in want.items()):
        bad.append(f"extension receipt {path}: not a PASS smoke-extension receipt at {head} for these initial outs "
                   f"(differs in {sorted(k for k, v in want.items() if b.get(k) != v)})")
    bad += [f"{o['path']}: the extension out launched with receipt "
            f"{(o['manifest'].get('inputs') or {}).get('receipt_sha256')!r}, not {sha[:16]}"
            for o in ext_outs if (o["manifest"].get("inputs") or {}).get("receipt_sha256") != sha]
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
                gates["end_to_end"] += machine_failures(f"{lab} (Mac vs Linux)", t, gl[key])
    gates["dc"] += crash_failures(a.crash_dir, mac + lin) + [f"copy {k} deal {d}: D7b other differences {x}"
                                                            for k, d, x in d7b_other(gm) + d7b_other(gl)]
    listed = lambda o: (o["manifest"].get("deals") or {}).get("file_sha256")  # noqa: E731
    init = [o for o in mac + lin if listed(o) == names["smoke.txt"]]
    extn = [o for o in mac + lin if listed(o) == names["smoke_ext.txt"]]
    gates["complete"] += [f"{o['path']}: an initial-list out launched with a receipt" for o in init
                          if (o["manifest"].get("inputs") or {}).get("receipt_sha256")]
    if {r29.out_platform(o) for o in init} != {"mac", "linux"}:
        gates["complete"].append("the initial smoke list needs its Mac and its Linux outs")
    if extn:
        gates["complete"] += extension_failures(a.extension_admission, a.build_head, init, extn)
    elif a.extension_admission:
        gates["complete"].append("an extension receipt without extension outs")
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
           "diagnostic_reconciliation": diag_reconciliation(gm),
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
                                                           "initial_results": sorted(o["sha256"] for o in mac + lin)},
                  mac + lin, rep["inputs"])
    return 0


# ------------------------------------------------------------------------------------------------ Stage A (7.2-7.6)
F4_PRED = {1: 13, 2: 13, 3: 25}                         # F4's predicted rerolls per copy on these deals (S1)
S3_HOURS, LAUNCH_HOURS, COUNCIL_HOURS = 4.0, 16.0, 30.0
G_F4 = 0.003955527192395819                            # F4's unrounded gate in win-rate units (7.6)
P0 = 1220 / 3000                                       # the fresh block's offer share
DELTA = min(0.005, G_F4) / P0
S_MARGIN, N_COEF, F_MIN, WORKERS = 1.10, 7.85, 1.42, rs30.WORKERS
N_STEP, N_MIN, N_LAUNCH, N_MAX = rsp.ROUND30_N_STEP, rsp.ROUND30_N_MIN, rsp.ROUND30_N_LAUNCH, rsp.ROUND30_N_MAX
SKIP_B_MOD, SCREEN_MOD, SCREEN_FLOOR = 10, rs30.SCREEN_MOD, rs30.SCREEN_FLOOR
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


def gains_losses(ref: dict, world: dict, keys) -> dict:
    """8.7-8.8 (review r1 finding 7): paired win gains and losses per copy, split by whether the treatment rerolled
    (`rerolled`) or kept the original boss (`kept`, zero-filled pairs included)."""
    out = {side: {str(k): {"gained": 0, "lost": 0} for k in COPIES} for side in ("rerolled", "kept")}
    for key in keys:
        t, c = world[key], ref[key]
        diff = int(t["row"]["won"]) - int(c["row"]["won"])
        if diff:
            side = "rerolled" if (t["row"].get("dc") or {}).get("rerolled") else "kept"
            out[side][str(key[0])]["gained" if diff > 0 else "lost"] += 1
    return out


def mechanism(ctrl: dict, treat: dict, deals, list_of=None) -> dict:
    """The mechanism tables over every pair of `deals` (unplayed treatment pairs zero-filled with the control game):
    wins by original and selected Ante 8 boss and arm, gains and losses split by reroll, and (with `list_of`) the
    boss-list agreement with verified substitutions, counted per copy."""
    keys = [(k, d) for d in deals for k in COPIES]
    world = {key: treat.get(key, ctrl[key]) for key in keys}
    out = {"by_boss": boss_table(ctrl, world, keys), "gains_losses": gains_losses(ctrl, world, keys)}
    if list_of is not None:
        out["boss_list_agreement"] = {"control": boss_agreement({x: ctrl[x] for x in keys}, list_of),
                                      "treatment": boss_agreement(world, list_of)}
    return out


def purchase_cost(ref: dict, treat: dict) -> dict:
    """7.4: cash at the Ante 8 Boss entry by arm in buyer games; interest after the purchase and interest lost against
    the control (each arm's per-visit interest over the visits after the buy visit); RR's evaluations, rerolls and
    executed swaps (rr_track rows) from the purchase step by arm (the control's firing at S* included); the share of
    buyer games whose blinds or win differ."""
    buyers = [key for key, t in treat.items() if (t["row"].get("dc") or {}).get("bought")]
    cash = {"control": [], "treatment": []}
    rr = {arm: {"evaluations": 0, "rerolls": 0, "swaps": 0} for arm in ("control", "treatment")}
    diff, lost, after = 0, 0, 0
    for key in buyers:
        t, c = treat[key], ref[key]
        cut, visit = s_star(t), int(t["row"]["dc"]["buy_visit"])
        ints = {arm: [int(x) for x in str(g["row"].get("interest") or "").split()] for arm, g in (("control", c),
                                                                                                    ("treatment", t))}
        lost += sum(ints["control"][visit:]) - sum(ints["treatment"][visit:])
        after += sum(ints["treatment"][visit:])
        for arm, g in (("control", c), ("treatment", t)):
            b8 = ante8_boss(g)
            if b8 is not None and b8.get("entry_dollars") is not None:
                cash[arm].append(float(b8["entry_dollars"]))
            # RR stamps a firing's first step on every row (replacement_rule.fire_rr): a control firing that starts at
            # its first decision of the buy visit (S*, where the treatment redeems) counts; the treatment's start after
            lo = cut if arm == "control" else cut + 1
            late = [x for x in g.get("rr_log", []) if _i(x.get("step"), -1) >= lo]
            rr[arm]["evaluations"] += sum(1 for x in late if x.get("kind") == "eval")
            rr[arm]["rerolls"] += sum(1 for x in late if x.get("kind") == "reroll")
            rr[arm]["swaps"] += sum(1 for x in g.get("rr_track", []) if _i(x.get("step"), -1) >= lo)
        diff += int((int(t["row"]["blinds"]), int(t["row"]["won"])) != (int(c["row"]["blinds"]), int(c["row"]["won"])))
    return {"buyers": len(buyers), "ante8_entry_cash": {k: r29.q(v) for k, v in cash.items()},
            "interest_after_purchase": after,
            "interest_lost": {"total": lost, "per_buyer": lost / len(buyers) if buyers else None},
            "rr_after_purchase": rr, "share_differ": diff / len(buyers) if buyers else None}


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
                    **mechanism(W, treat, deals)},
            "s_A": float(np.std(s_off, ddof=1)), "offered_deals": len(off),
            "summed_distribution": {str(v): int((summed == v).sum()) for v in range(-3, 4)},
            "nonzero_deals": int((summed != 0).sum()), "purchase_cost": purchase_cost(W, treat),
            "timing": {s: r29.q(list(v.values())) for s, v in secs.items()},
            "wall_seconds": wall, "wall_factor": wall * WORKERS / tot if tot else None,
            "obs_bit_change_rate": {str(k): (c / n if n else None) for k, (c, n) in diag.items()},
            "diagnostic_reconciliation": diag_reconciliation(treat)}


def n_sized(s_a: float) -> dict:
    s_plan = S_MARGIN * s_a
    raw = math.ceil(N_COEF * s_plan ** 2 / DELTA ** 2 - 1e-9)
    return {"s_A": s_a, "s_plan": s_plan, "delta": DELTA, "n_raw": raw, "N_sized": max(N_MIN, -(-raw // N_STEP) * N_STEP)}


def classify(nz: dict, inp: dict, L1: dict, L2: dict | None, two_block_ok: bool | None) -> dict:
    """7.6's regions on exact M (Sol r3 B1): launch (N_sized <= 1,200 and T <= 16 h: N_off = max(N_sized, min(1,200,
    the largest multiple of 50 with T <= 16 h))), council (N_sized <= 2,440 and T <= 30 h; above 1,220 only after the
    two-block checks pass), else stop."""
    n = nz["N_sized"]
    out = {"N_sized": n, "M": None}
    if n > N_MAX:
        return {**out, "region": "stop", "reason": "N_sized above 2,440"}
    if n > rsp.ROUND30_BLOCK_OFFERED and not two_block_ok:
        return {**out, "region": "pending" if two_block_ok is None else "stop",
                "reason": "the two-block checks of 7.6 (ii) at N_off = N_sized" +
                          (" are not done" if two_block_ok is None else " failed")}
    m = out["M"] = exact_m(n, L1, L2 if n > rsp.ROUND30_BLOCK_OFFERED else None)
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


def sample_timings(outs: list[dict], arm: str, want: set, games: dict) -> tuple[dict, list[str]]:
    """One Stage A sample's per-game checkpoint seconds (review r1 finding 4: round29_check.ckpt_timings): exactly one
    positive finite line per expected (copy, deal), equal to the checked game's row and identity; a line for any other
    game fails. {(copy, arm, deal): seconds}, failures."""
    return r29.ckpt_timings([f for o in outs for f in o["ckpt"]], {(k, arm, d) for k, d in want},
                            {(k, arm, d): g for (k, d), g in games.items()}, True)


def archive_c(W: dict, prov: dict, E: dict, archive: Path) -> tuple[dict, list[str]]:
    """c and c0 (7.6): the mean per-game checkpoint seconds of the archived Mac LHF-world games on offered and on
    non-offered deals of 980000-980999. Each world game needs exactly one positive finite checkpoint line in the
    pinned archive, equal to the world game (round29_check.ckpt_timings; review r1 finding 4)."""
    import round28_check as r28_
    known = r28_.archive_list(archive.parent)
    files, plat_of = [], {}
    for f in sorted(archive.glob("B*_*/ckpt/*.jsonl*")):
        p = f.relative_to(archive.parent).as_posix()
        if known.get(p, known.get(f"./{p}")) != sha256_file(f):
            raise Refused(f"{f}: not the archive's recorded sha256")
        m = json.loads((f.parent.parent / "manifest.json").read_text())
        files.append(f)
        plat_of[f] = r29.c22.engine_platform(m.get("engine"))
    arm_of = {(k, d): CTRL if prov[(k, d)] == "played" else R29_CTRL for k, d in W}
    want = {(k, arm_of[(k, d)], d) for k, d in W}
    secs, bad = r29.ckpt_timings(files, want, {(k, arm_of[(k, d)], d): g for (k, d), g in W.items()}, False)
    where = collections.defaultdict(set)
    for f in files:
        for key in r29.ckpt_seconds([f]):
            if key in want:
                where[key].add(plat_of[f])
    off, non, by = [], [], {}
    for k, d in sorted(W):
        key = (k, arm_of[(k, d)], d)
        if key in secs and where[key] == {"mac"}:
            by[key] = secs[key]
            (off if E[(k, d)]["offered"] else non).append(secs[key])
    if not off or not non:
        bad.append("no archived Mac checkpoint seconds for c or c0")
    return {"c": float(np.mean(off)) if off else None, "c0": float(np.mean(non)) if non else None,
            "n_offered": len(off), "n_other": len(non), "by": by,
            "files_sha256": hashlib.sha256(json.dumps(sorted((str(f), sha256_file(f)) for f in files)).encode())
            .hexdigest()}, bad


def smoke_receipt_sha256(path, head: str) -> str:
    """Review r1 finding 6: the PASS smoke receipt of the frozen smoke list at the build head that every Stage A out
    launched with (its manifest's receipt_sha256, checked in arm_checks); its sha256 goes into the Stage A evidence."""
    p = r29.resolve(path)
    try:
        rsp.round30_receipt(str(p), sha256_file(p), "smoke", head, list_sha256=rsp.ROUND30_LISTS["smoke"]["smoke.txt"])
    except (SystemExit, OSError, ValueError) as e:
        raise Refused(f"--smoke-receipt {path}: {e}") from None
    return sha256_file(p)


def stage_a_inputs(a) -> tuple[float, float]:
    """Stage A's externally measured inputs (review r1 finding 4): the wall time finite and positive, the active hours
    finite and nonnegative; else Refused."""
    try:
        wall, act = float(a.wall_seconds), float(a.active_hours)
    except ValueError as e:
        raise Refused(f"--wall-seconds / --active-hours: {e}") from None
    if not (math.isfinite(wall) and wall > 0) or not (math.isfinite(act) and act >= 0):
        raise Refused(f"--wall-seconds {a.wall_seconds} must be finite and positive, --active-hours {a.active_hours} "
                      f"finite and nonnegative")
    return wall, act


# A2 (round30/amendment_A2.md): the launcher stopped the treatment job on battery for P seconds; the 12 games in flight
# carry P in their wall-clock checkpoint seconds, so it is subtracted from exactly those games before sizing.
A2_TIMING_SHA256 = "ce3f6ff897310af37219b4a26a751b451050f359bf4926973e847f319e6d15f9"
A2_STATUS_SHA256 = "bdbd75c255c58a6c6dc8519f05c23c0373dae48a25d5e0d760ad472df4651050"
A2_JOBS = ("stageA_treatment", "stageA_skip", "stageA_rerun")
A2_SPANNING = frozenset({(1, d) for d in (980170, 980266, 980485, 980708, 980776, 980844)} |
                        {(2, d) for d in (980012, 980067, 980162, 980243, 980350, 980433)})
A2_TREATMENT_GAMES = 533


def a2_pinned(path, given: str, pin: str, flag: str) -> tuple[bytes, str]:
    try:
        raw = r29.resolve(path).read_bytes()
    except OSError as e:
        raise Refused(f"A2: {flag} {path}: {e}") from None
    got = hashlib.sha256(raw).hexdigest()
    if not got == given == pin:
        raise Refused(f"A2: {flag} {path}: sha256 {got}, {flag}-sha256 {given}, A2 pins {pin}")
    return raw, got


def a2_epoch(ts: str) -> int:
    import datetime as dt
    return int(dt.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc).timestamp())


def a2_pause(a, wall: float, active: float) -> dict:
    """A2.1 (a) and (e) from the launcher's pinned timing and status files: P, the one treatment PAUSED/RESUMED pair
    strictly inside the treatment run and P apart within 2 s, no pause for skip or rerun, and the active wall (last end
    - first start - the paused total) equal to --wall-seconds, with --active-hours equal to its hours at the launcher's
    4 logged decimals. `active_hours` is that logged value from the pinned wall, not the supplied float."""
    timing, t_sha = a2_pinned(a.timing, a.timing_sha256, A2_TIMING_SHA256, "--timing")
    status, s_sha = a2_pinned(a.status, a.status_sha256, A2_STATUS_SHA256, "--status")
    rows = {}
    try:
        for line in timing.decode().splitlines():
            f = line.split()
            if f and (len(f) != 4 or f[0] in rows):
                raise ValueError(f"line {line!r}")
            if f:
                rows[f[0]] = tuple(int(x) for x in f[1:])
    except ValueError as e:
        raise Refused(f"A2 (a): --timing {e}") from None
    if sorted(rows) != sorted(A2_JOBS):
        raise Refused(f"A2 (a): --timing rows {sorted(rows)}, not {sorted(A2_JOBS)}")
    start, end, P = rows["stageA_treatment"]
    if P <= 0 or rows["stageA_skip"][2] != 0 or rows["stageA_rerun"][2] != 0:
        raise Refused(f"A2 (a): paused seconds treatment {P}, skip {rows['stageA_skip'][2]}, rerun "
                      f"{rows['stageA_rerun'][2]}; need treatment > 0, skip and rerun 0")
    marks = [x.split() for x in status.decode().splitlines() if {"PAUSED", "RESUMED"} & set(x.split())]
    kinds = sorted((f[1], f[2].rstrip(":")) for f in marks if len(f) >= 3)
    kinds += [("?", " ".join(f)) for f in marks if len(f) < 3]
    if kinds != [("PAUSED", "stageA_treatment"), ("RESUMED", "stageA_treatment")]:
        raise Refused(f"A2 (a): --status pause lines {kinds}, not one PAUSED and one RESUMED stageA_treatment")
    try:
        at = {f[1]: a2_epoch(f[0]) for f in marks}
    except ValueError as e:
        raise Refused(f"A2 (a): --status timestamp: {e}") from None
    if not (start < at["PAUSED"] < at["RESUMED"] < end and abs(at["RESUMED"] - at["PAUSED"] - P) <= 2):
        raise Refused(f"A2 (a): pause {at['PAUSED']}-{at['RESUMED']} not strictly inside the treatment run "
                      f"{start}-{end} and P = {P} apart within 2 s")
    raw_wall = max(r[1] for r in rows.values()) - min(r[0] for r in rows.values())
    act_wall = raw_wall - sum(r[2] for r in rows.values())
    hours = f"{act_wall / 3600:.4f}"                         # stageA.sh logs active_hours with printf %.4f
    if wall != act_wall or f"{active:.4f}" != hours:
        raise Refused(f"A2 (e): --wall-seconds {a.wall_seconds} / --active-hours {a.active_hours}: the timing file's "
                      f"active wall is {act_wall} s ({hours} h)")
    return {"timing_sha256": t_sha, "status_sha256": s_sha, "P": P, "paused_at": at["PAUSED"],
            "resumed_at": at["RESUMED"], "treatment_run": [start, end], "raw_wall": raw_wall, "active_wall": act_wall,
            "active_hours": float(hours)}


def a2_lines_over(outs: list[dict], P: int) -> list[tuple[int, int, str, float]]:
    """(copy, deal, part file name, seconds) of every checkpoint line in `outs` whose seconds exceed P."""
    import gzip
    out = []
    for f in (Path(f) for o in outs for f in o["ckpt"]):
        with (gzip.open if f.suffix == ".gz" else open)(f, "rt") as fh:
            for line in fh:
                d = json.loads(line) if line.strip() else {}
                s = d.get("seconds")
                if isinstance(s, (int, float)) and not isinstance(s, bool) and s > P:
                    out.append((r29.copy_of(f.name.split("+ov2_")[0] + "+ov2"), int(d["row"]["seed"]), f.name, s))
    return out


def a2_correct(pause: dict, sets: dict, secs: dict, treat_keys: set) -> tuple[dict, dict]:
    """A2.1 (b)-(d): the spanning treatment lines (seconds > P) are exactly A2_SPANNING, one per part file; skip and
    rerun have none; all 533 treatment timings are present, positive and finite; every other treatment game is under
    P / 2; each `seconds - P` is positive, finite and within the other games' range; their sum is at most 12 (P + 1).
    Returns the timings with the 12 corrected (the rest raw) and the A2.1 (f) log; any failure is Refused."""
    P = pause["P"]
    tname = "stageA_treatment.txt"
    raw = secs[tname]
    want = {(k, TREAT, d) for k, d in treat_keys}
    if set(raw) != want or len(want) != A2_TREATMENT_GAMES or \
            not all(math.isfinite(s) and s > 0 for s in raw.values()):
        raise Refused(f"A2 (c): {len(raw)} positive finite treatment timings for {len(want)} listed games, not all "
                      f"{A2_TREATMENT_GAMES}")
    over = a2_lines_over(sets[tname][0], P)
    if sorted((k, d) for k, d, _, _ in over) != sorted(A2_SPANNING) or len({f for *_, f, _ in over}) != len(over) or \
            any(raw.get((k, TREAT, d)) != s for k, d, _, s in over):
        raise Refused(f"A2 (b): treatment lines over P = {P}: {sorted((k, d, f) for k, d, f, _ in over)}; need exactly "
                      f"{sorted(A2_SPANNING)}, one per part file")
    if bad := [(k, d) for n in ("stageA_skip.txt", "stageA_rerun.txt") for k, d, _, _ in a2_lines_over(sets[n][0], P)]:
        raise Refused(f"A2 (b): skip or rerun lines over P = {P}: {bad}")
    others = [s for (k, _, d), s in raw.items() if (k, d) not in A2_SPANNING]
    fixed = {(k, d): raw[(k, TREAT, d)] - P for k, d in A2_SPANNING}
    lo, hi = min(others), max(others)
    if max(others) >= P / 2 or not all(math.isfinite(c) and c > 0 and lo <= c <= hi for c in fixed.values()) or \
            sum(fixed.values()) > len(A2_SPANNING) * (P + 1):
        raise Refused(f"A2 (c): other treatment games {lo}-{hi} s (need < P / 2 = {P / 2}); corrected spanning seconds "
                      f"{sorted(fixed.values())} must be positive, finite, within {lo}-{hi} and sum to at most "
                      f"{len(A2_SPANNING) * (P + 1)}")
    out = {**secs, tname: {key: (s - P if (key[0], key[2]) in A2_SPANNING else s) for key, s in raw.items()}}
    tot_raw, tot = (sum(sum(v.values()) for v in x.values()) for x in (secs, out))
    log = {**pause, "spanning": [{"copy": k, "deal": d, "raw": raw[(k, TREAT, d)], "corrected": fixed[(k, d)]}
                                 for k, d in sorted(A2_SPANNING)],
           "t_raw": float(np.mean(list(raw.values()))), "t_corrected": float(np.mean(list(out[tname].values()))),
           "summed_seconds_raw": tot_raw, "summed_seconds_corrected": tot,
           "wall_factor_raw": pause["raw_wall"] * WORKERS / tot_raw,
           "wall_factor_corrected": pause["active_wall"] * WORKERS / tot}
    return out, log


def cmd_stage_a(a) -> int:
    """7.2-7.6: the evidence gates on every Stage A game, then (valid evidence only) the A2 pause correction, the
    measures, stop rules and the sizing record, computed once. Launcher and CLI inputs are Refused before any gate; a
    frozen gate failure is INVALID EVIDENCE; an A2 correction check failure on valid evidence is Refused, unwritten."""
    for p in (a.out, a.sizing_out):
        if r29.resolve(p).exists():
            raise Refused(f"{p} exists: Stage A's readout is computed once")
    wall, active = stage_a_inputs(a)
    pause = a2_pause(a, wall, active)
    active = pause["active_hours"]
    smoke = smoke_receipt_sha256(a.smoke_receipt, a.build_head)
    L = f1_list()
    W, prov = world(Path(a.archive))
    E, bad = eligibility(W, L)
    if bad:
        raise Refused(f"{len(bad)} archived games break F1 validity 3")
    treat_l, skip_l, rerun_l = stage_a_lists(E, prov)
    names = frozen_lists("A")
    gates = new_gates()
    sets, secs = {}, {}
    for arg, name, lists, arm in ((a.treatment, "stageA_treatment.txt", treat_l, TREAT),
                                  (a.skip, "stageA_skip.txt", skip_l, TREAT),
                                  (a.rerun, "stageA_rerun.txt", rerun_l, CTRL)):
        outs = read_outs(arg)
        gates["complete"] += r29.list_binding_failures(outs, {names[name]: {k: lists[k] for k in COPIES}}, name)
        sets[name] = (outs, arm_checks(outs, arm, keyset(lists), a.build_head, "A", gates,
                                       inputs={"list_sha256": names[name], "receipt_sha256": smoke},
                                       platform=rsp.ROUND30_STAGE_A_MACHINE))
        secs[name], bad_t = sample_timings(outs, arm, keyset(lists), sets[name][1])
        gates["complete"] += bad_t
    ca, bad_c = archive_c(W, prov, E, Path(a.archive))         # c, c0 and the rerun ratio: checked inputs (7.6)
    gates["complete"] += bad_c
    arm_of = {(k, d): CTRL if prov[(k, d)] == "played" else R29_CTRL for k, d in W}
    ratio_pairs = [(ca["by"].get((k, arm_of[(k, d)], d)), secs["stageA_rerun.txt"].get((k, CTRL, d)))
                   for k, d in sorted(keyset(rerun_l))]
    if not any(o for o, _ in ratio_pairs) or any(n is None for _, n in ratio_pairs):
        gates["complete"].append("the control rerun's timing ratio needs every rerun game's timing and at least one "
                                 "archived Mac timing")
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
    timing_files = {str(f): sha256_file(f) for o in outs_all for f in o["ckpt"]}
    rep = {"tool": "round30_check stage-a", "status": status, "build_head": a.build_head,
           "gates": {g: len(v) for g, v in gates.items()}, "failures": {g: v[:50] for g, v in gates.items() if v},
           "inputs": {"lists": names, "outs": [o["sha256"] for o in outs_all], "timing_files": timing_files,
                      "archive_ckpt_sha256": ca["files_sha256"], "smoke_receipt_sha256": smoke}}
    if status != PASS:
        write_doc(a.out, rep)
        print("INVALID EVIDENCE: no Stage B; diagnosis to the council")
        return 1
    secs, a2 = a2_correct(pause, sets, secs, keyset(treat_l))   # frozen PASS only; before any write (A2.1 (g))
    rep["pause_correction"] = a2
    M = measures_a(W, treat, E, secs, wall)
    pairs_ = [(o, n) for o, n in ratio_pairs if o]          # the rerun games archived on the Mac (all present)
    ratio = sum(n for _, n in pairs_) / sum(o for o, _ in pairs_)
    scale = max(1.0, ratio)
    n_off_a = M["offered_deals"]
    q_skip = (1 / SKIP_B_MOD) * sum(1 for (k, d), e in E.items() if e["offered"] and not e["buy"]
                                       and e["blinds"] >= SKIP_MIN_BLINDS) / n_off_a
    inp = {"c": ca["c"] * scale, "c0": ca["c0"] * scale, "t": float(np.mean(list(secs["stageA_treatment.txt"].values()))),
           "u": float(np.mean(list(secs["stageA_skip.txt"].values()))), "q_buy": len(treat) / n_off_a,
           "q_skip": q_skip, "f": max(F_MIN, M["wall_factor"] or 0.0), "rerun_ratio": ratio,
           "rerun_ratio_games": len(pairs_), "archive": {k: v for k, v in ca.items() if k != "by"},
           "timing_files": timing_files}
    nz = n_sized(M["s_A"])
    cls = classify(nz, inp, f1_list(F1_B), None, None)
    raw_cls = classify(nz, {**inp, "t": a2["t_raw"]}, f1_list(F1_B), None, None)
    a2.update(f=inp["f"], raw_t_disclosure={"t": a2["t_raw"], "T": raw_cls.get("T"), "region": raw_cls["region"],
                                            "reason": raw_cls.get("reason"), "governs": False})
    S1 = {str(k): {"R_c": M["R_c"][k], "half": F4_PRED[k] / 2, "fired": M["R_c"][k] < F4_PRED[k] / 2 or
                   M["R_c"][k] == 0} for k in COPIES}
    rules = {"S1": any(v["fired"] for v in S1.values()), "S2": M["H_A"]["upper"] < 0,
             "S3": active > S3_HOURS or cls["region"] == "stop"}
    go = not any(rules.values()) and cls["region"] in rsp.ROUND30_REGIONS
    n_off = cls.get("N_off")
    rep.update({"measures": M, "stop_rules": {"S1": S1, "S2": {"upper": M["H_A"]["upper"]},
                                              "S3": {"active_hours": active, "region": cls}}})
    write_doc(a.out, rep)
    sz = {"tool": rsp.ROUND30_SIZING_TOOL, "status": PASS, "go": go, "build_head": a.build_head,
          "stop_rules": rules, "region": cls["region"], "N_off": n_off, "classification": cls, **nz,
          "inputs": inp, "R_c": {str(k): v for k, v in M["R_c"].items()},
          "exposure_floor": {str(k): exposure_floor(M["R_c"][k], n_off, n_off_a) for k in COPIES} if n_off else None,
          "readout_sha256": sha256_file(r29.resolve(a.out)), "offered_deals_A": n_off_a,
          "active_hours": active, "S2_upper": M["H_A"]["upper"], "pause_correction": a2}
    write_doc(a.sizing_out, sz)
    print(json.dumps({"status": status, "stop_rules": rules, "region": cls["region"], "N_off": n_off, "go": go}))
    return 0


def cmd_sizing(a) -> int:
    """7.6 (ii), the second step when Stage A's record is `pending` (1,220 < N_sized <= 2,440 with S1-S3 clear): the
    amendment binds the pending record's sha256 (`sizing_sha256`), N_off = N_sized and the second block's evidence
    (round30_schedule's module docstring); every block check is recomputed from that evidence, and a failed check
    records S3 and the stop region (review r1 finding 5); otherwise the schedule is classified on its exact M (council
    or stop). The final record binds the pending record and the amendment. Written once."""
    pend = r29.logged_doc(a.pending, a.pending_sha256, "pending sizing record")
    if pend.get("tool") != rsp.ROUND30_SIZING_TOOL or pend.get("region") != "pending" or \
            pend.get("build_head") != a.build_head or any((pend.get("stop_rules") or {}).values()):
        raise Refused(f"{a.pending}: not a pending sizing record at {a.build_head} with S1-S3 clear")
    am = r29.logged_doc(a.amendment, a.amendment_sha256, "7.6 (ii) amendment")
    n = pend["N_sized"]
    if am.get("tool") != rsp.ROUND30_AMENDMENT_TOOL or am.get("N_off") != n or \
            am.get("sizing_sha256") != a.pending_sha256 or am.get("f1_list_sha256") != sha256_file(Path(a.list2)):
        raise Refused(f"{a.amendment}: not the 7.6 (ii) amendment for N_off {n}, this pending record and this second "
                      f"F1 list")
    out = r29.resolve(a.out)
    if out.exists():
        raise Refused(f"{a.out} exists: the sizing record is written once")
    nz = {k: pend[k] for k in ("s_A", "s_plan", "delta", "n_raw", "N_sized")}
    L1 = f1_list(F1_B)
    failed, L2, _ = rs30.two_block_failures(am, n, pend["inputs"], L1,    # recomputed from the amendment's evidence
                                            r29.resolve(a.amendment).parent)
    cls = classify(nz, pend["inputs"], L1, L2, not failed)
    rules = {**pend["stop_rules"], "S3": cls["region"] == "stop"}
    n_off = cls.get("N_off")
    go = not any(rules.values()) and cls["region"] in rsp.ROUND30_REGIONS
    R = {int(k): v for k, v in pend["R_c"].items()}
    sz = {**pend, "go": go, "stop_rules": rules, "region": cls["region"], "N_off": n_off, "classification": cls,
          "exposure_floor": {str(k): exposure_floor(R[k], n_off, pend["offered_deals_A"]) for k in COPIES}
          if n_off else None, "pending_sizing_sha256": a.pending_sha256, "amendment_sha256": a.amendment_sha256,
          "two_block_failures": failed}
    write_doc(a.out, sz)
    print(json.dumps({"region": cls["region"], "N_off": n_off, "go": go, "M": cls.get("M"), "T": cls.get("T")}))
    return 0


# ------------------------------------------------------------------------------------------------ Stage B (8)
CHUNK_B = rs30.CHUNK_B
SIGN_FLIPS, FLIP_SEED = 100_000, 20261130
COUNTED, NOT_COUNTED = r29.COUNTED, r29.NOT_COUNTED
ROUTES = {HELPS: "LHF2RR78DCAOa4 becomes the next baseline; a descriptive 300-seed panel row on 100000-100299 (Mac)",
          HURTS: "the baseline stays LHF2RR78AOa4; the next lever goes to a choice-of-lever council",
          HARM: "the baseline stays LHF2RR78AOa4; the next lever goes to a choice-of-lever council",
          NMR: "the baseline stays LHF2RR78AOa4; the next lever goes to a choice-of-lever council",
          INVALID: "no route; diagnosis to the council", NEX: "no route; diagnosis to the council"}


def passed_sizing(path, sha: str, head: str) -> tuple[dict, int, str]:
    sz = r29.logged_doc(path, sha, "sizing record")
    try:
        n, region = rsp.round30_n_off(sz, head)
    except SystemExit as e:
        raise Refused(str(e)) from None
    return sz, n, region


def amendment_list(a, n: int, sz: dict) -> tuple[str, dict | None, dict | None]:
    """(amendment sha256, the second block's F1 list, its boss list) for a two-block N_off (7.6 (ii)): the final sizing
    record names this amendment; the dated amendment binds this N_off, the pending record the final one came from and
    the second block's evidence, and every check on that evidence passes (round30_schedule.two_block_failures); else
    ('', None, None)."""
    if n <= rsp.ROUND30_BLOCK_OFFERED:
        if a.amendment or a.amendment_sha256 or a.list2:
            raise Refused("a one-block schedule takes no amendment and no second F1 list")
        return "", None, None
    if not (a.amendment and a.amendment_sha256 and a.list2):
        raise Refused(f"N_off {n} > {rsp.ROUND30_BLOCK_OFFERED}: the dated 7.6 (ii) amendment and the second block's F1 "
                      f"list are needed")
    am = r29.logged_doc(a.amendment, a.amendment_sha256, "7.6 (ii) amendment")
    if am.get("tool") != rsp.ROUND30_AMENDMENT_TOOL or am.get("N_off") != n or \
            am.get("sizing_sha256") != sz.get("pending_sizing_sha256") or \
            sz.get("amendment_sha256") != a.amendment_sha256 or \
            am.get("f1_list_sha256") != sha256_file(Path(a.list2)):
        raise Refused(f"{a.amendment}: not the dated 7.6 (ii) amendment for N_off {n}, the pending record this sizing "
                      f"record came from and this second F1 list")
    failed, L2, boss = rs30.two_block_failures(am, n, sz["inputs"], f1_list(F1_B), r29.resolve(a.amendment).parent)
    if failed:
        raise Refused(failed)
    return a.amendment_sha256, L2, boss


def schedule_text(rows: list[dict], machines: list[str], sizing_sha: str, amend: str, n_off: int) -> str:
    if len(machines) == 1:
        machines = machines * len(rows)
    if len(machines) != len(rows) or any(m not in ("mac", "linux") for m in machines):
        raise Refused(f"--machines: one machine (mac|linux) or one per chunk ({len(rows)})")
    return (f"# sizing_sha256 {sizing_sha}\n# amendment_sha256 {amend or '-'}\n# N_off {n_off}\n"
            "chunk\tblock\tmachine\toffered\tscreen\n" +
            "".join(f"{r['chunk']}\t{r['block']}\t{m}\t{' '.join(map(str, r['offered']))}\t"
                    f"{' '.join(map(str, r['screen'])) or '-'}\n" for r, m in zip(rows, machines)))


def cmd_schedule(a) -> int:
    """The Stage B chunk schedule (8.2, 8.3) from the passed sizing record: the first N_off offered deals, chunks of 50,
    the screen check per block. Written once; deals and counts only."""
    sz, n, region = passed_sizing(a.sizing, a.sizing_sha256, a.build_head)
    amend, L2, _ = amendment_list(a, n, sz)
    out = r29.resolve(a.out)
    if out.exists():
        raise Refused(f"{a.out} exists: the schedule is written once")
    rows = chunk_rows(n, f1_list(F1_B), L2)
    text = schedule_text(rows, a.machines.split(","), a.sizing_sha256, amend, n)
    rsp.round30_parse_schedule(text.encode())
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    print(json.dumps({"N_off": n, "region": region, "chunks": len(rows),
                      "screen": sum(len(r["screen"]) for r in rows), "schedule": r29.rel(out),
                      "sha256": sha256_file(out)}))
    return 0


def b_context(a) -> dict:
    """The verified Stage B inputs every per-chunk command and the readout share: the passed sizing record, the
    council's confirmation of this exact N_off (council region), the amendment and second F1 list (two blocks), the
    hashed schedule bound to them and equal to the hash rules' chunks."""
    sz, n, region = passed_sizing(a.sizing, a.sizing_sha256, a.build_head)
    appr = ""
    if region == "council":
        ap = r29.logged_doc(a.approval, a.approval_sha256, "council confirmation") if a.approval else {}
        if ap.get(rsp.ROUND30_APPROVAL_KEY) != n or ap.get("sizing_sha256") != a.sizing_sha256 or \
                ap.get("schedule_sha256") != a.schedule_sha256:
            raise Refused(f"N_off {n} (council region): the council's logged confirmation of this N_off, sizing record "
                          f"and exact schedule is needed")
        appr = a.approval_sha256
    elif a.approval or a.approval_sha256:
        raise Refused("the launch region takes no council confirmation")
    amend, L2, boss2 = amendment_list(a, n, sz)
    try:
        rows = rsp.round30_schedule(str(r29.resolve(a.schedule)), a.schedule_sha256, n, a.sizing_sha256, amend or None)
    except SystemExit as e:
        raise Refused(str(e)) from None
    L1 = f1_list(F1_B)
    if bad := schedule_failures(rows, n, L1, L2):
        raise Refused("; ".join(bad[:5]))
    boss_of = (lambda d: boss2[int(d)] if int(d) in BLOCK_2 else boss_list_of(d)) if boss2 else boss_list_of
    return {"sizing": sz, "N_off": n, "region": region, "approval_sha256": appr, "amendment_sha256": amend,
            "rows": rows, "L": {**L1, **(L2 or {})}, "boss_of": boss_of}


def b_inputs(a, ctx: dict, moved: str) -> dict:
    """The input hashes every Stage B manifest carries (round30_manifest), the list and receipt apart."""
    return {"sizing_sha256": a.sizing_sha256, "schedule_sha256": a.schedule_sha256,
            "approval_sha256": ctx["approval_sha256"], "amendment_sha256": ctx["amendment_sha256"],
            "reassignment_sha256": moved, "verdict_sha256": ""}


def chunk_host(a, ctx: dict, row: dict, rp=None, rsha=None) -> tuple[str, str]:
    try:
        return rsp.round30_host(row, a.build_head, a.sizing_sha256, a.schedule_sha256,
                                r29.resolve(rp) if rp else None, rsha)
    except SystemExit as e:
        raise Refused(str(e)) from None


def row_of(ctx: dict, i: int) -> dict:
    if not 0 <= i < len(ctx["rows"]):
        raise Refused(f"--chunk {i}: the schedule holds chunks 0-{len(ctx['rows']) - 1}")
    return ctx["rows"][i]


def list_failures(lab: str, g: dict, L: dict) -> list[str]:
    """8.3's list check: the live voucher slot at each visit entry equals the F1 list for that (deal, ante) while the
    game has skipped nothing and redeemed nothing."""
    d, bad = int(g["row"]["seed"]), []
    stop = min((_i(e.get("step")) for e in g.get("dc_exec", []) if _i(e.get("type")) in (dcr.REDEEM, 3)),
               default=None)
    for e in g.get("dc_entries", []):
        if stop is not None and _i(e.get("step")) > stop:
            break
        got = (e.get("vouchers") or [[None]])[0][0]
        if got != L.get((d, _i(e.get("ante")))):
            bad.append(f"{lab}: visit {e.get('visit')} slot {got} is not the F1 list's "
                       f"{L.get((d, _i(e.get('ante'))))} for Ante {e.get('ante')}")
    return bad


def screen_control_failures(lab: str, g: dict) -> list[str]:
    """8.3's screen gate on the control: the live slot log never shows Director's Cut (no skip and no redemption are
    gated in every control game)."""
    if any(v[0] == DC for e in g.get("dc_entries", []) for v in e.get("vouchers") or []):
        return [f"{lab}: a screened-out deal shows {DC} in the live slot log"]
    return []


def chunk_control(co: dict, row: dict, machine: str, head: str, inputs: dict, gates: dict, L: dict) -> dict:
    """A chunk's control out: all three copies on the chunk's offered and screen deals exactly once (the manifest's
    list), Stage A's gates on every game, the list check on every game, the screen gate on the screen deals."""
    whole = row["offered"] + row["screen"]
    want = {(k, d) for k in COPIES for d in whole}
    lists = (co["manifest"].get("deals") or {}).get("lists") or {}
    try:
        got = collections.Counter((copy_of(ag), int(d)) for ag, v in lists.items() for d in v)
    except (Refused, TypeError, ValueError) as e:
        got = collections.Counter()
        gates["complete"].append(str(e))
    gates["complete"] += r29.set_failures("the control manifest's list vs the whole chunk", want, set(got))
    if dup := sorted(x for x, n in got.items() if n > 1):
        gates["complete"].append(f"the control manifest's list repeats pairs {dup[:5]}")
    ctrl = arm_checks([co], CTRL, want, head, "B", gates, {**inputs, "receipt_sha256": ""}, machine)
    if not gates["streams"]:
        for (k, d), g in sorted(ctrl.items()):
            lab = f"copy {k} {CTRL} deal {d}"
            gates["dc"] += list_failures(lab, g, L)
            if d in row["screen"]:
                gates["dc"] += screen_control_failures(lab, g)
    return ctrl


def skip_b(k: int, d: int, g: dict) -> bool:
    return int(g["row"]["blinds"]) >= SKIP_MIN_BLINDS and int(h("r30skipB", k, d), 16) % SKIP_B_MOD == 0


def stage_b_list(ctrl: dict, row: dict) -> dict[int, list[int]]:
    """8.3: per copy every purchase-qualified pair (5.1, from the control's live entry rows), the skip check
    (non-qualified offered pairs, control 15+ blinds, r30skipB modulo 10), and every screen deal."""
    out = {k: [] for k in COPIES}
    for d in row["offered"]:
        for k in COPIES:
            g = ctrl[(k, d)]
            if purchase_live(g) is not None or skip_b(k, d, g):
                out[k].append(d)
    for k in COPIES:
        out[k] = sorted(out[k] + row["screen"])
    return out


def pair_gates_b(gates: dict, ctrl: dict, treat: dict, row: dict, stats: collections.Counter) -> None:
    """5.3 live on purchase-qualified pairs; end to end on the skip check (skip gate) and the screen deals."""
    for d in row["offered"] + row["screen"]:
        for k in COPIES:
            key, lab = (k, d), f"copy {k} deal {d}"
            c, t = ctrl.get(key), treat.get(key)
            if c is None or t is None:
                continue
            try:
                buy = purchase_live(c) if d in row["offered"] else None
            except Refused as e:                     # gated in the control already (entry_failures)
                gates["dc"].append(f"{lab}: {e}")
                continue
            if buy is not None:
                gates["prefix"] += prefix_failures(lab, c, t, buy, None)
                stats["purchase_qualified"] += 1
            else:
                kind = "screen check" if d in row["screen"] else "skip check"
                gates["end_to_end"] += end_to_end_failures(f"{lab} ({kind})", c, t, archive=False)
                stats[kind] += 1


def receipt_failures(r: dict, co: dict, head: str, inputs: dict) -> list[str]:
    try:
        doc = r29.logged_doc(r["receipt"], r["receipt_sha256"], "chunk-control receipt")
    except (Refused, OSError, ValueError) as e:
        return [f"chunk-control receipt {r.get('receipt')}: {e}"]
    m = r["machine"]
    want = {"chunk": int(r["chunk"]), "machine": m, "wheel_sha256": (r29.PLATFORM_ENGINES.get(m) or {}).get(
        "wheel_sha256"), "list_sha256": r["list_sha256"], "control_results_sha256": co["sha256"],
        **{k: inputs[k] for k in ("sizing_sha256", "schedule_sha256", "approval_sha256", "amendment_sha256",
                                  "reassignment_sha256")}}
    got = doc.get("binds") or {}
    bad = sorted(k for k, v in want.items() if got.get(k) != v)
    if doc.get("tool") != rsp.ROUND30_RECEIPT_TOOL or doc.get("gate") != "chunk-control" or doc.get("status") != PASS or \
            doc.get("build_head") != head or bad:
        return [f"chunk-control receipt {r['receipt']}: not a PASS chunk-control receipt at {head} binding this chunk "
                f"(differs in {bad})"]
    return []


def check_chunk(r: dict, row: dict, head: str, inputs: dict, L: dict, stats: collections.Counter,
                boss_of=None):
    """(control, treatment, gates, outs) of one chunk: the control validated; the treatment list rebuilt from it and
    equal to the committed list's bytes and parse; the receipt; the treatment's games and the pair gates."""
    g = new_gates()
    key8 = lambda d: (boss_of or boss_list_of)(d)[7]  # noqa: E731 (ruling 10: the amendment's list in block 2)
    co = r29.read_out(r["control_out"])
    outs = [co]
    c = chunk_control(co, row, r["machine"], head, inputs, g, L)
    want = stage_b_list(c, row) if not any(g.values()) else {k: [] for k in COPIES}
    lst = None
    try:
        lst, sha = parse_list(r["list_file"])
        if sha != r["list_sha256"]:
            g["complete"].append(f"list file {r['list_file']}: sha256 {sha[:16]} is not the logged {r['list_sha256'][:16]}")
        elif {k: sorted(lst.get(k, [])) for k in COPIES} != want:
            g["complete"].append(f"list file {r['list_file']} is not the list rebuilt from the validated control")
    except (Refused, OSError, ValueError, KeyError) as e:
        g["complete"].append(f"list file {r.get('list_file')}: unreadable ({e})")
    g["pins"] += receipt_failures(r, co, head, inputs)
    if r["treatment_out"] == "-":
        if keyset(want):
            g["complete"].append(f"no treatment out but {len(keyset(want))} pairs to play")
        return c, {}, g, outs
    if not keyset(want):
        g["complete"].append("a treatment out for an empty list (an empty chunk launches no treatment job)")
    to = r29.read_out(r["treatment_out"])
    outs.append(to)
    g["complete"] += r29.list_binding_failures([to], {r["list_sha256"]: lst} if lst is not None else {}, "chunk's list")
    t = arm_checks([to], TREAT, keyset(want), head, "B", g,
                   {**inputs, "list_sha256": r["list_sha256"], "receipt_sha256": r["receipt_sha256"]}, r["machine"],
                   list_key=key8)
    if canonical(to["manifest"].get("deps")) != canonical(co["manifest"].get("deps")):
        g["pins"].append("control and treatment dependency sets differ")
    if not g["streams"]:
        pair_gates_b(g, c, t, row, stats)
    return c, t, g, outs


def cmd_lists_b(a) -> int:
    """Validate one chunk's control, then write its treatment list and the chunk-control receipt (no outcome)."""
    ctx = b_context(a)
    row = row_of(ctx, a.chunk)
    host, moved = chunk_host(a, ctx, row, a.reassignment, a.reassignment_sha256)
    if host != a.machine:
        raise Refused(f"chunk {row['chunk']} runs on {host}{' (reassigned)' if moved else ''}, not --machine {a.machine}")
    r29.no_receipt_yet(a.out)
    co = r29.read_out(a.control)
    gates = new_gates()
    ctrl = chunk_control(co, row, a.machine, a.build_head, b_inputs(a, ctx, moved), gates, ctx["L"])
    if status_of(gates) != PASS:
        print("\n".join(gate_lines(gates, redact=True) + ["lists-b: INVALID control (no list written)"]))
        return 1
    lists = stage_b_list(ctrl, row)
    out = r29.resolve(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(list_text(lists))
    sha = sha256_file(out)
    print("\n".join(gate_lines(gates, redact=True) + [f"lists-b chunk {row['chunk']}: "
                                         f"{', '.join(f'copy {k} {len(v)}' for k, v in lists.items())} -> "
                                         f"{r29.rel(out)} sha256 {sha}"]))
    write_receipt("chunk-control", out, a.build_head,
                  {"chunk": row["chunk"], "machine": a.machine,
                   "wheel_sha256": r29.PLATFORM_ENGINES[a.machine]["wheel_sha256"], "sizing_sha256": a.sizing_sha256,
                   "schedule_sha256": a.schedule_sha256, "approval_sha256": ctx["approval_sha256"],
                   "amendment_sha256": ctx["amendment_sha256"], "reassignment_sha256": moved, "list_sha256": sha,
                   "control_results_sha256": co["sha256"]}, [co], {"sizing": a.sizing_sha256})
    return 0


def cmd_chunk(a) -> int:
    """One finished Stage B chunk, validity and counts only."""
    ctx = b_context(a)
    row = row_of(ctx, a.chunk)
    host, moved = chunk_host(a, ctx, row, a.reassignment, a.reassignment_sha256)
    if host != a.machine:
        raise Refused(f"chunk {row['chunk']} runs on {host}, not --machine {a.machine}")
    r = {"chunk": row["chunk"], "machine": a.machine, "control_out": a.control, "treatment_out": a.treatment,
         "list_file": a.list, "list_sha256": sha256_file(r29.resolve(a.list)), "receipt": a.receipt,
         "receipt_sha256": a.receipt_sha256}
    c, t, g, _ = check_chunk(r, row, a.build_head, b_inputs(a, ctx, moved), ctx["L"], collections.Counter(),
                             boss_of=ctx["boss_of"])
    st = status_of(g)
    print("\n".join(gate_lines(g, redact=True) + [f"chunk {row['chunk']}: control games {len(c)}, treatment games "
                                                  f"{len(t)}; {st}"]))
    return 0 if st == PASS else 1


def read_chunks(path) -> list[dict]:
    rows = list(csv.DictReader(open(r29.resolve(path)), delimiter="\t"))
    cols = ("chunk", "machine", "control_out", "treatment_out", "list_file", "list_sha256", "receipt",
            "receipt_sha256", "status")
    if not rows or any(c not in rows[0] for c in cols):
        raise Refused(f"{path}: columns {cols} needed")
    if bad := [r["status"] for r in rows if r["status"] not in (*COUNTED, *NOT_COUNTED)]:
        raise Refused(f"{path}: unknown status words {bad}")
    return rows


def sign_flip(s: np.ndarray, n: int = SIGN_FLIPS, seed: int = FLIP_SEED) -> dict:
    """8.5's sensitivity: a Monte Carlo sign-flip randomization test of the mean over offered deals (two-sided)."""
    rng = np.random.default_rng(seed)
    obs, hit, done = abs(float(s.mean())), 0, 0
    while done < n:
        b = min(10_000, n - done)
        signs = rng.integers(0, 2, size=(b, len(s)), dtype=np.int8) * 2 - 1
        hit += int((np.abs((signs * s).mean(axis=1)) >= obs - 1e-12).sum())
        done += b
    return {"flips": n, "seed": seed, "p": (hit + 1) / (n + 1)}


def deal_estimate(ref: dict, world: dict, deals: list[int], f) -> dict:
    """The deal-paired estimator (8.5): per deal the copy mean of f(world) - f(reference); mean, sd, 95% interval."""
    D = paired(ref, world, deals, f)
    s = D.mean(axis=0)
    out = interval(s)
    out["per_copy"] = {str(k): float(D[i].mean()) for i, k in enumerate(COPIES)}
    summed = np.rint(D.sum(axis=0)).astype(int)
    out["summed_distribution"] = {str(v): int((summed == v).sum()) for v in range(-3, 4)}
    out["nonzero_deals"] = int((summed != 0).sum())
    return out, s


def ante8_listed(ref: dict, world: dict, keys) -> dict:
    """The mechanism readout (8.7): Ante 8 Boss win rate by arm on arrivals whose original boss is listed."""
    out = {}
    for arm, src in (("control", ref), ("treatment", world)):
        arr = [key for key in keys if (b := ante8_boss(src[key])) is not None and
               ((src[key]["row"].get("dc") or {}).get("boss_original") or b["blind_key"]) in LISTED]
        out[arm] = {"arrivals": len(arr), "wins": sum(int(src[k]["row"]["won"]) for k in arr)}
    return out


def boss_agreement(games: dict, list_of) -> dict:
    """The boss-list agreement with verified substitutions (8.7), counted per copy and summed: each copy's recorded
    Ante 1-8 Boss keys against the list (`list_of(deal)`, the eight Boss keys), its own verified reroll a substitution."""
    import boss_list as bl
    total = collections.Counter({"substituted": 0})
    for k in COPIES:
        rec, subs = {}, {}
        for (kk, d), g in games.items():
            if kk != k:
                continue
            for b in g.get("blinds", []):
                if b.get("slot") == "Boss" and 1 <= _i(b.get("ante"), 0) <= 8:
                    rec.setdefault((d, _i(b["ante"])), set()).add(b["blind_key"])
            dc = g["row"].get("dc") or {}
            if dc.get("rerolled"):
                subs[(d, 8)] = (dc["boss_original"], dc["boss_selected"])
        total.update(bl.agreement({d: list_of(d) for d in {dd for dd, _ in rec}}, rec, subs))
    return dict(total)


def obelisk(games: dict, arm: str) -> list[str]:
    """The Obelisk line (standing owner item; shop16_check's code)."""
    import shop16_check as s16
    per = {k: s16.obelisk_stats([b for (kk, _), g in sorted(games.items()) if kk == k for b in g.get("blinds", [])],
                                [x for (kk, _), g in sorted(games.items()) if kk == k for x in g.get("hands", [])])
           for k in COPIES}
    p, r = s16.obelisk_lines(arm, per, label=lambda k: f"copy {k} {arm}")
    return [p, *r] if isinstance(p, str) else [*p, *r]


def measures_b(ctrl: dict, treat: dict, offered_deals: list[int], screen: list[int], ranges: list[tuple[int, int]],
               secs: dict, list_of=None) -> dict:
    """8.5 and 8.7 (computed once, on valid evidence): P_W, H_B, the all-deal report, the sign-flip test, the
    secondaries."""
    list_of = list_of or boss_list_of
    keys = [(k, d) for d in offered_deals for k in COPIES]
    world = {key: treat.get(key, g) for key, g in ctrl.items()}
    P, s = deal_estimate(ctrl, world, offered_deals, lambda g: int(g["row"]["won"]))
    H, _ = deal_estimate(ctrl, world, offered_deals, pre_boss)
    scope = sum(hi - lo + 1 for lo, hi in ranges)
    share = len(offered_deals) / scope
    R = {k: sum(int((t["row"].get("dc") or {}).get("rerolled", 0)) for (kk, _), t in treat.items() if kk == k)
         for k in COPIES}
    diag = {k: [sum(_i((t["row"].get("dc") or {}).get(x), 0) for (kk, _), t in treat.items() if kk == k)
                for x in ("diag_changed", "diag_decisions")] for k in COPIES}
    Wd = paired(ctrl, world, offered_deals, lambda g: int(g["row"]["won"]))
    return {"P_W": {**P, "sign_flip": sign_flip(s), "approximate": P["nonzero_deals"] < 100,
                    "all_deal": {"share": share, "scope_deals": scope, "lower": P["lower"] * share,
                                 "upper": P["upper"] * share, "mean": P["mean"] * share}},
            "H_B": H, "rerolls": {str(k): v for k, v in R.items()},
            "purchases": {str(k): sum(int(bool((t["row"].get("dc") or {}).get("bought"))) for (kk, _), t in treat.items()
                                      if kk == k) for k in COPIES},
            "mean_blinds": {arm: float(np.mean([int(src[x]["row"]["blinds"]) for x in keys]))
                            for arm, src in (("control", ctrl), ("treatment", world))},
            "wins_gained_lost": {str(k): {"gained": int((Wd[i] > 0).sum()), "lost": int((Wd[i] < 0).sum())}
                                 for i, k in enumerate(COPIES)},
            **mechanism(ctrl, treat, offered_deals),
            "ante8_listed": ante8_listed(ctrl, world, keys), "purchase_cost": purchase_cost(ctrl, treat),
            "redemptions_after_purchase": dict(sum((redemption_report(t) for t in treat.values()),
                                                   collections.Counter())),
            "seconds_per_game": {arm: r29.q(list(v.values())) for arm, v in secs.items()},
            "obs_bit_change_rate": {str(k): (c / n if n else None) for k, (c, n) in diag.items()},
            "diagnostic_reconciliation": diag_reconciliation(treat),
            "boss_list_agreement": {"control": boss_agreement(ctrl, list_of),
                                    "treatment": boss_agreement(world, list_of)},
            "obelisk": {"control": obelisk({x: ctrl[x] for x in keys}, CTRL),
                        "treatment": obelisk({x: world[x] for x in keys}, TREAT)},
            "screen_deals": len(screen)}


def verdict_b(M: dict, floor: dict) -> tuple[str, list[str]]:
    """8.6 in order (strict inequalities): HARM (H_B upper < 0), HURTS (P_W upper < 0), HELPS (P_W lower > 0, no HARM,
    every copy at its exposure floor; else INSUFFICIENT EXPOSURE), else NMR. Returns (verdict, every label that holds)."""
    P, H = M["P_W"], M["H_B"]
    labels = [x for x, ok in ((HARM, H["upper"] < 0), (HURTS, P["upper"] < 0)) if ok]
    if labels:
        return labels[0], labels
    if P["lower"] > 0:
        if all(int(M["rerolls"][str(k)]) >= int(floor[str(k)]) for k in COPIES):
            return HELPS, [HELPS]
        return NEX, [NEX]
    return NMR, [NMR]


def cmd_stage_b(a) -> int:
    """8.5-8.7, computed once: every scheduled chunk counted exactly once on its scheduled (or reassigned) machine,
    every gate; then P_W, H_B, the verdict and route, the secondaries; on HELPS the `helps` receipt."""
    ctx = b_context(a)
    if r29.resolve(a.out).exists():
        raise Refused(f"{a.out} exists: the Stage B readout is computed once")
    r29.no_receipt_yet(a.out)
    every = read_chunks(a.chunks)
    rows = sorted((r for r in every if r["status"] in COUNTED), key=lambda r: int(r["chunk"]))
    gates, stats = new_gates(), collections.Counter()
    if [int(r["chunk"]) for r in rows] != [x["chunk"] for x in ctx["rows"]]:
        gates["complete"].append(f"counted chunks {[r['chunk'] for r in rows]} are not the {len(ctx['rows'])} "
                                 f"scheduled chunks once each")
    ctrl, treat, outs, bound, moves = {}, {}, [], [], {}
    for r in rows:
        i = int(r["chunk"])
        if not 0 <= i < len(ctx["rows"]):
            continue
        row = ctx["rows"][i]
        rp, rsha = ("" if r.get(k) in (None, "", "-") else r[k] for k in ("reassignment", "reassignment_sha256"))
        try:
            host, moved = chunk_host(a, ctx, row, rp or None, rsha or None)
        except Refused as e:
            gates["pins"].append(f"chunk {i}: {e}")
            host, moved = row["machine"], rsha
        if moved and (prior := [x["status"] for x in every if int(x["chunk"]) == i and x["machine"] == row["machine"]]):
            gates["pins"].append(f"chunk {i}: reassigned from {row['machine']}, where launches are recorded ({prior})")
        moves[str(i)] = moved
        if host != r["machine"]:
            gates["pins"].append(f"chunk {i}: ran on {r['machine']}, scheduled on {host}")
        c, t, g, o = check_chunk(r, row, a.build_head, b_inputs(a, ctx, moved), ctx["L"], stats,
                                 boss_of=ctx["boss_of"])
        for x in GATES:
            gates[x] += [f"chunk {i}: {m}" for m in g[x]]
        ctrl.update(c)
        treat.update(t)
        outs += o
        bound.append({"chunk": i, "machine": r["machine"], "control_results_sha256": o[0]["sha256"],
                      "treatment_results_sha256": o[1]["sha256"] if len(o) > 1 else "",
                      "list_sha256": r["list_sha256"], "receipt_sha256": r["receipt_sha256"],
                      "reassignment_sha256": moved})
    status = status_of(gates)
    n, sz = ctx["N_off"], ctx["sizing"]
    offered_deals = [d for x in ctx["rows"] for d in x["offered"]]
    screen = [d for x in ctx["rows"] for d in x["screen"]]
    ranges = []
    for blk in sorted({x["block"] for x in ctx["rows"]}):
        offs = [d for x in ctx["rows"] if x["block"] == blk for d in x["offered"]]
        ranges.append((offs[0], offs[-1]))
    R = {"tool": rsp.ROUND30_VERDICT_TOOL, "status": status, "build_head": a.build_head,
         "gates": {g: not v for g, v in gates.items()}, "gate_failures": gates, "pair_stats": dict(stats), "N_off": n,
         "sizing_sha256": a.sizing_sha256, "inputs": {**b_inputs(a, ctx, ""), "chunks_tsv_sha256":
                                                      sha256_file(r29.resolve(a.chunks))},
         "reassignments": moves, "chunks": bound}
    lines = gate_lines(gates)
    if status == PASS:
        secs = {"control": ckpt_secs([o for o in outs if o["doc"]["results"] and
                                      o["doc"]["results"][0].get("arm") == CTRL]),
                "treatment": ckpt_secs([o for o in outs if o["doc"]["results"] and
                                        o["doc"]["results"][0].get("arm") == TREAT])}
        M = measures_b(ctrl, treat, offered_deals, screen, ranges, secs, list_of=ctx["boss_of"])
        floor = sz["exposure_floor"]
        v, labels = verdict_b(M, floor)
        P = M["P_W"]
        M["P_W"]["all_deal"]["target"] = DELTA * M["P_W"]["all_deal"]["share"]
        R.update(measures=M, verdict=v, labels=labels, route=ROUTES[v], exposure_floor=floor,
                 hidden_bit="the treatment zeroes the Director's Cut owned-voucher bit at the policy boundary (3.4)",
                 planned_half_width=Z95 * float(sz["s_plan"]) / math.sqrt(n), achieved_half_width=P["half_width"])
        lines += [f"P_W {P['mean']:+.4f} [{P['lower']:+.4f}, {P['upper']:+.4f}]; sd {P['sd']:.4f}; non-zero deals "
                  f"{P['nonzero_deals']}; half-width planned {R['planned_half_width']:.4f}, achieved "
                  f"{R['achieved_half_width']:.4f}; sign-flip p {P['sign_flip']['p']:.4f}",
                  f"all deals: [{P['all_deal']['lower']:+.5f}, {P['all_deal']['upper']:+.5f}] (share "
                  f"{P['all_deal']['share']:.4f})",
                  f"H_B {M['H_B']['mean']:+.4f} [{M['H_B']['lower']:+.4f}, {M['H_B']['upper']:+.4f}]",
                  "summed copy differences (-3..+3) " + ", ".join(f"{k}: {v}" for k, v in
                                                                  P["summed_distribution"].items()) +
                  (" (fewer than 100 non-zero deals: the normal interval and power are approximations)"
                   if P["approximate"] else ""),
                  f"target effect at the scheduled offer share: {DELTA * P['all_deal']['share']:+.5f} all-deal "
                  f"(delta {DELTA:.6f} per offered deal); the treatment hides the Director's Cut voucher bit (3.4)",
                  "per copy " + ", ".join(f"{k}: {x:+.4f}" for k, x in P["per_copy"].items()),
                  f"rerolls per copy {M['rerolls']} (floor {floor})", f"verdict: {' + '.join(labels)}; route: {R['route']}"]
    else:
        R.update(verdict=INVALID, labels=[INVALID], route=ROUTES[INVALID])
        lines.append(f"verdict: {INVALID}")
    p = write_doc(a.out, R)
    print("\n".join(lines + [f"stage-b -> {r29.rel(p)} sha256 {sha256_file(p)}"]))
    if R["verdict"] == HELPS:
        write_receipt("helps", a.out, a.build_head, {"verdict_sha256": sha256_file(p)}, outs,
                      {**R["inputs"], "chunks": bound})
    return 0 if status == PASS else 1


# ------------------------------------------------------------------------------------------------ the panel (8.8)
def cmd_panel(a) -> int:
    """The descriptive DC panel after HELPS, validity only; on PASS the `panel` receipt."""
    r29.no_receipt_yet(a.out)
    v = r29.logged_doc(a.verdict, a.verdict_sha256, "Stage B readout")
    if v.get("tool") != rsp.ROUND30_VERDICT_TOOL or v.get("verdict") != HELPS or v.get("status") != PASS or \
            v.get("build_head") != a.build_head:
        raise Refused(f"{a.verdict}: not a PASS Stage B readout with verdict HELPS at {a.build_head}")
    o = r29.read_out(a.panel)
    gates = new_gates()
    games = arm_checks([o], TREAT, {(k, d) for k in COPIES for d in PANEL}, a.build_head, "panel", gates,
                       {"verdict_sha256": a.verdict_sha256})
    st = status_of(gates)
    write_doc(a.out, {"tool": "round30_check panel", "status": st, "gates": {g: not x for g, x in gates.items()},
                      "gate_failures": gates, "games": len(games), "results_sha256": o["sha256"]})
    print("\n".join(gate_lines(gates) + [f"panel: {len(games)} DC games of {3 * len(PANEL)}; results sha256 "
                                         f"{o['sha256']}; {st} -> {a.out}"]))
    if st != PASS:
        return 1
    write_receipt("panel", a.out, a.build_head, {"verdict_sha256": a.verdict_sha256, "results_sha256": o["sha256"]},
                  [o], {"verdict": a.verdict_sha256})
    return 0


def cmd_boss_list(a) -> int:
    """A plain boss-list comparison with recorded Boss rows (report only, section 6): no verified substitution enters
    it, so a DC reroll counts as a disagreement here. Round 30's reports read stage-b's `boss_list_agreement` (verified
    substitutions, per copy). The held block 953000-955999 is refused (its list is the amendment's)."""
    import boss_list as bl
    lists = {d: boss_list_of(d) for d in range(a.deals[0], a.deals[1] + 1)}
    print(json.dumps({"comparison": "plain (no verified substitutions)",
                      **bl.agreement(lists, bl.recorded_bosses(sorted(Path(a.check).glob("*/blinds.csv*"))))}))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    mach = dict(choices=("mac", "linux"), required=True)
    x = sub.add_parser("lists")
    x.add_argument("--out-dir", required=True)
    x.add_argument("--pairs", default=None)
    x.add_argument("--archive", default=str(ARCHIVE))
    x = sub.add_parser("smoke")
    for f in ("--build-head", "--out"):
        x.add_argument(f, required=True)
    for f in ("--list", "--treatment"):
        x.add_argument(f, nargs="+", required=True)
    x.add_argument("--linux", nargs="+", default=[])
    x.add_argument("--crash-dir", nargs="+", required=True)
    x.add_argument("--extension-admission", default=None)
    x.add_argument("--archive", default=str(ARCHIVE))
    x = sub.add_parser("stage-a")
    for f in ("--build-head", "--out", "--sizing-out", "--wall-seconds", "--active-hours", "--smoke-receipt",
              "--timing", "--timing-sha256", "--status", "--status-sha256"):
        x.add_argument(f, required=True)
    for f in ("--treatment", "--skip", "--rerun"):
        x.add_argument(f, nargs="+", required=True)
    x.add_argument("--archive", default=str(ARCHIVE))
    x = sub.add_parser("sizing")
    for f in ("--pending", "--pending-sha256", "--amendment", "--amendment-sha256", "--list2", "--build-head", "--out"):
        x.add_argument(f, required=True)
    b_common = ("--sizing", "--sizing-sha256", "--build-head")
    x = sub.add_parser("schedule")
    for f in (*b_common, "--machines", "--out"):
        x.add_argument(f, required=True)
    for f in ("--amendment", "--amendment-sha256", "--list2"):
        x.add_argument(f, default=None)
    for name in ("lists-b", "chunk", "stage-b"):
        x = sub.add_parser(name)
        for f in (*b_common, "--schedule", "--schedule-sha256", "--out" if name != "chunk" else "--control"):
            x.add_argument(f, required=True)
        for f in ("--approval", "--approval-sha256", "--amendment", "--amendment-sha256", "--list2"):
            x.add_argument(f, default=None)
        if name == "stage-b":
            x.add_argument("--chunks", required=True)
            continue
        for f in ("--reassignment", "--reassignment-sha256"):
            x.add_argument(f, default=None)
        x.add_argument("--chunk", type=int, required=True)
        x.add_argument("--machine", **mach)
        if name == "lists-b":
            x.add_argument("--control", required=True)
        else:
            for f in ("--treatment", "--list", "--receipt", "--receipt-sha256"):
                x.add_argument(f, required=True)
    x = sub.add_parser("panel")
    for f in ("--panel", "--verdict", "--verdict-sha256", "--build-head", "--out"):
        x.add_argument(f, required=True)
    x = sub.add_parser("boss-list")
    x.add_argument("--deals", nargs=2, type=int, required=True, metavar=("LO", "HI"))
    x.add_argument("--check", required=True)
    a = p.parse_args(argv)
    cmd = {"lists": cmd_lists, "smoke": cmd_smoke, "stage-a": cmd_stage_a, "sizing": cmd_sizing, "schedule": cmd_schedule,
           "lists-b": cmd_lists_b, "chunk": cmd_chunk, "stage-b": cmd_stage_b, "panel": cmd_panel,
           "boss-list": cmd_boss_list}[a.cmd]
    try:
        return cmd(a)
    except Refused as e:
        print("REFUSED: " + "; ".join(e.reasons))
        return 2


if __name__ == "__main__":
    sys.exit(main())
