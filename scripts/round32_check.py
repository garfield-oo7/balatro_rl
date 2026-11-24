"""Round 32 checker (round32_plan.md v4 section 5; build brief deliverable 4): (a) archive replay, (b) on/off, (c)
coverage. Every game is keyed (copy, deal).

**(a) Archive replay.** The reference is the world game in the checkpoint file `lists/sample.tsv` binds for the
copy-deal, read only after the file's bytes hash to the bound sha256 (phase0_data.md: every bound game equals its
`round30_check.world()` game on every stream). Both sides lose the Round 32 route records (`reset_hash`, the `round32`
block) and then go through Round 31's comparator (`round31_check.end_to_end_failures`: identity block, arm, `trace` and
the replay-only event steps removed; a played treatment game keeps its LHF summaries and `lhf_exec`; a control fill
needs them absent or zero and no F activity). Plus the identity pins, a complete trace, the AO stream, the terminal
record and a well-formed post-reset hash.

**(b) On/off.** Two lines of the same game, capture off then on: equal post-reset hash, equal trace (every resolved
action and post-step hash, RR78, R and AO helper steps included), and every other line field equal after removing only
`ONOFF_DROP` at the top level and the pinned timing keys (`shop25_check.TIMING_KEYS`) at any depth. The off line's
capture flag is False, the on line's True.

**(c) Coverage.** Per game and per field (`COVERAGE_FIELDS`); a failing field is blocked, never zero exposure:
`decisions` (a row with its public reference and hash at every decision point, reconciled with the events, rr_log and
ao_log), `offer_ids` (each shelf offer and resolved entity resolves to its area and slot in the row's state),
`shelves` (entry, after every reroll, proposed and post-scripted exit, each against the trace, and the shelf
transitions), `packs` (contents and dealt hand at every pack decision), `reconcile` (buys, redemptions, opens and picks
one to one with their events; fates distinct and known), `hidden` (the scorer loader refuses a hidden part),
`boundary` (every artifact record reassembles to the pre-action boundary hash), `firings` (each RR78 firing's key,
reroll count and next decisions against rr_log and the trace), `fixtures` (each anchor's fixture: lossless, initial
hash at the archived firing step, helper actions and hashes against the trace).

Usage:
  python scripts/round32_check.py archive OUT [--json FILE]          # (a) every game under OUT/ckpt
  python scripts/round32_check.py coverage OUT [--json FILE]         # (c) every game, capture parts under OUT/capture
  python scripts/round32_check.py onoff OFF_OUT ON_OUT [--json FILE] # (b) paired games
"""
from __future__ import annotations

import argparse
import collections
import functools
import gzip
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round29_check as r29  # noqa: E402
import round31_check as r31  # noqa: E402
import round32_capture as rc  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402

ARCHIVE = Path("~/personal_projects/balatro_rl/archive/round29/out").expanduser()
BASE = "LHF2RR78AOa4"
ROUTE_RECORDS = ("reset_hash", "round32")
ONOFF_DROP = ("seconds", "round32", "file")
TIMING_KEYS = r29.c25.TIMING_KEYS
COVERAGE_FIELDS = ("decisions", "offer_ids", "shelves", "packs", "reconcile", "hidden", "boundary", "firings",
                   "fixtures", "masks", "values")
PREFIX_SCHEMA = "round32-prefix-v1"
canonical = r29.canonical
SHOP_PHASES = ("shop", "pack_opening")
NAMES = {"BuyCard": rc.BUY, "BuyAndUse": rc.BUY_AND_USE, "RedeemVoucher": rc.REDEEM, "OpenBooster": rc.OPEN,
         "PickPackCard": rc.PICK, "Reroll": rc.REROLL, "NextRound": rc.NEXT_ROUND, "SkipPack": rc.SKIP_PACK}


# ------------------------------------------------------------------------------------------------ the list and world
def sample() -> dict[tuple[int, int], dict]:
    return {(int(r["copy"]), int(r["deal"])): r for r in rss.round32_list("sample")}


