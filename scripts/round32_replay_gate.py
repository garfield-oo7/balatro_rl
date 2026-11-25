"""Round 32 Phase 2 replay gate: Check 1 and Check 2 over `lists/rr78_replay20.tsv` (plan 6.2 as amended by A3 v3
item 3 and A5 v3 option (ii); build stage 1 brief deliverable 5).

    python scripts/round32_replay_gate.py --verdict OUT.json --capture CAPTURE_DIR --campaign-log LOG.tsv \
        [--replay-list notes/decisions/rust_port/round32/lists/rr78_replay20.tsv]

`run` refuses, writing nothing, unless the last campaign-log row of phase "freeze" carrying `gate_head=<40 hex>` and
`map_sha256=<64 hex>` names the repository HEAD and the sha256 of `round32/phase2_map.md`, and unless neither the
verdict nor its start marker `<verdict>.started` exists. It then writes the marker, computes everything in memory,
prints no per-evaluation result, and writes the verdict once through a temporary file renamed onto it. The first
verdict file, complete or incomplete, binds.

- **Check 1** (per firing): the fixture's full snapshot, `round32_rr_bare.fire(exact_history=True)` with the original
  deal and visit; the initial hash, the ordered helper actions (type and entity sort id), every post-step hash and the
  stop compare with the fixture.
- **Check 2** (per evaluation k, 49 in all): the decision row's public part rebuilt by the frozen map with draw
  `round32-p2-A:0` (after the scorability checker passes it), then `check2_fire` with the original deal and visit at
  the recorded reroll count k. Outcome, the full eligible set, the chosen pair, both trade legs and the next decision
  compare with the archive through the canonical rebinding (`compare_evaluation`).
- **A5's Check 2 mode** lives only here (`check2_fire`): an R trial whose post-trade board holds Fortune Teller or Satellite
  runs at the reconstructed usage and is compared on merit, and a chosen or recorded trade buying either executes. A
  decision state holding either joker stays "private history". The scoring modules never import this module.
- **A5's fresh validation set** (`fresh_set`), evaluated like Check 2, must also match.

Statuses: a comparison is "equal", "mismatch" (a failure), or "unavailable", "unscorable" or "ambiguous" (incomplete).
An unexpected exception inside one comparison is recorded as "unavailable" with its type: incomplete, never a pass.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import round32_capture as rc
import round32_p2_check as checker
import round32_p2_map as pm
import round32_rr_bare as rb
import replacement_rule as rr
from jackdaw.engine.actions import BuyCard, SellCard

ROOT = Path(__file__).resolve().parents[1]
MAP_MD = ROOT / "notes" / "decisions" / "rust_port" / "round32" / "phase2_map.md"
REPLAY_LIST = ROOT / "notes" / "decisions" / "rust_port" / "round32" / "lists" / "rr78_replay20.tsv"
CHECK2_DRAW = "round32-p2-A:0"
EXPECTED_EVALS, EXPECTED_FIRINGS, FRESH_MAX = 49, 20, 20
DISCLOSED = ((1, 980052), (1, 980254), (1, 980607))               # A5 Freeze reading 2
AGENT = "shop13c_s{copy}+ov2"
HELPER_TYPES = {rc.REROLL: "Reroll", rc.SELL_JOKER: "SellCard", rc.BUY: "BuyCard"}
NEXT_ROUND = {"type": "NextRound", "entity_sid": None, "target_sids": []}
INCOMPLETE = ("unavailable", "unscorable", "ambiguous")
FRESH_DEFINITION = ("every R evaluation k of an accepted Phase 1 RR78 firing (every records file under the capture's "
                    "records folder) whose decision row has ante 4-8 and a board holding neither Fortune Teller nor "
                    "Satellite, and whose r_pairs rows at (firing, k) include a buy of either, outside the six games "
                    "of rr78_replay20.tsv and the disclosed copy-deals (copy 1 of 980052, 980254, 980607); members: "
                    "the first 20 by ascending SHA-256 hex of round32-a5-fresh-v1:<firing key>:<k>")
A5_NOTE = ("A5 v3 (option (ii)) was adopted after its trigger was seen: firing 1:980607:16:111 is the case known before "
           "the gate ran, and the coordinator had seen that firing's Fortune Teller pair statistics. The Check 2 "
           "exception tests the reconstructed-usage approximation; it does not license it in scoring.")


class GateRefused(RuntimeError):
    """The gate does not run (no frozen row, another head or map, or an earlier start)."""


# ------------------------------------------------------------------------------------------------ Check 2 mode
def check2_fire(game, deal: int, visit: int, rerolls: int = 0, recorded: dict | None = None) -> rb.Firing:
    """A5's Check 2 mode on a game rebuilt with the Check 2 draw: the first R evaluation (after `recorded`, if given)
    and the trade it commits; Fortune Teller and Satellite trials and trades on merit, a board holding either refused.
    Raises ValueError on any other run seed (another draw, a full fixture snapshot) and on inputs outside the RR78
    domain. Composed here from the adapter's guard-free blocks, so the scoring modules hold no relaxed mode."""
    seed = rb.run_seed(game)
    if seed != CHECK2_DRAW and not seed.startswith(CHECK2_DRAW + ":"):
        raise ValueError(f"check2_fire: run seed {seed!r} is not the Check 2 draw {CHECK2_DRAW}")
    rb.check_inputs(rerolls, recorded)
    out, k = rb.Firing(), rerolls
    if rb.holds_private(game):
        out.refusal = rb.PRIVATE_HISTORY
        return out
    if recorded is not None:
        why, plan = rb.recorded_plan(game, k, recorded)
        if why:
            out.refusal = why
            return out
        k = rb.apply_recorded(game, out, k, recorded, plan)
        if out.stop:
            return out
        if rb.holds_private(game):
            out.refusal = rb.PRIVATE_HISTORY
            return out
    trials: list[set] = []

    def pre(d0, i, c_sid, a):
        post = rr.preflight(d0, i, c_sid, a)
        trials.append({rr.key_of(c) for c in post["areas"]["jokers"]})
        return post

    ev, rec, stop = rb.evaluation(game, k, lambda d, **kw: rr.evaluate(d, deal=deal, visit=visit, cfg=rr.CONFIG,
                                                                        pre=pre, **kw))
    if any(t & set(rb.PRIVATE) for t in trials):
        out.private_trials.append(0)
    out.evals.append(ev)
    if ev["next"] == "trade":
        p = rec.choice
        rb.trade(game, out, p["i"], p["buy_sid"], p["a"], p["post"])
        out.stop = "swap"
    else:
        out.stop = stop
    return out


