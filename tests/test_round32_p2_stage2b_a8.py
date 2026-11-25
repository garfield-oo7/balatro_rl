"""Round 32 Phase 2 stage 2b: red tests for amendment A8 v2 FROZEN (`notes/decisions/rust_port/round32/amendment_A8.md`,
items 1-3), per `round32/p2_stage2b_a8_tests_brief.md`.

Sources: A8 items 1-3; the probe `validation_drop_pass` (`round32/facts/p2s2b_cr_sol1/probes.py`); the Opus r2 build
notes (`notes/decisions/advisor/round32_A8_opus_r2.md`). Code under test: `scripts/round32_p2_estimate.py`, unchanged
since `6bba67463`.

Each test quotes the A8 text it encodes and checks it over the probe's world and varied members. A member marked
"guard" passes at the head; it stops a fix that refuses too much or drops a kept behaviour. Every other member is red
at the head. A test collects every member before it fails, so its message lists all of them.

Readings these tests take:
- A cell's "lower contribution" in a bank is its E term at the main conversion with every missing paired change at -1:
  100/3000 x conversion x N x the cell's `change_<bank>` lower bound (A8 item 3, "Conversion").
- The item 1 mass of the first failing check is read from the reason (primary reason by A7 item 2's larger-mass rule,
  the cells named in the detail) and from `rule["coverage"][check]` ("open" and "kinds"), the per-check weights that
  A7 item 2 keeps visible and that the stage 2b r1 tests already read.
- Item 1 changes no reported readout: E, E_B and the `direction` field stay on the validated cells ("Reasons and
  readouts otherwise stay as A7 says"; Opus r2: "item 1 leaves E's reported bounds alone").

A8 consequence (brief item 5). Every "passes" assertion in `tests/test_round32_p2_stage2b.py`,
`test_round32_p2_stage2b_r1.py` and `test_round32_p2_load.py` was checked by running those files with `estimate`
wrapped: each row the head scores "passes" was re-checked under item 1's worst case. None of those rows has a
coverage-case cell, so item 1 flips none of them (the list is empty). `base_world` validates every cell. Sites:
stage2b.py 917, 933, 1227, 1286, 1323, 1365, 1584 (and the "passing 1" count at 1609, the same K1 row); r1 474; load 179
and stage2b.py 1785 only test membership. Item 3: the one `direct_pilot_eligible is True` assertion (stage2b.py 1137)
has no coverage-case cell, so it does not flip either. The audit ran at the current head, with the r1 tests still red;
recheck it once the r1 fixes land, since they can change which cells validate.

Data. Synthetic only: the `World` of `tests/test_round32_p2_stage2b.py` and the frozen allocator. No run folder, Phase 1
result or capture is opened.

Run: `~/.cache/jdvenvs/py-rust023/bin/python -m pytest tests/test_round32_p2_stage2b_a8.py --basetemp
jobs/round32_p2_stage2b_a8_tests/tmp` (Linux, at most 4 cores).
"""
from __future__ import annotations

import sys
from fractions import Fraction
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tests", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import round32_p2_estimate as estimator  # noqa: E402
import test_round32_p2_stage2b as sf  # noqa: E402

BOSS, SMALL = "A8-Boss", "A8-Small"
GAP = "reconstruction gap"
IC, RG = sf.IC, sf.RG
FLOOR = Fraction("0.363029")
S = Fraction(1, 30)                      # 100/3000: win-rate points per Phase 1 census weight
CONV_SMALL = Fraction(1, 4)              # sf.CONV["A8_Small"]["conversion"]; A8_Boss is 1


# ------------------------------------------------------------------------------------------------ helpers
def _run(world) -> dict:
    out, allocation, phase1 = world.build()
    return estimator.estimate(out, allocation, phase1)["rules"]["K1"]


def _report(name: str, bad: list, n: int, what: str) -> None:
    assert not bad, f"{name}: {len(bad)} failures over {n} members ({what}):\n  " + "\n  ".join(bad)


def _close(x, want) -> bool:
    return x is not None and abs(float(x) - float(want)) < 1e-9


