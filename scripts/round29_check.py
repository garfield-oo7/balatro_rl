"""Round 29 (notes/decisions/rust_port/round29_plan.md, frozen, sha256 e7e6a836): rule LHF (lhf_rule.py), arm
LHF2RR78AOa4 against its control LH2RR78AOa4 on the fixed shop13c finals (+ov2). Archive pins, the reference worlds and
lists, the smoke, Stage A's evidence gates, measures, stop rules and sizing record, Stage B's lists, chunk checks and
readout, the panel's validity gate, and the gate receipts rust_shop_panel's Round 29 route needs. Plays nothing, never
calls git, not on the play path. Built on round27_check / round28_check / shop25_check.

    round29_check.py pin-archive --out PINS [--archive DIR]
    round29_check.py lists       --pins PINS --out-dir DIR [--archive DIR]
    round29_check.py smoke       --pins PINS --list FILE [..] --treatment OUT [..] --other OUT [..] --build-head SHA
                                 [--extension-admission FILE]
                                 --out SMOKE.json [--archive DIR]
    round29_check.py stage-a     --pins PINS --treatment-list FILE --rerun-list FILE --treatment OUT [..] --rerun OUT [..]
                                 --build-head SHA --out READOUT.json --sizing-out SIZING.json [--archive DIR]
    round29_check.py lists-b     --control OUT --deals START 50 --machine mac|linux --sizing FILE --sizing-sha256 SHA
                                 --schedule chunks.tsv --schedule-sha256 SHA [--approval-sha256 SHA]
                                 [--reassignment FILE --reassignment-sha256 SHA] --build-head SHA --out LIST.txt
    round29_check.py chunk       --control OUT --treatment OUT|- --list FILE --receipt FILE --receipt-sha256 SHA
                                 --deals START 50 --machine mac|linux --sizing FILE --sizing-sha256 SHA
                                 --schedule chunks.tsv --schedule-sha256 SHA [--approval-sha256 SHA]
                                 [--reassignment FILE --reassignment-sha256 SHA] --build-head SHA
    round29_check.py stage-b     --chunks CHUNKS.tsv (chunk start machine control_out treatment_out list_file
                                 list_sha256 receipt receipt_sha256 status [reassignment reassignment_sha256])
                                 --schedule chunks.tsv --schedule-sha256 SHA --sizing FILE
                                 --sizing-sha256 SHA --build-head SHA --out READOUT.json
                                 [--approval FILE --approval-sha256 SHA]
    round29_check.py panel       --panel OUT --verdict FILE --verdict-sha256 SHA --build-head SHA --out PANEL.json
    round29_check.py boss-list   --deals LO HI --check DIR       (section 6's diagnostic; boss_list.py)

**F fight** (plan 3.1, 5): a `blinds` row with slot Boss, Ante 4-7 and a key in GATED_BOSSES (disabled included).
**Eligible pair**: the reference / control game has one. **F row**: an `lh_log` row with `lhf` 1; **aside row**: `row`
`lhf_aside`. **S\\***: the step of the treatment's first F row with `changed` 1 (an exposed pair has one).

**Reference worlds (section 7).** Smoke: the Round 27 Stage A LH2RR78AOa4 games (`from_mac/stageA_treatment`, 1,178
played). Stage A: the Round 27 Stage B world on 966000-966599, rebuilt from the twelve chunks: the played LH2RR78AOa4
game where Round 27's rule listed the pair (round27_check.expected_treatment), else the LH2RRAOa4 control game (a
validated zero fill); every pair once; the provenance must equal data/round27_rr78_966000 `fill.csv`; the eligible pairs
must equal round29/stageA/pairs.tsv (697: 310 played, 387 fills).

**Lists (hash rules of sections 7-8; h(tag, copy, deal) = hex sha256 of '<tag>:<copy>:<deal>').** Smoke: LHF-eligible
played games ranked by r29smoke, first 7 / 7 / 6, plus the first 4 of the LHF-ineligible Round 27 skip pairs by
r29smokeskip; the extension: the next 7 / 7 / 6. Stage A treatment: the 697 eligible pairs and the skip check (ineligible,
reference blinds >= 15, first 10 per copy by r29skipA). Control rerun: per copy, all 600 pairs by r29rerunA, the first 6
eligible and the first 6 ineligible with reference blinds >= 12. Stage B (`lists-b`, from a validated chunk control):
eligible pairs plus ineligible pairs with control blinds >= 15 and int(h(r29skipB), 16) % 10 == 0.

**Gates (each a list of failures; PASS when all are empty):** `complete` (the expected (copy, deal, arm) sets equal the
parsed lists, the manifests' lists and the games played, each once), `streams` (every declared stream present), `pins`
(gameplay identity: the control Round 27's recorded LH2RR78AOa4 identity, the treatment that plus the `lhf` block of
lhf_rule.config(8, 2) with the module hash; model pins, thresholds, the platform's wheel; strict manifest at the build
head and route, no scorer override, one dependency set), `prefix` (section 5 on every eligible pair), `end_to_end`
(skip-check pairs, control reruns, the Linux-Mac identity), `accounting` (Round 27's RR78 accounting and loopholes, the
adapted LH scope check, the complete Small / Big / Boss progression from Ante 1, no ante decrease, no glyph redemption),
`honesty` (3.7: F and aside rows in scope and well formed, no other log key, the lhf_* counters reconcile, the live
checks equal the F rows; no LHF trace on the control).

**Prefix identity (section 5, Sol r1 B4 and r2 R2-B4).** Changed pair: each F row's `changed` agrees with its
network / chosen entries; non-F LH, AO and RR rows with step < S\\* equal; hand score rows with step <= S\\* equal; blind
rows before the divergence blind equal and that blind's entry fields equal; rr_track acquisitions before S\\* with
retention updates recorded before S\\* (end_blinds_done stripped); shop and pack events through the divergence Boss's
ante inclusive; hand events: new controls (Stage B) step < S\\*; archive references (smoke, Stage A): earlier antes and
the same ante's non-Boss records whole, the Boss's records with step < S\\* against the same-length leading archived Boss
records (an ordered partial check), the new `step` stripped. The first F fight's entry fields equal in both arms
(the Δ1 match) even when S\\* is later. No-change pair (no changed F row): the whole game equal after stripping timing,
F and aside rows, `lh_decisions`, `lh_replaced`, `lh_face_down`, `lh_stepped_aside`, `lh_draw_checked`, `lh_draw_back`,
`lh_draw_front`, the lhf_* fields and (archive references) the hand-event step.

**Measures.** D_A / P: per deal the copy-mean of (treatment world - reference) blinds, the treatment world zero-filled;
mean and 1.96 sd(ddof 1) / sqrt(n). Δ1 (Sol r1 B6): Y_d = sum over the deal's eligible copies of (treatment - control)
first-F-fight loss, m_d their count; Δ1 = sum Y / sum m; half-width 1.96 sqrt(n var(Y_d - Δ1 m_d, ddof 1)) / sum m over
all n deals. Stops S1-S5 and the sizing record (sections 7-8): N = ceil(7.85 (1.10 s_A)^2 / 0.06^2) up to a multiple of
50, at least 600; e_min the lowest copy's exposed pairs; the HELPS floor ceil(0.5 e_min N / 600).

**Chunk hosts (plan section 9; review r3 blocker 2).** The schedule and its sha256 never change. A chunk moved to the
other machine names its reassignment record (rust_shop_panel.round29_host: original schedule, build, sizing, chunk,
from / to, unstarted, dated); `lists-b`, `chunk` and `stage-b` resolve the chunk's machine from it, and its sha256
(else '') is bound in both jobs' manifests (`reassignment_sha256`) and the chunk-control receipt and sealed per chunk in
the readout and the HELPS receipt. `stage-b` refuses a moved chunk with any chunks.tsv row on its original machine.

**No interim looks.** `lists-b` and `chunk` print gates, counts and hashes only, failing games as (copy, deal).

**Receipts.** On PASS the smoke (with coverage), `lists-b` (chunk-control), `stage-b` HELPS (helps) and `panel` write
a receipt beside their output (X.json -> X.receipt.json, created once) with rust_shop_panel.ROUND29_RECEIPT_TOOL, the
gate, PASS, the build head and the hashes rust_shop_panel.round29_precheck binds.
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

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import raw_files as rf  # noqa: E402
import lhf_rule as L  # noqa: E402
import public_view as pv  # noqa: E402
import replacement_rule as rao  # noqa: E402
import round27_check as rc  # noqa: E402
import round28_check as r28  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
import rust_shop_panel as rsp  # noqa: E402
import shop09_check as sc  # noqa: E402
import shop10_check as s10  # noqa: E402
import shop20_check as s20  # noqa: E402
import shop22_check as c22  # noqa: E402
import shop25_check as c25  # noqa: E402

CTRL, TREAT, R27_CTRL = "LH2RR78AOa4", "LHF2RR78AOa4", "LH2RRAOa4"
COPIES = (1, 2, 3)
GATED = tuple(sorted(pv.GATED_BOSSES))
F_ANTES = tuple(L.ANTES)
SMOKE_WORLD = range(964_000, 965_250)
STAGE_A = range(966_000, 966_600)
STAGE_B = range(980_000, 982_500)
PANEL = range(100_000, 100_300)
CHUNK = 50
ARCHIVE = Path("~/personal_projects/balatro_rl/archive/round27").expanduser()
R27_CHUNKS = tuple(f"B{i:02d}" for i in range(1, 13))
STAGE_A_FILES = tuple(f"from_mac/{c}_{side}/results.json" for c in R27_CHUNKS for side in ("control", "treatment"))
SMOKE_FILE = "from_mac/stageA_treatment/results.json"
R27_READOUT = "notes/decisions/rust_port/round27/stageB/readoutB.json"
R27_FILL = tuple(f"data/round27_rr78_966000/shop_baseline/shop13c_s{k}+ov2+shop{CTRL}/fill.csv" for k in COPIES)
REPO_PINS = (R27_READOUT, *R27_FILL)
PAIRS_TSV = ROOT / "notes" / "decisions" / "rust_port" / "round29" / "stageA" / "pairs.tsv"
SMOKE_SPLIT, SMOKE_SKIP = {1: 7, 2: 7, 3: 6}, 4
RERUN_EACH, RERUN_MIN_BLINDS, SKIP_A_EACH, SKIP_MIN_BLINDS = 6, 12, 10, 15
WIN_BLINDS = 24
GLYPHS = ("v_hieroglyph", "v_petroglyph")
SLOTS = ("Small", "Big", "Boss")
LH_STRIP = ("lh_decisions", "lh_replaced", "lh_face_down", "lh_stepped_aside", "lh_draw_checked", "lh_draw_back",
            "lh_draw_front")
LHF_FIELDS = ("lhf_decisions", "lhf_hidden", "lhf_plain", "lhf_asides", "lhf_live_checks")
LHF_ROW_KEYS = ("lhf", "path", "pool_size", "m_size", "n_cand", "guard_mark", "guard_order", "mark", "v_gap", "shortcut",
                "h2_boards")
ASIDE_KEYS = ("row", "seed", "step", "k", "ante", "blind_key", "reason", "n_face_down", "n_hand", "net_type")
PLAY, DISCARD = L.PLAY, L.DISCARD
EXEC_KEYS = ("seed", "step", "type", "targets")         # an lhf_exec record (lhf_rule.LHFHand.before_live)
F_INTS = ("seed", "step", "k", "ante", "net_type", "lh_type", "changed", "need", "hands_left", "discards_left",
          "n_face_down", "n_hand", "seeds", "lhf", "pool_size", "m_size", "n_cand", "guard_mark", "guard_order", "mark",
          "h2_boards")
F_NUMS = ("seconds", "best_value", "best_score", "v_gap")
SHORTCUTS = ("", "clear", "no_discard")
ASIDE_REASONS = ("gate_j", "suppressed")
ENTRY = ("blind_no", "ante", "slot", "blind_index", "blind_key", "boss", "target", "entry_step", "entry_dollars",
         "entry_hands_left", "entry_discards_left", "n_jokers_entry", "entry_board")
TIMING_KEYS = c25.TIMING_KEYS
PINS, PLATFORM_ENGINES = c25.PINS, c25.PLATFORM_ENGINES
GATES = ("complete", "streams", "pins", "prefix", "end_to_end", "accounting", "honesty")
INVALID, PASS = "INVALID EVIDENCE", "PASS"
HELPS, HURTS, NMR, NEX = "HELPS", "HURTS", "NO MEASURED READING", "INSUFFICIENT EXPOSURE"
ROUTES = {HELPS: "LHF2RR78AOa4 is the next baseline; a descriptive 300-seed panel row on 100000-100299 (Mac)",
          "LOW": "the baseline stays LH2RR78AOa4; the next lever goes to a choice-of-lever council",
          NMR: "recorded; not rerun without a new reason",
          INVALID: "no route; diagnosis to the council", NEX: "no route; diagnosis to the council"}
# stop rules and sizing (sections 7-8)
S1_POOLED, S1_COPY, S3_MAX, S4_MIN, S5_N, S5_HOURS, S5_OVERHEAD, S5_WORKERS = 0.50, 0.40, -0.015, 0.03, 2500, 40, 1.42, 12
TARGET, S_MARGIN, N_COEF = 0.06, 1.10, 7.85
N_STEP, N_MIN, N_AUTO, N_MAX = rsp.ROUND29_N_STEP, rsp.ROUND29_N_MIN, rsp.ROUND29_N_AUTO, rsp.ROUND29_N_MAX
SKIP_RATE_A = 0.10
STAGE_A_PLATFORM = rsp.ROUND29_STAGE_A_MACHINE          # S5 prices Mac-equivalent hours from Stage A's own seconds
Z95 = 1.96
RECEIPT_TOOL, SIZING_TOOL, VERDICT_TOOL = rsp.ROUND29_RECEIPT_TOOL, rsp.ROUND29_SIZING_TOOL, rsp.ROUND29_VERDICT_TOOL
APPROVAL_KEY, STOPS = rsp.ROUND29_APPROVAL_KEY, rsp.ROUND29_STOPS
COUNTED, NOT_COUNTED = rc.COUNTED, rc.NOT_COUNTED
Refused = sc.Refused
rel, resolve, sha256_file, canonical = sc.rel, sc.resolve, sc.sha256_file, sc.canonical
by_seed, strip_timing, _i = rc.by_seed, c25.strip_timing, c25._i  # noqa: SLF001
agent, copy_of, h, list_text, parse_list, keyset = rc.agent, rc.copy_of, rc.h, rc.list_text, rc.parse_list, rc.keyset
read_out, out_jobs, set_failures, gameplay = rc.read_out, rc.out_jobs, rc.set_failures, rc.gameplay


# ------------------------------------------------------------------------------------------------ one game
def f_fights(game: dict) -> list[dict]:
    """The game's F fights: Boss rows at Antes 4-7 with a GATED key, by blind number."""
    return sorted((b for b in game.get("blinds", []) if b.get("slot") == "Boss" and _i(b.get("ante")) in F_ANTES
                   and b.get("blind_key") in GATED), key=lambda b: int(b["blind_no"]))


