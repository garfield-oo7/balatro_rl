"""Round 32 Phase 2 stage 2b: red tests for amendment A9 v3 FROZEN (`notes/decisions/rust_port/round32/amendment_A9.md`,
item 1 and its two freeze clarifications), per `round32/p2_stage2b_a9_tests_brief.md`.

Sources: A9 v3; the council reviews `notes/decisions/advisor/round32_A9_{sol,opus}_r{1,2,3}.md`; Sol's probe
`pilot_refusal_flip` (`round32/facts/p2s2b_cr_sol2/probes.py`). The worlds are the seats' worlds, rebuilt here from the
reviews and the scratch scripts under `jobs/a9_*` (read, not imported). Code under test: `scripts/round32_p2_estimate.py`
as committed at 8bee8de53.

How the tests work. Each member builds a synthetic K1 world, runs `estimate`, and checks three things in order:
1. the cell states the member depends on (validated, `coverage_case`, support, AUC bounds);
2. `_reference`, A9 v3 computed from the estimator's public per-cell outputs, gives the declared verdict and the declared
   failing check, so the world isolates what it claims to test;
3. the estimator's `direct_pilot_eligible` and the row's note.
Steps 1 and 2 are fixture checks and pass at the head. A member marked red fails step 3 at the head, which gives the
A8 item 3 answer. A member marked guard passes now and stops a fix that refuses too much or moves a published value.

Readings these tests take (the report lists them under "Reading needed"):
- The row's note is `exposure["note"]`, the outside-reach note the rule table prints beside "direct pilot eligible".
  It names each failing added check by a case-insensitive token ("lower", "upper", "direction") and each pilot coverage
  cell by name. No other wording is pinned.
- Freeze clarification 1, second half: at each conversion at which E is reported (main, undiscounted, heavier), the
  direction check uses both banks at that conversion. Bank B is recomputed from the cells, since E_B is published at
  the main conversion only.
- A pilot coverage cell's "allocated own frame contains both labels" reads as `support.rule_allocated` at least 1 for
  each label (a refused unit is allocated).
- A range end at exactly zero is not a fixed sign (Opus r3's edge case). No world here reaches it.

Data. Synthetic only: the `World` of `tests/test_round32_p2_stage2b.py` and the frozen allocator. No run folder, Phase 1
result or capture is opened.

Run: `TMPDIR=<repo>/jobs/round32_p2_stage2b_a9_tests/tmp taskset -c 4,5 ~/.cache/jdvenvs/py-rust023/bin/python -m pytest
tests/test_round32_p2_stage2b_a9.py --basetemp jobs/round32_p2_stage2b_a9_tests/tmp/pytest` (Linux, 2 cores).
"""
from __future__ import annotations

import functools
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
FLOOR = Fraction("0.363029")
S = Fraction(1, 30)                      # 100/3000: win-rate points per Phase 1 census weight
# A7 item 15 conversions of `sf.CONV`: the Boss 1 at every conversion; Small 1/4 main, 2 x main undiscounted, main / 2
# heavier. Written out so the tests do not depend on a private helper of the estimator.
CONVS = {BOSS: {"main": 1.0, "undiscounted": 1.0, "heavier": 1.0},
         SMALL: {"main": 0.25, "undiscounted": 0.5, "heavier": 0.125}}
CONVERSIONS = ("main", "undiscounted", "heavier")
SUPPORT_MIN, AUC_MIN = 10, 0.70          # A7 item 7 gates
draws = sf.draws


# ------------------------------------------------------------------------------------------------ worlds
def _k1_boss(w, losses=14, change=draws(0, 3), B=None, winner=False):
    """K1 A8-Boss: `losses` unit-weight losses and 10 clears that score in every draw (AUC 1). Returns the clears."""
    w.add("K1", "loss", 1, range(100, 100 + losses), BOSS, 1, change, B)
    return w.add("K1", "clear", 1, range(200, 210), BOSS, 1, draws(4, 4), winner=winner)


def _small_clears(w):
    return w.add("K1", "clear", 1, range(400, 410), SMALL, 1, draws(4, 4))


def _emax(w, x):
    w.emax_all["K1"] = {"lower": float(x), "upper": float(x)}


def sol_probe(ea=Fraction(47, 75)):
    """Sol's `pilot_refusal_flip`. Boss 14 losses at +3/4 (E 7/20); Small 12 losses at -3/4 (contribution -3/40, E_max
    1/10). All-later E_max `ea`: 47/75 is the probe, 9/10 the positive control."""
    w = sf.World()
    _k1_boss(w)
    w.add("K1", "loss", 1, range(300, 312), SMALL, 1, draws(3, 0))
    c = _small_clears(w)
    _emax(w, ea)
    return w, c


def opus_straddle():
    """Opus r1. Boss 14 losses, two of four draws +1, one 0 and one unsupported: [7/60, 7/20]. Small 12 losses at +1/4
    (contribution +1/40). All-later E_max 9/10."""
    d = draws(0, 2)
    d[-1] = None
    w = sf.World()
    _k1_boss(w, change=d)
    w.add("K1", "loss", 1, range(300, 312), SMALL, 1, draws(0, 1))
    c = _small_clears(w)
    _emax(w, Fraction(9, 10))
    return w, c