def _kinds(r: dict, check: str) -> tuple:
    c = r["coverage"][check]
    return c["open"], round(c["kinds"][RG], 9), round(c["kinds"][IC], 9)


def _blocked(name: str, r: dict, bad: list, *, reasons: list, cells: tuple, check: str, rg: float, ic: float) -> None:
    """A8 item 1: unresolved, A7 item 2's coverage reasons by the larger mass, the detail names the cells, and the
    first failing check carries item 1's mass."""
    if r["status"] != "unresolved":
        bad.append(f"{name}: status {r['status']!r}, want unresolved (reason {r['reason']!r})")
        return
    got = sf._reasons(r)
    if got != reasons:
        bad.append(f"{name}: reasons {got}, want {reasons} ({r['reason']!r})")
    missing = [t for t in cells if t not in r["reason"]]
    if missing:
        bad.append(f"{name}: the detail does not name {missing}: {r['reason']!r}")
    if _kinds(r, check) != (True, rg, ic):
        bad.append(f"{name}: coverage[{check!r}] (open, gap, incomplete) {_kinds(r, check)}, want (True, {rg}, {ic})")


def _probe(small=sf.draws(3, 0), boss=sf.draws(0, 4)):
    """Probe `validation_drop_pass`: K1 copy 1, weight 1, D 4. A8-Boss: 12 losses at `boss`, 10 clears. A8-Small: 12
    losses at `small`, 10 clears. Every clear scores in every draw; loss controls clear less, so both cells have AUC 1.
    Returns the world and the Small clears."""
    w = sf.World()
    w.add("K1", "loss", 1, range(100, 112), BOSS, 1, boss)
    w.add("K1", "clear", 1, range(200, 210), BOSS, 1, sf.draws(4, 4))
    w.add("K1", "loss", 1, range(300, 312), SMALL, 1, small)
    clears = w.add("K1", "clear", 1, range(400, 410), SMALL, 1, sf.draws(4, 4))
    return w, clears


def _refuse_one(w, clears) -> None:
    """One Small clear refused with "reconstruction gap": pooled clear support falls from 10 to 9, so A8-Small is not
    validated but is a coverage case (scoring the refused clear would validate it)."""
    w.refused[clears[0].key] = GAP


def _coverage_case(name: str, r: dict, bad: list, cell: str = SMALL) -> None:
    c = r["cells"][cell]
    if c["validated"] or not c["coverage_case"]:
        bad.append(f"{name}: fixture: {cell} validated {c['validated']}, coverage case {c['coverage_case']}")


