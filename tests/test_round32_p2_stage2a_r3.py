"""Round 32 Phase 2 stage 2a, review round 3 (the last): red tests for Sol r3's named probes
(`notes/decisions/rust_port/round32/p2_stage2a_r3_tests_brief.md`).

Source: `notes/decisions/advisor/round32_p2s2a_code_review_sol_r3.md` (verdict FIX on both stages) and its probes
(`notes/decisions/rust_port/round32/facts/p2s2a_cr_sol3/probe_r3.py`; outputs `r3_final.out`, `r3_disk.out`,
`r3_extra.out`, `r3_no_charge.out`). Code head under test: `b50b576b5`. Route after round 3: each fix's acceptance is a
named probe; this file turns each red probe into one red test, named after it, and a fix child makes them green
without editing them. No fourth review follows; the freeze happens when these pass.

Each test quotes the review's required behaviour in its docstring and keeps the probe's synthetic setup and its
assertion (including the probe's expected refusal substring). The probe members that pass at `b50b576b5`
(`engine_legal_tuples_rank_id`, `dlog_guardrails`, `disk_cap_resume`, `isolation_stops_new_outputs`) ride inside the
matching red test as guards, so a fix cannot over-refuse; each docstring names its guards. The K4 and K5
`engine_legal_tuples_rank_id` member is its own guard test (green now). The probe functions are not called (they
write under `HERE`); each setup is rebuilt on `tmp_path`.

Two harness differences from the probes, neither an assertion: a `SystemExit` from `round32_p2_dispatch.main` (an
argparse refusal before any launch) is caught where a probe calls `main`, so it counts as the refusal the probe allows;
and the probe's `HERE` is the test's `tmp_path`.

Data. Round 24 development states (`archive/round24/replay_c2/exits`) through the writer-shaped capture documents of
`tests/test_round32_p2_stage2a.py`; synthetic frames, ledgers, worker outputs, campaigns
(`tests/test_round32_p2_writers.py` `_campaign`) and clocks. Worker processes are Python children that echo a file.
The r1 firewall applies: opening or listing a path under `runs/round32_phase1`, `runs/round32_phase2` or the Phase 1
result `phase1_result_v2.json.gz` raises.

Seams bound here (as in r1 and r2; a fix keeps these names and positional signatures and may add keyword parameters
with defaults): `round32_p2_dispatch`: `input_failure`, `prepare`, `_anchor`, `_rr78_facts`, `_timing`, `_run`,
`_launch`, `_Proc`, `worker_argv`, `power`, `POWER_EVERY`, `main`, `verify_dlog`, `validate_unit`, `_unit_doc`,
`unit_path`, `_inventory`, `_out_size`, `_publish`, `_fatal`, `_jsonl`, `RECEIPT_BINDING_KEYS`, `rc.card_brief`;
`round32_p2_arms`: `route_failure`, `play_pair`; `round32_p2_dlog`: `write_dlog`, `assemble`, `verify_receipt`;
`round32_p2_loaders`: `Pins`, `docs_of`; `round32_replay_gate.bound_decision`.

Run: `TMPDIR=jobs/round32_p2_stage2a_r3_tests/tmp ~/.cache/jdvenvs/py-rust023/bin/python -m pytest
tests/test_round32_p2_stage2a_r3.py --basetemp jobs/round32_p2_stage2a_r3_tests/tmp/bt` (Linux, at most 4 cores).
"""
from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tests", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import round32_p2_alloc as alloc  # noqa: E402
import round32_p2_arms as arms  # noqa: E402
import round32_p2_dispatch as dispatch  # noqa: E402
import round32_p2_dlog as dlog  # noqa: E402
import round32_p2_loaders as loaders  # noqa: E402
import round32_replay_gate as gate  # noqa: E402
import test_round32_p2_stage2a as cases  # noqa: E402
import test_round32_p2_stage2a_r1 as r1  # noqa: E402  (its autouse firewall is imported with it)
import test_round32_p2_stage2a_r2 as r2  # noqa: E402
import test_round32_p2_writers as writers  # noqa: E402

_firewall = r1._firewall                     # noqa: SLF001  the r1 firewall fixture applies here too


# ------------------------------------------------------------------------------------------------ probe helpers
def _refused(call, expected: str) -> None:
    """The probe's `refused`: ValueError whose text contains `expected`."""
    try:
        call()
    except ValueError as exc:
        assert expected in str(exc), exc
        return
    raise AssertionError(f"accepted, expected refusal containing {expected!r}")


def _out(base: Path, name: str) -> Path:
    out = base / name
    (out / "units").mkdir(parents=True, exist_ok=True)
    return out


