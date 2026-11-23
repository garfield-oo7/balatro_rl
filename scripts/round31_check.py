"""Round 31 checker (round31_plan.md v3 sections 3 F3(c) and F6, 4; amendment A1; code review r1): the Round 31
archive comparator, the shadow checks, the Stage P validity stops and the readouts. Every game is keyed (copy, deal)
and compared with its world record (`round30_check.world`, pinned). Runs are read through their accepted ledgers only
(`round31_dispatch.accepted`).

**Comparator (section 4).** Both sides first lose the `ld` identity block, the arm label, every `ld_*` row field, the
`ld_log` and `trace` streams and the replay-only `step` of shop and pack events. A replay with no executed LD action is
compared end to end with hand-event steps kept: a played LHF reference keeps its `lhf_*` summaries and `lhf_exec`
stream (both sides carry them, equal); a control fill accepts the summaries only absent or zero and needs zero F
activity in the replay. A replay with an LD action is cut at its first one, after every step-cut stream is shown
present with an integer step on every row on both sides: the cut must be the archived terminal candidate (the game's
last blind, lost, step + 1 == end_step), have exactly one LH row on each side (step-asides counted) and match it on
the plan's fields and every LHF marker; completed blinds, the cut blind's entry fields, the step streams before the cut,
hand rows through it, `rr_track` by Round 28's rule, the full ordered shop and pack stream against replay events
strictly before the cut, and
the visit summaries of completed visits are compared exactly; a fill has no F activity through the cut.

**F3(c) and stop 6 (amendment A1 item 1).** LD rows through and including the cut (all of them in a zero-LD replay)
join one to one to the archived candidate rows, each bound to the archive's candidate fields, baseline play and paired
control hand, with the class (hidden, Hook, excluded), static and route rules and the decline reasons applied here,
and its executed action bound to the trace. U must be a finite number on supported plain rows and at least the
archived control total (stop 6); on a static board it equals it (shadow).

**Per game.** Identity pins; the record's arm, thresholds and launched host wheel; a complete step trace; the AO stream
reconciled with the in-scope shop exits; the terminal record read directly (stop 8); stops 1-9.

Usage:
  python scripts/round31_check.py shadow OUT [--json FILE]     # F6 + F3(c) on the shadow run's outputs
  python scripts/round31_check.py pilot OUT [--smoke SMOKE_OUT] [--shadow SHADOW_OUT] [--json FILE]   # stops 1-9, F6
                                                                                     # overlap, readouts
"""
from __future__ import annotations

import argparse
import collections
import gzip
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round28_check as r28  # noqa: E402
import round29_check as r29  # noqa: E402
import round31_lists as R  # noqa: E402

canonical, strip_timing, _i = r29.canonical, r29.strip_timing, r29._i  # noqa: SLF001
ACT, SHADOW = "LHF2RR78LDAOa4", "LHF2RR78LDsAOa4"
BASE = "LHF2RR78AOa4"
INSTRUMENT_STREAMS = ("ld_log", "trace")
CUT_FIELDS = ("step", "k", "ante", "blind_key", "need", "hands_left", "discards_left", "n_hand", "n_face_down", "seeds",
              "best_value", "best_score", "net_type", "net_targets", "lh_type", "lh_targets", "changed")
STEP_STREAMS = ("lh_log", "ao_log", "rr_log", "hand_events", "lhf_exec")
DISCARD = 1
PLAY = 0
STOPS = {1: "paired loss in blinds or wins", 2: "comparator failure", 3: "cut row does not match the archived terminal "
         "candidate", 4: "first LD action not at the archived terminal candidate", 5: "LD action without an established "
         "bound below need", 6: "U below the matching executed control total", 7: "smoke pair does not repeat",
         8: "LD action outside the mask, engine refusal, crash, dead end or truncation", 9: "information-leak or "
         "isolation assert"}


# ------------------------------------------------------------------------------------------------ records
def read_games(out: Path) -> dict[tuple[int, int], dict]:
    """Every game line under `out` (ckpt *.jsonl and *.jsonl.gz, any depth), keyed (copy, deal); a pair twice or a cut
    line refuses."""
    games: dict[tuple[int, int], dict] = {}
    for f in sorted(list(Path(out).rglob("*.jsonl")) + list(Path(out).rglob("*.jsonl.gz"))):
        op = gzip.open if f.suffix == ".gz" else open
        with op(f, "rt") as fh:
            for i, line in enumerate(fh):
                if not line.strip():
                    continue
                try:
                    g = json.loads(line)
                except json.JSONDecodeError as e:
                    raise SystemExit(f"{f} line {i + 1} is not a whole JSON line ({e})")
                k = copy_from_name(f.name)
                key = (k, int(g["row"]["seed"]))
                if key in games:
                    raise SystemExit(f"{f}: game {key} recorded twice")
                g["file"] = str(f)
                games[key] = g
    return games


def copy_from_name(name: str) -> int:
    for k in R.COPIES:
        if name.startswith(R.agent(k)):
            return k
    raise SystemExit(f"{name}: not a shop13c copy's record")


def strip_ld(g: dict) -> dict:
    """The comparator's normalisation of either side: no `ld` identity block, arm label, `ld_*` row field, `ld_log`,
    `trace`, or replay-only event step; an absent `offers` stream is the empty list every run_job writes."""
    out = {k: v for k, v in g.items() if k not in (*INSTRUMENT_STREAMS, "arm", "file", "seconds", "thresholds")}
    out["identity"] = {k: v for k, v in (g.get("identity") or {}).items() if k != "ld"}
    out["row"] = {k: v for k, v in g["row"].items() if not k.startswith("ld_")}
    out["events"] = [{k: v for k, v in e.items() if k != "step"} for e in g.get("events", [])]
    out.setdefault("offers", [])
    return out


def acted(g: dict) -> list[dict]:
    """The replay's executed LD actions: every ld_log row that says it acted or whose executed index is not its baseline
    index, whatever its `row` says (code review r2 item 1), by step (rows without an integer step last)."""
    return sorted((r for r in g.get("ld_log", []) if _i(r.get("acted"), 0) == 1 or
                   r.get("exec_index") != r.get("base_index")),
                  key=lambda r: (0, r["step"]) if r29.is_int(r.get("step")) else (1, 0))


def cut_of(g: dict) -> int | None:
    a = [r for r in acted(g) if r29.is_int(r.get("step"))]
    return int(a[0]["step"]) if a else None


def archived_terminal(ref: dict) -> dict | None:
    """The archived terminal plain candidate row (R.classify's trigger), or None."""
    for r in ref.get("lh_log", []):
        if R.candidate(r) and R.plain(r) and R.terminal(ref, r):
            return r
    return None


def blind_at(g: dict, step: int) -> dict | None:
    bs = [b for b in g.get("blinds", []) if _i(b.get("entry_step"), -1) <= step < _i(b.get("end_step"), -1)]
    return bs[0] if len(bs) == 1 else None


# ------------------------------------------------------------------------------------------------ the comparator
def _same(lab: str, what: str, xs: list, ys: list, out: list[str]) -> None:
    r29._same(lab, what, xs, ys, out)  # noqa: SLF001