# ------------------------------------------------------------------------------------------------ comparators
def _pairs_complete(ev: dict, rows: list) -> bool:
    """The archived eligible set is complete when its r_pairs rows number pairs_legal minus the inel_* counts."""
    row = ev["eval"]
    need = int(row.get("pairs_legal") or 0) - sum(int(v or 0) for c, v in row.items() if c.startswith("inel_"))
    return len(rows) == need


def compare_evaluation(firing: dict, k: int, r_pairs: list, got: dict, ids: dict) -> dict:
    """One archived evaluation against the adapter's (C8): outcome, the full eligible set, the chosen pair, both trade
    legs and the next decision, captured ids through `ids`. "unavailable" when the archive lacks the evaluation or its
    full eligible set; never compares a partial set."""
    evs = [e for e in firing.get("evals") or [] if int(e["k"]) == int(k)]
    if len(evs) != 1:
        return {"status": "unavailable", "fields": ["evaluation"]}
    ev = evs[0]
    rows = [p for p in r_pairs if p["firing"] == firing["key"] and int(p["k"]) == int(k)]
    if not _pairs_complete(ev, rows):
        return {"status": "unavailable", "fields": ["eligible"]}
    bind = lambda pair: None if pair is None else [ids.get(int(pair[0]), -1), ids.get(int(pair[1]), -1)]  # noqa: E731
    want_chosen = [ev["eval"]["sell_sid"], ev["eval"]["buy_sid"]] if ev["outcome"] == "swap" else None
    legs = {int(h["type"]): h["entity_sid"] for h in firing.get("helpers") or [] if int(h["type"]) != rc.REROLL}
    want_legs = [legs.get(rc.SELL_JOKER), legs.get(rc.BUY)] if ev["next"] == "trade" else None
    want = {"outcome": ev["outcome"], "eligible": sorted(bind([p["sell_sid"], p["buy_sid"]]) for p in rows),
            "chosen": bind(want_chosen), "legs": bind(want_legs), "next": ev["next"]}
    have = {"outcome": got.get("outcome"), "eligible": sorted([int(a), int(b)] for a, b in got.get("eligible") or []),
            "chosen": None if got.get("chosen") is None else [int(x) for x in got["chosen"]],
            "legs": None if got.get("legs") is None else [int(x) for x in got["legs"]], "next": got.get("next")}
    fields = [f for f in want if want[f] != have[f]]
    return {"status": "mismatch" if fields else "equal", "fields": fields}


