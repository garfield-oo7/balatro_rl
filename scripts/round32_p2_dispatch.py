"""Round 32 Phase 2 dispatcher: work units, the capture join, D, and the timing and scoring launches (plan 6.2, 6.5,
6.6, 9, 10; A3 items 1, 5; A4 items 8, 9; A6 items 2-4, 12, 15, 17, 18, 20). Build stage 2a deliverable 3.

    python scripts/round32_p2_dispatch.py {timing,run} --units UNITS.json --out OUT --ledger LEDGER.jsonl \
        --workers W --cap-seconds S [--d-log DLOG.json] [--deny ROOT ...]

Data shapes:
- WORK UNIT (`work_units`): {"rule", "copy", "deal", "hash", "units": [A4 item 5 unit keys]}: one rule at one anchor
  (copy, deal) holding a selected unit of either label, reused across its targets; ordered by its smallest selected
  unit hash, ties by numeric rule id (A4 item 8).
- PREPARED (`prepare`): {"ok", "reason", "public", "descriptor"} for one anchor; "public" and "descriptor" (A4 item 9)
  are the worker input and are None when not ok.
- UNITS.json (dispatcher-private): [{"unit", "rule", "hash", "copy", "deal", "firing", "ok", "reason", "public",
  "descriptor"}], one per work unit after `prepare` (`build_units`).
- RECEIPT (`timing_receipt.json`): {"complete", "D": 32, "banks": ["A", "B"], "workers", "host", "units",
  "active_seconds": {unit: s}, "sum_active_seconds", "wall_seconds", "implementation"}.
- D LOG (`choose_D`): {"D", "loss_cap", "clear_cap", "work_units", "forecast_seconds", "shortfall", "workers", "host",
  "remaining_cap_seconds"}.
- LEDGER.jsonl (one per host, shared by every launch): {"mode", "host", "wall_seconds", "status"} per launch that
  spawned a worker, charged from the first spawn to the last worker's end (A6 item 17).
- OUT: `binding.json` (run), `units/<unit>.json` ({"unit", "token", "pairs"}, run only), `workers.jsonl` ({"unit",
  "pid", "host", "mode", "active_seconds", "status"}), `timing_receipt.json` (timing), and last `exit.json` ({"mode",
  "status": complete | capped | interrupted | failed | refused | shortfall, "finished", "missing", "refused"}).

Workers are separate processes (`worker_argv`, looked up on this module at each spawn) with stdin, stdout and stderr
only. Each installs `deny` on its --deny roots before it reads stdin; the dispatcher adds its units file, allocation
log, ledger and OUT to the roots (A6 item 15). A worker reads {"public", "descriptor", "D"} and writes {"token",
"pairs": {"A": [PAIR], "B": [PAIR]}} for draws 0..D-1 (`round32_p2_arms.play_pair`).

One loop owns a launch: it spawns up to W workers, reaps them, and stops at the earlier of the hard cap less every
ledger charge and, in run mode, 1.5 x the logged forecast less the run-mode charges; SIGTERM stops it too. A stop kills
the workers in flight and leaves their units missing. A worker that ends non-zero without being killed (an isolation
AssertionError) stops Phase 2: status "failed" (A6 item 20). Timing mode discards worker output (outcomes withheld).
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import os
import secrets
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import round32_capture as rc
import round32_p2_alloc as alloc
import round32_p2_check as checker
import round32_rr_bare as rb
import round32_rules as rules

SCRIPTS = Path(__file__).resolve().parent
BANKS = ("A", "B")
D_CHOICES = (256, 128, 64, 32)
TIMING_D, TIMING_UNITS = 32, 20
FIT = 0.8                                      # A6 item 2: forecast <= 0.8 x remaining cap
OVERRUN = 1.5                                  # plan 9: stop at 1.5 x the logged forecast
POWER_EVERY = 30.0                             # seconds between battery probes (Round 31's interval scale)
GAP, LACKS_RR78 = checker.GAP, "control lacks RR78"
GATE_VERDICTS = ("pass", "fail", "incomplete")
RECEIPT_KEYS = ("complete", "D", "banks", "workers", "host", "units", "active_seconds", "sum_active_seconds",
                "wall_seconds")
NR = {"type": "NextRound", "entity_sid": None, "target_sids": []}
ACTION_NAMES = {rc.CASH_OUT: "CashOut", rc.REROLL: "Reroll", rc.NEXT_ROUND: "NextRound", rc.SKIP_PACK: "SkipPack",
                rc.BUY: "BuyCard", rc.SELL_JOKER: "SellCard", rc.SELL_CONS: "SellCard", rc.USE: "UseConsumable",
                rc.REDEEM: "RedeemVoucher", rc.OPEN: "OpenBooster", rc.PICK: "PickPackCard",
                rc.SWAP_L: "SwapJokersLeft", rc.SWAP_R: "SwapJokersRight", rc.BUY_AND_USE: "BuyAndUse"}


# ------------------------------------------------------------------------------------------------ work units
def work_units(allocation) -> list[dict]:
    groups: dict = {}
    for st in allocation.strata.values():
        for u in st.selected:
            groups.setdefault((u.rule, u.copy, u.deal), []).append(u)
    out = [{"rule": r, "copy": c, "deal": d, "hash": min(u.hash for u in us), "units": sorted(u.key for u in us)}
           for (r, c, d), us in groups.items()]
    return sorted(out, key=lambda w: (w["hash"], alloc.rule_order(w["rule"])))


# ------------------------------------------------------------------------------------------------ the join
class _Gap(Exception):
    """A missing, ambiguous or inconsistent capture input: "reconstruction gap" (A3 item 1, the M2 ruling)."""


def _require(cond, why: str) -> None:
    if not cond:
        raise _Gap(why)


def _in_scope(public: dict) -> bool:
    o, _ = rc.next_blind_of({"round_resets": {"ante": public.get("round_resets/ante"),
                                              "blind_states": public.get("round_resets/blind_states")}})
    return o is not None and 4 <= (o - 1) // 3 + 1 <= 8


def _anchor(docs: dict, first) -> tuple[dict, dict, dict]:
    """The decision row named by `first` = [step, order, kind], bound to its own artifact records: (row, public part,
    hidden part)."""
    records, public, hidden = docs["records"], docs["public"], docs["hidden"]
    step, order, kind = first
    rows = [r for r in records["decisions"] if [r.get("step"), r.get("order"), r.get("kind")] == [step, order, kind]]
    _require(len(rows) == 1, f"{len(rows)} decision rows at {first}")
    row = rows[0]
    ref = row.get("public_ref")
    _require(isinstance(ref, int) and 0 <= ref < len(public["records"]) and ref < len(hidden["records"]),
             "public_ref out of range")
    want = [records["copy"], records["deal"], step, order, kind]
    _require([row.get("copy"), row.get("deal")] == want[:2], "row of another game")
    _require(public["records"][ref]["key"] == want and hidden["records"][ref]["key"] == want, "artifact key differs")
    _require(row.get("public_sha256") == rc.public_sha(public["records"][ref]["parts"]), "public digest differs")
    pub, hid = rc.record_state(public, hidden, ref)
    return row, pub, hid


def _rr78_facts(docs: dict, row: dict) -> dict:
    """The archived RR78 visit facts of a kind (a) exit or kind (b) point (A4 item 9): the firing the row names, the
    one evaluation whose decision row is this row, its count k, decision and trade legs."""
    firings = [f for f in docs["records"].get("rr_firings") or [] if f.get("key") == row.get("rr_firing")]
    _require(len(firings) == 1, f"{len(firings)} firing records {row.get('rr_firing')}")
    f = firings[0]
    evs = [(j, e) for j, e in enumerate(f.get("evals") or []) if e.get("decision_row") == row.get("row")]
    _require(len(evs) == 1, f"{len(evs)} evaluations name decision row {row.get('row')}")
    j, e = evs[0]
    k = e.get("k")
    _require(k == j and e.get("rerolls_before", k) == k, "evaluation count differs from its position")
    _require(f.get("visit") == row.get("visit") and f.get("step") is not None and row.get("step") == f["step"] + k,
             "firing visit or step differs from the row")
    if k == 0:
        _require(row.get("kind") == "a" and (row.get("proposal") or {}).get("type") == rc.NEXT_ROUND,
                 "count 0 is not the NextRound exit proposal")
    else:
        _require(row.get("kind") == "b" and row.get("rr_k") == k, f"count {k} is not the kind (b) point")
    legs = [None, None]
    if e.get("next") == "trade":
        h = f.get("helpers") or []
        _require(len(h) >= k + 2 and [h[k].get("type"), h[k + 1].get("type")] == [rc.SELL_JOKER, rc.BUY],
                 "trade helpers absent")
        legs = [h[k].get("entity_sid"), h[k + 1].get("entity_sid")]
    facts = {"rerolls": k, "next": e.get("next"), "sell_sid": legs[0], "buy_sid": legs[1]}
    _require(rb.count_failure(k) is None and rb.decision_failure({x: facts[x] for x in rb.DECISION_KEYS}) is None,
             "RR78 facts outside their domain")
    return facts


def _action_of(res: dict | None) -> dict:
    _require(isinstance(res, dict) and res.get("type") in ACTION_NAMES, "recorded action absent")
    return {"type": ACTION_NAMES[res["type"]], "entity_sid": res.get("entity_sid"),
            "target_sids": list(res.get("card_sids") or [])}


def _candidate(rule: str, row: dict, pub: dict) -> dict:
    ev = rules.evaluate(rule, row, pub)
    _require(ev.status == "select" and ev.action is not None, f"{rule} does not select at the anchor")
    t = ev.action[0]
    _require(t in (rc.BUY, rc.OPEN, rc.REDEEM, rc.NEXT_ROUND), f"{rule}'s action type {t}")
    return {"type": ACTION_NAMES[t], "entity_sid": ev.offer, "target_sids": []}


def control_lacks_rr78(gate: str, descriptor: dict, public: dict) -> bool:
    """Plan 6.2's gate-failed branch, the one place it is decided (coordinator interim ruling, 25 Nov 2026): with a
    replay gate other than "pass", a state is unscorable when a draw of either arm can execute an adapter-run RR78
    decision. Decided before play from the route: none at kind (c) or outside Antes 4-8; certain after a kind (a)
    non-exit action (the exit sequence runs the adapter), in K12's treatment, after a recorded reroll, or with no
    recorded decision; possible, and counted, for a recorded trade under a rule (a refused replay in the treatment runs
    the adapter, depending on the draw); none for a recorded stop (both arms replay it)."""
    if gate == "pass" or descriptor["kind"] == "c" or not _in_scope(public):
        return False
    if descriptor["rule"] == "K12" or descriptor["first_action"]["type"] != "NextRound":
        return True
    r = descriptor["rr78"]
    if r is None or r["next"] == "reroll":
        return True
    return r["next"] == "trade" and descriptor["rule"] is not None


def _refused(reason: str) -> dict:
    return {"ok": False, "reason": reason, "public": None, "descriptor": None}


def prepare(rule: str, docs: dict, first, gate: str) -> dict:
    """The join and the scorability gate for one anchor (module docstring; A3 items 1 and 5, A4 item 9, A6 item 12).
    Reasons: "reconstruction gap" for a missing or inconsistent join input, then the checker's reason, then "control
    lacks RR78"."""
    if gate not in GATE_VERDICTS:
        raise ValueError(f"replay gate verdict {gate!r} is not one of {GATE_VERDICTS}")
    try:
        row, pub, hid = _anchor(docs, first)
        kind = row["kind"]
        exit_ = kind == "a" and (row.get("proposal") or {}).get("type") == rc.NEXT_ROUND
        first_action = _action_of(row.get("resolved")) if kind == "a" and not exit_ else dict(NR)
        rr78 = _rr78_facts(docs, row) if kind == "b" or (exit_ and _in_scope(pub)) else None
        candidate = _candidate(rule, row, pub)
        pack = pub.get("pack")
        shape = "shop" if row.get("phase") == "shop" and pack is None else \
            ("pack_shop" if (pack or {}).get("return_phase") == "shop" else "pack_tag")
        desc = {"token": "u-" + secrets.token_hex(12), "shape": shape, "kind": kind, "visit": row["visit"],
                "rule": rule, "candidate": candidate, "first_action": first_action, "rr78": rr78}
    except (_Gap, KeyError, TypeError, AssertionError, IndexError):
        return _refused(GAP)
    chk = checker.scorable(pub, hid, desc)
    if not chk["ok"]:
        return _refused(chk["reason"])
    if control_lacks_rr78(gate, desc, pub):
        return _refused(LACKS_RR78)
    return {"ok": True, "reason": None, "public": pub, "descriptor": desc}