@functools.lru_cache(maxsize=16)
def _archive_file(path: str, want_sha: str) -> dict[int, dict]:
    raw = Path(path).read_bytes()
    got = hashlib.sha256(raw).hexdigest()
    if got != want_sha:
        raise SystemExit(f"{path}: sha256 {got} is not the bound {want_sha}")
    out = {}
    for line in gzip.decompress(raw).decode().splitlines():
        if line.strip():
            g = json.loads(line)
            out[int(g["row"]["seed"])] = g
    return out


def reference(key: tuple[int, int], archive: Path = ARCHIVE) -> tuple[dict, bool]:
    """(the world game, is a control fill) of one sample copy-deal, from its bound checkpoint file."""
    row = sample()[key]
    games = _archive_file(str(Path(archive) / row["archive_file"]), row["archive_sha256"])
    if key[1] not in games:
        raise SystemExit(f"{row['archive_file']}: deal {key[1]} not in the bound file")
    return games[key[1]], row["source"] == "control_fill"


def read_games(out: Path) -> dict[tuple[int, int], dict]:
    return r31.read_games(Path(out) / "ckpt") if (Path(out) / "ckpt").is_dir() else r31.read_games(Path(out))


def strip32(g: dict) -> dict:
    return {k: v for k, v in g.items() if k not in ROUTE_RECORDS}


# ------------------------------------------------------------------------------------------------ (a) archive replay
def identity_failures(lab: str, k: int, g: dict) -> list[str]:
    got = g.get("identity") or {}
    bad = []
    want = r29.want_identity(k, BASE)
    if canonical(r29.gameplay(got)) != canonical(want):
        bad.append(f"{lab}: identity differs from the {BASE} pins in {r29.sc.differing_keys(r29.gameplay(got), want)}")
    if got.get("model_sha256") != r29.PINS[k]:
        bad.append(f"{lab}: model sha256 is not copy {k}'s pin")
    if r29.c22.engine_platform(got.get("engine")) is None:
        bad.append(f"{lab}: engine {got.get('engine')} is not a frozen platform wheel")
    return bad


def reset_hash_failures(lab: str, g: dict) -> list[str]:
    h = g.get("reset_hash")
    ok = isinstance(h, str) and len(h) == 64 and all(c in "0123456789abcdef" for c in h)
    return [] if ok else [f"{lab}: no post-reset hash"]


def archive_failures(key: tuple[int, int], rep: dict, ref: dict | None = None, fill: bool | None = None,
                     check_identity: bool = True) -> list[str]:
    """Plan 5(a): one replay against its world record."""
    lab = f"copy {key[0]} deal {key[1]}"
    if ref is None:
        ref, fill = reference(key)
    bad = identity_failures(lab, key[0], rep) if check_identity else []
    bad += reset_hash_failures(lab, rep) + r31.trace_failures(lab, rep) + r31.ao_failures(lab, rep)
    bad += r31.end_to_end_failures(lab, strip32(ref), strip32(rep), bool(fill))
    bad += r31.termination_failures(lab, rep)
    return bad


# ------------------------------------------------------------------------------------------------ (b) on/off
def onoff_failures(lab: str, off: dict, on: dict) -> list[str]:
    """Plan 5(b): the capture-off and capture-on lines of one game."""
    bad = []
    if (off.get("round32") or {}).get("capture") is not False or (on.get("round32") or {}).get("capture") is not True:
        bad.append(f"{lab}: capture flags are not off then on")
    if not isinstance(off.get("reset_hash"), str) or off.get("reset_hash") != on.get("reset_hash"):
        bad.append(f"{lab}: post-reset hashes differ")
    if not isinstance(off.get("trace"), list) or canonical(off.get("trace")) != canonical(on.get("trace")):
        bad.append(f"{lab}: traces (resolved actions, post-step hashes) differ")
    a, b = ({k: v for k, v in g.items() if k not in ONOFF_DROP} for g in (off, on))
    if set(a) != set(b):
        bad.append(f"{lab}: line fields differ: {sorted(set(a) ^ set(b))}")
    for k in sorted(set(a) & set(b)):
        if canonical(r29.c25.strip_timing(a[k])) != canonical(r29.c25.strip_timing(b[k])):
            bad.append(f"{lab}: field {k} differs")
    return bad