# ------------------------------------------------------------------------------------------------ item 1: E floor
def test_validation_drop_pass():
    """A8 item 1: "A rule passes only if every pass check holds for the validated cells and also for every set formed
    by adding any subset of its coverage-case cells. ... For E and E minus W this reduces to a single worst case: the
    lower bound over the validated cells, plus the sum of min(0, lower contribution) over the coverage-case cells."
    "If a check fails only through coverage-case cells, the rule is unresolved. Take the first such check ... Its mass
    is the unknown AUC mass of the coverage-case cells whose lower contribution is negative in that check, plus the
    unknown loss mass of every cell in that worst case ... The detail names those cells."

    Probe `validation_drop_pass`. Boss contributes 12 x 1 / 30 = 2/5; Small 12 x (-3/4) x 1/4 / 30 = -3/40.
    - Guard, full coverage: both cells validate, E = 13/40 = 0.325 < floor, unresolved.
    - Probe, one Small clear refused: Small is a coverage case; reported E stays 2/5 on the validated Boss. Worst case
      2/5 - 3/40 = 13/40 < floor, so K1 stays unresolved. First failing check: the E floor. Its mass: Small's refused
      clear ("reconstruction gap" 1) plus bank A loss mass of Boss and Small (0). Reasons ["reconstruction gap"], the
      detail names A8-Small.
    - Guard, positive contribution: Small losses at +1/4 (contribution 12 x 1/4 x 1/4 / 30 = 1/40 >= 0) with the same
      refusal. min(0, 1/40) = 0, so the worst case is 2/5 and K1 still passes ("A cell whose lower contribution is at
      least zero cannot move a pass check", Opus r2)."""
    boss, small = S * 12, S * 12 * Fraction(-3, 4) * CONV_SMALL
    assert (boss, small, boss + small) == (Fraction(2, 5), Fraction(-3, 40), Fraction(13, 40))
    assert boss + small < FLOOR <= boss
    bad, n = [], 3

    w, clears = _probe()
    r = _run(w)
    if not r["cells"][SMALL]["validated"] or r["status"] != "unresolved" or not _close(r["E"]["main"]["lower"],
                                                                                         boss + small):
        bad.append(f"guard full coverage: Small validated {r['cells'][SMALL]['validated']}, status {r['status']}, "
                   f"E {r['E']['main']}")

    w, clears = _probe()
    _refuse_one(w, clears)
    r = _run(w)
    _coverage_case("probe", r, bad)
    if not (_close(r["E"]["main"]["lower"], boss) and _close(r["E"]["main"]["upper"], boss)):
        bad.append(f"guard probe: reported E {r['E']['main']}, want {float(boss)} on the validated cells")
    _blocked("probe", r, bad, reasons=[RG], cells=(SMALL,), check="E floor", rg=1.0, ic=0.0)

    w, clears = _probe(small=sf.draws(0, 1))
    _refuse_one(w, clears)
    r = _run(w)
    _coverage_case("guard positive contribution", r, bad)
    if (r["status"], r["reason"]) != ("passes", ""):
        bad.append(f"guard positive contribution: status {r['status']!r}, reason {r['reason']!r}, want passes")
    _report("A8 item 1 validation_drop_pass", bad, n, "passes that a refused harmful cell creates")


def test_zero_allocation_coverage_case_blocks_a_pass():
    """A8 item 1: "Zero-allocation units count as "incomplete coverage"." "Item 1 counts zero-allocation coverage cases
    whatever item 2 decides." A7 item 2: a coverage case includes "missing, refused, unsupported and zero-allocation
    evidence"; "Zero-allocation units supply no observed support in the actual validation."

    The probe's losses; the 10 Boss clears are winners (draws 4, 4: W = 0), and the 10 Small clears sit in 10 one-unit
    strata (copies 1-10). With a clear cap of 19, the winner reserve takes 10 and the ordinary quota 9 cycles over the
    10 Small strata, so one stratum gets no allocation. Small has 9 observed clears and 10 possible: a coverage case
    through zero-allocation evidence only. Reported E = 2/5 on the Boss; the worst case 13/40 < floor. The E floor
    mass is that stratum's weight 1, "incomplete coverage": reasons ["incomplete coverage"], A8-Small named."""
    w = sf.World()
    w.add("K1", "loss", 1, range(100, 112), BOSS, 1, sf.draws(0, 4))
    w.add("K1", "clear", 1, range(200, 210), BOSS, 1, sf.draws(4, 4), winner=True)
    w.add("K1", "loss", 1, range(300, 312), SMALL, 1, sf.draws(3, 0))
    for c in range(1, 11):
        w.add("K1", "clear", c, [400 + c], SMALL, 1)
    a = w.allocate(clear_cap=19)
    n_small = sorted(a.strata[("K1", "clear", (c, SMALL))].n for c in range(1, 11))
    assert n_small == [0] + [1] * 9, f"fixture: one zero-allocation Small clear stratum, got {n_small}"
    for c in range(1, 11):
        for u in a.strata[("K1", "clear", (c, SMALL))].selected:
            w.set(u, sf.draws(4, 4))
    bad, n = [], 1
    r = _run(w)
    _coverage_case("zero allocation", r, bad)
    if r["cells"][SMALL]["support"]["pooled_observed"]["clear"] != 9:
        bad.append(f"fixture: Small support {r['cells'][SMALL]['support']}")
    _blocked("zero allocation", r, bad, reasons=[IC], cells=(SMALL,), check="E floor", rg=0.0, ic=1.0)
    _report("A8 item 1 zero allocation", bad, n, "passes through a zero-allocation coverage case")


