"""Round 32 Phase 2 stage 2a, review round 1: the fix child's own tests for the coordinator's rulings 4, 5, 6 and 12
(`notes/decisions/rust_port/round32/p2_stage2a_r1_fix_brief.md`) and the cheap items the r1 tests left out (the
deadline recheck after a power probe, trade-leg helper checks, atomic publish), plus the two stage 2a properties whose
`.json` existence checks the gzipped unit files made vacuous (no unit file after an isolation failure or a forecast
stop).

Data: synthetic inputs, the writer-shaped capture documents of `tests/test_round32_p2_stage2a.py`, and the bound run
setup of `tests/test_round32_p2_stage2a_r1.py` (whose firewall raises on any Phase 1 or Phase 2 run path). Child
processes are `cat`, `sleep`, `sh` and one Python child holding a ledger lock.

Run: `~/.cache/jdvenvs/py-rust023/bin/python -m pytest tests/test_round32_p2_stage2a_r1_extra.py --basetemp
jobs/round32_p2_stage2a_r1_fix/tmp` (Linux, at most 4 cores).
"""
from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tests", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import jackdaw.engine.actions as A  # noqa: E402
import round32_capture as rc  # noqa: E402
import round32_p2_alloc as alloc  # noqa: E402
import round32_p2_arms as arms  # noqa: E402
import round32_p2_dispatch as dispatch  # noqa: E402
import round32_p2_policy as policy  # noqa: E402
import round32_rules as rules  # noqa: E402
import test_round32_p2_stage2a_r1 as r1  # noqa: E402  (its autouse firewall is imported with it)

_firewall = r1._firewall                     # noqa: SLF001  the r1 firewall fixture applies here too


def _launch_argv(tmp: Path, roots=(), mode="timing") -> list[str]:
    """The argv `_launch` hands its first spawn (recorded, then the launch is stopped)."""
    got = []

    def spawn(u, argv, payload):
        got.append(argv)
        raise ValueError("stop at the worker boundary")
    with patch.object(dispatch, "_Proc", side_effect=spawn):
        try:
            dispatch._launch(mode, r1._todo(["one"]), 32, 1, 10, list(roots), tmp, tmp / "ledger.jsonl", None)
        except ValueError:
            pass
    return got[0] if got else []


def _denied(argv: list[str], path) -> bool:
    want = os.path.realpath(str(path))
    return any(argv[i] == "--deny" and os.path.realpath(argv[i + 1]) == want for i in range(len(argv) - 1))


# ------------------------------------------------------------------------------------------------ ruling 4
def test_ruling4_frozen_roots_come_from_their_owning_modules_and_reach_every_worker(tmp_path):
    """Ruling 4 (A6 item 15): the dispatcher itself adds the Phase 1 capture store (with its fixture folders), the
    replay lists, the Round 29 archive and the Phase 1 result files, taken from the owning modules' constants, and its
    own OUT and ledger; a launch given no roots still spawns its worker denied all of them, and `main` adds the units
    file and the D log."""
    import round32_check
    import round32_dispatch
    want = [round32_dispatch.HOST_LEDGER.parent, alloc.SAMPLE.parent, alloc.RESULT.parent, round32_check.ARCHIVE.parent]
    roots = dispatch.frozen_roots()
    bad = [f"frozen roots lack {p}" for p in want if os.path.realpath(str(p)) not in roots]
    argv = _launch_argv(tmp_path)
    if not argv:
        bad.append("no worker was spawned")
    for p in (*want, tmp_path, tmp_path / "ledger.jsonl"):
        if argv and not _denied(argv, p):
            bad.append(f"a worker launched with no roots is not denied {p}")
    units, args, out, _ = r1._bound_setup(tmp_path / "main")
    uf = Path(args.out).parent / "units.json"
    uf.write_text(json.dumps(units))
    got = []

    def spawn(u, argv, payload):
        got.append(argv)
        raise ValueError("stop at the worker boundary")
    with patch.object(dispatch, "_Proc", side_effect=spawn):
        try:
            dispatch.main(["run", "--units", str(uf), "--out", str(out), "--ledger", args.ledger, "--workers", "1",
                           "--cap-seconds", "20", "--d-log", args.d_log,
                           *r1.cases._campaign_argv(args.ledger)])             # r3 fix ruling 2: the campaign pin
        except ValueError:
            pass
    if not got:
        bad.append("main spawned no worker")
    for p in (*want, uf, args.d_log, args.ledger, out):
        if got and not _denied(got[0], p):
            bad.append(f"a worker launched by main is not denied {p}")
    assert not bad, bad