def _complete_worker(token: str, D: int) -> dict:
    """The probe's `complete_worker`: r1's worker output with every save on a cleared cell, `bones_save` the OR of the
    saves and `refused_recorded` the OR of the two refusal flags (a valid synthetic draw record)."""
    worker = json.loads(r1._worker_out(token, D))
    for bank in dispatch.BANKS:
        for pair in worker["pairs"][bank]:
            for side in ("control", "treatment"):
                arm = pair[side]
                for cell in arm["results"].values():
                    cell["save"] = cell["save"] and cell["outcome"] == "cleared"
                flags = arm["flags"]
                flags["bones_save"] = any(c["save"] for c in arm["results"].values())
                flags["refused_recorded"] = flags["refused_rr78"] or flags["refused_first_action"]
    return worker


def _timer(folder: Path, cap: float = 1000.0, wall: float = 7.5, frames=None):
    """The probe's `timer`: a timing launch through `_timing` whose process doubles return `_complete_worker` output
    on a frozen clock (each worker charges `wall`), then `write_dlog` on that receipt and ledger. Asserts the timing
    exits 0 (a guard: a valid timing unit completes)."""
    if frames is None:
        frames = {"K2": alloc.RuleFrames([alloc.Unit("K2", 1, 2, "A8-Boss", "loss", 1.0)], [], [])}
    allocation = alloc.allocate(frames)
    units = r1._unit_rows(allocation)
    ledger = folder / "ledger.jsonl"
    out = folder / "TIMING"
    out.mkdir(parents=True, exist_ok=True)

    def spawn(unit, *_):
        token = unit["descriptor"]["token"]
        raw = json.dumps(_complete_worker(token, 32)).encode()
        return SimpleNamespace(unit=unit, t0=0.0, ended=lambda: wall, kill=lambda: None,
                               p=SimpleNamespace(poll=lambda: 0, pid=1, returncode=0),
                               thread=SimpleNamespace(join=lambda: None), box={"out": raw})

    args = SimpleNamespace(ledger=ledger, workers=1, cap_seconds=cap)
    with patch.object(dispatch, "_Proc", side_effect=spawn), \
            patch.object(dispatch.time, "monotonic", return_value=0.0), \
            patch.object(dispatch.time, "sleep", return_value=None):
        assert dispatch._timing(args, units, out, [], 0.0) == 0, "guard: a valid timing launch did not complete"
    receipt = json.loads((out / "timing_receipt.json").read_text())
    kw = dict(frames=frames, units=units, units_of=r1._unit_rows, cap_seconds=cap, workers=1,
              out=folder / "dlog.json", units_out=folder / "scoring.json")
    doc = dlog.write_dlog(receipt, ledger, allocation, **kw)
    return receipt, args, allocation, kw, doc


def _bound_setup(folder: Path):
    """The probe's `bound_setup`: `_timer` at a 20 s hard cap, plus a scoring OUT and the D log path on `args`."""
    _, args, _, kw, doc = _timer(folder, cap=20.0)
    out = folder / "OUT"
    (out / "units").mkdir(parents=True, exist_ok=True)
    args.d_log = kw["out"]
    return kw["units"], args, out, doc


def _main(argv: list[str]):
    """`dispatch.main(argv)`; an argparse refusal (SystemExit) before any launch is returned as its code."""
    try:
        return dispatch.main(argv)
    except SystemExit as e:
        return e.code


def _ace_hand(n: int) -> list[dict]:
    """The r2 probe's synthetic Aces: no `base.id` (the rank-id guard supplies it through `card_brief`)."""
    return [{"sort_id": i + 1, "center": "c_base", "base": {"value": "Ace", "suit": "Spades"}} for i in range(n)]


# ------------------------------------------------------------------------------------------------ A3 guard (K4, K5)
def test_engine_legal_tuples_rank_id():
    """Guard (green at `b50b576b5`; Sol r3, "Round 2 probes, unchanged"): "`engine_legal_tuples_rank_id` supplies that
    modeled fact [the Aces' `base.id`, which the preferred-rank calculation reads] and passes all three selectors."
    Two equally preferred Aces, a one-card target count, and an engine that accepts only the tuple (1,): K4, K5 and
    K9 each use (1,)."""
    brief = dispatch.rc.card_brief

    def rank_id(card):
        if "base" in card and card["base"].get("value") == "Ace":
            card["base"]["id"] = 14
        return brief(card)

    native = SimpleNamespace(consumable_target_info=lambda *_: (1, 1, True))
    got = {}
    with patch.object(dispatch.rc, "card_brief", side_effect=rank_id):
        for rule, center in (("K4", "c_magician"), ("K5", "c_magician"), ("K9", "c_talisman")):
            card = {"center": center, "sort_id": 7}
            state = {"areas": {"hand": _ace_hand(2), "deck": [], "discard": [], "pack_cards": [card],
                               "consumables": [card]},
                     "hands": {"High Card": {"played": 0, "level": 1}}}
            game = SimpleNamespace(_g=native, to_dict=lambda s=state: s,
                                   check=lambda a: None if getattr(a, "target_indices", ()) == (1,) else "refused")
            if rule == "K4":
                action = arms._k4_try(r2.policy.Arm(game, k4_sid=7))
            else:
                action = arms.pack_pick(rule, game)
            got[rule] = getattr(action, "target_indices", None)
    assert got == dict.fromkeys(("K4", "K5", "K9"), (1,)), got


