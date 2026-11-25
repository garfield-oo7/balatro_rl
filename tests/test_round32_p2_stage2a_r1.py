"""Round 32 Phase 2 stage 2a, review round 1: red tests for Sol r1's findings A1-A5 and D1-D7 and the coordinator's
storage ruling (`notes/decisions/rust_port/round32/p2_stage2a_r1_tests_brief.md`).

Source: `notes/decisions/advisor/round32_p2s2a_code_review_sol_r1.md` (verdict FIX on both stages) and its probes
(`notes/decisions/rust_port/round32/facts/p2s2a_cr_sol1/probe.py`). Each test is named after its probe, quotes the
review's required behaviour in its docstring, and asserts that behaviour as a property over the probe's example and,
where cheap, varied members. A member that already passes at the review head rides inside a red test as a guard (it
stops a fix that over-refuses); each test's docstring names its guards.

A fix child makes these green without editing them. The probe functions are not called: they write state under
`notes/.../p2s2a_cr_sol1/`. Each setup is rebuilt here on `tmp_path`.

Data. Round 24 development states (`archive/round24/replay_c2/exits`) and states derived from them; the writer-shaped
capture documents of `tests/test_round32_p2_stage2a.py` (`_capture_docs`); synthetic frames, receipts, ledgers, worker
outputs and snapshots. During every test, opening or listing a path under `runs/round32_phase1`, `runs/round32_phase2`
or the Phase 1 result `phase1_result_v2.json.gz` raises.

Seams bound here (the probes use them; a fix keeps these names and positional signatures, and may add keyword
parameters with defaults):
- `round32_p2_arms`: `play_pair(public, descriptor, bank, draw)`; `_qualifying(arm, dr, rule_arm)`;
  `_play(arm, dr, public, rule_arm)`; `_Draw(built, bank, draw)`; `_k4_try(arm)`; `_ut(game, area, e)`; `_candidate`;
  `_exit` (patched out where the probe patches them).
- `round32_p2_policy`: `Arm(game, ...)`, `Stop`, `step`, `play_horizon(arm, public, draw_seed, first_hand=None)`,
  `face_down`, `hand_decision`, `run_s32`.
- `round32_p2_dispatch`: `prepare(rule, docs, first, gate)`; `build_units(allocation, docs_of, first_of, gate)`;
  `_anchor`; `checker.scorable`; `rules.evaluate`; `check_receipt(receipt, workers)`;
  `choose_D(receipt, remaining_cap, workers, frames)`; `_launch(mode, todo, D, workers, limit, roots, out, ledger,
  on_done) -> (status, active)`; `_run(args, units, out, roots, spent, spent_run)`; `_ordered`; `_Proc(unit, argv,
  payload)` (the real class, subclassed to count spawns); `worker_argv(roots)`; `_append(path, row)`;
  `implementation()`; `main(argv)`. `args` carries every CLI attribute (`_args`).

The bound D log (D4, D6 and the storage tests). `_run` scores only under a D log bound to its inputs. This file
hand-builds one (`_bound_dlog`) to the DLOG spec in `tests/test_round32_p2_writers.py`'s header, so these tests do not
depend on the unbuilt writer. `_run` refuses, spawning nothing, a D log that lacks the provenance keys or whose
receipt, units or allocation digests differ from its contents or inputs.

Storage (coordinator ruling under the review's "Stored output and disk", no amendment):
- `OUT/units/<unit>.json.gz`: gzipped JSON {"unit", "token", "rule", "copy", "deal", "hash", "units", "D",
  "pairs": {"A": [RECORD] * D, "B": [RECORD] * D}}, published atomically.
- RECORD = {"bank", "draw", "status", "reason", "cash_diff", "control": ARM_RECORD, "treatment": ARM_RECORD}: the
  worker's PAIR (`round32_p2_arms.play_pair`; its per-pair "token" may be dropped) with its bank and draw. ARM_RECORD
  is the worker's ARM with every key kept ("results" per cell with outcome, reason and Mr. Bones save; "exit_cash";
  the five "flags"; "hand_decisions"; "adapter_rr78"), except that "start_hash" and "trace" (ordered actions,
  fields and step hashes) are kept for draws 0-3 of each bank only; for later draws both are absent or None. The
  sample is fixed and does not depend on outcomes.
- Resume validation reads the same format the writer writes.
- `--disk-cap-bytes N` (`args.disk_cap_bytes`): before launch and at each publish, the cumulative size of OUT is
  checked against N; a launch past it does not start, and a publish past it is not written.

Run: `~/.cache/jdvenvs/py-rust023/bin/python -m pytest tests/test_round32_p2_stage2a_r1.py --basetemp
jobs/round32_p2_stage2a_r1_tests/tmp` (Linux, at most 4 cores).
"""
from __future__ import annotations

import copy
import functools
import gzip
import hashlib
import json
import math
import os
import signal
import socket
import sys
import time
from fractions import Fraction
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
import test_round32_p2_stage2a as cases  # noqa: E402

GAP = "reconstruction gap"

# ------------------------------------------------------------------------------------------------ firewall
FORBIDDEN = (os.path.join("runs", "round32_phase1"), os.path.join("runs", "round32_phase2"), "phase1_result_v2.json")
_GUARD = {"on": False}


def _audit(event, args):
    if not _GUARD["on"] or event not in ("open", "os.listdir", "os.scandir") or not args:
        return
    p = args[0]
    if not isinstance(p, (str, bytes, os.PathLike)):
        return
    s = os.fsdecode(p)
    if any(f in s for f in FORBIDDEN):
        raise PermissionError(f"stage 2a r1 firewall: a test opened the Phase 1 or Phase 2 path {s}")


sys.addaudithook(_audit)


@pytest.fixture(autouse=True)
def _firewall():
    _GUARD["on"] = True
    try:
        yield
    finally:
        _GUARD["on"] = False


def _report(name: str, bad: list, n: int, what: str) -> None:
    assert not bad, f"{name}: {what}: {len(bad)} of {n}; first {bad[:4]}"


# ------------------------------------------------------------------------------------------------ shared builders
@functools.lru_cache(maxsize=None)
def _capture_cached():
    return cases._capture_docs()


def _capture_case():
    """(docs, row, firing, rule, first) for the writer-shaped kind (a) exit row of `_capture_docs`, with the positive
    control that `prepare` accepts it as built."""
    cases._need_dev()
    docs, _, _, _ = copy.deepcopy(_capture_cached())
    firing = docs["records"]["rr_firings"][0]
    row = docs["records"]["decisions"][firing["evals"][0]["decision_row"]]
    rule = cases._selecting_rule(docs, row)
    first = cases._first(row)
    assert rule, "test construction: no roster rule selects at the exit row"
    base = dispatch.prepare(rule, copy.deepcopy(docs), first, "pass")
    assert base["ok"], f"test construction: prepare refused the clean anchor ({base['reason']})"
    return docs, row, firing, rule, first


TOKEN = "u-" + "5a" * 12


@functools.lru_cache(maxsize=None)
def _prepared_cached():
    docs, _, _, rule, first = _capture_case()
    p = dispatch.prepare(rule, docs, first, "pass")
    return p["public"], p["descriptor"]


def _prepared(cells, token: str = TOKEN) -> tuple[dict, dict]:
    """A real worker input: `prepare`'s public part and descriptor for the capture anchor, with `cells` and `token`."""
    public, desc = copy.deepcopy(_prepared_cached())
    desc["cells"], desc["token"] = list(cells), token
    return public, desc


def _sha(v) -> str:
    return hashlib.sha256(rc.canon(v).encode()).hexdigest()


def _one_unit_allocation():
    unit = alloc.Unit("K2", 1, 2, "A8-Boss", "loss", 1.0)
    return alloc.allocate({"K2": alloc.RuleFrames([unit], [], [])})


def _unit_rows(allocation, token: str = TOKEN) -> list[dict]:
    rows = []
    for w in dispatch.work_units(allocation):
        cells = sorted({k.split(":")[4] for k in w["units"]}, key=alloc.cell_order)
        public, desc = _prepared(cells, token)
        rows.append({"unit": f"{w['rule']}-{w['hash'][:16]}", "rule": w["rule"], "hash": w["hash"], "copy": w["copy"],
                     "deal": w["deal"], "firing": None, "units": w["units"], "ok": True, "reason": None,
                     "public": public, "descriptor": desc})
    return rows