def build_units(allocation, docs_of, first_of, gate: str) -> list[dict]:
    """UNITS.json rows for every work unit of `allocation`: `docs_of(copy, deal)` gives one game's capture documents,
    `first_of(rule, copy, deal)` the Phase 1 first qualifying decision key [step, order, kind]. A prepared descriptor
    carries the work unit's selected target cells (A4 item 9: output routing only)."""
    out = []
    for w in work_units(allocation):
        docs = docs_of(w["copy"], w["deal"])
        first = first_of(w["rule"], w["copy"], w["deal"])
        p = prepare(w["rule"], docs, first, gate)
        if p["ok"]:
            cells = sorted({k.split(":")[4] for k in w["units"]}, key=alloc.cell_order)
            p["descriptor"]["cells"] = cells
        row = next((r for r in docs["records"]["decisions"] if [r.get("step"), r.get("order"), r.get("kind")]
                    == list(first)), {})
        out.append({"unit": f"{w['rule']}-{w['hash'][:16]}", "rule": w["rule"], "hash": w["hash"], "copy": w["copy"],
                    "deal": w["deal"], "firing": row.get("rr_firing"), "units": w["units"], **p})
    return out


# ------------------------------------------------------------------------------------------------ D
def _positive(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x > 0


def check_receipt(receipt: dict, workers: int) -> None:
    """A6 item 18: a complete receipt bound to its list, host, worker count and settings, with measured time."""
    if not isinstance(receipt, dict) or (missing := [k for k in RECEIPT_KEYS if k not in receipt]):
        raise ValueError(f"timing receipt lacks {missing if isinstance(receipt, dict) else RECEIPT_KEYS}")
    r = receipt
    units, act = r["units"], r["active_seconds"]
    problems = [why for bad, why in (
        (r["complete"] is not True, "incomplete"), (r["D"] != TIMING_D, f"timed at D {r['D']}"),
        (list(r["banks"]) != list(BANKS), f"banks {r['banks']}"),
        (r["workers"] != workers, f"timed with {r['workers']} workers, scoring with {workers}"),
        (not isinstance(r["host"], str) or not r["host"], "no host"),
        (not isinstance(units, list) or not units or len(set(units)) != len(units), "no distinct timed units"),
        (not _positive(r["sum_active_seconds"]), "summed active seconds not finite and positive"),
        (not _positive(r["wall_seconds"]), "wall seconds not finite and positive")) if bad]
    if not problems and (not isinstance(act, dict) or sorted(act) != sorted(units)
                         or not all(_positive(act[u]) for u in units)):
        problems.append("a timed unit without measured active seconds")
    if not problems and abs(sum(act[u] for u in units) - r["sum_active_seconds"]) > 1e-9 * r["sum_active_seconds"]:
        problems.append("summed active seconds differ from the units'")
    if problems:
        raise ValueError("timing receipt refused: " + "; ".join(problems))


def choose_D(receipt: dict, remaining_cap: float, workers: int, frames=None) -> dict:
    """Plan 6.6 with A4 item 8 and A6 items 2-4, 17, 18 (module docstring). The forecast for n allocated work units at
    D is the mean active seconds per timing unit x D/32 x n / workers x the elapsed factor (batch wall seconds x
    workers / summed active seconds). D is the largest of 256, 128, 64, 32 whose forecast at the full caps is at most
    0.8 x `remaining_cap`; otherwise the equal integer caps 599, ..., 1 are tried with `round32_p2_alloc.allocate`, and
    the first with at least one work unit whose D = 32 forecast fits is taken; else a timing shortfall."""
    check_receipt(receipt, workers)
    if frames is None:
        frames = alloc.load_frames()
    mean = receipt["sum_active_seconds"] / len(receipt["units"])
    factor = receipt["wall_seconds"] * workers / receipt["sum_active_seconds"]

    def forecast(D: int, n: int) -> float:
        return mean * (D / TIMING_D) * n / workers * factor

    def result(D, cap, n, f) -> dict:
        return {"D": D, "loss_cap": cap, "clear_cap": cap, "work_units": n, "forecast_seconds": f,
                "shortfall": D is None, "workers": receipt["workers"], "host": receipt["host"],
                "remaining_cap_seconds": remaining_cap}
    n = len(work_units(alloc.allocate(frames, alloc.CAP, alloc.CAP)))
    for D in D_CHOICES:
        if forecast(D, n) <= FIT * remaining_cap:
            return result(D, alloc.CAP, n, forecast(D, n))
    for c in range(alloc.CAP - 1, 0, -1):
        n = len(work_units(alloc.allocate(frames, c, c)))
        if n >= 1 and forecast(TIMING_D, n) <= FIT * remaining_cap:
            return result(TIMING_D, c, n, forecast(TIMING_D, n))
    return result(None, None, 0, None)


# ------------------------------------------------------------------------------------------------ worker denial
def deny(roots) -> None:
    """A6 item 15: in this process, every open and every listing of a path that resolves (symlinks, "..", relative
    parts) under one of `roots` raises PermissionError. Guards accidental reads; not a sandbox."""
    real = tuple(os.path.realpath(os.fsdecode(r)) for r in roots)
    busy = threading.local()

    def hook(event, args):
        if event not in ("open", "os.listdir", "os.scandir") or getattr(busy, "on", False):
            return
        p = args[0] if args else None
        if p is None:
            p = "."
        if isinstance(p, int) or not isinstance(p, (str, bytes, os.PathLike)):
            return
        busy.on = True
        try:
            s = os.path.realpath(os.fsdecode(p))
        finally:
            busy.on = False
        if any(s == r or s.startswith(r.rstrip(os.sep) + os.sep) for r in real):
            raise PermissionError(f"round32 Phase 2 worker: {s} is under a denied root")

    sys.addaudithook(hook)


def worker_argv(deny) -> list[str]:
    out = [sys.executable, str(Path(__file__).resolve()), "worker"]
    for r in deny:
        out += ["--deny", str(r)]
    return out


def _worker(roots: list[str]) -> int:
    deny(roots)
    job = json.loads(sys.stdin.buffer.read())
    if sorted(job) != ["D", "descriptor", "public"]:
        raise ValueError(f"worker input keys {sorted(job)}")
    import round32_p2_arms as arms
    D = int(job["D"])
    pairs = {b: [arms.play_pair(job["public"], job["descriptor"], b, d) for d in range(D)] for b in BANKS}
    sys.stdout.write(json.dumps({"token": job["descriptor"]["token"], "pairs": pairs}, separators=(",", ":")))
    sys.stdout.flush()
    return 0


# ------------------------------------------------------------------------------------------------ the launch loop
def implementation() -> dict:
    """SHA-256 of every `scripts/` module a worker can run (the resume and receipt binding): the static import
    closure of this module and `round32_p2_arms` within `scripts/`, whatever this process has imported."""
    seen, todo = set(), ["round32_p2_dispatch", "round32_p2_arms"]
    while todo:
        name = todo.pop()
        f = SCRIPTS / f"{name}.py"
        if name in seen or not f.exists():
            continue
        seen.add(name)
        for node in ast.walk(ast.parse(f.read_bytes())):
            if isinstance(node, ast.Import):
                todo += [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                todo.append(node.module.split(".")[0])
    return {f"{n}.py": hashlib.sha256((SCRIPTS / f"{n}.py").read_bytes()).hexdigest() for n in sorted(seen)}


def _jsonl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def _append(p: Path, row: dict) -> None:
    with open(p, "a") as f:
        f.write(json.dumps(row, sort_keys=True) + "\n")


def _write(p: Path, doc) -> None:
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(doc, sort_keys=True))
    os.replace(tmp, p)


def power() -> tuple[bool, str]:
    """May workers run: on macOS `pmset -g batt` must say AC Power (an error or a stall reads as battery, fail closed);
    other hosts always run. Plan 10: the Mac on battery pauses its job."""
    if sys.platform != "darwin":
        return True, f"{sys.platform}: no battery probe"
    try:
        text = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=10).stdout
    except Exception as e:  # noqa: BLE001
        return False, f"pmset error {type(e).__name__}: {e}"
    return "AC Power" in text, " ".join(text.split())[:200]