# ------------------------------------------------------------------------------------------------ A5
def test_route_outside_scope():
    """A5. Required: "Plan 6.2 requires the joined decision at a kind (b) point. Refuse a kind (b) anchor outside
    RR78's scope in `prepare`, worker admission and arm entry. Keep the in-scope control and the permitted
    out-of-scope kind (a) exit." Probe `route_outside_scope`: the capture anchor's worker input as a kind (b)
    descriptor (NextRound first, a recorded decision at count 1), and the same public state moved to the shop before
    Ante 3's Small Blind (outside Antes 4-8). Worker admission (`input_failure`) and arm entry (`route_failure`, and
    `play_pair`, which raises ValueError before any rebuild) refuse the out-of-scope kind (b). `prepare` reaches the
    same `route_failure`; an out-of-scope kind (b) capture row is not built here.
    Guards (green now): the in-scope kind (b) is admitted (`input_failure` and `route_failure`); the out-of-scope
    kind (a) exit without RR78 facts is admitted; the out-of-scope kind (a) exit carrying RR78 facts is refused
    (ruling 5)."""
    unit, = r1._todo(["route"])
    pub, base = unit["public"], unit["descriptor"]
    b = dict(base, kind="b", first_action=dispatch.NR,
             rr78={"rerolls": 1, "next": "stop:floor", "sell_sid": None, "buy_sid": None})
    outside = cases._late(pub, "Small", 3)
    assert dispatch.input_failure(pub, b) is None, "guard: in-scope kind (b) refused at worker admission"
    assert arms.route_failure(b, pub) is None, "guard: in-scope kind (b) refused at arm entry"
    assert dispatch.input_failure(outside, dict(base, rr78=None)) is None, \
        "guard: out-of-scope kind (a) exit without RR78 facts refused"
    assert dispatch.input_failure(outside, base), "ruling 5: kind (a) exit with RR78 outside scope accepted"
    assert dispatch.input_failure(outside, b), "kind (b) outside scope accepted; _exit skips the recorded RR78 decision"
    assert arms.route_failure(b, outside), "arm entry: kind (b) outside scope is a route"
    with pytest.raises(ValueError):
        arms.play_pair(outside, b, "A", 0)


# ------------------------------------------------------------------------------------------------ D1
def test_m2_shop_phase():
    """D1. Required: "Require the stage 1 shop-phase identity at the firing join and emit `reconstruction gap`
    before mapping." Probe `m2_shop_phase`: the capture case's kind (a) exit row with its phase changed to
    "blind_select". The gate's `bound_decision` refuses that row (construction check); `prepare` must return
    "reconstruction gap" (at `b50b576b5` it reaches the map's shape refusal and reports "unsupported").
    Guard (green now): the gate binds the clean row."""
    docs, _, _, _, first = r1._capture_case()
    clean, _, _ = dispatch._anchor(docs, first)
    facts = dispatch._rr78_facts(docs, clean)
    gate.bound_decision(docs, clean["rr_firing"], facts["rerolls"], clean["deal"])
    clean["phase"] = "blind_select"
    try:
        gate.bound_decision(docs, clean["rr_firing"], facts["rerolls"], clean["deal"])
    except gate.ArchiveGap:
        pass
    else:
        raise AssertionError("test construction: the gate should refuse the nonshop RR78 row")
    p = dispatch.prepare("K2", docs, first, "pass")
    assert p["reason"] == dispatch.GAP, \
        f"invalid M2 row reached another disposition: {p['reason']!r}, {p['detail']!r}"