# ------------------------------------------------------------------------------------------------ item 1: E minus W
def _ew_world(small=sf.draws(3, 0)):
    """A8-Boss: 15 losses at +1 (E 15/30 = 1/2) and 10 winners, 3 of which lose every clear in the treatment (W =
    3/30 = 1/10). A8-Small as the probe, one clear refused."""
    w = sf.World()
    w.add("K1", "loss", 1, range(100, 115), BOSS, 1, sf.draws(0, 4))
    for i, u in enumerate(w.add("K1", "clear", 1, range(200, 210), BOSS, 1, winner=True)):
        w.set(u, sf.draws(4, 0) if i < 3 else sf.draws(4, 4))
    w.add("K1", "loss", 1, range(300, 312), SMALL, 1, small)
    clears = w.add("K1", "clear", 1, range(400, 410), SMALL, 1, sf.draws(4, 4))
    _refuse_one(w, clears)
    return w


def test_E_minus_W_uses_the_same_worst_case():
    """A8 item 1: "The checks are E at least the floor, E minus W at least the floor, and direction." "For E and E minus
    W this reduces to a single worst case ... W is unchanged." The first failing check is taken "in A7 item 2's order
    (the E floor, E minus the frozen W bound, then direction)"; for E minus W the loss mass is bank A's.

    Validated: E = 1/2, W = 1/10, E - W = 2/5 >= floor: the head passes. Worst case: E = 1/2 - 3/40 = 17/40 >= floor
    (the E floor holds), E - W = 13/40 < floor. First failing check: E minus W, mass "reconstruction gap" 1 (Small's
    refused clear). Guard: Small losses at +1/4 (positive contribution) still pass."""
    e, small, W = S * 15, S * 12 * Fraction(-3, 4) * CONV_SMALL, S * 3
    assert e + small >= FLOOR > e + small - W and e - W >= FLOOR
    bad, n = [], 2
    r = _run(_ew_world())
    _coverage_case("E minus W", r, bad)
    if not (_close(r["W"]["bound"], W) and _close(r["E"]["main"]["lower"], e)):
        bad.append(f"fixture: W {r['W']['bound']}, E {r['E']['main']}")
    if r["coverage"]["E floor"]["open"]:
        bad.append(f"E minus W: the E floor check holds in the worst case (17/40) but is open: {r['coverage']}")
    _blocked("E minus W", r, bad, reasons=[RG], cells=(SMALL,), check="E minus W", rg=1.0, ic=0.0)
    r = _run(_ew_world(small=sf.draws(0, 1)))
    _coverage_case("guard positive contribution", r, bad)
    if r["status"] != "passes":
        bad.append(f"guard positive contribution: status {r['status']!r}, reason {r['reason']!r}")
    _report("A8 item 1 E minus W", bad, n, "E minus W checks that skip the coverage-case worst case")


# ------------------------------------------------------------------------------------------------ item 1: direction
def _dir_world(small_B=sf.draws(4, 0), unsupported_B=0, unsupported_A_boss=0):
    """Bank A: A8-Boss 15 losses at +1 (E 1/2), A8-Small 16 losses at 0. Bank B: Boss at +1/4 (E_B 1/8), Small at
    `small_B`. Every loss control is 0 in bank A, every clear scores, so both cells have AUC 1; Small has 10 clears, one
    refused. `unsupported_B` Small losses have all four bank B pairs unsupported; `unsupported_A_boss` Boss losses have
    all four bank A pairs unsupported (bank B scored)."""
    w = sf.World()
    boss = w.add("K1", "loss", 1, range(100, 115), BOSS, 1, sf.draws(0, 4), sf.draws(0, 1))
    for u in boss[:unsupported_A_boss]:
        w.set(u, [None] * sf.D, sf.draws(0, 1))
    w.add("K1", "clear", 1, range(200, 210), BOSS, 1, sf.draws(4, 4))
    small = w.add("K1", "loss", 1, range(300, 316), SMALL, 1, sf.draws(0, 0), small_B)
    for u in small[:unsupported_B]:
        w.set(u, sf.draws(0, 0), [None] * sf.D)
    clears = w.add("K1", "clear", 1, range(400, 410), SMALL, 1, sf.draws(4, 4))
    _refuse_one(w, clears)
    return w