def end_to_end_failures(lab: str, ref: dict, rep: dict, fill: bool) -> list[str]:
    """A zero-LD replay against its world record (section 4) on the stripped games, hand-event steps kept. A played LHF
    reference keeps every LHF field: the row's `lhf_*` summaries and the `lhf_exec` stream must be present on both
    sides and equal. A control fill's reference has no LHF summaries or stream; the replay's summaries must be absent
    or zero, and the replay has no F activity anywhere (`f_activity`)."""
    a, b = strip_ld(ref), strip_ld(rep)
    flags = (a.get("identity") or {}).get("flags") or {}
    streams = r28.declared_streams(r29.CTRL, flags)
    if fill:
        bad = summary_failures(lab, a, "reference") + summary_failures(lab, b, "replay")
        a, b = ({**g, "row": {k: v for k, v in g["row"].items() if k not in r29.LHF_FIELDS}} for g in (a, b))
        bad += f_activity(lab, rep, None)
    else:
        bad = played_lhf_failures(lab, a, b)
        streams = (*streams, "lhf_exec")
    bad += r29.c25.compare_games(lab, a, b, streams)
    if acted(rep):
        bad.append(f"{lab}: an executed LD action in an end-to-end pair")
    return bad


def played_lhf_failures(lab: str, ref: dict, rep: dict) -> list[str]:
    """A played LHF reference: both sides carry every `lhf_*` row summary and the `lhf_exec` stream (contents compared
    by the caller)."""
    bad = []
    for side, g in (("reference", ref), ("replay", rep)):
        if miss := [f for f in r29.LHF_FIELDS if f not in g["row"]]:
            bad.append(f"{lab}: the {side} row lacks the LHF summaries {miss}")
        if not isinstance(g.get("lhf_exec"), list):
            bad.append(f"{lab}: the {side} lacks the lhf_exec stream")
    return bad


def summary_failures(lab: str, g: dict, side: str) -> list[str]:
    """A control fill's side: every `lhf_*` row summary absent or an integer 0."""
    bad = [f for f in r29.LHF_FIELDS if f in g["row"] and not (r29.is_int(g["row"][f]) and g["row"][f] == 0)]
    return [f"{lab}: the {side} row of a control fill has nonzero LHF summaries {bad}"] if bad else []


def lhf_marked(r: dict) -> bool:
    """An lh_log row with LHF activity: an F row, a step-aside, or any LHF row marker (a non-F row carries none)."""
    return r29.is_f(r) or r29.is_aside(r) or any(k in r for k in r29.LHF_ROW_KEYS)


def f_activity(lab: str, rep: dict, cut: int | None) -> list[str]:
    """A control fill's replay has no LHF activity through the pre-action decision at `cut` (its LHF markers included),
    or anywhere when `cut` is None: no LHF-marked lh_log row, no lhf_exec record, and (end to end) zero summaries."""
    inside = lambda x: cut is None or (r29.is_int(x.get("step")) and x["step"] <= cut)  # noqa: E731
    n = sum(1 for r in rep.get("lh_log", []) if lhf_marked(r) and inside(r))
    n += sum(1 for r in rep.get("lhf_exec", []) if inside(r))
    if cut is None:
        n += sum(1 for k in r29.LHF_FIELDS if rep["row"].get(k, 0) != 0)
    return [f"{lab}: {n} LHF records in a control fill's replay"] if n else []


def visits_before(rep: dict, cut: int) -> int:
    """Completed shop visits before the cut: the replay's shop NextRound events strictly before it."""
    return sum(1 for e in rep.get("events", []) if e.get("phase") == "shop" and e.get("action") == "NextRound"
               and _i(e.get("step"), cut) < cut)


def prefix_failures(lab: str, ref: dict, rep: dict, fill: bool) -> tuple[list[str], list[str]]:
    """An LD replay against its world record up to its first LD action (section 4). (comparator failures, cut-row
    failures)."""
    cut = cut_of(rep)
    bad, cutbad = [], []
    term = archived_terminal(ref)
    if term is None:
        return [f"{lab}: an LD action in a game with no archived terminal candidate"], []
    if int(term["step"]) != cut:
        return [f"{lab}: the first LD action at step {cut} is not the archived terminal candidate's {term['step']}"], []
    if bad := step_failures(lab, ref, rep, fill):
        return bad, []
    b_ref, b_rep = blind_at(ref, cut), blind_at(rep, cut)
    last = (ref.get("blinds") or [None])[-1]
    if b_ref is None or b_ref is not last or b_ref.get("outcome") != "lost" or int(b_ref["end_step"]) != cut + 1:
        bad.append(f"{lab}: the archived cut at step {cut} is not the terminal losing PlayHand of its last blind")
    if b_rep is None or b_ref is None or (int(b_rep["ante"]), b_rep["blind_key"], int(b_rep["entry_step"])) != \
            (int(b_ref["ante"]), b_ref["blind_key"], int(b_ref["entry_step"])):
        bad.append(f"{lab}: the cut is not inside one matching blind (ante, key, entry step)")
    else:
        if canonical(r29.entry_of(b_ref)) != canonical(r29.entry_of(b_rep)):
            bad.append(f"{lab}: the cut blind's entry fields differ")
    _same(lab, f"completed blind rows before {cut}", [b for b in ref["blinds"] if b["end_step"] <= cut],
          [b for b in rep["blinds"] if b["end_step"] <= cut], bad)
    for s in STEP_STREAMS:
        if s == "lhf_exec" and fill:
            continue                                  # a fill: no lhf_exec record through the cut (f_activity)
        _same(lab, f"{s} before {cut}", [x for x in ref[s] if x["step"] < cut], [x for x in rep[s] if x["step"] < cut],
              bad)
    _same(lab, f"hand rows through {cut}", [x for x in ref["hands"] if x["step"] <= cut],
          [x for x in rep["hands"] if x["step"] <= cut], bad)
    _same(lab, f"rr_track before {cut}", r29.track_prefix(ref["rr_track"], cut), r29.track_prefix(rep["rr_track"], cut),
          bad)
    bad += shop_failures(lab, ref, rep, cut)
    if fill:
        bad += f_activity(lab, rep, cut)
    rows = [r for r in rep["lh_log"] if r["step"] == cut]
    if n := sum(1 for r in ref["lh_log"] if r["step"] == cut) - 1:
        cutbad.append(f"{lab}: {n + 1} archived lh_log rows at the cut {cut}, not one")
    elif len(rows) != 1:
        cutbad.append(f"{lab}: {len(rows)} replay lh_log rows at the cut {cut}, not one")
    else:
        row = rows[0]
        fields = CUT_FIELDS + tuple(k for k in r29.LHF_ROW_KEYS if k in term or k in row)
        diff = [f for f in fields if canonical(term.get(f)) != canonical(row.get(f))]
        if diff:
            cutbad.append(f"{lab}: the cut row differs from the archived terminal candidate in {diff}")
    return bad, cutbad


PREFIX_STEP_STREAMS = (*STEP_STREAMS, "hands", "rr_track")


def step_failures(lab: str, ref: dict, rep: dict, fill: bool) -> list[str]:
    """Prefix mode reads steps: every stream the cut reads by step is a list on both sides (lhf_exec on a played
    reference; on a fill, the replay's lhf_exec when present), every row of it carries an integer step on both sides
    (the archive records one on all of them), and every blind row has integer entry and end steps."""
    bad = []
    for s in PREFIX_STEP_STREAMS:
        sides = (("reference", ref), ("replay", rep))
        if s == "lhf_exec" and fill:
            sides = (("replay", rep),) if "lhf_exec" in rep else ()
        for side, g in sides:
            xs = g.get(s)
            if not isinstance(xs, list):
                bad.append(f"{lab}: the {side} lacks the {s} stream")
            elif n := sum(not r29.is_int(x.get("step")) for x in xs):
                bad.append(f"{lab}: {n} {side} {s} rows without an integer step")
    for side, g in (("reference", ref), ("replay", rep)):
        if n := sum(not (r29.is_int(b.get("entry_step")) and r29.is_int(b.get("end_step"))) for b in g.get("blinds", [])):
            bad.append(f"{lab}: {n} {side} blind rows without integer entry and end steps")
    return bad