# ------------------------------------------------------------------------------------------------ D2 loader
def test_capture_schema(tmp_path):
    """D2 loader. Required: "Validate the capture writer's part schemas before returning the joint documents. An
    invalid per-game part must become one weighted reconstruction refusal." Probe `capture_schema`: a pinned campaign
    (`_campaign`, one game) whose hidden part is rewritten with schema "wrong/hidden" and re-pinned in a re-pinned
    capture index. `docs_of(Pins(record))(copy, deal)` must not return the documents (None).
    Guard (green now): the clean pinned game's documents are returned."""
    folder = tmp_path / "capture-schema"
    games = writers._games(1)
    record, paths = writers._campaign(folder, games)
    c, d, _ = games[0]
    assert loaders.docs_of(loaders.Pins(record))(c, d), "guard: the clean pinned game was refused"
    hidden = paths[(c, d)]["hidden"]
    doc = json.loads(gzip.decompress(hidden.read_bytes()))
    doc["schema"] = "wrong/hidden"
    hidden.write_bytes(gzip.compress(json.dumps(doc).encode()))
    index = Path(record["capture_index"]["path"])
    parsed = json.loads(index.read_text())
    parsed["games"][0]["parts"]["hidden"] = writers._pin(hidden)
    index.write_text(json.dumps(parsed))
    record["capture_index"] = writers._pin(index)
    assert loaders.docs_of(loaders.Pins(record))(c, d) is None, "wrong capture schema accepted by pinned loader"


# ------------------------------------------------------------------------------------------------ D3
def test_uncovered_capture_root(tmp_path):
    """D3. Required: "Production timing and scoring must derive the worker roots from the verified pins or refuse
    incomplete coverage before spawn. Use the same verified inputs for the units, allocation, ledger and output deny
    roots. A synthetic end-to-end check of that entry point is enough." Probe `uncovered_capture_root`: a pinned
    campaign whose capture lives under a relocated root; a timing launch through `main` on the pinned ledger. Either
    no launch happens, or the roots the launch receives cover the relocated capture root (the root or an ancestor)."""
    folder = tmp_path / "root-boundary"
    capture = folder / "relocated-capture"
    record, _ = writers._campaign(folder, writers._games(1), capture_root=capture)
    pins = loaders.Pins(record)
    u, = r1._todo(["unit"])
    u.update(ok=True, hash="1", rule="K2")
    units = folder / "dispatch-input.json"
    units.write_text(json.dumps([u]))
    seen = []

    def launch(mode, todo, D, workers, limit, roots, *args, **kwargs):
        seen.extend(roots)
        return "interrupted", {}

    with patch.object(dispatch, "_launch", side_effect=launch):
        _main(["timing", "--units", str(units), "--workers", "1", "--cap-seconds", "60",
               "--ledger", str(pins.ledger), "--out", str(folder / "OUT")])
    assert not seen or any(capture.resolve().is_relative_to(p) for p in seen), seen


# ------------------------------------------------------------------------------------------------ D4
def test_receipt_changed_after_timing(tmp_path):
    """D4. Required: "Bind the manifest and actual timing execution settings to the completed launch charge."
    Probe `receipt_changed_after_timing`: after a genuine timing launch, one unit's cash changes by 10 and the
    receipt's manifest digest is changed to match. `write_dlog` must refuse it (ValueError naming "manifest") under
    the existing charge.
    Guard (`dlog_guardrails`, green now): the changed units with the genuine receipt are refused ("did not time this
    full-cap manifest")."""
    receipt, args, allocation, kw, _ = _timer(tmp_path / "changed-receipt")
    units = copy.deepcopy(kw["units"])
    units[0]["public"]["game/dollars"] += 10
    _refused(lambda: dlog.write_dlog(receipt, args.ledger, allocation, **(kw | {"units": units})),
             "did not time this full-cap manifest")
    altered = dict(receipt, units_sha256=dispatch.rc.sha(units))
    _refused(lambda: dlog.write_dlog(altered, args.ledger, allocation, **(kw | {"units": units})), "manifest")


def test_scoring_changed_after_timing(tmp_path):
    """D4. Required: "At full caps require the ordered passing timing list and scoring manifest to match the timed
    manifest. ... Validate scoring inputs against the frozen reallocation and preparation." Probe
    `scoring_changed_after_timing`: the genuine receipt intact, the scoring manifest's first unit's cash +10 and the D
    log's `units_sha256` recomputed for it. `verify_dlog` must refuse (ValueError naming "manifest").
    Guards (`dlog_guardrails`, green now): the genuine D log verifies; a forecast x 100 is refused ("forecast"); at
    the full caps D 128 with a consistent forecast in place of D 256 is refused ("largest D")."""
    receipt, args, _, kw, doc = _timer(tmp_path / "changed-scoring")
    dispatch.verify_dlog(doc, kw["units"], args)
    _refused(lambda: dispatch.verify_dlog(dict(doc, forecast_seconds=doc["forecast_seconds"] * 100), kw["units"],
                                          args), "forecast")
    assert doc["D"] == 256, f"test construction: D {doc['D']}"
    _refused(lambda: dispatch.verify_dlog(dict(doc, D=128, forecast_seconds=doc["forecast_seconds"] / 2),
                                          kw["units"], args), "largest D")
    units = copy.deepcopy(kw["units"])
    units[0]["public"]["game/dollars"] += 10
    altered = dict(doc, units_sha256=dispatch.rc.sha(units))
    assert doc["timing_units_sha256"] == dispatch.rc.sha(kw["units"])
    _refused(lambda: dispatch.verify_dlog(altered, units, args), "manifest")