# ------------------------------------------------------------------------------------------------ (c) coverage
def load_capture(g: dict, capture_dir: Path) -> dict | None:
    """The game's capture parts, each verified against the sha256 its line binds; None when the line binds none."""
    parts = (g.get("round32") or {}).get("parts") or {}
    if not parts:
        return None
    out = {}
    for part, meta in parts.items():
        f = Path(capture_dir) / meta["file"]
        raw = f.read_bytes()
        if hashlib.sha256(raw).hexdigest() != meta["sha256"]:
            raise SystemExit(f"{f}: not the bytes the line binds")
        out[part] = json.loads(gzip.decompress(raw))
        out[part + "_path"] = f
    return out


def _post(g: dict) -> dict[int, str]:
    return {int(s): h for s, a, h in g["trace"]}


def boundary_of(g: dict, step: int) -> str | None:
    return g.get("reset_hash") if step == 0 else _post(g).get(step - 1)


def coverage_failures(key: tuple[int, int], g: dict, cap: dict | None,
                      anchors: dict[int, dict] | None = None) -> dict[str, list[str]]:
    """Plan 5(c) per field. `anchors`: this game's rr78_replay20 rows by visit (default: from the pinned list)."""
    lab = f"copy {key[0]} deal {key[1]}"
    out = {f: [] for f in COVERAGE_FIELDS}
    if cap is None:
        for f in COVERAGE_FIELDS:
            out[f].append(f"{lab}: no capture parts")
        return out
    rec, pub, hid = cap["records"], cap["public"], cap["hidden"]
    rows = rec["decisions"]
    events = [e for e in g.get("events", []) if e.get("phase") in SHOP_PHASES]
    if anchors is None:
        anchors = rc.anchors_for(*key)
    _decisions(lab, g, rec, pub, events, out["decisions"])
    _offer_ids(lab, rows, pub, out["offer_ids"])
    _shelves(lab, g, rec, events, out["shelves"])
    _packs(lab, rows, pub, out["packs"])
    _reconcile(lab, rec, events, out["reconcile"])
    try:
        rc.load_public(cap["hidden_path"])
        out["hidden"].append(f"{lab}: the scorer loader read a hidden part")
    except PermissionError:
        pass
    _boundary(lab, g, rows, pub, hid, out["boundary"])
    _firings(lab, g, rec, out["firings"])
    _fixtures(lab, g, rec, cap.get("fixtures") or [], anchors, out["fixtures"])
    return {f: v for f, v in out.items()}


def _decisions(lab, g, rec, pub, events, bad) -> None:
    rows = rec["decisions"]
    by = collections.defaultdict(list)
    for r in rows:
        by[(r["step"], r["kind"])].append(r)
        if not isinstance(r.get("public_ref"), int) or r["public_ref"] >= len(pub["records"]):
            bad.append(f"{lab}: row {r['row']} has no public artifact reference")
            continue
        prec = pub["records"][r["public_ref"]]
        if prec["key"] != [r["copy"], r["deal"], r["step"], r["order"], r["kind"]] or \
                rc.public_sha(prec["parts"]) != r.get("public_sha256"):
            bad.append(f"{lab}: row {r['row']} public reference or hash does not match its artifact record")
        if r.get("resolved") is None:
            bad.append(f"{lab}: row {r['row']} has no resolved action")
    trace = {int(s): int(a) for s, a, h in g["trace"]}
    for r in rows:
        if r.get("resolved") and trace.get(r["step"]) != r["resolved"]["index"]:
            bad.append(f"{lab}: row {r['row']} resolved index {r['resolved']['index']} is not the trace's at step "
                       f"{r['step']}")
    for e in events:
        if not r29.is_int(e.get("step")):
            bad.append(f"{lab}: a shop or pack event without its step")
            continue
        s = e["step"]
        if e.get("rule") == "" and e.get("action") != "NextRound" and not by.get((s, "a")):
            bad.append(f"{lab}: network {e['action']} at step {s} has no kind a row")
        if e.get("rule") == "" and e.get("action") == "NextRound" and not by.get((s, "c")):
            bad.append(f"{lab}: NextRound at step {s} has no kind c row")
        if e.get("rule") == "RR" and e.get("action") == "Reroll" and not by.get((s + 1, "b")):
            bad.append(f"{lab}: RR78 reroll at step {s} has no kind b row")
    exits = sorted(e["step"] for e in events if e.get("rule") == "" and e.get("action") == "NextRound")
    props = [r for r in rows if r["kind"] == "a" and (r.get("proposal") or {}).get("type") == rc.NEXT_ROUND]
    if len(props) != len(exits):
        bad.append(f"{lab}: {len(props)} exit proposals for {len(exits)} network exits")
    ao_by_visit = {int(a["visit"]): int(a.get("swaps", 0)) for a in g.get("ao_log", [])}
    for p, x in zip(props, exits):
        helpers = [e for e in events if p["step"] <= e["step"] < x]
        if any(e.get("rule") == "" for e in helpers):
            bad.append(f"{lab}: a network action between the exit proposal at {p['step']} and NextRound at {x}")
        if len(helpers) + ao_by_visit.get(int(p["visit"] or -1), 0) != x - p["step"]:
            bad.append(f"{lab}: the steps between the exit proposal at {p['step']} and NextRound at {x} are not RR78 "
                       f"and AO helper steps")
    for r in rows:
        if r["kind"] == "b" and (r.get("rr_firing") is None or r.get("rr_next") is None):
            bad.append(f"{lab}: kind b row {r['row']} without its firing key or next decision")