def shop_failures(lab: str, ref: dict, rep: dict, cut: int) -> list[str]:
    """Shop and pack records at the cut (Sol r2 item 3): every replay event carries a step; the full ordered archived
    stream equals the replay's events strictly before the cut (step dropped), lengths and contents; the archived visit
    summaries equal the replay's completed visits before the cut."""
    bad = []
    ev = rep.get("events", [])
    if any(not r29.is_int(e.get("step")) for e in ev):
        return [f"{lab}: replay shop or pack events without a live step"]
    before = [{k: v for k, v in e.items() if k != "step"} for e in ev if e["step"] < cut]
    a = strip_timing(ref.get("events", []))
    if canonical(a) != canonical(strip_timing(before)):
        bad.append(f"{lab}: shop and pack events before the cut differ (archive {len(a)}, replay {len(before)}; first "
                   f"at {r29._first_diff(a, before) + 1})")  # noqa: SLF001
    n = visits_before(rep, cut)
    va, vb = ref["row"].get("visits") or [], (rep["row"].get("visits") or [])[:n]
    if len(va) != n or canonical(strip_timing(va)) != canonical(strip_timing(vb)):
        bad.append(f"{lab}: archived visit summaries ({len(va)}) are not the replay's {n} completed visits before the cut")
    return bad


# ------------------------------------------------------------------------------------------------ bounds and LD rows
def control_hand(ref: dict, r: dict) -> dict | None:
    """The archived executed PlayHand at step + 1 in the candidate's blind."""
    b = blind_at(ref, int(r["step"]))
    xs = [h for h in ref.get("hands", []) if _i(h.get("step")) == int(r["step"]) + 1 and b is not None
          and _i(h.get("blind_no")) == _i(b.get("blind_no"))]
    return xs[0] if len(xs) == 1 else None


def is_num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def finite_u(r: dict) -> bool:
    return is_num(r.get("u")) and math.isfinite(r["u"])


def static_of(r: dict) -> bool:
    """rust_score.is_static_deterministic on the logged decision: no chance joker on the board, no chance card (its
    center, the public key's third field) in the hand."""
    import rust_score as rs
    return not (set(r.get("board") or []) & rs.CHANCE_JOKERS) and \
        not any(isinstance(h, list) and len(h) > 2 and h[2] in rs.CHANCE_CARDS for h in r.get("hand") or [])


def ld_class(arch: dict, r: dict) -> str:
    """The live pinned class of a candidate (ld_rule.LDHand.dig): hidden (the archived row is not plain), The Hook, an
    F3-excluded board, else plain (a supported board with a bound)."""
    import ld_rule
    if not R.plain(arch):
        return "hidden"
    if arch["blind_key"] == ld_rule.HOOK:
        return "hook"
    if set(r.get("board") or []) & ld_rule.EXCLUDED_JOKERS:
        return "excluded"
    return "plain"


def want_reasons(arch: dict, r: dict) -> set[str]:
    """Every failing guard ld_rule records at this candidate, from the archive and the logged board and offer."""
    import ld_rule
    cls = ld_class(arch, r)
    board = set(r.get("board") or [])
    out: set[str] = set()
    if cls == "hidden":
        out.add("hidden")
    if ld_rule.MR_BONES in board:
        out.add("mr_bones")
    if arch["blind_key"] == ld_rule.HOOK:
        out.add("the_hook")
    if board & ld_rule.EXCLUDED_JOKERS:
        out.add("excluded_class")
    if not r.get("offered_disc"):
        out.add("no_offered_discard")
    if cls == "plain" and finite_u(r) and r["u"] >= arch["need"]:
        out.add("u_at_or_above_need")
    return out


def trace_action(rep: dict, step: int) -> int | None:
    """The executed action index the replay's trace records at an agent step (one entry), else None."""
    xs = [x for x in rep.get("trace") or [] if isinstance(x, (list, tuple)) and len(x) == 3 and x[0] == step]
    return xs[0][1] if len(xs) == 1 else None


def row_failures(lab: str, ref: dict, rep: dict, arch: dict, r: dict, acted_ok: bool) -> list[str]:
    """One LD row against its archived candidate row: the candidate fields and the baseline play bound to the archive,
    the class, route and reason rules applied here (not read from the row), the executed action bound to the trace and
    to the play loop's execution record (`live_*`, so the shadow run proves the stamp before F8), and on a row that
    kept the control action the replay's own hand at step + 1 equal to the archived one."""
    s = arch["step"]
    bad = []
    if diff := [f for f in CUT_FIELDS if canonical(r.get(f)) != canonical(arch.get(f))]:
        bad.append(f"{lab}: LD row at step {s} differs from the archived candidate in {diff}")
    if (r.get("base_type"), r.get("base_targets")) != (arch["lh_type"], arch["lh_targets"]):
        bad.append(f"{lab}: LD row at step {s} has a baseline play other than the archived one")
    cls = ld_class(arch, r)
    if (r.get("path") == "hidden") != (cls == "hidden"):
        bad.append(f"{lab}: LD row at step {s} has path {r.get('path')!r}; the archived row is "
                   f"{'hidden' if cls == 'hidden' else 'plain'}")
    if set(r.get("reasons") or []) != want_reasons(arch, r) or r.get("row") != ("declined" if want_reasons(arch, r)
                                                                              else "ld"):
        bad.append(f"{lab}: LD row at step {s} is {r.get('row')} {sorted(r.get('reasons') or [])}; the class and guard "
                   f"rules give {sorted(want_reasons(arch, r))}")
    if cls == "plain":
        if not finite_u(r):
            bad.append(f"{lab}: supported plain candidate at step {s} without a finite numeric U ({r.get('u')!r})")
        if r.get("static") is not static_of(r):
            bad.append(f"{lab}: LD row at step {s} says static {r.get('static')}; its board and hand say {static_of(r)}")
        route = "preview" if static_of(r) else "high"
        if r.get("u_route") != route:
            bad.append(f"{lab}: LD row at step {s} has U route {r.get('u_route')!r}, not {route!r}")
        elif route == "preview" and finite_u(r) and float(r["u"]) != float(arch["best_score"]):
            bad.append(f"{lab}: static U {r['u']} at step {s} is not the archived preview total {arch['best_score']}")
        if len(r.get("hand") or []) != arch["n_hand"]:
            bad.append(f"{lab}: LD row at step {s} logs {len(r.get('hand') or [])} hand cards, not {arch['n_hand']}")
    elif r.get("u") is not None or r.get("acted") or r.get("row") != "declined":
        bad.append(f"{lab}: {cls} candidate at step {s} must decline with no bound ({r.get('row')}, U {r.get('u')})")
    kept = r.get("exec_index") == r.get("base_index") and r.get("acted") == 0
    if not kept and not (acted_ok and r.get("row") == "ld" and r.get("acted") == 1):
        bad.append(f"{lab}: LD row at step {s} changed the control action without acting")
    t = trace_action(rep, s)
    if t is None or t != r.get("exec_index"):
        bad.append(f"{lab}: LD row at step {s} executed {r.get('exec_index')}; the trace records {t}")
    if (r.get("live_type"), r.get("live_targets")) != (r.get("exec_type"), r.get("exec_targets")):
        bad.append(f"{lab}: LD row at step {s}: the play loop executed {r.get('live_type')} {r.get('live_targets')!r}, "
                   f"the row says {r.get('exec_type')} {r.get('exec_targets')!r}")
    if kept:
        h_ref = control_hand(ref, arch)
        h_rep = [h for h in rep.get("hands", []) if h.get("step") == s + 1]
        if h_ref is None or len(h_rep) != 1 or canonical(strip_timing(h_rep[0])) != canonical(strip_timing(h_ref)):
            bad.append(f"{lab}: the replay's control hand at step {s + 1} is not the archived one")
    return bad