# ------------------------------------------------------------------------------------------------ ruling 5
_HOLDER = ("import fcntl, os, sys, time; fd = os.open(sys.argv[1], os.O_RDWR | os.O_CREAT); "
           "fcntl.flock(fd, fcntl.LOCK_EX); print('held', flush=True); time.sleep(float(sys.argv[2]))")


def test_ruling5_a_second_launch_on_one_host_ledger_refuses_at_once(tmp_path):
    """Ruling 5 (Sol r1 D7): a launch takes an exclusive flock on the host ledger for the whole launch. While another
    process holds it, `_launch` raises LedgerBusy at once without spawning or charging, and `main` returns 2 without
    spawning or writing an exit marker. The lock is re-entrant inside one process, and a launch after the holder ends
    runs."""
    ledger = tmp_path / "ledger.jsonl"
    holder = subprocess.Popen([sys.executable, "-c", _HOLDER, str(ledger), "30"], stdout=subprocess.PIPE, text=True)
    bad = []
    try:
        assert holder.stdout.readline().strip() == "held", "test construction: the holder did not take the lock"
        spawned = []
        t0 = time.monotonic()
        with patch.object(dispatch, "_Proc", side_effect=lambda *a: spawned.append(a)):
            try:
                dispatch._launch("run", r1._todo(["one"]), 32, 1, 60.0, [], tmp_path, ledger, lambda u, raw: True)
                bad.append("_launch ran while another process held the ledger")
            except dispatch.LedgerBusy:
                pass
        if spawned or time.monotonic() - t0 > 5 or ledger.read_text().strip():
            bad.append(f"_launch spawned {len(spawned)}, waited or charged while refusing")
        units, args, out, _ = r1._bound_setup(tmp_path / "main")
        uf = Path(args.out).parent / "units.json"
        uf.write_text(json.dumps(units))
        with patch.object(dispatch, "_Proc", side_effect=lambda *a: spawned.append(a)):
            code = dispatch.main(["run", "--units", str(uf), "--out", str(out), "--ledger", str(ledger), "--workers",
                                  "1", "--cap-seconds", "20", "--d-log", args.d_log,
                                  *r1.cases._campaign_argv(ledger)])           # r3 fix ruling 2: the campaign pin
        if code != 2 or spawned or (out / "exit.json").exists():
            bad.append(f"main under a held ledger: code {code}, {len(spawned)} spawns, exit marker "
                       f"{(out / 'exit.json').exists()}")
    finally:
        holder.kill()
        holder.wait()
    with dispatch.ledger_lock(ledger), dispatch.ledger_lock(ledger):
        pass
    with patch.object(dispatch, "worker_argv", lambda roots: ["cat"]):
        status, _ = dispatch._launch("run", r1._todo(["one"]), 32, 1, 60.0, [], tmp_path, ledger, lambda u, raw: True)
    if status != "complete":
        bad.append(f"a launch after the holder ended: {status}")
    assert not bad, bad


# ------------------------------------------------------------------------------------------------ ruling 6
def _pack_game(centers: list[str], refused: set):
    d = {"areas": {"pack_cards": [{"center": c, "sort_id": 500 + i} for i, c in enumerate(centers)], "deck": [],
                   "hand": [], "discard": []}, "hands": {}}
    return SimpleNamespace(to_dict=lambda: d,
                           check=lambda a: "refused" if (a.card_index, tuple(a.target_indices)) in refused else None)