def compare_check1(fixture: dict, initial_hash: str, firing) -> dict:
    """Check 1 (A3 item 3): the initial hash, every resolved helper action (type, entity sort id) in order, each
    post-step hash and the stop."""
    trace = fixture["helper_trace"]
    want = [(HELPER_TYPES.get(int(h["type"])), h["entity_sid"]) for h in trace]
    have = [(type(a["action"]).__name__, a["entity_sid"]) for a in firing.actions]
    fields = [name for name, bad in (("initial_hash", initial_hash != fixture["pre_hash"]),
                                     ("refusal", firing.refusal is not None),
                                     ("actions", have != want),
                                     ("hashes", list(firing.hashes) != [h["hash_after"] for h in trace]),
                                     ("stop", firing.stop != fixture["stop"])) if bad]
    return {"status": "mismatch" if fields else "equal", "fields": fields}


# ------------------------------------------------------------------------------------------------ the verdict
def _tally(expected: list, results: list, check: str, keyf, failures: list, incomplete: list) -> None:
    for exp in expected:
        hits = [r for r in results if keyf(r) == exp]
        tag = {"check": check, "item": list(exp) if isinstance(exp, tuple) else exp}
        if len(hits) != 1:
            incomplete.append({**tag, "status": "missing" if not hits else "duplicate"})
        elif hits[0]["status"] == "mismatch":
            failures.append({**tag, "status": "mismatch", "fields": hits[0].get("fields", [])})
        elif hits[0]["status"] != "equal":
            incomplete.append({**tag, "status": hits[0]["status"], "why": hits[0].get("why", "")})
    for r in results:
        if keyf(r) not in expected:
            incomplete.append({"check": check, "item": keyf(r), "status": "unexpected"})


def gate_verdict(expected_evals, check2, expected_firings, check1, fresh, fresh_results) -> dict:
    """Pass only with all 49 evaluations and 20 Check 1 firings present once and equal, and a non-empty fresh set
    whose every member is equal (C8). Failures (mismatches) and incomplete comparisons are listed separately."""
    failures: list = []
    incomplete: list = []
    exp_e = [(str(f), int(k)) for f, k in expected_evals]
    exp_f = [str(f) for f in expected_firings]
    members = [(str(f), int(k)) for f, k in fresh["members"]]
    if len(set(exp_e)) != EXPECTED_EVALS or len(exp_e) != EXPECTED_EVALS:
        incomplete.append({"check": "check2", "status": f"{len(exp_e)} expected evaluations, not {EXPECTED_EVALS}"})
    if len(set(exp_f)) != EXPECTED_FIRINGS or len(exp_f) != EXPECTED_FIRINGS:
        incomplete.append({"check": "check1", "status": f"{len(exp_f)} expected firings, not {EXPECTED_FIRINGS}"})
    if not members:
        incomplete.append({"check": "fresh", "status": "empty fresh set (A5 Freeze reading 1)"})
    ek = lambda r: (str(r["firing"]), int(r["k"]))                                     # noqa: E731
    _tally(exp_e, check2, "check2", ek, failures, incomplete)
    _tally(exp_f, check1, "check1", lambda r: str(r["firing"]), failures, incomplete)
    _tally(members, fresh_results, "fresh", ek, failures, incomplete)
    exceptions = [[r["firing"], int(r["k"])] for r in list(check2) + list(fresh_results) if r.get("exception")]
    return {"pass": not failures and not incomplete, "failures": failures, "incomplete": incomplete,
            "exception_evaluations": exceptions,
            "fresh_set": {"definition": fresh["definition"], "population_size": int(fresh["population_size"]),
                          "members": [list(m) for m in fresh["members"]]},
            "a5_note": A5_NOTE}