def bound_failures(lab: str, ref: dict, rep: dict, cut: int | None, static_equal: bool) -> tuple[list[str], list[str], dict]:
    """(coverage failures, stop-6 failures, counts) over the replay's LD rows through and including the cut (all of them
    when LD never acts). Coverage: the LD rows in that span join one to one to the archived candidate rows in it, each
    bound by `row_failures`; every supported plain row matches one archived control PlayHand at step + 1. Stop 6: U
    below that total (amendment A1 item 1). `static_equal`: also require U == total on static boards (F3(c),
    shadow)."""
    cov, low, n = [], [], collections.Counter()
    span = lambda s: cut is None or s <= cut  # noqa: E731
    arch = {r["step"]: r for r in ref.get("lh_log", []) if R.candidate(r) and span(r["step"])}
    rows = collections.defaultdict(list)
    for r in rep.get("ld_log", []):
        if not r29.is_int(r.get("step")):
            cov.append(f"{lab}: an LD row without an integer step")
        elif span(r["step"]):
            rows[r["step"]].append(r)
    for s in sorted(set(arch) - set(rows)):
        cov.append(f"{lab}: archived candidate row at step {s} has no replay ld_log row")
    for s, xs in sorted(rows.items()):
        if s not in arch:
            cov.append(f"{lab}: LD row at step {s} has no archived candidate row")
            continue
        if len(xs) != 1:
            cov.append(f"{lab}: {len(xs)} LD rows at step {s}, not one")
            continue
        r, a = xs[0], arch[s]
        n["rows"] += 1
        cov += row_failures(lab, ref, rep, a, r, acted_ok=(s == cut))
        if ld_class(a, r) != "plain":
            n["no_bound"] += 1
            continue
        h = control_hand(ref, a)
        if h is None:
            cov.append(f"{lab}: candidate at step {s} has no archived control PlayHand at step {s + 1}")
            continue
        if not finite_u(r):
            continue
        n["compared"] += 1
        n[f"route_{r.get('u_route')}"] += 1
        if float(r["u"]) < float(h["total"]):
            low.append(f"{lab}: U {r['u']} below the control total {h['total']} at step {s}")
        elif static_equal and static_of(r) and float(r["u"]) != float(h["total"]):
            cov.append(f"{lab}: static board U {r['u']} is not the control total {h['total']} at step {s}")
        n["above"] += int(float(r["u"]) > float(h["total"]))
    return cov, low, n


def targets_of(x) -> list[int] | None:
    """A logged target string ("0 1 4") as slot indices, or None."""
    try:
        return [int(i) for i in str(x).split()]
    except ValueError:
        return None


def rule_choice(r: dict) -> list[int] | None:
    """The frozen choice from a row's logged candidates (plan section 2, action items 1-3): C1 or C2, ranked targets in
    lexicographic order, each with a mean score in [0, 1], C2 a single target; the highest mean wins, ties to fewer
    cards, then the smaller sorted slot tuple. First-largest: its one unranked target. None when the candidates do not
    give a choice."""
    import ld_rule
    cands, level = r.get("cands") or [], r.get("level")
    try:
        ts = [tuple(int(i) for i in c[0]) for c in cands]
    except (TypeError, ValueError, IndexError):
        return None
    if level == "first_largest":                    # the first offered discard with the most cards (code review r3)
        try:
            offered = [tuple(int(i) for i in t) for t in r.get("offered_disc") or []]
        except (TypeError, ValueError):             # a malformed offer gives no choice (code review r4 should-fix)
            return None
        first = max(offered, key=len) if offered else None
        return list(ts[0]) if len(ts) == 1 and cands[0][1] is None and ts[0] == first else None
    scores = [c[1] for c in cands]
    if level not in ("C1", "C2") or not ts or ts != sorted(set(ts)) or len(ts) > ld_rule.MAX_CANDIDATES or \
            (level == "C2" and len(ts) != 1) or not all(is_num(x) and 0 <= x <= 1 for x in scores):
        return None
    return list(min(zip(ts, scores), key=lambda p: (-p[1], len(p[0]), p[0]))[0])


def trigger_field_failures(r: dict) -> list[str]:
    """The logged trigger on an acted row (code review r3 should-fix): an exact-zero search, a baseline PlayHand and the
    plain-path markers (no face-down card, no anonymous discards)."""
    bad = []
    if not is_num(r.get("best_value")) or float(r["best_value"]) != 0.0:
        bad.append(f"search value {r.get('best_value')!r} is not exactly 0")
    if _i(r.get("base_type"), -1) != PLAY:
        bad.append(f"baseline action type {r.get('base_type')!r} is not a PlayHand")
    if _i(r.get("n_face_down"), -1) != 0 or _i(r.get("m_size") or 0, -1) != 0:
        bad.append(f"not the plain path (n_face_down {r.get('n_face_down')!r}, m_size {r.get('m_size')!r})")
    return bad