def test_ruling6_k5_k9_rank_only_legal_tuples_and_keep_a_card_with_none():
    """Ruling 6 (Sol r1 A3): K5 and K9 rank only legal visible tuples. A card whose preferred tuple the engine refuses
    is kept (not picked) and the selector goes on to the next card, or skips the pack; an unknown fact ahead of the
    chosen card, or with no card chosen, stops the pair as unsupported."""
    t = rules.Tuple_
    cases = [
        ("K5: first card's tuple refused, second legal", "K5", ["c_magician", "c_empress"],
         {0: t("tuple", (0,)), 1: t("tuple", (1,))}, {(0, (0,))}, ("pick", 1)),
        ("K5: every preferred tuple refused", "K5", ["c_magician", "c_empress"],
         {0: t("tuple", (0,)), 1: t("tuple", (1,))}, {(0, (0,)), (1, (1,))}, ("skip", None)),
        ("K5: no legal preferred tuple (unavailable)", "K5", ["c_magician"], {0: t("unavailable")}, set(),
         ("skip", None)),
        ("K5: unknown ahead of a legal pick", "K5", ["c_magician", "c_empress"],
         {0: t("unknown"), 1: t("tuple", (1,))}, set(), ("stop", "unknown targeting")),
        ("K9: untargeted use refused", "K9", ["c_black_hole"], {0: t("untargeted", ())}, {(0, ())}, ("skip", None)),
        ("K9: untargeted use legal", "K9", ["c_black_hole"], {0: t("untargeted", ())}, set(), ("pick", 0)),
    ]
    bad = []
    for name, rule, centers, ut, refused, want in cases:
        g = _pack_game(centers, refused)
        try:
            with patch.object(arms, "_ut", side_effect=lambda game, area, e, ut=ut: ut[e]):
                a = arms.pack_pick(rule, g)
            got = ("skip", None) if isinstance(a, A.SkipPack) else ("pick", a.card_index)
        except policy.Stop as e:
            got = ("stop", e.args[0])
        if got != want:
            bad.append(f"{name}: {got}, want {want}")
    assert not bad, bad


# ------------------------------------------------------------------------------------------------ ruling 12
def test_ruling12_a_changed_runtime_refuses_a_resume(tmp_path):
    """Ruling 12: the run binding holds the jackdaw wheel identity (`engine_provenance()`), `sys.version` and the
    interpreter path. After a run publishes its unit, a resume under a changed wheel identity, Python version or
    interpreter path is refused: it launches nothing, leaves the unit file unchanged and does not exit complete; the
    unchanged runtime reuses the file (positive control)."""
    import balatro_wrappers
    units, args, out, _ = r1._bound_setup(tmp_path / "rt")
    with patch.object(dispatch, "_launch", r1._FakeLaunch(raw_of=lambda u: r1._worker_out(r1.TOKEN, 32))):
        dispatch._run(args, dispatch._ordered(units), out, [], 0, 0)
    path = dispatch.unit_path(out, units[0]["unit"])
    assert path.exists(), "test construction: the first run published nothing"
    before = path.read_bytes()
    real = balatro_wrappers.engine_provenance()
    bad = []
    for name, ctx in (("same runtime", None),
                      ("another wheel", patch.object(balatro_wrappers, "engine_provenance",
                                                     return_value=dict(real, wheel_sha256="0" * 64))),
                      ("another Python", patch.object(sys, "version", sys.version + " (rebuilt)")),
                      ("another interpreter", patch.object(sys, "executable", "/usr/bin/python-other"))):
        path.unlink()
        path.write_bytes(before)
        fake = r1._FakeLaunch()
        if ctx is None:
            with patch.object(dispatch, "_launch", fake):
                dispatch._run(args, dispatch._ordered(units), out, [], 0, 0)
            if fake.calls or r1._exit_status(out) != "complete":
                bad.append(f"{name}: launched {fake.calls}, exit {r1._exit_status(out)}")
            continue
        with ctx, patch.object(dispatch, "_launch", fake):
            dispatch._run(args, dispatch._ordered(units), out, [], 0, 0)
        if fake.calls or path.read_bytes() != before or r1._exit_status(out) == "complete":
            bad.append(f"{name}: launched {fake.calls}, exit {r1._exit_status(out)}")
    assert not bad, bad