def _receipt(names: list[str], *, wall: float = 10.0, workers: int = 1) -> dict:
    per = {u: wall / len(names) for u in names}
    return {"complete": True, "D": 32, "banks": ["A", "B"], "workers": workers, "host": socket.gethostname(),
            "units": list(names), "active_seconds": per, "sum_active_seconds": sum(per.values()),
            "wall_seconds": wall, "implementation": dispatch.implementation()}


def _bound_dlog(units: list[dict], allocation, receipt: dict, ledger: Path, *, D: int = 32, forecast: float = 10.0,
                remaining: float = 20.0, cap_seconds: float = 20.0, workers: int = 1) -> dict:
    """A D log bound to its inputs, to the DLOG spec of `tests/test_round32_p2_writers.py`."""
    led = Path(ledger)
    data = led.read_bytes() if led.exists() else b""
    rows = [json.loads(x) for x in data.decode().splitlines() if x.strip()]
    ordered = dispatch._ordered(copy.deepcopy(units))
    adoc = {"log": allocation.log, "weights": allocation.weights}
    return {"D": D, "loss_cap": allocation.loss_cap, "clear_cap": allocation.clear_cap, "work_units": len(ordered),
            "forecast_seconds": forecast, "shortfall": False, "workers": workers, "host": socket.gethostname(),
            "remaining_cap_seconds": remaining, "cap_seconds": cap_seconds,
            "receipt": receipt, "receipt_sha256": _sha(receipt),
            "allocation": adoc, "allocation_sha256": _sha(adoc),
            "timing_units_sha256": _sha(ordered), "units_sha256": _sha(ordered),
            "order": [u["unit"] for u in ordered],
            "zero_strata": [s for s in allocation.log["strata"] if s["n"] == 0],
            "ledger": {"path": str(led.resolve()), "rows": len(rows), "bytes": len(data),
                       "sha256": hashlib.sha256(data).hexdigest(),
                       "charged_seconds": sum(float(r["wall_seconds"]) for r in rows)},
            "implementation": dispatch.implementation()}


def _args(out: Path, dlog: Path, ledger: Path, units_file: Path | None = None, *, workers: int = 1,
          cap: float = 20.0, disk_cap: int = 10 ** 12) -> SimpleNamespace:
    return SimpleNamespace(mode="run", units=str(units_file) if units_file else None, out=str(out),
                           ledger=str(ledger), workers=workers, cap_seconds=cap, d_log=str(dlog), deny=[],
                           disk_cap_bytes=disk_cap)


def _bound_setup(tmp: Path, *, token: str = TOKEN, forecast: float | None = None):
    """(units, args, out, dlog doc) for one ok K2 unit under a genuine D log at D = 32 (stage 2a r2 ruling 1): an
    exact-wall timing launch on the run's own ledger (`cases._exact_timing`), then `round32_p2_dlog.write_dlog`. The
    timing charges 7.5 s of a 20 s hard cap (forecast 7.5 s, 12.5 s remaining), or `forecast` s of a 3 x `forecast`
    hard cap (2 x `forecast` remaining, so 1.5 x the forecast binds first)."""
    import round32_p2_dlog as dlog_mod
    tmp.mkdir(parents=True, exist_ok=True)
    frames = {"K2": alloc.RuleFrames([alloc.Unit("K2", 1, 2, "A8-Boss", "loss", 1.0)], [], [])}
    allocation = alloc.allocate(frames)
    units = _unit_rows(allocation, token)
    ledger = tmp / "ledger.jsonl"
    wall, remaining = (7.5, 12.5) if forecast is None else (float(forecast), 2.0 * float(forecast))
    receipt = cases._exact_timing(units, ledger, tmp / "TIMING", wall=wall)
    dpath = tmp / "dlog.json"
    dlog = dlog_mod.write_dlog(receipt, ledger, allocation, frames=frames, units=units, units_of=None,
                               cap_seconds=wall + remaining, workers=1, out=dpath, units_out=tmp / "scoring.json")
    assert dlog.get("D") == 32, f"test construction: the genuine D log chose D {dlog.get('D')}"
    out = tmp / "OUT"
    (out / "units").mkdir(parents=True, exist_ok=True)
    return units, _args(out, dpath, ledger, cap=wall + remaining), out, dlog


def _on_done_of(args, kwargs):
    if callable(kwargs.get("on_done")):
        return kwargs["on_done"]
    return next(a for a in args[2:] if callable(a))


class _FakeLaunch:
    """Stands in for `_launch`: records each call's todo; optionally publishes `raw_of(unit)` through on_done."""

    def __init__(self, raw_of=None, status="interrupted"):
        self.calls, self.raw_of, self.status = [], raw_of, status

    def __call__(self, mode, todo, *args, **kwargs):
        self.calls.append([u["unit"] for u in todo])
        if self.raw_of is None:
            return self.status, {}
        on_done = _on_done_of((mode, todo, *args), kwargs)
        ok = all(on_done(u, self.raw_of(u)) for u in todo)
        return ("complete" if ok else "failed"), {}


def _arm_out(draw: int, *, big: str = "") -> dict:
    # Stage 2a r3 fix ruling 1 (setup only): a valid D6 record, as the r3 probe's `complete_worker` makes it: a save
    # only on a cleared cell (bones_save follows it) and refused_recorded the OR of the two refusal flags.
    save = draw % 5 == 1 and draw % 3 != 0
    return {"start_hash": f"s{draw}", "trace": [{"action": "NextRound", "fields": {}, "hash": f"h{draw}{big}"}],
            "results": {"A8-Boss": {"outcome": "cleared" if draw % 3 else "not_cleared", "reason": None,
                                    "save": save}},
            "exit_cash": 10 + draw, "flags": {"refused_recorded": draw % 7 == 2 or draw % 11 == 3,
                                              "refused_rr78": draw % 7 == 2,
                                              "refused_first_action": draw % 11 == 3, "face_down": draw % 2 == 0,
                                              "bones_save": save},
            "hand_decisions": draw, "adapter_rr78": False}


def _worker_out(token: str, D: int, *, big: str = "") -> bytes:
    pairs = {}
    for b in ("A", "B"):
        pairs[b] = []
        for i in range(D):
            unsupported = i % 9 == 4
            c, t = _arm_out(i, big=big if i < 4 else ""), _arm_out(i + 1, big=big if i < 4 else "")
            if unsupported:
                for arm in (c, t):
                    arm["results"] = {"A8-Boss": {"outcome": "unsupported", "reason": "private history",
                                                  "save": False}}
            pairs[b].append({"token": token, "status": "unsupported" if unsupported else "ok",
                             "reason": "private history" if unsupported else None,
                             "cash_diff": None if unsupported else t["exit_cash"] - c["exit_cash"],
                             "control": c, "treatment": t})
    return json.dumps({"token": token, "pairs": pairs}).encode()


def _unit_paths(out: Path, name: str) -> list[Path]:
    return [out / "units" / f"{name}.json.gz", out / "units" / f"{name}.json"]


def _published(out: Path, name: str) -> Path | None:
    """The unit file the dispatcher published (gzip or plain), whichever exists."""
    return next((p for p in _unit_paths(out, name) if p.exists()), None)


def _load(p: Path) -> dict:
    raw = p.read_bytes()
    return json.loads(gzip.decompress(raw) if p.suffix == ".gz" else raw)


def _store(p: Path, doc) -> None:
    raw = json.dumps(doc).encode()
    p.write_bytes(gzip.compress(raw) if p.suffix == ".gz" else raw)


def _exit_status(out: Path) -> str | None:
    p = Path(out) / "exit.json"
    return json.loads(p.read_text()).get("status") if p.exists() else None