def opus_direction():
    """Opus r1. Bank A: Boss 14 losses at +3/4 (7/20), Small 0. Bank B: 7 Boss losses at +1/4 and 7 at 0 (7/120),
    Small 12 losses at -1 (contribution -1/10). All-later E_max 9/10."""
    w = sf.World()
    w.add("K1", "loss", 1, range(100, 107), BOSS, 1, draws(0, 3), draws(0, 1))
    w.add("K1", "loss", 1, range(107, 114), BOSS, 1, draws(0, 3), draws(0, 0))
    w.add("K1", "clear", 1, range(200, 210), BOSS, 1, draws(4, 4))
    w.add("K1", "loss", 1, range(300, 312), SMALL, 1, draws(0, 0), draws(4, 0))
    c = _small_clears(w)
    _emax(w, Fraction(9, 10))
    return w, c


def sol_direction(ea=Fraction(93, 100)):
    """Sol r1. Boss 12 losses at +1/4 in both banks (1/10). Small 12 losses of weight 2: bank A -1/4 (contribution
    -1/20), bank B -1 (-1/5). All-later E_max 0.93."""
    w = sf.World()
    _k1_boss(w, losses=12, change=draws(0, 1), B=draws(0, 1))
    w.add("K1", "loss", 1, range(300, 312), SMALL, 2, draws(1, 0), draws(4, 0))
    c = _small_clears(w)
    _emax(w, ea)
    return w, c


def sol_straddle(ea=Fraction("0.6433")):
    """Sol r1. Boss as the probe (7/20). Small 11 losses at 0 and one unfinished loss of weight 3 (contribution
    [-1/40, +1/40]). All-later E_max 0.6433 (Sol's 0.060 ceiling, Opus r3) or 47/75 (Opus r2's guess)."""
    w = sf.World()
    _k1_boss(w)
    w.add("K1", "loss", 1, range(300, 311), SMALL, 1, draws(0, 0))
    w.add("K1", "loss", 1, range(311, 312), SMALL, 3, [None] * sf.D)
    c = _small_clears(w)
    _emax(w, ea)
    return w, c


def _k2_small(w, clears=8):
    """K2's Small frame: `clears` clears of weight 2 that score in every draw, 100 unit-weight losses that never do."""
    c = w.add("K2", "clear", 1, range(5000, 5000 + clears), SMALL, 2, draws(4, 4))
    w.add("K2", "loss", 1, range(6000, 6100), SMALL, 1, draws(0, 0))
    return c


def sol_fourth(ea=Fraction(47, 75)):
    """Sol r2 (rebuilt as Opus r3 `worlds.py::sol_fourth`). K1: the probe's losses; Boss clears in the winner reserve;
    Small clears 9, 9 and 8 (copies 1-3, both arms clearing 2 of 4); K2's Small frame. Clear cap 20, so K1's Small gets
    2 allocated clears and 24 zero-allocation ones. Returns K2's Small clears, the ones refused."""
    w = sf.World()
    _k1_boss(w, winner=True)
    w.add("K1", "loss", 1, range(300, 312), SMALL, 1, draws(3, 0))
    base = 400
    for cp, n in zip((1, 2, 3), (9, 9, 8)):
        w.add("K1", "clear", cp, range(base, base + n), SMALL, 1, draws(2, 2))
        base += 100
    c = _k2_small(w)
    _emax(w, ea)
    w.allocate(600, 20)
    return w, c


def no_own_clear():
    """K1 Small has 12 losses at -3/4 and no clear unit; K2 supplies 12 pooled Small clears. Small cannot validate and is
    no A7 coverage case (its own frame has no clear), so its E_max stays in the outside credit."""
    w = sf.World()
    _k1_boss(w)
    w.add("K1", "loss", 1, range(300, 312), SMALL, 1, draws(3, 0))
    _k2_small(w, clears=12)
    _emax(w, Fraction(47, 75))
    return w, []


def own_auc_active():
    """K1 Small: 12 losses at -3/4 and 10 allocated clears whose controls clear 2 of 4, below every loss's 3 of 4: own
    AUC [0, 0], active at the frozen allocation (10 allocated clears). K2 supplies 12 pooled clears (pooled AUC 0.95)."""
    w = sf.World()
    _k1_boss(w)
    w.add("K1", "loss", 1, range(300, 312), SMALL, 1, draws(3, 0))
    w.add("K1", "clear", 1, range(400, 410), SMALL, 1, draws(2, 2))
    _k2_small(w, clears=12)
    _emax(w, Fraction(47, 75))
    return w, []