def _state(pub: dict, i: int) -> dict:
    pr = pub["records"][i]
    return {k: pub["blobs"][h] for k, h in pr["parts"].items()}


def _offer_ids(lab, rows, pub, bad) -> None:
    for r in rows:
        st = _state(pub, r["public_ref"])
        for o in r["shelf"]:
            area = st.get(f"areas/{o['area']}") or []
            if o["slot"] >= len(area) or int(area[o["slot"]]["sort_id"]) != o["sort_id"]:
                bad.append(f"{lab}: row {r['row']} offer {o['sort_id']} does not resolve to {o['area']}[{o['slot']}]")
        res = r.get("resolved") or {}
        t, e = res.get("type"), res.get("entity")
        area = rc.ENTITY_AREA.get(t)
        if area is not None and e is not None:
            cards = st.get(f"areas/{area}") or []
            if e >= len(cards) or int(cards[e]["sort_id"]) != res.get("entity_sid"):
                bad.append(f"{lab}: row {r['row']} resolved entity {e} is not sort_id {res.get('entity_sid')}")


def _shelves(lab, g, rec, events, bad) -> None:
    sh = collections.defaultdict(set)
    for s in rec["shelves"]:
        sh[s["reason"]].add(s["step"])
    n_visits = int(g["row"].get("shop_visits", -1))
    if len(sh["entry"]) != n_visits:
        bad.append(f"{lab}: {len(sh['entry'])} entry shelves for {n_visits} shop visits")
    for e in events:
        s = e.get("step")
        if e.get("action") == "Reroll" and e.get("phase") == "shop":
            want = "after_network_reroll" if e.get("rule") == "" else "after_rr78_reroll"
            if s + 1 not in sh[want]:
                bad.append(f"{lab}: {e.get('rule') or 'network'} reroll at step {s} has no {want} shelf")
        if e.get("action") == "NextRound" and e.get("rule") == "" and s not in sh["post_scripted_exit"]:
            bad.append(f"{lab}: exit at step {s} has no post-scripted shelf")
    n_exit = sum(1 for e in events if e.get("action") == "NextRound" and e.get("rule") == "")
    if len(sh["proposed_exit"]) != n_exit:
        bad.append(f"{lab}: {len(sh['proposed_exit'])} proposed-exit shelves for {n_exit} exits")
    rows = rec["decisions"]
    for prev, nxt in zip(rows, rows[1:]):            # transitions across one executed action
        res = prev.get("resolved") or {}
        if nxt["step"] != prev["step"] + 1 or res.get("index") is None:
            continue
        a = {o["sort_id"]: o for o in prev["shelf"]}
        b = {o["sort_id"]: o for o in nxt["shelf"]}
        if res["type"] == rc.REROLL:
            ja = {s for s, o in a.items() if o["area"] == "shop_jokers"}
            jb = {s for s, o in b.items() if o["area"] == "shop_jokers"}
            if ja & jb or {s for s in a if s not in ja} != {s for s in b if s not in jb}:
                bad.append(f"{lab}: the shelf transition across the reroll at step {prev['step']} is not a reroll")
        elif res["type"] in (rc.BUY, rc.BUY_AND_USE, rc.OPEN, rc.REDEEM):
            if set(a) - set(b) != {res.get("entity_sid")} or set(b) - set(a):
                bad.append(f"{lab}: the shelf transition across the {res['type']} at step {prev['step']} is not that "
                           f"purchase alone")


