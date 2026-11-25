"""Round 32 Phase 2 stage 2a, review round 2: red tests for Sol r2's open findings A3, A4, A5, D1, D2, D4, D6, D7,
the isolation failure and the cumulative disk cap (`notes/decisions/rust_port/round32/p2_stage2a_r2_tests_brief.md`).

Source: `notes/decisions/advisor/round32_p2s2a_code_review_sol_r2.md` (verdict FIX on both stages) and its probes
(`notes/decisions/rust_port/round32/facts/p2s2a_cr_sol2/probe.py`, 15 red, plus the teardown probe
`kill_error_charge`). Each test is named after its probe, quotes the review's required behaviour in its docstring and
asserts it as a property over the probe's example and, where cheap, varied members. Members that pass at the review
head ride inside a red test as guards (they stop a fix that over-refuses); each docstring names its guards. The probe
functions are not called: they write under `notes/`. Each setup is rebuilt here on `tmp_path`.

Data. Round 24 development states (`archive/round24/replay_c2/exits`) and states derived from them; the writer-shaped
capture documents of `tests/test_round32_p2_stage2a.py` (`_capture_docs`); synthetic frames, ledgers, worker outputs
and snapshots. Worker processes are `sh`, `cat` and `sleep`, plus one Python child that raises the isolation
AssertionError. The r1 firewall applies: opening or listing a path under `runs/round32_phase1`, `runs/round32_phase2`
or the Phase 1 result `phase1_result_v2.json.gz` raises.

The genuine D log (`_genuine`). Every test here that reaches scoring builds its D log the way production does, so a
D4 fix cannot turn a test green by refusing a hand-built D log: `round32_p2_dispatch.main(["timing", ...])` times the
full-cap units on the run's own host ledger (workers are `sh` children that sleep, then print a valid worker output),
then `round32_p2_dlog.write_dlog` sets D from that receipt and ledger. D, the forecast and the run limit come from
that D log, never from a constant. This is the fixture contract for every D4-bound test, including the call 3
helper (reading needed 1 in the r2 tests report).

The D4 contract these tests hold (behaviour only; no new field name is asserted):
- `write_dlog` refuses (ValueError) a receipt that does not identify the actual full-cap prepared manifest it was
  given (any changed byte of any row, under the same unit names), the runtime (`round32_p2_dispatch.runtime()`) it
  was timed under, or a completed timing charge on the given host ledger. It refuses before `choose_D` runs. A ledger
  that holds later charges after the timing charge still binds (the charge is located, not assumed last).
- `verify_dlog` refuses a D log whose forecast is not the one its receipt, work-unit count and D give, whose fit
  against the remaining cap fails, whose remaining cap is not the hard cap less the recorded ledger charges, whose
  recorded ledger rows or charged seconds are not those of the recorded ledger bytes, whose embedded allocation's
  work units are not the units given, whose receipt no longer matches its ledger charge, or whose full-cap evidence
  differs after a shrink, even when the digest of the edited field is recomputed.

Seams bound here (as in r1; a fix keeps these names and positional signatures and may add keyword parameters with
defaults): `round32_p2_arms`: `_k4_try`, `pack_pick`, `_ut`, `u_t`, `play_pair`; `round32_p2_policy`: `Arm`, `Stop`,
`step`, `play_horizon`, `face_down`, `hand_decision`, `_evaluates` (wrapped, not replaced); `round32_p2_dispatch`:
`prepare`, `build_units`, `_rr78_facts`, `_Gap`, `input_failure`, `_launch`, `_run`, `main`, `_Proc`, `worker_argv`,
`power`, `POWER_EVERY`, `unit_problems`, `_unit_doc`, `read_unit`, `unit_path`, `verify_dlog`, `choose_D`, `runtime`,
`_jsonl`, `_ordered`; `round32_p2_dlog.write_dlog`.

Run: `~/.cache/jdvenvs/py-rust023/bin/python -m pytest tests/test_round32_p2_stage2a_r2.py --basetemp
jobs/round32_p2_stage2a_r2_tests/tmp` (Linux, at most 4 cores).
"""
from __future__ import annotations

import contextlib
import copy
import gzip
import hashlib
import json
import os
import signal
import sys
import threading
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
import round32_p2_dlog as dlog  # noqa: E402
import round32_p2_map as pm  # noqa: E402
import round32_p2_policy as policy  # noqa: E402
import test_round32_p2_stage2a as cases  # noqa: E402
import test_round32_p2_stage2a_r1 as r1  # noqa: E402  (its autouse firewall is imported with it)
import test_round32_p2_stage2a_r1_extra as extra  # noqa: E402

_firewall = r1._firewall                     # noqa: SLF001  the r1 firewall fixture applies here too
GAP = "reconstruction gap"


def _report(name: str, bad: list, n: int, what: str) -> None:
    assert not bad, f"{name}: {what}: {len(bad)} of {n}; first {bad[:4]}"


def _sha(v) -> str:
    return hashlib.sha256(rc.canon(v).encode()).hexdigest()


# ------------------------------------------------------------------------------------------------ the genuine D log
def _worker_file(tmp: Path, name: str, raw: bytes) -> Path:
    p = tmp / f"{name}.out"
    p.write_bytes(raw)
    return p


def _sh(out_file: Path, sleep: float = 0.0) -> list[str]:
    """A worker that reads its stdin, optionally sleeps, then prints `out_file` (a valid worker output)."""
    return ["sh", "-c", f"cat >/dev/null; sleep {sleep}; cat '{out_file}'"]


def _main(argv: list[str], worker: list[str]) -> int | None:
    if argv[0] in ("timing", "run") and "--campaign" not in argv:      # r3 fix ruling 2 (setup): the campaign pin
        argv = [*argv, *cases._campaign_argv(argv[argv.index("--ledger") + 1])]
    with patch.object(dispatch, "worker_argv", lambda roots, w=worker: list(w)):
        try:
            return dispatch.main(argv)
        except SystemExit as e:
            return e.code


def _genuine(tmp: Path, *, cap: float = 1000.0, sleep: float = 0.3) -> SimpleNamespace:
    """One K2 work unit (copy 1, deal 2, target A8-Boss) prepared from the capture anchor, timed through `main` on the
    run's own ledger, and a D log from `write_dlog`. Returns the paths, the scoring units, D and the run argv."""
    tmp.mkdir(parents=True, exist_ok=True)
    unit = alloc.Unit("K2", 1, 2, "A8-Boss", "loss", 1.0)
    frames = {"K2": alloc.RuleFrames([unit], [], [])}
    allocation = alloc.allocate(frames)
    units = r1._unit_rows(allocation)
    ledger, tout = tmp / "ledger.jsonl", tmp / "TIMING"
    full = tmp / "full_units.json"
    full.write_text(json.dumps(units))
    w32 = _worker_file(tmp, "w32", r1._worker_out(r1.TOKEN, 32))
    _main(["timing", "--units", str(full), "--out", str(tout), "--ledger", str(ledger), "--workers", "1",
           "--cap-seconds", str(cap)], _sh(w32, sleep))
    receipt = json.loads((tout / "timing_receipt.json").read_text())
    assert receipt.get("complete"), f"test construction: the timing launch did not complete ({receipt})"
    dl = dlog.write_dlog(receipt, ledger, allocation, frames=frames, units=units, units_of=None, cap_seconds=cap,
                         workers=1, out=tmp / "dlog.json", units_out=tmp / "scoring.json")
    assert dl.get("D") in dispatch.D_CHOICES, f"test construction: no D ({dl.get('D')}, shortfall {dl.get('shortfall')})"
    scoring = json.loads((tmp / "scoring.json").read_text())
    return SimpleNamespace(tmp=tmp, frames=frames, allocation=allocation, units=units, full=full, ledger=ledger,
                           receipt=receipt, dlog=dl, dlog_path=tmp / "dlog.json", scoring=scoring,
                           scoring_path=tmp / "scoring.json", D=int(dl["D"]), cap=cap)


def _run_argv(g: SimpleNamespace, out: Path, *, disk_cap: int = 10 ** 12) -> list[str]:
    return ["run", "--units", str(g.scoring_path), "--out", str(out), "--ledger", str(g.ledger), "--workers", "1",
            "--cap-seconds", str(g.cap), "--d-log", str(g.dlog_path), "--disk-cap-bytes", str(disk_cap)]


