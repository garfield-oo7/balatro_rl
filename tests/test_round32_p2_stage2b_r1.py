"""Round 32 Phase 2 stage 2b, review round 1: red tests for Sol r1's findings E1-E6, T1 and L1-L6
(`notes/decisions/rust_port/round32/p2_stage2b_r1_tests_brief.md`).

Source: `notes/decisions/advisor/round32_p2s2b_code_review_sol_r1.md` (verdict FIX on the estimator, the table and the
loader) and its probes (`notes/decisions/rust_port/round32/facts/p2s2b_cr_sol1/probes.py`). Code under test:
`scripts/round32_p2_estimate.py`, `round32_p2_table.py` and `round32_p2_load.py` at `6bba67463`. Left out on purpose:
`validation_drop_pass` and the failure-veto question (amendment A8, in council).

Each test is named after its probe, quotes the review's required behaviour in its docstring and asserts it as a
property over the probe's example and, where cheap, varied members. A member marked "guard" passes at the review head;
it stops a fix that over-refuses or drops a kept behaviour. Every other member is red at the review head. A test
collects every member before it fails, so its message lists all of them.

Data. Synthetic only: the worlds of `tests/test_round32_p2_stage2b.py` (`World`, `base_world`, `_harm_world`,
`_winner_world`, `_roster_world`) and the loader files of `tests/test_round32_p2_load.py` (`Case`), never a run
folder. The probes module is not imported (it writes under `jobs/p2s2b_cr_sol1/`); each probe is rebuilt here on
`tmp_path`.

Loader fixture. Every loader test uses `_case`: `Case` with a complete timing receipt (every `RECEIPT_KEYS` field,
D 32, both banks, the D log's workers and host, the first 20 passing work units in dispatch order, wall time 300 s)
whose `choose_D` result is the D log's (D 32 at the full caps, forecast 720 s, remaining cap 900 s of 1000 s), and a
well-formed ledger record (charged 100 s) whose path does not exist. A fix that checks the receipt or refuses a live-ledger read then cannot turn
these tests green by refusing the fixture itself. Each loader test first asserts that the unmutated `_case` loads.

Portable validator interface (brief item 3; stage 2a D4 and D6 will change these). The names and signatures are the
ones the stage 2a r2 fix brief binds (`round32/p2_stage2a_r2_fix_brief.md`: "Expose two pure functions ... Keep the
names and signatures."):
- Unit validator: `round32_p2_dispatch.validate_unit(doc, bound) -> None`, ValueError on any D6 violation. The shape
  of `bound` is the fix child's, so these tests never build it: the L4 tests go through `load`, and
  `test_portable_unit_validator` checks that the loader calls it once per finished unit and that its ValueError
  refuses the load. The stage 2a r2 tests test D6 through `unit_problems(doc, unit, D)`, which the loader calls now.
- Receipt validator: `round32_p2_dlog.verify_receipt(receipt, dlog) -> None`, ValueError unless the receipt is a
  complete timing receipt (`check_receipt` with the D log's workers), hashes to the D log's `receipt_sha256`, names the
  D log's host, and carries a real implementation identity equal to the D log's. It reads no file, and it does not
  compare against the current host, the current source tree or the live ledger (`verify_dlog` does all three, so it
  is not the portable check). The loader calls it on the D log's receipt (at least once; every call on that receipt).
- Seam: the loader looks both functions up on their modules at call time (`dispatch.validate_unit`,
  `round32_p2_dlog.verify_receipt`), so `patch.object` on the module reaches its calls. A `from ... import` would not.

Run: `~/.cache/jdvenvs/py-rust023/bin/python -m pytest tests/test_round32_p2_stage2b_r1.py --basetemp
jobs/round32_p2_stage2b_r1_tests/tmp` (Linux, at most 4 cores).
"""
from __future__ import annotations

import copy
import csv
import hashlib
import importlib
import json
import re
import shutil
import sys
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tests", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import round32_capture as rc  # noqa: E402
import round32_p2_dispatch as dispatch  # noqa: E402
import round32_p2_estimate as estimator  # noqa: E402
import round32_p2_load as L  # noqa: E402
import round32_p2_table as rule_table  # noqa: E402
import test_round32_p2_load as lf  # noqa: E402
import test_round32_p2_stage2b as sf  # noqa: E402

GAP = "reconstruction gap"
BOSS = "A8-Boss"
WALL, FORECAST = 300.0, 720.0   # `choose_D(receipt, 900, 2, Case frames)` at this wall time: D 32, full caps, 720 s


# ------------------------------------------------------------------------------------------------ helpers
def _run(world) -> dict:
    out, allocation, phase1 = world.build()
    vouchers = world.voucher_map(out) if world.vouchers is not None else None
    return estimator.estimate(out, allocation, phase1, vouchers)


def _report(name: str, bad: list, n: int, what: str) -> None:
    assert not bad, f"{name}: {len(bad)} failures over {n} members ({what}):\n  " + "\n  ".join(bad)


def _norm(text: str) -> str:
    return re.sub(r"[-_]", " ", text.lower())


def _has(text: str) -> set:
    """Which of the E2 probe terms a normalized reason holds ("own" as a whole word, so "unknown" does not count)."""
    found = {t for t in ("pooled", "support", "a8 boss") if t in text}
    return found | ({"own"} if re.search(r"\bown\b", text) else set())


def _rejects(case, **kw) -> str | None:
    """None when `load` raises ValueError; else what it returned (a TypeError or KeyError is not a rejection)."""
    try:
        got = case.load(**kw)
    except ValueError:
        return None
    except Exception as e:  # noqa: BLE001
        return f"{type(e).__name__} instead of ValueError: {e}"
    return "loaded, shortfall verdict" if got.get("shortfall") else "loaded"


def _receipt(c: lf.Case, **over) -> dict:
    ordered = dispatch._ordered(copy.deepcopy(c.rows))                       # noqa: SLF001
    names = [r["unit"] for r in ordered if r["ok"]][:dispatch.TIMING_UNITS]
    wall = over.get("wall_seconds", WALL)
    per = c.dlog["workers"] * wall / len(names)
    r = {"complete": True, "D": dispatch.TIMING_D, "banks": list(dispatch.BANKS), "workers": c.dlog["workers"],
         "host": c.dlog["host"], "units": names, "active_seconds": dict.fromkeys(names, per),
         "sum_active_seconds": per * len(names), "wall_seconds": wall, "implementation": copy.deepcopy(lf.IMPL)}
    r = lf.with_provenance(r, ordered, c.dlog["ledger"]["path"])        # stage 2a r3 D4: production receipt fields
    r.update(over)
    return r


def _case(tmp: Path) -> lf.Case:
    """`Case` with a complete receipt and a well-formed ledger record at a path that does not exist (module docstring,
    "Loader fixture"). D, the forecast and the caps are what `choose_D` gives for that receipt."""
    c = lf.Case(tmp)
    c.dlog["receipt"] = _receipt(c)
    c.dlog["receipt_sha256"] = rc.sha(c.dlog["receipt"])
    c.dlog["forecast_seconds"] = FORECAST
    # Stage 2b r2 fix ruling 1 (L9): `Case.write` stamps the snapshot's rows, bytes and digest from its prefix.
    c.dlog["ledger"] = {"path": str((tmp / "no-such-host-ledger.jsonl").resolve()), "rows": None, "bytes": None,
                        "sha256": None, "charged_seconds": 100.0}
    lf.charged(c.dlog, WALL)                                     # stage 2a r3 fix ruling 3: the timing charge's 300 s
    c.dlog["charge"] = lf.charge_of(c.dlog["receipt"])                    # stage 2a r3 D4: the receipt's charge row
    c.write()
    return c