def _packs(lab, rows, pub, bad) -> None:
    for r in rows:
        if r["phase"] != "pack_opening":
            continue
        st = _state(pub, r["public_ref"])
        pk = r.get("pack")
        if pk is None or st.get("pack") is None:
            bad.append(f"{lab}: pack decision row {r['row']} without its pack")
            continue
        if [c["sort_id"] for c in pk["contents"]] != [int(c["sort_id"]) for c in st.get("areas/pack_cards") or []]:
            bad.append(f"{lab}: row {r['row']} pack contents differ from its state")
        if [c["sort_id"] for c in pk["dealt_hand"]] != [int(c["sort_id"]) for c in st.get("areas/hand") or []]:
            bad.append(f"{lab}: row {r['row']} dealt hand differs from its state")


def _reconcile(lab, rec, events, bad) -> None:
    kinds = (rc.BUY, rc.BUY_AND_USE, rc.REDEEM, rc.OPEN, rc.PICK)
    ev = [(e["step"], NAMES[e["action"]], e.get("key", "")) for e in events if NAMES.get(e.get("action")) in kinds]
    ex = [(x["step"], x["type"], x["entity_key"]) for x in rec["executed"] if x["type"] in kinds]
    if sorted(ev) != sorted(ex):
        bad.append(f"{lab}: buys, redemptions, opens and picks do not reconcile one to one with their events")
    allowed = {"bought", "opened", "redeemed", "picked", "rerolled_away", "left_at_exit", "not_picked"}
    for o in rec["offers"]:
        if o["fate"] not in allowed:
            bad.append(f"{lab}: offer {o['sort_id']} fate {o['fate']}")
        if o["fate"] == "rerolled_away" and o["area"] != "shop_jokers":
            bad.append(f"{lab}: offer {o['sort_id']} in {o['area']} rerolled away")
    steps = {x["step"]: x["type"] for x in rec["executed"]}
    for o in rec["offers"]:
        for s, f in o["events"]:
            want = {"rerolled_away": rc.REROLL, "left_at_exit": rc.NEXT_ROUND}.get(f)
            if want is not None and steps.get(s) != want:
                bad.append(f"{lab}: offer {o['sort_id']} {f} at a step that is not a {want}")


def _boundary(lab, g, rows, pub, hid, bad) -> None:
    for r in rows:
        want = boundary_of(g, r["step"])
        p, h = rc.record_state(pub, hid, r["public_ref"])
        if want is None or rc.boundary_hash(p, h) != want:
            bad.append(f"{lab}: row {r['row']} does not reassemble to the boundary hash at step {r['step']}")


def _firings(lab, g, rec, bad) -> None:
    rr = g.get("rr_log", [])
    evals = [r for r in rr if r.get("kind") == "eval"]
    starts = [r for r in evals if int(r.get("k", -1)) == 0]
    fir = rec["rr_firings"]
    if len(fir) != len(starts):
        bad.append(f"{lab}: {len(fir)} firing records for {len(starts)} RR78 firings")
        return
    post = _post(g)
    trace = {int(s): int(a) for s, a, h in g["trace"]}
    for f, s0 in zip(fir, starts):
        if f["step"] != int(s0["step"]) or f["stop"] != s0.get("firing_stop") or \
                f["rerolls"] != int(s0.get("firing_rerolls", -1)) or f["evaluations"] != int(s0.get("firing_evaluations", -1)):
            bad.append(f"{lab}: firing {f['key']} differs from rr_log (step, stop, rerolls or evaluations)")
        if f["key"] != f"{f['copy']}:{f['deal']}:{f['visit']}:{f['step']}":
            bad.append(f"{lab}: firing {f['key']} key malformed")
        for k, e in enumerate(f["evals"]):
            want = "reroll" if k < f["rerolls"] else ("trade" if f["swap_k"] == k else f"stop:{f['stop']}")
            if e["k"] != k or e["rerolls_before"] != k or e["next"] != want or e.get("decision_row") is None:
                bad.append(f"{lab}: firing {f['key']} evaluation {k} reroll count or next decision")
        for h in f["helpers"]:
            if post.get(h["step"]) != h["hash_after"] or trace.get(h["step"]) != h["trace_index"]:
                bad.append(f"{lab}: firing {f['key']} helper step {h['step']} differs from the trace")