def helpful_cell(ea, harmed_winners=0):
    """Boss 12 losses at +3/4 (3/10, E_max 2/5); Small 12 losses at +1/4 (contribution +1/40, E_max 1/10). The tests refuse
    one Small clear. All-later E_max `ea`. With `harmed_winners`, the Boss clears are winners and that many lose every
    clear in the treatment (W = harmed_winners / 30, as the A8 tests' `_ew_world`)."""
    w = sf.World()
    boss = _k1_boss(w, losses=12, winner=bool(harmed_winners))
    for u in boss[:harmed_winners]:
        w.set(u, draws(4, 0))
    w.add("K1", "loss", 1, range(300, 312), SMALL, 1, draws(0, 1))
    c = _small_clears(w)
    _emax(w, ea)
    return w, c


def conv_bank_A():
    """Boss 12 losses at +3/4 (3/10). Small 16 losses of weight 2 at -3/4: contribution -1/5 main, -2/5 undiscounted,
    -1/10 heavier, in both banks; E_max 4/15. All-later E_max 1."""
    w = sf.World()
    _k1_boss(w, losses=12)
    w.add("K1", "loss", 1, range(300, 316), SMALL, 2, draws(3, 0))
    c = _small_clears(w)
    _emax(w, 1)
    return w, c


def conv_bank_B():
    """Bank A: Boss 14 losses at +3/4 (7/20), Small 0. Bank B: Boss at +1/4 (7/60), Small 12 losses at -1: contribution
    -1/10 main, -1/5 undiscounted, -1/20 heavier. All-later E_max 9/10."""
    w = sf.World()
    _k1_boss(w, B=draws(0, 1))
    w.add("K1", "loss", 1, range(300, 312), SMALL, 1, draws(0, 0), draws(4, 0))
    c = _small_clears(w)
    _emax(w, Fraction(9, 10))
    return w, c


WORLDS = {
    "sol_probe": sol_probe,
    "positive_control": lambda: sol_probe(Fraction(9, 10)),
    "opus_straddle": opus_straddle,
    "opus_direction": opus_direction,
    "sol_direction": sol_direction,
    "sol_straddle": sol_straddle,
    "sol_straddle_47_75": lambda: sol_straddle(Fraction(47, 75)),
    "sol_fourth": sol_fourth,
    "fourth_positive_control": lambda: sol_fourth(Fraction(9, 10)),
    "no_own_clear": no_own_clear,
    "own_auc_active": own_auc_active,
    "helpful_cell_0.52": lambda: helpful_cell(Fraction("0.52")),
    "helpful_cell_0.47": lambda: helpful_cell(Fraction("0.47")),
    "helpful_cell_0.60": lambda: helpful_cell(Fraction("0.6")),
    "helpful_cell_0.60_W": lambda: helpful_cell(Fraction("0.6"), harmed_winners=2),
    "conv_bank_A": conv_bank_A,
    "conv_bank_B": conv_bank_B,
}


@functools.lru_cache(maxsize=None)
def _row(world: str, mode: str) -> dict:
    w, clears = WORLDS[world]()
    if mode == "refused":
        w.refused[clears[0].key] = GAP
    elif mode == "unfinished":
        w.missing.add(clears[0].key)
    else:
        assert mode == "none"
    out, allocation, phase1 = w.build()
    return estimator.estimate(out, allocation, phase1)["rules"]["K1"]


# ------------------------------------------------------------------------------------------------ reference A9 v3
def _contrib(r: dict, t: str, b: str, k: str, c: str = "main") -> float:
    """A cell's E contribution bound in bank b at conversion c: 100/3000 x conversion x N x change bound."""
    cell = r["cells"][t]
    return 0.0 if cell["N"] <= 0 else float(S) * CONVS[t][c] * cell["N"] * cell[f"change_{b}"][k]


def _emax_cell(r: dict, t: str) -> float:
    """A9: "Compute each cell's E_max as 100 x (weighted N / 3,000) x the main conversion.\""""
    return float(S) * CONVS[t]["main"] * r["cells"][t]["N"]


def _extra_case(c: dict) -> bool:
    """A9: "any unvalidated cell whose possible pooled support and pooled AUC upper bound meet the pooled gates, and
    whose allocated own frame contains both labels. For this additional case, apply the own-rule AUC activation test to
    the frozen allocation under A7 item 7. If it is active, require the own-rule AUC upper bound to reach its gate."
    Freeze clarification 2: the activation test uses allocated support."""
    s, pa, own = c["support"], c["auc_pooled"], c["auc_rule"]
    if c["validated"] or min(s["pooled_possible"].values()) < SUPPORT_MIN:
        return False
    if pa["upper"] is None or pa["upper"] < AUC_MIN or min(s["rule_allocated"].values()) < 1:
        return False
    if min(s["rule_allocated"].values()) >= SUPPORT_MIN:
        return own["upper"] is not None and own["upper"] >= AUC_MIN
    return True


def _pilot_cells(r: dict, force=()) -> list:
    """A9: "Pilot coverage cells include every A7 item 2 coverage-case cell", plus the additional case. `force` adds
    cells by hand, to show that a guard world bites."""
    return [t for t, c in r["cells"].items()
            if not c["validated"] and (c["coverage_case"] or _extra_case(c) or t in force)]


