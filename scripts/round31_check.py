"""Round 31 checker (round31_plan.md v3 sections 3 F3(c) and F6, 4; amendment A1): the Round 31 archive comparator,
the shadow checks, the Stage P validity stops and the readouts. Every game is keyed (copy, deal) and compared with its
world record (`round30_check.world`, pinned).

**Comparator (section 4).** Both sides first lose the `ld` identity block, the arm label, every `ld_*` row field, the
`ld_log` and `trace` streams and the replay-only `step` of shop and pack events. A replay with no executed LD action is
compared end to end (Round 29's rule: the row with timing and `lhf_*` summaries out, every declared stream, hand-event
steps kept, `lhf_exec` where both sides record it; a control fill also needs zero F activity in the replay). A replay
with an LD action is cut at its first one: the cut must be the archived terminal candidate (the game's last blind,
lost, step + 1 == end_step) and match it on the plan's fields; completed blinds, the cut blind's entry fields, the step
streams before the cut, hand rows through it, `rr_track` by Round 28's rule, the full ordered shop and pack stream
against replay events strictly before the cut, and the visit summaries of completed visits are compared exactly.

**Bounds (F3(c), stop 6 as amendment A1 item 1).** At every supported plain candidate the replay logs (an `ld_log` row
with a U) through and including the cut, or anywhere in a zero-LD replay, the archived control PlayHand at step + 1 in
the same blind must exist (one to one) and U must be at least its total; on a static board U equals it (F3(c), shadow).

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
    """The replay's executed LD actions (ld_log rows that changed the control's action), by step."""
    return sorted((r for r in g.get("ld_log", []) if r.get("row") == "ld" and _i(r.get("acted"), 0) == 1),
                  key=lambda r: int(r["step"]))


def cut_of(g: dict) -> int | None:
    a = acted(g)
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
        return bad, []                                # no step-cut comparison without valid steps on both sides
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
    rows = [r for r in rep["lh_log"] if r["step"] == cut and not r29.is_aside(r)]
    if len(rows) != 1:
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


def bound_failures(lab: str, ref: dict, rep: dict, cut: int | None, static_equal: bool) -> tuple[list[str], list[str], dict]:
    """(coverage failures, stop-6 failures, counts) over the replay's candidate rows through the cut (all of them when
    LD never acts). Coverage: every archived candidate row in that span has a replay ld_log row at its step, and every
    supported plain row with a U matches one archived control PlayHand at step + 1. Stop 6: U below that total.
    `static_equal`: also require U == total on static boards (F3(c))."""
    cov, low, n = [], [], collections.Counter()
    span = lambda s: cut is None or int(s) <= cut  # noqa: E731
    ld_at = {int(r["step"]): r for r in rep.get("ld_log", [])}
    for r in ref.get("lh_log", []):
        if R.candidate(r) and span(r["step"]) and int(r["step"]) not in ld_at:
            cov.append(f"{lab}: archived candidate row at step {r['step']} has no replay ld_log row")
    for s, r in sorted(ld_at.items()):
        if not span(s):
            continue
        n["rows"] += 1
        if r.get("u") is None:
            n["no_bound"] += 1
            if r.get("path") != "hidden" and r.get("blind_key") != ld_rule_hook() and "excluded_class" not in r["reasons"]:
                cov.append(f"{lab}: supported plain candidate at step {s} without a finite U")
            continue
        h = control_hand(ref, r)
        if h is None:
            cov.append(f"{lab}: candidate at step {s} has no archived control PlayHand at step {s + 1}")
            continue
        n["compared"] += 1
        n[f"route_{r.get('u_route')}"] += 1
        if float(r["u"]) < float(h["total"]):
            low.append(f"{lab}: U {r['u']} below the control total {h['total']} at step {s}")
        elif static_equal and r.get("static") and float(r["u"]) != float(h["total"]):
            cov.append(f"{lab}: static board U {r['u']} is not the control total {h['total']} at step {s}")
        n["above"] += int(float(r["u"]) > float(h["total"]))
    return cov, low, n


def ld_rule_hook() -> str:
    return "bl_hook"


def live_ld_failures(lab: str, rep: dict) -> tuple[list[str], list[str]]:
    """(stop 5, stop 8) on every executed LD action: an established bound below need on a supported board (no Hook, no
    Mr. Bones, no excluded class, U finite and below need, plain path); a discard in the row's offered discards."""
    s5, s8 = [], []
    for r in acted(rep):
        s = r["step"]
        if r.get("reasons") or r.get("u") is None or not math.isfinite(float(r["u"])) or float(r["u"]) >= int(r["need"]) \
                or r.get("blind_key") == "bl_hook" or "j_mr_bones" in (r.get("board") or []) or r.get("path") == "hidden":
            s5.append(f"{lab}: LD action at step {s} without an established bound below need ({r.get('reasons')}, U "
                      f"{r.get('u')}, need {r.get('need')})")
        t = [int(x) for x in str(r.get("exec_targets", "")).split()]
        if int(r.get("exec_type", -1)) != DISCARD or t not in (r.get("offered_disc") or []):
            s8.append(f"{lab}: LD action at step {s} ({r.get('exec_type')}, {t}) is not an offered discard")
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