def _fixtures(lab, g, rec, fixtures, anchors, bad) -> None:
    from jackdaw.core.game import Game, _from_json
    got = {int(x["visit"]): x for x in fixtures}
    post = _post(g)
    trace = {int(s): int(a) for s, a, h in g["trace"]}
    for v, a in anchors.items():
        x = got.get(int(v))
        if x is None:
            bad.append(f"{lab}: no private replay fixture for anchor visit {v}")
            continue
        if int(x["step"]) != int(a["step"]):
            bad.append(f"{lab}: fixture at visit {v} is at step {x['step']}, the archived firing at {a['step']}")
        want = boundary_of(g, int(a["step"]))
        if x["pre_hash"] != want or Game.from_dict(_from_json(x["snapshot"])).state_hash() != want:
            bad.append(f"{lab}: fixture at visit {v}: initial hash is not the boundary hash at step {a['step']}")
        if x.get("stop") != a.get("firing_stop") or int(x.get("rerolls", -1)) != int(a.get("rerolls", -2)):
            bad.append(f"{lab}: fixture at visit {v}: stop or reroll count differs from the anchor")
        for h in x["helper_trace"]:
            if post.get(h["step"]) != h["hash_after"] or trace.get(h["step"]) != h["trace_index"]:
                bad.append(f"{lab}: fixture at visit {v}: helper step {h['step']} differs from the trace")
    for v in got:
        if v not in anchors:
            bad.append(f"{lab}: a fixture at visit {v}, which is not an anchor")


# ------------------------------------------------------------------------------------------------ per game, runs
def game_failures(key: tuple[int, int], g: dict, capture_dir: Path | None, check_identity: bool = True) -> dict:
    """The dispatcher's per-game gate: (a) and, with the capture on, (c). {"archive": [...], "coverage": {field: [...]}}"""
    out = {"archive": archive_failures(key, g, check_identity=check_identity)}
    if (g.get("round32") or {}).get("capture"):
        cap = load_capture(g, capture_dir)
        out["coverage"] = coverage_failures(key, g, cap)
    return out


def passed(res: dict) -> bool:
    return not res["archive"] and not any((res.get("coverage") or {}).values())


# ------------------------------------------------------------------------------------------------ accepted games
# A dispatcher OUT (scripts/round32_dispatch.py): `ledger.jsonl` (one row per finished, failed, terminated, late or
# capped game), `invalid.json` (written when an archive, reference or identity mismatch invalidates the pass), and
# `manifest.json` (written at every exit). Unchecked outputs stay under `<cell>/staged/`; a game reaches `<cell>/ckpt/`,
# `<cell>/capture/` and `<cell>/coverage/` only after its archive gate passed, and its ledger row (status "pass") is
# the immutable acceptance record: the line's sha256, each capture part's file and sha256, and the coverage receipt's
# file and sha256. Every reader goes through `accepted_games`.
RUN_READABLE = ("complete", "capped", "incomplete")
CAPPED = ("deadline", "disk_cap")


def ledger_rows(out: Path) -> list[dict]:
    led = Path(out) / "ledger.jsonl"
    return [json.loads(x) for x in led.read_text().splitlines() if x.strip()] if led.exists() else []