def _run_args(g: SimpleNamespace, out: Path, *, disk_cap: int = 10 ** 12) -> SimpleNamespace:
    (out / "units").mkdir(parents=True, exist_ok=True)
    return SimpleNamespace(mode="run", units=str(g.scoring_path), out=str(out), ledger=str(g.ledger), workers=1,
                           cap_seconds=g.cap, d_log=str(g.dlog_path), deny=[], disk_cap_bytes=disk_cap)


def _spent(g: SimpleNamespace) -> tuple[float, float]:
    rows = dispatch._jsonl(Path(g.ledger))
    return (sum(float(r["wall_seconds"]) for r in rows),
            sum(float(r["wall_seconds"]) for r in rows if r.get("mode") == "run"))


def _exit(out: Path) -> dict:
    p = Path(out) / "exit.json"
    return json.loads(p.read_text()) if p.exists() else {}


def _files(out: Path) -> list[str]:
    d = Path(out) / "units"
    return sorted(p.name for p in d.iterdir()) if d.exists() else []


# ------------------------------------------------------------------------------------------------ A3
def _ace_hand(n: int) -> list[dict]:
    return [{"sort_id": i + 1, "center": "c_base", "base": {"value": "Ace", "suit": "Spades", "id": 14}}
            for i in range(n)]


def _target_game(rule: str, hand: list[dict], info, legal):
    """A synthetic bare game holding K4's Tarot (consumables) or K5's or K9's pack card, a hand of `hand`, the engine
    target counts `info` and an engine check that accepts an action when `legal(action)`."""
    center = {"K4": "c_magician", "K5": "c_magician", "K9": "c_talisman"}[rule]
    card = {"center": center, "sort_id": 7}
    state = {"areas": {"hand": hand, "deck": [], "discard": [], "pack_cards": [card], "consumables": [card]},
             "hands": {"High Card": {"played": 0, "level": 1}}}
    native = SimpleNamespace(consumable_target_info=lambda *_: info)
    return SimpleNamespace(_g=native, to_dict=lambda: state, check=lambda a: None if legal(a) else "refused")


def _select(rule: str, game):
    if rule == "K4":
        return arms._k4_try(policy.Arm(game, k4_sid=7))
    return arms.pack_pick(rule, game)


def test_a3_engine_legal_tuples():
    """A3. Required: "Apply the engine's action check to the eligible visible tuples before applying U_T's frozen
    ranking. Move to the next pack card, skip the pack, or keep K4's Tarot only when there is no legal preferred
    tuple." Probe `engine_legal_tuples`: a hand of equally preferred Aces, a one-card target count, and an engine that
    accepts only the tuple (p,). K4, K5 and K9 each use (p,) for p = 1 (two Aces, the probe) and p = 2 (three Aces).
    Guards: with every tuple legal each selector uses U_T's own top tuple; with no tuple legal K4 keeps the Tarot
    (None) and K5 and K9 skip the pack."""
    bad, n = [], 0
    for rule in ("K4", "K5", "K9"):
        for size, p in ((2, 1), (3, 2)):
            n += 1
            g = _target_game(rule, _ace_hand(size), (1, 1, True), lambda a, p=p: tuple(a.target_indices) == (p,))
            got = getattr(_select(rule, g), "target_indices", None)
            if got is None or tuple(got) != (p,):
                bad.append(f"{rule}, {size} Aces, only ({p},) legal: used {got}")
        n += 1
        g = _target_game(rule, _ace_hand(3), (1, 1, True), lambda a: True)
        top = arms.u_t(g, "consumables" if rule == "K4" else "pack_cards", 0)
        got = getattr(_select(rule, g), "target_indices", None)
        if got is None or tuple(got) != tuple(top):
            bad.append(f"guard {rule}, every tuple legal: used {got}, U_T's top is {top}")
        n += 1
        g = _target_game(rule, _ace_hand(3), (1, 1, True), lambda a: isinstance(a, A.SkipPack))
        a = _select(rule, g)
        if (rule == "K4" and a is not None) or (rule != "K4" and not isinstance(a, A.SkipPack)):
            bad.append(f"guard {rule}, no legal tuple: {a!r}")
    _report("A3", bad, n, "selectors that rank before the engine check")


def test_a3_unknown_target_info():
    """A3. Required: "An unknown fact that can change the action must stop the pair with an unsupported result. Plan
    4.2 and A6 item 22 already settle both properties." Probe `unknown_target_info`: the engine's target-info result
    is unavailable, (None, None, None), for the only eligible card; K4's try raises TypeError. K4, K5 and K9 each stop
    the pair (`Stop("unknown targeting")`), also for a partly unknown result (1, None, True). Guard: a known result
    with a legal tuple selects without stopping."""
    bad, n = [], 0
    for rule in ("K4", "K5", "K9"):
        for info in ((None, None, None), (1, None, True)):
            n += 1
            g = _target_game(rule, _ace_hand(1), info, lambda a: True)
            try:
                got = _select(rule, g)
                bad.append(f"{rule}, target info {info}: selected {got!r} without stopping")
            except policy.Stop as e:
                if str(e) != "unknown targeting":
                    bad.append(f"{rule}, target info {info}: stopped with {e!s}")
            except Exception as e:  # noqa: BLE001
                bad.append(f"{rule}, target info {info}: {type(e).__name__}: {e}")
        n += 1
        g = _target_game(rule, _ace_hand(1), (1, 1, True), lambda a: True)
        try:
            if getattr(_select(rule, g), "target_indices", None) is None:
                bad.append(f"guard {rule}: a known legal tuple was not used")
        except Exception as e:  # noqa: BLE001
            bad.append(f"guard {rule}: {type(e).__name__}: {e}")
    _report("A3", bad, n, "unknown targeting facts that did not stop the pair")


# ------------------------------------------------------------------------------------------------ A4
def _horizon_run(anchor: dict, snapshots: list[dict], *, exact: bool | None = None):
    """Plays `play_horizon` over synthetic snapshots (each `step` moves to the next). Returns (arm, stop reason or None,
    hand policy called)."""
    arm = policy.Arm(SimpleNamespace(to_dict=lambda: snapshots[0], check=lambda _: None))
    with contextlib.ExitStack() as stack:
        stack.enter_context(patch.object(policy, "step", side_effect=lambda *_: snapshots.pop(0)))
        stack.enter_context(patch.object(policy, "face_down", return_value=False))
        if exact is not None:
            stack.enter_context(patch.object(policy.pm, "post_boss", return_value=exact))
        hand = stack.enter_context(patch.object(policy, "hand_decision"))
        try:
            policy.play_horizon(arm, anchor, "round32-p2-A:0")
            stop = None
        except policy.Stop as e:
            stop = str(e)
    return arm, stop, hand.called


def _ox_snapshots(blind: dict) -> list[dict]:
    pre = {"ante": 8, "blind_states": r1.BOSS_ANCHOR["round_resets/blind_states"]}
    return [{"phase": "blind_select", "round_resets": pre},
            {"phase": "selecting_hand", "round_resets": {"ante": 8, "blind_states": {"Boss": "Current"}},
             "game": {"blind_on_deck": "Boss"}, "blind": dict({"key": "bl_ox", "chips": 100}, **blind)},
            {"phase": "game_over"}]


def test_a4_ox_enabled_unknown_after_boss():
    """A4. Required: "A6 item 11 explicitly requires a private-history stop when the Ox's enabled status is unknown,
    even with an exact hand. Check the flag's boolean domain before proceeding." Probe `ox_enabled_unknown_after_boss`:
    the active Ox after SelectBlind has no `disabled` flag and the Boss-derived hand is exact; hand policy runs. With
    the flag absent, None or a string, the arm stops with "private history" before hand policy. Guards: an Ox
    disabled (True) or enabled (False) with an exact hand reaches hand policy without a stop."""
    bad, n = [], 0
    for name, blind in (("flag absent", {}), ("flag None", {"disabled": None}), ("flag 'false'", {"disabled": "false"})):
        n += 1
        _, stop, hand = _horizon_run(r1.BOSS_ANCHOR, _ox_snapshots(blind), exact=True)
        if stop != policy.PRIVATE_HISTORY or hand:
            bad.append(f"{name}: stop {stop!r}, hand policy called {hand}")
    for name, blind in (("guard: disabled", {"disabled": True}), ("guard: enabled, exact hand", {"disabled": False})):
        n += 1
        _, stop, hand = _horizon_run(r1.BOSS_ANCHOR, _ox_snapshots(blind), exact=True)
        if stop is not None or not hand:
            bad.append(f"{name}: stop {stop!r}, hand policy called {hand}")
    _report("A4", bad, n, "Ox states whose unknown enabled status reached hand policy")