# ------------------------------------------------------------------------------------------------ A1
def test_a1_pair_stop():
    """A1 (A6 item 7, A5). Required: "Once an unsupported condition is established, stop acting on either arm and mark
    all requested in-horizon cells missing." For a K4 pair (`_credit_case`), the control meets an unsupported
    condition, once in its qualifying visit (the probe) and once in P32; the treatment must not start, the pair is
    unsupported with the control's reason, and every requested cell of both arms is unsupported. Guards: the pair
    status, reason and cells (already right at the head)."""
    cases._need_dev()
    bad, n = [], 0
    for name, where, reason in (("control stops in its qualifying visit", "qualifying", "private history"),
                                ("control stops in P32", "horizon", "blind progression")):
        public, desc = cases._credit_case(4, rule="K4")
        visited, horizon_calls = [], []

        def qualify(arm, dr, rule_arm, where=where, visited=visited):
            visited.append(rule_arm)
            if where == "qualifying" and not rule_arm:
                raise policy.Stop("private history")

        def horizon(*a, where=where, horizon_calls=horizon_calls, **k):
            horizon_calls.append(1)
            if where == "horizon" and len(horizon_calls) == 1:
                raise policy.Stop("blind progression")

        with patch.object(arms, "_qualifying", side_effect=qualify), \
                patch.object(policy, "play_horizon", side_effect=horizon):
            got = arms.play_pair(public, desc, "A", 0)
        n += 1
        if visited != [False]:
            bad.append(f"{name}: an arm started after the control's stop (rule_arm per qualifying call: {visited})")
        if got.get("status") != "unsupported" or got.get("reason") != reason:
            bad.append(f"{name}: pair {got.get('status')!r} {got.get('reason')!r}, want unsupported {reason!r}")
        for side in ("control", "treatment"):
            res = (got.get(side) or {}).get("results") or {}
            if sorted(res) != sorted(desc["cells"]) or any(r.get("outcome") != "unsupported" for r in res.values()):
                bad.append(f"{name}: {side} cells not all unsupported: {res}")
    _report("A1", bad, n, "non-null pairs that kept acting after the first unsupported condition")


# ------------------------------------------------------------------------------------------------ A2
def _qualify(public: dict, desc: dict):
    built = cases._rebuild(public, desc, "A", 0)
    arm = policy.Arm(built.game)
    with patch.object(arms, "_candidate"), patch.object(arms, "_exit"), patch.object(policy, "run_s32"):
        arms._qualifying(arm, arms._Draw(built, "A", 0), True)
    return built, arm


def test_a2_zero_debit():
    """A2 (A6 item 19). Required: "Replay a legal action with no debit on legality alone. For a known positive debit,
    compare the current price with current cash and apply the A4 item 1 skip and flag on refusal." The treatment's
    recorded first decision is a Reroll at the Credit Card anchor (`_credit_case`, the K4 candidate patched out):
    a free reroll at cash -1 (the probe) is replayed and not flagged. Guards: a $5 reroll at cash $2 (legal under
    Credit Card) is skipped and flagged; a reroll whose cost equals cash is replayed."""
    cases._need_dev()
    bad, n = [], 0
    public, desc = cases._credit_case(4, free=1, rule="K4")
    public["game/dollars"] = -1
    built = cases._rebuild(public, desc, "A", 0)
    assert built.game.check(A.Reroll()) is None, "test construction: the free reroll is not legal at cash -1"
    _, arm = _qualify(public, desc)
    n += 1
    if [s["action"] for s in arm.trace] != ["Reroll"] or arm.refused_first:
        bad.append(f"free reroll at cash -1: trace {[s['action'] for s in arm.trace]}, flagged {arm.refused_first}")
    public, desc = cases._credit_case(4, rule="K4")
    cost = int(cases._rebuild(public, desc, "A", 0).game.to_dict()["current_round"]["reroll_cost"])
    for name, cash, replay in (("debit above cash", cost - 3, False), ("debit equal to cash", cost, True)):
        p = copy.deepcopy(public)
        p["game/dollars"] = cash
        g = cases._rebuild(p, desc, "A", 0).game
        assert g.check(A.Reroll()) is None, f"test construction: {name}: the reroll is not engine-legal"
        _, arm = _qualify(p, desc)
        n += 1
        got = [s["action"] for s in arm.trace]
        if replay and (got != ["Reroll"] or arm.refused_first):
            bad.append(f"{name} (${cost} at ${cash}): trace {got}, flagged {arm.refused_first}; want replayed")
        if not replay and (got or not arm.refused_first):
            bad.append(f"{name} (${cost} at ${cash}): trace {got}, flagged {arm.refused_first}; want skipped, flagged")
    _report("A2", bad, n, "treatment replays of the recorded first decision against A6 item 19")


def test_a2_missing_price():
    """A2 (A6 item 19). Required: "An unknown required price or action fact makes the pair missing." The treatment's
    state lacks the fact its recorded first decision needs: the reroll cost (the probe), the free-reroll count, or
    the shelf price of a recorded BuyCard. The arm stops (the pair is missing), takes no step, and raises nothing."""
    cases._need_dev()
    public, desc = cases._credit_case(4, rule="K4")
    buy = dict(desc, first_action=cases._action("BuyCard", 990020))     # the shelf Tarot: legal at $4, a free slot

    def no_price(s):
        for c in s["areas"]["shop_jokers"]:
            c["costs"].pop("cost", None)
    members = [("reroll cost unknown", desc, lambda s: s["current_round"].pop("reroll_cost")),
               ("free-reroll count unknown", desc, lambda s: s["current_round"].pop("free_rerolls")),
               ("recorded BuyCard price unknown", buy, no_price)]
    bad, n = [], 0
    for name, d, mutate in members:
        built = cases._rebuild(public, d, "A", 0)
        live = built.game
        state = live.to_dict()
        mutate(state)

        def no_step(*_):
            raise AssertionError("stepped although a required price was unknown")
        arm = policy.Arm(SimpleNamespace(to_dict=lambda state=state: state, check=live.check, step=no_step,
                                         state_hash=live.state_hash, clone=live.clone))
        n += 1
        try:
            with patch.object(arms, "_candidate"), patch.object(arms, "_exit"), patch.object(policy, "run_s32"), \
                    patch.object(policy, "play_horizon"):
                arms._play(arm, arms._Draw(built, "A", 0), public, True)
        except Exception as e:  # noqa: BLE001
            bad.append(f"{name}: raised {type(e).__name__}: {e}")
            continue
        if arm.stop is None or arm.trace:
            bad.append(f"{name}: stop {arm.stop!r}, trace {[s['action'] for s in arm.trace]}; want a missing pair")
    _report("A2", bad, n, "unknown required facts that did not make the pair missing")


# ------------------------------------------------------------------------------------------------ A3
def test_a3_k4_known_illegal():
    """A3 (plan 4.2, 4.3; A1; A6 items 9, 22). Required: "Rank only legal visible choices. When no legal preferred
    tuple exists, K4 keeps the card and P32 continues. ... Unknown facts that can change the action still stop the
    pair." At K4's one try, the engine refuses the use (the probe's simulated refusal at the use boundary): for a
    targeted tuple and for an untargeted use, `_k4_try` keeps the Tarot (returns None) and raises no Stop. Guards: an
    accepted use is returned; unknown targeting stops with "unknown targeting"."""
    bad, n = [], 0
    for name, tup, refusal, want in (
            ("targeted use refused by the engine", rules.Tuple_("tuple", (0,)), "known illegal", None),
            ("untargeted use refused by the engine", rules.Tuple_("untargeted", ()), "known illegal", None),
            ("targeted use accepted", rules.Tuple_("tuple", (0,)), None, "UseConsumable"),
            ("unknown targeting", rules.Tuple_("unknown", ()), None, "unknown targeting")):
        game = SimpleNamespace(to_dict=lambda: {"areas": {"consumables": [{"sort_id": 7}]}},
                               check=lambda action, refusal=refusal: refusal)
        arm = policy.Arm(game, k4_sid=7)
        n += 1
        try:
            with patch.object(arms, "_ut", return_value=tup):
                got = arms._k4_try(arm)
        except policy.Stop as e:
            if str(e.args[0]) != want:
                bad.append(f"{name}: stopped the pair ({e.args[0]})")
            continue
        if want == "unknown targeting":
            bad.append(f"{name}: no stop, returned {got!r}")
        elif (type(got).__name__ if got is not None else None) != want:
            bad.append(f"{name}: returned {got!r}, want {want}")
    _report("A3", bad, n, "K4 tries that stopped on a known-unavailable use or kept a legal one")


# ------------------------------------------------------------------------------------------------ A4
BOSS_ANCHOR = {"round_resets/ante": 8,
               "round_resets/blind_states": {"Small": "Defeated", "Big": "Defeated", "Boss": "Select"}}


def _entered(ante: int, slot: str, key: str) -> dict:
    states = {"Small": "Defeated", "Big": "Defeated", "Boss": "Select"}
    states[slot] = "Current"
    return {"phase": "selecting_hand", "round_resets": {"ante": ante, "blind_states": states},
            "game": {"blind_on_deck": slot, "chips": 0}, "blind": {"key": key, "disabled": False, "chips": 100,
                                                                   "boss": slot == "Boss"}}


def _evaluated(entered: dict) -> dict:
    out = copy.deepcopy(entered)
    out["phase"] = "round_eval"
    if entered["game"]["blind_on_deck"] == "Boss":     # stage 2a r2 (Sol r2 call 7): the pinned engine reads ante + 1
        out["round_resets"]["ante"] += 1
    out["game"]["chips"] = 100
    return out