def test_portable_missing_provenance(tmp_path):
    """D4 (call 6). Required: "Require the production fields for any successful receipt, and check the embedded
    charge and full-cap evidence without consulting the current host. Keep a separately validated shortfall with no
    receipt where the frozen rule requires one." Probe `portable_missing_provenance`: the genuine receipt with
    `RECEIPT_BINDING_KEYS` (manifest, runtime, charge) removed, the D log's receipt and digest updated and its charge
    row deleted. `verify_receipt` must refuse (ValueError naming "provenance").
    Guard (green now): the genuine receipt and D log pass `verify_receipt`."""
    receipt, _, _, _, doc = _timer(tmp_path / "portable-provenance")
    dlog.verify_receipt(receipt, doc)
    stripped = {k: v for k, v in receipt.items() if k not in dispatch.RECEIPT_BINDING_KEYS}
    changed = dict(doc, receipt=stripped, receipt_sha256=dispatch.rc.sha(stripped))
    del changed["charge"]
    _refused(lambda: dlog.verify_receipt(stripped, changed), "provenance")


def test_launcher_pin_boundary(tmp_path):
    """D4 (ruling 6). Required: "Compare every launch and writer ledger path to the independent campaign pin before
    work. Checking a path against the receipt it just issued cannot enforce ruling 6." Probe `launcher_pin_boundary`:
    a pinned campaign, and a byte-identical copy of its host ledger at another path. A timing launch through `main` on
    the copy must not launch.
    Guards (`dlog_guardrails`, green now): relative to an existing receipt, `write_dlog` and `verify_dlog` refuse a
    byte-identical copy of the ledger ("pinned host ledger")."""
    receipt, args, allocation, kw, doc = _timer(tmp_path / "guardrails")
    copied = args.ledger.with_name("copy.jsonl")
    copied.write_bytes(args.ledger.read_bytes())
    _refused(lambda: dlog.write_dlog(receipt, copied, allocation, **kw), "pinned host ledger")
    _refused(lambda: dispatch.verify_dlog(doc, kw["units"], SimpleNamespace(**(vars(args) | {"ledger": copied}))),
             "pinned host ledger")

    folder = tmp_path / "pin-boundary"
    record, _ = writers._campaign(folder, writers._games(1))
    pins = loaders.Pins(record)
    u, = r1._todo(["unit"])
    u.update(ok=True, hash="1", rule="K2")
    units = folder / "dispatch-input.json"
    units.write_text(json.dumps([u]))
    wrong_ledger = folder / "wrong-ledger.jsonl"
    wrong_ledger.write_bytes(pins.ledger.read_bytes())
    fake = r1._FakeLaunch()
    argv = ["timing", "--units", str(units), "--workers", "1", "--cap-seconds", "60"]
    with patch.object(dispatch, "_launch", fake):
        _main(argv + ["--ledger", str(wrong_ledger), "--out", str(folder / "alternate-ledger")])
    assert not fake.calls, "timing accepted a copy instead of the campaign's pinned host ledger"


# ------------------------------------------------------------------------------------------------ D5
def test_nonmaximal_shrink(tmp_path):
    """D5. Required: "Require the largest fitting cap from trusted frozen frames at scoring admission, or bind
    admission to an independently pinned writer result that proves it. Reuse `choose_D` with the fixed receipt."
    (A6: the shrink takes the largest cap that fits.) Probe `nonmaximal_shrink`: a real 25-unit full-cap allocation,
    a 20-unit timing list charging 20 s of a 30 s cap; the writer shrinks. A coherent D log at cap 1 (`assemble` over
    `allocate(frames, 1, 1)`, its units, and a forecast of one second per unit) must be refused by `verify_dlog`
    (ValueError naming "largest").
    Guards: the frozen writer picks D 32 at a cap strictly between 1 and 600 (green now); the writer's own shrink D
    log verifies against its scoring units."""
    frame = [alloc.Unit("K2", 1, deal, "A8-Boss", "loss", 1.0) for deal in range(1, 26)]
    frames = {"K2": alloc.RuleFrames(frame, [], [])}
    folder = tmp_path / "shrink"
    receipt, args, _, kw, doc = _timer(folder, cap=30.0, wall=20.0, frames=frames)
    assert doc["D"] == 32 and 1 < doc["loss_cap"] < 600, doc["loss_cap"]
    dispatch.verify_dlog(doc, json.loads((folder / "scoring.json").read_text()), args)
    smaller = alloc.allocate(frames, 1, 1)
    units = r1._unit_rows(smaller)
    core = dict(doc, loss_cap=1, clear_cap=1, work_units=len(units), forecast_seconds=float(len(units)))
    altered = dlog.assemble(core, receipt=receipt, allocation=smaller, timing_units=kw["units"], units=units,
                            ledger=args.ledger, cap_seconds=args.cap_seconds)
    _refused(lambda: dispatch.verify_dlog(altered, units, args), "largest")