def eligible(game: dict) -> bool:
    return bool(f_fights(game))


def first_f(game: dict) -> dict | None:
    f = f_fights(game)
    return f[0] if f else None


def first_f_lost(game: dict) -> int:
    return int(first_f(game).get("outcome") != "beaten")


def is_aside(r: dict) -> bool:
    return r.get("row") == "lhf_aside"


def is_f(r: dict) -> bool:
    return _i(r.get("lhf"), 0) == 1 and not is_aside(r)


def f_rows(game: dict) -> list[dict]:
    return [r for r in game.get("lh_log", []) if is_f(r)]


def aside_rows(game: dict) -> list[dict]:
    return [r for r in game.get("lh_log", []) if is_aside(r)]


def plain_rows(game: dict) -> list[dict]:
    return [r for r in game.get("lh_log", []) if not is_f(r) and not is_aside(r)]


def s_star(game: dict) -> int | None:
    """The pre-action step of the first F row with changed 1 (section 5's divergence), else None."""
    xs = [int(r["step"]) for r in f_rows(game) if _i(r.get("changed"), 0) == 1]
    return min(xs) if xs else None


def exposed(game: dict) -> bool:
    return s_star(game) is not None


def entry_of(b: dict | None) -> dict | None:
    return None if b is None else {k: b.get(k) for k in ENTRY}


def no_step(rows: list[dict]) -> list[dict]:
    return [{k: v for k, v in r.items() if k != "step"} for r in rows]


def normalized(game: dict, archive: bool) -> dict:
    """Section 5's no-change normalization: F and aside rows out of lh_log, the LH counts, draw diagnostics and lhf_*
    fields out of the row, and (an archive comparison) the hand-event step."""
    row = {k: v for k, v in game["row"].items() if k not in (*LH_STRIP, *LHF_FIELDS)}
    out = {**game, "row": row, "lh_log": plain_rows(game)}
    if archive:
        out["hand_events"] = no_step(game.get("hand_events", []))
    return out


def _first_diff(xs: list, ys: list) -> int:
    return next((i for i, (u, v) in enumerate(zip(xs, ys)) if canonical(u) != canonical(v)), min(len(xs), len(ys)))


def _same(lab: str, what: str, xs: list, ys: list, out: list[str]) -> None:
    a, b = strip_timing(xs), strip_timing(ys)
    if canonical(a) != canonical(b):
        out.append(f"{lab}: {what} differ (control {len(a)}, treatment {len(b)} rows; first at {_first_diff(a, b) + 1})")


def track_prefix(rows: list[dict], cut: int) -> list[dict]:
    """rr_track acquisitions before step `cut`, with their retention updates recorded before it (round28's rule)."""
    return r28.track_prefix([t for t in rows if (_i(t.get("step"), cut) or 0) < cut], cut)


def targets_of(x) -> tuple[int, ...] | None:
    """1-5 distinct slots written exactly as the recorder writes them (decimal integers joined by one space); any
    other spelling of the same slots is not canonical and gives None, so equal actions have equal strings."""
    if not isinstance(x, str):
        return None
    try:
        out = tuple(int(v) for v in x.split())
    except ValueError:
        return None
    ok = out and len(out) <= 5 and len(set(out)) == len(out) and x == " ".join(map(str, out))
    return out if ok else None


def row_schema_failures(lab: str, r: dict) -> list[str]:
    """One F or aside row's complete schema: types, ranges, the slot targets inside the hand, the action types PlayHand
    or Discard with a discard left for a Discard."""
    at, bad = f"{lab}: {'aside' if is_aside(r) else 'F'} row at step {r.get('step')!r}", []
    if is_aside(r):
        ok = set(r) == set(ASIDE_KEYS) and all(is_int(r.get(k)) for k in ASIDE_KEYS if k not in ("row", "blind_key",
                                                                                                  "reason"))
        ok = ok and r.get("reason") in ASIDE_REASONS and r["net_type"] in (PLAY, DISCARD) and r["step"] >= 0 and \
            r["k"] >= 0 and 0 <= r["n_face_down"] <= r["n_hand"]
        return [] if ok else [f"{at}: malformed (keys, types or ranges)"]
    if not all(is_int(r.get(k)) for k in F_INTS) or not all(isinstance(r.get(k), (int, float)) and not
                                                           isinstance(r.get(k), bool) for k in F_NUMS):
        return [f"{at}: a field is missing or not a number ({[k for k in F_INTS if not is_int(r.get(k))]})"]
    n = r["n_hand"]
    for side in ("net", "lh"):
        tg = targets_of(r.get(f"{side}_targets"))
        if r[f"{side}_type"] not in (PLAY, DISCARD) or tg is None or not all(0 <= i < n for i in tg):
            bad.append(f"{at}: {side} action {r[f'{side}_type']}/{r.get(f'{side}_targets')!r} is not a PlayHand or "
                       f"Discard on 1-5 distinct slots of the {n}-card hand")
        elif r[f"{side}_type"] == DISCARD and r["discards_left"] < 1:
            bad.append(f"{at}: a {side} Discard with no discard left")
    if not (r["lhf"] == 1 and r["path"] in ("hidden", "plain") and r["shortcut"] in SHORTCUTS and
            r["changed"] in (0, 1) and r["step"] >= 0 and r["k"] >= 0 and r["hands_left"] >= 1 and
            r["discards_left"] >= 0 and n >= 1 and 0 <= r["n_face_down"] <= n and
            min(r["pool_size"], r["m_size"], r["n_cand"], r["seeds"], r["h2_boards"]) >= 0 and
            {r["guard_mark"], r["guard_order"], r["mark"]} <= {0, 1}):
        bad.append(f"{at}: a field is out of range")
    return bad


def f_log_failures(lab: str, t: dict) -> list[str]:
    """The treatment's F and aside rows bound to the game's executed actions (review must-fix 4): each row's schema;
    every lh_log row's step and k strictly increasing (one row per routed decision); each F / aside row inside exactly
    one F Boss blind row's [entry_step, end_step) of its ante and key; the executed action (the F row's chosen entry,
    the aside row's network action) a PlayHand exactly when the recorder scored a hand at the next step; and, per F
    Boss blind, the rows' plays and discards equal the blind row's hands_played and discards_used (an independent
    routed-F count: a dropped row cannot reconcile)."""
    bad, rows = [], t.get("lh_log", [])
    fa = [r for r in rows if is_f(r) or is_aside(r)]
    for r in fa:
        bad += row_schema_failures(lab, r)
    if bad:
        return bad
    if not all(is_int(r.get("step")) and is_int(r.get("k")) for r in rows) or \
            any(b["step"] <= a["step"] or b["k"] <= a["k"] for a, b in zip(rows, rows[1:])):
        return [f"{lab}: lh_log steps and k are not integers strictly increasing (one row per routed decision)"]
    fights = f_fights(t)
    if bad := exec_failures(lab, t, fa, fights):
        return bad
    scored = collections.Counter(_i(h.get("step"), -1) for h in t.get("hands", []))
    per = collections.defaultdict(lambda: [0, 0])
    for r in fa:
        at = f"{lab}: {'aside' if is_aside(r) else 'F'} row at step {r['step']}"
        inside = [b for b in fights if _i(b.get("entry_step"), -1) <= r["step"] < _i(b.get("end_step"), -1)
                  and _i(b.get("ante")) == r["ante"] and b.get("blind_key") == r["blind_key"]]
        if len(inside) != 1:
            bad.append(f"{at}: not inside exactly one F Boss blind of Ante {r['ante']} {r['blind_key']}")
            continue
        typ = r["net_type"] if is_aside(r) else r["lh_type"]
        if scored[r["step"] + 1] != int(typ == PLAY):
            bad.append(f"{at}: executed action type {typ}, scored hands at the next step {scored[r['step'] + 1]}")
        per[int(inside[0]["blind_no"])][typ] += 1
    for b in fights:
        got, want = per[int(b["blind_no"])], [_i(b.get("hands_played"), -1), _i(b.get("discards_used"), -1)]
        if got != want:
            bad.append(f"{lab}: F blind {b['blind_no']} (Ante {b.get('ante')} {b.get('blind_key')}): F and aside rows "
                       f"play {got[0]} and discard {got[1]}, the blind row {want[0]} and {want[1]}")
    return bad


def exec_failures(lab: str, t: dict, fa: list[dict], fights: list[dict]) -> list[str]:
    """Review r2 B: the F and aside rows against the recorder's own `lhf_exec` stream (the executed table entry at every
    step of an F blind, after every replacement). Each record well formed (canonical slot targets for a PlayHand or
    Discard), steps strictly increasing, inside exactly one F Boss blind's [entry_step, end_step); each F / aside row
    has the record at its step with its executed type (an F row: its chosen slots too); each executed PlayHand or
    Discard has exactly one row; each executed SellJoker / UseConsumable is the hand event at that step and every hand
    event inside an F blind is one (no row can sit on a sale or a consumable)."""
    ex = t.get("lhf_exec")
    if not isinstance(ex, list):
        return [f"{lab}: no lhf_exec stream (the executed action at every F-blind step)"]
    bad = []
    for e in ex:
        ok = isinstance(e, dict) and set(e) == set(EXEC_KEYS) and all(is_int(e.get(k)) for k in EXEC_KEYS[:3]) and \
            isinstance(e.get("targets"), str) and e["step"] >= 0
        if ok and e["type"] in (PLAY, DISCARD):
            ok = targets_of(e["targets"]) is not None
        if not ok:
            return [f"{lab}: lhf_exec record {e!r} is malformed"]
    if any(b["step"] <= a["step"] for a, b in zip(ex, ex[1:])):
        return [f"{lab}: lhf_exec steps are not strictly increasing"]
    span = lambda b: (_i(b.get("entry_step"), -1), _i(b.get("end_step"), -1))  # noqa: E731
    at = {e["step"]: e for e in ex}
    for e in ex:
        if sum(lo <= e["step"] < hi for lo, hi in map(span, fights)) != 1:
            bad.append(f"{lab}: lhf_exec record at step {e['step']} is not inside exactly one F Boss blind")
    rows = collections.Counter(r["step"] for r in fa)
    for r in fa:
        e, typ = at.get(r["step"]), r["net_type"] if is_aside(r) else r["lh_type"]
        what = f"{lab}: {'aside' if is_aside(r) else 'F'} row at step {r['step']}"
        if e is None or e["type"] != typ or (not is_aside(r) and e["targets"] != r["lh_targets"]):
            bad.append(f"{what} claims {typ}/{r.get('lh_targets', '')!r}; the executed action there is "
                       f"{None if e is None else (e['type'], e['targets'])}")
    for e in ex:
        if e["type"] in (PLAY, DISCARD) and rows[e["step"]] != 1:
            bad.append(f"{lab}: the executed {e['type']} at step {e['step']} has {rows[e['step']]} F / aside rows")
    for b in fights:
        lo, hi = span(b)
        evs = {(_i(x.get("step"), -1), x.get("action")) for x in t.get("hand_events", [])
               if lo <= _i(x.get("step"), -1) < hi and _i(x.get("ante")) == _i(b.get("ante")) and x.get("boss")}
        acts = {(e["step"], rsp.HAND_PHASE_TYPES[e["type"]]) for e in ex
                if lo <= e["step"] < hi and e["type"] in rsp.HAND_PHASE_TYPES}
        if evs != acts:
            bad.append(f"{lab}: F blind {b.get('blind_no')}: hand events {sorted(evs)[:4]} are not the executed sales "
                       f"and consumables {sorted(acts)[:4]}")
    return bad


def f_row_failures(lab: str, t: dict) -> list[str]:
    """Section 5's first check: the F and aside rows bound to the executed actions (f_log_failures), and each F row's
    changed flag agrees with its network and chosen entries; one row per decision step."""
    bad = f_log_failures(lab, t)
    if bad:
        return bad
    steps = collections.Counter(int(r["step"]) for r in f_rows(t))
    for r in f_rows(t):
        diff = (r["net_type"], targets_of(r["net_targets"])) != (r["lh_type"], targets_of(r["lh_targets"]))
        if int(diff) != _i(r.get("changed"), -1):
            bad.append(f"{lab}: F row at step {r.get('step')} has changed {r.get('changed')} for network "
                       f"{r.get('net_type')}/{r.get('net_targets')} and chosen {r.get('lh_type')}/{r.get('lh_targets')}")
    if dup := sorted(s for s, n in steps.items() if n > 1):
        bad.append(f"{lab}: two F rows at steps {dup[:5]}")
    return bad