def test_a4_blind_relabel():
    """A4 (A6 item 21). Required: "Verify the settled ante and selected slot after SelectBlind against the expected
    horizon cell. Check that the result belongs to that entry before assigning a clear." The horizon is the Ante 8
    Boss; the pre-select progression says Boss. When SelectBlind settles on the Big blind (the probe) or on Ante 7's
    Boss, the arm stops with "blind progression" and credits nothing. Guard: a settled Ante 8 Boss is credited."""
    pre = {"phase": "blind_select", "round_resets": {"ante": 8,
                                                     "blind_states": BOSS_ANCHOR["round_resets/blind_states"]}}
    bad, n = [], 0
    for name, entered, credit in (("settles on the Big blind", _entered(8, "Big", "bl_big"), False),
                                  ("settles on Ante 7's Boss", _entered(7, "Boss", "bl_hook"), False),
                                  ("settles on the Ante 8 Boss", _entered(8, "Boss", "bl_hook"), True)):
        snapshots = [copy.deepcopy(pre), entered, _evaluated(entered)]
        arm = policy.Arm(SimpleNamespace(to_dict=lambda s=snapshots: s[0], check=lambda action: None))
        n += 1
        stop = None
        with patch.object(policy, "step", side_effect=lambda *a, s=snapshots: s.pop(0)), \
                patch.object(policy, "face_down", return_value=False), patch.object(policy, "hand_decision"):
            try:
                policy.play_horizon(arm, BOSS_ANCHOR, "round32-p2-A:0")
            except policy.Stop as e:
                stop = str(e.args[0])
        if credit and (stop is not None or arm.cleared != ["A8-Boss"]):
            bad.append(f"{name}: stop {stop!r}, cleared {arm.cleared}; want A8-Boss credited")
        if not credit and (stop != "blind progression" or arm.cleared):
            bad.append(f"{name}: stop {stop!r}, cleared {arm.cleared}; want 'blind progression' and no credit")
    _report("A4", bad, n, "blind entries credited without binding the settled ante and slot")


# ------------------------------------------------------------------------------------------------ A5
def test_a5_no_candidate():
    """A5 (plan 4.3, 6.2; A4 item 9; A6 item 16). Required: "Refuse inconsistent rule, candidate action, and point-kind
    combinations before a worker can score them. Both rule and candidate must be null for the null route. In the
    production manifest, require the named rule action and its required public entity." Refused before play means
    `play_pair` raises (ValueError or `round32_p2_map.Malformed`), or returns a non-ok pair in which neither arm took
    a step (a reading of "before a worker can score them": at the head, K12 and K4-with-a-pack members end unsupported
    only after play, for unrelated reasons). Members: K4 with no candidate (the probe), the null rule with a
    candidate, K12 with no candidate, K4 with an OpenBooster candidate. `prepare` refuses an anchor where the rule
    names its action but no public entity."""
    cases._need_dev()
    i, public = cases._cheap_anchor(1)[0]
    visit = cases._ex(i, 0)["visit"]
    shelf = public["areas/shop_jokers"] or public["areas/shop_booster"]
    booster = public["areas/shop_booster"]
    assert shelf and booster, "test construction: the cheap anchor has no shelf card or booster"
    buy = cases._action("BuyCard", shelf[0]["sort_id"])
    members = [("K4 without a candidate", "K4", None), ("null rule with a candidate", None, buy),
               ("K12 without its NextRound candidate", "K12", None),
               ("K4 with an OpenBooster candidate", "K4", cases._action("OpenBooster", booster[0]["sort_id"]))]
    bad, n = [], 0
    for name, rule, cand in members:
        desc = cases._desc(visit, rr78=cases.STOP, rule=rule, cand=cand, cells=["A8-Boss"])
        n += 1
        try:
            got = arms.play_pair(public, desc, "A", 0)
        except (ValueError, arms.pm.Malformed):
            continue
        steps = [len((got.get(s) or {}).get("trace") or []) for s in ("control", "treatment")]
        if got.get("status") == "ok" or any(steps):
            bad.append(f"{name}: pair {got.get('status')!r} ({got.get('reason')}) after {steps} steps")
    docs, row, _, rule, first = _capture_case()
    no_entity = SimpleNamespace(status="select", action=(rc.OPEN, 0), offer=None)
    with patch.object(dispatch.rules, "evaluate", return_value=no_entity):
        got = dispatch.prepare(rule, copy.deepcopy(docs), first, "pass")
    n += 1
    if got["ok"]:
        bad.append(f"prepare: accepted {rule} naming OpenBooster with no public entity: {got['descriptor']}")
    _report("A5", bad, n, "inconsistent rule and candidate combinations that could be scored")


# ------------------------------------------------------------------------------------------------ D1
def _gap(got: dict) -> bool:
    return not got["ok"] and got["reason"] == GAP and got["public"] is None and got["descriptor"] is None


def test_d1_join_duplicate():
    """D1 (A3 items 1, 5; Stage 1 M2, G2). Required: "Require a unique full point key in each artifact, unique row
    identity ...". The anchor's artifact record is duplicated in both artifacts (the probe), in the public artifact
    only, and in the hidden artifact only; and a second decision row carries the anchor row's id. Each is a
    "reconstruction gap" with no worker input."""
    docs, row, _, rule, first = _capture_case()
    ref = row["public_ref"]

    def dup(*parts):
        def f(d):
            for p in parts:
                d[p]["records"].append(copy.deepcopy(d[p]["records"][ref]))
        return f

    def dup_row(d):
        other = copy.deepcopy(d["records"]["decisions"][row["row"]])
        other["step"] += 100
        d["records"]["decisions"].append(other)
    bad, n = [], 0
    for name, fn in (("both artifacts", dup("public", "hidden")), ("public artifact only", dup("public")),
                     ("hidden artifact only", dup("hidden")), ("decision row id repeated", dup_row)):
        d = copy.deepcopy(docs)
        fn(d)
        got = dispatch.prepare(rule, d, first, "pass")
        n += 1
        if not _gap(got):
            bad.append(f"{name}: ok {got['ok']}, reason {got['reason']!r}")
    _report("D1", bad, n, "ambiguous artifact keys or row identities accepted")


def test_d1_join_foreign():
    """D1. Required: "... a firing key bound to copy, deal, visit, and start step." The firing key the anchor row
    names (and the firing record's key) is moved to another deal (the probe), another copy, another visit and another
    start step, one part at a time. Each is a "reconstruction gap" with no worker input."""
    docs, row, firing, rule, first = _capture_case()
    bad, n = [], 0
    for part, name in enumerate(("copy", "deal", "visit", "start step")):
        d = copy.deepcopy(docs)
        f = d["records"]["rr_firings"][0]
        key = f["key"].split(":")
        key[part] = str(int(key[part]) + 1)
        f["key"] = d["records"]["decisions"][row["row"]]["rr_firing"] = ":".join(key)
        got = dispatch.prepare(rule, d, first, "pass")
        n += 1
        if not _gap(got):
            bad.append(f"firing key at another {name}: ok {got['ok']}, reason {got['reason']!r}")
    _report("D1", bad, n, "foreign firing keys accepted")


def test_d1_join_wrong_step():
    """D1. Required: "Require matching count and decision evidence. Check helper type, arity, and identity for the
    consumed action and both trade legs." The anchor's archived decision is a reroll consumed by helper 0. A recorded
    stop against that reroll helper (the probe), a helper of another type, a helper at another step, and a reroll
    helper naming an entity are each a "reconstruction gap" with no worker input."""
    docs, _, firing, rule, first = _capture_case()
    assert firing["evals"][0]["next"] == "reroll" and firing["helpers"][0]["type"] == rc.REROLL, \
        "test construction: the anchor's decision is not a reroll consumed by helper 0"

    def ev(d):
        return d["records"]["rr_firings"][0]

    def helper(field, value):
        return lambda d: ev(d)["helpers"][0].__setitem__(field, value)
    bad, n = [], 0
    for name, fn in (("stop recorded against the reroll helper", lambda d: ev(d)["evals"][0].__setitem__(
                         "next", "stop:floor")),
                     ("helper of another type", helper("type", rc.NEXT_ROUND)),
                     ("helper at another step", helper("step", firing["step"] + 5)),
                     ("reroll helper naming an entity", helper("entity_sid", 4242))):
        d = copy.deepcopy(docs)
        fn(d)
        got = dispatch.prepare(rule, d, first, "pass")
        n += 1
        if not _gap(got):
            bad.append(f"{name}: ok {got['ok']}, reason {got['reason']!r}")
    _report("D1", bad, n, "decisions accepted against inconsistent helper evidence")