# ------------------------------------------------------------------------------------------------ D6
def test_unit_inconsistent_pair(tmp_path):
    """D6. Required: "A complete record also needs meaningful score fields. ... `unit_inconsistent_pair` checks a
    non-finite cash difference and a save on an uncleared cell. Refuse each before publish and resume." Probe
    `unit_inconsistent_pair`: the stored unit of a valid worker output (`_complete_worker`), then (1) the first bank-A
    pair's cash difference NaN, (2) its treatment's first cell "not_cleared" with a save. `validate_unit` (the
    portable validator; publish and resume use the same `unit_problems`) must refuse each.
    Guard (green now): the unchanged stored unit validates."""
    units, _, _, _ = _bound_setup(tmp_path / "corrupt-unit")
    u, = units
    worker = _complete_worker(u["descriptor"]["token"], 32)
    doc = dispatch._unit_doc(u, worker, 32)
    bound = {"unit": u, "D": 32}
    dispatch.validate_unit(doc, bound)
    invalid = []
    for member in ("NaN cash difference", "save on uncleared cell"):
        changed = copy.deepcopy(doc)
        pair = changed["pairs"]["A"][0]
        if member == "NaN cash difference":
            pair["cash_diff"] = float("nan")
        else:
            pair["treatment"]["results"][changed["cells"][0]].update(outcome="not_cleared", save=True)
        try:
            dispatch.validate_unit(changed, bound)
        except ValueError:
            continue
        invalid.append(member)
    assert not invalid, invalid


def _echo_worker(path: Path):
    def worker(_):
        return [sys.executable, "-c", "import sys; from pathlib import Path; sys.stdin.buffer.read(); "
                "sys.stdout.buffer.write(Path(sys.argv[1]).read_bytes())", str(path)]
    return worker


def test_timing_incomplete_pairs(tmp_path):
    """D6 (call 2). Required: "Check timing worker completion against the complete draw schema before accepting its
    charge for D, then discard the timing outcomes." Probe `timing_incomplete_pairs`: a timing launch whose worker (a
    real child) returns the right token and D = 32 records per bank, each an empty object. `_timing` must not exit 0.
    Guards: the `_timer` setup's timing of valid records exits 0 (green now); the same real-child harness returning a
    `_complete_worker` output exits 0 with a complete receipt."""
    base = tmp_path / "incomplete-timing"
    units, args, _, _ = _bound_setup(base)
    u, = units
    good_out = _out(base, "valid")
    good = good_out / "worker.bin"
    good.write_bytes(json.dumps(_complete_worker(u["descriptor"]["token"], 32)).encode())
    with patch.object(dispatch, "worker_argv", _echo_worker(good)):
        assert dispatch._timing(args, units, good_out, [], 7.5) == 0, "guard: valid timing records refused"
    assert json.loads((good_out / "timing_receipt.json").read_text())["complete"], "guard: receipt not complete"

    out = _out(base, "fresh")
    raw = json.dumps({"token": u["descriptor"]["token"], "pairs": {b: [{} for _ in range(32)]
                                                                  for b in dispatch.BANKS}}).encode()
    w = out / "worker.bin"
    w.write_bytes(raw)
    spent = sum(float(r["wall_seconds"]) for r in dispatch._jsonl(Path(args.ledger)))
    with patch.object(dispatch, "worker_argv", _echo_worker(w)):
        code = dispatch._timing(args, units, out, [], spent)
    assert code != 0, "timing marked shape-only empty pair records as complete"