def _boss_snapshots(ante: int, slot: str, eval_ante: int) -> tuple[dict, list[dict]]:
    """An anchor whose next blind is A<ante>-<slot>, the blind entered, one hand, and its `round_eval` reading ante
    `eval_ante`; then game over."""
    order = ("Small", "Big", "Boss")
    states = {s: ("Defeated" if order.index(s) < order.index(slot) else
                  "Select" if s == slot else "Upcoming") for s in order}
    anchor = {"round_resets/ante": ante, "round_resets/blind_states": states}
    snaps = [{"phase": "blind_select", "round_resets": {"ante": ante, "blind_states": states}},
             {"phase": "selecting_hand", "round_resets": {"ante": ante, "blind_states": dict(states, **{slot: "Current"})},
              "game": {"blind_on_deck": slot}, "blind": {"key": "bl_hook" if slot == "Boss" else "bl_big",
                                                         "disabled": False, "chips": 100}},
             {"phase": "round_eval", "round_resets": {"ante": eval_ante, "blind_states": dict(states, **{slot: "Defeated"})},
              "game": {"blind_on_deck": slot, "chips": 200}},
             {"phase": "game_over"}, {"phase": "game_over"}]
    return anchor, snaps


def test_a4_boss_eval_engine_contract():
    """A4. Required: "Require the pinned engine's Boss-end increment at evaluation, with the entry slot still bound.
    Keep the cell keyed to the entry ante." and ruling 7: "Bind the entry to an evaluation at ante + 1 on the pinned
    engine. ... Accepting the unchanged ante defeats the final Boss relabel check." Probe `boss_eval_engine_contract`:
    the installed wheel reads ante 6 at the Ante 5 Boss's `round_eval` and ante 9 at the Ante 8 Boss's, and the
    validator also credits a final Boss evaluation that stays at Ante 8. A Boss `round_eval` at the entry ante (Ante 5
    and Ante 8) credits nothing. Guards: at ante + 1 it credits the entry cell (A5-Boss, A8-Boss); a Big blind's
    evaluation at ante + 1 credits nothing; and on the installed wheel, play from development Boss anchors at Antes
    5 and 8 reaches each Boss evaluation at ante + 1 in the Boss slot (the engine contract itself)."""
    bad, n = [], 0
    for ante in (5, 8):
        n += 1
        anchor, snaps = _boss_snapshots(ante, "Boss", ante)
        arm, stop, _ = _horizon_run(anchor, snaps)
        if arm.cleared:
            bad.append(f"A{ante}-Boss evaluated at ante {ante}: credited {arm.cleared} (stop {stop!r})")
        n += 1
        anchor, snaps = _boss_snapshots(ante, "Boss", ante + 1)
        arm, stop, _ = _horizon_run(anchor, snaps)
        if arm.cleared != [f"A{ante}-Boss"]:
            bad.append(f"guard A{ante}-Boss evaluated at ante {ante + 1}: credited {arm.cleared} (stop {stop!r})")
    n += 1
    anchor, snaps = _boss_snapshots(5, "Big", 6)
    arm, _, _ = _horizon_run(anchor, snaps)
    if arm.cleared:
        bad.append(f"guard A5-Big evaluated at ante 6: credited {arm.cleared}")
    cases._need_dev()
    seen = []
    real = policy._evaluates

    def observed(d, cell):
        seen.append((cell, d["round_resets"]["ante"], d["game"]["blind_on_deck"]))
        return real(d, cell)
    with patch.object(policy, "_evaluates", side_effect=observed):
        for ante in (5, 8):
            public = cases._late(cases._pub(364, 8), "Boss", ante)
            desc = cases._desc(cases._ex(364, 8)["visit"], rr78=cases.STOP, cells=[f"A{ante}-Boss"])
            arms.play_pair(public, desc, "A", 2)
    boss = {x for x in seen if x[0] in ("A5-Boss", "A8-Boss")}
    n += 1
    if {x[0] for x in boss} != {"A5-Boss", "A8-Boss"} or \
            not all(cur == int(cell[1]) + 1 and slot == "Boss" for cell, cur, slot in boss):
        bad.append(f"guard engine contract: Boss evaluations seen {sorted(boss)}")
    _report("A4", bad, n, "Boss evaluations credited against the engine contract")


# ------------------------------------------------------------------------------------------------ A5
_RR = {"sell_sid": None, "buy_sid": None}


def _routes() -> tuple[dict, list, list]:
    public, base = r1._prepared(["A8-Boss"])
    assert dispatch._in_scope(public) and base["kind"] == "a" and base["first_action"]["type"] == "NextRound", \
        "test construction: the capture anchor is not an in-scope kind (a) exit"
    nr, reroll = dict(dispatch.NR), cases._action("Reroll")
    valid = [("kind (a) exit, recorded decision at 0", dict(base, rr78=dict(_RR, rerolls=0, next="reroll"))),
             ("kind (b), recorded decision at its count", dict(base, kind="b", first_action=nr,
                                                               rr78=dict(_RR, rerolls=1, next="stop:floor"))),
             ("kind (c), AO and NextRound", dict(base, kind="c", first_action=nr, rr78=None)),
             ("kind (a) non-exit, no RR78 facts", dict(base, first_action=reroll, rr78=None))]
    invalid = [("kind (b) whose first action is Reroll", dict(base, kind="b", first_action=reroll,
                                                              rr78=dict(_RR, rerolls=1, next="stop:floor"))),
               ("in-scope kind (a) exit with no recorded RR78", dict(base, rr78=None)),
               ("kind (b) at count 0", dict(base, kind="b", first_action=nr, rr78=dict(_RR, rerolls=0, next="reroll"))),
               ("kind (b) with no recorded decision", dict(base, kind="b", first_action=nr, rr78=None)),
               ("in-scope kind (a) exit at count 1", dict(base, rr78=dict(_RR, rerolls=1, next="stop:floor"))),
               ("kind (c) with RR78 facts", dict(base, kind="c", first_action=nr, rr78=dict(_RR, rerolls=0,
                                                                                             next="reroll"))),
               ("kind (c) whose first action is Reroll", dict(base, kind="c", first_action=reroll, rr78=None)),
               ("kind (a) non-exit with RR78 facts", dict(base, first_action=reroll,
                                                          rr78=dict(_RR, rerolls=0, next="reroll")))]
    return public, valid, invalid


def test_a5_rr_route_binding(tmp_path):
    """A5. Required: "Validate these route relationships before stdin and at the production arm entry. A kind (b)
    route uses the joined decision at its captured count. An in-scope kind (a) exit uses its joined decision at 0.
    Kind (c) goes directly to AO and NextRound. A kind (a) non-exit carries no RR78 facts." Probe `rr_route_binding`:
    the worker allowlist admits a kind (b) descriptor whose first action is Reroll, and an in-scope kind (a) exit with
    no recorded RR78 decision. On the in-scope capture anchor, each of eight route-breaking descriptors is refused by
    `input_failure` (the dispatcher's check before stdin, which the worker repeats) and raises ValueError at
    `play_pair` (the production arm entry, ValueError or the map's `Malformed`, itself a ValueError); `_launch` spawns
    no worker for the probe's kind (b) case. Guards: the four valid routes pass `input_failure`, reach `play_pair`'s
    rebuild (stubbed to run the map's descriptor check, then refuse) without ValueError, and the
    kind (a) exit's launch reaches a spawn. Out-of-scope exits are left out (reading needed)."""
    public, valid, invalid = _routes()
    bad, n = [], 0

    def rebuild_stub(pub, desc, seed):
        pm.check_descriptor(desc)                            # the map's own schema check runs as in `rebuild`
        raise pm.Unsupported("stub: stop after the entry check")

    def entry(desc):
        with patch.object(arms.pm, "rebuild", side_effect=rebuild_stub):
            try:
                arms.play_pair(copy.deepcopy(public), copy.deepcopy(desc), "A", 0)
                return None
            except ValueError as e:
                return str(e)
    for name, desc in invalid:
        n += 2
        if dispatch.input_failure(public, desc) is None:
            bad.append(f"before stdin: {name} admitted")
        if entry(desc) is None:
            bad.append(f"arm entry: {name} admitted")
    for name, desc in valid:
        n += 2
        if (why := dispatch.input_failure(public, desc)) is not None:
            bad.append(f"guard before stdin: {name} refused ({why})")
        if (why := entry(desc)) is not None:
            bad.append(f"guard arm entry: {name} raised {why}")

    def launch(desc):
        spawned = []

        def spawn(u, argv, payload):
            spawned.append(u["unit"])
            raise RuntimeError("stub: stop at the spawn")
        with patch.object(dispatch, "_Proc", side_effect=spawn):
            try:
                dispatch._launch("run", [{"unit": "route", "public": public, "descriptor": desc}], 32, 1, 10.0, [],
                                 tmp_path, tmp_path / "ledger.jsonl", lambda *_: True)
            except (ValueError, RuntimeError, OSError):
                pass
        return spawned
    n += 2
    if launch(invalid[0][1]):
        bad.append(f"_launch spawned a worker for: {invalid[0][0]}")
    if not launch(valid[0][1]):
        bad.append(f"guard _launch: no spawn for {valid[0][0]}")
    _report("A5", bad, n, "route relationships admitted")