def _sign(lo: float, hi: float) -> int:
    return 1 if lo > 0 else -1 if hi < 0 else 0


def _reference(r: dict, force=()) -> dict:
    """A9 v3 direct eligibility from public fields: usable E, a yes plausibility answer and the three checks over the
    pilot coverage cells P. Returns P, the outside credit, the endpoints, the failing checks and the verdict.

    - Lower: E's validated lower bound + sum over P of min(0, bank A lower contribution) + (published outside ceiling -
      sum over P of E_max), at the floor before and after subtracting W.
    - Upper: E's bank A upper bound + sum over P of max(0, upper contribution), strictly below the floor.
    - Direction, at each conversion: each bank's validated range widened by P's min(0, lower) and max(0, upper)
      contributions has a fixed sign, and the two signs match."""
    P = _pilot_cells(r, force)
    V = [t for t, c in r["cells"].items() if c["validated"] and c["N"] > 0]
    credit = r["exposure"]["outside_ceiling"] - sum(_emax_cell(r, t) for t in P)
    got = {"P": P, "credit": credit, "fails": set(), "direction": {}, "lower": None, "upper": None}
    if r["direction"] != "match":
        got["eligible"] = False
        return got
    EA, W = r["E"]["main"], r["W"]["bound"]
    lower = EA["lower"] + sum(min(0.0, _contrib(r, t, "A", "lower")) for t in P) + credit
    upper = EA["upper"] + sum(max(0.0, _contrib(r, t, "A", "upper")) for t in P)
    if not (lower >= FLOOR and lower - W >= FLOOR):
        got["fails"].add("lower")
    if not upper < FLOOR:
        got["fails"].add("upper")
    for c in CONVERSIONS:
        signs = []
        for b in "AB":
            lo = sum(_contrib(r, t, b, "lower", c) for t in V) + sum(min(0.0, _contrib(r, t, b, "lower", c)) for t in P)
            hi = sum(_contrib(r, t, b, "upper", c) for t in V) + sum(max(0.0, _contrib(r, t, b, "upper", c)) for t in P)
            signs.append(_sign(lo, hi))
        got["direction"][c] = signs[0] != 0 and signs[0] == signs[1]
        if not got["direction"][c]:
            got["fails"].add("direction")
    got.update(lower=lower, upper=upper,
               eligible=bool(r["outside_reach_closes_gap"] is True and not got["fails"]))
    return got


# ------------------------------------------------------------------------------------------------ helpers
def _close(x, want) -> bool:
    return x is not None and abs(float(x) - float(want)) < 1e-9


def _cell_state(r: dict, t: str = SMALL) -> tuple:
    c = r["cells"][t]
    return c["validated"], c["coverage_case"]


def _note_names(r: dict, checks, cells) -> list:
    """A9: "When plausibility is yes and an added check fails, name the check and the pilot coverage cells in the row's
    note." Returns what the note lacks."""
    note = (r["exposure"]["note"] or "").lower()
    return ([f"check {c!r}" for c in sorted(checks) if c not in note] +
            [f"cell {t!r}" for t in cells if t.lower() not in note])


def _assert_blocked(r: dict, ref: dict, checks: set, cells: list) -> None:
    """Fixture checks, then the A9 answer: not eligible, and the note names the failing checks and the cells."""
    assert r["outside_reach_closes_gap"] is True, f"fixture: plausibility {r['outside_reach_closes_gap']}"
    assert ref["P"] == cells, f"fixture: pilot coverage cells {ref['P']}, want {cells}"
    assert ref["fails"] == checks and not ref["eligible"], f"fixture: reference fails {ref['fails']}, want {checks}"
    lacks = _note_names(r, checks, cells)
    assert r["direct_pilot_eligible"] is False and not lacks, (
        f"A9: direct_pilot_eligible {r['direct_pilot_eligible']} (want False; A9 {', '.join(sorted(checks))} check "
        f"fails: lower {ref['lower']:.4f}, upper {ref['upper']:.4f}, direction {ref['direction']}); the note "
        f"{r['exposure']['note']!r} lacks {lacks}")


# ------------------------------------------------------------------------------------------------ item 1: refusal routes
ROUTES = {
    # world, mode after: (deciding checks, pilot coverage cells)
    ("sol_probe", "refused"): ({"lower"}, [SMALL]),
    ("opus_straddle", "refused"): ({"upper"}, [SMALL]),
    ("opus_direction", "refused"): ({"direction"}, [SMALL]),
    ("sol_direction", "refused"): ({"direction"}, [SMALL]),
    ("sol_straddle", "refused"): ({"upper"}, [SMALL]),
    ("sol_straddle_47_75", "refused"): ({"upper"}, [SMALL]),
    ("sol_fourth", "refused"): ({"lower"}, [SMALL]),
    ("sol_fourth", "unfinished"): ({"lower"}, [SMALL]),
}
BEFORE = sorted({w for w, _ in ROUTES})