# ------------------------------------------------------------------------------------------------ D7
def test_deadline_during_power_probe(tmp_path):
    """D7. Required: "Budget enforcement must stay live while probing power and processing results, so an active
    worker is stopped at the deadline within the runner's polling interval." Probe `deadline_during_power_probe`: a
    deterministic clock; one running worker; a 0.5 s limit; POWER_EVERY 0.125 s; every power probe after the first
    advances the clock by 2 s. The launch must end "capped" with the worker killed by 0.625 simulated seconds (at
    `b50b576b5` it is killed at 2.125 s)."""
    out = _out(tmp_path, "deadline-probe")
    clock, kills = [0.0], []
    u, = r1._todo(["running"])

    def spawn(*_):
        return SimpleNamespace(unit=u, t0=clock[0], ended=lambda: kills[0], kill=lambda: kills.append(clock[0]),
                               signal=lambda _: None, p=SimpleNamespace(poll=lambda: None, pid=1), box={})

    def power():
        if clock[0] > 0:
            clock[0] += 2
        return True, "AC"

    with patch.object(dispatch, "_Proc", side_effect=spawn), patch.object(dispatch, "power", power), \
            patch.object(dispatch, "POWER_EVERY", 0.125), patch.object(dispatch.time, "monotonic", lambda: clock[0]), \
            patch.object(dispatch.time, "sleep", lambda _: clock.__setitem__(0, clock[0] + 0.125)):
        status, _ = dispatch._launch("run", [u], 32, 1, 0.5, [], out, out / "ledger.jsonl", lambda *_: True)
    assert status == "capped" and kills and kills[0] <= 0.625, (status, kills)


# ------------------------------------------------------------------------------------------------ isolation
def _two_crashes(out: Path, errs: tuple[bytes, bytes]):
    ledger = out / "ledger.jsonl"
    todo = r1._todo(["ordinary-crash", "isolation-crash"])

    def spawn(u, *_):
        err = errs[0] if u is todo[0] else errs[1]
        return SimpleNamespace(unit=u, t0=0.0, ended=lambda: 0.1, kill=lambda: None,
                               p=SimpleNamespace(poll=lambda: 1, pid=1, returncode=1),
                               thread=SimpleNamespace(join=lambda: None), box={"err": err})

    with patch.object(dispatch, "_Proc", side_effect=spawn), \
            patch.object(dispatch.time, "monotonic", return_value=0.1), \
            patch.object(dispatch.time, "sleep", return_value=None):
        status, _ = dispatch._launch("run", todo, 32, 2, 10, [], out, ledger, lambda *_: False)
    return status, ledger


def test_isolation_after_other_worker_failure(tmp_path):
    """Isolation (call 3). Required: "Inspect failed completions through teardown and preserve any reported isolation
    error in the ledger disposition and exit. Keep the retryable disposition for routine crashes alone." Probe
    `isolation_after_other_worker_failure`: two workers end together; the first raises a routine error, the second
    the isolation AssertionError. The launch is "failed" and the host ledger records the isolation failure
    (`_fatal`).
    Guards: two routine crashes leave no fatal row (retryable); `isolation_stops_new_outputs` (green now): after an
    isolation failure in a real child, fresh run and timing OUTs on the same ledger refuse without a launch and name
    the isolation failure in their exit."""
    status, ledger = _two_crashes(_out(tmp_path, "routine"), (b"RuntimeError: ordinary crash",
                                                              b"RuntimeError: another ordinary crash"))
    assert status == "failed" and not dispatch._fatal(dispatch._jsonl(ledger)), "guard: a routine crash became fatal"

    units, args, out, _ = _bound_setup(tmp_path / "new-output")
    child = [sys.executable, "-c", "import sys; sys.stdin.buffer.read(); "
             "raise AssertionError('isolation_state changed around the control continuation')"]
    with patch.object(dispatch, "worker_argv", return_value=child):
        assert dispatch._run(args, units, out, [], 7.5, 0) != 0
    assert dispatch._fatal(dispatch._jsonl(Path(args.ledger))), "guard: the isolation failure was not recorded"
    for name, call in (("run", dispatch._run), ("timing", dispatch._timing)):
        fresh = _out(tmp_path / "new-output", f"{name}-fresh")
        launch = r1._FakeLaunch(lambda u: b"")
        with patch.object(dispatch, "_launch", launch):
            assert call(args, units, fresh, [], 8, *([0.5] if name == "run" else [])) != 0
        assert not launch.calls, f"guard: {name} launched after an isolation failure"
        assert "isolation failure" in json.loads((fresh / "exit.json").read_text())["error"]

    status, ledger = _two_crashes(_out(tmp_path, "concurrent-failure"),
                                  (b"RuntimeError: ordinary crash", b"AssertionError: isolation_state changed"))
    assert status == "failed"
    assert dispatch._fatal(dispatch._jsonl(ledger)), "the first failure hid another worker's isolation assertion"