def live_ld_failures(lab: str, rep: dict) -> tuple[list[str], list[str]]:
    """(stop 5, stop 8) on every executed LD action (`acted`), after the cut as at it (code review r2 item 1), from the
    row's own fields. Stop 5, a supported plain LD decision with an established bound below need: an "ld" row with no
    reason that says it acted, the trigger state (one hand and a discard left, not the hidden path, no Hook, no Mr.
    Bones, no F3-excluded board), U a finite number below need, and the route its logged board and hand give (preview on
    a static board, with U the preview total; high otherwise). Stop 8, the executed action: a unique integer step, a
    discard whose target is the rule's choice (`rule_choice`), LD's would-be action and an offered discard, and the
    execution record at its step (the trace's index is the executed index, not the baseline index; the play loop's
    `live_*` entry is the executed discard)."""
    import ld_rule
    s5, s8 = [], []
    steps = collections.Counter(r["step"] for r in rep.get("ld_log", []) if r29.is_int(r.get("step")))
    for r in acted(rep):
        s = r.get("step")
        if not r29.is_int(s) or steps[s] != 1:
            s8.append(f"{lab}: LD action at step {s!r} is not the only LD row at one integer step")
            continue
        board = set(r.get("board") or [])
        st = static_of(r)
        if r.get("row") != "ld" or r.get("reasons") or _i(r.get("acted"), 0) != 1 or r.get("path") not in ("lh2", "plain") \
                or _i(r.get("hands_left"), -1) != 1 or _i(r.get("discards_left"), 0) < 1 or not finite_u(r) \
                or not r29.is_int(r.get("need")) or r["u"] >= r["need"] or r.get("blind_key") == ld_rule.HOOK \
                or ld_rule.MR_BONES in board or board & ld_rule.EXCLUDED_JOKERS or r.get("static") is not st \
                or r.get("u_route") != ("preview" if st else "high") \
                or (st and float(r["u"]) != float(r.get("best_score", float("nan")))):
            s5.append(f"{lab}: LD action at step {s} without an established bound below need on a supported plain "
                      f"decision ({r.get('row')} {r.get('reasons')}, path {r.get('path')}, hands {r.get('hands_left')}, "
                      f"U {r.get('u')} by {r.get('u_route')!r}, need {r.get('need')}, board {sorted(board)})")
        if tf := trigger_field_failures(r):
            s5.append(f"{lab}: LD action at step {s} without the logged trigger: {'; '.join(tf)}")
        t = targets_of(r.get("exec_targets"))
        if _i(r.get("exec_type"), -1) != DISCARD or t is None or t not in (r.get("offered_disc") or []) or \
                t != r.get("chosen") or t != rule_choice(r) or \
                (_i(r.get("would_type"), -1), targets_of(r.get("would_targets"))) != (DISCARD, t):
            s8.append(f"{lab}: LD action at step {s} ({r.get('exec_type')}, {t}) is not the rule's chosen offered "
                      f"discard (chosen {r.get('chosen')}, would {r.get('would_targets')!r})")
        tr = trace_action(rep, s)
        if tr is None or tr != r.get("exec_index") or r.get("exec_index") == r.get("base_index") or \
                (r.get("live_type"), r.get("live_targets")) != (r.get("exec_type"), r.get("exec_targets")):
            s8.append(f"{lab}: LD action at step {s} has no execution record binding it (trace {tr}, executed index "
                      f"{r.get('exec_index')}, live {r.get('live_type')} {r.get('live_targets')!r})")
    return s5, s8


# ------------------------------------------------------------------------------------------------ identity
def identity_failures(lab: str, k: int, g: dict, arm: str) -> list[str]:
    """Section 4: the replay's full run identity against its own pins before gameplay: the LHF arm's gameplay identity
    (model flags, obs, AO, RR, RR78, LH, LHF with its module hash; round29_check.want_identity), the arm's `ld` block
    (ld_rule.config, module hash), the copy's model sha256 and a frozen platform wheel."""
    import ld_rule
    import rust_scripted_shop as rss
    got = g.get("identity") or {}
    bad = []
    want = {**r29.want_identity(k, BASE), "ld": ld_rule.config(rss.ARMS[arm]["ld"])}
    if canonical(r29.gameplay(got)) != canonical(want):
        bad.append(f"{lab}: identity differs from the {arm} pins in {r29.sc.differing_keys(r29.gameplay(got), want)}")
    if got.get("model_sha256") != r29.PINS[k]:
        bad.append(f"{lab}: model sha256 is not copy {k}'s pin")
    if r29.c22.engine_platform(got.get("engine")) is None:
        bad.append(f"{lab}: engine {got.get('engine')} is not a frozen platform wheel")
    return bad


def ao_failures(lab: str, g: dict) -> list[str]:
    """Each game's AO stream (code review r1 should-fix; the aggregate changed-reorder gate stays on the merged panel):
    present, one firing per in-scope shop exit (a shop NextRound at Antes 3-8, joker_order_rule.ANTES) in exit order,
    visits increasing, and the row's firing, changing-firing and swap counts equal to the stream's."""
    import joker_order_rule as jor
    ao = g.get("ao_log")
    if not isinstance(ao, list):
        return [f"{lab}: no ao_log stream"]
    exits = [int(e["ante"]) for e in g.get("events", []) if e.get("phase") == "shop" and e.get("action") == "NextRound"
             and int(e.get("ante", 0)) in jor.ANTES]
    bad = []
    if [int(a.get("ante", -1)) for a in ao] != exits:
        bad.append(f"{lab}: {len(ao)} AO firings for {len(exits)} in-scope shop exits")
    visits = [a.get("visit") for a in ao]
    if not all(r29.is_int(v) for v in visits) or any(b <= a for a, b in zip(visits, visits[1:])):
        bad.append(f"{lab}: AO firing visits are not increasing")
    row = g.get("row") or {}
    for f, n in (("ao_firings", len(ao)), ("ao_changing_firings", sum(_i(a.get("changed"), 0) == 1 for a in ao)),
                 ("ao_swaps", sum(_i(a.get("swaps"), 0) for a in ao))):
        if row.get(f) != n:
            bad.append(f"{lab}: row {f} {row.get(f)} is not the AO stream's {n}")
    return bad


def record_binding_failures(lab: str, g: dict, arm: str, platform: str | None) -> list[str]:
    """Each record bound to its launch (code review r1 should-fix): the arm its list plays, the baseline's thresholds
    (the LD arms inherit LHF2RR78AOa4's) and, when the run's platform is known, that platform's pinned engine on the
    three fields a game identity records."""
    import dataclasses
    import rust_scripted_shop as rss
    bad = []
    if g.get("arm") != arm:
        bad.append(f"{lab}: arm {g.get('arm')!r}, its list plays {arm}")
    want = dataclasses.asdict(rss.ARM_THRESHOLDS.get(BASE, rss.THRESHOLDS))
    if canonical(g.get("thresholds")) != canonical(want):
        bad.append(f"{lab}: thresholds are not the baseline's")
    if platform is not None:
        eng = (g.get("identity") or {}).get("engine") or {}
        got = {k: eng.get(k) for k in ("version", "wheel", "wheel_sha256")}
        if canonical(got) != canonical(r29.PLATFORM_ENGINES.get(platform)):
            bad.append(f"{lab}: engine {got} is not the launched {platform} host's pinned wheel")
    return bad


# ------------------------------------------------------------------------------------------------ per game
def termination_failures(lab: str, rep: dict) -> list[str]:
    """Stop 8 on the terminal record itself: exactly one game_end row whose outcome is a win or a loss agreeing with
    the run row (a step-cap truncation, a dead end, a missing, doubled or contradicting record each fail), and every
    other reconciliation of Round 28's gate 6 (blind counts, the last blind row, no dead end), unfiltered."""
    ends = rep.get("game_end")
    if not isinstance(ends, list) or len(ends) != 1 or not isinstance(ends[0], dict):
        return [f"{lab}: no single game_end record ({'absent' if ends is None else len(ends) if isinstance(ends, list) else ends!r})"]
    if not isinstance(rep.get("row"), dict) or rep["row"].get("won") not in (0, 1) or isinstance(rep["row"].get("won"), bool):
        return [f"{lab}: the run row has no won flag to reconcile the game_end record with"]
    out = ends[0].get("outcome")
    want = "won" if rep["row"]["won"] else "lost"
    bad = [] if out == want else [f"{lab}: game_end outcome {out!r}" + (" (truncated by a step cap)" if out == "truncated"
                                                                     else "") + f", the run row says {want}"]
    return bad + [m for m in r28.termination_failures(lab, rep) if m not in bad]