def test_direction_worst_case_blocks_a_pass():
    """A8 item 1: "For direction, every such set must give a fixed and matching sign in both banks under A7 item 4."
    A7 item 4: "Two fixed, equal signs match."

    Bank A: E = 1/2 with Small's contribution 0 in bank A, so the E floor and E minus W checks hold in the worst case.
    Bank B: validated E_B = 15 x 1/4 / 30 = 1/8 > 0 (the head: direction match, passes); Small's bank B lower
    contribution 16 x (-1) x 1/4 / 30 = -2/15, so the worst case E_B = 1/8 - 2/15 = -1/120 < 0: the sign is not fixed.
    K1 is unresolved; the first failing check is direction, mass "reconstruction gap" 1. The reported direction stays
    "match" (a readout on the validated cells). Guard: Small at 0 in bank B too (contribution 0) still passes."""
    eb, small_b = S * 15 * Fraction(1, 4), S * 16 * -1 * CONV_SMALL
    assert (eb, eb + small_b) == (Fraction(1, 8), Fraction(-1, 120))
    bad, n = [], 2
    r = _run(_dir_world())
    _coverage_case("direction", r, bad)
    if not (_close(r["E_B"]["main"]["lower"], eb) and r["direction"] == "match"):
        bad.append(f"guard direction readout: E_B {r['E_B']['main']}, direction {r['direction']!r}")
    for check in ("E floor", "E minus W"):
        if r["coverage"][check]["open"]:
            bad.append(f"direction: {check} holds in the worst case but is open")
    _blocked("direction", r, bad, reasons=[RG], cells=(SMALL,), check="direction", rg=1.0, ic=0.0)
    r = _run(_dir_world(small_B=sf.draws(0, 0)))
    _coverage_case("guard zero contribution", r, bad)
    if r["status"] != "passes":
        bad.append(f"guard zero contribution: status {r['status']!r}, reason {r['reason']!r}")
    _report("A8 item 1 direction", bad, n, "passes whose bank B sign a coverage-case cell can flip")


def test_direction_mass_counts_each_bank_whose_sign_is_not_fixed():
    """A8 item 1: the direction mass is "the unknown AUC mass of the coverage-case cells whose lower contribution is
    negative in that check, plus the unknown loss mass of every cell in that worst case: ... the bank whose sign is not
    fixed for direction." Item 3: "item 1's "the bank whose sign is not fixed" reads as "each bank whose sign is not
    fixed"". A7 item 2: "When both kinds appear in the first open check, list the larger mass ... first."

    The direction world plus two Small losses with every bank B pair unsupported (bank B mass 2 x 4 x 1/4 = 2,
    "incomplete coverage"), and one Boss loss with every bank A pair unsupported (bank A mass 1). Bank A: E in
    [13/30, 15/30], a fixed positive sign in the worst case (Small adds 0 in bank A). Bank B: worst case -1/120 as
    before, not fixed. Direction mass: Small's refused clear ("reconstruction gap" 1) plus bank B loss mass 2 over Boss
    and Small; bank A's fixed sign adds nothing. Reasons ["incomplete coverage", "reconstruction gap"]; the direction
    check holds gap 1 and incomplete 2 (3 if bank A were counted; gap first if bank B were left out)."""
    assert S * 13 >= FLOOR
    bad, n = [], 1
    r = _run(_dir_world(unsupported_B=2, unsupported_A_boss=1))
    _coverage_case("direction mass", r, bad)
    if not (r["cells"][BOSS]["validated"] and _close(r["E"]["main"]["lower"], S * 13)):
        bad.append(f"fixture: Boss validated {r['cells'][BOSS]['validated']}, E {r['E']['main']}")
    _blocked("direction mass", r, bad, reasons=[IC, RG], cells=(SMALL,), check="direction", rg=1.0, ic=2.0)
    _report("A8 item 1 direction mass", bad, n, "direction masses outside item 1's rule")


