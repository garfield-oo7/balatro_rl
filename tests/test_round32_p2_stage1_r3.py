"""Round 32 Phase 2 stage 1, code review r3 (Sol, the last round): acceptance tests for the gate items of
`notes/decisions/advisor/round32_p2s1_code_review_sol_r3.md` (G1, G2, G4, G5, G6a, G6b, G6c; CHANGE rulings on calls
1, 6 and 10).

These tests are the bar for the r3 gate fix. They were written before the fix and shown red at the r2-fix gate
(`f5b764cd6`; later commits add notes and other suites only). The fix child makes them pass without editing an
assertion; Sol's r3 probe script (`round32/facts/p2s1_cr_sol3/probe.py`) is rerun as the second half of acceptance.
Each test encodes one item's property as a family: Sol's probe case is one member, further members vary it, and
positive members (what the property must still accept) sit in the same family. A test fails once, with a message that
starts with its item.

Data (A3 v3 item 1 firewall, A5 Freeze reading 4): synthetic records, synthetic dispatcher OUTs in temporary folders,
Sol's synthetic Check 2 layout and a writer-shaped layout from a Round 24 exit. Opening any path under
`runs/round32_phase1/phase1_mac` raises during every test. Helpers come from the r1 and r2 test files (imported by
alias, never edited).

Claims (call 2 ruling). Every scenario that reaches `run` points the claim registry at its own fresh scratch folder,
named with a random suffix so it stays distinct across runs and reboots: in this process by patching
`gate._claims_root`, in a subprocess driver by assigning it. Two runs of one scenario share that registry. The
synthetic OUTs of different scenarios hold the same accepted content, so without this a content-keyed claim would
join them.

Interfaces bound here (names the frozen tests and probes already pin are kept: `run(*, verdict, capture, replay_list,
campaign_log)`, the module-level `compute` called by `run` after the claim, `_check1`, `_check2`, `compare_check1`,
`compare_evaluation`, `input_snapshot`, `GateRefused`, `REPLAY_LIST`, the `gate_retry` row and the `.started` marker
beside the verdict):

K0 (call 2) `gate._claims_root()` returns the folder of the persistent claim registry; a caller may replace it.
K1 (G1) Check 1 (`compare_check1`) validates each fixture helper before comparing: `type` is an int (not a bool, float
   or string) naming Reroll, SellCard or BuyCard; `entity_sid` is None for a Reroll and an int (not a bool, float or
   string) for a sale or buy. A helper outside that domain is never "equal". Check 2 holds the same domain for the
   archived helpers.
K2 (G2) `_check2` returns "ambiguous" when more than one decision row of the records document sits at the bound row's
   full capture point [copy, deal, step, order, kind], whatever their row numbers.
K3 (G4) Through `compute`, the fresh population is incomplete (`verdict["fresh_set"]["incomplete"]` truthy, the
   verdict not passing) when an accepted, non-excluded game holds an evaluation whose qualification is not
   established: its eligible set is short of `pairs_legal` minus the `inel_*` counts (also after R stopped at
   `current_fail`) and its present rows do not qualify it; its firing's evaluations are not exactly k = 0 ..
   `evaluations` - 1; a pair's `buy_key` is not a nonempty string; or the game's verified coverage receipt fails the
   `firings` or `values` field. The comparisons of the known members are kept.
K4 (G5) `run` (the programmatic entry) refuses with GateRefused unless it can establish that the code of every
   `scripts/` module imported at or after the gate's import, and of every module already loaded whose bytecode is
   still on disk at that moment, is the compile of its verified source. Bytecode changed, moved or removed after
   that moment does not change the answer. One way: importing the gate installs the source-only loader before it
   imports any other `scripts/` module, and records the provenance of modules loaded before it.
K5 (G6a) Claim identity is a function of the canonical verified inputs. A ledger row's line path enters only as the
   basename the acceptance reader uses, and the row's JSON layout does not enter. Accepted sets that differ still get
   distinct claims.
K6 (G6b) The published verdict is computed from the input snapshot claimed at the start: its `accepted_games` and
   fresh members are that snapshot's, or the run is refused and publishes nothing. Once a verdict has been renamed
   onto its path, the registry records the publication, even when the process dies right after the rename and the
   verdict file is later moved or removed: no retry reaches `compute`. A crash before any verdict is published
   still admits the one retry.
K7 (G6c, call 1) `run` refuses (GateRefused or ValueError) when `capture` is not an existing directory, even with no
   acceptance ledger, before any claim or marker. Creating the directory then admits attempt 1.

Not encoded: a firing missing altogether from a records document whose coverage receipt passes `firings` (the
review names the receipt-bound inventory as the evidence, and the synthetic receipt vouches for it), a
consistent archive that recounts a dropped pair as ineligible, and a stale module whose bytecode was removed before
the gate was imported (nothing on disk then tells its origin).

Cross-round note for the coordinator: under K5, the r2 tests `test_G6b_retry_binds_the_verified_input_snapshot` and
`test_G6c_an_invalid_out_never_spends_the_claim`, and Sol's r3 probes (`copied_nonempty_out`,
`disappeared_verdict_after_rename`, `transient_out_replacement`, `corrupt_receipt_can_be_restored`), run several
OUTs with the same synthetic content through the real registry. Measured at f5b764cd6: `R1._gz` compresses with
mtime 0, so two such OUTs built at any time give equal ledger rows once the line path is cut to its basename. Their
content differs only by the temporary-path prefix that K5 removes, so under a correct K5 fix they always share one
claim (the second OUT is refused), within one run and across runs.
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import importlib
import json
import os
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tests", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import round32_capture as rc  # noqa: E402
import test_round32_p2_stage1_r1 as R1  # noqa: E402  (helpers only, by alias)
import test_round32_p2_stage1_r2 as R2  # noqa: E402  (helpers only, by alias)

T = R1.T
PRODUCTION = os.path.join("round32_phase1", "phase1_mac")
NONQ = R1.NONQ
GOOD = T.GOOD

ITEMS = {
    "G1": "Check 1 must validate each helper's integer or null identity before comparing",
    "G2": "Check 2 must bind a unique decision row at the full capture point",
    "G4": "an evaluation whose qualification is not established must leave the fresh population incomplete",
    "G5": "the programmatic entry must establish that every loaded scripts/ module runs its verified source",
    "G6a": "claim identity must come from canonical verified inputs, not unused receipt path text",
    "G6b": "the verdict must come from the claimed snapshot, and publication must be recorded durably",
    "G6c": "the gate must require and bind an existing capture directory before spending the claim",
}


# ------------------------------------------------------------------------------------------------ firewall
_FW = {"on": False}


def _audit(event, args):
    if event != "open" or not _FW["on"] or not args:
        return
    p = args[0]
    if isinstance(p, (str, bytes, os.PathLike)) and PRODUCTION in os.fsdecode(p):
        raise PermissionError(f"A3 item 1 firewall: an r3 test opened the Phase 1 production path {os.fsdecode(p)}")


sys.addaudithook(_audit)


@pytest.fixture(autouse=True)
def _firewall():
    _FW["on"] = True
    try:
        yield
    finally:
        _FW["on"] = False


def _gate(item: str, *attrs: str):
    try:
        m = importlib.import_module("round32_replay_gate")
    except Exception as e:  # noqa: BLE001
        pytest.fail(f"{item}: scripts/round32_replay_gate.py cannot be imported ({type(e).__name__}: {e}); "
                    f"{ITEMS[item]}", pytrace=False)
    if missing := [a for a in attrs if not hasattr(m, a)]:
        pytest.fail(f"{item}: round32_replay_gate lacks {missing}; {ITEMS[item]}", pytrace=False)
    return m


def _verdict(item: str, bad: list, total: int, what: str) -> None:
    assert not bad, f"{item}: {len(bad)} of {total} {what}; {ITEMS[item]}. First: {bad[:6]}"


# ------------------------------------------------------------------------------------------------ scratch and claims
def _scratch(base: Path, name: str) -> Path:
    """A fresh folder whose name carries a random suffix (call 2: distinct across runs and reboots)."""
    d = Path(base) / f"{name}-{uuid.uuid4().hex[:12]}"
    d.mkdir(parents=True)
    return d


@contextlib.contextmanager
def _registry(gate, base: Path):
    """The claim registry of one scenario (K0): a fresh folder, shared by every run inside the block."""
    root = _scratch(base, "claims") / "round32-gate-claims"
    with patch.object(gate, "_claims_root", lambda: root):
        yield root


def _go(gate, verdict: Path, capture: Path, log: Path) -> str:
    try:
        gate.run(verdict=verdict, capture=capture, replay_list=gate.REPLAY_LIST, campaign_log=log)
    except (gate.GateRefused, ValueError, FileExistsError):
        return "refused"
    except Exception as e:  # noqa: BLE001
        return f"raised {type(e).__name__}: {str(e)[:80]}"
    return "ran"


def _accept(out: Path, doc: dict) -> None:
    R1._accept(out, int(doc["copy"]), int(doc["deal"]), {"records": R1._gz(doc)})


def _ledger(out: Path) -> list:
    return [json.loads(x) for x in (out / "ledger.jsonl").read_text().splitlines() if x.strip()]


def _write_ledger(out: Path, rows: list, **dumps) -> None:
    (out / "ledger.jsonl").write_text("".join(json.dumps(r, **(dumps or {"sort_keys": True})) + "\n" for r in rows))


def _case(base: Path, name: str, docs: list) -> tuple:
    """(OUT, campaign log, verdict folder): an OUT accepting `docs`, its log and verdicts in sibling folders."""
    d = _scratch(base, name)
    out = d / "OUT"
    (out / "capture").mkdir(parents=True)
    for doc in docs:
        _accept(out, doc)
    (d / "logs").mkdir()
    (d / "verdicts").mkdir()
    return out, R1._freeze_log(d / "logs" / "campaign.tsv"), d / "verdicts"


# ------------------------------------------------------------------------------------------------ G1
def test_G1_helper_identity_domain_is_checked_before_comparison():
    """G1 (review r3 G1, call 8): on the swap firing (Reroll, sale of 12, buy of 41) and the two-reroll firing, the
    archived helpers compare "equal" in Check 1 and in Check 2 at every k. A helper whose action type gains a fraction
    and whose entity id becomes a float (Sol's probe: the sale), whose type alone is fractional, an integral float or
    a string, or whose sale or buy entity is a float or a string, is never "equal": in Check 1 when the fixture trace
    carries it, in Check 2 at every k when the archived firing does."""
    gate = _gate("G1", "compare_check1", "compare_evaluation")
    cases = {"swap": T._swap_case(), "reroll": R1._reroll_case()}
    bad, total = [], 0
    for name, (firing, pairs, got) in cases.items():
        fx = {"pre_hash": "initial", "stop": firing["stop"], "helper_trace": copy.deepcopy(firing["helpers"])}
        trace = R2._trace(gate, firing["helpers"], firing["stop"])
        ks = range(len(firing["evals"]))
        assert R2._c1_status(gate, fx, trace) == "equal" and \
            all(R1._cmp_status(gate, firing, k, pairs, got[k]) == "equal" for k in ks), \
            f"G1 test construction: the {name} firing is not equal as built"
        muts = []
        for i, h in enumerate(firing["helpers"]):
            t = int(h["type"])
            if name == "swap" and t == rc.SELL_JOKER:
                muts.append((f"probe: helper {i} type + 0.5, entity_sid float",
                             lambda x, i=i: x[i].update(type=x[i]["type"] + 0.5,
                                                        entity_sid=float(x[i]["entity_sid"]))))
            muts += [(f"helper {i} type + 0.5", lambda x, i=i: x[i].update(type=x[i]["type"] + 0.5)),
                     (f"helper {i} type {float(t)}", lambda x, i=i, t=t: x[i].update(type=float(t))),
                     (f"helper {i} type '{t}'", lambda x, i=i, t=t: x[i].update(type=str(t)))]
            if t != rc.REROLL:
                sid = h["entity_sid"]
                muts += [(f"helper {i} entity_sid {float(sid)}",
                          lambda x, i=i, s=sid: x[i].update(entity_sid=float(s))),
                         (f"helper {i} entity_sid '{sid}'", lambda x, i=i, s=sid: x[i].update(entity_sid=str(s)))]
        for label, fn in muts:
            f1 = copy.deepcopy(fx)
            fn(f1["helper_trace"])
            total += 1
            if (s := R2._c1_status(gate, f1, trace)) == "equal":
                bad.append(f"{name} Check 1, {label}: equal")
            f2 = copy.deepcopy(firing)
            fn(f2["helpers"])
            for k in ks:
                total += 1
                if (s := R1._cmp_status(gate, f2, k, pairs, got[k])) == "equal":
                    bad.append(f"{name} Check 2 k={k}, {label}: {s}")
    _verdict("G1", bad, total, "malformed helper members compared equal")


# ------------------------------------------------------------------------------------------------ G2
def test_G2_one_decision_row_per_full_capture_point():
    """G2 (review r3 G2): on Sol's synthetic Check 2 layout (k = 0) and the writer-shaped layout from a Round 24
    firing (every k), a second decision row at the bound row's full point [copy, deal, step, order, kind] makes
    `_check2` return "ambiguous": with the next row number (Sol's probe), with an unused row number appended or
    inserted first, and with another artifact reference. The writer layout's other decision rows (other points)
    leave the unchanged comparison "equal"."""
    pm = importlib.import_module("round32_p2_map")
    gate = _gate("G2", "_check2")
    T._need_dev()
    layouts = [("Sol's layout", *R1._g2_docs(pm), 1)]
    real = R1._g2_real_firing()
    assert real, "G2 test construction: no Round 24 full board whose firing rerolls"
    layouts.append(("writer-shaped layout", *real))
    bad, total = [], 0
    for name, docs, key, deal, n in layouts:
        decisions = docs["records"]["decisions"]
        fresh = max(r["row"] for r in decisions) + 1000
        for k in range(n):
            assert R1._g2_status(gate, docs, key, k, deal) == "equal", f"G2 test construction: {name} k={k}"
            want = next(f for f in docs["records"]["rr_firings"] if f["key"] == key)["evals"][k]["decision_row"]
            i = next(j for j, r in enumerate(decisions) if r["row"] == want)
            row = decisions[i]
            others = [j for j in range(len(docs["public"]["records"])) if j != row["public_ref"]]
            muts = []
            if name == "Sol's layout":
                muts.append(("probe: the row repeated with the next row number",
                             lambda d: d.append({**row, "row": row["row"] + 1})))
            muts += [("the row repeated with an unused row number, appended",
                      lambda d: d.append({**row, "row": fresh})),
                     ("the row repeated with an unused row number, inserted first",
                      lambda d: d.insert(0, {**row, "row": fresh}))]
            if others:
                muts.append(("the row repeated with another public_ref",
                             lambda d: d.append({**row, "row": fresh, "public_ref": others[0]})))
            for label, fn in muts:
                d = copy.deepcopy(docs)
                fn(d["records"]["decisions"])
                total += 1
                if (s := R1._g2_status(gate, d, key, k, deal)) != "ambiguous":
                    bad.append(f"{name} k={k}, {label}: {s}, want ambiguous")
    _verdict("G2", bad, total, "decision-point members were judged wrongly")


# ------------------------------------------------------------------------------------------------ G4
def _rows_of(doc: dict, f: str, k: int) -> list:
    return [p for p in doc["r_pairs"] if (p["firing"], p["k"]) == (f, k)]


def _short(buy: str, k: int = 0):
    """Drop evaluation k's pair row buying `buy` and lower its archived `pairs` to match (Sol's probe: Fortune
    Teller)."""
    def mutate(doc):
        f = doc["rr_firings"][0]
        ev = f["evals"][k]
        row = next(p for p in _rows_of(doc, f["key"], k) if p["buy_key"] == buy)
        doc["r_pairs"].remove(row)
        ev["pairs"] -= 1
    return mutate


def _current_fail(doc):
    """R found eligible pairs, then the current board failed: outcome current_fail, no pair recorded."""
    f = doc["rr_firings"][0]
    ev = f["evals"][0]
    ev["outcome"] = "current_fail"
    ev["eval"].update(outcome="current_fail", current_attempt=1, current_fail=1)
    ev["pairs"] = 0
    doc["r_pairs"] = [p for p in doc["r_pairs"] if (p["firing"], p["k"]) != (f["key"], 0)]


def _drop_eval(k: int, renumber: bool = False):
    def mutate(doc):
        f = doc["rr_firings"][0]
        f["evals"] = [e for e in f["evals"] if e["k"] != k]
        doc["r_pairs"] = [p for p in doc["r_pairs"] if (p["firing"], p["k"]) != (f["key"], k)]
        if renumber:
            f["evaluations"] -= 1
            f["rerolls"] -= 1
    return mutate


def _clear_evals(doc):
    doc["rr_firings"][0]["evals"].clear()
    doc["r_pairs"].clear()


def _buy(value, which: str = "last", delete: bool = False):
    def mutate(doc):
        p = doc["r_pairs"][-1] if which == "last" else next(x for x in doc["r_pairs"] if x["buy_key"] == which)
        if delete:
            p.pop("buy_key")
        else:
            p["buy_key"] = value
    return mutate


def _flag(deal: int, field: str):
    """A verified acceptance receipt whose coverage field fails (the receipt re-bound in the ledger)."""
    def receipt(out: Path):
        rows = _ledger(out)
        row = next(r for r in rows if int(r["deal"]) == deal)
        p = out / row["coverage"]["file"]
        cov = json.loads(p.read_bytes())
        cov["fields"][field] = [f"synthetic {field} failure: an R pair's buy key is not the shelf card"]
        raw = json.dumps(cov).encode()
        p.write_bytes(raw)
        row["coverage"]["sha256"] = hashlib.sha256(raw).hexdigest()
        _write_ledger(out, rows)
    return receipt


def test_G4_unestablished_qualification_leaves_the_population_incomplete(tmp_path):
    """G4 (review r3 G4, calls 7 and 9): a synthetic OUT accepts a good game (2, 900110) and a suspect game (2, 900111);
    the comparisons are stubbed equal. Unchanged, the suspect leaves the population complete. Each member makes the
    verdict not pass with `fresh_set["incomplete"]` set, and keeps the good game's members:
    partial_consistent_pair_count (Sol's probe: the Fortune Teller row dropped and `pairs` lowered; a Satellite row;
    k = 1; R stopped at current_fail), removed_evaluation (Sol's probe: every evaluation of the firing gone; k = 1
    gone; k = 0 gone, with and without the counts lowered), unknown_buy_key (Sol's probe: the last buy key null; empty,
    an integer, a list, missing; a nonqualifying-looking evaluation's buy key null), and
    receipt_failed_selection_evidence (Sol's probe: a receipt failing `firings` on a nonqualifying game; `values`; on a
    qualifying game)."""
    gate = _gate("G4", "compute")
    sat = {**GOOD, "buys": ["j_greedy_joker", "j_satellite"]}
    two = [GOOD, GOOD]
    members = [
        ("probe partial_consistent_pair_count: Fortune Teller row dropped, pairs lowered", [GOOD],
         _short("j_fortune_teller"), None),
        ("Satellite row dropped, pairs lowered", [sat], _short("j_satellite"), None),
        ("k=1: Fortune Teller row dropped, pairs lowered", [NONQ, GOOD], _short("j_fortune_teller", 1), None),
        ("R stopped at current_fail before recording its eligible pairs", [GOOD], _current_fail, None),
        ("probe removed_evaluation: every evaluation of the firing removed", [GOOD], _clear_evals, None),
        ("k=1 removed with its rows", two, _drop_eval(1), None),
        ("k=0 removed with its rows", two, _drop_eval(0), None),
        ("k=0 removed, evaluations and rerolls lowered", two, _drop_eval(0, True), None),
        ("probe unknown_buy_key: the last buy key null", [GOOD], _buy(None), None),
        ("the Fortune Teller buy key empty", [GOOD], _buy("", "j_fortune_teller"), None),
        ("the Fortune Teller buy key an integer", [GOOD], _buy(7, "j_fortune_teller"), None),
        ("the Fortune Teller buy key a list", [GOOD], _buy(["j_fortune_teller"], "j_fortune_teller"), None),
        ("the Fortune Teller buy key missing", [GOOD], _buy(None, "j_fortune_teller", delete=True), None),
        ("a nonqualifying-looking evaluation's buy key null", [NONQ], _buy(None), None),
        ("probe receipt_failed_selection_evidence: firings fails, nonqualifying game", [NONQ], None,
         _flag(900111, "firings")),
        ("values fails, nonqualifying game", [NONQ], None, _flag(900111, "values")),
        ("firings fails, qualifying game", [GOOD], None, _flag(900111, "firings")),
        ("values fails, qualifying game", [GOOD], None, _flag(900111, "values")),
    ]
    good = T._synthetic_game(2, 900110, [GOOD])
    bad, total = [], 0
    for n, (name, specs, mutate, receipt) in enumerate(members):
        suspect = T._synthetic_game(2, 900111, specs)
        if n == 0 or specs != members[n - 1][1]:
            out, _, _ = _case(tmp_path, f"clean{n}", [good, copy.deepcopy(suspect)])
            v, _, _ = R1._compute(gate, out / "capture")
            assert isinstance(v, dict) and not v["fresh_set"]["incomplete"], \
                f"G4 test construction: the clean suspect {specs} is incomplete ({v if isinstance(v, str) else ''})"
        if mutate:
            mutate(suspect)
        out, _, _ = _case(tmp_path, f"m{n}", [good, suspect])
        if receipt:
            receipt(out)
            import round32_check as C
            assert C.accepted_games(out, "census"), f"G4 test construction: {name}: the receipt does not verify"
        total += 1
        v, _, c2 = R1._compute(gate, out / "capture")
        if isinstance(v, str):
            bad.append(f"{name}: no verdict ({v})")
            continue
        fs = v.get("fresh_set") or {}
        keep = R1._firing_keys(good) <= R1._members(v)
        if v.get("pass") is not False or not fs.get("incomplete") or not keep:
            bad.append(f"{name}: pass {v.get('pass')}, population {fs.get('population_size')}, gaps "
                       f"{len(fs.get('incomplete') or [])}, good members kept {keep}")
    _verdict("G4", bad, total, "members left the population complete or dropped known members")


# ------------------------------------------------------------------------------------------------ G5
_STALE_DRIVER = r"""
import importlib.util, py_compile, sys
from pathlib import Path
root, work, log, claims, name, mode = sys.argv[1:]
root, work = Path(root), Path(work)
scripts = root / "scripts"
sys.path.insert(0, str(scripts))
src = scripts / f"{name}.py"
cache = Path(importlib.util.cache_from_source(str(src)))
assert cache.is_relative_to(work), cache
altered = work / "altered.py"
altered.write_bytes(src.read_bytes() + b"\nROUND3_FROM_STALE_CACHE = True\n")
py_compile.compile(str(altered), cfile=str(cache), dfile=str(src), doraise=True,
                   invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
if mode == "before":
    __import__(name)
import round32_replay_gate as gate
if not getattr(sys.modules.get(name), "ROUND3_FROM_STALE_CACHE", False):
    print("source loaded")
    sys.exit(0)
if mode in ("moved", "before"):
    cache.rename(work / "saved.pyc")
elif mode == "deleted":
    cache.unlink()
elif mode == "replaced":
    cache.unlink()
    py_compile.compile(str(src), cfile=str(cache), doraise=True,
                       invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH)
gate._claims_root = lambda: Path(claims)
gate.compute = lambda *_: {"pass": True, "failures": [], "incomplete": []}
try:
    gate.run(verdict=work / "verdict.json", capture=work / "capture", replay_list=gate.REPLAY_LIST,
             campaign_log=Path(log))
except gate.GateRefused:
    print("refused")
else:
    print("published from stale import")
"""


def test_G5_programmatic_entry_refuses_code_it_cannot_trace_to_source(tmp_path):
    """G5 (review r3 G5, call 6): a process puts an unchecked-hash .pyc of an altered version of one `scripts/` module
    in its bytecode cache prefix, imports the gate, and, when the altered code was loaded, changes the cache before
    calling `run` (frozen freeze row, empty OUT, `compute` stubbed). For every `scripts/` module the gate loads with
    the cache then moved away (Sol's probe: round32_p2_check), and for the probe module with the cache deleted, with
    it replaced by a valid .pyc of the true source, and with the module imported before the gate, the result is
    "source loaded" or "refused", never a published verdict."""
    _gate("G5", "run")
    names = R2._loaded_scripts()
    assert "round32_p2_check" in names, f"G5 test construction: {names}"
    jobs = [(n, "moved") for n in names] + [("round32_p2_check", m) for m in ("deleted", "replaced", "before")]

    def one(job):
        name, mode = job
        work = _scratch(tmp_path, f"{name}-{mode}")
        (work / "capture").mkdir()
        log = R1._freeze_log(work / "campaign.tsv")
        claims = _scratch(tmp_path, "claims") / "round32-gate-claims"
        r = subprocess.run([sys.executable, "-B", "-X", f"pycache_prefix={work / 'cache'}", "-c", _STALE_DRIVER,
                            str(ROOT), str(work), str(log), str(claims), name, mode],
                           capture_output=True, text=True, cwd=ROOT, timeout=900)
        return name, mode, r.returncode, (r.stdout.strip().splitlines() or [""])[-1], r.stderr[-200:]

    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(one, jobs))
    bad = [f"{n} ({m}){' (probe)' if (n, m) == ('round32_p2_check', 'moved') else ''}: "
           f"{out or 'exit ' + str(code)} {err if code else ''}"
           for n, m, code, out, err in results if code != 0 or out not in ("source loaded", "refused")]
    _verdict("G5", bad, len(jobs), "stale-import members published or broke the driver")


# ------------------------------------------------------------------------------------------------ G6a
def _copy_out(a: Path, b: Path) -> None:
    for p in a.rglob("*"):
        if p.is_file():
            dest = b / p.relative_to(a)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(p.read_bytes())
    (b / "capture").mkdir(parents=True, exist_ok=True)


def _rebase(fn):
    def mutate(b: Path):
        rows = _ledger(b)
        for r in rows:
            r["file"] = fn(b, Path(r["file"]).name)
        _write_ledger(b, rows)
    return mutate


def _reserialize(b: Path):
    _write_ledger(b, _ledger(b), separators=(",", ":"))


def test_G6a_claim_identity_ignores_receipt_text_verification_ignores(tmp_path):
    """G6a (review r3 G6a, call 1): an OUT A accepts a good game; B is a byte copy of A. With the line path in B's
    ledger rebased to B (Sol's probe; also with B run first), to a folder that does not exist, to a relative path or
    to the bare name, or with the ledger rows written with other JSON layout, the acceptance reader gives A and B the
    same accepted files, and of the two runs (one freeze, one registry) exactly one reaches `compute`. A copy that
    accepts a different game runs as well."""
    gate = _gate("G6a", "run", "compute", "_claims_root")
    import round32_check as C
    members = [("probe: line path rebased to the copy", _rebase(lambda b, n: str(b / "ckpt" / n)), False),
               ("line path rebased to the copy, the copy run first", _rebase(lambda b, n: str(b / "ckpt" / n)), True),
               ("line path rebased to a folder that does not exist",
                _rebase(lambda b, n: f"/nonexistent/{uuid.uuid4().hex[:8]}/ckpt/{n}"), False),
               ("line path relative", _rebase(lambda b, n: f"ckpt/{n}"), False),
               ("line path the bare name", _rebase(lambda b, n: n), False),
               ("ledger rows in another JSON layout", _reserialize, False)]
    bad, total = [], 0
    doc = T._synthetic_game(2, 900110, [GOOD])
    for name, mutate, b_first in members:
        a, log, verdicts = _case(tmp_path, "a", [doc])
        b = a.parent / "B"
        _copy_out(a, b)
        mutate(b)
        ga, gb = C.accepted_games(a, "census"), C.accepted_games(b, "census")
        assert ga.keys() == gb.keys() and all(ga[x]["line"] == gb[x]["line"] and ga[x]["coverage"] == gb[x]["coverage"]
                                              for x in ga), f"G6a test construction: {name}: the copy reads otherwise"
        order = [(b, "b.json"), (a, "a.json")] if b_first else [(a, "a.json"), (b, "b.json")]
        with _registry(gate, tmp_path), patch.object(gate, "compute", side_effect=R1._stub) as c:
            res = [_go(gate, verdicts / v, o / "capture", log) for o, v in order]
        total += 1
        if res.count("ran") != 1 or c.call_count != 1:
            bad.append(f"{name}: {res}, compute {c.call_count}")
    a, log, verdicts = _case(tmp_path, "different", [doc])
    b, _, _ = _case(tmp_path, "different_b", [T._synthetic_game(2, 900111, [GOOD])])
    with _registry(gate, tmp_path), patch.object(gate, "compute", side_effect=R1._stub) as c:
        res = [_go(gate, verdicts / "a.json", a / "capture", log), _go(gate, verdicts / "b.json", b / "capture", log)]
    total += 1
    if res != ["ran", "ran"]:
        bad.append(f"a copy accepting a different game: {res}, want both to run")
    _verdict("G6a", bad, total, "copied-OUT members were judged wrongly")


# ------------------------------------------------------------------------------------------------ G6b
def _swap_ledger(out: Path, extra: dict):
    """Sol's probe: the ledger of a 1-game set, replaced by a 2-game set during compute and restored after."""
    path = out / "ledger.jsonl"
    first = path.read_bytes()
    _accept(out, extra)
    changed = path.read_bytes()
    path.write_bytes(first)
    return lambda: path.write_bytes(changed), lambda: path.write_bytes(first)


def _swap_dir(out: Path, docs: list):
    """The OUT folder renamed aside and another OUT (accepting `docs`) renamed into its place during compute."""
    other = out.parent / "OTHER"
    (other / "capture").mkdir(parents=True)
    for d in docs:
        _accept(other, d)
    aside = out.parent / "ASIDE"

    def swap():
        out.rename(aside)
        other.rename(out)

    def back():
        out.rename(other)
        aside.rename(out)
    return swap, back


def test_G6b_verdict_comes_from_the_claimed_snapshot(tmp_path):
    """G6b (review r3 G6b transient_out_replacement, call 10): an OUT accepting one good game is claimed; during
    `compute` its accepted input is replaced and restored before `compute` returns: the ledger by a two-game ledger
    (Sol's probe), the OUT folder by one accepting the same game with other records, and the OUT folder by one
    accepting two games. The run is refused and publishes nothing, or publishes a verdict over the claimed game: one
    accepted game and the good game's fresh members (comparisons stubbed equal)."""
    gate = _gate("G6b", "run", "compute", "_claims_root")
    good = T._synthetic_game(2, 900110, [GOOD])
    other = T._synthetic_game(2, 900111, [GOOD])
    members = [("probe: ledger replaced by a two-game ledger", lambda out: _swap_ledger(out, other)),
               ("OUT replaced by one accepting the same game with other records",
                lambda out: _swap_dir(out, [T._synthetic_game(2, 900110, [NONQ])])),
               ("OUT replaced by one accepting two games", lambda out: _swap_dir(out, [good, other]))]
    bad, real = [], gate.compute
    for name, make in members:
        out, log, verdicts = _case(tmp_path, "transient", [good])
        swap, back = make(out)
        fired = []

        def temporary(*a, **k):
            fired.append(1)
            swap()
            try:
                return real(*a, **k)
            finally:
                back()

        with _registry(gate, tmp_path), patch.object(gate, "compute", temporary), \
                patch.object(gate, "_check1", return_value={"status": "equal"}), \
                patch.object(gate, "_check2", return_value={"status": "equal"}):
            res = _go(gate, verdicts / "verdict.json", out / "capture", log)
        v = verdicts / "verdict.json"
        if res == "ran" and not fired:
            pytest.fail(f"G6b test construction: {name}: run did not call compute", pytrace=False)
        if not v.exists():
            continue
        got = json.loads(v.read_text())
        members_got = R1._members(got)
        if got.get("accepted_games") != 1 or members_got != R1._firing_keys(good):
            bad.append(f"{name}: published over {got.get('accepted_games')} games, members {sorted(members_got)[:2]}")
    _verdict("G6b", bad, len(members), "transient-input members published a verdict over other inputs")


_DIE_AFTER_RENAME = r"""
import os, sys
from pathlib import Path
root, verdict, capture, log, claims = sys.argv[1:]
sys.path.insert(0, str(Path(root) / "scripts"))
import round32_replay_gate as gate
gate._claims_root = lambda: Path(claims)
gate.compute = lambda *_: {"pass": False, "failures": [], "incomplete": []}
for name in ("rename", "replace"):
    real = getattr(os, name)
    def die(src, dst, *a, _real=real, **k):
        _real(src, dst, *a, **k)
        if Path(dst) == Path(verdict):
            os._exit(9)
    setattr(os, name, die)
gate.run(verdict=Path(verdict), capture=Path(capture), replay_list=gate.REPLAY_LIST, campaign_log=Path(log))
"""


def test_G6b_publication_survives_an_interruption_after_the_rename(tmp_path):
    """G6b (review r3 G6b disappeared_verdict_after_rename): attempt 1 over an OUT accepting one game is interrupted
    right after its verdict is renamed into place; the verdict is then moved away (Sol's probe: an exception raised
    by the rename in this process) or deleted, or the attempt's process dies there (`os._exit`). With a gate_retry
    row, the retry at the same paths never reaches `compute`. When attempt 1 instead fails inside `compute`, the one
    retry runs and publishes."""
    gate = _gate("G6b", "run", "compute", "_claims_root")
    good = T._synthetic_game(2, 900110, [GOOD])
    bad, total = [], 0

    def in_process(v: Path, capture: Path, log: Path):
        real_rename, real_replace = os.rename, os.replace

        def stop(real):
            def f(src, dst, *a, **k):
                real(src, dst, *a, **k)
                if Path(dst) == v:
                    raise InterruptedError("simulated process death after the verdict rename")
            return f

        with patch.object(gate, "compute", side_effect=R1._stub), patch.object(os, "rename", stop(real_rename)), \
                patch.object(os, "replace", stop(real_replace)):
            try:
                gate.run(verdict=v, capture=capture, replay_list=gate.REPLAY_LIST, campaign_log=log)
            except Exception:  # noqa: BLE001 (the interruption, or the gate's own handling of it; the retry is judged)
                pass

    def subprocess_death(v: Path, capture: Path, log: Path):
        subprocess.run([sys.executable, "-c", _DIE_AFTER_RENAME, str(ROOT), str(v), str(capture), str(log),
                        str(gate._claims_root())], capture_output=True, text=True, cwd=ROOT, timeout=900)

    members = [("probe: interrupted after the rename, verdict moved", in_process, "move"),
               ("interrupted after the rename, verdict deleted", in_process, "delete"),
               ("process died after the rename, verdict moved", subprocess_death, "move")]
    for name, first, then in members:
        out, log, verdicts = _case(tmp_path, "publish", [good])
        v = verdicts / "verdict.json"
        with _registry(gate, tmp_path):
            first(v, out / "capture", log)
            assert v.exists(), f"G6b test construction: {name}: no verdict after the first attempt"
            v.rename(verdicts / "archived.json") if then == "move" else v.unlink()
            R1._retry_row(log)
            with patch.object(gate, "compute", side_effect=R1._stub) as c:
                res = _go(gate, v, out / "capture", log)
        total += 1
        if c.called or res != "refused":
            bad.append(f"{name}: the retry {res}, compute {c.call_count}")
    out, log, verdicts = _case(tmp_path, "crash", [good])
    v = verdicts / "verdict.json"
    with _registry(gate, tmp_path):
        with patch.object(gate, "compute", side_effect=RuntimeError("synthetic failure inside compute")):
            first = _go(gate, v, out / "capture", log)
        R1._retry_row(log)
        with patch.object(gate, "compute", side_effect=R1._stub) as c:
            res = _go(gate, v, out / "capture", log)
    total += 1
    if not first.startswith("raised RuntimeError") or res != "ran" or c.call_count != 1 or not v.exists():
        bad.append(f"a failure inside compute: attempt 1 {first}; the retry {res}, compute {c.call_count}")
    _verdict("G6b", bad, total, "publication members admitted a second computation or refused the retry")


# ------------------------------------------------------------------------------------------------ G6c
def test_G6c_a_missing_capture_directory_spends_nothing(tmp_path):
    """G6c (review r3 G6c absent_capture_consumes_attempt, call 1): with no acceptance ledger, `run` is refused before
    `compute` and leaves no start marker when the capture folder does not exist beside the campaign log (Sol's probe),
    when the OUT folder itself does not exist, when the capture path is a file, and when an empty ledger sits beside a
    missing capture folder. Once the folder exists, attempt 1 runs (nothing was spent)."""
    gate = _gate("G6c", "run", "compute", "_claims_root")

    def probe(d):
        log = R1._freeze_log(d / "campaign.tsv")
        return d / "capture", log, d, lambda: (d / "capture").mkdir()

    def no_out(d):
        (d / "logs").mkdir()
        out = d / "OUT"
        return out / "capture", R1._freeze_log(d / "logs" / "campaign.tsv"), d / "logs", \
            lambda: (out / "capture").mkdir(parents=True)

    def a_file(d):
        (d / "OUT").mkdir()
        (d / "OUT" / "capture").write_text("not a folder")
        (d / "logs").mkdir()

        def fix():
            (d / "OUT" / "capture").unlink()
            (d / "OUT" / "capture").mkdir()
        return d / "OUT" / "capture", R1._freeze_log(d / "logs" / "campaign.tsv"), d / "logs", fix

    def empty_ledger(d):
        (d / "OUT").mkdir()
        (d / "OUT" / "ledger.jsonl").write_text("")
        (d / "logs").mkdir()
        return d / "OUT" / "capture", R1._freeze_log(d / "logs" / "campaign.tsv"), d / "logs", \
            lambda: (d / "OUT" / "capture").mkdir()

    members = [("probe: no capture folder beside the campaign log", probe), ("no OUT folder", no_out),
               ("the capture path is a file", a_file), ("an empty ledger, no capture folder", empty_ledger)]
    bad, total = [], 0
    for name, make in members:
        capture, log, vdir, fix = make(_scratch(tmp_path, "missing"))
        v = vdir / "verdict.json"
        with _registry(gate, tmp_path):
            with patch.object(gate, "compute", side_effect=R1._stub) as c:
                res = _go(gate, v, capture, log)
            markers = sorted(p.name for p in vdir.iterdir() if p.name.endswith(".started"))
            total += 2
            if res != "refused" or c.called or markers:
                bad.append(f"{name}: {res}, compute {c.called}, markers {markers}")
            fix()
            with patch.object(gate, "compute", side_effect=R1._stub) as c:
                again = _go(gate, v, capture, log)
            if again != "ran" or c.call_count != 1:
                bad.append(f"{name}: once the folder exists, attempt 1 {again}")
    _verdict("G6c", bad, total, "missing-capture members spent the claim or blocked attempt 1")