# ------------------------------------------------------------------------------------------------ storage
def test_timing_disk_cap(tmp_path):
    """Storage. Required: "Apply the same pinned cumulative limit to timing and scoring, with headroom for actual
    write peaks and diagnostics." Probe `timing_disk_cap`: a host output (`--host-output`) already holding 70,000
    bytes against a 70,000-byte cap; a timing launch to a fresh OUT must not spawn.
    Guard (`disk_cap_resume`, green now): a scoring OUT whose first launch held a 50,000-byte cap refuses a resume at
    a raised cap ("raised") with no launch."""
    units, args, out, _ = _bound_setup(tmp_path / "disk-resume")
    args.disk_cap_bytes = 50_000
    failed = r1._FakeLaunch(lambda u: b"malformed")
    with patch.object(dispatch, "_launch", failed):
        dispatch._run(args, units, out, [], 7.5, 0)
    assert failed.calls and (out / "binding.json").exists()
    args.disk_cap_bytes += 1
    again = r1._FakeLaunch(lambda u: r1._worker_out(u["descriptor"]["token"], 32))
    with patch.object(dispatch, "_launch", again):
        assert dispatch._run(args, units, out, [], 7.5, 0) != 0
    assert not again.calls and "raised" in json.loads((out / "exit.json").read_text())["error"]

    base = tmp_path / "disk-timing"
    units, args, _, _ = _bound_setup(base)
    out = _out(base, "another-timing")
    prior = _out(base, "prior-output")
    (prior / "prior.bin").write_bytes(b"a" * 70_000)
    args.host_output = [str(prior)]
    args.disk_cap_bytes = 70_000
    launch = r1._FakeLaunch(lambda u: r1._worker_out(u["descriptor"]["token"], 32))
    with patch.object(dispatch, "_launch", launch):
        dispatch._timing(args, units, out, [], 7.5)
    assert not launch.calls, "timing spawned with cumulative output already at cap"


def test_disk_replacement_peak(tmp_path):
    """Storage (call 9). Required: "Apply the same pinned cumulative limit ... with headroom for actual write peaks
    and diagnostics. ... The inventory must ... include transient publication bytes." Probe `disk_replacement_peak`:
    a 50,000-byte cap; an existing unit file sized so that the host total plus the new payload, before the old file
    is replaced, passes the cap while the total after replacement does not. Every publication attempted
    (`_publish`, patched to record the peak: host bytes now plus the new payload) must stay within the cap (at
    `b50b576b5` admission permits a peak of 50,683 bytes)."""
    units, args, out, _ = _bound_setup(tmp_path / "disk-peak")
    u, = units
    args.disk_cap_bytes = 50_000
    with patch.object(dispatch, "_launch", r1._FakeLaunch()):
        dispatch._run(args, units, out, [], 7.5, 0)
    raw = json.dumps(_complete_worker(u["descriptor"]["token"], 32)).encode()
    stored = dispatch._unit_doc(u, json.loads(raw), 32)
    data = gzip.compress(json.dumps(stored, sort_keys=True, separators=(",", ":")).encode(), mtime=0)
    old_path = dispatch.unit_path(out, u["unit"])
    _, other_bytes = dispatch._inventory(args, out)
    old_path.write_bytes(b"x" * (args.disk_cap_bytes - other_bytes - dispatch._out_size(out) - len(data) // 2))
    attempted = []

    def publish(path, payload):
        attempted.append(other_bytes + dispatch._out_size(out) + len(payload))

    with patch.object(dispatch, "_launch", r1._FakeLaunch(lambda _: raw)), \
            patch.object(dispatch, "_publish", side_effect=publish):
        dispatch._run(args, units, out, [], 7.5, 0)
    assert all(peak <= args.disk_cap_bytes for peak in attempted), attempted


def test_disk_untracked_attempt(tmp_path):
    """Storage (call 9). Required: "The inventory must cover disk outputs from timing and launches that wrote
    artifacts without a worker charge ... Retain those paths in the host inventory." Probe `disk_untracked_attempt`:
    a scoring OUT refused before any spawn at a 1-byte cap still holds its exit artifact; a fresh OUT on the same
    ledger, at a cap equal to the other inventory plus that OUT's bytes, must not launch.
    Guard (green now): the first attempt spawns nothing and writes `exit.json`."""
    base = tmp_path / "disk-untracked"
    units, args, out, _ = _bound_setup(base)
    denied = r1._FakeLaunch()
    args.disk_cap_bytes = 1
    with patch.object(dispatch, "_launch", denied):
        assert dispatch._run(args, units, out, [], 7.5, 0) != 0
    assert not denied.calls and (out / "exit.json").is_file()
    _, old_bytes = dispatch._inventory(args, out)
    fresh = _out(base, "fresh")
    args.disk_cap_bytes = old_bytes + dispatch._out_size(out)
    launched = r1._FakeLaunch()
    with patch.object(dispatch, "_launch", launched):
        dispatch._run(args, units, fresh, [], 7.5, 0)
    assert not launched.calls, "a new scoring OUT ignored the artifacts from the first no-spawn attempt"