# ------------------------------------------------------------------------------------------------ A5's fresh set
def fresh_hash(key: str, k: int) -> str:
    return hashlib.sha256(f"round32-a5-fresh-v1:{key}:{int(k)}".encode()).hexdigest()


def fresh_set(records: list, replay_list: list, disclosed) -> dict:
    """A5 option (ii) with Freeze readings 1 and 2 (`FRESH_DEFINITION`). Prints nothing."""
    out_games = {(int(r["copy"]), int(r["deal"])) for r in replay_list} | {(int(c), int(d)) for c, d in disclosed}
    population = []
    for doc in records:
        if (int(doc["copy"]), int(doc["deal"])) in out_games:
            continue
        rows = {int(r["row"]): r for r in doc["decisions"]}
        buys: dict = {}
        for p in doc["r_pairs"]:
            buys.setdefault((p["firing"], int(p["k"])), set()).add(str(p["buy_key"]))
        for f in doc["rr_firings"]:
            for ev in f["evals"]:
                row = rows.get(int(ev["decision_row"])) if ev.get("decision_row") is not None else None
                if row is None or not 4 <= int(row["ante"]) <= 8:
                    continue
                if {str(b["key"]) for b in row["board"]} & set(rb.PRIVATE):
                    continue
                if buys.get((f["key"], int(ev["k"])), set()) & set(rb.PRIVATE):
                    population.append((str(f["key"]), int(ev["k"])))
    population = sorted(set(population), key=lambda x: fresh_hash(*x))
    return {"members": [list(x) for x in population[:FRESH_MAX]], "population_size": len(population),
            "definition": FRESH_DEFINITION}


# ------------------------------------------------------------------------------------------------ the run
def _freeze_row(campaign_log: Path) -> tuple[str, str]:
    rows = list(csv.DictReader(Path(campaign_log).open(), delimiter="\t"))
    for r in reversed(rows):
        dec = r.get("decision") or ""
        h, m = re.search(r"gate_head=([0-9a-f]{40})\b", dec), re.search(r"map_sha256=([0-9a-f]{64})\b", dec)
        if r.get("phase") == "freeze" and h and m:
            return h.group(1), m.group(1)
    raise GateRefused(f"{campaign_log}: no freeze row with gate_head=<40 hex> and map_sha256=<64 hex>")


def _refuse_unless_frozen(verdict: Path, campaign_log: Path) -> Path:
    gate_head, map_sha = _freeze_row(campaign_log)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                          check=True).stdout.strip()
    if head != gate_head:
        raise GateRefused(f"repository head {head} is not the frozen gate_head {gate_head}")
    if hashlib.sha256(MAP_MD.read_bytes()).hexdigest() != map_sha:
        raise GateRefused(f"the sha256 of {MAP_MD.name} is not the frozen map_sha256 {map_sha}")
    marker = verdict.with_name(verdict.name + ".started")
    for p in (verdict, marker):
        if p.exists():
            raise GateRefused(f"{p.name} exists: the first gate verdict binds and the gate runs once")
    return marker


def _part(capture: Path, part: str, copy_: int, deal: int):
    p = Path(capture) / part / f"{AGENT.format(copy=copy_)}_{deal}.json.gz"
    if not p.exists():
        return None
    doc = rc.load_public(p) if part == "public" else rc.load_part(p)
    return doc.get("fixtures", doc) if part == "fixtures" and isinstance(doc, dict) else doc