# ------------------------------------------------------------------------------------------------ left-out items
def test_deadline_is_rechecked_after_a_power_probe(tmp_path):
    """Sol r1 D7, left out of the r1 tests: a power probe that runs past the deadline (here 1 s against a 0.5 s limit,
    probed on every pass) stops the launch before the next spawn."""
    calls = {"n": 0}

    def slow_power():
        calls["n"] += 1
        if r1._Counted.started and calls["n"] > 1:
            time.sleep(1.0)
        return True, "synthetic AC"
    with patch.object(dispatch, "_Proc", r1._counted()), patch.object(dispatch, "worker_argv", lambda roots: ["cat"]), \
            patch.object(dispatch, "power", slow_power), patch.object(dispatch, "POWER_EVERY", 0.0):
        status, _ = dispatch._launch("run", r1._todo(["one", "two"]), 32, 1, 0.5, [], tmp_path,
                                     tmp_path / "ledger.jsonl", lambda u, raw: True)
    assert [u for u, _ in r1._Counted.started] == ["one"] and status == "capped", \
        f"spawned {[u for u, _ in r1._Counted.started]}, status {status}"


def _trade_docs():
    """The writer-shaped capture documents with the firing's last evaluation turned into a trade (sale of the first
    board joker, buy of the first shelf joker) and its kind (b) row at count 2."""
    docs, row, firing, rule, first = r1._capture_case()
    f = docs["records"]["rr_firings"][0]
    pub, _ = dispatch.rc.record_state(docs["public"], docs["hidden"], docs["records"]["decisions"][2]["public_ref"])
    sell, buy = pub["areas/jokers"][0]["sort_id"], (pub["areas/shop_jokers"] or pub["areas/jokers"])[0]["sort_id"]
    n = len(f["evals"])
    last = f["evals"][-1]
    last.update(next="trade", outcome="swap")
    docs["records"]["decisions"][last["decision_row"]]["scripted_exclusions"].update(next="trade", outcome="swap")
    last.setdefault("eval", {}).update(outcome="swap", sell_sid=sell, buy_sid=buy)
    f.update(stop="swap", swap_k=n - 1)
    base = dict(f["helpers"][0])
    f["helpers"] += [dict(base, type=rc.SELL_JOKER, entity_sid=sell, step=f["step"] + n - 1),
                     dict(base, type=rc.BUY, entity_sid=buy, step=f["step"] + n)]
    return docs, docs["records"]["decisions"][f["evals"][-1]["decision_row"]], (sell, buy)


def test_trade_leg_helpers_are_bound_to_the_chosen_pair():
    """Sol r1 D1 ("both trade legs"), left out of the r1 tests: a kind (b) point whose decision is a trade gives the
    chosen pair's legs; a leg of another type, at another step, naming no entity, or naming another entity than the
    chosen pair, and a missing buy, are each a gap."""
    docs, row, legs = _trade_docs()
    got = dispatch._rr78_facts(copy.deepcopy(docs), row)
    bad = [] if (got["next"], got["sell_sid"], got["buy_sid"]) == ("trade", *legs) else [f"clean trade: {got}"]

    def helper(i, **kw):
        return lambda f: f["helpers"][i].update(kw)
    for name, edit in (("sale of another type", helper(-2, type=rc.SELL_CONS)),
                       ("buy at another step", helper(-1, step=10 ** 6)),
                       ("sale naming no entity", helper(-2, entity_sid=None)),
                       ("buy of another entity", helper(-1, entity_sid=legs[1] + 1)),
                       ("buy missing", lambda f: f["helpers"].pop())):
        d = copy.deepcopy(docs)
        edit(d["records"]["rr_firings"][0])
        try:
            dispatch._rr78_facts(d, row)
            bad.append(f"{name}: accepted")
        except dispatch._Gap:
            pass
    assert not bad, bad