def game_check(key: tuple[int, int], ref: dict, rep: dict | None, fill: bool, kind: str, mode: str,
               check_identity: bool = True, platform: str | None = None) -> dict:
    """One replay against its world record. `kind`: trigger / hidden_only / none (R.classify); `mode`: "shadow" (F6:
    end to end, F3(c) with static equality) or "pilot" (stops). Returns {"stops": {n: [msgs]}, "coverage": [...],
    "counts": {...}, "cut": step or None}."""
    lab = f"copy {key[0]} deal {key[1]}"
    stops = collections.defaultdict(list)
    if rep is None:
        stops[8].append(f"{lab}: no complete record (crash, refusal or missing game)")
        return {"stops": dict(stops), "coverage": [], "counts": {}, "cut": None}
    cut = cut_of(rep)
    if check_identity:
        stops[2] += identity_failures(lab, key[0], rep, SHADOW if mode == "shadow" else ACT)
        stops[2] += record_binding_failures(lab, rep, SHADOW if mode == "shadow" else ACT, platform)
    stops[2] += trace_failures(lab, rep)              # F6 overlap and the stop-7 repeat read the trace
    stops[2] += ao_failures(lab, rep)
    if cut is None:
        stops[2] += end_to_end_failures(lab, ref, rep, fill)
    else:
        if mode == "shadow":
            stops[2].append(f"{lab}: an executed LD action in the shadow run")
        bad, cutbad = prefix_failures(lab, ref, rep, fill)
        stops[2] += bad
        stops[3] += cutbad
        term = archived_terminal(ref)
        if kind != "trigger" or term is None or int(term["step"]) != cut:
            stops[4].append(f"{lab}: first LD action at step {cut}, not at the archived terminal candidate")
    cov, low, counts = bound_failures(lab, ref, rep, cut, mode == "shadow")
    stops[6] += low
    s5, s8 = live_ld_failures(lab, rep)
    stops[5] += s5
    stops[8] += s8 + termination_failures(lab, rep)
    rb, ra = (int(ref["row"]["blinds"]), int(ref["row"]["won"])), (int(rep["row"]["blinds"]), int(rep["row"]["won"]))
    if ra[0] < rb[0] or ra[1] < rb[1]:
        stops[1].append(f"{lab}: blinds/won {ra} below the world's {rb}")
    return {"stops": {k: v for k, v in stops.items() if v}, "coverage": cov, "counts": dict(counts), "cut": cut,
            "blinds": ra[0] - rb[0], "wins": ra[1] - rb[1]}


def trace_failures(lab: str, g: dict) -> list[str]:
    """The per-step trace is present and complete: one [step, action, state hash] entry per engine step, steps 0..n-1
    in order (scripted shop steps included, with their engine step), an integer action and a string hash each, and as
    many entries as the row's engine steps."""
    t = g.get("trace")
    if not isinstance(t, list) or not t:
        return [f"{lab}: no step trace"]
    ok = all(isinstance(x, (list, tuple)) and len(x) == 3 and r29.is_int(x[0]) and r29.is_int(x[1])
             and isinstance(x[2], str) for x in t)
    if not ok or [x[0] for x in t] != list(range(len(t))):
        return [f"{lab}: the step trace is not one entry per engine step 0..{len(t) - 1}"]
    n = (g.get("row") or {}).get("engine_steps")
    if not r29.is_int(n) or n != len(t):
        return [f"{lab}: {len(t)} trace entries for {n} engine steps"]
    return []


def repeat_failures(lab: str, a: dict, b: dict) -> list[str]:
    """Stop 7 (smoke to pilot): both traces present and complete first; then LD rows, chosen and executed actions,
    state hashes (trace) and outcomes repeat exactly, timing stripped."""
    bad = trace_failures(f"{lab} (smoke)", a) + trace_failures(f"{lab} (replay)", b)
    if bad:
        return bad
    _same(lab, "ld_log rows", a.get("ld_log", []), b.get("ld_log", []), bad)
    if canonical(a.get("trace")) != canonical(b.get("trace")):
        bad.append(f"{lab}: step traces (actions, state hashes) differ")
    if canonical(strip_timing(a["row"])) != canonical(strip_timing(b["row"])):
        bad.append(f"{lab}: game rows (outcomes) differ")
    return bad


def overlap_failures(lab: str, shadow: dict, pilot: dict) -> list[str]:
    """F6 overlap (plan section 4): the live shadow and pilot traces, (step, action, state hash after the step) with
    scripted shop actions as step None, are equal through the pre-action state at the pilot's first LD action (every
    entry before the first entry whose step is the cut), or end to end when the pilot never acts."""
    def norm(t):
        return None if t is None else [json.loads(canonical(x)) for x in t]   # tuples and lists alike
    a, b = norm(shadow.get("trace")), norm(pilot.get("trace"))
    if a is None or b is None:
        return [f"{lab}: a shadow or pilot record has no trace"]
    cut = cut_of(pilot)
    if cut is None:
        return [] if a == b else [f"{lab}: shadow and pilot traces differ (no LD action)"]
    def before(t):
        i = next((i for i, x in enumerate(t) if x[0] == cut), None)
        return None if i is None else t[:i]
    pa, pb = before(a), before(b)
    if pa is None or pb is None:
        return [f"{lab}: the cut step {cut} is missing from the {'shadow' if pa is None else 'pilot'} trace"]
    if pa != pb:
        i = next((i for i, (x, y) in enumerate(zip(pa, pb)) if x != y), min(len(pa), len(pb)))
        return [f"{lab}: shadow and pilot traces differ before the cut step {cut} (entry {i})"]
    return []


# ------------------------------------------------------------------------------------------------ runs
def check_run(games: dict, mode: str, W: dict | None = None, prov: dict | None = None,
              lists: dict | None = None, smoke: dict | None = None, shadow: dict | None = None,
              failed: dict | None = None, platform: str | None = None, timing: dict | None = None,
              manifest: dict | None = None, arch: dict | None = None) -> dict:
    """Every pinned pair of the run's lists against the world; missing pairs are stop-8 failures. A game the dispatcher
    rejected (`failed`: {key: {"stop", "error", "failures"}}, round31_dispatch.accepted) keeps its failures under
    their stops (`ledger_stops`)."""
    if W is None:
        import round30_check as r30
        W, prov = r30.world()
    cls = R.classify(W)
    lists = lists if lists is not None else expected(mode)
    want = [kd for v in lists.values() for kd in v]
    per = {}
    for key in want:
        per[key] = game_check(key, W[key], games.get(key), prov[key] == "fill", cls[key]["kind"], mode,
                              platform=platform)
        f = (failed or {}).get(key)
        if key not in games and f is not None:
            per[key]["stops"], per[key]["coverage"] = ledger_stops(key, f)
    stray = sorted(set(games) - set(want))
    stops = collections.defaultdict(list)
    for key, c in per.items():
        for n, msgs in c["stops"].items():
            stops[n] += msgs
    if stray:
        stops[8].append(f"games outside the pinned lists: {stray[:5]}")
    if smoke is not None:
        for key, s in smoke.items():
            if key in games:
                stops[7] += repeat_failures(f"copy {key[0]} deal {key[1]} smoke", s, games[key])
    if shadow is not None:                                   # F6 overlap: the pilot replays of the shadow's games
        for key, s in shadow.items():
            if key in games:
                stops[2] += overlap_failures(f"copy {key[0]} deal {key[1]} shadow", s, games[key])
    cov = [m for c in per.values() for m in c["coverage"]]
    out = {"mode": mode, "games": len(want), "recorded": len(set(games) & set(want)),
           "stops": {str(n): msgs for n, msgs in sorted(stops.items()) if msgs}, "coverage_failures": cov,
           "readouts": readouts(per, games, W, cls, mode, timing=timing, manifest=manifest, arch=arch)}
    if mode == "shadow":
        out["roll_coverage"] = roll_coverage(games, W, cls)
        out["status"] = "PASS" if not out["stops"] and not cov and not out["roll_coverage"]["uncovered"] else "FAIL"
    else:
        out["status"] = "PASS" if not out["stops"] and not cov else "STOP"
    return out