def _hidden_leaf(docs: dict, ref: int, keeps, tries: int = 40):
    """(part, old digest, changed value) for one leaf of the anchor's hidden record outside the exact list (the Q2
    test's leaf walk), whose change stored under its own digest keeps the verdict (`keeps(docs)`)."""
    tree = docs["hidden"]["records"][ref]["parts"]["tree"]
    exact = set(cases.pm.EXACT_FIELDS)
    full = lambda k, p: "/".join([k, *map(str, p)])                       # noqa: E731
    leaves = [(k, p) for k, h in tree.items() for p in cases._leaf_paths(docs["hidden"]["blobs"][h])
              if not any(full(k, p) == x or full(k, p).startswith(x + "/") for x in exact)]
    for k, p in leaves[::max(1, len(leaves) // tries)]:
        v = copy.deepcopy(docs["hidden"]["blobs"][tree[k]])
        if p:
            parent = v
            for x in p[:-1]:
                parent = parent[x]
            parent[p[-1]] = cases._bump(parent[p[-1]])
        else:
            v = cases._bump(v)
        rekeyed = copy.deepcopy(docs)
        nh = rc.sha(v)
        rekeyed["hidden"]["blobs"][nh] = v
        rekeyed["hidden"]["records"][ref]["parts"]["tree"][k] = nh
        if keeps(rekeyed):
            return k, tree[k], v
    return None


def test_d1_join_wrong_blob():
    """D1. Required: "Verify referenced blob contents at the loader or join." A public part value changed under its
    old blob digest (the probe) and a hidden part value changed under its old digest are each a "reconstruction gap"
    with no worker input. Guard (positive control): the same hidden change stored under its own digest is accepted,
    so the refusal comes from the digest."""
    docs, row, _, rule, first = _capture_case()
    ref = row["public_ref"]
    bad, n = [], 0
    d = copy.deepcopy(docs)
    h = d["public"]["records"][ref]["parts"]["game/dollars"]
    d["public"]["blobs"][h] += 1
    got = dispatch.prepare(rule, d, first, "pass")
    n += 1
    if not _gap(got):
        bad.append(f"public value under the wrong digest: ok {got['ok']}, reason {got['reason']!r}")
    found = _hidden_leaf(docs, ref, lambda d: dispatch.prepare(rule, d, first, "pass")["ok"])
    assert found, "test construction: no hidden leaf whose change keeps the verdict"
    k, hk, v = found
    d = copy.deepcopy(docs)
    d["hidden"]["blobs"][hk] = v
    got = dispatch.prepare(rule, d, first, "pass")
    n += 1
    if not _gap(got):
        bad.append(f"hidden part {k} under the wrong digest: ok {got['ok']}, reason {got['reason']!r}")
    _report("D1", bad, n, "blob contents accepted under a digest they do not have")


# ------------------------------------------------------------------------------------------------ D2
def _refused_row_ok(rows: list, w: dict, reason: str = GAP) -> str | None:
    if len(rows) != 1:
        return f"{len(rows)} rows for one work unit"
    r = rows[0]
    if r.get("ok") or r.get("reason") != reason or r.get("public") is not None or r.get("descriptor") is not None:
        return f"row ok {r.get('ok')}, reason {r.get('reason')!r}"
    if (r.get("rule"), r.get("copy"), r.get("deal"), sorted(r.get("units") or [])) != \
            (w["rule"], w["copy"], w["deal"], sorted(w["units"])):
        return f"row identity {r.get('rule')}/{r.get('copy')}/{r.get('deal')} differs from its work unit"
    return None


def test_d2_absent_anchor():
    """D2 (A3 items 1, 5; A6 items 12, 18). Required: "Keep one refused row for a missing first key, missing capture
    part, or mismatched copy-deal ... Keep all these units in the allocation and missing-data accounting."
    `build_units` keeps one refused "reconstruction gap" row, with its work unit's identity and no worker input, when
    the first key is missing (the probe), the capture documents are missing, the public and hidden parts are missing
    (guard), or the first key names no decision row (guard)."""
    unit = alloc.Unit("K2", 1, 2, "A8-Boss", "loss", 1.0)
    allocation = alloc.allocate({"K2": alloc.RuleFrames([unit], [], [])})
    w = dispatch.work_units(allocation)[0]
    docs = {"records": {"copy": 1, "deal": 2, "decisions": [{"step": 1, "order": 0, "kind": "a"}]}}
    bad, n = [], 0
    for name, docs_of, first_of in (
            ("first key missing", lambda *a: copy.deepcopy(docs), lambda *a: None),
            ("capture documents missing", lambda *a: None, lambda *a: [1, 0, "a"]),
            ("public and hidden parts missing", lambda *a: copy.deepcopy(docs), lambda *a: [1, 0, "a"]),
            ("first key names no decision row", lambda *a: dict(copy.deepcopy(docs), public={"records": [],
                                                                                           "blobs": {}},
                                                                hidden={"records": [], "blobs": {}}),
             lambda *a: [9, 0, "a"])):
        n += 1
        try:
            rows = dispatch.build_units(allocation, docs_of, first_of, "pass")
        except Exception as e:  # noqa: BLE001
            bad.append(f"{name}: raised {type(e).__name__}: {e}")
            continue
        if why := _refused_row_ok(rows, w):
            bad.append(f"{name}: {why}")
    _report("D2", bad, n, "absent anchors not kept as refused rows")


def test_d2_wrong_game_manifest():
    """D2. Required: "Keep one refused row for ... mismatched copy-deal." The loader hands back another game's
    capture documents for the allocated unit (deal + 1, the probe; copy + 1): one refused "reconstruction gap" row
    with the allocated unit's identity and no worker input."""
    docs, _, _, rule, first = _capture_case()
    c, d = docs["records"]["copy"], docs["records"]["deal"]
    bad, n = [], 0
    for name, cc, dd in (("deal + 1", c, d + 1), ("copy + 1", c + 1, d)):
        allocation = alloc.allocate({rule: alloc.RuleFrames([alloc.Unit(rule, cc, dd, "A8-Boss", "loss", 1.0)],
                                                            [], [])})
        w = dispatch.work_units(allocation)[0]
        n += 1
        try:
            rows = dispatch.build_units(allocation, lambda *a: copy.deepcopy(docs), lambda *a: list(first), "pass")
        except Exception as e:  # noqa: BLE001
            bad.append(f"{name}: raised {type(e).__name__}: {e}")
            continue
        if why := _refused_row_ok(rows, w):
            bad.append(f"{name}: {why}")
    _report("D2", bad, n, "anchors attached to another game's allocated weight")


def _pack_anchor(docs, row):
    pub, hidden = dispatch.rc.record_state(docs["public"], docs["hidden"], row["public_ref"])
    row = copy.deepcopy(row)
    row["phase"], row["proposal"] = "pack_opening", None
    row["resolved"] = {"type": dispatch.rc.SKIP_PACK}
    pub["pack"] = {"return_phase": "shop"}
    return row, pub, hidden


def test_d2_normalized_shape():
    """D2 (A6 item 12; build call 10). Required: "Honor the normalized map refusal ... Ensure a valid unsupported shape
    reaches its refusal even when the shop rule cannot select there." At a pack anchor where the shop rule cannot
    select, the checker's normalized refusal is the reason: "unsupported" (the probe) and "private history"."""
    docs, row, _, rule, first = _capture_case()
    bad, n = [], 0
    for reason in ("unsupported", "private history"):
        anchor = _pack_anchor(docs, row)
        with patch.object(dispatch, "_anchor", return_value=anchor), \
                patch.object(dispatch.checker, "scorable", return_value={"ok": False, "reason": reason}):
            got = dispatch.prepare(rule, copy.deepcopy(docs), first, "pass")
        n += 1
        if got["ok"] or got["reason"] != reason:
            bad.append(f"checker {reason!r}: pack classified as {got['reason']!r}")
    _report("D2", bad, n, "normalized refusals overridden by the join")


def test_d2_missing_map_detail():
    """D2 (A6 item 12). Required: "... keep its message on the dispatcher side." An owned voucher makes the map refuse
    with "unsupported"; the map's message ("an owned voucher") stays in the prepared result (the probe) and in the
    `build_units` row."""
    docs, row, _, rule, first = _capture_case()
    pub, hidden = dispatch.rc.record_state(docs["public"], docs["hidden"], row["public_ref"])
    pub["sets/used_vouchers"] = ["v_grabber"]
    bad, n = [], 0
    with patch.object(dispatch, "_anchor", return_value=(row, pub, hidden)):
        got = dispatch.prepare(rule, copy.deepcopy(docs), first, "pass")
        allocation = alloc.allocate({rule: alloc.RuleFrames(
            [alloc.Unit(rule, docs["records"]["copy"], docs["records"]["deal"], "A8-Boss", "loss", 1.0)], [], [])})
        rows = dispatch.build_units(allocation, lambda *a: copy.deepcopy(docs), lambda *a: list(first), "pass")
    for name, r in (("prepare", got), ("build_units row", rows[0] if rows else {})):
        n += 1
        if r.get("reason") != "unsupported" or "an owned voucher" not in repr(r):
            bad.append(f"{name}: reason {r.get('reason')!r}, map message kept: {'an owned voucher' in repr(r)}")
    _report("D2", bad, n, "normalized refusals that lost the map's message")


# ------------------------------------------------------------------------------------------------ D3
def test_d3_descriptor_leak(tmp_path):
    """D3 (A4 item 9, A6 item 15). Required: "Validate or project both public state and descriptor at the dispatcher
    boundary before spawn. Worker-side rejection is a second check." A source field outside the allowlist, nested in
    the first action (the probe), at the descriptor's top level, nested in the RR78 facts, or as an extra public key,
    never reaches a child's stdin (refused or projected). Guard (positive control): a clean unit reaches stdin with
    its public part and descriptor."""
    cases._need_dev()
    public, visit = cases._instant_anchor()
    base = cases._desc(visit, token="opaque", cells=["A8-Boss"], rr78=cases.STOP)   # r2 A5: an in-scope exit's RR78

    def nested(u):
        u["descriptor"]["first_action"]["archive_path"] = "synthetic-source"

    def top(u):
        u["descriptor"]["archive_path"] = "synthetic-source"

    def in_rr78(u):
        u["descriptor"]["rr78"] = dict(cases.STOP, archive_path="synthetic-source")

    def in_public(u):
        u["public"]["capture/archive_path"] = "synthetic-source"
    bad, n = [], 0
    for name, edit in (("clean unit", None), ("nested in the first action", nested), ("descriptor top level", top),
                       ("nested in the RR78 facts", in_rr78), ("extra public key", in_public)):
        unit = {"unit": "one", "public": copy.deepcopy(public), "descriptor": copy.deepcopy(base)}
        if edit:
            edit(unit)
        received = []

        def spawn(u, argv, payload, received=received):
            received.append(payload)
            raise ValueError("stop at the worker boundary")
        with patch.object(dispatch, "_Proc", side_effect=spawn):
            try:
                dispatch._launch("timing", [unit], 32, 1, 10, [], tmp_path, tmp_path / "ledger.jsonl", None)
            except Exception:  # noqa: BLE001 (the recorder stops the launch; a refusal may raise)
                pass
        n += 1
        if edit is None:
            job = json.loads(received[0]) if received else {}
            if job.get("public") != public or (job.get("descriptor") or {}).get("visit") != visit:
                bad.append("clean unit: its public part and descriptor did not reach stdin")
        elif any(b"synthetic-source" in p for p in received):
            bad.append(f"{name}: the private field reached child stdin")
    _report("D3", bad, n, "worker inputs not validated at the dispatcher boundary")


# ------------------------------------------------------------------------------------------------ D4
def test_d4_receipt_oversized():
    """D4 (A6 items 18, 20). Required: "Before scoring, verify exact ordered timing IDs against the full prepared
    manifest ... Check unit counts ...". A timing list holds at most 20 units, so a receipt of 21 (the probe) or 25
    timed units is refused by `check_receipt` and by `choose_D`. Guard: 20 units are accepted."""
    frames = {"K2": alloc.RuleFrames([alloc.Unit("K2", 1, 2, "A8-Boss", "loss", 1.0)], [], [])}
    bad, n = [], 0
    for size in (20, 21, 25):
        r = cases._receipt(n=size, workers=1, active=60.0)
        for name, call in (("check_receipt", lambda r=r: dispatch.check_receipt(r, 1)),
                           ("choose_D", lambda r=r: dispatch.choose_D(r, 1e6, 1, frames))):
            n += 1
            try:
                call()
                refused = False
            except ValueError:
                refused = True
            if refused != (size > 20):
                bad.append(f"{name}: {size} timed units {'refused' if refused else 'accepted'}")
    _report("D4", bad, n, "timing receipts whose unit count A6 item 18 cannot produce")


def test_d4_receipt_against_empty_frame():
    """D4/D5 (A6 items 3, 18). Required: "A valid complete receipt needs a nonempty allocated frame." `choose_D` with a
    receipt and a frame that allocates no work unit (no rules, the probe; one rule with empty frames) raises
    ValueError or reports a shortfall, never a D."""
    bad, n = [], 0
    for name, frames in (("no rules", {}), ("empty rule frames", {"K2": alloc.RuleFrames([], [], [])})):
        n += 1
        try:
            got = dispatch.choose_D(cases._receipt(n=1, workers=1, active=60.0), 100.0, 1, frames=frames)
        except ValueError:
            continue
        if not got.get("shortfall") or got.get("D") is not None:
            bad.append(f"{name}: D {got.get('D')} from a receipt impossible for this frame")
    _report("D4", bad, n, "D chosen from a receipt with an empty allocated frame")


def test_d4_unbound_dlog(tmp_path):
    """D4 (A6 items 18, 20). Required: "Bind the verified receipt, frozen allocation log, and final work-unit inputs to
    the D log and output." `_run` refuses, launching nothing, a D log with no receipt or allocation provenance (the
    probe's shape), and a bound D log whose units digest, receipt digest or allocation digest does not match. Guard
    (positive control): the bound D log (`_bound_dlog`) launches."""
    bad, n = [], 0

    def strip(dl, units):
        return {k: dl[k] for k in ("D", "loss_cap", "clear_cap", "work_units", "forecast_seconds", "shortfall",
                                   "workers", "host", "remaining_cap_seconds")}

    def units_digest(dl, units):
        other = copy.deepcopy(units)
        other[0]["descriptor"]["cells"] = ["A8-Small"]
        return dict(dl, units_sha256=_sha(other))

    def receipt_digest(dl, units):
        r = dict(dl["receipt"], wall_seconds=dl["receipt"]["wall_seconds"] + 1)
        return dict(dl, receipt=r)

    def allocation_digest(dl, units):
        a = copy.deepcopy(dl["allocation"])
        a["weights"] = {k: v * 2 for k, v in a["weights"].items()}
        return dict(dl, allocation=a)
    for name, edit, launch in (("bound D log", None, True), ("no provenance (probe)", strip, False),
                               ("units digest differs", units_digest, False),
                               ("receipt digest differs", receipt_digest, False),
                               ("allocation digest differs", allocation_digest, False)):
        units, args, out, dl = _bound_setup(tmp_path / name.replace(" ", "_"))
        if edit:
            Path(args.d_log).write_text(json.dumps(edit(dl, units)))
        fake = _FakeLaunch()
        n += 1
        try:
            with patch.object(dispatch, "_launch", fake):
                dispatch._run(args, dispatch._ordered(units), out, [], 0, 0)
        except ValueError:
            pass
        if bool(fake.calls) != launch:
            bad.append(f"{name}: {'launched' if fake.calls else 'did not launch'}")
    _report("D4", bad, n, "scoring launches under D logs not bound to their inputs")


# ------------------------------------------------------------------------------------------------ D5
ACTIVES = (9 / 17, 0.1, 0.7, 1 / 3, 2 / 3, 3 / 7, 0.3, 11 / 13)


def test_d5_equality_fit():
    """D5 (A6 items 2-4). Required: "Compute the cancelled formula from batch wall seconds, allotted and timed unit
    counts, and D." At each D boundary (256, 128, 64, 32) the forecast wall x D/32 x allocated/timed equals exactly
    0.8 x the remaining cap (checked with Fraction), for several measured active-second totals and worker counts
    (the probe is 9/17 with 3 workers at D = 256): that D is chosen and its forecast is the cancelled value. Guard:
    one ulp less cap drops to the next D (a shortfall below 32), so no tolerance passes."""
    frames = {"K2": alloc.RuleFrames([alloc.Unit("K2", 1, 2, "A8-Boss", "loss", 1.0)], [], [])}
    order = (256, 128, 64, 32, None)
    bad, n = [], 0
    for D, cap in ((256, 10.0), (128, 5.0), (64, 2.5), (32, 1.25)):
        assert Fraction(1.0) * D / 32 == Fraction(4, 5) * Fraction(cap), "test construction: not an exact boundary"
        for active in ACTIVES:
            for W in (1, 3, 7):
                got = dispatch.choose_D(cases._receipt(n=1, wall=1.0, active=active, workers=W), cap, W, frames)
                n += 1
                if got["D"] != D or got["forecast_seconds"] != 1.0 * D / 32:
                    bad.append(f"D={D} cap={cap} active={active!r} W={W}: got D {got['D']} forecast "
                               f"{got['forecast_seconds']!r}")
        lo = math.nextafter(cap, 0.0)
        got = dispatch.choose_D(cases._receipt(n=1, wall=1.0, active=0.5, workers=1), lo, 1, frames)
        n += 1
        if got["D"] != order[order.index(D) + 1]:
            bad.append(f"D={D}: one ulp under the boundary still chose D {got['D']}")
    _report("D5", bad, n, "boundary forecasts that miss the exact fit")


# ------------------------------------------------------------------------------------------------ D6
def test_d6_resume_incomplete(tmp_path):
    """D6 (A6 item 20). Required: "Reuse only parseable units with the expected identity, token, bank and draw counts,
    and pair and target structure. A unit without a matching prior binding cannot be inherited. Keep invalid and
    unfinished units eligible for rerun within the remaining budget." Under a bound D log, a run publishes its unit
    (through the dispatcher's own writer); then the published file, in whatever format it has, is changed one way at
    a time: bank B's records dropped (the probe's incomplete unit), a draw dropped from bank A, another token, another
    unit name, a cell missing from one record's results, unparseable bytes. Each is rerun. The untouched file copied
    into a fresh OUT with no prior binding is rerun too."""
    def drop_b(doc):
        doc["pairs"].pop("B")

    def drop_draw(doc):
        doc["pairs"]["A"] = doc["pairs"]["A"][:-1]

    def token(doc):
        doc["token"] = "u-" + "77" * 12

    def name(doc):
        doc["unit"] = "K2-ffffffffffffffff"

    def cell(doc):
        doc["pairs"]["A"][5]["control"]["results"] = {}
    bad, n = [], 0
    members = [("bank B dropped", drop_b), ("a draw dropped", drop_draw), ("another token", token),
               ("another unit name", name), ("a cell missing", cell), ("unparseable bytes", None),
               ("no prior binding", "fresh")]
    for label, edit in members:
        units, args, out, _ = _bound_setup(tmp_path / label.replace(" ", "_"))
        u = units[0]["unit"]
        with patch.object(dispatch, "_launch", _FakeLaunch(raw_of=lambda unit: _worker_out(TOKEN, 32))):
            dispatch._run(args, dispatch._ordered(units), out, [], 0, 0)
        path = _published(out, u)
        assert path is not None, f"test construction: {label}: the first run published nothing"
        if edit == "fresh":
            fresh = out.parent / "FRESH"
            (fresh / "units").mkdir(parents=True)
            (fresh / "units" / path.name).write_bytes(path.read_bytes())
            out, args.out = fresh, str(fresh)
        elif edit is None:
            path.write_bytes(b"\x1f\x8b not json")
        else:
            doc = _load(path)
            edit(doc)
            _store(path, doc)
        fake = _FakeLaunch()
        with patch.object(dispatch, "_launch", fake):
            dispatch._run(args, dispatch._ordered(units), out, [], 0, 0)
        n += 1
        if not any(u in call for call in fake.calls):
            bad.append(f"{label}: not rerun (launches {fake.calls}, exit {_exit_status(out)!r})")
    _report("D6", bad, n, "invalid or unbound unit files inherited on resume")


# ------------------------------------------------------------------------------------------------ D7
CAT = ["cat"]


class _Counted(dispatch._Proc):
    started: list = []
    fail_at: int | None = None

    def __init__(self, unit, argv, payload):
        if _Counted.fail_at is not None and len(_Counted.started) + 1 >= _Counted.fail_at:
            raise RuntimeError("synthetic spawn failure")
        _Counted.started.append((unit["unit"], time.monotonic()))
        super().__init__(unit, argv, payload)


def _counted(fail_at=None):
    _Counted.started, _Counted.fail_at = [], fail_at
    return _Counted


def _todo(names) -> list[dict]:
    out = []
    for i, u in enumerate(names):
        public, desc = _prepared(["A8-Boss"], f"u-{i:024x}")
        out.append({"unit": u, "public": public, "descriptor": desc})
    return out


def _sigterm_guard():
    return signal.signal(signal.SIGTERM, lambda *a: None)


def test_d7_cap_before_refill(tmp_path):
    """D7 (A6 item 17). Required: "Recheck the active deadline and cancellation before every spawn, including after a
    power probe or result processing." One worker slot, two units, real child processes (`cat`). When result
    processing of the first unit runs past the 0.5 s limit (the probe), or a SIGTERM arrives during it, the second
    unit is never spawned."""
    bad, n = [], 0
    for name, limit, during in (("deadline crossed in result processing", 0.5, lambda: time.sleep(1.0)),
                                ("SIGTERM during result processing", 60.0,
                                 lambda: os.kill(os.getpid(), signal.SIGTERM))):
        out = tmp_path / name.replace(" ", "_")
        out.mkdir()

        def done(u, raw, during=during):
            during()
            return True
        old = _sigterm_guard()
        try:
            with patch.object(dispatch, "_Proc", _counted()), patch.object(dispatch, "worker_argv",
                                                                           lambda roots: CAT):
                dispatch._launch("run", _todo(["one", "two"]), 32, 1, limit, [], out, out / "ledger.jsonl", done)
        finally:
            signal.signal(signal.SIGTERM, old)
        n += 1
        if [u for u, _ in _Counted.started] != ["one"]:
            bad.append(f"{name}: spawned {[u for u, _ in _Counted.started]}")
    _report("D7", bad, n, "spawns after the deadline or a cancellation")


def test_d7_cleanup_charge(tmp_path):
    """D7 (A6 item 17; build call 18). Required: "Charge every spawn even when diagnostics fail, and mark the launch
    failed when the dispatcher throws." A capped launch whose killed-worker log write fails (the probe) still appends
    its ledger charge. A launch whose second spawn throws appends a charge with status "failed". Guard: a dispatcher
    error in result processing is charged as "failed"."""
    bad, n = [], 0
    out = tmp_path / "log_failure"
    out.mkdir()
    ledger = out / "ledger.jsonl"
    real = dispatch._append

    def fail_worker_log(path, row):
        if Path(path).name == "workers.jsonl":
            raise OSError("synthetic log write error")
        return real(path, row)
    with patch.object(dispatch, "_Proc", _counted()), patch.object(dispatch, "worker_argv",
                                                                   lambda roots: ["sleep", "30"]), \
            patch.object(dispatch, "_append", fail_worker_log):
        try:
            dispatch._launch("run", _todo(["one"]), 32, 1, 0.3, [], out, ledger, lambda u, raw: True)
        except OSError:
            pass
    rows = dispatch._jsonl(ledger)
    n += 1
    if len(rows) != 1 or not rows[0].get("wall_seconds", 0) > 0:
        bad.append(f"killed-worker log failure: ledger rows {rows}")
    for name, fail_at, done in (("second spawn throws", 2, lambda u, raw: True),
                                ("result processing throws", None, lambda u, raw: 1 / 0)):
        o = tmp_path / name.replace(" ", "_")
        o.mkdir()
        with patch.object(dispatch, "_Proc", _counted(fail_at)), patch.object(dispatch, "worker_argv",
                                                                              lambda roots: CAT):
            try:
                dispatch._launch("run", _todo(["one", "two"]), 32, 1, 60.0, [], o, o / "ledger.jsonl", done)
            except Exception:  # noqa: BLE001 (the dispatcher may re-raise its own failure)
                pass
        rows = dispatch._jsonl(o / "ledger.jsonl")
        n += 1
        if len(rows) != 1 or rows[0].get("status") != "failed":
            bad.append(f"{name}: ledger rows {rows}; want one charge with status 'failed'")
    _report("D7", bad, n, "launch charges lost or mislabelled when the dispatcher fails")


def test_d7_wall_through_last_worker(tmp_path):
    """D7 (A6 item 17). Required: "Record process end independently of output validation, file writes, and polling
    delay as far as the runner can observe it." A timing launch of one real child (`cat`, which ends at once) whose
    result processing takes 1.5 s (the probe's 1 s, lengthened): the ledger charge and the unit's active seconds both
    end at the worker's end, under 0.75 s."""
    out = tmp_path / "wall"
    out.mkdir()

    def slow(u, raw):
        time.sleep(1.5)
        return True
    with patch.object(dispatch, "_Proc", _counted()), patch.object(dispatch, "worker_argv", lambda roots: CAT):
        status, active = dispatch._launch("timing", _todo(["one"]), 32, 1, 60.0, [], out, out / "ledger.jsonl",
                                          slow)
    rows = dispatch._jsonl(out / "ledger.jsonl")
    wall = rows[-1]["wall_seconds"] if rows else None
    bad = []
    if status != "complete":
        bad.append(f"status {status}")
    if wall is None or wall >= 0.75:
        bad.append(f"ledger charge {wall!r} s includes result processing")
    if not active.get("one", 99) < 0.75:
        bad.append(f"active seconds {active.get('one')!r} include result processing")
    _report("D7", bad, 3, "charges that ran past the last worker's end")


# ------------------------------------------------------------------------------------------------ storage
REQUIRED_FILE_KEYS = ("unit", "token", "rule", "copy", "deal", "hash", "units")
TRACE_KEYS = ("trace", "start_hash")


def _record_problems(rec: dict, want: dict, bank: str, draw: int) -> list[str]:
    """The stored record keeps every key of the worker's pair (its "token" may be dropped) and of both arms, with the
    trace and start hash only for draws 0-3."""
    out = []
    if rec.get("bank") != bank or rec.get("draw") != draw:
        out.append(f"{bank}{draw}: identity {rec.get('bank')!r}/{rec.get('draw')!r}")
    for k in ("status", "reason", "cash_diff"):
        if rec.get(k) != want[k]:
            out.append(f"{bank}{draw}: {k} {rec.get(k)!r}, worker {want[k]!r}")
    for s in ("control", "treatment"):
        arm, w = rec.get(s) or {}, want[s]
        kept = {k: v for k, v in arm.items() if k not in TRACE_KEYS}
        if kept != {k: v for k, v in w.items() if k not in TRACE_KEYS}:
            out.append(f"{bank}{draw} {s}: arm record differs from the worker's: {sorted(kept)}")
        sampled = draw < 4
        if sampled and any(arm.get(k) != w[k] for k in TRACE_KEYS):
            out.append(f"{bank}{draw} {s}: sampled trace or start hash not kept")
        if not sampled and any(arm.get(k) is not None for k in TRACE_KEYS):
            out.append(f"{bank}{draw} {s}: trace kept outside the draws 0-3 sample")
    return out


def test_storage_unit_files_keep_every_pair_record_and_only_sampled_traces(tmp_path):
    """Storage ruling. Required: "Unit files are gzipped JSON. Every draw keeps its full pair record ... Full action
    traces ... are stored only for draws 0-3 in each bank. ... Resume validation and the reader agree on the format."
    A run under a bound D log at D = 32 publishes `units/<unit>.json.gz`: gzipped JSON with the unit join and, for
    every draw of both banks, its bank and draw, pair status, reason and cash difference, and every arm key of the
    worker's pair (per-cell outcome, reason and Mr. Bones save; exit cash; the five flags; hand decisions; adapter
    use), equal to the worker's; traces and start hashes only for draws 0-3. A second run under the same binding reuses that file
    without relaunching it, and leaves it unchanged."""
    units, args, out, _ = _bound_setup(tmp_path / "store")
    u = units[0]
    fake = _FakeLaunch(raw_of=lambda unit: _worker_out(TOKEN, 32))
    with patch.object(dispatch, "_launch", fake):
        dispatch._run(args, dispatch._ordered(units), out, [], 0, 0)
    path = out / "units" / f"{u['unit']}.json.gz"
    bad = []
    try:
        doc = json.loads(gzip.decompress(path.read_bytes()))
    except Exception as e:  # noqa: BLE001
        _report("storage", [f"{path.name}: not gzipped JSON ({type(e).__name__}: {e})"], 1, "unit file format")
    for k in REQUIRED_FILE_KEYS:
        if doc.get(k) != (u[k] if k != "token" else TOKEN):
            bad.append(f"file key {k}: {doc.get(k)!r}")
    want = json.loads(_worker_out(TOKEN, 32))["pairs"]
    n = 1
    for b in ("A", "B"):
        recs = (doc.get("pairs") or {}).get(b) or []
        if len(recs) != 32:
            bad.append(f"bank {b}: {len(recs)} records")
            continue
        for i, rec in enumerate(recs):
            n += 1
            bad += _record_problems(rec, want[b][i], b, i)
    before = path.read_bytes()
    again = _FakeLaunch(raw_of=lambda unit: _worker_out(TOKEN, 32))
    with patch.object(dispatch, "_launch", again):
        dispatch._run(args, dispatch._ordered(units), out, [], 0, 0)
    n += 1
    if any(u["unit"] in call for call in again.calls) or path.read_bytes() != before:
        bad.append(f"resume did not reuse the published unit (launches {again.calls})")
    _report("storage", bad, n, "unit-file problems")


def test_storage_disk_cap_refuses_a_launch_past_it(tmp_path):
    """Storage ruling. Required: "Before launch and at each publish, the dispatcher checks the cumulative output size
    against a `--disk-cap-bytes` limit and refuses to publish past it." Through `main`, with OUT already holding
    50,000 bytes: `--disk-cap-bytes 10000` launches nothing and does not exit "complete". Guard (positive control):
    `--disk-cap-bytes 1000000000` launches."""
    bad, n = [], 0
    for name, cap, launch in (("cap below OUT", 10_000, False), ("cap above OUT", 1_000_000_000, True)):
        units, args, out, _ = _bound_setup(tmp_path / name.replace(" ", "_"))
        (out / "filler.bin").write_bytes(os.urandom(50_000))
        uf = Path(args.out).parent / "units.json"
        uf.write_text(json.dumps(units))
        argv = ["run", "--units", str(uf), "--out", str(out), "--ledger", args.ledger, "--workers", "1",
                "--cap-seconds", "20", "--d-log", args.d_log, "--disk-cap-bytes", str(cap),
                *cases._campaign_argv(args.ledger)]                           # r3 fix ruling 2: the campaign pin
        fake = _FakeLaunch()
        n += 1
        try:
            with patch.object(dispatch, "_launch", fake):
                dispatch.main(argv)
        except SystemExit as e:
            bad.append(f"{name}: main exited {e.code} (flag refused?)")
            continue
        if bool(fake.calls) != launch:
            bad.append(f"{name}: {'launched' if fake.calls else 'did not launch'}")
        if not launch and _exit_status(out) == "complete":
            bad.append(f"{name}: exit status complete")
    _report("storage", bad, n, "launches against the disk cap")


def test_storage_disk_cap_refuses_a_publish_past_it(tmp_path):
    """Storage ruling. Required: "... refuses to publish past it." A unit whose stored file would hold about 400 KB
    of incompressible sampled traces is not written under `--disk-cap-bytes 200000`, and the run does not exit
    "complete". Guard (positive control): under 1,000,000,000 bytes it is published as `.json.gz`."""
    big = os.urandom(25_000).hex()
    bad, n = [], 0
    for name, cap, publish in (("cap 200 KB", 200_000, False), ("cap 1 GB", 1_000_000_000, True)):
        units, args, out, _ = _bound_setup(tmp_path / name.replace(" ", "_"))
        args.disk_cap_bytes = cap
        u = units[0]["unit"]
        with patch.object(dispatch, "_launch", _FakeLaunch(raw_of=lambda unit: _worker_out(TOKEN, 32, big=big))):
            try:
                dispatch._run(args, dispatch._ordered(units), out, [], 0, 0)
            except Exception as e:  # noqa: BLE001
                bad.append(f"{name}: raised {type(e).__name__}: {e}")
                continue
        n += 1
        gz, plain = _unit_paths(out, u)
        if publish and not gz.exists():
            bad.append(f"{name}: {gz.name} not published")
        if not publish and (gz.exists() or plain.exists() or _exit_status(out) == "complete"):
            bad.append(f"{name}: published past the cap (exit {_exit_status(out)!r})")
    _report("storage", bad, n, "publishes against the disk cap")