# ------------------------------------------------------------------------------------------------ per game
def game_check(key: tuple[int, int], ref: dict, rep: dict | None, fill: bool, kind: str, mode: str,
               check_identity: bool = True) -> dict:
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
    stops[8] += s8 + [m for m in r28.termination_failures(lab, rep) if "dead end" in m or "truncation" in m]
    rb, ra = (int(ref["row"]["blinds"]), int(ref["row"]["won"])), (int(rep["row"]["blinds"]), int(rep["row"]["won"]))
    if ra[0] < rb[0] or ra[1] < rb[1]:
        stops[1].append(f"{lab}: blinds/won {ra} below the world's {rb}")
    return {"stops": {k: v for k, v in stops.items() if v}, "coverage": cov, "counts": dict(counts), "cut": cut,
            "blinds": ra[0] - rb[0], "wins": ra[1] - rb[1]}


def repeat_failures(lab: str, a: dict, b: dict) -> list[str]:
    """Stop 7 (smoke to pilot): LD rows, chosen and executed actions, state hashes (trace) and outcomes repeat exactly,
    timing stripped."""
    bad = []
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
              lists: dict | None = None, smoke: dict | None = None, shadow: dict | None = None) -> dict:
    """Every pinned pair of the run's lists against the world; missing pairs are stop-8 failures."""
    if W is None:
        import round30_check as r30
        W, prov = r30.world()
    cls = R.classify(W)
    lists = lists if lists is not None else expected(mode)
    want = [kd for v in lists.values() for kd in v]
    per = {}
    for key in want:
        per[key] = game_check(key, W[key], games.get(key), prov[key] == "fill", cls[key]["kind"], mode)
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
           "readouts": readouts(per, games, W, cls, mode)}
    if mode == "shadow":
        out["roll_coverage"] = roll_coverage(games, W, cls)
        out["status"] = "PASS" if not out["stops"] and not cov and not out["roll_coverage"]["uncovered"] else "FAIL"
    else:
        out["status"] = "PASS" if not out["stops"] else "STOP"
    return out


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