@pytest.mark.parametrize("world", BEFORE)
def test_guard_route_worlds_are_not_eligible_before_the_refusal(world):
    """Guard. A9 item 1 is stated "before and after one refusal" (A9 status, round 3). With full coverage no route
    world is eligible: the probe and the fourth world by the lower endpoint (11/40 + 3/50 = 0.335), the straddles by
    E straddling the floor (A7 item 12's "unresolved"), the direction worlds by unusable E. The reference agrees, with
    an empty pilot coverage set ("With no pilot coverage cells, use the A7 item 12 test")."""
    r = _row(world, "none")
    ref = _reference(r)
    assert ref["P"] == [] and ref["eligible"] is False, f"fixture: reference {ref}"
    assert r["direct_pilot_eligible"] is False


@pytest.mark.parametrize("world, mode", list(ROUTES), ids=[f"{w}-{m}" for w, m in ROUTES])
def test_refusal_route_is_blocked(world, mode):
    """A9 item 1: "Test the validated cells and every set formed by adding any subset of the pilot coverage cells ...
    The three checks below are required." "This makes eligibility harder and never easier." A8 item 3: "A refusal that
    removes a harmful cell then cannot make a pilot eligible."

    Each world is not eligible before the refusal (previous test). One Small clear is refused (or left unfinished in a
    capped run): Small leaves the validated cells and enters the pilot coverage cells, and the A8 item 3 code makes the
    rule eligible. A9 keeps it ineligible through one check (A9 round 3 tables):
    - sol_probe: lower 7/20 - 3/40 + (4/25 - 1/10) = 0.335 < floor.
    - opus_straddle: upper 7/20 + 1/40 = 0.375 >= floor (lower 0.450 passes).
    - opus_direction: bank B range [7/120 - 1/10, 7/120] = [-0.042, 0.058], not fixed (lower 0.683 passes).
    - sol_direction: bank B range [1/10 - 1/5, 1/10] = [-0.100, 0.100], not fixed (lower 0.380 passes).
    - sol_straddle (0.6433 and 47/75): upper 7/20 + 1/40 = 0.375 (lower 0.385 and 0.368 pass).
    - sol_fourth, refused or unfinished: Small is neither validated nor an A7 coverage case; it is a pilot coverage cell
      by the additional case. Lower 0.335, as the probe.
    The note names the failing check and A8-Small."""
    checks, cells = ROUTES[(world, mode)]
    r = _row(world, mode)
    assert not r["cells"][SMALL]["validated"], "fixture: Small still validated"
    _assert_blocked(r, _reference(r), checks, cells)


# ------------------------------------------------------------------------------------------------ item 2: positive controls
@pytest.mark.parametrize("world, mode", [("positive_control", "none"), ("positive_control", "refused"),
                                         ("fourth_positive_control", "none"), ("fourth_positive_control", "refused"),
                                         ("fourth_positive_control", "unfinished")])
def test_guard_positive_controls_stay_eligible(world, mode):
    """Guard. A9 status: "the positive controls stay eligible (0.608)". The probe and the fourth world with all-later
    E_max 9/10: lower 11/40 + 1/3 = 7/20 - 3/40 + (13/30 - 1/10) = 73/120 = 0.608 >= floor, upper 0.35 and 0.275 below
    it, both banks positive. A fix that refuses everything fails here."""
    r = _row(world, mode)
    ref = _reference(r)
    assert ref["eligible"] is True and _close(ref["lower"], Fraction(73, 120)), f"fixture: reference {ref}"
    assert ref["P"] == ([] if mode == "none" else [SMALL]), f"fixture: pilot coverage cells {ref['P']}"
    assert r["direct_pilot_eligible"] is True


# ------------------------------------------------------------------------------------------------ item 3: pilot coverage cells
def test_fourth_world_small_enters_by_allocated_support():
    """A9 item 1: the additional case applies "the own-rule AUC activation test to the frozen allocation under A7 item
    7". Freeze clarification 2: "For the additional pilot coverage cells, the own-rule AUC activation test uses
    allocated support at the frozen allocation ..., not possible support."

    Sol's fourth world after one K2 Small clear is refused. K1's Small: 2 allocated clears, 10 possible; pooled observed
    clears 9 (< 10, so not validated), pooled possible 18; pooled AUC upper 0.887; own AUC upper 8/26 = 0.308. A7 item
    2's counterfactual turns the own check on (10 possible clears) and 0.308 < 0.70, so Small is no coverage case. At
    the frozen allocation the own check is off (2 allocated clears), so Small is a pilot coverage cell. Its -3/40 and
    its E_max 1/10 return: lower 0.335 < floor, not eligible. With activation by possible support it would be left out
    and the lower endpoint would be 7/20 + 4/25 = 0.510 (Sol r3)."""
    r = _row("sol_fourth", "refused")
    c = r["cells"][SMALL]
    s = c["support"]
    assert _cell_state(r) == (False, False), f"fixture: Small (validated, coverage case) {_cell_state(r)}"
    assert (s["rule_allocated"]["clear"], s["rule_possible"]["clear"], s["pooled_observed"]["clear"]) == (2, 10, 9)
    assert _close(c["auc_rule"]["upper"], Fraction(8, 26)) and c["auc_pooled"]["upper"] >= AUC_MIN
    assert min(s["rule_possible"].values()) >= SUPPORT_MIN > min(s["rule_allocated"].values()), \
        "fixture: the own check is on by possible support and off by allocated support"
    ref = _reference(r)
    assert _close(ref["lower"], Fraction(67, 200)), f"fixture: reference lower {ref['lower']}"
    _assert_blocked(r, ref, {"lower"}, [SMALL])