# ------------------------------------------------------------------------------------------------ D1
def _row_of(docs: dict, row_id: int) -> dict:
    return next(r for r in docs["records"]["decisions"] if r.get("row") == row_id)


def test_d1_m2_required_fields():
    """D1. Required: "Require the public document's own identity. Match the selected row's RR78 metadata, including
    scripted exclusions and `rr_next` where recorded. Check the required full helper shape and bind the final trade's
    two chosen IDs for any anchor using the firing." Probe `m2_required_fields`: the dispatcher accepts a public
    document with no copy field, contradictory scripted exclusions, a helper missing its card-selection field, and a
    count-0 replay from a firing whose terminal trade disagrees with the archived chosen pair. Each is a
    "reconstruction gap" at `prepare` (the exit anchor): the public document without its copy or its deal; scripted
    exclusions whose next, rule, k, outcome or firing differ from the row's evaluation; a helper without `card_sids`,
    `cards` or `entity_sid`. For a trade firing whose final chosen sell or buy ID differs from the trade legs, every
    anchor sharing the firing (`_rr78_facts` at count 0, 1 and 2) is a gap. Guards: the clean anchor, scripted
    exclusions that match, and the clean trade firing at every count (its rows' scripted exclusions set to match the
    trade evaluation) are accepted."""
    docs, row, firing, rule, first = r1._capture_case()
    ev0 = firing["evals"][0]
    match = {"rule": "RR78", "firing": firing["key"], "k": 0, "outcome": ev0["outcome"], "next": ev0["next"]}
    edits = [("public document without copy", lambda d: d["public"].pop("copy")),
             ("public document without deal", lambda d: d["public"].pop("deal"))]
    for field, value in (("next", "stop:floor"), ("rule", "RR77"), ("k", 1), ("outcome", "swap"),
                         ("firing", firing["key"] + "0")):
        edits.append((f"scripted exclusions with another {field}",
                      lambda d, f=field, v=value: _row_of(d, row["row"]).update(
                          scripted_exclusions=dict(match, **{f: v}))))
    for key in ("card_sids", "cards", "entity_sid"):
        edits.append((f"helper without {key}", lambda d, k=key: d["records"]["rr_firings"][0]["helpers"][0].pop(k)))
    bad, n = [], 0
    for name, edit in [("guard: clean", lambda d: None),
                       ("guard: matching scripted exclusions",
                        lambda d: _row_of(d, row["row"]).update(scripted_exclusions=dict(match)))] + edits:
        n += 1
        d = copy.deepcopy(docs)
        edit(d)
        got = dispatch.prepare(rule, d, first, "pass")
        if name.startswith("guard"):
            if not got["ok"]:
                bad.append(f"{name}: refused ({got['reason']}: {got.get('detail')})")
        elif got["ok"] or got["reason"] != GAP:
            bad.append(f"{name}: ok {got['ok']}, reason {got['reason']!r}")
    td, _, legs = extra._trade_docs()
    tf = td["records"]["rr_firings"][0]
    rows = [_row_of(td, e["decision_row"]) for e in tf["evals"]]
    for k, (e, r) in enumerate(zip(tf["evals"], rows)):       # `_trade_docs` leaves the last row's stop:floor record
        r["scripted_exclusions"] = {"rule": "RR78", "firing": tf["key"], "k": k, "outcome": e["outcome"],
                                    "next": e["next"]}
    for k, r in enumerate(rows):
        n += 1
        try:
            dispatch._rr78_facts(copy.deepcopy(td), r)
        except dispatch._Gap as e:
            bad.append(f"guard: clean trade firing at count {k}: gap {e}")
    for which in ("sell_sid", "buy_sid"):
        for k, r in enumerate(rows):
            n += 1
            d = copy.deepcopy(td)
            d["records"]["rr_firings"][0]["evals"][-1]["eval"][which] += 1
            try:
                dispatch._rr78_facts(d, r)
                bad.append(f"final chosen {which} differs from its trade leg: count {k} accepted")
            except dispatch._Gap:
                pass
    _report("D1", bad, n, "M2 fields accepted")


# ------------------------------------------------------------------------------------------------ D2
def test_d2_malformed_capture_part():
    """D2. Required: "Emit the refused allocation row even if the document or decision collection has the wrong shape.
    Read firing metadata only from a verified row or leave it absent." Probe `malformed_capture_part`: a list for the
    records document crashes `build_units` after its refusal. For a records document that is a list, a string, or a
    dict whose decision collection is an integer or a dict, `build_units` returns the one refused row
    ("reconstruction gap", public, descriptor and firing None) with the work unit's identity. A well-shaped game whose
    join fails (the anchor row's public digest altered) gives a refused row with no firing metadata. Guard: the clean
    game gives an ok row whose firing is the verified row's."""
    allocation = r1._one_unit_allocation()
    [w] = dispatch.work_units(allocation)
    base, _, _, _ = copy.deepcopy(r1._capture_cached())
    _, row, _, rule, first = r1._capture_case()
    game = (int(base["records"]["copy"]), int(base["records"]["deal"]))
    clean = cases._relabel(base, game, (w["copy"], w["deal"]))
    shaped = {"records list": dict(clean, records=[1]), "records string": dict(clean, records="x"),
              "decisions an integer": dict(clean, records=dict(clean["records"], decisions=7)),
              "decisions a dict": dict(clean, records=dict(clean["records"], decisions={"0": 1}))}
    broken = copy.deepcopy(clean)
    _row_of(broken, row["row"])["public_sha256"] = "0" * 64
    bad, n = [], 0
    for name, docs in list(shaped.items()) + [("join fails", broken), ("guard: clean", clean)]:
        n += 1
        with patch.object(dispatch.rules, "evaluate", wraps=dispatch.rules.evaluate):
            try:
                rows = dispatch.build_units(allocation, lambda *_, d=docs: copy.deepcopy(d), lambda *_: list(first),
                                            "pass")
            except Exception as e:  # noqa: BLE001
                bad.append(f"{name}: {type(e).__name__}: {e}")
                continue
        if len(rows) != 1 or [rows[0].get(k) for k in ("rule", "copy", "deal", "hash")] != \
                [w["rule"], w["copy"], w["deal"], w["hash"]]:
            bad.append(f"{name}: {len(rows)} rows, or not the work unit's identity")
            continue
        r = rows[0]
        if name.startswith("guard"):
            want = _row_of(clean, row["row"]).get("rr_firing")
            if rule == w["rule"] and r["ok"] and r.get("firing") != want:
                bad.append(f"{name}: firing {r.get('firing')!r}, the verified row's is {want!r}")
            continue
        if r["ok"] or r["reason"] != GAP or r["public"] is not None or r["descriptor"] is not None or \
                r.get("firing") is not None:
            bad.append(f"{name}: ok {r['ok']}, reason {r['reason']!r}, firing {r.get('firing')!r}")
    _report("D2", bad, n, "malformed capture parts without one clean refused row")


# ------------------------------------------------------------------------------------------------ D4
def _write(g: SimpleNamespace, receipt, ledger=None, units=None, name: str = "again"):
    return dlog.write_dlog(receipt, ledger or g.ledger, g.allocation, frames=g.frames, units=units or g.units,
                           units_of=None, cap_seconds=g.cap, workers=1, out=g.tmp / f"{name}.json",
                           units_out=g.tmp / f"{name}.units.json")