def is_int(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


hand_step_failures = rsp.round29_hand_step_failures


STEP_STREAMS = ("lh_log", "ao_log", "rr_log", "rr_track", "hands")   # the streams section 5 cuts by step


def step_field_failures(lab: str, game: dict) -> list[str]:
    """Sweep (class d): every row of a stream the prefix cuts by step carries an integer step, in both arms (every
    archived reference row does), so no row drops out of a step-cut comparison by a missing value."""
    return [f"{lab}: {name} rows without an integer step ({n})" for name in STEP_STREAMS
            if (n := sum(not is_int(x.get("step")) for x in game.get(name, [])))]


def prefix_failures(lab: str, c: dict, t: dict, archive: bool) -> tuple[list[str], bool]:
    """Section 5 on one eligible pair (`c` the reference / control game, `t` the treatment's); (failures, exposed).
    `archive`: the reference has no hand-event step (smoke and Stage A); the new games' steps are validated first
    (hand_step_failures), so no event can drop out of a step-cut comparison."""
    if steps := step_field_failures(f"{lab} treatment", t) + step_field_failures(f"{lab} control", c):
        return steps, exposed(t) if all(is_int(r.get("step")) for r in f_rows(t)) else True
    bad = f_row_failures(lab, t) + hand_step_failures(f"{lab} treatment", t) + \
        ([] if archive else hand_step_failures(f"{lab} control", c))
    fc, ft = first_f(c), first_f(t)
    if fc is None or ft is None or canonical(entry_of(fc)) != canonical(entry_of(ft)):
        bad.append(f"{lab}: the first F fight's entry is not matched in both arms")
    s = s_star(t)
    if s is None:
        flags = (c.get("identity") or {}).get("flags") or {}
        bad += c25.compare_games(f"{lab} (no changed F decision)", normalized(c, archive), normalized(t, archive),
                                 r28.declared_streams(CTRL, flags))
        return bad, False
    div = next((r for r in f_rows(t) if int(r["step"]) == s), {})
    boss = [b for b in t.get("blinds", []) if b.get("slot") == "Boss" and _i(b.get("ante")) == _i(div.get("ante"))
            and b.get("blind_key") == div.get("blind_key")]
    if len(boss) != 1:
        bad.append(f"{lab}: the divergence at step {s} is not inside one F Boss blind row")
        return bad, True
    bno, ante = int(boss[0]["blind_no"]), int(boss[0]["ante"])
    for name in ("ao_log", "rr_log"):
        _same(lab, f"{name} rows before S* {s}", [x for x in c.get(name, []) if _i(x.get("step"), s) < s],
              [x for x in t.get(name, []) if _i(x.get("step"), s) < s], bad)
    _same(lab, f"non-F LH rows before S* {s}", [x for x in plain_rows(c) if int(x["step"]) < s],
          [x for x in plain_rows(t) if int(x["step"]) < s], bad)
    _same(lab, f"hand score rows through S* {s}", [x for x in c.get("hands", []) if _i(x.get("step"), s + 1) <= s],
          [x for x in t.get("hands", []) if _i(x.get("step"), s + 1) <= s], bad)
    bc = sorted(c.get("blinds", []), key=lambda b: int(b["blind_no"]))
    bt = sorted(t.get("blinds", []), key=lambda b: int(b["blind_no"]))
    _same(lab, f"blind rows before blind {bno}", [b for b in bc if int(b["blind_no"]) < bno],
          [b for b in bt if int(b["blind_no"]) < bno], bad)
    if len([b for b in bt if int(b["blind_no"]) < bno]) != bno - 1:
        bad.append(f"{lab}: blind rows before blind {bno} are not complete")
    ec = next((b for b in bc if int(b["blind_no"]) == bno), None)
    if canonical(entry_of(ec)) != canonical(entry_of(boss[0])):
        bad.append(f"{lab}: the divergence blind {bno}'s entry fields differ")
    if canonical(track_prefix(c.get("rr_track", []), s)) != canonical(track_prefix(t.get("rr_track", []), s)):
        bad.append(f"{lab}: rr_track acquisitions or retention updates before S* {s} differ")
    _same(lab, f"shop and pack events through Ante {ante}", [e for e in c.get("events", []) if _i(e.get("ante")) <= ante],
          [e for e in t.get("events", []) if _i(e.get("ante")) <= ante], bad)
    hc, ht = c.get("hand_events", []), t.get("hand_events", [])
    if any(not is_int(e.get("step")) for e in ht + ([] if archive else hc)):
        return bad, True                              # reported above; no step-cut comparison without valid steps
    if not archive:
        _same(lab, f"hand events before S* {s}", [e for e in hc if e["step"] < s], [e for e in ht if e["step"] < s], bad)
    else:
        early = lambda xs: no_step([e for e in xs if _i(e.get("ante")) < ante or  # noqa: E731
                                    (_i(e.get("ante")) == ante and not e.get("boss"))])
        _same(lab, f"hand events before the Ante {ante} Boss", early(hc), early(ht), bad)
        tb = no_step([e for e in ht if _i(e.get("ante")) == ante and e.get("boss") and e["step"] < s])
        cb = no_step([e for e in hc if _i(e.get("ante")) == ante and e.get("boss")])[:len(tb)]
        _same(lab, f"Ante {ante} Boss hand events before S* (ordered partial check)", cb, tb, bad)
    return bad, True


def end_to_end_failures(lab: str, a: dict, b: dict, archive: bool) -> list[str]:
    """The row and every declared stream equal, timing removed, the lhf_* fields (every LHF game row carries them, zero
    without an F boss) out of the rows, and the hand-event step out when one side is archived."""
    flags = (a.get("identity") or {}).get("flags") or {}
    a, b = ({**g, "row": {k: v for k, v in g["row"].items() if k not in LHF_FIELDS}} for g in (a, b))
    if archive:
        a, b = ({**g, "hand_events": no_step(g.get("hand_events", []))} for g in (a, b))
    bad = c25.compare_games(lab, a, b, r28.declared_streams(CTRL, flags))
    if "lhf_exec" in a and "lhf_exec" in b:            # two treatment games (Linux vs Mac): the executed F actions too
        _same(lab, "lhf_exec rows", a.get("lhf_exec"), b.get("lhf_exec"), bad)
    return bad


# ------------------------------------------------------------------------------------------------ accounting and honesty
def progression_failures(lab: str, game: dict) -> list[str]:
    """Section 6: blind rows 1..n in the Small / Big / Boss order from Ante 1 (no skip), the ante never falls, no
    glyph redemption."""
    bad, bl = [], sorted(game.get("blinds", []), key=lambda b: int(b["blind_no"]))
    for i, b in enumerate(bl, 1):
        if (int(b["blind_no"]), _i(b.get("ante")), b.get("slot")) != (i, (i - 1) // 3 + 1, SLOTS[(i - 1) % 3]):
            bad.append(f"{lab}: blind row {i} is ({b.get('blind_no')}, Ante {b.get('ante')}, {b.get('slot')}), not the "
                       f"complete progression (a skip or an ante change)")
            break
    if rc.falling_ante(game):
        bad.append(f"{lab}: the ante falls within the game")
    if g := sorted({str(e.get("key")) for e in game.get("events", []) + game.get("hand_events", [])} & set(GLYPHS)):
        bad.append(f"{lab}: a glyph voucher {g}")
    return bad


def blind_row_failures(lab: str, game: dict) -> list[str]:
    """Review r2 H (and B's blind intervals against the game's steps): the blind rows support prefix accounting:
    blind_index equals blind_no, each [entry_step, end_step) integer and non-empty, the intervals increasing without
    overlap and inside the run's recorded steps, every blind before the last beaten, and the last blind's outcome the
    run's (beaten on a win, lost otherwise)."""
    bl = sorted(game.get("blinds", []), key=lambda b: _i(b.get("blind_no"), 0))
    span = [(b.get("entry_step"), b.get("end_step")) for b in bl]
    bad = []
    if any(b.get("blind_index") != b.get("blind_no") for b in bl):
        bad.append(f"{lab}: a blind row's blind_index is not its blind_no")
    steps = (game.get("row") or {}).get("steps")
    if not is_int(steps) or not all(is_int(e) and is_int(x) and 0 <= e < x <= steps for e, x in span) or \
            any(a[1] > b[0] for a, b in zip(span, span[1:])):
        bad.append(f"{lab}: blind step intervals are not integer, non-empty, increasing without overlap and inside "
                   f"the run's {steps!r} steps")
    if early := [b.get("blind_no") for b in bl[:-1] if b.get("outcome") != "beaten"]:
        bad.append(f"{lab}: blinds {early} end {[b.get('outcome') for b in bl[:-1] if b.get('outcome') != 'beaten']} "
                   f"before the last blind row")
    won = bool(_i((game.get("row") or {}).get("won"), 0))
    if bl and bl[-1].get("outcome") != ("beaten" if won else "lost"):
        bad.append(f"{lab}: the last blind ends {bl[-1].get('outcome')!r}, the run row says won {int(won)}")
    return bad


def lh_scope_failures(lab: str, game: dict, treatment: bool) -> list[str]:
    """Round 27's LH scope check, adapted for the treatment (Sol r2 should-fix): aside rows are not decisions; the
    remaining rows reconcile to lh_decisions = lh_replaced and lh_changed; face-down decisions are F rows only and
    number lh_face_down; every row at Antes 4-8 on PlayHand / Discard."""
    r, rows = game["row"], [x for x in game.get("lh_log", []) if not is_aside(x)]
    bad = []
    if not (len(rows) == _i(r.get("lh_decisions"), -1) == _i(r.get("lh_replaced"), -1)):
        bad.append(f"{lab}: LH rows {len(rows)}, lh_decisions {r.get('lh_decisions')}, lh_replaced {r.get('lh_replaced')}")
    if sum(_i(x.get("changed"), 0) for x in rows) != _i(r.get("lh_changed"), -1):
        bad.append(f"{lab}: changed rows {sum(_i(x.get('changed'), 0) for x in rows)} != lh_changed {r.get('lh_changed')}")
    down = [x for x in rows if _i(x.get("n_face_down"), 0) > 0]
    if any(not is_f(x) for x in down) or (not treatment and down):
        bad.append(f"{lab}: an LH decision with face-down cards outside an F row")
    if len(down) != _i(r.get("lh_face_down"), 0):
        bad.append(f"{lab}: {len(down)} face-down LH rows, lh_face_down {r.get('lh_face_down')}")
    for x in rows:
        if not 4 <= _i(x.get("ante"), 0) <= 8:
            bad.append(f"{lab}: an LH decision at Ante {x.get('ante')} (step {x.get('step')})")
        if str(x.get("net_type")) not in s20.LH_TYPES or str(x.get("lh_type")) not in s20.LH_TYPES:
            bad.append(f"{lab}: an LH decision on action types {x.get('net_type')} / {x.get('lh_type')}")
    return bad


def game_failures(lab: str, game: dict, k: int, d: int) -> list[str]:
    """Gate `accounting` for one game of either arm: Round 27's RR78 accounting, loopholes and exits (round27_check's
    TREAT is RR78, Antes 4-8) without its LH scope check, the adapted scope check, the progression, and termination
    (round28_check.termination_failures: blind counts, a win at 24, game_end, no truncation or dead end)."""
    job = {"agent": agent(k), "arm": rc.TREAT, "rows": [game["row"]],
           **{s: list(v) for s, v in game.items() if isinstance(v, list)}}
    try:
        with rc.scope(rc.antes_of(rc.TREAT)):
            bad = c25.rr_accounting_failures(lab, job, [d]) + c25.loophole_failures(lab, job) + \
                c25.exit_failures(lab, job, [d])[0]
        ao = collections.Counter(_i(f.get("ante")) for f in game.get("ao_log", []) if _i(f.get("ante")) in rc.LATE)
        xs = collections.Counter(_i(e.get("ante")) for e in rc.exits78(game))
        if ao != xs:
            bad.append(f"{lab}: agent exits at Antes 7-8 {dict(xs)}, AO firings there {dict(ao)}")
        bad += lh_scope_failures(lab, game, game.get("arm") == TREAT) + progression_failures(lab, game) + \
            r28.termination_failures(lab, game) + blind_row_failures(lab, game)
    except (KeyError, TypeError, ValueError, AttributeError, Refused) as e:
        bad = [f"{lab}: malformed game, a field the checks read is missing or wrong ({e!r})"]
    return bad


def honesty_failures(lab: str, game: dict, h2: bool = False) -> list[str]:
    """Gate `honesty` (3.7): the treatment's F rows and aside rows in scope with exactly the declared keys (no hidden
    identity can ride in another key), paths consistent, the lhf_* counters reconcile with the rows and the live checks
    equal the F rows; the live H2 evidence: with `h2` (the smoke) every F row's `h2_boards` equals its Scorer builds
    (`seeds`, at least one), else 0; the control carries no LHF trace."""
    r, bad = game["row"], []
    fr, ar = f_rows(game), aside_rows(game)
    if game.get("arm") != TREAT:
        if fr or ar or any(k in r for k in LHF_FIELDS) or any("lhf" in x for x in game.get("lh_log", [])):
            bad.append(f"{lab}: LHF rows or fields on the control")
        return bad
    allowed = {*L.lhr.DECISION_COLUMNS, "best_value", "best_score", *LHF_ROW_KEYS}
    for x in fr:
        if extra := sorted(set(x) - allowed):
            bad.append(f"{lab}: F row at step {x.get('step')} carries undeclared keys {extra}")
        if missing := sorted(set(LHF_ROW_KEYS) - set(x)):
            bad.append(f"{lab}: F row at step {x.get('step')} lacks {missing}")
        if x.get("blind_key") not in GATED or _i(x.get("ante")) not in F_ANTES:
            bad.append(f"{lab}: F row at step {x.get('step')} outside the F scope ({x.get('ante')}, {x.get('blind_key')})")
        hidden = _i(x.get("n_face_down"), 0) > 0 or _i(x.get("m_size"), 0) > 0
        if x.get("path") not in ("hidden", "plain") or (x.get("path") == "hidden") != hidden:
            bad.append(f"{lab}: F row at step {x.get('step')} path {x.get('path')!r} with {x.get('n_face_down')} face "
                       f"down and M {x.get('m_size')}")
        want_h2 = _i(x.get("seeds"), -1) if h2 else 0
        if _i(x.get("h2_boards"), -1) != want_h2 or (h2 and want_h2 < 1):
            bad.append(f"{lab}: F row at step {x.get('step')} has live H2 boards {x.get('h2_boards')!r}, expected "
                       f"{want_h2} ({'the smoke checks every Scorer build' if h2 else 'the check is off'})")
    for x in ar:
        if set(x) != set(ASIDE_KEYS) or x.get("reason") not in ASIDE_REASONS or x.get("blind_key") not in GATED or \
                _i(x.get("ante")) not in F_ANTES:
            bad.append(f"{lab}: malformed or out-of-scope aside row at step {x.get('step')}")
    bad += f_log_failures(lab, game)
    n_h = sum(1 for x in fr if x.get("path") == "hidden")
    want = {"lhf_decisions": len(fr), "lhf_hidden": n_h, "lhf_plain": len(fr) - n_h, "lhf_asides": len(ar),
            "lhf_live_checks": len(fr)}
    if got := {k: r.get(k) for k, v in want.items() if _i(r.get(k), -1) != v}:
        bad.append(f"{lab}: lhf counters {got}, rows give {want}")
    return bad


# ------------------------------------------------------------------------------------------------ pins and manifests
def want_identity(k: int, arm: str) -> dict:
    rec = gameplay(r28.recorded_identity(k))
    return rec if arm == CTRL else {**rec, "lhf": L.config(*rss.ARMS[TREAT]["lh_var"][:2])}


def pin_failures(games: dict, platform_of, thresholds_of) -> list[str]:
    bad, seen = [], set()
    for (k, d), g in sorted(games.items()):
        key = (k, g["arm"], g["file"], canonical(g["identity"]))
        if key in seen:
            continue
        seen.add(key)
        got, lab = g["identity"] or {}, f"copy {k} {g['arm']} ({g['file']})"
        want = want_identity(k, g["arm"])
        if canonical(gameplay(got)) != canonical(want):
            bad.append(f"{lab}: gameplay identity differs in {sc.differing_keys(gameplay(got), want)}")
        if got.get("model_sha256") != PINS[k]:
            bad.append(f"{lab}: model sha256 {str(got.get('model_sha256'))[:16]} is not the pin {PINS[k][:16]}")
        plat = platform_of(g["file"])
        if plat not in PLATFORM_ENGINES or canonical(got.get("engine")) != canonical(PLATFORM_ENGINES[plat]):
            bad.append(f"{lab}: engine {got.get('engine')} is not the {plat} wheel")
        if canonical(thresholds_of(g["file"])) != canonical(r28.recorded_identity(k).get("thresholds")):
            bad.append(f"{lab}: thresholds are not Round 27's")
    return bad


def out_platform(o: dict) -> str | None:
    return c22.engine_platform(o["manifest"].get("engine"))


def admission_sha256(m: dict) -> str | None:
    """The sha256 of the admission rust_shop_panel.round29_precheck derives for this manifest's route, single arm and
    lists (or the panel's range over its agents); None when the manifest cannot carry one."""
    deals, arms = m.get("deals") or {}, m.get("arms") or []
    if len(arms) != 1 or not m.get("round29"):
        return None
    try:
        per = deals["lists"] if isinstance(deals.get("lists"), dict) else \
            {a: list(range(int(deals["offset"]), int(deals["offset"]) + int(deals["n"]))) for a in m.get("agents") or []}
        doc = rsp.round29_admission_doc(m["round29"], arms[0], per)
    except (KeyError, TypeError, ValueError):
        return None
    return hashlib.sha256(json.dumps(doc, sort_keys=True).encode()).hexdigest()


def manifest_failures(outs: list[dict], head: str, route: str, inputs: dict | None = None) -> list[str]:
    """The strict Round 29 manifest: build head, route, admission hash, no scorer override, a platform wheel, one
    dependency set, the identities the games', and (when given) the input hashes the route was launched under."""
    bad, deps = [], set()
    for o in outs:
        m, lab = o["manifest"], o["path"]
        if m.get("git") != head:
            bad.append(f"{lab}: manifest git {m.get('git')} is not the build head {head}")
        if m.get("round29") != route or "round27" in m or "round28" in m:
            bad.append(f"{lab}: manifest route {m.get('round29')!r}, expected {route!r} (no other round's tag)")
        if m.get("admission_sha256") != admission_sha256(m):
            bad.append(f"{lab}: manifest admission_sha256 {str(m.get('admission_sha256'))[:16]} is not the admission "
                       f"its route, arm and deals give")
        if m.get("scorer_overrides") != []:
            bad.append(f"{lab}: scorer overrides {m.get('scorer_overrides')}")
        if out_platform(o) is None:
            bad.append(f"{lab}: manifest engine {m.get('engine')} is not a platform wheel")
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


def new_gates() -> dict[str, list[str]]:
    return {g: [] for g in GATES}


def status_of(gates: dict) -> str:
    return PASS if not any(gates.values()) else INVALID


def gate_lines(gates: dict, redact: bool = False) -> list[str]:
    out = []
    for g in GATES:
        xs = sorted({r28._redact(x) for x in gates[g]}) if redact else gates[g]  # noqa: SLF001
        out += [f"FAIL [{g}] {x}" for x in xs[:20]] + ([f"... {len(xs) - 20} more [{g}]"] if len(xs) > 20 else [])
    return out + ["gates: " + ", ".join(f"{g} {'PASS' if not gates[g] else 'FAIL'}" for g in GATES)]


def out_complete_failures(o: dict) -> list[str]:
    """Round 27's per-out completeness, with the parsed-list digest recomputed from the manifest's own lists and equal
    to both declarations (the manifest's list_sha256 and the results' deal_list_sha256; review r2 E)."""
    bad = rc.out_complete_failures(o)
    deals = o["manifest"].get("deals") or {}
    if "lists" in deals:
        try:
            sha = rsp.deal_list_sha(deals["lists"])
        except (TypeError, ValueError) as e:
            return bad + [f"{o['path']}: manifest lists unreadable ({e})"]
        if not sha == deals.get("list_sha256") == o["doc"].get("deal_list_sha256"):
            bad.append(f"{o['path']}: the manifest lists hash {sha[:16]}, declared {str(deals.get('list_sha256'))[:16]}"
                       f" (manifest) and {str(o['doc'].get('deal_list_sha256'))[:16]} (results)")
    return bad


def list_binding_failures(outs: list[dict], files: dict[str, dict[int, list[int]]], what: str) -> list[str]:
    """Each out played one of the given list files (`files`: the sha256 of its bytes -> its parse) and its manifest's
    lists are that file's parse exactly, pair multiplicity included (review r2 E)."""
    bad = []
    for o in outs:
        deals = o["manifest"].get("deals") or {}
        parsed = files.get(deals.get("file_sha256"))
        if parsed is None:
            bad.append(f"{o['path']}: played a list file other than the {what} ({str(deals.get('file_sha256'))[:16]})")
            continue
        mine = collections.defaultdict(list)
        try:
            for ag, v in (deals.get("lists") or {}).items():
                mine[copy_of(ag)] += [int(x) for x in v]
        except (Refused, TypeError, ValueError, AttributeError) as e:
            bad.append(f"{o['path']}: manifest lists unreadable ({e})")
            continue
        if {k: sorted(v) for k, v in mine.items() if v} != {k: sorted(v) for k, v in parsed.items() if v}:
            bad.append(f"{o['path']}: its manifest lists are not the {what}'s parse (pairs with multiplicity)")
    return bad


def games_of(jobs: list[tuple[str, dict]], arm: str) -> tuple[dict, list[str]]:
    """round28_check.games_of plus each game's `lhf_exec` records (an LHF job's own stream; stream_failures requires
    it in every treatment job)."""
    games, dup = r28.games_of(jobs, arm)
    for f, j in jobs:
        if j.get("arm") == arm and isinstance(j.get("lhf_exec"), list):
            per = by_seed(j["lhf_exec"])
            for r in j.get("rows", []):
                g = games.get((copy_of(j["agent"]), int(r["seed"])))
                if g is not None and g["file"] == f:
                    g["lhf_exec"] = per.get(int(r["seed"]), [])
    return games, dup


def arm_checks(outs: list[dict], arm: str, want: set, head: str, route: str, gates: dict,
               inputs: dict | None = None, platform: str | None = None) -> dict:
    """complete, streams, pins and each game's accounting and honesty for one arm's outs against the expected
    (copy, deal) set `want`; returns {(copy, deal): game}. `platform`: the machine the outs must have run on."""
    h2 = route == "smoke"                              # the live H2 check: on in the smoke only, recorded in the manifest
    inputs = {**(inputs or {}), "h2_check": "1" if h2 else "0"}
    jobs = out_jobs(outs)
    games, dup = games_of(jobs, arm)
    gates["complete"] += dup + r28.other_arm_failures(outs, arm)
    for o in outs:
        gates["complete"] += out_complete_failures(o)
        if platform is not None and out_platform(o) != platform:
            gates["pins"].append(f"{o['path']}: ran on {out_platform(o)}, scheduled on {platform}")
    gates["complete"] += set_failures(f"{arm} games played vs the expected pairs", want, set(games))
    gates["streams"] += r28.stream_failures(arm, jobs)
    plat = {o["path"]: out_platform(o) for o in outs}
    gates["pins"] += pin_failures(games, plat.get, r28.thresholds_map(outs).get) + \
        manifest_failures(outs, head, route, inputs)
    if not gates["streams"]:
        for (k, d) in sorted(want & set(games)):
            lab = f"copy {k} {arm} deal {d}"
            gates["accounting"] += game_failures(lab, games[(k, d)], k, d) + hand_step_failures(lab, games[(k, d)])
            gates["honesty"] += honesty_failures(lab, games[(k, d)], h2)
    return games


def pair_gates(gates: dict, ref: dict, treat: dict, keys, archive: bool, stats: collections.Counter) -> None:
    """Prefix identity on eligible pairs, end to end on the others (the skip check), over the treated pairs `keys`."""
    if gates["streams"]:
        return
    for k, d in sorted(keys):
        c, t, lab = ref.get((k, d)), treat.get((k, d)), f"copy {k} deal {d}"
        if c is None or t is None:
            continue                                  # gate complete reports it
        try:
            if eligible(c):
                pb, ex = prefix_failures(lab, c, t, archive)
                gates["prefix"] += pb
                stats["exposed" if ex else "no_change"] += 1
            else:
                gates["end_to_end"] += end_to_end_failures(f"{lab} (skip check)", c, t, archive)
                stats["skip_checked"] += 1
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            gates["prefix"].append(f"{lab}: pair unreadable ({e!r})")


# ------------------------------------------------------------------------------------------------ reference worlds
def read_pin_file(pins) -> dict[str, str]:
    return {p: sha for sha, p in rc.read_pins(pins)}


def load_files(pins, archive: Path, paths) -> tuple[list[tuple[str, dict]], dict]:
    """(jobs, {file: thresholds}) of exactly the pinned `paths`, each hash checked against the pin file."""
    want, jobs, th = read_pin_file(pins), [], {}
    for p in paths:
        if p not in want:
            raise Refused(f"{p} is not in the pin list {pins}")
        doc, raw = c22.read_results_file(archive / p)
        if hashlib.sha256(raw).hexdigest() != want[p]:
            raise Refused(f"{archive / p}: sha256 is not the pinned {want[p][:16]}")
        jobs += [(p, j) for j in doc["results"]]
        th[p] = doc.get("thresholds")
    return jobs, th


def check_repo_pins(pins) -> None:
    want = read_pin_file(pins)
    for p in REPO_PINS:
        if want.get(p) != rf.content_sha256(ROOT / p):        # fill.csv may be stored .csv.gz (data_csv_gz)
            raise Refused(f"{p}: sha256 {rf.content_sha256(ROOT / p)[:16]} is not the pinned {str(want.get(p))[:16]}")


def ckpt_seconds(files) -> dict[tuple[int, str, int], float]:
    """{(copy, arm, deal): seconds} from checkpoint lines (the per-game worker seconds S5 uses)."""
    import gzip
    out = {}
    for f in files:
        f = Path(f)
        k = copy_of(f.name.split("+ov2_")[0] + "+ov2")                  # shop13c_sK+ov2_<arm>[_partXofY].jsonl[.gz]
        arm = f.name.split("+ov2_")[1].split("_part")[0].split(".jsonl")[0]
        op = gzip.open if f.suffix == ".gz" else open
        with op(f, "rt") as fh:
            for line in fh:
                if line.strip():
                    d = json.loads(line)
                    out.setdefault((k, arm, int(d["row"]["seed"])), float(d.get("seconds") or 0.0))
    return out


def ckpt_timings(files, want: set, games: dict, only_want: bool) -> tuple[dict, list[str]]:
    """S5's per-game worker seconds (section 7, review must-fix 7): {(copy, arm, deal): seconds} for exactly the
    `want` games, from checkpoint lines named <agent>_<arm>[_partXofY].jsonl[.gz]. Each wanted game has one line, with
    positive finite seconds, whose row and identity equal the checked merged game's (`games`, same key); with
    `only_want`, a line for any other game fails too (new outs; an archive folder holds other arms)."""
    import gzip
    seen = collections.defaultdict(list)
    for f in files:
        f = Path(f)
        k = copy_of(f.name.split("+ov2_")[0] + "+ov2")
        arm = f.name.split("+ov2_")[1].split("_part")[0].split(".jsonl")[0]
        op = gzip.open if f.suffix == ".gz" else open
        with op(f, "rt") as fh:
            for line in fh:
                if line.strip():
                    d = json.loads(line)
                    seen[(k, arm, int(d["row"]["seed"]))].append(d)
    out, bad = {}, []
    for key in sorted(want):
        lines = seen.get(key, [])
        if len(lines) != 1:
            bad.append(f"timing: copy {key[0]} {key[1]} deal {key[2]} has {len(lines)} checkpoint lines, not one")
            continue
        d, g = lines[0], games.get(key) or {}
        sec = d.get("seconds")
        if not (isinstance(sec, (int, float)) and not isinstance(sec, bool) and math.isfinite(sec) and sec > 0):
            bad.append(f"timing: copy {key[0]} {key[1]} deal {key[2]} has seconds {sec!r}")
            continue
        if canonical(d.get("row")) != canonical(g.get("row")) or canonical(d.get("identity")) != canonical(
                g.get("identity")):
            bad.append(f"timing: copy {key[0]} {key[1]} deal {key[2]}: the checkpoint line is not the checked game")
            continue
        out[key] = float(sec)
    if only_want and (extra := sorted(set(seen) - set(want))):
        bad.append(f"timing: checkpoint lines for {len(extra)} games outside the expected set, e.g. {extra[:3]}")
    return out, bad


def archive_ckpt(archive: Path, folders) -> list[Path]:
    """The checkpoint files of archive `folders`, each hash checked against the archive's own sha256.txt."""
    known = r28.archive_list(archive)
    files = []
    for fo in folders:
        for f in sorted((archive / fo / "ckpt").glob("*.jsonl*")):
            p = f.relative_to(archive).as_posix()
            if known.get(f"./{p}", known.get(p)) != sha256_file(f):
                raise Refused(f"{f}: not the archive's recorded sha256")
            files.append(f)
    return files


def reference_failures(label: str, jobs: list[tuple[str, dict]], games: dict) -> list[str]:
    """Section 7's archive checks on reference games: every declared stream present, then per game the accounting,
    progression and termination (a Round 27 control fill under Round 27's own RR scope, Antes 4-6)."""
    bad = r28.stream_failures(label, jobs)
    if bad:
        return bad
    for (k, d), g in sorted(games.items()):
        lab = f"{label} copy {k} deal {d} ({g['arm']})"
        if g["arm"] == R27_CTRL:
            try:
                ex, acc = rc.game_failures({(k, d): g}, k, rc.CTRL, [d])
                bad += ex + acc + progression_failures(lab, g) + r28.termination_failures(lab, g) + \
                    blind_row_failures(lab, g)
            except (KeyError, TypeError, ValueError, AttributeError, Refused) as e:
                bad.append(f"{lab}: malformed game ({e!r})")
        else:
            bad += game_failures(lab, g, k, d)
    return bad


def stage_a_world(pins, archive: Path) -> tuple[dict, dict, list[str]]:
    """(world {(copy, deal): game}, provenance {(copy, deal): 'played' | 'control_fill'}, failures): the Round 27
    Stage B world on 966000-966599 rebuilt from the pinned chunks under Round 27's rules (module docstring)."""
    check_repo_pins(pins)
    jobs, th = load_files(pins, archive, STAGE_A_FILES)
    c27, bad = r28.games_of(jobs, R27_CTRL)
    t27, bad2 = r28.games_of(jobs, CTRL)
    bad += bad2 + set_failures("Round 27 control games", {(k, d) for k in COPIES for d in STAGE_A}, set(c27))
    if bad:
        return {}, {}, bad
    want = set()
    for i, ch in enumerate(R27_CHUNKS):
        deals = range(STAGE_A.start + CHUNK * i, STAGE_A.start + CHUNK * (i + 1))
        want |= keyset(rc.expected_treatment(c27, COPIES, deals, "B"))
    bad += set_failures("Round 27 played LH2RR78AOa4 games vs Round 27's listed pairs", want, set(t27))
    if want - set(t27):                                # the recorded failure, not a KeyError (review r3 should-fix)
        return {}, {}, bad
    bad += rc.pin_failures(c27, R27_CTRL, lambda f: "mac", th.get) + rc.pin_failures(t27, CTRL, lambda f: "mac", th.get)
    world = {key: (t27[key] if key in want else c27[key]) for key in c27}
    prov = {key: "played" if key in want else "control_fill" for key in c27}
    bad += reference_failures("Stage A reference", [(f, j) for f, j in jobs if
                                                    j["arm"] == CTRL or j["arm"] == R27_CTRL], world)
    fill = {}
    for k, p in zip(COPIES, R27_FILL):
        for r in csv.DictReader(rf.open_text(ROOT / p)):
            fill[(k, int(r["seed"]))] = r["source"]
    if fill != prov:
        bad.append(f"rebuilt provenance differs from fill.csv on {len(set(fill.items()) ^ set(prov.items()))} entries")
    return world, prov, bad


def smoke_world(pins, archive: Path) -> tuple[dict, list[str]]:
    """The Round 27 Stage A LH2RR78AOa4 games (1,178 played on 964000-965249), pinned."""
    jobs, th = load_files(pins, archive, (SMOKE_FILE,))
    g, bad = r28.games_of(jobs, CTRL)
    bad += rc.pin_failures(g, CTRL, lambda f: "mac", th.get) + reference_failures("smoke reference", jobs, g)
    if out := sorted(x for x in g if x[1] not in SMOKE_WORLD):
        bad.append(f"smoke reference games outside 964000-965249: {out[:5]}")
    return g, bad


def r27_skip_pairs(ref: dict) -> set[tuple[int, int]]:
    """Round 27 Stage A's played skip pairs: no agent shop exit at Ante 7-8 (Round 27 ineligible)."""
    return {key for key, g in ref.items() if not rc.eligible(g)}


def smoke_lists(ref: dict) -> tuple[dict[int, list[int]], dict[int, list[int]]]:
    """(initial list, extension) of section 7's smoke (module docstring)."""
    el = {k: sorted((d for (kk, d), g in ref.items() if kk == k and eligible(g)), key=lambda d: h("r29smoke", k, d))
          for k in COPIES}
    skip = sorted(((k, d) for k, d in r27_skip_pairs(ref) if not eligible(ref[(k, d)])),
                  key=lambda x: h("r29smokeskip", *x))[:SMOKE_SKIP]
    first = {k: sorted(el[k][:SMOKE_SPLIT[k]] + [d for kk, d in skip if kk == k]) for k in COPIES}
    ext = {k: sorted(el[k][SMOKE_SPLIT[k]:2 * SMOKE_SPLIT[k]]) for k in COPIES}
    return first, ext


def stage_a_lists(world: dict) -> tuple[dict[int, list[int]], dict[int, list[int]], set, set]:
    """(treatment list, control rerun list, eligible pairs, skip-check pairs) of Stage A (module docstring)."""
    el = {key for key, g in world.items() if eligible(g)}
    skip, rerun = set(), {}
    for k in COPIES:
        ine = [d for d in STAGE_A if (k, d) not in el and int(world[(k, d)]["row"]["blinds"]) >= SKIP_MIN_BLINDS]
        skip |= {(k, d) for d in sorted(ine, key=lambda d: h("r29skipA", k, d))[:SKIP_A_EACH]}
        ranked = sorted(STAGE_A, key=lambda d: h("r29rerunA", k, d))
        a = [d for d in ranked if (k, d) in el][:RERUN_EACH]
        b = [d for d in ranked if (k, d) not in el and int(world[(k, d)]["row"]["blinds"]) >= RERUN_MIN_BLINDS][:RERUN_EACH]
        rerun[k] = sorted(a + b)
    treat = {k: sorted(d for kk, d in el | skip if kk == k) for k in COPIES}
    return treat, rerun, el, skip


def stage_b_list(ctrl: dict, copies, deals) -> dict[int, list[int]]:
    """Section 8: eligible pairs plus the skip-check sample, from a validated chunk control."""
    return {k: [d for d in deals if eligible(ctrl[(k, d)]) or (int(ctrl[(k, d)]["row"]["blinds"]) >= SKIP_MIN_BLINDS
                                                             and int(h("r29skipB", k, d), 16) % 10 == 0)]
            for k in copies}


def pairs_tsv_text(world: dict, prov: dict) -> str:
    rows = sorted(key for key, g in world.items() if eligible(g))
    return "copy\tdeal\treference\n" + "".join(f"{k}\t{d}\t{prov[(k, d)]}\n" for k, d in rows)


# ------------------------------------------------------------------------------------------------ measures
def interval(v) -> dict:
    return r28.interval(np.asarray(v, dtype=float))


def deal_diff(ref: dict, world: dict, copies, deals) -> dict:
    """D_A / P: per deal the copy-mean of (treatment world - reference) blinds; mean, sd, 95% interval; per copy."""
    m = np.array([[float(world[(k, d)]["row"]["blinds"]) - float(ref[(k, d)]["row"]["blinds"]) for d in deals]
                  for k in copies])
    out = interval(m.mean(axis=0))
    out["copies"] = [{"copy": k, **interval(m[i])} for i, k in enumerate(copies)]
    return out


def delta1(ref: dict, world: dict, copies, deals) -> dict:
    """Section 5's Δ1 (Sol r1 B6) on the first F fight's loss; matched entries are a gate, checked before this."""
    Y = np.zeros(len(deals))
    m = np.zeros(len(deals))
    for i, d in enumerate(deals):
        for k in copies:
            c = ref[(k, d)]
            if eligible(c):
                Y[i] += first_f_lost(world[(k, d)]) - first_f_lost(c)
                m[i] += 1
    if m.sum() == 0:
        return {"delta1": None, "half_width": None, "n": len(deals), "pairs": 0}
    d1 = float(Y.sum() / m.sum())
    U = Y - d1 * m
    hw = Z95 * math.sqrt(len(deals) * float(U.var(ddof=1))) / float(m.sum()) if len(deals) > 1 else 0.0
    return {"delta1": d1, "half_width": hw, "lower": d1 - hw, "upper": d1 + hw, "n": len(deals), "pairs": int(m.sum())}


def exposure(ref: dict, treat: dict, copies) -> dict:
    out = {}
    for k in copies:
        el = [key for key, g in ref.items() if key[0] == k and eligible(g)]
        out[str(k)] = {"eligible": len(el), "exposed": sum(1 for key in el if key in treat and exposed(treat[key]))}
    return out


def loss_share(games: dict) -> dict:
    """F fights met / lost by ante and boss."""
    met, lost = collections.Counter(), collections.Counter()
    for g in games.values():
        for b in f_fights(g):
            key = f"{b['ante']}|{b['blind_key']}"
            met[key] += 1
            lost[key] += int(b.get("outcome") != "beaten")
    return {key: {"met": met[key], "lost": lost[key], "share": lost[key] / met[key]} for key in sorted(met)}


def first_f_by_boss(games: dict) -> dict:
    out = collections.defaultdict(lambda: [0, 0])
    for g in games.values():
        if (b := first_f(g)) is not None:
            out[b["blind_key"]][0] += 1
            out[b["blind_key"]][1] += int(b.get("outcome") != "beaten")
    return {key: {"met": v[0], "lost": v[1]} for key, v in sorted(out.items())}


def q(v: list[float]) -> dict:
    return {"n": len(v), "mean": float(np.mean(v)) if v else None, "median": float(np.median(v)) if v else None,
            "p90": float(np.percentile(v, 90)) if v else None, "max": float(max(v)) if v else None}


def reprice(games: dict, secs: dict) -> dict:
    """The smoke's repricing measures on one machine (plan section 7, descriptive only: no gate, not S5): per F
    decision on each scoring path, seconds, Scorer builds (`seeds`) and |C|; per game, the worker seconds (`secs`,
    checkpoint seconds by (copy, arm, deal)), F decisions, builds and F seconds."""
    rows = {p: [x for g in games.values() for x in f_rows(g) if x.get("path") == p] for p in ("hidden", "plain")}
    num = lambda xs, f: [float(f(x)) for x in xs]  # noqa: E731
    return {"per_decision": {p: {"seconds": q(num(xs, lambda x: x.get("seconds") or 0.0)),
                                 "builds": q(num(xs, lambda x: _i(x.get("seeds"), 0))),
                                 "candidates": q(num(xs, lambda x: _i(x.get("n_cand"), 0)))} for p, xs in rows.items()},
            "per_game": {"games": len(games), "seconds": q(list(secs.values())),
                         "f_decisions": q([float(len(f_rows(g))) for g in games.values()]),
                         "builds": q([float(sum(_i(x.get("seeds"), 0) for x in f_rows(g))) for g in games.values()]),
                         "f_seconds": q([float(sum(x.get("seconds") or 0.0 for x in f_rows(g)))
                                        for g in games.values()])}}


def lhf_measures(treat: dict) -> dict:
    """Per F decision: seconds, Scorer builds (`seeds`), |C| and v_gap; paths and shortcuts; asides by reason; guard
    drops by boss."""
    rows = [x for g in treat.values() for x in f_rows(g)]
    drops = collections.defaultdict(lambda: {"mark": 0, "order": 0, "rows": 0})
    for x in rows:
        dd = drops[x.get("blind_key")]
        dd["rows"] += 1
        dd["mark"] += int(_i(x.get("guard_mark"), 1) == 0)
        dd["order"] += int(_i(x.get("guard_order"), 1) == 0)
    hid = [x for x in rows if x.get("path") == "hidden"]
    return {"f_rows": len(rows), "changed": sum(_i(x.get("changed"), 0) for x in rows),
            "paths": dict(collections.Counter(x.get("path") for x in rows)),
            "shortcuts": dict(collections.Counter(x.get("shortcut") or "" for x in hid)),
            "seconds_per_decision": q([float(x.get("seconds") or 0.0) for x in hid]),
            "builds_per_decision": q([float(_i(x.get("seeds"), 0)) for x in hid]),
            "candidates": q([float(_i(x.get("n_cand"), 0)) for x in hid]),
            "v_gap": q([float(x["v_gap"]) for x in hid if float(x.get("v_gap", -1)) >= 0]),
            "m_nonempty": sum(1 for x in rows if _i(x.get("m_size"), 0) > 0),
            "asides": dict(collections.Counter(x.get("reason") for g in treat.values() for x in aside_rows(g))),
            "guard_drops": {key: dict(v) for key, v in sorted(drops.items())}}


def win_diff(ref: dict, world: dict, copies, deals) -> dict:
    m = np.array([[float(world[(k, d)]["row"]["won"]) - float(ref[(k, d)]["row"]["won"]) for d in deals]
                  for k in copies])
    return {**interval(m.mean(axis=0)),
            "per_copy": {str(k): {"gained": int((m[i] > 0).sum()), "lost": int((m[i] < 0).sum())}
                         for i, k in enumerate(copies)}}


def measures(ref: dict, treat: dict, copies, deals) -> dict:
    world = {key: treat.get(key, g) for key, g in ref.items()}
    return {"P": deal_diff(ref, world, copies, deals), "delta1": delta1(ref, world, copies, deals),
            "exposure": exposure(ref, treat, copies), "wins": win_diff(ref, world, copies, deals),
            "loss_share": {"reference": loss_share(ref), "treatment": loss_share(world)},
            "first_f_by_boss": {"reference": first_f_by_boss(ref), "treatment": first_f_by_boss(world)},
            "lhf": lhf_measures(treat)}


def sizing_n(s_a: float) -> dict:
    s_plan = S_MARGIN * s_a
    raw = math.ceil(N_COEF * s_plan ** 2 / TARGET ** 2 - 1e-9)      # 1e-9: float noise at an exact integer
    return {"s_A": s_a, "s_plan": s_plan, "n_raw": raw, "N": max(N_MIN, -(-raw // N_STEP) * N_STEP)}


def exposure_floor(e_min: int, n: int) -> int:
    return math.ceil(0.5 * e_min * n / len(STAGE_A) - 1e-12)


def stop_rules(M: dict, n: int, secs: dict, e: float, q: float) -> dict:
    """S1-S5 (section 7) on valid Stage A evidence; unrounded values."""
    ex = M["exposure"]
    pooled = sum(v["exposed"] for v in ex.values())
    n_el = sum(v["eligible"] for v in ex.values())
    hours = n * (3 * secs["c"] + e * secs["t"] + q * secs["u"]) * S5_OVERHEAD / (S5_WORKERS * 3600)
    P, D1 = M["P"], M["delta1"]
    return {"S1": {"exposed": pooled, "eligible": n_el, "copies": ex,
                   "fired": pooled < S1_POOLED * n_el or any(v["exposed"] < S1_COPY * v["eligible"] for v in ex.values())},
            "S2": {"upper": P["upper"], "fired": P["upper"] < 0},
            "S3": {"delta1": D1["delta1"], "bound": S3_MAX, "fired": D1["delta1"] is None or D1["delta1"] > S3_MAX},
            "S4": {"upper": P["upper"], "bound": S4_MIN, "fired": P["upper"] < S4_MIN},
            "S5": {"N": n, "hours": hours, "inputs": {**secs, "e": e, "q": q, "overhead": S5_OVERHEAD,
                                                      "workers": S5_WORKERS},
                   "fired": n > S5_N or hours > S5_HOURS}}


def sizing_record(M: dict, sz: dict, rules: dict, head: str, inputs: dict) -> dict:
    """The logged sizing record (section 8) rust_shop_panel.round29_n reads: PASS evidence, `go` only when no stop
    fired, N, the stops, e_min and the HELPS exposure floor, the projected Mac hours and S5's inputs."""
    fired = [n for n, r in rules.items() if r["fired"]]
    e_min = min(v["exposed"] for v in M["exposure"].values())
    return {"tool": SIZING_TOOL, "status": PASS, "go": not fired, "build_head": head, **sz,
            "stop_rules": {n: bool(r["fired"]) for n, r in rules.items()}, "stops_fired": fired, "e_min": e_min,
            "exposure_floor": exposure_floor(e_min, sz["N"]), "deals": [STAGE_B.start, STAGE_B.start + sz["N"]],
            "council_confirms": sz["N"] > N_AUTO, "projected_hours": rules["S5"]["hours"],
            "s5_inputs": rules["S5"]["inputs"], "readout_inputs": inputs}


def verdict(valid: bool, lower: float, upper: float, exposed_ok: bool) -> str:
    return rc.verdict(valid, lower, upper, exposed_ok)


def route_of(v: str, upper: float) -> str:
    if v == HURTS or (v == NMR and upper < TARGET):
        return ROUTES["LOW"]
    return ROUTES[v]


# ------------------------------------------------------------------------------------------------ documents
def write_doc(path, doc: dict) -> Path:
    p = resolve(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(s10.text_json(doc))
    return p


def receipt_path(report) -> Path:
    p = resolve(report)
    return p.with_name(p.stem + ".receipt.json")


def no_receipt_yet(report) -> None:
    if receipt_path(report).exists():
        raise Refused(f"{rel(receipt_path(report))} exists: a gate's receipt is written once (give a new --out)")


def write_receipt(gate: str, report, head: str, binds: dict, outs: list[dict], inputs: dict) -> Path:
    """The gate's receipt (only on PASS, created once beside the report): what rust_shop_panel.round29_receipt reads."""
    rp, rep = receipt_path(report), resolve(report)
    doc = {"tool": RECEIPT_TOOL, "gate": gate, "status": PASS, "build_head": head, "binds": binds,
           "outs": [o["path"] for o in outs], "inputs": {**inputs, "outs": [o["sha256"] for o in outs]},
           "report": rel(rep), "report_sha256": sha256_file(rep)}
    with open(rp, "x") as f:
        f.write(s10.text_json(doc))
    print(f"receipt {gate} -> {rel(rp)} sha256 {sha256_file(rp)}")
    return rp


def logged_doc(path, sha: str, what: str) -> dict:
    raw = resolve(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise Refused(f"{path}: sha256 is not the logged {what} {sha[:16]}")
    return json.loads(raw)


def passed_sizing(path, sha: str, head: str) -> dict:
    sz = logged_doc(path, sha, "sizing record")
    try:
        rsp.round29_n(sz, head)
    except SystemExit as e:
        raise Refused(str(e)) from None
    return sz


# ------------------------------------------------------------------------------------------------ commands
def cmd_pin_archive(a) -> int:
    archive = Path(a.archive).expanduser()
    known = r28.archive_list(archive)
    bad, lines = [], []
    for p in (*STAGE_A_FILES, SMOKE_FILE):
        got = sha256_file(archive / p) if (archive / p).exists() else None
        if got is None or known.get(f"./{p}", known.get(p)) != got:
            bad.append(f"{p}: file {got}, archive list {known.get(f'./{p}', known.get(p))}")
        lines.append(f"{got}  {p}\n")
    lines += [f"{rf.content_sha256(ROOT / p)}  {p}\n" for p in REPO_PINS]
    if bad:
        print("\n".join(bad + ["pin-archive: FAIL (nothing written)"]))
        return 1
    out = resolve(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(lines))
    print(f"pin-archive: {len(lines)} files -> {rel(out)} sha256 {sha256_file(out)}")
    return 0


def cmd_lists(a) -> int:
    archive = Path(a.archive).expanduser()
    world, prov, bad = stage_a_world(a.pins, archive)
    ref, bad2 = smoke_world(a.pins, archive)
    bad += bad2
    if bad:
        print("\n".join(bad + ["lists: FAIL (nothing written)"]))
        return 1
    od = resolve(a.out_dir)
    od.mkdir(parents=True, exist_ok=True)
    text = pairs_tsv_text(world, prov)
    if PAIRS_TSV.exists() and PAIRS_TSV.read_text() != text:
        print(f"lists: FAIL (the rebuilt eligible pairs differ from {rel(PAIRS_TSV)})")
        return 1
    treat, rerun, el, skip = stage_a_lists(world)
    first, ext = smoke_lists(ref)
    (od / "pairs.tsv").write_text(text)
    for name, lists in (("smoke.txt", first), ("smoke_ext.txt", ext), ("stageA_treatment.txt", treat),
                        ("stageA_rerun.txt", rerun)):
        (od / name).write_text(list_text(lists))
        print(f"{rel(od / name)}: {sum(len(v) for v in lists.values())} pairs "
              f"({', '.join(f'copy {k} {len(v)}' for k, v in lists.items())}); sha256 {sha256_file(od / name)}")
    n_pl = sum(1 for key in el if prov[key] == "played")
    print(f"Stage A eligible {len(el)} (played reference {n_pl}, control fill {len(el) - n_pl}); skip check {len(skip)}; "
          f"pairs.tsv sha256 {sha256_file(od / 'pairs.tsv')}")
    return 0


def h2_failures(label: str, outs: list[dict], games: dict) -> list[str]:
    """Section 7's live H2 gate for one smoke machine: every out ran with the check on (its manifest's `h2_check`), and
    its F rows checked as many boards as their Scorer builds, at least one."""
    bad = [f"{label}: {o['path']} ran with the live H2 check {((o['manifest'].get('inputs') or {}).get('h2_check'))!r}"
           for o in outs if (o["manifest"].get("inputs") or {}).get("h2_check") != "1"]
    rows = [x for g in games.values() for x in f_rows(g)]
    checked, builds = sum(_i(x.get("h2_boards"), 0) for x in rows), sum(_i(x.get("seeds"), 0) for x in rows)
    if not rows or checked < 1 or checked != builds:
        bad.append(f"{label}: live H2 evidence {checked} boards on {len(rows)} F rows ({builds} Scorer builds)")
    return bad


def finalized_failures(o: dict) -> list[str]:
    """A smoke out's finalization (plan section 10, review must-fix 5): finalize_panel.py OUT --list FILE ran on it, so
    finalized.json holds the raw-list evidence for the list its manifest pinned (file sha256, lists hash, pairs) and the
    compressed read-back of results.json (the bytes read here) and of every checkpoint read here."""
    import finalize_panel as fp
    p = resolve(o["path"])
    f = p / "finalized.json"
    if not f.exists() or (p / "results.json").exists():
        return [f"{o['path']}: not finalized (finalize_panel.py OUT --list FILE, then the compressed results)"]
    rec, deals = json.loads(f.read_text()), o["manifest"].get("deals") or {}
    bad, ev = [], rec.get(fp.LIST_KEY) or {}
    n = sum(len(v) for v in (deals.get("lists") or {}).values()) * len(o["manifest"].get("arms") or [])
    if (ev.get("file_sha256"), ev.get("list_sha256"), ev.get("pairs")) != (deals.get("file_sha256"),
                                                                          deals.get("list_sha256"), n):
        bad.append(f"{o['path']}: finalized.json lacks the raw-list evidence of its pinned list ({ev})")
    if (rec.get("results.json") or {}).get("gz_sha256") != o["sha256"]:
        bad.append(f"{o['path']}: the results read here are not the finalized, read-back results.json.gz")
    for ck in o["ckpt"]:
        name = Path(ck).name
        if not name.endswith(".gz") or (rec.get(f"ckpt/{name[:-3]}") or {}).get("gz_sha256") != sha256_file(ck):
            bad.append(f"{o['path']}: checkpoint {name} is not a finalized, read-back copy")
    have = {Path(ck).name[:-3] for ck in o["ckpt"]}
    if lost := sorted(k[5:] for k in rec if k.startswith("ckpt/") and k[5:] not in have):
        bad.append(f"{o['path']}: finalized checkpoints {lost[:3]} are missing")
    want = collections.Counter((ag, arm, int(x)) for ag, v in (deals.get("lists") or {}).items()
                               for arm in o["manifest"].get("arms") or [] for x in v)
    try:
        got = fp.ckpt_pairs(p, want)
    except (SystemExit, OSError, ValueError, KeyError) as e:
        return bad + [f"{o['path']}: checkpoints unreadable ({e})"]
    if got != want:
        bad.append(f"{o['path']}: checkpoint pairs ({sum(got.values())}) are not the pinned list's "
                   f"({sum(want.values())}; missing {sorted(want - got)[:3]})")
    return bad


def extension_admission_failures(path, head: str, shas: dict, init_outs: list[dict], ext_outs: list[dict]) -> list[str]:
    """Review r2 C: the played extension's `smoke-extension` admission, read from its bytes: a PASS admission at the
    build head binding the initial list's and the frozen extension's hashes and the results of exactly these initial
    outs, named (its sha256) by every extension out's manifest."""
    if not path:
        return ["the ranked extension was played without its smoke-extension admission (--extension-admission)"]
    try:
        raw = resolve(path).read_bytes()
        doc, sha = json.loads(raw), hashlib.sha256(raw).hexdigest()
    except (OSError, ValueError) as e:
        return [f"extension admission {path}: unreadable ({e})"]
    b, pin = doc.get("binds") or {}, rsp.ROUND29_LISTS["smoke"]["smoke_ext.txt"]
    want = {"list_sha256": shas.get("initial"), "extension_sha256": pin,
            "initial_results": sorted(o["sha256"] for o in init_outs)}
    bad = []
    if doc.get("tool") != RECEIPT_TOOL or doc.get("gate") != "smoke-extension" or doc.get("status") != PASS or \
            doc.get("build_head") != head or any(b.get(k) != v for k, v in want.items()) or shas.get("extension") != pin:
        bad.append(f"extension admission {path}: not a PASS smoke-extension admission at {head} for these initial "
                   f"outs and the frozen extension (differs in {sorted(k for k, v in want.items() if b.get(k) != v)})")
    bad += [f"{o['path']}: the extension out launched with receipt {(o['manifest'].get('inputs') or {}).get('receipt_sha256')!r}, "
            f"not the admission {sha[:16]}" for o in ext_outs if (o["manifest"].get("inputs") or {}).get("receipt_sha256") != sha]
    return bad


def coverage(treat: dict) -> dict:
    """Section 7: a scored hidden-path decision (no shortcut) at each of the four bosses, and one with M non-empty."""
    rows = [x for g in treat.values() for x in f_rows(g) if x.get("path") == "hidden" and not x.get("shortcut")]
    by = {b: sum(1 for x in rows if x.get("blind_key") == b) for b in GATED}
    m = sum(1 for x in rows if _i(x.get("m_size"), 0) > 0)
    return {"scored_hidden_by_boss": by, "m_nonempty": m, "covered": all(by.values()) and m > 0}


def cmd_smoke(a) -> int:
    """Section 7's smoke: the listed pairs against the pinned Round 27 Stage A references (prefix identity, skip pairs
    end to end), the other machine's outs equal on every game and stream, coverage; on PASS with coverage the `smoke`
    receipt (Stage A's launch needs it)."""
    no_receipt_yet(a.out)
    archive = Path(a.archive).expanduser()
    ref, gates = smoke_world(a.pins, archive)[0], new_gates()
    gates["complete"] += smoke_world(a.pins, archive)[1]
    first, ext = smoke_lists(ref)
    parsed, shas, kinds, seen, files = {k: [] for k in COPIES}, {}, [], collections.Counter(), {}
    for f in a.list:                                   # each file: the whole initial list or the whole extension
        p, sha = parse_list(f)
        files[sha] = p
        kind = "initial" if keyset(p) == keyset(first) else "extension" if keyset(p) == keyset(ext) else None
        kinds.append(kind)
        shas[kind or f"unmatched_{len(kinds)}"] = sha
        seen.update(keyset(p))
        for k in COPIES:
            parsed[k] += p[k]
    if sorted(map(str, kinds)) not in (["initial"], ["extension", "initial"]):
        gates["complete"].append(f"smoke lists {kinds}: the initial list alone, or it and the entire ranked extension "
                                 f"(section 7's hash rule)")
    if rep := sorted(x for x, m in seen.items() if m > 1):
        gates["complete"].append(f"smoke list files repeat pairs {rep[:5]}")
    outs, others = [read_out(x) for x in a.treatment], [read_out(x) for x in a.other]
    played = lambda kind: [o for o in outs + others  # noqa: E731
                           if kind in shas and (o["manifest"].get("deals") or {}).get("file_sha256") == shas[kind]]
    gates["complete"] += [f"{o['path']}: an initial-list out launched with a receipt" for o in played("initial")
                          if (o["manifest"].get("inputs") or {}).get("receipt_sha256")]
    if "extension" in kinds:
        gates["complete"] += extension_admission_failures(a.extension_admission, a.build_head, shas, played("initial"),
                                                          played("extension"))
    elif a.extension_admission:
        gates["complete"].append("an extension admission without the extension list")
    gates["complete"] += list_binding_failures(outs + others, files, "smoke lists given in --list")
    for o in outs + others:                            # the production list route: finalized with its raw list
        gates["complete"] += finalized_failures(o)
    treat = arm_checks(outs, TREAT, keyset(parsed), a.build_head, "smoke", gates)
    other = arm_checks(others, TREAT, keyset(parsed), a.build_head, "smoke", gates)
    if {out_platform(o) for o in outs} & {out_platform(o) for o in others} or \
            len({out_platform(o) for o in outs}) != 1 or len({out_platform(o) for o in others}) != 1:
        gates["end_to_end"].append("the smoke needs one machine's outs in --treatment and the other's in --other")
    stats = collections.Counter()
    pair_gates(gates, ref, treat, keyset(parsed) & set(treat), True, stats)
    for key in sorted(set(treat) & set(other)):
        gates["end_to_end"] += end_to_end_failures(f"copy {key[0]} deal {key[1]} (Linux vs Mac)", treat[key],
                                                   other[key], False)
    gates["honesty"] += h2_failures(f"live H2 on {out_platform(outs[0]) if outs else '-'}", outs, treat) + \
        h2_failures(f"live H2 on {out_platform(others[0]) if others else '-'}", others, other)
    cov = coverage(treat)
    if "extension" in kinds and coverage({x: g for x, g in treat.items() if x in keyset(first)})["covered"]:
        gates["complete"].append("the ranked extension was played although the initial list's games were covered")
    status = status_of(gates)
    secs = ckpt_seconds([f for o in outs for f in o["ckpt"]])
    machines = [(out_platform(xs[0]), g, ckpt_seconds([f for o in xs for f in o["ckpt"]]))
                for xs, g in ((outs, treat), (others, other)) if xs]
    doc = {"tool": "round29_check smoke", "status": status, "gates": {g: not v for g, v in gates.items()},
           "gate_failures": gates, "pair_stats": dict(stats), "coverage": cov, "lists": shas,
           "extension_needed": not cov["covered"] and kinds == ["initial"],
           "platforms": {"treatment": out_platform(outs[0]) if outs else None,
                         "other": out_platform(others[0]) if others else None},
           "measures": lhf_measures(treat) if status == PASS else None,
           "seconds_per_game": float(np.mean(list(secs.values()))) if secs else None,
           "reprice": {m: reprice(g, s) for m, g, s in machines} if status == PASS else None}
    write_doc(a.out, doc)
    print("\n".join(gate_lines(gates) + [f"pairs {dict(stats)}; coverage {cov}",
                                         f"smoke: {status}{'' if cov['covered'] else ' (coverage MISSING)'} -> {a.out}"]))
    if status == PASS and not cov["covered"] and kinds == ["initial"]:   # the extension's launch admission
        write_receipt("smoke-extension", a.out, a.build_head,
                      {"list_sha256": shas["initial"], "extension_sha256": rsp.ROUND29_LISTS["smoke"]["smoke_ext.txt"],
                       "initial_results": sorted(o["sha256"] for o in outs + others)},
                      outs + others, {"pins": sha256_file(resolve(a.pins))})
        return 1
    if status != PASS or not cov["covered"]:
        return 1
    write_receipt("smoke", a.out, a.build_head, {"list_sha256": shas["initial"], "extension_sha256": shas.get("extension", "")},
                  outs + others, {"pins": sha256_file(resolve(a.pins))})
    return 0


def cmd_stage_a(a) -> int:
    """Section 7's Stage A readout: gates; on PASS the measures, S1-S5 and the sizing record (status PASS, `go` only
    when no stop fired)."""
    archive = Path(a.archive).expanduser()
    world, prov, bad = stage_a_world(a.pins, archive)
    gates, stats = new_gates(), collections.Counter()
    gates["complete"] += bad
    if bad:
        print("\n".join(gate_lines(gates) + [f"stage-a: {INVALID}"]))
        return 1
    text = pairs_tsv_text(world, prov)
    if not PAIRS_TSV.exists() or PAIRS_TSV.read_text() != text:
        gates["complete"].append(f"the rebuilt eligible pairs are not {rel(PAIRS_TSV)}")
    want_t, want_r, el, skip = stage_a_lists(world)
    parsed_t, sha_t = parse_list(a.treatment_list)
    parsed_r, sha_r = parse_list(a.rerun_list)
    gates["complete"] += set_failures("parsed treatment list vs the rebuilt set", keyset(want_t), keyset(parsed_t)) + \
        set_failures("parsed rerun list vs the rebuilt sample", keyset(want_r), keyset(parsed_r))
    touts, routs = [read_out(x) for x in a.treatment], [read_out(x) for x in a.rerun]
    gates["complete"] += list_binding_failures(touts, {sha_t: parsed_t}, "treatment list") + \
        list_binding_failures(routs, {sha_r: parsed_r}, "rerun list")
    treat = arm_checks(touts, TREAT, keyset(want_t), a.build_head, "A", gates, platform=STAGE_A_PLATFORM)
    rerun = arm_checks(routs, CTRL, keyset(want_r), a.build_head, "A", gates, platform=STAGE_A_PLATFORM)
    if len({canonical(o["manifest"].get("deps")) for o in touts + routs}) > 1:
        gates["pins"].append("treatment and rerun outs carry different dependency sets")
    pair_gates(gates, world, treat, keyset(want_t) & set(treat), True, stats)
    for key in sorted(set(rerun) & keyset(want_r)):
        gates["end_to_end"] += end_to_end_failures(f"rerun copy {key[0]} deal {key[1]}", world[key], rerun[key], True)
    ref_files = archive_ckpt(archive, [Path(p).parent.as_posix() for p in STAGE_A_FILES])   # S5's c, t and u
    ref_arm = {(k, d): CTRL if prov[(k, d)] == "played" else R27_CTRL for k, d in world}
    ref_secs, bad_c = ckpt_timings(ref_files, {(k, ref_arm[(k, d)], d) for k, d in world},
                                   {(k, ref_arm[(k, d)], d): g for (k, d), g in world.items()}, False)
    t_files = [f for o in touts for f in o["ckpt"]]
    tsecs, bad_t = ckpt_timings(t_files, {(k, TREAT, d) for k, d in keyset(want_t)},
                                {(k, TREAT, d): g for (k, d), g in treat.items()}, True)
    gates["complete"] += bad_c + bad_t
    status = status_of(gates)
    R = {"tool": "round29_check stage-a", "status": status, "gates": {g: not v for g, v in gates.items()},
         "gate_failures": gates, "pair_stats": dict(stats), "lists": {"treatment": sha_t, "rerun": sha_r},
         "eligible": len(el), "skip_check": len(skip),
         "inputs": {"pins": sha256_file(resolve(a.pins)), "treatment": [o["sha256"] for o in touts],
                    "rerun": [o["sha256"] for o in routs], "platform": STAGE_A_PLATFORM,
                    "timing_files": {str(f): sha256_file(f) for f in t_files + ref_files}}}
    lines = gate_lines(gates)
    if status == PASS:
        M = measures(world, treat, COPIES, list(STAGE_A))
        sz = sizing_n(M["P"]["sd"])
        c = [ref_secs[(k, ref_arm[(k, d)], d)] for k in COPIES for d in STAGE_A]
        t = [tsecs[(k, TREAT, d)] for k, d in sorted(el)]
        u = [tsecs[(k, TREAT, d)] for k, d in sorted(skip)]
        q_count = sum(1 for k in COPIES for d in STAGE_A if (k, d) not in el and
                      int(world[(k, d)]["row"]["blinds"]) >= SKIP_MIN_BLINDS)
        secs = {"c": float(np.mean(c)), "t": float(np.mean(t)), "u": float(np.mean(u)) if u else 0.0,
                "n_c": len(c), "n_t": len(t), "n_u": len(u), "q_count": q_count}
        e, q = len(el) / len(STAGE_A), SKIP_RATE_A * q_count / len(STAGE_A)
        rules = stop_rules(M, sz["N"], secs, e, q)
        rec = sizing_record(M, sz, rules, a.build_head, R["inputs"])
        fired = rec["stops_fired"]
        R.update(measures=M, stop_rules=rules, stops_fired=fired, sizing=rec)
        p = write_doc(a.sizing_out, rec)
        P, D1 = M["P"], M["delta1"]
        lines += [f"D_A {P['P']:+.4f} [{P['lower']:+.4f}, {P['upper']:+.4f}] sd {P['sd']:.4f}; per copy " +
                  ", ".join(f"{x['copy']}: {x['P']:+.4f}" for x in P["copies"]),
                  f"Δ1 {D1['delta1']} (+/- {D1['half_width']}); exposure {M['exposure']}",
                  "stops: " + ", ".join(f"{n} {'FIRED' if r['fired'] else 'no'}" for n, r in rules.items()),
                  f"sizing: N {sz['N']}{' (council confirms)' if rec['council_confirms'] else ''}, floor "
                  f"{rec['exposure_floor']}, about {rec['projected_hours']:.1f} Mac h -> {rel(p)} sha256 {sha256_file(p)}"]
    write_doc(a.out, R)
    print("\n".join(lines + [f"stage-a: {status if status != PASS else ('STOP' if R['stops_fired'] else 'GO')} -> {a.out}"]))
    return 0 if status == PASS else 1


def b_inputs(sizing_sha: str, schedule_sha: str, approval_sha: str | None, reassignment_sha: str = "") -> dict:
    """The Stage B input hashes every job's manifest must carry (the sizing record, the approved schedule, the
    council's approval of N above 1,800, else none, and the chunk's reassignment record, else none)."""
    return {"sizing_sha256": sizing_sha, "schedule_sha256": schedule_sha, "approval_sha256": approval_sha or "",
            "reassignment_sha256": reassignment_sha}


def chunk_host(a, n: int) -> str:
    """lists-b and chunk: the chunk's machine from the original schedule and its reassignment record (round29_host)
    must be --machine; returns the record's sha256 ('' for none)."""
    try:
        sched = rsp.round29_schedule(str(resolve(a.schedule)), a.schedule_sha256, n)
        host, moved = rsp.round29_host(sched, a.deals[0], a.build_head, a.sizing_sha256, a.schedule_sha256,
                                       resolve(a.reassignment) if a.reassignment else None, a.reassignment_sha256)
    except SystemExit as e:
        raise Refused(str(e)) from None
    if host != a.machine:
        raise Refused(f"chunk {a.deals[0]} runs on {host}{' (reassigned)' if moved else ''}, not --machine {a.machine}")
    return moved


def chunk_control(cout: dict, start: int, machine: str, head: str, inputs: dict, gates: dict) -> dict:
    deals = range(start, start + CHUNK)
    want = {(k, d) for k in COPIES for d in deals}
    lists = (cout["manifest"].get("deals") or {}).get("lists") or {}
    try:
        got = collections.Counter((copy_of(ag), int(d)) for ag, v in lists.items() for d in v)
    except (Refused, TypeError, ValueError) as e:
        got = collections.Counter()
        gates["complete"].append(str(e))
    gates["complete"] += set_failures("the control manifest's list vs the whole chunk", want, set(got))
    if dup := sorted(x for x, n in got.items() if n > 1):    # with multiplicity (sweep, class a: review r2 E's pattern)
        gates["complete"].append(f"the control manifest's list repeats pairs {dup[:5]}")
    return arm_checks([cout], CTRL, want, head, "B", gates, inputs, machine)


def chunk_start(start: int, n: int) -> None:
    if n != CHUNK or (start - STAGE_B.start) % CHUNK or not STAGE_B.start <= start <= STAGE_B[-1] - CHUNK + 1:
        raise Refused(f"--deals {start} {n}: not an aligned 50-deal Stage B chunk in {STAGE_B.start}-{STAGE_B[-1]}")


def cmd_lists_b(a) -> int:
    """Validate a chunk's control, then write the treatment list and the chunk-control receipt beside it (no outcome)."""
    chunk_start(*a.deals)
    moved = chunk_host(a, int(passed_sizing(a.sizing, a.sizing_sha256, a.build_head)["N"]))
    no_receipt_yet(a.out)
    co = read_out(a.control)
    gates = new_gates()
    ctrl = chunk_control(co, a.deals[0], a.machine, a.build_head, b_inputs(a.sizing_sha256, a.schedule_sha256,
                                                                           a.approval_sha256, moved), gates)
    if status_of(gates) != PASS:
        print("\n".join(gate_lines(gates, redact=True) + ["lists-b: INVALID control (no list written)"]))
        return 1
    lists = stage_b_list(ctrl, COPIES, range(a.deals[0], a.deals[0] + CHUNK))
    out = resolve(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(list_text(lists))
    sha = sha256_file(out)
    print("\n".join(gate_lines(gates) + [f"lists-b {a.deals[0]}: {', '.join(f'copy {k} {len(v)}' for k, v in lists.items())}"
                                         f" -> {rel(out)} sha256 {sha}"]))
    write_receipt("chunk-control", out, a.build_head,
                  {"chunk_start": a.deals[0], "machine": a.machine,
                   "wheel_sha256": PLATFORM_ENGINES[a.machine]["wheel_sha256"], "sizing_sha256": a.sizing_sha256,
                   "schedule_sha256": a.schedule_sha256, "approval_sha256": a.approval_sha256 or "",
                   "reassignment_sha256": moved, "list_sha256": sha, "control_results_sha256": co["sha256"]}, [co], {"sizing": a.sizing_sha256})
    return 0


def receipt_failures(r: dict, co: dict, head: str, inputs: dict) -> list[str]:
    """The chunk-control receipt named in the chunk row: its bytes hash to the logged sha256, a PASS chunk-control
    receipt at the build head binding this chunk, machine, platform wheel, sizing record, schedule, approval, the
    committed list's sha256 and this control's results sha256."""
    try:
        doc = logged_doc(r["receipt"], r["receipt_sha256"], "chunk-control receipt")
    except (Refused, OSError, ValueError) as e:
        return [f"chunk-control receipt {r.get('receipt')}: {e}"]
    m = r["machine"]
    want = {"chunk_start": int(r["start"]), "machine": m, "wheel_sha256": (PLATFORM_ENGINES.get(m) or {}).get(
        "wheel_sha256"), "list_sha256": r["list_sha256"], "control_results_sha256": co["sha256"], **inputs}
    got = doc.get("binds") or {}
    bad = sorted(k for k, v in want.items() if got.get(k) != v)
    if doc.get("tool") != RECEIPT_TOOL or doc.get("gate") != "chunk-control" or doc.get("status") != PASS or \
            doc.get("build_head") != head or bad:
        return [f"chunk-control receipt {r['receipt']}: not a PASS chunk-control receipt at {head} binding this chunk "
                f"(differs in {bad})"]
    return []


def check_chunk(r: dict, head: str, inputs: dict, stats: collections.Counter) -> tuple[dict, dict, dict, list[dict]]:
    """(control, treatment, gates, outs) of one counted chunk: its control validated with the Stage B inputs
    (`b_inputs`); the treatment set rebuilt from it and equal to the committed list file's bytes (the logged
    sha256) and parse; the chunk-control receipt bound to this control's results, chunk, machine, wheel and inputs;
    then the treatment out's list, receipt and games ('-': none, valid only when the rebuilt list is empty)."""
    g = new_gates()
    start = int(r["start"])
    co = read_out(r["control_out"])
    outs = [co]
    c = chunk_control(co, start, r["machine"], head, inputs, g)
    want = stage_b_list(c, COPIES, range(start, start + CHUNK)) if not g["complete"] else {k: [] for k in COPIES}
    lst = None
    try:
        lst, sha = parse_list(r["list_file"])
        if sha != r["list_sha256"]:
            g["complete"].append(f"list file {r['list_file']}: sha256 {sha[:16]} is not the logged {r['list_sha256'][:16]}")
        elif {k: sorted(v) for k, v in lst.items()} != {k: sorted(v) for k, v in want.items()}:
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
    to = read_out(r["treatment_out"])
    outs.append(to)
    g["complete"] += list_binding_failures([to], {r["list_sha256"]: lst} if lst is not None else {}, "chunk's list")
    t = arm_checks([to], TREAT, keyset(want), head, "B", g, {**inputs, "list_sha256": r["list_sha256"],
                                                            "receipt_sha256": r["receipt_sha256"]}, r["machine"])
    if canonical(to["manifest"].get("deps")) != canonical(co["manifest"].get("deps")):
        g["pins"].append("control and treatment dependency sets differ")
    pair_gates(g, c, t, keyset(want) & set(t), False, stats)
    return c, t, g, outs


def cmd_chunk(a) -> int:
    """One finished Stage B chunk, validity only: gates and counts, failing games as (copy, deal)."""
    chunk_start(*a.deals)
    moved = chunk_host(a, int(passed_sizing(a.sizing, a.sizing_sha256, a.build_head)["N"]))
    r = {"start": a.deals[0], "machine": a.machine, "control_out": a.control, "treatment_out": a.treatment,
         "list_file": a.list, "list_sha256": sha256_file(resolve(a.list)), "receipt": a.receipt,
         "receipt_sha256": a.receipt_sha256}
    c, t, g, _ = check_chunk(r, a.build_head, b_inputs(a.sizing_sha256, a.schedule_sha256, a.approval_sha256, moved),
                             collections.Counter())
    st = status_of(g)
    print("\n".join(gate_lines(g, redact=True) + [f"chunk {a.deals[0]}: control games {len(c)}, treatment games "
                                                  f"{len(t)}; {st}"]))
    return 0 if st == PASS else 1


def read_chunks(path) -> list[dict]:
    """Every row of the chunks table (statuses checked); stage-b counts the COUNTED ones."""
    rows = list(csv.DictReader(open(resolve(path)), delimiter="\t"))
    cols = ("chunk", "start", "machine", "control_out", "treatment_out", "list_file", "list_sha256", "receipt",
            "receipt_sha256", "status")
    if not rows or any(c not in rows[0] for c in cols):
        raise Refused(f"{path}: columns {cols} needed")
    if bad := [r["status"] for r in rows if r["status"] not in (*COUNTED, *NOT_COUNTED)]:
        raise Refused(f"{path}: unknown status words {bad}")
    return rows


def cmd_stage_b(a) -> int:
    """Section 8's readout: the passed sizing record (and the council's approval above 1,800), the approved schedule's
    machines, every counted chunk's gates, the exact tiling of 980000 + N; P, the verdict and route; on HELPS the
    `helps` receipt binding this readout (the panel's launch needs it)."""
    sz = passed_sizing(a.sizing, a.sizing_sha256, a.build_head)
    n = int(sz["N"])
    if n > N_AUTO:
        ap = logged_doc(a.approval, a.approval_sha256, "approval") if a.approval else {}
        if ap.get(APPROVAL_KEY) != n or ap.get("sizing_sha256") != a.sizing_sha256:
            raise Refused(f"N = {n} > {N_AUTO}: the council's approval of this N and sizing record is needed")
    try:
        sched = rsp.round29_schedule(str(resolve(a.schedule)), a.schedule_sha256, n)
    except SystemExit as e:
        raise Refused(str(e)) from None
    no_receipt_yet(a.out)
    deals = range(STAGE_B.start, STAGE_B.start + n)
    every = read_chunks(a.chunks)
    rows = sorted((r for r in every if r["status"] in COUNTED), key=lambda r: int(r["start"]))
    gates, stats = new_gates(), collections.Counter()
    tiles = [d for r in rows for d in range(int(r["start"]), int(r["start"]) + CHUNK)]
    if tiles != list(deals):
        gates["complete"].append(f"counted chunks tile {len(tiles)} deals, not {deals.start}+{n} once each")
    ctrl, treat, outs, bound, moves = {}, {}, [], [], {}
    inputs = b_inputs(a.sizing_sha256, a.schedule_sha256, a.approval_sha256 if n > N_AUTO else None)
    for r in rows:
        rp, moved = ("" if r.get(k) in (None, "", "-") else r[k] for k in ("reassignment", "reassignment_sha256"))
        start, host = int(r["start"]), sched.get(int(r["start"]))
        if start in sched and (rp or moved):
            try:
                host, moved = rsp.round29_host(sched, start, a.build_head, a.sizing_sha256, a.schedule_sha256,
                                               resolve(rp) if rp else None, moved)
            except SystemExit as e:
                gates["pins"].append(f"chunk {r['chunk']}: {e}")
            if prior := [x["status"] for x in every if int(x["start"]) == start and x["machine"] == sched[start]]:
                gates["pins"].append(f"chunk {r['chunk']}: reassigned from {sched[start]}, where launches are "
                                     f"recorded ({prior})")
            moves[str(start)] = moved
        if host != r["machine"]:
            gates["pins"].append(f"chunk {r['chunk']}: ran on {r['machine']}, scheduled on {host}")
        c, t, g, o = check_chunk(r, a.build_head, {**inputs, "reassignment_sha256": moved}, stats)
        for x in GATES:
            gates[x] += [f"chunk {r['chunk']}: {m}" for m in g[x]]
        ctrl.update(c)
        treat.update(t)
        outs += o
        bound.append({"chunk": r["chunk"], "start": int(r["start"]), "machine": r["machine"],
                      "control_results_sha256": o[0]["sha256"],
                      "treatment_results_sha256": o[1]["sha256"] if len(o) > 1 else "",
                      "list_sha256": r["list_sha256"], "receipt_sha256": r["receipt_sha256"],
                      "reassignment_sha256": moved})
    status = status_of(gates)
    R = {"tool": VERDICT_TOOL, "status": status, "build_head": a.build_head, "gates": {g: not v for g, v in gates.items()},
         "gate_failures": gates, "pair_stats": dict(stats), "N": n, "sizing_sha256": a.sizing_sha256,
         "inputs": {**{k: v for k, v in inputs.items() if k != "reassignment_sha256"},
                    "chunks_tsv_sha256": sha256_file(resolve(a.chunks))}, "reassignments": moves, "chunks": bound}
    lines = gate_lines(gates)
    if status == PASS:
        M = measures(ctrl, treat, COPIES, list(deals))
        P, floor = M["P"], int(sz["exposure_floor"])
        ex = {k: v["exposed"] for k, v in M["exposure"].items()}
        v = verdict(True, P["lower"], P["upper"], all(x >= floor for x in ex.values()))
        R.update(measures=M, verdict=v, route=route_of(v, P["upper"]), exposure_floor=floor,
                 planned_half_width=Z95 * float(sz["s_plan"]) / math.sqrt(n),
                 achieved_half_width=(P["upper"] - P["lower"]) / 2)
        lines += [f"P {P['P']:+.4f} [{P['lower']:+.4f}, {P['upper']:+.4f}]; sd {P['sd']:.4f}; non-zero deals "
                  f"{P['nonzero_deals']}; half-width planned {R['planned_half_width']:.4f}, achieved "
                  f"{R['achieved_half_width']:.4f}",
                  "per copy " + ", ".join(f"{x['copy']}: {x['P']:+.4f}" for x in P["copies"]),
                  f"exposed pairs per copy {ex} (floor {floor}); Δ1 {M['delta1']['delta1']}",
                  f"verdict: {v}; route: {R['route']}"]
    else:
        R.update(verdict=INVALID, route=ROUTES[INVALID])
        lines.append(f"verdict: {INVALID}")
    p = write_doc(a.out, R)
    print("\n".join(lines + [f"stage-b -> {rel(p)} sha256 {sha256_file(p)}"]))
    if R["verdict"] == HELPS:
        write_receipt("helps", a.out, a.build_head, {"verdict_sha256": sha256_file(p)}, outs,
                      {**R["inputs"], "chunks": bound})
    return 0 if status == PASS else 1


def cmd_panel(a) -> int:
    """The descriptive LHF panel after HELPS, validity only; on PASS the `panel` receipt binding the readout and the
    results file's sha256 (rust_shop_panel's --record-from needs it)."""
    no_receipt_yet(a.out)
    v = logged_doc(a.verdict, a.verdict_sha256, "Stage B readout")
    if v.get("tool") != VERDICT_TOOL or v.get("verdict") != HELPS or v.get("status") != PASS or \
            v.get("build_head") != a.build_head:
        raise Refused(f"{a.verdict}: not a PASS Stage B readout with verdict HELPS at {a.build_head}")
    o = read_out(a.panel)
    gates = new_gates()
    games = arm_checks([o], TREAT, {(k, d) for k in COPIES for d in PANEL}, a.build_head, "panel", gates,
                       {"verdict_sha256": a.verdict_sha256})
    st = status_of(gates)
    write_doc(a.out, {"tool": "round29_check panel", "status": st, "gates": {g: not x for g, x in gates.items()},
                      "gate_failures": gates, "games": len(games), "results_sha256": o["sha256"]})
    print("\n".join(gate_lines(gates, redact=True) + [f"panel: {len(games)} LHF games of {3 * len(PANEL)}; results "
                                                      f"sha256 {o['sha256']}; {st} -> {a.out}"]))
    if st != PASS:
        return 1
    write_receipt("panel", a.out, a.build_head, {"verdict_sha256": a.verdict_sha256, "results_sha256": o["sha256"]},
                  [o], {"verdict": a.verdict_sha256})
    return 0


def cmd_boss_list(a) -> int:
    import boss_list as bl
    lists = {d: bl.boss_list(d) for d in range(a.deals[0], a.deals[1] + 1)}
    got = bl.agreement(lists, bl.recorded_bosses(sorted(Path(a.check).glob("*/blinds.csv*"))))
    print(json.dumps(got))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    mach = dict(choices=tuple(PLATFORM_ENGINES), required=True)
    x = sub.add_parser("pin-archive")
    x.add_argument("--out", required=True)
    x.add_argument("--archive", default=str(ARCHIVE))
    x = sub.add_parser("lists")
    x.add_argument("--pins", required=True)
    x.add_argument("--out-dir", required=True)
    x.add_argument("--archive", default=str(ARCHIVE))
    x = sub.add_parser("smoke")
    for f in ("--pins", "--build-head", "--out"):
        x.add_argument(f, required=True)
    for f in ("--list", "--treatment", "--other"):
        x.add_argument(f, nargs="+", required=True)
    x.add_argument("--extension-admission", default=None)
    x.add_argument("--archive", default=str(ARCHIVE))
    x = sub.add_parser("stage-a")
    for f in ("--pins", "--treatment-list", "--rerun-list", "--build-head", "--out", "--sizing-out"):
        x.add_argument(f, required=True)
    x.add_argument("--treatment", nargs="+", required=True)
    x.add_argument("--rerun", nargs="+", required=True)
    x.add_argument("--archive", default=str(ARCHIVE))
    for name in ("lists-b", "chunk"):
        x = sub.add_parser(name)
        for f in ("--control", "--sizing", "--sizing-sha256", "--schedule", "--schedule-sha256", "--build-head"):
            x.add_argument(f, required=True)
        for f in ("--approval-sha256", "--reassignment", "--reassignment-sha256"):
            x.add_argument(f, default=None)
        if name == "chunk":
            for f in ("--list", "--receipt", "--receipt-sha256"):
                x.add_argument(f, required=True)
        x.add_argument("--deals", nargs=2, type=int, required=True, metavar=("START", "N"))
        x.add_argument("--machine", **mach)
        x.add_argument("--out" if name == "lists-b" else "--treatment", required=True)
    x = sub.add_parser("stage-b")
    for f in ("--chunks", "--schedule", "--schedule-sha256", "--sizing", "--sizing-sha256", "--build-head", "--out"):
        x.add_argument(f, required=True)
    x.add_argument("--approval", default=None)
    x.add_argument("--approval-sha256", default=None)
    x = sub.add_parser("panel")
    for f in ("--panel", "--verdict", "--verdict-sha256", "--build-head", "--out"):
        x.add_argument(f, required=True)
    x = sub.add_parser("boss-list")
    x.add_argument("--deals", nargs=2, type=int, required=True, metavar=("LO", "HI"))
    x.add_argument("--check", required=True)
    a = p.parse_args(argv)
    cmd = {"pin-archive": cmd_pin_archive, "lists": cmd_lists, "smoke": cmd_smoke, "stage-a": cmd_stage_a,
           "lists-b": cmd_lists_b, "chunk": cmd_chunk, "stage-b": cmd_stage_b, "panel": cmd_panel,
           "boss-list": cmd_boss_list}[a.cmd]
    try:
        return cmd(a)
    except Refused as e:
        print("REFUSED: " + "; ".join(e.reasons))
        return 2


if __name__ == "__main__":
    sys.exit(main())