def _guarded(fn, *args) -> dict:
    try:
        return fn(*args)
    except Exception as e:  # noqa: BLE001 (an unexpected failure is an incomplete comparison, never a pass)
        return {"status": "unavailable", "why": f"{type(e).__name__}: {str(e)[:200]}"}


def _check1(fixtures, key: str, deal: int, visit: int) -> dict:
    from jackdaw.core.game import Game, _from_json
    hits = [f for f in fixtures or [] if f.get("firing") == key]
    if len(hits) != 1:
        return {"status": "unavailable", "why": f"{len(hits)} fixtures"}
    fx = hits[0]
    g = Game.from_dict(_from_json(fx["snapshot"]))
    initial = g.state_hash()
    return compare_check1(fx, initial, rb.fire(g, deal, visit, exact_history=True))


def _check2(game_docs: dict, key: str, k: int, deal: int) -> dict:
    """One Check 2 evaluation (A3 item 3, A5) from its decision row's public and hidden parts."""
    records, public, hidden = game_docs["records"], game_docs["public"], game_docs["hidden"]
    if records is None or public is None or hidden is None:
        return {"status": "unavailable", "why": "capture part absent"}
    firings = [f for f in records["rr_firings"] if f["key"] == key]
    if len(firings) != 1:
        return {"status": "unavailable" if not firings else "ambiguous", "why": f"{len(firings)} firing records"}
    firing = firings[0]
    evs = [e for e in firing["evals"] if int(e["k"]) == k]
    rows = [r for r in records["decisions"] if evs and int(r["row"]) == evs[0].get("decision_row")]
    if len(evs) != 1 or len(rows) != 1:
        return {"status": "unavailable" if not evs or not rows else "ambiguous", "why": "evaluation or decision row"}
    row = rows[0]
    pub, hid = rc.record_state(public, hidden, int(row["public_ref"]))
    desc = {"token": "check2", "shape": "shop" if row["phase"] == "shop" else "pack_shop", "kind": row["kind"],
            "visit": int(firing["visit"]), "rule": None, "candidate": None, "first_action": dict(NEXT_ROUND),
            "rr78": None}
    chk = checker.scorable(pub, hid, desc)
    if not chk["ok"]:
        return {"status": "unscorable", "why": chk["reason"]}
    built = pm.rebuild(pub, desc, CHECK2_DRAW)
    f = check2_fire(built.game, deal, int(firing["visit"]), rerolls=k)
    if f.refusal is not None or not f.evals:
        return {"status": "unscorable", "why": f.refusal or "no evaluation"}
    ev = f.evals[0]
    legs = [a["entity_sid"] for a in f.actions if isinstance(a["action"], (SellCard, BuyCard))]
    got = {**ev, "legs": legs if ev["next"] == "trade" else None}
    res = compare_evaluation(firing, k, records["r_pairs"], got, built.ids)
    exception = 0 in f.private_trials
    diag = [s for s in ev["stats"] if s["buy_key"] in rb.PRIVATE] if exception else []
    return {**res, "exception": exception, "diagnostics": diag}


def _slim(doc: dict) -> dict:
    """What `fresh_set` reads of one records document (keeps the gate's memory small)."""
    return {"copy": doc["copy"], "deal": doc["deal"],
            "decisions": [{"row": r["row"], "ante": r["ante"], "board": [{"key": b["key"]} for b in r["board"]]}
                          for r in doc["decisions"]],
            "rr_firings": [{"key": f["key"], "evals": [{"k": e["k"], "decision_row": e.get("decision_row")}
                                                      for e in f["evals"]]} for f in doc["rr_firings"]],
            "r_pairs": [{"firing": p["firing"], "k": p["k"], "buy_key": p["buy_key"]} for p in doc["r_pairs"]]}


PARTS = ("records", "public", "hidden", "fixtures")