class _Proc:
    def __init__(self, unit: dict, argv: list[str], payload: bytes):
        self.unit, self.t0, self.paused = unit, time.monotonic(), 0.0
        self.p = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  close_fds=True)
        self.box: dict = {}
        self.thread = threading.Thread(target=self._talk, args=(payload,), daemon=True)
        self.thread.start()

    def _talk(self, payload: bytes) -> None:
        try:
            self.box["out"], self.box["err"] = self.p.communicate(payload)
        except Exception as e:  # noqa: BLE001 (a killed worker's pipes)
            self.box["out"], self.box["err"] = b"", repr(e).encode()

    def signal(self, sig) -> None:
        if self.p.poll() is None:
            self.p.send_signal(sig)

    def kill(self) -> None:
        if self.p.poll() is None:
            self.p.kill()
        self.p.wait()
        self.thread.join(timeout=30)


def _launch(mode: str, todo: list[dict], D: int, workers: int, limit: float, roots: list[str], out: Path,
            ledger: Path, on_done) -> tuple[str, dict]:
    """Runs `todo` on up to `workers` processes until done or stopped (module docstring) and charges the launch to
    `ledger` (always, also when the dispatcher itself fails): wall seconds from the first spawn to the last worker's
    end, less the time paused on battery (A6 item 17). Every POWER_EVERY seconds `power()` is sampled; on battery the
    workers are frozen (SIGSTOP) and nothing is dispatched until AC returns (SIGCONT). Returns (status, {unit: active
    seconds of finished units}); worker active seconds exclude paused time."""
    host, active, running, pending = socket.gethostname(), {}, [], list(todo)
    stop = {"term": False}
    old = signal.signal(signal.SIGTERM, lambda *_: stop.__setitem__("term", True))
    t_first, status, paused, paused_at, probed = None, "failed", 0.0, None, -math.inf

    def row(w: _Proc, st: str, now: float) -> dict:
        r = {"unit": w.unit["unit"], "pid": w.p.pid, "host": host, "mode": mode, "status": st,
             "active_seconds": now - w.t0 - w.paused - (now - max(paused_at, w.t0) if paused_at is not None else 0.0)}
        if st == "failed":
            r["error"] = (w.box.get("err") or b"").decode(errors="replace")[-2000:]
        return r
    try:
        if limit <= 0:
            status = "capped"
            return status, active
        status = "complete"
        while pending or running:
            now = time.monotonic()
            if stop["term"]:
                status = "interrupted"
                break
            if now - probed >= POWER_EVERY:
                probed = now
                ok, text = power()
                if (not ok) == (paused_at is None):
                    for w in running:
                        w.signal(signal.SIGSTOP if not ok else signal.SIGCONT)
                    if not ok:
                        paused_at = now
                    else:
                        paused += now - paused_at
                        for w in running:
                            w.paused += now - max(paused_at, w.t0)
                        paused_at = None
                    _append(out / "power.jsonl", {"event": "pause" if not ok else "resume", "power": text,
                                                  "t": time.time()})
            if paused_at is not None:
                time.sleep(0.2)
                continue
            if t_first is not None and now - t_first - paused >= limit:
                status = "capped"
                break
            for w in [w for w in running if w.p.poll() is not None]:
                running.remove(w)
                w.thread.join()
                try:
                    ok = w.p.returncode == 0 and on_done(w.unit, w.box.get("out") or b"")
                except Exception as e:  # noqa: BLE001 (the dispatcher could not keep the result: a run failure)
                    ok, w.box["err"] = False, f"dispatcher: {type(e).__name__}: {e}".encode()
                _append(out / "workers.jsonl", row(w, "ok" if ok else "failed", time.monotonic()))
                if not ok:
                    status = "failed"
                    break
                active[w.unit["unit"]] = time.monotonic() - w.t0 - w.paused
            if status == "failed":
                break
            while pending and len(running) < workers:
                u = pending.pop(0)
                payload = json.dumps({"public": u["public"], "descriptor": u["descriptor"], "D": D}).encode()
                running.append(_Proc(u, worker_argv(roots), payload))
                t_first = running[-1].t0 if t_first is None else t_first
            time.sleep(0.02)
    finally:
        for w in running:
            w.kill()
            _append(out / "workers.jsonl", row(w, "killed", time.monotonic()))
        signal.signal(signal.SIGTERM, old)
        if t_first is not None:
            end = time.monotonic()
            charge = end - t_first - paused - (end - paused_at if paused_at is not None else 0.0)
            _append(ledger, {"mode": mode, "host": host, "wall_seconds": charge, "status": status})
    return status, active