def _fresh(tmp: Path, name: str) -> lf.Case:
    d = tmp / name
    d.mkdir(parents=True)
    return _case(d)


def _loads(c: lf.Case, name: str, bad: list, **kw) -> None:
    try:
        c.load(**kw)
    except Exception as e:  # noqa: BLE001
        bad.append(f"{name}: the unmutated case does not load ({type(e).__name__}: {e})")


def _sample_sha(rows: list[dict]) -> str:
    """The pin the `sample_unbound` probe gives: the rows as tab-separated text, header from the row keys, "\\n"."""
    stream = StringIO(newline="")
    w = csv.DictWriter(stream, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return hashlib.sha256(stream.getvalue().encode()).hexdigest()


def _repin(c: lf.Case, pin: str | None) -> None:
    """Pin (or unpin) the synthetic result's sample, recompute its digest and point the roster at it."""
    if pin is None:
        c.result["inputs"].pop("lists", None)
    else:
        c.result["inputs"]["lists"] = {"sample": pin}
    c.result.pop("digest", None)
    c.result["digest"] = lf.p1.sha(c.result)
    c.roster.write_text(f"Frozen against the result digest `{c.result['digest']}`.\n")


# ------------------------------------------------------------------------------------------------ E1
def _e1_world(k2: str) -> sf.World:
    """The probe's world: K1 has 9 A8-Boss losses (weight 2, +1) and 10 clears; K2 has one A8-Boss loss and, by
    `k2`, no clear ("none"), a scored clear ("scored") or a refused clear ("refused")."""
    w = sf.World()
    w.add("K1", "loss", 1, range(100, 109), BOSS, 2, sf.draws(0, 4))
    w.add("K1", "clear", 1, range(200, 210), BOSS, 1, sf.draws(4, 4))
    w.add("K2", "loss", 1, [300], BOSS, 1, sf.draws(0, 0))
    if k2 != "none":
        (c,) = w.add("K2", "clear", 1, [400], BOSS, 1, sf.draws(4, 4))
        if k2 == "refused":
            w.refused[c.key] = GAP
    return w


def _mixed_world(k2_loss: bool) -> sf.World:
    """Mixed bank A control scores, so pooled AUC replicates vary: K1 has 10 A8-Boss losses (control clears 0, 1 or 2
    of 4) and 10 clears (control clears 4, 3 or 1 of 4). With `k2_loss`, K2 holds one loss at another deal and no
    clear: a frame that cannot contribute a clear-loss comparison."""
    w = sf.World()
    for i, deal in enumerate(range(100, 110)):
        w.add("K1", "loss", 1, [deal], BOSS, 1, sf.draws(i % 3, 4))
    for i, deal in enumerate(range(200, 210)):
        w.add("K1", "clear", 1, [deal], BOSS, 1, sf.draws((4, 3, 1)[i % 3], 4))
    if k2_loss:
        w.add("K2", "loss", 1, [300], BOSS, 1, sf.draws(1, 1))
    return w


def test_unpaired_support():
    """E1. Required: "Exclude frames that cannot contribute a clear-loss comparison from pooled support and the
    pooled bootstrap union. Keep the frozen membership divisor and the positive-weight comparisons supplied by
    zero-allocation frames." Call 3: "Apply E1 to the definition of a contributing pooled frame. Keep refused and
    unfinished allocated deals in contributing frames." Call 14: "Apply E1's contributing-frame rule to pooled
    support."

    Probe `unpaired_support`: K2's loss has no eligible clear at all, so K2 contributes no pair. Pooled observed loss
    support is K1's 9, the cell does not validate and K1 does not pass. Mixed member: K2's loss-only
    frame leaves K1's pooled AUC (point, bounds, interval, undefined count) exactly as in the world without it (its
    deal is out of the pooled bootstrap union). Guards: K2 with a scored clear, or with a refused clear (call 3),
    contributes, so its loss counts (10)."""
    bad, n = [], 0
    n += 1
    r = _run(_e1_world("none"))["rules"]["K1"]
    c = r["cells"][BOSS]
    if c["support"]["pooled_observed"]["loss"] != 9 or c["validated"] or r["status"] == "passes":
        bad.append(f"probe: pooled support {c['support']['pooled_observed']}, validated {c['validated']}, "
                   f"status {r['status']}")
    n += 1
    a = _run(_mixed_world(False))["rules"]["K1"]["cells"][BOSS]
    b = _run(_mixed_world(True))["rules"]["K1"]["cells"][BOSS]
    if a["auc_pooled"]["interval"] is None or len(set(a["auc_pooled"]["interval"])) < 2:
        bad.append(f"fixture: the mixed world's pooled AUC interval does not vary: {a['auc_pooled']}")
    if (sf._canon(a["auc_pooled"]), a["auc_pooled_undefined"]) != \
            (sf._canon(b["auc_pooled"]), b["auc_pooled_undefined"]):
        bad.append(f"mixed: a loss-only K2 frame changes K1's pooled AUC {a['auc_pooled']} -> {b['auc_pooled']}")
    for k2 in ("scored", "refused"):
        n += 1
        c = _run(_e1_world(k2))["rules"]["K1"]["cells"][BOSS]
        if c["support"]["pooled_observed"]["loss"] != 10:
            bad.append(f"guard: K2 with a {k2} clear: pooled loss support {c['support']['pooled_observed']}")
    _report("E1", bad, n, "pooled support counted from frames with no clear-loss comparison")


# ------------------------------------------------------------------------------------------------ E2
def _pooled_case(n_clear: int, treatment: int = 0, refuse_k1_loss: bool = False) -> dict:
    """The probes' `pooled_case`: K1 has 12 A8-Boss losses and `n_clear` clears; K2 has one loss and one clear refused
    with "reconstruction gap" (mass 1). `refuse_k1_loss` also refuses one K1 loss with that reason (mass 1)."""
    w = sf.World()
    losses = w.add("K1", "loss", 1, range(100, 112), BOSS, 1, sf.draws(0, treatment))
    w.add("K1", "clear", 1, range(200, 200 + n_clear), BOSS, 1, sf.draws(4, 4))
    w.add("K2", "loss", 1, [300], BOSS, 1, sf.draws(0, 0))
    (gap,) = w.add("K2", "clear", 1, [400], BOSS, 1)
    w.refused[gap.key] = GAP
    if refuse_k1_loss:
        w.refused[losses[0].key] = GAP
    return _run(w)["rules"]["K1"]


def _own_label_case() -> dict:
    """K1: 12 A8-Boss losses and one clear, refused with "reconstruction gap"; K2: 12 losses and 10 scored clears at
    other deals. Pooled support and pooled AUC hold; only K1's own clear label leaves A8-Boss open."""
    w = sf.World()
    w.add("K1", "loss", 1, range(100, 112), BOSS, 1, sf.draws(0, 0))
    (gap,) = w.add("K1", "clear", 1, [200], BOSS, 1)
    w.refused[gap.key] = GAP
    w.add("K2", "loss", 1, range(300, 312), BOSS, 1, sf.draws(0, 0))
    w.add("K2", "clear", 1, range(400, 410), BOSS, 1, sf.draws(4, 4))
    return _run(w)["rules"]["K1"]


def _format_ok(r: dict) -> str | None:
    """Call 8: "Keep one parentheses pair, the literal separator, and the check order." None when it holds."""
    try:
        sf._reasons(r)
    except AssertionError as e:
        return str(e)
    return None


def test_pooled_reason():
    """E2. Required: "Include the unknown evidence from the pooled check as well as the own-rule check. Deduplicate
    draw entries shared with the loss check or the own-rule check. Identify the cell and whether pooled support,
    own-label support, pooled AUC, or own AUC leaves it open." Call 8: "CHANGE. Keep one parentheses pair, the
    literal separator, and the check order. Add the affected support or AUC clause and pooled evidence under E2."
    Call 15: "Include unknown evidence from every contributing frame under E2."

    Probe `pooled_reason` (9 K1 clears, K2's refused clear): the validation check is open with K2's reconstruction-gap
    mass 1, "reconstruction gap" is a listed reason, and the detail names A8-Boss and holds "pooled" and "support" (the
    probe's check). Own-label member: K1's only clear is refused; the detail names A8-Boss and holds the word "own"
    and "support". Case, hyphens and underscores are ignored. Guard: the own-label member's own mass (1) is reported now."""
    bad, n = [], 0
    n += 1
    r = _pooled_case(9)
    v = r["coverage"]["validation"]
    reason = _norm(r["reason"])
    if not v["open"] or v["causes"].get(GAP) != 1.0 or v["kinds"][GAP] != 1.0:
        bad.append(f"probe: validation check {v}")
    if GAP not in sf._parts(r)[1] + [sf._parts(r)[0]] or not {"pooled", "support", "a8 boss"} <= _has(reason):
        bad.append(f"probe: reason {r['reason']!r}")
    if (why := _format_ok(r)) is not None:
        bad.append(f"probe: call 8 format: {why}")
    n += 1
    r = _own_label_case()
    v = r["coverage"]["validation"]
    if not v["open"] or v["causes"].get(GAP) != 1.0:
        bad.append(f"guard: own-label member: validation check {v}")
    if not {"own", "support", "a8 boss"} <= _has(_norm(r["reason"])):
        bad.append(f"own-label member: reason {r['reason']!r}")
    if (why := _format_ok(r)) is not None:
        bad.append(f"own-label member: call 8 format: {why}")
    _report("E2 pooled_reason", bad, n, "coverage reasons that drop pooled evidence or the open clause")


def test_pooled_e_floor():
    """E2. Required: "Include the unknown evidence from the pooled check as well as the own-rule check. Deduplicate
    draw entries shared with the loss check or the own-rule check." The review: `pooled_e_floor` "carries the same
    error into the joint E-floor explanation."

    Probe `pooled_e_floor` (K1 losses at +1, so A8-Boss alone can close the E floor gap): the E floor check is open
    with K2's reconstruction-gap mass 1 and the row stays unresolved. Dedup member: one K1 loss is also refused with
    "reconstruction gap"; each of its draws sits in the bank A loss entries, K1's own AUC entries and the pooled AUC
    entries, and counts once: mass 1 + 1 = 2."""
    bad, n = [], 0
    for name, kw, want in (("probe", {}, 1.0), ("dedup member", {"refuse_k1_loss": True}, 2.0)):
        n += 1
        r = _pooled_case(9, treatment=4, **kw)
        e = r["coverage"]["E floor"]
        if not e["open"] or e["causes"].get(GAP) != want or r["status"] != "unresolved":
            bad.append(f"{name}: E floor check {e}, status {r['status']}, want gap mass {want}")
    _report("E2 pooled_e_floor", bad, n, "E floor explanations that drop or double pooled evidence")


def test_fixed_auc_mass():
    """E2 and A7 item 2: "Keep weights per cause visible for all checks, including checks whose result is fixed."
    The review: `fixed_auc_mass` "checks that the missing mass is still visible when K1 has enough support to
    validate."

    Probe `fixed_auc_mass` (10 K1 clears): A8-Boss validates, the validation check is closed, and its fixed masses
    still show K2's reconstruction-gap mass 1."""
    r = _pooled_case(10)
    v = r["coverage"]["validation"]
    assert r["cells"][BOSS]["validated"] and not v["open"], (r["cells"][BOSS]["validated"], v)
    assert v["causes"].get(GAP) == 1.0 and v["kinds"][GAP] == 1.0, v


# ------------------------------------------------------------------------------------------------ E3
def test_ignores_descriptor():
    """E3. Required: "Verify the stored token against the bound descriptor in the loader. The pure estimator can check
    a supplied pair token against its unit document or a separate checked identity without reading the descriptor."
    A7 item 5: "The estimator still ignores `public` and `descriptor`." Call 22: "Keep the document token bound in all
    cases."

    Probe `ignores_descriptor`: a changed descriptor token, with the unit identity, paired evidence and checked inputs
    fixed, leaves the estimate unchanged. Members: descriptor None; descriptor cells changed; descriptor key removed.
    Guard: a pair token that differs from its document's token still raises ValueError."""
    out, allocation, phase1 = sf.base_world().build()
    baseline = sf._canon(estimator.estimate(out, allocation, phase1))
    edits = {
        "probe: descriptor token changed": lambda row: row["descriptor"].update(token="unused-descriptor-field"),
        "descriptor None": lambda row: row.update(descriptor=None),
        "descriptor cells changed": lambda row: row["descriptor"].update(cells=["A1-Small"]),
        "descriptor key removed": lambda row: row.pop("descriptor"),
    }
    bad, n = [], 0
    for name, edit in edits.items():
        n += 1
        o = copy.deepcopy(out)
        for row in o["units"]:
            edit(row)
        try:
            got = sf._canon(estimator.estimate(o, allocation, phase1))
        except Exception as e:  # noqa: BLE001
            bad.append(f"{name}: raised {type(e).__name__}: {e}")
            continue
        if got != baseline:
            bad.append(f"{name}: the estimate changed")
    n += 1
    o = copy.deepcopy(out)
    o["results"][sorted(o["results"])[0]]["pairs"]["A"][0]["token"] = "foreign"
    try:
        estimator.estimate(o, allocation, phase1)
        bad.append("guard: a foreign pair token was accepted")
    except ValueError:
        pass
    _report("E3", bad, n, "estimates that read the descriptor")


# ------------------------------------------------------------------------------------------------ E4
def test_net_point():
    """E4. Required: "Report E's scored-only point minus frozen W minus scored-only harm when those points are
    available. Keep the current opposite-endpoint bounds." A7 item 18: "Section 7's E minus W minus matched non-winner
    clear harm uses the frozen W charge."

    Probe `net_point` (`_harm_world`, net 0.415). Members: the E7 world with a partly missing and a refused clear
    (E 13.2/30, harm point 49/60/30, W 0); `_winner_world(10)` (W 4.75/30). Guards: the bounds stay E lower - W - harm
    upper and E upper - W - harm lower; with no validated cell the point is None."""
    w7 = sf._harm_world()
    w7.set(w7.unit("K1", 1, 7205, "A7-Big"), [(1, 0), (1, 1), (1, 1), None])
    w7.refused[w7.unit("K1", 1, 7206, "A7-Big").key] = "unsupported"
    bad, n = [], 0
    for name, world in (("probe", sf._harm_world()), ("E7 missing member", w7), ("W member", sf._winner_world(10))):
        n += 1
        r = _run(world)["rules"]["K1"]
        E, W, h, net = r["E"]["main"], r["W"]["bound"], r["harm"], r["net"]
        if E["estimate"] is None or h["estimate"] is None:
            bad.append(f"fixture: {name}: E {E} or harm {h} has no point")
            continue
        want = E["estimate"] - W - h["estimate"]
        if net.get("estimate") is None or abs(net["estimate"] - want) > 1e-9:
            bad.append(f"{name}: net point {net.get('estimate')}, want {want}")
        if abs(net["lower"] - (E["lower"] - W - h["upper"])) > 1e-9 or \
                abs(net["upper"] - (E["upper"] - W - h["lower"])) > 1e-9:
            bad.append(f"guard: {name}: net bounds {net}")
    n += 1
    w = sf.World()
    w.add("K1", "loss", 1, range(100, 105), BOSS, 1, sf.draws(0, 4))
    w.add("K1", "clear", 1, range(200, 205), BOSS, 1, sf.draws(4, 4))
    r = _run(w)["rules"]["K1"]
    if r["E"]["main"]["estimate"] is not None or r["net"].get("estimate") is not None:
        bad.append(f"guard: unavailable E: net {r['net']}")
    _report("E4", bad, n, "net readouts without the scored-only point")


# ------------------------------------------------------------------------------------------------ E5
def _k11_base() -> sf.World:
    """`base_world` as K11 (every cell validates, the row passes), every loss unit on v_seed_money."""
    src = sf.base_world()
    w = sf.World()
    for frame, units in src.units["K1"].items():
        for u in units:
            w.add("K11", u.label, u.copy, [u.deal], u.target, u.design_weight, src.spec[u.key]["A"],
                  src.spec[u.key]["B"], winner=frame == "winner")
    w.vouchers = {u.key: "v_seed_money" for u in w.units["K11"]["loss"]}
    return w


def test_voucher_unknown():
    """E5. Required: "Emit the unknown key with zero allocated and scored counts and masses when appropriate. Keep
    zero-allocation mass in the unknown population share." A7 item 5: "Include the unknown key so the contributions
    sum to the K11 point when that point is available."

    Probe `voucher_unknown`: every K11 loss unit has an identified voucher; the unknown row is still there, with zero
    allocated and scored units, zero allocated and scored mass and a zero E contribution. Member: the passing K11 base
    world, all losses on v_seed_money. Guard: the identified keys' contributions sum to the K11 point."""
    w = sf.World()
    losses = w.add("K11", "loss", 1, range(100, 112), BOSS, 1, sf.draws(0, 4))
    w.add("K11", "clear", 1, range(200, 212), BOSS, 1, sf.draws(4, 4))
    w.vouchers = {u.key: "v_seed_money" for u in losses}
    bad, n = [], 0
    for name, world in (("probe", w), ("base member", _k11_base())):
        n += 1
        r = _run(world)["rules"]["K11"]
        keys = r["vouchers"]["keys"]
        if abs(sum(k["E_contribution"] for k in keys.values()) - r["E"]["main"]["estimate"]) > 1e-9:
            bad.append(f"guard: {name}: contributions do not sum to the K11 point")
        u = keys.get("unknown")
        if u is None:
            bad.append(f"{name}: no unknown key in {sorted(keys)}")
            continue
        got = tuple(u[f] for f in ("allocated_units", "scored_units", "allocated_mass", "scored_mass",
                                   "E_contribution"))
        if got != (0, 0, 0.0, 0.0, 0.0):
            bad.append(f"{name}: unknown row {u}")
    _report("E5 voucher_unknown", bad, n, "K11 voucher sections without the unknown key")


def test_cash_caveat_scope():
    """E5. Required: "Attach it to K11's below-floor effect reason when that reason applies. Keep the voucher readout
    available regardless of status." Call 11: "CHANGE. Attach the K11 cash caveat to the below-floor effect reason.
    Keep the voucher readout for all statuses."

    Probe `cash_caveat_scope` (bank A +1, bank B 0: direction mismatch, so no below-floor reason): the reason starts
    "direction mismatch" and holds no cash caveat. Guards: the voucher section is present on that row and on the
    passing K11 base world (empty reason); the E12 cash world as K11 keeps the caveat on its below-floor reason."""
    w = sf.World()
    losses = w.add("K11", "loss", 1, range(100, 112), BOSS, 1, sf.draws(0, 4), sf.draws(0, 0))
    w.add("K11", "clear", 1, range(200, 212), BOSS, 1, sf.draws(4, 4))
    w.vouchers = {u.key: "v_seed_money" for u in losses}
    bad, n = [], 1
    r = _run(w)["rules"]["K11"]
    if not r["reason"].startswith(sf.REASONS[7]) or "cash caveat" in r["reason"]:
        bad.append(f"probe: reason {r['reason']!r}")
    if "vouchers" not in r:
        bad.append("guard: probe row has no voucher section")
    n += 1
    r = _run(_k11_base())["rules"]["K11"]
    if r["status"] != "passes" or r["reason"] or "vouchers" not in r:
        bad.append(f"guard: passing K11: status {r['status']}, reason {r['reason']!r}, vouchers {'vouchers' in r}")
    n += 1
    r = _run(sf._cash_world("K11", True))["rules"]["K11"]
    primary, parts = sf._parts(r)
    if primary != sf.BELOW or not any("cash caveat" in p for p in parts):
        bad.append(f"guard: below-floor K11 reason {r['reason']!r}")
    _report("E5 cash_caveat_scope", bad, n, "cash caveats outside the below-floor reason")


# ------------------------------------------------------------------------------------------------ E6
def test_wrong_worker_host():
    """E6. Required: "Use successful run-mode timings from the bound host for completed work units. With no usable
    timings, report the subtotal unavailable." Call 24: "CHANGE the timing source check under E6. Accept the
    continuation-only formula, distinct completed units, and unavailable full cost."

    The bound host is `out["timing"]["host"]` (the loader sets it from the D log). Probe `wrong_worker_host`: every
    successful row comes from another host; the subtotal is unavailable. Mixed member: every unit has a 64 s row
    on the bound host and a later 1000 s row on another host; the subtotal prices the
    64 s rows only: 64 / (2 x 4) x (900 x 100 / 3000) = 240. Guard: every row on the bound host gives 240 and quotes
    that host; the full cost stays unavailable."""
    out, allocation, phase1 = sf.base_world().build()
    phase1["qualifying"] = {"K1": 100}
    names = list(out["exit"]["finished"])

    def cost(rows):
        o = copy.deepcopy(out)
        o["timing"] = {"host": "launch-mac", "worker_count": 2, "workers": rows}
        return estimator.estimate(o, allocation, phase1)["rules"]["K1"]["pilot_cost"]

    def row(name, host, s):
        return {"status": "ok", "mode": "run", "unit": name, "host": host, "active_seconds": s}
    bad, n = [], 0
    n += 1
    got = cost([row(u, "foreign-host", 64.0) for u in names])
    if got["subtotal"] is not None:
        bad.append(f"probe: subtotal {got['subtotal']} from foreign rows")
    n += 1
    rows = [row(u, "launch-mac", 64.0) for u in names] + [row(u, "foreign-host", 1000.0) for u in names]
    got = cost(rows)
    if got["subtotal"] is None or abs(got["subtotal"] - 240.0) > 1e-9:
        bad.append(f"mixed member: subtotal {got['subtotal']}, want 240")
    n += 1
    got = cost([row(u, "launch-mac", 64.0) for u in names])
    if got["subtotal"] is None or abs(got["subtotal"] - 240.0) > 1e-9 or \
            (got.get("inputs") or {}).get("host") != "launch-mac" or not str(got["full_cost"]).startswith(
                "unavailable"):
        bad.append(f"guard: bound-host rows: {got}")
    _report("E6", bad, n, "pilot subtotals priced from another host")


# ------------------------------------------------------------------------------------------------ T1
def test_markdown_data():
    """T1. Required: "Render the Section 8 values in the Markdown table or its per-rule sections. Include the Phase 1
    exposure and ceiling fields, all three E readouts, and the A7 item 9 evidence beside the loss unknown weight. Label
    the continuation subtotal in worker-seconds. Distinguish counted refusal flags from weighted unknown evidence. Make
    unavailable values read as unavailable." A7 item 9: "Label this number target-unit mass."

    Probe `markdown_data` (`_roster_world`, whose late K1 row has distinct conversion sensitivities): the markdown
    carries the labels "Scored-only", "Undiscounted", "Heavier", "Pooled observed support" and "Winner unknown mass",
    plus "worker-seconds" and "target-unit mass" (case ignored). Member: a world with no validated cell (E, its
    interval, net and the plausibility answer unavailable) prints no Python "None"."""
    bad, n = [], 1
    md, rows = rule_table.table(_run(sf._roster_world()))
    late = next(row for row in rows if row["rule"] == "K1" and row["window"] == "late")
    if late["E_undiscounted"] == late["E_main"]:
        bad.append("fixture: the late K1 row's E readouts coincide")
    labels = ("Scored-only", "Undiscounted", "Heavier", "Pooled observed support", "Winner unknown mass",
              "worker-seconds", "target-unit mass")
    if missing := [x for x in labels if x.lower() not in md.lower()]:
        bad.append(f"probe: labels missing {missing}")
    n += 1
    w = sf.World()
    w.add("K1", "loss", 1, range(100, 105), BOSS, 1, sf.draws(0, 4))
    w.add("K1", "clear", 1, range(200, 205), BOSS, 1, sf.draws(4, 4))
    md, _ = rule_table.table(_run(w))
    if hits := sorted({m.group(0) for m in re.finditer(r".{0,30}\bNone\b.{0,10}", md)}):
        bad.append(f"unavailable member: 'None' printed: {hits[:4]}")
    _report("T1", bad, n, "owner-facing markdown without the Section 8 evidence")


# ------------------------------------------------------------------------------------------------ L1
def _exit_edit(fn):
    return lambda c: c.edit_json(c.out / "exit.json", fn)


def _l1(tmp: Path, name: str, members: dict, guards: dict) -> None:
    bad, n = [], 0
    _loads(_fresh(tmp, "base"), "guard", bad)
    for i, (label, edit) in enumerate(list(members.items()) + list(guards.items())):
        n += 1
        c = _fresh(tmp, f"m{i}")
        edit(c)
        if (got := _rejects(c)) is not None:
            bad.append(f"{'guard: ' if label in guards else ''}{label}: {got}")
    _report(name, bad, n, "exit markers whose lists are not present, duplicate-free string lists")


def _capped(c: lf.Case) -> None:
    name = sorted(json.loads((c.out / "exit.json").read_text())["finished"])[0]
    dispatch.unit_path(c.out, name).unlink()

    def cap(ex):
        ex.update(status="capped", missing=[name])
        ex["finished"].remove(name)
    c.edit_json(c.out / "exit.json", cap)


def test_missing_exit_list(tmp_path):
    """L1. Required: "Require present, duplicate-free string lists before checking the set partition. Preserve the
    exact refused map, the complete-status missing check, and the finished-file match." A7 item 14: "Require finished
    and missing to be disjoint, duplicate-free lists that together account for exactly the bound rows with `ok=true`."

    Probe `missing_exit_list`: `missing` removed from a complete marker; the loader rejects it. Members: `missing`
    None, `missing` false. Guards: `finished` removed; a changed refused map; a complete marker with a missing unit;
    an absent finished file. A valid capped marker (one unit missing, its file absent) still loads."""
    first = lambda c: sorted(json.loads((c.out / "exit.json").read_text())["finished"])[0]  # noqa: E731
    members = {"probe: missing removed": _exit_edit(lambda e: e.pop("missing")),
               "missing None": _exit_edit(lambda e: e.update(missing=None)),
               "missing false": _exit_edit(lambda e: e.update(missing=False))}
    guards = {"finished removed": _exit_edit(lambda e: e.pop("finished")),
              "refused map changed": _exit_edit(lambda e: e.update(refused={})),
              "complete with a missing unit": _exit_edit(lambda e: e.update(missing=[e["finished"].pop()])),
              "finished file absent": lambda c: dispatch.unit_path(c.out, first(c)).unlink()}
    _l1(tmp_path, "L1 missing_exit_list", members, guards)
    c = _fresh(tmp_path, "capped")
    _capped(c)
    bad = []
    _loads(c, "guard: valid capped marker", bad)
    assert not bad, bad


def test_wrong_exit_list_type(tmp_path):
    """L1. Required: "Require present, duplicate-free string lists before checking the set partition." Probe
    `wrong_exit_list_type`: `missing` is an empty object; the loader rejects it. Members: `missing` an empty string;
    `missing` 0; `finished` an object keyed by the finished names. Guards: a duplicated finished name; a non-string
    name in `missing` of a capped marker."""
    def finished_dict(e):
        e["finished"] = dict.fromkeys(e["finished"], 1)

    def dup(e):
        e["finished"].append(e["finished"][0])
    members = {"probe: missing {}": _exit_edit(lambda e: e.update(missing={})),
               "missing ''": _exit_edit(lambda e: e.update(missing="")),
               "missing 0": _exit_edit(lambda e: e.update(missing=0)),
               "finished an object of names": _exit_edit(finished_dict)}
    guards = {"duplicate finished name": _exit_edit(dup),
              "non-string missing name": lambda c: (_capped(c), _exit_edit(lambda e: e["missing"].append(7))(c))}
    _l1(tmp_path, "L1 wrong_exit_list_type", members, guards)


# ------------------------------------------------------------------------------------------------ L2
def _shortfall_form(c: lf.Case, *, wall: float = 1e9) -> None:
    """The documented no-fitting-allocation D log (`round32_p2_dlog.write_dlog` after `choose_D` gives no D): a
    complete receipt whose wall time leaves no D = 32 forecast within the remaining cap at any cap, the frozen
    full-cap allocation, and no scoring units."""
    rec = _receipt(c, wall_seconds=wall)
    c.dlog.update(D=None, loss_cap=None, clear_cap=None, work_units=0, forecast_seconds=None, shortfall=True,
                  receipt=rec, receipt_sha256=rc.sha(rec), units_sha256=None, order=[], charge=lf.charge_of(rec))
    lf.charged(c.dlog, wall)                                     # stage 2a r3 fix ruling 3: ledger totals
    # Stage 2b r2 fix ruling 1 (L7): choose_D's complete cap search for this receipt.
    c.dlog["shrink_search"] = dispatch.choose_D(rec, c.dlog["remaining_cap_seconds"], c.dlog["workers"],
                                                c.frames)["shrink_search"]
    c.write()


def test_bogus_shortfall(tmp_path):
    """L2. Required: "Require a genuine boolean and the corresponding documented no-scoring log form." Probe
    `bogus_shortfall`: the shortfall flag of a D = 32 scoring log is the string "false"; the loader rejects it (it
    must not return a shortfall verdict). Members: "true", 0, 1, None. Guard: the unmutated log scores."""
    bad, n = [], 0
    _loads(_fresh(tmp_path, "base"), "guard", bad)
    for i, v in enumerate(("false", "true", 0, 1, None)):
        n += 1
        c = _fresh(tmp_path, f"m{i}")
        _set_dlog(c, lambda d, v=v: d.update(shortfall=v))
        if (got := _rejects(c)) is not None:
            bad.append(f"{'probe: ' if v == 'false' else ''}shortfall {v!r}: {got}")
    _report("L2 bogus_shortfall", bad, n, "non-boolean shortfall flags")


def test_inconsistent_shortfall(tmp_path):
    """L2. Required: "Require a genuine boolean and the corresponding documented no-scoring log form. Validate the
    standalone shortfall evidence that remains available, including its frozen allocation and the applicable
    no-prepared-unit or no-fitting-allocation disposition. A genuine shortfall needs no scored OUT." A7 item 14:
    "Handle a documented timing shortfall outside `estimate` as "incomplete coverage (timing shortfall)" for every
    roster rule."

    Probe `inconsistent_shortfall`: the flag is flipped to true on a D = 32 scoring log; the loader rejects it.
    Members: flag and D flipped (caps, forecast, order and units digest of a scoring log kept); the documented form
    with its embedded allocation's weights changed (digest recomputed); the documented form with a wrong allocation
    digest. Guard: the documented no-fitting-allocation form gives the shortfall verdict for K1 and K11 with the OUT
    folder removed."""
    def tamper_weights(c):
        _shortfall_form(c)
        a = c.dlog["allocation"]
        k = sorted(a["weights"])[0]
        a["weights"][k] = 9.0
        c.dlog["allocation_sha256"] = rc.sha(a)
        c.write()

    def wrong_digest(c):
        _shortfall_form(c)
        c.dlog["allocation_sha256"] = "0" * 64
        c.write()
    members = {"probe: flag true on a D = 32 log": lambda c: _set_dlog(c, lambda d: d.update(shortfall=True)),
               "flag and D flipped on a scoring log": lambda c: _set_dlog(c, lambda d: d.update(shortfall=True,
                                                                                                D=None)),
               "documented form, allocation weights changed": tamper_weights,
               "documented form, allocation digest wrong": wrong_digest}
    bad, n = [], 0
    for i, (label, edit) in enumerate(members.items()):
        n += 1
        c = _fresh(tmp_path, f"m{i}")
        edit(c)
        if (got := _rejects(c)) is not None:
            bad.append(f"{label}: {got}")
    n += 1
    c = _fresh(tmp_path, "genuine")
    _shortfall_form(c)
    shutil.rmtree(c.out)
    try:
        got = c.load()
        want = {r: {"status": "unresolved", "reason": L.SHORTFALL} for r in ("K1", "K11")}
        if got.get("shortfall") is not True or got.get("rules") != want:
            bad.append(f"guard: genuine shortfall: {got}")
    except Exception as e:  # noqa: BLE001
        bad.append(f"guard: genuine shortfall without OUT: {type(e).__name__}: {e}")
    _report("L2 inconsistent_shortfall", bad, n, "shortfall verdicts from logs that are not a documented shortfall")


# ------------------------------------------------------------------------------------------------ L3
def _set_dlog(c: lf.Case, fn) -> None:
    fn(c.dlog)
    c.write()


def test_absent_implementation(tmp_path):
    """L3. Required: "Require a real launch identity and check the receipt digest and recorded launch settings. Use
    the accepted launch identity when supplied." Call 29: "CHANGE the identity validation under L3. Accept the
    portable approach. The current source tree and current host are not the accepted launch identity."

    Probe `absent_implementation`: the implementation is null in the D log, its receipt (digest recomputed) and the
    binding; the loader rejects it. Members: an empty identity; a string identity. Guards: the unmutated case loads,
    also with the accepted identity; a different accepted identity is rejected."""
    bad, n = [], 0
    _loads(_fresh(tmp_path, "base"), "guard", bad)
    _loads(_fresh(tmp_path, "accepted"), "guard: accepted identity", bad, accepted_implementation=lf.IMPL)
    for i, (label, impl) in enumerate((("probe: null", None), ("empty identity", {}), ("string identity", "x"))):
        n += 1
        c = _fresh(tmp_path, f"m{i}")

        def edit(d, impl=impl):
            d["implementation"] = impl
            d["receipt"]["implementation"] = impl
            d["receipt_sha256"] = rc.sha(d["receipt"])
        _set_dlog(c, edit)
        c.edit_json(c.out / "binding.json", lambda b, impl=impl: b.update(implementation=impl))
        if (got := _rejects(c)) is not None:
            bad.append(f"{label}: {got}")
    n += 1
    if _rejects(_fresh(tmp_path, "other"), accepted_implementation={"other.py": "0" * 64}) is not None:
        bad.append("guard: a different accepted identity loads")
    _report("L3 absent_implementation", bad, n, "absent launch identities accepted")


def test_wrong_receipt_digest(tmp_path):
    """L3. Required: "check the receipt digest and recorded launch settings. ... Reuse portable validation from
    stage 2a for the receipt and D log. Avoid current-tree, current-host, and live-ledger comparisons during offline
    scoring." The review: "Check that the loader can validate artifacts produced by the accepted launch revision on a
    different machine."

    Probe `wrong_receipt_digest`: the receipt's wall time changes after its digest was taken, in both copies of the D
    log; the loader rejects it. Members (digest recomputed each time): the receipt's workers 3 against the D log's 2;
    its host another machine; its D 64; `complete` false. Guards (portability): the unmutated case loads with the
    accepted identity while `round32_p2_dispatch.implementation()` and `socket.gethostname()` report another tree and
    host, and its recorded ledger path does not exist."""
    def after_hash(d):
        d["receipt"]["wall_seconds"] = 2.0

    def resettle(**over):
        def edit(d):
            d["receipt"].update(over)
            d["receipt_sha256"] = rc.sha(d["receipt"])
        return edit
    members = {"probe: wall time changed after hashing": after_hash,
               "receipt workers 3": resettle(workers=3),
               "receipt host another machine": resettle(host="other-machine"),
               "receipt D 64": resettle(D=64),
               "receipt incomplete": resettle(complete=False)}
    bad, n = [], 0
    for i, (label, edit) in enumerate(members.items()):
        n += 1
        c = _fresh(tmp_path, f"m{i}")
        _set_dlog(c, edit)
        if (got := _rejects(c)) is not None:
            bad.append(f"{label}: {got}")
    n += 1
    c = _fresh(tmp_path, "portable")
    with patch.object(dispatch, "implementation", lambda: {"another-tree.py": "f" * 64}), \
            patch("socket.gethostname", lambda: "another-machine"):
        _loads(c, "guard: portability (another tree and host, no live ledger)", bad, accepted_implementation=lf.IMPL)
    _report("L3 wrong_receipt_digest", bad, n, "receipts not bound to their digest and launch settings")


def test_portable_receipt_validator(tmp_path):
    """L3 and brief item 3: the portable receipt validator `round32_p2_dlog.verify_receipt(receipt, dlog)` (module
    docstring). It accepts the fixture's receipt under another host and tree, refuses the probe's changed receipt, a
    null identity and a receipt whose workers differ from the D log's, and the loader calls it once on the D log's
    receipt (at least once, every call on that receipt)."""
    dlog_mod = importlib.import_module("round32_p2_dlog")
    if not hasattr(dlog_mod, "verify_receipt"):
        pytest.fail("round32_p2_dlog lacks verify_receipt(receipt, dlog): the portable receipt validator of the "
                    "L3 fix (A7 item 14, A6 items 18 and 20; Sol r1 L3 and call 29)", pytrace=False)
    c = _case(tmp_path)
    bad = []
    with patch.object(dispatch, "implementation", lambda: {"another-tree.py": "f" * 64}), \
            patch("socket.gethostname", lambda: "another-machine"):
        try:
            dlog_mod.verify_receipt(copy.deepcopy(c.dlog["receipt"]), copy.deepcopy(c.dlog))
        except Exception as e:  # noqa: BLE001
            bad.append(f"the fixture receipt is refused: {type(e).__name__}: {e}")
    for label, edit in (("wall time changed after hashing", lambda d: d["receipt"].update(wall_seconds=2.0)),
                        ("null identity", lambda d: (d["receipt"].update(implementation=None),
                                                     d.update(implementation=None,
                                                              receipt_sha256=rc.sha(d["receipt"])))),
                        ("workers differ", lambda d: (d["receipt"].update(workers=3),
                                                      d.update(receipt_sha256=rc.sha(d["receipt"]))))):
        d = copy.deepcopy(c.dlog)
        edit(d)
        try:
            dlog_mod.verify_receipt(d["receipt"], d)
            bad.append(f"{label}: accepted")
        except ValueError:
            pass
    calls = []
    real = dlog_mod.verify_receipt

    def spy(receipt, dl):
        calls.append(rc.sha(receipt))
        return real(receipt, dl)
    with patch.object(dlog_mod, "verify_receipt", spy):
        c.load()
    if not calls or set(calls) != {c.dlog["receipt_sha256"]}:
        bad.append(f"the loader called verify_receipt {len(calls)} times on {calls}")
    assert not bad, bad


# ------------------------------------------------------------------------------------------------ L4
def test_portable_unit_validator(tmp_path):
    """L4 and brief item 3: "Apply the stage 2a D6 validator once corrected." The loader validates each finished
    document through `round32_p2_dispatch.validate_unit(doc, bound)` (module docstring): one call per finished unit,
    each with that unit's stored document, and a ValueError from it refuses the load."""
    if not hasattr(dispatch, "validate_unit"):
        pytest.fail("round32_p2_dispatch lacks validate_unit(doc, bound): the portable D6 unit validator of the stage "
                    "2a r2 fix (Sol 2b r1 L4)", pytrace=False)
    c = _case(tmp_path)
    finished = sorted(json.loads((c.out / "exit.json").read_text())["finished"])
    real, calls = dispatch.validate_unit, []

    def spy(doc, bound):
        calls.append(doc.get("unit") if isinstance(doc, dict) else None)
        return real(doc, bound)
    with patch.object(dispatch, "validate_unit", spy):
        c.load()
    assert sorted(calls) == finished, f"validate_unit called on {len(calls)} documents for {len(finished)} units"

    def refuse(doc, bound):
        if isinstance(doc, dict) and doc.get("unit") == finished[0]:
            raise ValueError("refused by the validator")
        return real(doc, bound)
    with patch.object(dispatch, "validate_unit", refuse), pytest.raises(ValueError):
        c.load()


def _l4(tmp: Path, name: str, members: dict, guards: dict) -> None:
    bad, n = [], 0
    _loads(_fresh(tmp, "base"), "guard", bad)
    for i, (label, edit) in enumerate(list(members.items()) + list(guards.items())):
        n += 1
        c = _fresh(tmp, f"m{i}")
        c.edit_unit(edit)
        got = _rejects(c)
        if label in guards and label.startswith("loads:"):
            if got is None:
                bad.append(f"guard: {label}: rejected")
        elif got is not None:
            bad.append(f"{'guard: ' if label in guards else ''}{label}: {got}")
    _report(name, bad, n, "malformed finished documents or pairs accepted")


def _arms(doc, fn, where="all"):
    for b, recs in doc["pairs"].items():
        for i, rec in enumerate(recs):
            if where == "all" or (b, i) == where:
                for side in ("control", "treatment"):
                    fn(rec[side])


def test_foreign_pair_token(tmp_path):
    """L4. Required: "Require the bound unit and document token, exact scheduled bank and draw positions, and
    complete requested cell records and flags. If a pair carries a token, check it." Call 22: "ACCEPT the format with
    no redundant pair token. CHANGE the loader check when a token is present. Keep the document token bound in all
    cases."

    Probe `foreign_pair_token`: pair A0 carries the token "foreign"; the loader rejects it. Member: pair B5 carries the
    token of another unit. Guards: pair A0 carrying its own document token loads; a document token that differs from
    the bound descriptor is rejected."""
    other = lambda d: d["pairs"]["B"][5].update(token="u-" + "f" * 24)  # noqa: E731
    members = {"probe: pair token foreign": lambda d: d["pairs"]["A"][0].update(token="foreign"),
               "pair token of another unit": other}
    guards = {"loads: pair token equal to the document token": lambda d: d["pairs"]["A"][0].update(token=d["token"]),
              "document token differs": lambda d: d.update(token="u-other")}
    _l4(tmp_path, "L4 foreign_pair_token", members, guards)


def test_incomplete_cell_records(tmp_path):
    """L4. Required: "Require ... complete requested cell records and flags. ... Apply the stage 2a D6 validator once
    corrected." Stage 2a D6 (Sol r2): "Require the exact requested cell set per arm and bank draw, validate each
    outcome, reason and save record".

    Probe `incomplete_cell_records`: every arm's results map is empty; the loader rejects it. Members: a requested
    cell's record null (A2 treatment); an outcome outside its domain; a save that is not a boolean; a record without
    its reason key. Guards (rejected now): a pair naming a cell the unit did not request; one arm's results empty (A2
    control) while the other arms name the cell."""
    def cell(d):
        return d["cells"][0]
    members = {
        "probe: every arm's results empty": lambda d: _arms(d, lambda a: a.update(results={})),
        "A2 treatment record null": lambda d: d["pairs"]["A"][2]["treatment"]["results"].update({cell(d): None}),
        "outcome outside its domain": lambda d: d["pairs"]["A"][2]["control"]["results"][cell(d)].update(
            outcome="won"),
        "save not a boolean": lambda d: d["pairs"]["A"][2]["control"]["results"][cell(d)].update(save="yes"),
        "reason key absent": lambda d: d["pairs"]["A"][2]["control"]["results"][cell(d)].pop("reason")}
    guards = {"a cell the unit did not request": lambda d: d["pairs"]["B"][5]["control"]["results"].update(
                  {"A1-Small": {"outcome": "cleared", "reason": None, "save": False}}),
              "A2 control results empty": lambda d: d["pairs"]["A"][2]["control"].update(results={})}
    _l4(tmp_path, "L4 incomplete_cell_records", members, guards)


def test_incomplete_arm_flags(tmp_path):
    """L4. Required: "Require ... complete requested cell records and flags." Stage 2a D6 (Sol r2): "require the
    pair and arm fields needed for the readout."

    Probe `incomplete_arm_flags`: pair A0's treatment has no flags; the loader rejects it. Members: every arm without
    flags; the A0 control without flags; one flag (`refused_rr78`) absent from the A0 treatment; `face_down` absent
    from the B3 control; the A0 treatment without `exit_cash`. Guard: an explicitly unsupported pair (B1) with every
    requested cell "unsupported" and complete arm fields loads."""
    def unsupported(d):
        rec = d["pairs"]["B"][1]
        rec.update(status="unsupported", reason="private history", cash_diff=None)
        for side in ("control", "treatment"):
            rec[side]["results"] = {c: {"outcome": "unsupported", "reason": "private history", "save": False}
                                    for c in d["cells"]}
    members = {"probe: A0 treatment flags absent": lambda d: d["pairs"]["A"][0]["treatment"].pop("flags"),
               "every arm's flags absent": lambda d: _arms(d, lambda a: a.pop("flags")),
               "A0 control flags absent": lambda d: d["pairs"]["A"][0]["control"].pop("flags"),
               "A0 treatment refused_rr78 absent": lambda d: d["pairs"]["A"][0]["treatment"]["flags"].pop(
                   "refused_rr78"),
               "B3 control face_down absent": lambda d: d["pairs"]["B"][3]["control"]["flags"].pop("face_down"),
               "A0 treatment exit_cash absent": lambda d: d["pairs"]["A"][0]["treatment"].pop("exit_cash")}
    guards = {"loads: an explicitly unsupported pair": unsupported}
    _l4(tmp_path, "L4 incomplete_arm_flags", members, guards)


def test_wrong_document_cells(tmp_path):
    """L4. Required: "Check the document's cell identity too. An explicitly unsupported pair with all required missing
    records remains missing at full weight." A7 item 14: "Check each finished document and pair against the bound unit
    and token. Check the bank keys and each ordered bank list against scheduled D."

    Probe `wrong_document_cells`: the document's cell list is ["A1-Boss"]; the loader rejects it. Members: an empty
    cell list; the cell list removed. Guards: draws A0 and A1 swapped (positions); a bank B pair stored in bank A."""
    def swap(d):
        a = d["pairs"]["A"]
        a[0], a[1] = a[1], a[0]
    members = {"probe: cells [A1-Boss]": lambda d: d.update(cells=["A1-Boss"]),
               "cells empty": lambda d: d.update(cells=[]),
               "cells removed": lambda d: d.pop("cells")}
    guards = {"draws A0 and A1 swapped": swap,
              "a bank B pair in bank A": lambda d: d["pairs"]["A"][3].update(bank="B")}
    _l4(tmp_path, "L4 wrong_document_cells", members, guards)


# ------------------------------------------------------------------------------------------------ L5
def test_optional_keys(tmp_path):
    """L5. Required: "Verify the original prepared-row hash. Compare any supplied keys to the reproduced keys. After
    validation, attach the reproduced keys to the estimator's input." A7 item 19: "If the bound units file carries
    selected `units` keys, compare them with the reproduced keys before attaching the checked list."

    Probe `optional_keys`: the bound units file stores no selected keys (the D log's and the binding's prepared-row
    hash taken over those rows); the loader accepts it and attaches the reproduced keys. Member: only the refused row
    and every second row drop their keys. Guards: a supplied key list that differs is rejected; a prepared-row hash
    that does not match the stored rows is rejected."""
    def strip(c, which):
        expected = {row["unit"]: row["units"] for row in c.rows}
        for i, row in enumerate(c.rows):
            if which(i, row):
                row.pop("units")
        c.dlog["units_sha256"] = rc.sha(dispatch._ordered(copy.deepcopy(c.rows)))   # noqa: SLF001
        c.dlog["timing_units_sha256"] = c.dlog["units_sha256"]
        lf.retimed(c.dlog)                                       # stage 2a r3 D4: the receipt timed this manifest
        c.write()
        return expected
    bad, n = [], 0
    for i, (label, which) in enumerate((("probe: no stored keys", lambda i, row: True),
                                        ("some rows without keys", lambda i, row: not row["ok"] or i % 2 == 0))):
        n += 1
        c = _fresh(tmp_path, f"m{i}")
        expected = strip(c, which)
        try:
            got = {row["unit"]: row["units"] for row in c.load()["out"]["units"]}
            if got != expected:
                bad.append(f"{label}: attached keys differ")
        except Exception as e:  # noqa: BLE001
            bad.append(f"{label}: {type(e).__name__}: {e}")
    n += 1
    c = _fresh(tmp_path, "wrong-keys")
    c.edit_json(c.tmp / "units.json", lambda rows: rows[0]["units"].pop())
    if (got := _rejects(c)) is not None:
        bad.append(f"guard: a differing supplied key list: {got}")
    n += 1
    c = _fresh(tmp_path, "wrong-hash")
    strip(c, lambda i, row: True)
    c.edit_json(c.out / "binding.json", lambda b: b.update(units="0" * 64))
    if (got := _rejects(c)) is not None:
        bad.append(f"guard: a prepared-row hash that does not match: {got}")
    _report("L5", bad, n, "units files without optional keys refused, or keys not checked")


# ------------------------------------------------------------------------------------------------ L6
def test_sample_unbound(tmp_path):
    """L6. Required: "Bind the sample bytes to `inputs.lists.sample` before parsing in production. Ensure the
    production loader consumes that verified parse for frames, winner weights, and qualifying weights. Preserve an
    explicit synthetic input path for tests without a production sample pin." A7 item 14 requires the frozen frames
    and weights.

    Probe `sample_unbound` (its seam: `load` given parsed rows, the pin taken over the rows as tab-separated text,
    header from the row keys, "\\n" line ends): a possible winner outside every frame, weight 1, loads with weight 1;
    its weight changed to 20 is rejected. Member: an extra sample row outside every frame and ledger is rejected.
    Guards: the same rows with the matching pin load; an unpinned synthetic result (no `inputs.lists`) loads."""
    def pinned(name):
        c = _fresh(tmp_path, name)
        extra = {"copy": "1", "deal": "999999", "won": "1", "end_cell": "", "design_weight": "1"}
        c.sample.append(extra)
        c.result["table"][0]["windows"][0]["winners"]["possible"].append([1, 999999])
        _repin(c, _sample_sha(c.sample))
        return c, extra
    bad, n = [], 0
    n += 1
    c, extra = pinned("probe")
    try:
        if c.load()["phase1"]["weights"]["1:999999"] != 1.0:
            bad.append("guard: the pinned rows give another weight")
    except Exception as e:  # noqa: BLE001
        bad.append(f"guard: the pinned rows do not load: {type(e).__name__}: {e}")
    extra["design_weight"] = "20"
    if (got := _rejects(c)) is not None:
        bad.append(f"probe: weight 1 -> 20 under the same pin: {got}")
    n += 1
    c, _ = pinned("extra-row")
    c.sample.append({"copy": "2", "deal": "888888", "won": "0", "end_cell": "A2_Big", "design_weight": "3"})
    if (got := _rejects(c)) is not None:
        bad.append(f"extra row under the same pin: {got}")
    n += 1
    c = _fresh(tmp_path, "unpinned")
    _repin(c, None)
    _loads(c, "guard: unpinned synthetic result", bad)
    _report("L6", bad, n, "sample rows not bound to the pinned Phase 1 result")