# ------------------------------------------------------------------------------------------------ item 2
def _veto_world(zero: bool):
    """K1 at A8-Boss only: 12 losses at 0 (copy 1), and clears in one-unit strata, copies 1-10 (`zero`) or 1-9. Clear
    cap 9: with 10 strata the cycling step leaves one stratum with no allocation. Phase 1's all-later E_max is set to
    [0.2, 0.3], below the floor."""
    w = sf.World()
    w.add("K1", "loss", 1, range(100, 112), BOSS, 1, sf.draws(0, 0))
    for c in range(1, 11 if zero else 10):
        w.add("K1", "clear", c, [200 + c], BOSS, 1)
    w.emax_all["K1"] = {"lower": 0.2, "upper": 0.3}
    a = w.allocate(clear_cap=9)
    for st in a.strata.values():
        for u in st.selected:
            if u.key not in w.spec:
                w.set(u, sf.draws(4, 4))
    return w, a


def test_failure_veto_from_a_zero_allocation_coverage_case():
    """A8 item 2: "Reading: any open coverage case vetoes a failure, including one that only zero-allocation units
    could resolve. The row stays unresolved with the coverage reason of A7 item 2, and the detail names the cell."
    Opus r2: "Add a synthetic fixture where the only coverage case comes from a zero-allocation stratum and the ceiling
    is below the floor, and assert "unresolved"."

    Guard (the head already vetoes, Opus r2 fact 3). With 10 strata, A8-Boss has 9 observed clears and 10 possible:
    its only coverage case is the zero-allocation stratum (weight 1, "incomplete coverage"). The row is unresolved,
    "incomplete coverage" is among its reasons (after "unvalidated horizon", A7 item 1) and the detail names A8-Boss.
    Guard: without the tenth stratum there is no coverage case and the row fails."""
    bad, n = [], 2
    w, a = _veto_world(True)
    ns = sorted(st.n for k, st in a.strata.items() if k[1] == "clear")
    assert ns == [0] + [1] * 9, f"fixture: one zero-allocation clear stratum, got {ns}"
    r = _run(w)
    c = r["cells"][BOSS]
    if c["validated"] or not c["coverage_case"] or c["support"]["pooled_observed"]["clear"] != 9:
        bad.append(f"fixture: Boss validated {c['validated']}, coverage case {c['coverage_case']}, {c['support']}")
    if r["status"] != "unresolved" or IC not in sf._reasons(r) or BOSS not in r["reason"]:
        bad.append(f"zero-allocation veto: status {r['status']!r}, reason {r['reason']!r}")
    if _kinds(r, "validation") != (True, 0.0, 1.0):
        bad.append(f"zero-allocation veto: validation check {_kinds(r, 'validation')}, want (True, 0.0, 1.0)")
    w, _ = _veto_world(False)
    r = _run(w)
    if (r["status"], r["reason"]) != ("failed", "all-later E_max below the floor"):
        bad.append(f"guard no coverage case: status {r['status']!r}, reason {r['reason']!r}, want failed")
    _report("A8 item 2 failure veto", bad, n, "failures with an open zero-allocation coverage case")


# ------------------------------------------------------------------------------------------------ item 3
def _pilot_world(emax_all: float, refuse: bool):
    """The probe with the Boss at 12 x 3/4 / 30 = 3/10 (Opus r2's hand example): full coverage E = 3/10 - 3/40 = 9/40.
    Phase 1's all-later E_max is `emax_all` at both bounds; W = 0 (no winners)."""
    w, clears = _probe(boss=sf.draws(0, 3))
    w.emax_all["K1"] = {"lower": emax_all, "upper": emax_all}
    if refuse:
        _refuse_one(w, clears)
    return w