@pytest.mark.parametrize("world", ["no_own_clear", "own_auc_active"])
def test_guard_cells_outside_the_additional_case_stay_out(world):
    """Guard. A9's additional case needs an "allocated own frame [that] contains both labels" and, when the own-rule
    AUC check is active at the frozen allocation, "the own-rule AUC upper bound to reach its gate".

    - no_own_clear: K1's Small frame has no clear, so it lacks a label. Pooled possible support (12 clears) and pooled
      AUC (1) meet the gates.
    - own_auc_active: 10 allocated clears turn the own check on; own AUC upper 0 < 0.70. Pooled support 22 clears,
      pooled AUC 0.95.
    In both, Small is neither validated nor a coverage case and stays out of the pilot coverage cells. Its E_max stays in
    the outside credit (4/25) and the rule stays eligible: lower 7/20 + 4/25 = 0.510. Forcing Small in would give
    7/20 - 3/40 + (4/25 - 1/10) = 0.335, not eligible, so a fix that admits it fails here."""
    r = _row(world, "none")
    s = r["cells"][SMALL]["support"]
    assert _cell_state(r) == (False, False), f"fixture: Small (validated, coverage case) {_cell_state(r)}"
    assert min(s["pooled_possible"].values()) >= SUPPORT_MIN and r["cells"][SMALL]["auc_pooled"]["upper"] >= AUC_MIN
    if world == "no_own_clear":
        assert s["rule_allocated"]["clear"] == 0 == s["rule_possible"]["clear"]
    else:
        assert min(s["rule_allocated"].values()) >= SUPPORT_MIN and _close(r["cells"][SMALL]["auc_rule"]["upper"], 0)
    ref = _reference(r)
    assert ref["P"] == [] and ref["eligible"] is True and _close(ref["lower"], Fraction(51, 100)), f"fixture: {ref}"
    forced = _reference(r, force=(SMALL,))
    assert forced["eligible"] is False and _close(forced["lower"], Fraction(67, 200)), f"fixture: forced {forced}"
    assert r["direct_pilot_eligible"] is True


# ------------------------------------------------------------------------------------------------ item 4: outside credit
@pytest.mark.parametrize("world, credit, eligible", [
    ("helpful_cell_0.52", Fraction(2, 100), False),
    ("helpful_cell_0.47", Fraction(-3, 100), False),
    ("helpful_cell_0.60_W", Fraction(1, 10), False),
    ("helpful_cell_0.60", Fraction(1, 10), True),
], ids=["red-short-credit", "red-negative-credit", "red-credit-minus-W", "guard-enough-credit"])
def test_outside_credit_subtracts_every_pilot_cells_emax(world, credit, eligible):
    """A9 item 1: "The outside credit is the published A7 outside ceiling less the sum of E_max over all pilot coverage
    cells. Subtract after the published ceiling's zero clamp. Keep a negative result."

    One Small clear refused; Small (contribution +1/40, E_max 1/10) is a pilot coverage cell. Its lower contribution is
    positive, so min(0, .) adds nothing, but its E_max still leaves the credit. Published ceiling x - 2/5; plausibility
    yes (3/10 + x - 2/5 >= floor); upper 13/40 below the floor; both banks positive.
    - x = 0.52: credit 0.02, lower 0.320 < floor. A8 item 3 code: 3/10 + 0.12 = 0.42, eligible. Red.
    - x = 0.47: credit -0.03 (kept negative), lower 0.270. Code: 0.37, eligible. Red.
    - x = 0.60 with two Boss winners harmed in every treatment draw (W = 1/15): lower 0.400 reaches the floor, but
      0.400 - 1/15 = 0.333 does not ("Require this endpoint to reach the floor both before and after subtracting the
      frozen W bound"). Code: 3/10 + 0.2 - 1/15 = 0.433, eligible. Red.
    - x = 0.60: credit 0.10, lower 0.400: eligible under both. Guard.
    The clamp order and "keep a negative result" cannot change eligibility (see the report), so only the subtraction
    over all pilot coverage cells is tested."""
    r = _row(world, "refused")
    ref = _reference(r)
    assert _cell_state(r) == (False, True), f"fixture: Small (validated, coverage case) {_cell_state(r)}"
    assert _close(ref["credit"], credit) and ref["fails"] == (set() if eligible else {"lower"}), f"fixture: {ref}"
    assert _close(ref["upper"], Fraction(13, 40)) and r["outside_reach_closes_gap"] is True
    W = Fraction(1, 15) if world.endswith("_W") else 0
    assert _close(r["W"]["bound"], W) and (W == 0 or ref["lower"] >= FLOOR > ref["lower"] - float(W)), \
        f"fixture: W {r['W']['bound']}, lower {ref['lower']}"
    if eligible:
        assert r["direct_pilot_eligible"] is True
    else:
        _assert_blocked(r, ref, {"lower"}, [SMALL])