def _refuses_write(g, receipt, **kw) -> str | None:
    """None when `write_dlog` refused with ValueError (and `choose_D` never ran); else what happened."""
    with patch.object(dispatch, "choose_D", wraps=dispatch.choose_D) as chosen:
        try:
            got = _write(g, receipt, **kw)
        except ValueError:
            return "choose_D ran before the refusal" if chosen.called else None
    return f"accepted (D {got.get('D')})"


def test_d4_stale_timing_manifest(tmp_path):
    """D4. Required: "Have the receipt identify the actual full-cap prepared manifest, exact ordered timing list,
    runtime, and the specific completed launch charge on the host ledger. Require those bindings before D selection."
    Probe `stale_timing_manifest`: after timing one manifest, the cash in a timed input changes without changing its
    unit name and the writer accepts it. With a genuine receipt, `write_dlog` refuses (ValueError, before `choose_D`)
    the full-cap units with a timed row's public cash changed, its descriptor visit changed, or its target cells
    changed, all under the same unit names, and a runtime other than the one timed. Guards: the unchanged inputs are
    accepted again."""
    g = _genuine(tmp_path / "g")
    bad, n = [], 1
    try:
        _write(g, g.receipt, name="guard")
    except ValueError as e:
        bad.append(f"guard: unchanged inputs refused ({e})")

    def unit_edit(f):
        u = copy.deepcopy(g.units)
        f(u[0])
        return u
    for name, units in (("public cash", unit_edit(lambda u: u["public"].update({"game/dollars": u["public"]["game/dollars"] + 1}))),
                        ("descriptor visit", unit_edit(lambda u: u["descriptor"].update(visit=u["descriptor"]["visit"] + 1))),
                        ("descriptor cells", unit_edit(lambda u: u["descriptor"].update(cells=["A8-Big", "A8-Boss"])))):
        n += 1
        if (why := _refuses_write(g, g.receipt, units=units, name=f"m-{n}")) is not None:
            bad.append(f"timed {name} changed under the same unit name: {why}")
    n += 1
    real = dispatch.runtime()
    with patch.object(dispatch, "runtime", return_value=dict(real, python=real["python"] + " (rebuilt)")):
        if (why := _refuses_write(g, g.receipt, name="runtime")) is not None:
            bad.append(f"another runtime than the one timed: {why}")
    _report("D4", bad, n, "receipts that verified against another manifest or runtime")


def test_d4_dlog_unbound_budget(tmp_path):
    """D4. Required: "Have the receipt identify ... the specific completed launch charge on the host ledger. Require
    those bindings before D selection." Probe `dlog_unbound_budget`: a receipt with no matching timing charge
    authorizes scoring. `write_dlog` refuses (ValueError, before `choose_D`): a well-formed hand-built receipt on an
    empty ledger (the probe); the genuine receipt with its ledger emptied, with its charge row's seconds changed, or
    with the charge row's mode changed to run. Guards: the genuine receipt on its ledger is accepted, also after a
    later real run on the same ledger added its charge."""
    g = _genuine(tmp_path / "g")
    rows = dispatch._jsonl(g.ledger)
    assert len(rows) == 1 and rows[0].get("mode") == "timing", f"test construction: ledger {rows}"

    def ledger(name, new_rows):
        p = g.tmp / f"{name}.ledger.jsonl"
        p.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in new_rows))
        return p
    bad, n = [], 0
    empty = ledger("empty", [])
    for name, receipt, led in (
            ("hand-built receipt on an empty ledger", r1._receipt([g.units[0]["unit"]], wall=10.0), empty),
            ("genuine receipt, ledger emptied", g.receipt, empty),
            ("genuine receipt, charge seconds changed", g.receipt,
             ledger("seconds", [dict(rows[0], wall_seconds=float(rows[0]["wall_seconds"]) * 2)])),
            ("genuine receipt, charge mode run", g.receipt, ledger("mode", [dict(rows[0], mode="run")]))):
        n += 1
        if (why := _refuses_write(g, receipt, ledger=led, name=f"u-{n}")) is not None:
            bad.append(f"{name}: {why}")
    n += 1
    try:
        _write(g, g.receipt, name="guard")
    except ValueError as e:
        bad.append(f"guard: the genuine receipt on its ledger refused ({e})")
    n += 1
    _main(_run_argv(g, g.tmp / "OUT-later"), _sh(_worker_file(g.tmp, "wD", r1._worker_out(r1.TOKEN, g.D))))
    assert len(dispatch._jsonl(g.ledger)) == 2, "test construction: the later run left no charge"
    try:
        _write(g, g.receipt, name="guard-later")
    except ValueError as e:
        bad.append(f"guard: a later run charge on the ledger made the receipt refused ({e})")
    _report("D4", bad, n, "timing receipts that authorized D without their charge")


def _verifies(dl: dict, units: list, args) -> str | None:
    try:
        dispatch.verify_dlog(dl, units, args)
    except ValueError as e:
        return str(e)
    return None


def test_d4_dlog_forecast_change(tmp_path):
    """D4. Required: "At scoring, verify the ledger snapshot's recorded rows and seconds against its bytes. Verify the
    forecast and fit against the receipt, work-unit count, selected D and remaining budget. Check allocation-to-
    manifest identity ... Changing a receipt, forecast, allocation or remaining cap must not authorize an initial
    launch merely because a new digest can be computed for one field." Probe `dlog_forecast_change`: the verifier
    accepts the forecast multiplied by 100. On a genuine D log, `verify_dlog` refuses: the forecast times 100 or 0.5;
    the remaining cap times 100 or less 1 s; the ledger snapshot's charged seconds or row count changed; the receipt's
    wall seconds doubled with its digest recomputed; another allocation (one more unit) with its digest recomputed;
    and through `main`, a run under the forecast-edited D log spawns no worker. Guards: the genuine D log verifies,
    also after a later run charge is appended to the ledger. A smaller D than the largest that fits, with a
    self-consistent forecast, is left out (reading needed). The later charge comes from a real run on the ledger."""
    g = _genuine(tmp_path / "g")
    args = _run_args(g, g.tmp / "OUT")
    bad, n = [], 1
    if (why := _verifies(g.dlog, g.scoring, args)) is not None:
        bad.append(f"guard: the genuine D log refused ({why})")
    two = alloc.allocate({"K2": alloc.RuleFrames([alloc.Unit("K2", 1, 2, "A8-Boss", "loss", 1.0),
                                                  alloc.Unit("K2", 1, 3, "A8-Boss", "loss", 1.0)], [], [])})
    adoc = {"log": two.log, "weights": two.weights}
    led = g.dlog["ledger"]
    wall2 = dict(g.receipt, wall_seconds=g.receipt["wall_seconds"] * 2)
    edits = [("forecast x 100", dict(g.dlog, forecast_seconds=g.dlog["forecast_seconds"] * 100)),
             ("forecast x 0.5", dict(g.dlog, forecast_seconds=g.dlog["forecast_seconds"] * 0.5)),
             ("remaining cap x 100", dict(g.dlog, remaining_cap_seconds=g.dlog["remaining_cap_seconds"] * 100)),
             ("remaining cap less 1 s", dict(g.dlog, remaining_cap_seconds=g.dlog["remaining_cap_seconds"] - 1)),
             ("ledger charged seconds changed", dict(g.dlog, ledger=dict(led, charged_seconds=led["charged_seconds"] + 5))),
             ("ledger row count changed", dict(g.dlog, ledger=dict(led, rows=led["rows"] + 1))),
             ("receipt wall doubled, digest recomputed", dict(g.dlog, receipt=wall2, receipt_sha256=_sha(wall2))),
             ("another allocation, digest recomputed", dict(g.dlog, allocation=adoc, allocation_sha256=_sha(adoc)))]
    for name, dl in edits:
        n += 1
        if _verifies(dl, g.scoring, args) is None:
            bad.append(f"{name}: verified")
    n += 1
    edited = g.tmp / "dlog-forecast.json"
    edited.write_text(json.dumps(edits[0][1]))
    spawned = []
    w = _worker_file(g.tmp, "wD", r1._worker_out(r1.TOKEN, g.D))

    def stub(u, argv, payload):
        spawned.append(u["unit"])
        raise RuntimeError("stub: stop at the spawn")
    with patch.object(dispatch, "_Proc", side_effect=stub):
        try:
            _main(["run", "--units", str(g.scoring_path), "--out", str(g.tmp / "OUT-edited"), "--ledger",
                   str(g.ledger), "--workers", "1", "--cap-seconds", str(g.cap), "--d-log", str(edited)], _sh(w))
        except RuntimeError:
            pass
    if spawned:
        bad.append("a run under the forecast-edited D log spawned a worker")
    n += 1
    _main(_run_argv(g, g.tmp / "OUT-later"), _sh(w))
    assert len(dispatch._jsonl(g.ledger)) >= 2, "test construction: the later run left no charge"
    if (why := _verifies(g.dlog, g.scoring, args)) is not None:
        bad.append(f"guard: a later run charge made the genuine D log refused ({why})")
    _report("D4", bad, n, "D log edits that verified")