def test_direct_pilot_eligibility_uses_the_coverage_case_worst_case():
    """A8 item 3: "Direct-pilot eligibility (A7 item 12): use E's lower bound plus the sum of min(0, lower contribution)
    over the coverage-case cells, as in item 1. A refusal that removes a harmful cell then cannot make a pilot
    eligible." A7 item 12: the outside ceiling is "the rule's all-later E_max upper bound minus its E_max on validated
    cells"; direct eligibility needs "a yes plausibility answer, and E's lower bound plus the outside ceiling at least
    the floor".

    Boss 3/10, Small -3/40, E_max on validated cells 15/30 (full) or 12/30 (Small refused).
    - Guard, full coverage, E_max all-later 0.52: E 9/40, outside 0.02: not eligible.
    - Probe, Small refused, 0.52: E 3/10, outside 0.12. The old rule: 3/10 + 0.12 = 0.42 >= floor, eligible. A8: 9/40 +
      0.12 = 0.345 < floor: not eligible. The plausibility answer (E's upper bound 3/10 + 0.12 >= floor) stays yes.
    - Guard, Small refused, 0.7: outside 0.3. A9 v3 (FROZEN) removes the pilot coverage cell Small's E_max (12/30 x 1/4
      = 0.1) from the outside credit: 9/40 + 0.3 - 0.1 = 0.425 >= floor: still eligible. (Was 0.6 before A9; raised by
      the coordinator's A9-consequence ruling of 25 Nov 2026 so the guard keeps its purpose.)"""
    boss, small = S * 12 * Fraction(3, 4), S * 12 * Fraction(-3, 4) * CONV_SMALL
    assert (boss, boss + small) == (Fraction(3, 10), Fraction(9, 40))
    x1, x2 = Fraction("0.52"), Fraction("0.7")
    emax_small = S * 12 * CONV_SMALL                      # A9: Small's E_max leaves the outside credit
    assert boss + small + (x1 - S * 15) < FLOOR
    assert boss + (x1 - S * 12) >= FLOOR > boss + small + (x1 - S * 12)
    assert boss + small + (x2 - S * 12 - emax_small) >= FLOOR
    bad, n = [], 3
    r = _run(_pilot_world(0.52, False))
    if r["direct_pilot_eligible"] is not False:
        bad.append(f"guard full coverage: eligible {r['direct_pilot_eligible']}")
    r = _run(_pilot_world(0.52, True))
    _coverage_case("probe", r, bad)
    if not _close(r["exposure"]["outside_ceiling"], x1 - S * 12) or r["outside_reach_closes_gap"] is not True:
        bad.append(f"guard probe: outside {r['exposure']['outside_ceiling']}, plausible {r['outside_reach_closes_gap']}")
    if r["direct_pilot_eligible"] is not False:
        bad.append(f"probe: eligible {r['direct_pilot_eligible']}; A8 worst case {float(boss + small + x1 - S * 12)} "
                   f"is below the floor")
    r = _run(_pilot_world(0.7, True))
    if r["direct_pilot_eligible"] is not True:
        bad.append(f"guard large ceiling: eligible {r['direct_pilot_eligible']}, want True (0.425 >= floor)")
    _report("A8 item 3 pilot eligibility", bad, n, "pilots made eligible by a refused harmful cell")


@pytest.mark.parametrize("world", ["validation_drop_pass", "direction", "pilot"])
def test_item_1_changes_no_reported_readout(world):
    """Guard. A8 item 1: "This mass rule changes reasons and details only." "Reasons and readouts otherwise stay as A7
    says." Opus r2: "Plan 6.4 still fixes E on the validated cells, and item 1 leaves E's reported bounds alone." The
    validated set, E, E_B, W, E_max on validated cells and the reported direction are the validated cells' values."""
    if world == "validation_drop_pass":
        w, clears = _probe()
        _refuse_one(w, clears)
    elif world == "direction":
        w = _dir_world()
    else:
        w = _pilot_world(0.52, True)
    r = _run(w)
    assert [t for t, c in r["cells"].items() if c["validated"]] == [BOSS]
    assert _close(r["emax_validated"], S * {"direction": 15}.get(world, 12))
    assert r["direction"] == "match" and _close(r["W"]["bound"], 0)
    want = {"validation_drop_pass": S * 12, "direction": S * 15, "pilot": S * 9}[world]
    assert _close(r["E"]["main"]["lower"], want) and _close(r["E"]["main"]["upper"], want)