def _exit(out: Path, mode: str, status: str, units: list[dict], finished: set) -> int:
    _write(out / "exit.json", {"mode": mode, "status": status, "finished": sorted(finished),
                               "missing": [u["unit"] for u in units if u["ok"] and u["unit"] not in finished],
                               "refused": {u["unit"]: u["reason"] for u in units if not u["ok"]}})
    return 0 if status == "complete" else 1


def _ordered(units: list[dict]) -> list[dict]:
    if len({u["unit"] for u in units}) != len(units):
        raise ValueError("unit names are not distinct")
    return sorted(units, key=lambda u: (u["hash"], alloc.rule_order(u["rule"])))


def _valid(raw: bytes, unit: dict, D: int) -> dict | None:
    try:
        doc = json.loads(raw)
    except ValueError:
        return None
    ok = isinstance(doc, dict) and doc.get("token") == unit["descriptor"]["token"] and \
        all(len((doc.get("pairs") or {}).get(b) or []) == D for b in BANKS)
    return doc if ok else None


def _timing(a, units: list[dict], out: Path, roots: list[str], spent: float) -> int:
    ok = [u for u in units if u["ok"]]
    if (out / "timing_receipt.json").exists():
        return _exit(out, "timing", "refused", units, set())
    if not ok:
        return _exit(out, "timing", "shortfall", units, set())
    todo = ok[:TIMING_UNITS]
    t0 = len(_jsonl(Path(a.ledger)))
    status, active = _launch("timing", todo, TIMING_D, a.workers, a.cap_seconds - spent, roots, out, Path(a.ledger),
                             lambda u, raw: _valid(raw, u, TIMING_D) is not None)
    charged = _jsonl(Path(a.ledger))[t0:]
    wall = float(charged[-1]["wall_seconds"]) if charged else None
    complete = status == "complete" and len(active) == len(todo)
    _write(out / "timing_receipt.json", {
        "complete": complete, "D": TIMING_D, "banks": list(BANKS), "workers": a.workers,
        "host": socket.gethostname(), "units": [u["unit"] for u in todo], "active_seconds": active,
        "sum_active_seconds": sum(active.values()), "wall_seconds": wall, "implementation": implementation()})
    return _exit(out, "timing", status, todo + [u for u in units if not u["ok"]], set(active))