def test_publish_is_atomic(tmp_path):
    """Sol r1 D6 ("Publish valid units atomically"), left out of the r1 tests: a publish whose rename fails leaves no
    file under the unit's name and no temporary file; a publish that succeeds leaves exactly the bytes."""
    path = tmp_path / "units" / "u.json.gz"
    path.parent.mkdir()
    with patch.object(dispatch.os, "replace", side_effect=OSError("synthetic rename failure")):
        with pytest.raises(OSError):
            dispatch._publish(path, b"x" * 1000)
    leftover = sorted(p.name for p in path.parent.iterdir())
    dispatch._publish(path, b"y" * 1000)
    assert not leftover and path.read_bytes() == b"y" * 1000 and \
        sorted(p.name for p in path.parent.iterdir()) == ["u.json.gz"], leftover


def test_no_unit_file_after_an_isolation_failure_or_a_forecast_stop(tmp_path):
    """Stage 2a Q8's isolation-failure and forecast-stop properties for the gzipped unit files (their `.json` existence
    checks no longer see a published file): a worker that ends non-zero fails the run and publishes nothing; a run
    stopped at 1.5 x the forecast kills its worker, exits capped and publishes nothing."""
    bad = []
    for name, argv, forecast, want in (("isolation failure", ["sh", "-c", "cat >/dev/null; exit 1"], 10.0, "failed"),
                                       ("forecast stop", ["sleep", "30"], 0.4, "capped")):
        sub = tmp_path / name.replace(" ", "_")
        sub.mkdir()
        units, args, out, dl = r1._bound_setup(sub, forecast=forecast)            # r2 ruling 1: a genuine D log
        t0 = time.monotonic()
        with patch.object(dispatch, "worker_argv", lambda roots, argv=argv: argv):
            dispatch._run(args, dispatch._ordered(units), out, [], 0, 0)
        files = sorted(p.name for p in (out / "units").iterdir())
        if r1._exit_status(out) != want or files or time.monotonic() - t0 > 10:
            bad.append(f"{name}: exit {r1._exit_status(out)}, unit files {files}, {time.monotonic() - t0:.1f} s")
    assert not bad, bad


def test_an_open_battery_pause_does_not_spend_the_deadline(tmp_path):
    """A6 item 17 and plan 10, kept through the D7 recheck: a battery pause longer than the limit (1.5 s against 1.0 s,
    probed every 0.05 s, starting after the worker spawned) freezes the worker and is not charged, so the launch
    completes; the ledger charge leaves the pause out, and one pause and one resume are logged."""
    t = {"battery_from": None}

    def power():
        if not r1._Counted.started:
            return True, "synthetic AC"
        now = time.monotonic()
        if t["battery_from"] is None:
            t["battery_from"] = now
        return now - t["battery_from"] > 1.5, "synthetic battery" if now - t["battery_from"] <= 1.5 else "synthetic AC"
    worker = ["sh", "-c", "cat >/dev/null; sleep 0.4; echo done"]
    t0 = time.monotonic()
    with patch.object(dispatch, "_Proc", r1._counted()), patch.object(dispatch, "worker_argv", lambda roots: worker), \
            patch.object(dispatch, "power", power), patch.object(dispatch, "POWER_EVERY", 0.05):
        status, active = dispatch._launch("run", r1._todo(["one"]), 32, 1, 1.0, [], tmp_path, tmp_path / "ledger.jsonl",
                                          lambda u, raw: True)
    wall = time.monotonic() - t0
    rows = dispatch._jsonl(tmp_path / "ledger.jsonl")
    events = [r["event"] for r in dispatch._jsonl(tmp_path / "power.jsonl")]
    assert status == "complete" and wall > 1.5 and rows and rows[-1]["wall_seconds"] < 1.0 and \
        events == ["pause", "resume"] and active.get("one", 9) < 1.0, \
        f"status {status}, wall {wall:.2f} s, ledger {rows}, power events {events}, active {active}"