# ------------------------------------------------------------------------------------------------ item 5: direction at every E level
@pytest.mark.parametrize("world", ["conv_bank_A", "conv_bank_B"])
def test_direction_runs_at_every_conversion(world):
    """A9 item 1, Direction: "Apply this check at every E level." Freeze clarification 1: "the direction check applies
    whatever E's value (whether or not the rule clears the floor), and at every conversion at which E is reported."

    The first half is observable only below the floor (a yes plausibility answer needs E's upper bound below it); the
    direction routes of item 1 (E 0.35 and 0.10) cover it. These worlds test the second half. One Small clear refused;
    Boss (conversion 1 everywhere) is the only validated cell; Small's conversion doubles at undiscounted.
    - conv_bank_A: bank A and B range [3/10 - 1/5, 3/10] = [0.10, 0.30] at main, fixed; at undiscounted [3/10 - 2/5,
      3/10] = [-0.10, 0.30], not fixed. Lower 3/10 - 1/5 + (3/5 - 4/15) = 0.433, upper 0.30: both pass.
    - conv_bank_B: bank B [7/60 - 1/10, 7/60] = [0.017, 0.117] at main, fixed; at undiscounted [7/60 - 1/5, 7/60] =
      [-0.083, 0.117], not fixed. Bank A 7/20 at every conversion. Lower 0.683, upper 0.35. This member takes the
      reading that bank B is recomputed at each conversion; with bank B at main only it would be eligible.
    Main conversion alone: eligible (the A8 item 3 code says eligible). Every conversion: not eligible."""
    r = _row(world, "refused")
    ref = _reference(r)
    assert _cell_state(r) == (False, True), f"fixture: Small (validated, coverage case) {_cell_state(r)}"
    assert ref["direction"] == {"main": True, "undiscounted": False, "heavier": True}, f"fixture: {ref['direction']}"
    _assert_blocked(r, ref, {"direction"}, [SMALL])


# ------------------------------------------------------------------------------------------------ item 6: nothing else moves
F = Fraction
_SOL_BEFORE = {"E": {"main": (F(11, 40),) * 2, "undiscounted": (F(1, 5),) * 2, "heavier": (F(5, 16),) * 2},
               "E_B": (F(11, 40),) * 2}


def _flat(lo, hi=None, eb=None) -> dict:
    """E the same at every conversion (only the Boss, conversion 1, is validated); E_B defaults to E."""
    hi = lo if hi is None else hi
    return {"E": {c: (lo, hi) for c in CONVERSIONS}, "E_B": (lo, hi) if eb is None else eb}