def ledger_stops(key: tuple[int, int], f: dict) -> tuple[dict[int, list[str]], list[str]]:
    """A rejected record's failures as the dispatcher wrote them (round31_dispatch.gate_failures): "stop N: msg" under
    stop N, "coverage: msg" as coverage, anything else (a worker error) under the ledger's stop (8 when absent)."""
    stops, cov = collections.defaultdict(list), []
    for m in f.get("failures") or [f.get("error") or "no reason recorded"]:
        head, _, rest = m.partition(": ")
        if head.startswith("stop ") and head[5:].isdigit():
            stops[int(head[5:])].append(rest)
        elif head == "coverage":
            cov.append(rest)
        else:
            stops[int(f.get("stop") or 8)].append(f"copy {key[0]} deal {key[1]}: {f.get('error') or m}")
    return dict(stops), cov


def expected(mode: str) -> dict[str, list[tuple[int, int]]]:
    """The committed lists a run plays: the shadow list, or the screen and pilot cell lists."""
    def read(n):
        return [(copy_from_name(a), int(d)) for a, d in (x.split() for x in (R.OUT / f"{n}.txt").read_text().splitlines())]
    if mode == "shadow":
        return {"shadow": read("shadow")}
    if mode == "smoke":
        return {"smoke": read("smoke")}
    return {"screen": read("screen"), **{f"pilot_{i:02d}_{c[0]}": read(f"pilot_{i:02d}_{c[0]}")
                                         for i, c in enumerate(R.CELLS, 1)}}


def roll_coverage(games: dict, W: dict, cls: dict) -> dict:
    """F3(c): each archived roll-board terminal candidate (334, The Hook's (2, 980267) included) has a replay ld_log row
    at its step."""
    roll = [k for k, v in cls.items() if v["kind"] == "trigger" and v["roll"]]
    unc = [k for k in roll if k not in games or int(cls[k]["row"]["step"]) not in
           {int(r["step"]) for r in games[k].get("ld_log", [])}]
    return {"roll_candidates": len(roll), "covered": len(roll) - len(unc), "uncovered": unc}


def timing_check(timing: dict | None, manifest: dict | None) -> dict:
    """The run's timing for decision inputs (plan section 4, Timing), validated as F8's is
    (round31_dispatch.ledger_timing_failures). {"complete", "failures"}; with no timing given, incomplete."""
    import round31_dispatch as D
    if not timing:
        return {"complete": False, "failures": ["no ledger timing"]}
    bad = D.ledger_timing_failures(timing, manifest)
    return {"complete": not bad, "failures": bad}


def readouts(per: dict, games: dict, W: dict, cls: dict, mode: str, timing: dict | None = None,
             manifest: dict | None = None, arch: dict | None = None) -> dict:
    """Section 4's readouts by cell and by copy (games, distinct deals, triggers, LD actions and discards per game,
    saves, blinds and wins gained, paired losses, fallback levels, decline reasons, failed, truncated and missing
    records, active seconds), the Ante 8 Boss save rate, the deal-level blinds difference, and the timing inputs. Times
    come only from the ledger's pause-corrected active seconds (`timing`: {(copy, deal): {t0, t1, active}}); per-trigger
    seconds (the LD row's own perf_counter span) only from games whose window no pause overlapped. A decision input
    (elapsed factor, seconds per game, seconds per trigger, the cost ratio) is None when the timing is incomplete. The
    cost ratio is the timed games' active seconds over their archived checkpoint seconds (`arch`, validated by
    round30_check.archive_c: matched denominators), by group and overall."""
    import round31_dispatch as D
    cell_of = {k: f"a{v['cell'][0]}_{v['cell'][1].lower()}" for k, v in cls.items() if v["kind"] == "trigger"}
    rows = collections.defaultdict(collections.Counter)
    deals = collections.defaultdict(set)
    tc = timing_check(timing, manifest)
    pauses = (manifest or {}).get("pauses") or []
    trig_s, trig_n, excluded = 0.0, 0, 0
    for key, c in per.items():
        g = games.get(key)
        groups = (cell_of.get(key, cls[key]["kind"]), f"copy{key[0]}")
        for grp in groups:
            rows[grp]["failed"] += int(bool(c["stops"]))
            rows[grp]["truncations"] += int(any("truncat" in m for m in c["stops"].get(8, [])))
            rows[grp]["missing"] += int(g is None)
            rows[grp]["games"] += 0
        if g is None:
            continue
        t = (timing or {}).get(key) or {}
        clean = bool(t) and not D.timing_failures({"copy": key[0], "deal": key[1], **t}) and \
            D.overlap(pauses, t["t0"], t["t1"], t["t1"]) == 0
        lds = [r for r in g.get("ld_log", []) if r.get("row") == "ld"]
        if clean:
            trig_s += sum(float(r.get("seconds", 0)) for r in lds)
            trig_n += len(lds)
        else:
            excluded += 1
        for grp in groups:
            x = rows[grp]
            deals[grp].add(key[1])
            x["games"] += 1
            x["triggers"] += int(cls[key]["kind"] == "trigger")
            n_act = len(acted(g))
            x["ld_actions"] += n_act
            x["ld_discards"] += sum(1 for r in acted(g) if _i(r.get("exec_type"), -1) == DISCARD)
            x["games_with_ld"] += int(n_act > 0)
            x["blinds_gained"] += c.get("blinds", 0)
            x["wins_gained"] += c.get("wins", 0)
            x["paired_losses"] += int(c.get("blinds", 0) < 0 or c.get("wins", 0) < 0)
            x["saves"] += int(save(key, g, cls))
            if clean:
                x["trigger_seconds"] += sum(float(r.get("seconds", 0)) for r in lds)
                x["timed_triggers"] += len(lds)
            if t.get("active") is not None:
                x["active_seconds"] += float(t["active"])
                x["timed_games"] += 1
                if arch and key in arch:
                    x["archived_seconds"] += float(arch[key])
            for r in g.get("ld_log", []):
                x[f"level_{r.get('level') or 'none'}"] += int(r.get("row") == "ld")
                x[f"declined_{'+'.join(r.get('reasons') or []) or 'none'}"] += int(r.get("row") == "declined")
    by_group = {}
    for grp, x in sorted(rows.items()):
        d = dict(x)
        d["deals"] = len(deals[grp])
        d["discards_per_game"] = d.get("ld_discards", 0) / d["games"] if d.get("games") else None
        d["seconds_per_game"] = d["active_seconds"] / d["timed_games"] if tc["complete"] and d.get("timed_games") \
            else None
        d["seconds_per_trigger"] = d["trigger_seconds"] / d["timed_triggers"] if tc["complete"] and \
            d.get("timed_triggers") else None
        d["cost_ratio"] = d["active_seconds"] / d["archived_seconds"] if tc["complete"] and d.get("archived_seconds") \
            else None
        by_group[grp] = d
    a8 = [k for k, v in cell_of.items() if v == "a8_boss"]
    saved = [k for k in a8 if k in games and save(k, games[k], cls)]
    acted8 = [k for k in a8 if k in games and acted(games[k])]
    by_deal = collections.defaultdict(list)
    for (k, d), c in per.items():
        if games.get((k, d)) is not None:
            by_deal[d].append(c.get("blinds", 0))
    diffs = [sum(by_deal[d]) / 3 if d in by_deal else 0.0 for d in range(980000, 981000)]
    mean = sum(diffs) / len(diffs)
    sd = math.sqrt(sum((x - mean) ** 2 for x in diffs) / (len(diffs) - 1))
    route = collections.Counter()
    for c in per.values():
        route.update({k: v for k, v in c["counts"].items() if k.startswith("route_")})
    act = [float(t["active"]) for t in (timing or {}).values() if t.get("active") is not None]
    return {"by_group": by_group,
            "a8_boss_saves": {"saved": len(saved), "of": len(a8), "acted": len(acted8),
                              "saved_given_acted": sum(k in saved for k in acted8),
                              "exact_95": clopper_pearson(len(saved), len(a8)),
                              "deal_cluster_95": cluster_interval([(d, int(k in saved)) for k, d in a8])},
            "deal_blinds": {"mean": mean, "sd": sd, "deals": len(diffs)},
            "bound_routes": dict(route),
            "timing": {**tc, "per_trigger_excluded_games": excluded},
            "seconds_per_game": sum(act) / len(act) if tc["complete"] and act else None,
            "cost_ratio": (sum(float(t["active"]) for k, t in timing.items() if k in arch) /
                           sum(float(arch[k]) for k in timing if k in arch))
            if tc["complete"] and arch and any(k in arch for k in timing) else None,
            "seconds_per_trigger": trig_s / trig_n if tc["complete"] and trig_n else None,
            "elapsed_factor": elapsed_factor(manifest, timing),
            "control_clears": control_clears(per, games, W)}