def test_d4_dlog_forecast_change_after_shrink(tmp_path):
    """D4. Required: "Check allocation-to-manifest identity and preserve the full-cap evidence through shrink." and
    A6 item 18: "After a shrink, run `prepare` on each newly selected anchor before dispatch. Keep the receipt and
    timing list fixed." A genuine timing of 20 of 200 full-cap work units (4 workers, 0.1 s each) under a hard cap of
    4 s forces a shrink. `verify_dlog` refuses the shrunk D log with its full-cap evidence (`timing_units_sha256`)
    replaced by the scoring units' digest, and with the receipt's units replaced by the first scoring units (receipt
    digest recomputed). Guards: the shrunk D log verifies; its receipt is the timing receipt unchanged."""
    root = tmp_path / "s"
    root.mkdir()
    frames = {"K2": alloc.RuleFrames([alloc.Unit("K2", 1 + i % 3, 960000 + i, "A8-Boss", "loss", 1.0)
                                      for i in range(200)], [], [])}
    allocation = alloc.allocate(frames)
    units = r1._unit_rows(allocation)
    full, ledger, tout = root / "full.json", root / "ledger.jsonl", root / "TIMING"
    full.write_text(json.dumps(units))
    w32 = _worker_file(root, "w32", r1._worker_out(r1.TOKEN, 32))
    _main(["timing", "--units", str(full), "--out", str(tout), "--ledger", str(ledger), "--workers", "4",
           "--cap-seconds", "4.0"], _sh(w32, 0.1))
    receipt = json.loads((tout / "timing_receipt.json").read_text())
    assert receipt.get("complete") and len(receipt["units"]) == 20, f"test construction: receipt {receipt}"
    dl = dlog.write_dlog(receipt, ledger, allocation, frames=frames, units=units,
                         units_of=lambda a: r1._unit_rows(a), cap_seconds=4.0, workers=4, out=root / "dlog.json",
                         units_out=root / "scoring.json")
    scoring = json.loads((root / "scoring.json").read_text())
    assert dl.get("D") == 32 and dl.get("loss_cap", 600) < 600 and len(scoring) < len(units), \
        f"test construction: no shrink (D {dl.get('D')}, caps {dl.get('loss_cap')}, {len(scoring)} units)"
    args = SimpleNamespace(mode="run", units=None, out=str(root / "OUT"), ledger=str(ledger), workers=4,
                           cap_seconds=4.0, d_log=str(root / "dlog.json"), deny=[], disk_cap_bytes=10 ** 12)
    bad, n = [], 2
    if (why := _verifies(dl, scoring, args)) is not None:
        bad.append(f"guard: the shrunk D log refused ({why})")
    if dl.get("receipt") != receipt:
        bad.append("guard: the shrunk D log's receipt is not the timing receipt")
    other = dict(receipt, units=[u["unit"] for u in scoring if u["ok"]][:20])
    other["active_seconds"] = {u: receipt["sum_active_seconds"] / len(other["units"]) for u in other["units"]}
    for name, edited in (("full-cap evidence replaced by the scoring units' digest",
                          dict(dl, timing_units_sha256=_sha(scoring))),
                         ("receipt units replaced by scoring units, digest recomputed",
                          dict(dl, receipt=other, receipt_sha256=_sha(other)))):
        n += 1
        if _verifies(edited, scoring, args) is None:
            bad.append(f"{name}: verified")
    _report("D4", bad, n, "shrunk D logs that lost their full-cap evidence")


# ------------------------------------------------------------------------------------------------ D6
def _complete_doc(u: dict, D: int) -> dict:
    """A stored unit at D from `r1._worker_out` (every pair and arm field, an unsupported pair at draw 4), with draw 1
    of bank B replaced by what `play_pair` emits when the control stopped (a rule's treatment never started) and draw
    2 of bank A by a map refusal (no start hash, no trace)."""
    doc = dispatch._unit_doc(u, json.loads(r1._worker_out(u["descriptor"]["token"], D)), D)
    cells = u["descriptor"]["cells"]
    unsup = {c: {"outcome": "unsupported", "reason": "private history", "save": False} for c in cells}
    flags = dict.fromkeys(arms.FLAG_KEYS, False)
    if D > 1:
        rec = doc["pairs"]["B"][1]
        rec.update(status="unsupported", reason="private history", cash_diff=None)
        rec["control"]["results"] = copy.deepcopy(unsup)
        rec["treatment"] = {"start_hash": rec["control"]["start_hash"], "trace": [], "results": copy.deepcopy(unsup),
                            "exit_cash": None, "flags": dict(flags), "hand_decisions": 0, "adapter_rr78": False}
    if D > 2:
        rec = doc["pairs"]["A"][2]
        refusal = {c: {"outcome": "unsupported", "reason": "map refusal", "save": False} for c in cells}
        rec.update(status="unsupported", reason="map refusal", cash_diff=None)
        for side in ("control", "treatment"):
            rec[side] = {"start_hash": None, "trace": [], "results": copy.deepcopy(refusal), "exit_cash": None,
                         "flags": dict(flags), "hand_decisions": 0, "adapter_rr78": False}
    return doc


def _d6_members(cells: list[str]) -> list[tuple[str, object]]:
    one = cells[0]
    return [
        ("all allocated cells absent (every arm)", ("all", lambda a: a.update(results={}))),
        ("a target payload None (every arm)", ("all", lambda a: a["results"].update({one: None}))),
        ("flags absent (every arm)", ("all", lambda a: a.pop("flags"))),
        ("flags absent (B3 control only)", ("one", lambda a: a.pop("flags"))),
        ("one requested cell absent (every arm)", ("all", lambda a: a["results"].pop(cells[-1]))),
        ("outcome outside its domain (B3 control)", ("one", lambda a: a["results"][one].update(outcome="won"))),
        ("save not a boolean (B3 control)", ("one", lambda a: a["results"][one].update(save="yes"))),
        ("reason key absent (B3 control)", ("one", lambda a: a["results"][one].pop("reason"))),
        ("a flag absent (B3 control)", ("one", lambda a: a["flags"].pop("bones_save"))),
        ("exit_cash absent (B3 control)", ("one", lambda a: a.pop("exit_cash"))),
        ("hand_decisions absent (B3 control)", ("one", lambda a: a.pop("hand_decisions"))),
        ("adapter_rr78 absent (B3 control)", ("one", lambda a: a.pop("adapter_rr78"))),
        ("pair cash_diff absent (B3)", ("pair", lambda p: p.pop("cash_diff"))),
        ("pair reason absent (B3)", ("pair", lambda p: p.pop("reason"))),
    ]


def _apply(doc: dict, how: str, f) -> dict:
    d = copy.deepcopy(doc)
    if how == "all":
        for b in dispatch.BANKS:
            for rec in d["pairs"][b]:
                for side in ("control", "treatment"):
                    f(rec[side])
    elif how == "one":
        f(d["pairs"]["B"][3]["control"])
    else:
        f(d["pairs"]["B"][3])
    return d