EXPECTED = {
    # (world, mode): E per conversion, E_B main, outside ceiling, plausibility, W (0 unless given). Status unresolved
    # everywhere.
    ("sol_probe", "none"): {**_SOL_BEFORE, "out": F(47, 75) - F(17, 30), "plaus": False},
    ("sol_probe", "refused"): {**_flat(F(7, 20)), "out": F(47, 75) - F(7, 15), "plaus": True},
    ("positive_control", "none"): {**_SOL_BEFORE, "out": F(9, 10) - F(17, 30), "plaus": True},
    ("positive_control", "refused"): {**_flat(F(7, 20)), "out": F(9, 10) - F(7, 15), "plaus": True},
    ("sol_fourth", "none"): {**_SOL_BEFORE, "out": F(47, 75) - F(17, 30), "plaus": False},
    ("sol_fourth", "refused"): {**_flat(F(7, 20)), "out": F(47, 75) - F(7, 15), "plaus": True},
    ("sol_fourth", "unfinished"): {**_flat(F(7, 20)), "out": F(47, 75) - F(7, 15), "plaus": True},
    ("fourth_positive_control", "none"): {**_SOL_BEFORE, "out": F(9, 10) - F(17, 30), "plaus": True},
    ("fourth_positive_control", "refused"): {**_flat(F(7, 20)), "out": F(9, 10) - F(7, 15), "plaus": True},
    ("fourth_positive_control", "unfinished"): {**_flat(F(7, 20)), "out": F(9, 10) - F(7, 15), "plaus": True},
    ("opus_straddle", "none"): {"E": {"main": (F(17, 120), F(3, 8)), "undiscounted": (F(1, 6), F(2, 5)),
                                      "heavier": (F(31, 240), F(29, 80))}, "E_B": (F(17, 120), F(3, 8)),
                                "out": F(1, 3), "plaus": None},
    ("opus_straddle", "refused"): {**_flat(F(7, 60), F(7, 20)), "out": F(13, 30), "plaus": True},
    ("opus_direction", "none"): {**_flat(F(7, 20), eb=(F(-1, 24),) * 2), "out": F(1, 3), "plaus": False},
    ("opus_direction", "refused"): {**_flat(F(7, 20), eb=(F(7, 120),) * 2), "out": F(13, 30), "plaus": True},
    ("sol_direction", "none"): {"E": {"main": (F(1, 20),) * 2, "undiscounted": (F(0),) * 2,
                                      "heavier": (F(3, 40),) * 2}, "E_B": (F(-1, 10),) * 2,
                                "out": F(93, 100) - F(3, 5), "plaus": False},
    ("sol_direction", "refused"): {**_flat(F(1, 10)), "out": F(93, 100) - F(2, 5), "plaus": True},
    ("sol_straddle", "none"): {"E": {"main": (F(13, 40), F(15, 40)), "undiscounted": (F(3, 10), F(2, 5)),
                                     "heavier": (F(27, 80), F(29, 80))}, "E_B": (F(13, 40), F(15, 40)),
                               "out": F("0.6433") - F(7, 12), "plaus": None},
    ("sol_straddle", "refused"): {**_flat(F(7, 20)), "out": F("0.6433") - F(7, 15), "plaus": True},
    ("sol_straddle_47_75", "none"): {"E": {"main": (F(13, 40), F(15, 40)), "undiscounted": (F(3, 10), F(2, 5)),
                                           "heavier": (F(27, 80), F(29, 80))}, "E_B": (F(13, 40), F(15, 40)),
                                     "out": F(47, 75) - F(7, 12), "plaus": None},
    ("sol_straddle_47_75", "refused"): {**_flat(F(7, 20)), "out": F(47, 75) - F(7, 15), "plaus": True},
    ("no_own_clear", "none"): {**_flat(F(7, 20)), "out": F(47, 75) - F(7, 15), "plaus": True},
    ("own_auc_active", "none"): {**_flat(F(7, 20)), "out": F(47, 75) - F(7, 15), "plaus": True},
    ("helpful_cell_0.52", "refused"): {**_flat(F(3, 10)), "out": F("0.52") - F(2, 5), "plaus": True},
    ("helpful_cell_0.47", "refused"): {**_flat(F(3, 10)), "out": F("0.47") - F(2, 5), "plaus": True},
    ("helpful_cell_0.60", "refused"): {**_flat(F(3, 10)), "out": F("0.6") - F(2, 5), "plaus": True},
    ("helpful_cell_0.60_W", "refused"): {**_flat(F(3, 10)), "out": F("0.6") - F(2, 5), "plaus": True, "W": F(1, 15)},
    ("conv_bank_A", "refused"): {**_flat(F(3, 10)), "out": F(1) - F(2, 5), "plaus": True},
    ("conv_bank_B", "refused"): {**_flat(F(7, 20), eb=(F(7, 60),) * 2), "out": F(9, 10) - F(7, 15), "plaus": True},
}


@pytest.mark.parametrize("world, mode", list(EXPECTED), ids=[f"{w}-{m}" for w, m in EXPECTED])
def test_guard_published_values_do_not_move(world, mode):
    """Guard. A9 item 1: "Keep reported E, W, the published outside-reach ceiling, the published plausibility answer,
    and status as frozen." "It changes no status."

    Every world and mode used above, with hand-derived values (Boss at conversion 1; Small at 1/4, 1/2 and 1/8; S =
    1/30 per census weight). E at all three conversions, E_B at main, W, the outside ceiling (all-later E_max less
    E_max on validated cells), the plausibility answer, and status "unresolved". Every row here is unresolved, so this
    guard cannot see a pass or fail flip; the stage 2b suites cover those statuses. The reason is not pinned: the
    concurrent r2 fix may change its wording, and A9 writes its note to `exposure["note"]`. Only the K1 row is read;
    the K2 rows of the fourth world and of the item 3 worlds are not pinned."""
    want = EXPECTED[(world, mode)]
    r = _row(world, mode)
    bad = []
    for c in CONVERSIONS:
        got = (r["E"][c]["lower"], r["E"][c]["upper"])
        if not all(_close(g, x) for g, x in zip(got, want["E"][c])):
            bad.append(f"E {c} {got}, want {tuple(float(x) for x in want['E'][c])}")
    got = (r["E_B"]["main"]["lower"], r["E_B"]["main"]["upper"])
    if not all(_close(g, x) for g, x in zip(got, want["E_B"])):
        bad.append(f"E_B {got}, want {tuple(float(x) for x in want['E_B'])}")
    if not _close(r["W"]["bound"], want.get("W", 0)):
        bad.append(f"W {r['W']['bound']}, want {float(want.get('W', 0))}")
    if not _close(r["exposure"]["outside_ceiling"], want["out"]):
        bad.append(f"outside ceiling {r['exposure']['outside_ceiling']}, want {float(want['out'])}")
    if r["outside_reach_closes_gap"] is not want["plaus"]:
        bad.append(f"plausibility {r['outside_reach_closes_gap']}, want {want['plaus']}")
    if r["status"] != "unresolved":
        bad.append(f"status {r['status']!r}, want 'unresolved'")
    assert not bad, f"{world} {mode}: " + "; ".join(bad)