def _run(a, units: list[dict], out: Path, roots: list[str], spent: float, spent_run: float) -> int:
    dlog = json.loads(Path(a.d_log).read_text())
    if dlog.get("host") != socket.gethostname() or dlog.get("workers") != a.workers or dlog.get("shortfall") or \
            dlog.get("D") not in D_CHOICES:
        return _exit(out, "run", "refused", units, set())
    binding = {"implementation": implementation(), "units": hashlib.sha256(rc.canon(units).encode()).hexdigest(),
               "banks": list(BANKS), "d_log": dlog, "cap_seconds": a.cap_seconds}
    bpath = out / "binding.json"
    if bpath.exists() and json.loads(bpath.read_text()) != json.loads(json.dumps(binding)):
        return _exit(out, "run", "refused", units, _finished(out))
    _write(bpath, binding)
    D = int(dlog["D"])

    def done(u: dict, raw: bytes) -> bool:
        doc = _valid(raw, u, D)
        if doc is not None:
            _write(out / "units" / f"{u['unit']}.json", {"unit": u["unit"], "token": doc["token"], "pairs": doc["pairs"]})
        return doc is not None
    todo = [u for u in units if u["ok"] and u["unit"] not in _finished(out)]
    limit = min(a.cap_seconds - spent, OVERRUN * float(dlog["forecast_seconds"]) - spent_run)
    status, _ = _launch("run", todo, D, a.workers, limit, roots, out, Path(a.ledger), done) if todo else ("complete", {})
    return _exit(out, "run", status, units, _finished(out))