def test_d6_incomplete_gzip_unit(tmp_path):
    """D6. Required: "Require the exact requested cell set per arm and bank draw, validate each outcome, reason and save
    record, and require the pair and arm fields needed for the readout. Apply that validation on both publication and
    resume." Probe `incomplete_gzip_unit`: the validator accepts an empty result map, a null cell record and missing
    arm flags. For a unit requesting two cells at D = 6, `unit_problems` (read back through gzip and `read_unit`)
    refuses each of 14 incomplete members, every arm or one draw of one bank. Through `_run` under a genuine D log, a
    worker output missing one arm's flags in one draw is not published (and the run is not complete), and a planted
    unit file missing them is not inherited on resume (the unit is launched again). Guards: the complete unit,
    including an unsupported pair, a never-started treatment and a map refusal, has no problems; the complete output
    is published and inherited."""
    u = copy.deepcopy(r1._unit_rows(r1._one_unit_allocation())[0])
    u["descriptor"]["cells"] = ["A8-Big", "A8-Boss"]
    D = 6
    doc = _complete_doc(u, D)
    for b in dispatch.BANKS:
        for rec in doc["pairs"][b]:
            for side in ("control", "treatment"):
                rec[side]["results"].setdefault("A8-Big", dict(rec[side]["results"]["A8-Boss"]))
    bad, n = [], 1

    def problems(d, name):
        p = tmp_path / f"{name}.json.gz"
        p.write_bytes(gzip.compress(json.dumps(d).encode()))
        return dispatch.unit_problems(dispatch.read_unit(p), u, D)
    if (why := problems(doc, "complete")):
        bad.append(f"guard: the complete unit has problems {why[:3]}")
    for i, (name, (how, f)) in enumerate(_d6_members(u["descriptor"]["cells"])):
        n += 1
        if not problems(_apply(doc, how, f), f"m{i}"):
            bad.append(f"{name}: no problem found")

    g = _genuine(tmp_path / "g")
    gu = g.scoring[0]
    good = r1._worker_out(gu["descriptor"]["token"], g.D)
    broken = json.loads(good)
    broken["pairs"]["B"][1]["control"].pop("flags")
    for name, data, publish in (("guard: complete output", good, True),
                                ("one arm's flags absent in one draw", json.dumps(broken).encode(), False)):
        n += 1
        out = g.tmp / f"OUT-{publish}"
        args = _run_args(g, out)
        with patch.object(dispatch, "_launch", r1._FakeLaunch(raw_of=lambda _u, data=data: data)):
            dispatch._run(args, dispatch._ordered(copy.deepcopy(g.scoring)), out, [], *_spent(g))
        got = dispatch.unit_path(out, gu["unit"]).exists()
        if publish and (not got or _exit(out).get("status") != "complete"):
            bad.append(f"{name}: published {got}, exit {_exit(out)}")
        if not publish and (got or _exit(out).get("status") == "complete"):
            bad.append(f"publication: {name}: published {got}, exit {_exit(out).get('status')}")
    out = g.tmp / "OUT-True"
    path = dispatch.unit_path(out, gu["unit"])
    stored = dispatch.read_unit(path) if path.exists() else None
    for name, edit, relaunch in (("guard: the complete file", lambda d: None, False),
                                 ("one arm's flags absent in one draw", lambda d: d["pairs"]["B"][1]["control"].pop("flags"),
                                  True)):
        n += 1
        if stored is None:
            bad.append(f"resume: {name}: no published file to resume from")
            continue
        d = copy.deepcopy(stored)
        edit(d)
        path.write_bytes(gzip.compress(json.dumps(d, sort_keys=True, separators=(",", ":")).encode(), mtime=0))
        fake = r1._FakeLaunch()
        with patch.object(dispatch, "_launch", fake):
            dispatch._run(_run_args(g, out), dispatch._ordered(copy.deepcopy(g.scoring)), out, [], *_spent(g))
        if bool(fake.calls) != relaunch:
            bad.append(f"resume: {name}: launched {fake.calls}")
    _report("D6", bad, n, "incomplete stored units accepted")


# ------------------------------------------------------------------------------------------------ D7
def _double(u, start: float, length: float, *, kill=None):
    return SimpleNamespace(unit=u, t0=start, paused=0.0, ended=lambda: start + length, kill=kill or (lambda: None),
                           signal=lambda sig: None,
                           p=SimpleNamespace(poll=lambda: 0, pid=1, returncode=0, wait=lambda *a, **k: 0),
                           thread=SimpleNamespace(join=lambda *a, **k: None), box={"out": b"ok"})


def test_d7_spawn_after_serialization_deadline(tmp_path):
    """D7. Required: "Recheck right before process creation after preparation, and keep enforcement active while power
    probes or output processing can block." Probe `spawn_after_serialization_deadline`: encoding the second unit's
    payload advances the clock past the 0.5 s limit, and the second worker is still spawned. With one worker slot and
    two units, no worker is created at a time when the launch has already run for its limit since the first spawn:
    the clock advancing 1 s while the second payload is encoded, or while its worker argv is built. Guard: without a
    delay both units are spawned."""
    bad, n = [], 0
    dumps = dispatch.json.dumps
    for name in ("payload encoding", "worker argv", "guard: no delay"):
        n += 1
        clock, started, argv_calls = [0.0], [], [0]
        real_argv = dispatch.worker_argv

        def serialize(obj, *a, **kw):
            if name == "payload encoding" and isinstance(obj, dict) and \
                    obj.get("descriptor", {}).get("token") == "u-000000000000000000000001":
                clock[0] += 1.0
            return dumps(obj, *a, **kw)

        def argv(roots):
            argv_calls[0] += 1
            if name == "worker argv" and argv_calls[0] == 2:
                clock[0] += 1.0
            return real_argv(roots)

        def spawn(u, argv_, payload):
            started.append(clock[0])
            return _double(u, clock[0], 0.005)
        with patch.object(dispatch, "_Proc", side_effect=spawn), patch.object(dispatch.json, "dumps", serialize), \
                patch.object(dispatch, "worker_argv", argv), \
                patch.object(dispatch.time, "monotonic", lambda: clock[0]), \
                patch.object(dispatch.time, "sleep", lambda t: clock.__setitem__(0, clock[0] + t)):
            dispatch._launch("run", r1._todo(["one", "two"]), 32, 1, 0.5, [], tmp_path, tmp_path / f"l{n}.jsonl",
                             lambda *_: True)
        if name.startswith("guard"):
            if len(started) != 2:
                bad.append(f"{name}: spawned at {started}")
        elif not started or any(s - started[0] >= 0.5 for s in started):
            bad.append(f"{name}: spawned at {started} against a 0.5 s limit")
    _report("D7", bad, n, "spawns past the deadline")


def test_d7_first_worker_after_battery(tmp_path):
    """D7. Required: "Subtract only the overlap of a pause with the measured interval, for both ledger and worker
    time." Probe `first_worker_after_battery`: a battery pause wholly before the first spawn (0.4 s) is subtracted from
    the launch charge, which becomes negative. For pauses of 0.4 s and 1.3 s before the first spawn, the launch
    charge and the worker's active seconds are the worker's 0.05 s."""
    bad, n = [], 0
    for pause in (0.4, 1.3):
        n += 1
        clock = [0.0]
        out = tmp_path / f"p{pause}"
        out.mkdir()
        with patch.object(dispatch, "_Proc", side_effect=lambda u, a, p: _double(u, clock[0], 0.05)), \
                patch.object(dispatch, "POWER_EVERY", 0.01), \
                patch.object(dispatch, "power", side_effect=lambda: (clock[0] >= pause, "synthetic power")), \
                patch.object(dispatch.time, "monotonic", lambda: clock[0]), \
                patch.object(dispatch.time, "sleep", lambda t: clock.__setitem__(0, clock[0] + t)):
            dispatch._launch("timing", r1._todo(["one"]), 32, 1, 10.0, [], out, out / "ledger.jsonl", lambda *_: True)
        led = dispatch._jsonl(out / "ledger.jsonl")
        rows = [r for r in dispatch._jsonl(out / "workers.jsonl") if r.get("unit") == "one"]
        if len(led) != 1 or abs(float(led[0]["wall_seconds"]) - 0.05) > 1e-9:
            bad.append(f"pause {pause} s before the first spawn: ledger {led}")
        if not rows or abs(float(rows[-1]["active_seconds"]) - 0.05) > 1e-9:
            bad.append(f"pause {pause} s before the first spawn: worker rows {rows}")
    _report("D7", bad, n, "pauses outside the measured interval subtracted")