def run_status(out: Path) -> dict:
    """The run's status: "invalid" (an archive, reference or identity mismatch: `invalid.json` or a failed ledger row),
    "capped" (closed by the deadline or the disk cap), "complete", or "incomplete" (still running, or closed early
    without a failure). Only an invalid run is unreadable; a capped run keeps its accepted games (plan 3.1)."""
    out = Path(out)
    rows = ledger_rows(out)
    led = out / "ledger.jsonl"
    base = {"ledger_sha256": hashlib.sha256(led.read_bytes()).hexdigest() if led.exists() else None}
    if (out / "invalid.json").exists() or any(r.get("status") == "fail" for r in rows):
        why = json.loads((out / "invalid.json").read_text()) if (out / "invalid.json").exists() else \
            next(r for r in rows if r.get("status") == "fail")
        return {**base, "status": "invalid", "why": why}
    man = json.loads((out / "manifest.json").read_text()) if (out / "manifest.json").exists() else {}
    closed = man.get("closed")
    if closed in CAPPED or any(r.get("status") in ("terminated", "late", "disk_cap") for r in rows):
        return {**base, "status": "capped", "closed": closed}
    if man.get("complete"):
        return {**base, "status": "complete", "closed": closed}
    return {**base, "status": "incomplete", "closed": closed}


def _verify_file(f: Path, sha: str | None, what: str) -> bytes:
    if not f.exists():
        raise ValueError(f"{f}: {what} missing")
    raw = f.read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError(f"{f}: {what} is not the bytes its acceptance record binds")
    return raw


def accepted_games(out: Path, cell: str = "block") -> dict[tuple[int, int], dict]:
    """The games a dispatcher OUT accepted in one cell ("block", "census" and "rest" are production; "off" and "on"
    identity), each re-verified against its acceptance record: {(copy, deal): {"line", "ledger", "capture_dir",
    "coverage"}}. Refuses (ValueError) an invalid run, a game accepted twice, and any accepted file that is missing or
    not the bytes its record binds (the line, each capture part, the coverage receipt and the line hash it names)."""
    out = Path(out)
    st = run_status(out)
    if st["status"] == "invalid":
        raise ValueError(f"{out}: the pass is invalid ({json.dumps(st['why'])[:300]}); nothing is read")
    cells = ("block", "census", "rest") if cell in ("block", "census", "rest") else (cell,)
    sub = "" if cell in ("block", "census", "rest") else cell
    games: dict[tuple[int, int], dict] = {}
    for r in ledger_rows(out):
        if r.get("status") != "pass" or r.get("cell", "block") not in cells:
            continue
        key = (int(r["copy"]), int(r["deal"]))
        if key in games:
            raise ValueError(f"{out}: game {key} accepted twice")
        base = out / sub
        raw = _verify_file(base / "ckpt" / Path(r["file"]).name, r.get("sha256"), "accepted line")
        line = json.loads(raw)
        if (int(line["row"]["seed"]), bool((line.get("round32") or {}).get("capture"))) != \
                (key[1], bool(r.get("capture", cell != "off"))):
            raise ValueError(f"{out}: game {key}: the accepted line is not this game or capture flag")
        parts = (line.get("round32") or {}).get("parts") or {}
        if parts != (r.get("parts") or {}):
            raise ValueError(f"{out}: game {key}: the line's capture parts are not the acceptance record's")
        for part, meta in parts.items():
            _verify_file(base / "capture" / meta["file"], meta["sha256"], f"capture part {part}")
        cov = None
        if parts:
            c = r.get("coverage") or {}
            cov = json.loads(_verify_file(base / "coverage" / Path(str(c.get("file"))).name, c.get("sha256"),
                                          "coverage receipt"))
            if cov.get("record_sha256") != r["sha256"] or set(cov.get("fields") or {}) != set(COVERAGE_FIELDS):
                raise ValueError(f"{out}: game {key}: the coverage receipt is stale (another line or field set)")
        games[key] = {"line": line, "ledger": r, "capture_dir": base / "capture", "coverage": cov}
    return games


# ------------------------------------------------------------------------------------------------ the prefix file
def _pair(s: str) -> tuple[int, int]:
    a, b = s.split(":")
    return int(a), int(b)