def control_clears(per: dict, games: dict, W: dict) -> list[dict]:
    """Archived candidate rows in blinds the control cleared (the five Mr. Bones rows and the hidden (1, 980980)), each
    with the replay's ld_log row there (lever item 4; Sol r2 should-fix: the hidden one is an audit-only decline)."""
    out = []
    for key in per:
        ref, g = W[key], games.get(key)
        for r in ref.get("lh_log", []):
            if not R.candidate(r):
                continue
            b = blind_at(ref, int(r["step"]))
            if b is None or b.get("outcome") != "beaten":
                continue
            ld = None if g is None else next((x for x in g.get("ld_log", []) if int(x["step"]) == int(r["step"])), None)
            out.append({"copy": key[0], "deal": key[1], "step": r["step"], "hidden": not R.plain(r),
                        "ld_row": None if ld is None else ld.get("row"), "reasons": None if ld is None else ld.get("reasons"),
                        "replay_cleared": g is not None and any(int(x["blind_no"]) == int(b["blind_no"]) and
                                                                x.get("outcome") == "beaten" for x in g.get("blinds", []))})
    return out


def cluster_interval(units: list[tuple[int, int]]) -> tuple[float, float] | None:
    """A 95% normal interval for a proportion over units clustered by deal (ratio estimator, G / (G - 1) correction)."""
    if not units:
        return None
    by = collections.defaultdict(lambda: [0, 0])
    for d, y in units:
        by[d][0] += y
        by[d][1] += 1
    n, G = len(units), len(by)
    p = sum(y for _, y in units) / n
    if G < 2:
        return (p, p)
    var = G / (G - 1) * sum((s - p * m) ** 2 for s, m in by.values()) / n ** 2
    se = math.sqrt(var)
    return (max(0.0, p - 1.96 * se), min(1.0, p + 1.96 * se))


def elapsed_factor(manifest: dict | None, timing: dict | None) -> float | None:
    """The measured f: the run's active wall seconds over its games' ledger active worker-seconds per worker; None
    unless the timing is complete (timing_check) and the manifest gives the workers and the active seconds."""
    act = [float(t["active"]) for t in (timing or {}).values() if t.get("active") is not None]
    m = manifest or {}
    if not timing_check(timing, manifest)["complete"] or not act or not m.get("workers") or m.get("active_seconds") is None:
        return None
    return float(m["active_seconds"]) / (sum(act) / int(m["workers"]))


def save(key: tuple[int, int], g: dict, cls: dict) -> bool:
    """The trigger blind was cleared in the replay (a save)."""
    v = cls.get(key) or {}
    if v.get("kind") != "trigger":
        return False
    b = v["blind"]
    return any(int(x["blind_no"]) == int(b["blind_no"]) and x.get("outcome") == "beaten" for x in g.get("blinds", []))


def clopper_pearson(x: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """The exact binomial interval (descriptive), by bisection on the binomial tail."""
    if n == 0:
        return (0.0, 1.0)

    def tail_ge(p):
        return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(x, n + 1))

    def tail_le(p):
        return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(0, x + 1))

    def solve(f, target, lo=0.0, hi=1.0, up=True):
        for _ in range(60):
            mid = (lo + hi) / 2
            if (f(mid) < target) == up:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2
    lo = 0.0 if x == 0 else solve(tail_ge, alpha / 2)
    hi = 1.0 if x == n else solve(tail_le, alpha / 2, up=False)
    return (lo, hi)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mode", choices=("shadow", "smoke", "pilot"))
    ap.add_argument("out")
    ap.add_argument("--smoke", help="the smoke run's out (pilot: stop 7)")
    ap.add_argument("--shadow", help="the shadow run's out (pilot: the F6 overlap check)")
    ap.add_argument("--json", help="write the report here")
    a = ap.parse_args(argv)
    import round31_dispatch as D
    if a.mode == "pilot" and not (a.smoke and a.shadow):
        raise SystemExit("a pilot verdict needs --smoke and --shadow: the stop-7 repeat and the F6 overlap read them")
    games, failed = D.accepted(Path(a.out))           # the accepted ledger, hashes verified (code review r1 item 4)
    smoke = D.accepted(Path(a.smoke))[0] if a.smoke else None
    shadow = D.accepted(Path(a.shadow))[0] if a.shadow else None
    if a.mode == "pilot":
        if bad := D.reference_set_failures("smoke", smoke, expected("smoke")["smoke"]) + \
                D.reference_set_failures("shadow", shadow, expected("shadow")["shadow"]):
            raise SystemExit("; ".join(bad))
    man = json.loads((Path(a.out) / "manifest.json").read_text())
    led = [json.loads(x) for x in (Path(a.out) / "ledger.jsonl").read_text().splitlines() if x.strip()]
    timing = {(int(r["copy"]), int(r["deal"])): {k: r.get(k) for k in ("t0", "t1", "active")}
              for r in led if r["status"] == "pass"}
    import round30_check as r30
    W, prov = r30.world()
    by, bad = r30.archive_c(W, prov, {k: {"offered": prov[k] == "played"} for k in W}, r30.ARCHIVE)
    arch = None if bad else {(k, d): s for (k, _, d), s in by["by"].items()}   # matched denominators (archive_c)
    rep = check_run(games, "shadow" if a.mode == "shadow" else "pilot", W, prov, smoke=smoke, shadow=shadow,
                    lists=expected(a.mode), failed=failed, platform=man["platform"], timing=timing, manifest=man,
                    arch=arch)
    text = json.dumps(rep, indent=1, sort_keys=True, default=str)
    if a.json:
        Path(a.json).write_text(text + "\n")
    print(json.dumps({k: rep[k] for k in ("mode", "games", "recorded", "status")}))
    for n, msgs in rep["stops"].items():
        print(f"STOP {n} ({STOPS[int(n)]}): {len(msgs)}; first: {msgs[0]}")
    return 0 if rep["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