def _finished(out: Path) -> set:
    return {p.name[:-len(".json")] for p in (out / "units").glob("*.json")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("mode", choices=("timing", "run", "worker"))
    ap.add_argument("--units")
    ap.add_argument("--out")
    ap.add_argument("--ledger")
    ap.add_argument("--workers", type=int)
    ap.add_argument("--cap-seconds", type=float)
    ap.add_argument("--d-log")
    ap.add_argument("--deny", action="append", default=[])
    a = ap.parse_args(argv)
    if a.mode == "worker":
        return _worker(a.deny)
    if not (a.units and a.out and a.ledger and a.workers and a.workers > 0 and a.cap_seconds is not None):
        ap.error("timing and run need --units, --out, --ledger, --workers and --cap-seconds")
    if a.mode == "run" and not a.d_log:
        ap.error("run needs --d-log")
    out = Path(a.out)
    (out / "units").mkdir(parents=True, exist_ok=True)
    units = _ordered(json.loads(Path(a.units).read_text()))
    roots = [str(Path(r).resolve()) for r in a.deny] + \
        [str(Path(p).resolve()) for p in (a.units, a.d_log, a.ledger, a.out) if p]
    ledger = _jsonl(Path(a.ledger))
    spent = sum(float(r["wall_seconds"]) for r in ledger)
    if a.mode == "timing":
        return _timing(a, units, out, roots, spent)
    return _run(a, units, out, roots, spent, sum(float(r["wall_seconds"]) for r in ledger if r.get("mode") == "run"))


if __name__ == "__main__":
    sys.exit(main())