def read_prefix(path) -> dict:
    """The checked census and accepted prefix (plan 3.1) that `round32_dispatch.py prefix OUT` writes to
    `OUT/prefix.json` (schema `round32-prefix-v1`), validated, with every game key as a (copy, deal) tuple. Returns
    {"out", "run", "fields": {field: {"census_complete", "census_missing", "k", "prefix_deals", "combined_gate",
    "weights", "blocked"}}} for every field of COVERAGE_FIELDS:
    - `census_complete`: all 341 Ante 8 Boss arrivals are accepted and pass this field's coverage;
    - `census_missing`: the arrivals that are not (list of keys);
    - `k`: the accepted complete-deal prefix of the 500 deals in hash order (None with an incomplete census);
      `prefix_deals` its deals in order;
    - `combined_gate`: census complete and k > 0 (a zero-length prefix supports the census readout only);
    - `weights`: {key: weight} (arrivals 1.0, each prefix non-arrival 1000 / k), None with an incomplete census;
    - `blocked`: {key: design weight (1 arrival, 2 other)} of the accepted games whose coverage failed this field; their
      exposure is unknown, never zero, and keeps that weight in the coverage bounds.
    Refuses (ValueError) a file of another schema or a malformed one, and a run whose status is not valid or capped."""
    import math
    doc = json.loads(Path(path).read_text())
    if doc.get("schema") != PREFIX_SCHEMA:
        raise ValueError(f"{path}: schema {doc.get('schema')!r} is not {PREFIX_SCHEMA}")
    run = doc.get("run") or {}
    if run.get("status") not in RUN_READABLE:
        raise ValueError(f"{path}: run status {run.get('status')!r} (an invalid pass gives no prefix)")
    fields = doc.get("fields") or {}
    if set(fields) != set(COVERAGE_FIELDS):
        raise ValueError(f"{path}: fields {sorted(fields)} are not {list(COVERAGE_FIELDS)}")
    out = {}
    for f, x in fields.items():
        w = x.get("weights")
        complete, k = bool(x.get("census_complete")), x.get("k")
        if complete != (w is not None) or complete != (k is not None):
            raise ValueError(f"{path}: field {f}: census, k and weights disagree")
        if bool(x.get("combined_gate")) != (complete and k > 0):
            raise ValueError(f"{path}: field {f}: combined_gate is not 'census complete and k > 0'")
        weights = None if w is None else {_pair(s): float(v) for s, v in w.items()}
        if weights is not None and not all(math.isfinite(v) and v > 0 for v in weights.values()):
            raise ValueError(f"{path}: field {f}: a weight is not finite and positive")
        blocked = {_pair(s): float(v) for s, v in (x.get("blocked") or {}).items()}
        if not all(v in (1.0, 2.0) for v in blocked.values()):
            raise ValueError(f"{path}: field {f}: a blocked design weight is not 1 or 2")
        out[f] = {"census_complete": complete, "census_missing": [tuple(m) for m in x.get("census_missing") or []],
                  "k": k, "prefix_deals": [int(d) for d in x.get("prefix_deals") or []],
                  "combined_gate": bool(x.get("combined_gate")), "weights": weights, "blocked": blocked}
    return {"out": doc.get("out"), "run": run, "fields": out}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("mode", choices=("archive", "coverage", "onoff"))
    ap.add_argument("out")
    ap.add_argument("on_out", nargs="?")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    res: dict = {}
    if a.mode == "onoff":
        off, on = read_games(Path(a.out)), read_games(Path(a.on_out))
        if set(off) != set(on):
            raise SystemExit(f"off and on hold different games: {sorted(set(off) ^ set(on))[:5]}")
        res = {f"{k[0]}:{k[1]}": onoff_failures(f"copy {k[0]} deal {k[1]}", off[k], on[k]) for k in sorted(off)}
    else:
        games = read_games(Path(a.out))
        for k in sorted(games):
            g = games[k]
            if a.mode == "archive":
                res[f"{k[0]}:{k[1]}"] = archive_failures(k, g)
            else:
                res[f"{k[0]}:{k[1]}"] = coverage_failures(k, g, load_capture(g, Path(a.out) / "capture"))
    bad = {k: v for k, v in res.items() if (any(v.values()) if isinstance(v, dict) else v)}
    print(json.dumps({"mode": a.mode, "games": len(res), "failing": len(bad), "failures": bad}, indent=1)[:20000])
    if a.json:
        Path(a.json).write_text(json.dumps({"mode": a.mode, "games": len(res), "results": res}, indent=1))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