def _load(capture: Path, copy_: int, deal: int, errors: list) -> dict:
    """One game's four parts; a part that is absent or fails its loader is None (its comparisons are unavailable)."""
    out = {}
    for part in PARTS:
        try:
            out[part] = _part(capture, part, copy_, deal)
        except Exception as e:  # noqa: BLE001 (recorded; the comparisons that need it are incomplete)
            out[part] = None
            errors.append(f"{part} of copy {copy_} deal {deal}: {type(e).__name__}: {str(e)[:160]}")
    return out


def compute(capture: Path, replay_rows: list) -> dict:
    """Both checks and the fresh set, in memory; the verdict document. Everything is loaded and the fresh set is
    selected before the first comparison, so a load failure cannot strand a run after the checker has seen a Phase 1
    state. A replay game's part that fails to load makes its comparisons unavailable; a records file that fails to load
    leaves the fresh population unknown, so the verdict is incomplete."""
    capture, errors, rec_errors = Path(capture), [], []
    games = {(int(r["copy"]), int(r["deal"])): None for r in replay_rows}
    for c, d in games:
        games[(c, d)] = _load(capture, c, d, errors)
    records, folder = [], capture / "records"
    for p in sorted(folder.glob("*.json.gz")) if folder.is_dir() else []:
        try:
            records.append(_slim(rc.load_part(p)))
        except Exception as e:  # noqa: BLE001
            rec_errors.append(f"{p.name}: {type(e).__name__}: {str(e)[:160]}")
    fresh = fresh_set(records, replay_rows, DISCLOSED)
    for key, _ in fresh["members"]:
        c, d = (int(x) for x in key.split(":")[:2])
        if (c, d) not in games:
            games[(c, d)] = _load(capture, c, d, errors)

    expected_firings, expected_evals, check1, check2 = [], [], [], []
    for r in replay_rows:
        copy_, deal, visit, step = int(r["copy"]), int(r["deal"]), int(r["visit"]), int(r["step"])
        key = f"{copy_}:{deal}:{visit}:{step}"
        expected_firings.append(key)
        g = games[(copy_, deal)]
        check1.append({"firing": key, **_guarded(_check1, g["fixtures"], key, deal, visit)})
        for k in range(int(r["rerolls"]) + 1):
            expected_evals.append((key, k))
            check2.append({"firing": key, "k": k, **_guarded(_check2, g, key, k, deal)})
    fresh_results = []
    for key, k in fresh["members"]:
        c, d = (int(x) for x in key.split(":")[:2])
        fresh_results.append({"firing": key, "k": k, **_guarded(_check2, games[(c, d)], key, k, d)})
    verdict = gate_verdict(expected_evals, check2, expected_firings, check1, fresh, fresh_results)
    if rec_errors:
        verdict["incomplete"].append({"check": "fresh", "status": "records files failed to load",
                                      "why": rec_errors[:20]})
        verdict["pass"] = False
    verdict.update(checks={"check1": check1, "check2": check2, "fresh": fresh_results},
                   records_files=len(records), load_errors=errors + rec_errors)
    return verdict


def run(*, verdict, capture, replay_list, campaign_log) -> dict:
    """The gate (module docstring). Returns the verdict it wrote."""
    verdict = Path(verdict)
    marker = _refuse_unless_frozen(verdict, Path(campaign_log))
    marker.write_text("started\n")
    rows = list(csv.DictReader(Path(replay_list).open(), delimiter="\t"))
    out = compute(Path(capture), rows)
    tmp = verdict.with_name(f".{verdict.name}.tmp")
    tmp.write_text(json.dumps(out, sort_keys=True, default=str) + "\n")
    os.replace(tmp, verdict)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--verdict", required=True)
    ap.add_argument("--capture", required=True)
    ap.add_argument("--campaign-log", required=True)
    ap.add_argument("--replay-list", default=str(REPLAY_LIST))
    a = ap.parse_args(argv)
    v = run(verdict=a.verdict, capture=a.capture, replay_list=a.replay_list, campaign_log=a.campaign_log)
    print(f"verdict written to {a.verdict}: pass {v['pass']}, {len(v['failures'])} failures, "
          f"{len(v['incomplete'])} incomplete")
    return 0


if __name__ == "__main__":
    sys.exit(main())