def test_d7_kill_error_charge(tmp_path):
    """D7. Required: "Attempt cleanup for all workers and guarantee failed launch accounting and handler restoration
    on that path. Use one pinned host ledger for all launches." Teardown probe `kill_error_charge`: one teardown call
    fails, which skips the charge and the SIGTERM handler restore. Two workers in flight when the cap stops the
    launch; the first worker's kill raises OSError. The second worker is still killed, the ledger holds the launch's
    charge with status "failed", and the SIGTERM handler is the one installed before the launch (raising from
    `_launch` is allowed)."""
    clock, killed = [0.0], []

    def bad_kill():
        killed.append("one")
        raise OSError("synthetic teardown error")

    def spawn(u, argv, payload):
        w = _double(u, clock[0], 0.0, kill=bad_kill if u["unit"] == "one" else (lambda: killed.append(u["unit"])))
        w.p = SimpleNamespace(poll=lambda: None, pid=1, returncode=None, wait=lambda *a, **k: 0)
        w.ended = lambda: clock[0]
        return w

    def mine(*_):
        return None
    original = signal.getsignal(signal.SIGTERM)
    ledger = tmp_path / "ledger.jsonl"
    try:
        signal.signal(signal.SIGTERM, mine)
        with patch.object(dispatch, "_Proc", side_effect=spawn), \
                patch.object(dispatch.time, "monotonic", lambda: clock[0]), \
                patch.object(dispatch.time, "sleep", lambda t: clock.__setitem__(0, clock[0] + t)):
            try:
                dispatch._launch("run", r1._todo(["one", "two"]), 32, 2, 0.01, [], tmp_path, ledger, lambda *_: True)
            except Exception:  # noqa: BLE001
                pass
        restored = signal.getsignal(signal.SIGTERM) is mine
    finally:
        signal.signal(signal.SIGTERM, original)
    rows = dispatch._jsonl(ledger)
    assert "two" in killed and restored and rows and rows[-1].get("status") == "failed", \
        f"D7: killed {killed}, handler restored {restored}, ledger {rows}"


# ------------------------------------------------------------------------------------------------ isolation
_ISOLATION = [sys.executable, "-c", "import sys; sys.stdin.buffer.read(); "
              "raise AssertionError('isolation_state changed around the control continuation')"]


def test_isolation_failure_then_resume(tmp_path):
    """Isolation failure. Required: "Preserve a specific fatal isolation disposition, refuse further Phase 2 work under
    that pass, and carry the failure reason into the exit marker. An interrupted attempt can resume. An isolation
    assertion stops Phase 2 under A6 item 20 and plan section 10." Probe `isolation_failure_then_resume`: after a
    worker's isolation AssertionError fails the first launch, a second launch under the same binding dispatches
    again. Under a genuine D log, through `main`: the failed launch's exit marker names the isolation failure; a
    second run on the same OUT with a healthy worker spawns nothing, publishes nothing, does not exit complete and
    still names the isolation failure. Guard: on another OUT, an attempt interrupted by SIGTERM 0.5 s into a worker that
    sleeps 60 s resumes with a healthy worker and completes. Whether a new OUT on the same ledger is also barred,
    and whether a non-isolation crash bars resume, are left out (reading needed)."""
    g = _genuine(tmp_path / "g")
    out = g.tmp / "OUT"
    healthy = _sh(_worker_file(g.tmp, "wD", r1._worker_out(r1.TOKEN, g.D)))
    bad, n = [], 4

    def names_isolation(marker: dict) -> bool:
        text = json.dumps(marker)
        for p in (str(tmp_path), os.path.realpath(tmp_path)):
            text = text.replace(p, "").replace(json.dumps(p)[1:-1], "")
        return "isolation" in text
    _main(_run_argv(g, out), _ISOLATION)
    first = _exit(out)
    if first.get("status") != "failed" or not names_isolation(first):
        bad.append(f"the failed launch's exit marker does not name the isolation failure: {first}")
    spawned = []
    real = dispatch._Proc

    def counted(u, argv, payload):
        spawned.append(u["unit"])
        return real(u, argv, payload)
    with patch.object(dispatch, "_Proc", side_effect=counted):
        _main(_run_argv(g, out), healthy)
    second = _exit(out)
    if spawned or _files(out):
        bad.append(f"a run after the isolation failure spawned {spawned}, unit files {_files(out)}")
    if second.get("status") == "complete" or not names_isolation(second):
        bad.append(f"the exit marker after the refused run: {second}")
    g2 = _genuine(tmp_path / "g2", cap=1000.0)
    out2 = g2.tmp / "OUT"
    slow = ["sh", "-c", "cat >/dev/null; exec sleep 60"]
    mine, timers = signal.getsignal(signal.SIGTERM), []

    def spawn_then_term(u, argv, payload):
        w = real(u, argv, payload)                          # `_launch` has installed its SIGTERM handler by now
        timers.append(threading.Timer(0.5, os.kill, (os.getpid(), signal.SIGTERM)))
        timers[-1].start()
        return w
    try:
        signal.signal(signal.SIGTERM, lambda *_: None)          # a stray signal cannot reach pytest's default
        with patch.object(dispatch, "_Proc", side_effect=spawn_then_term):
            _main(_run_argv(g2, out2), slow)
    finally:
        for t in timers:
            t.cancel()
        signal.signal(signal.SIGTERM, mine)
    status1 = _exit(out2).get("status")
    _main(_run_argv(g2, out2), _sh(_worker_file(g2.tmp, "wD2", r1._worker_out(r1.TOKEN, g2.D))))
    if status1 != "interrupted" or _exit(out2).get("status") != "complete" or not _files(out2):
        bad.append(f"guard: an interrupted attempt ({status1}) did not resume to complete: {_exit(out2)}")
    _report("isolation", bad, n, "isolation failures that did not stop Phase 2")


# ------------------------------------------------------------------------------------------------ disk
def _tree_bytes(root: Path) -> int:
    return sum(p.stat().st_size for p in Path(root).rglob("*") if p.is_file())


def test_disk_counted_across_outputs(tmp_path):
    """Cumulative disk cap. Required: "Budget for existing campaign outputs and new artifacts, including temporary
    publishes and diagnostics. Keep prior output paths in the host accounting or use an equivalent verified inventory.
    Check remaining headroom before launch and publishing." (plan section 9: the cap is cumulative per machine). Probe
    `disk_counted_across_outputs`: a prior OUT on the same host ledger holds the entire cap, and scoring in a new OUT
    still launches and publishes. Here a real run under a genuine D log publishes a large unit into a prior OUT on the
    host ledger. A second run of the same units into a new OUT, through `main`, with `--disk-cap-bytes` equal to the
    prior OUT's size spawns no worker and publishes nothing; with the cap at the prior OUT's size plus half a unit file
    it publishes nothing and does not exit complete. Guard: with the cap at everything under the test folder plus two
    unit files, it publishes."""
    g = _genuine(tmp_path / "g")
    big = os.urandom(6000).hex()
    worker = _sh(_worker_file(g.tmp, "wbig", r1._worker_out(r1.TOKEN, g.D, big=big)))
    prior = g.tmp / "OUT-prior"
    _main(_run_argv(g, prior), worker)
    assert _exit(prior).get("status") == "complete" and _files(prior), f"test construction: prior run {_exit(prior)}"
    unit_size = dispatch.unit_path(prior, g.scoring[0]["unit"]).stat().st_size
    used = _tree_bytes(prior)
    bad, n = [], 0
    real = dispatch._Proc
    for name, cap, publish in (("cap at the prior OUT's size", used, False),
                               ("cap at the prior OUT's size plus half a unit", used + unit_size // 2, False),
                               ("guard: cap above everything plus two units", None, True)):
        n += 1
        out = g.tmp / f"OUT-{n}"
        if cap is None:
            cap = _tree_bytes(g.tmp) + 2 * unit_size
        spawned = []

        def counted(u, argv, payload):
            spawned.append(u["unit"])
            return real(u, argv, payload)
        with patch.object(dispatch, "_Proc", side_effect=counted):
            _main(_run_argv(g, out, disk_cap=cap), worker)
        files = [f for f in _files(out) if f.endswith(".json.gz")]
        if publish and (not files or _exit(out).get("status") != "complete"):
            bad.append(f"{name}: files {files}, exit {_exit(out).get('status')}")
        if not publish and (files or _exit(out).get("status") == "complete" or (cap == used and spawned)):
            bad.append(f"{name}: spawned {spawned}, files {files}, exit {_exit(out).get('status')}")
    _report("disk", bad, n, "outputs not counted against the cumulative cap")