def readouts(per: dict, games: dict, W: dict, cls: dict, mode: str) -> dict:
    """Section 4's readouts by cell and by copy, the Ante 8 Boss save rate and the deal-level blinds difference."""
    cell_of = {k: f"a{v['cell'][0]}_{v['cell'][1].lower()}" for k, v in cls.items() if v["kind"] == "trigger"}
    rows = collections.defaultdict(collections.Counter)
    for key, c in per.items():
        g = games.get(key)
        if g is None:
            continue
        for grp in (cell_of.get(key, cls[key]["kind"]), f"copy{key[0]}"):
            x = rows[grp]
            x["games"] += 1
            x["triggers"] += int(cls[key]["kind"] == "trigger")
            n_act = len(acted(g))
            x["ld_actions"] += n_act
            x["games_with_ld"] += int(n_act > 0)
            x["blinds_gained"] += c.get("blinds", 0)
            x["wins_gained"] += c.get("wins", 0)
            x["paired_losses"] += int(c.get("blinds", 0) < 0 or c.get("wins", 0) < 0)
            x["saves"] += int(save(key, g, cls))
            x["seconds"] += float(g.get("seconds", 0.0))
            for r in g.get("ld_log", []):
                x[f"level_{r.get('level') or 'none'}"] += int(r.get("row") == "ld")
                x[f"declined_{'+'.join(r.get('reasons') or []) or 'none'}"] += int(r.get("row") == "declined")
            x["failures"] += int(bool(c["stops"]))
    a8 = [k for k, v in cell_of.items() if v == "a8_boss"]
    saved = [k for k in a8 if k in games and save(k, games[k], cls)]
    acted8 = [k for k in a8 if k in games and acted(games[k])]
    deals = collections.defaultdict(list)
    for (k, d), c in per.items():
        if games.get((k, d)) is not None:
            deals[d].append(c.get("blinds", 0))
    diffs = [sum(deals[d]) / 3 if d in deals else 0.0 for d in range(980000, 981000)]
    mean = sum(diffs) / len(diffs)
    sd = math.sqrt(sum((x - mean) ** 2 for x in diffs) / (len(diffs) - 1))
    route = collections.Counter()
    for c in per.values():
        route.update({k: v for k, v in c["counts"].items() if k.startswith("route_")})
    ld_rows = [r for g in games.values() for r in g.get("ld_log", []) if r.get("row") == "ld"]
    return {"by_group": {g: dict(x) for g, x in sorted(rows.items())},
            "a8_boss_saves": {"saved": len(saved), "of": len(a8), "acted": len(acted8),
                              "saved_given_acted": sum(k in saved for k in acted8),
                              "exact_95": clopper_pearson(len(saved), len(a8)),
                              "deal_cluster_95": cluster_interval([(d, int(k in saved)) for k, d in a8])},
            "deal_blinds": {"mean": mean, "sd": sd, "deals": len(diffs)},
            "bound_routes": dict(route),
            "seconds_per_trigger": (sum(float(r.get("seconds", 0)) for r in ld_rows) / len(ld_rows)) if ld_rows else None,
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


def elapsed_factor(manifest: dict) -> float | None:
    """The measured f: the run's active wall seconds over its games' active worker-seconds per worker."""
    act = [r["active"] for r in manifest.get("records", []) if r.get("active") is not None]
    if not act or not manifest.get("workers"):
        return None
    return float(manifest["active_seconds"]) / (sum(act) / int(manifest["workers"]))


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
    games = read_games(Path(a.out) / "ckpt") if (Path(a.out) / "ckpt").is_dir() else read_games(Path(a.out))
    def ckpt(o):
        return read_games(Path(o) / "ckpt") if (Path(o) / "ckpt").is_dir() else read_games(Path(o))
    smoke = ckpt(a.smoke) if a.smoke else None
    shadow = ckpt(a.shadow) if a.shadow else None
    rep = check_run(games, "shadow" if a.mode == "shadow" else "pilot", smoke=smoke, shadow=shadow,
                    lists=expected(a.mode))
    mp = Path(a.out) / "manifest.json"
    if mp.exists():
        rep["readouts"]["elapsed_factor"] = elapsed_factor(json.loads(mp.read_text()))
    text = json.dumps(rep, indent=1, sort_keys=True, default=str)
    if a.json:
        Path(a.json).write_text(text + "\n")
    print(json.dumps({k: rep[k] for k in ("mode", "games", "recorded", "status")}))
    for n, msgs in rep["stops"].items():
        print(f"STOP {n} ({STOPS[int(n)]}): {len(msgs)}; first: {msgs[0]}")
    return 0 if rep["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
