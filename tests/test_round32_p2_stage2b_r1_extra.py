"""Round 32 Phase 2 stage 2b r1 fix: tests the fix child adds beside the r1 and A8 test files
(`notes/decisions/rust_port/round32/p2_stage2b_r1_fix_brief.md`).

1. Coordinator ruling on A8 reading 6: item 3's correction also applies to the winner-risk condition for direct-pilot
   eligibility. A7 item 12 applies W to "that same augmented lower endpoint", so the endpoint is E's lower bound plus
   the coverage-case correction plus the outside ceiling.
2. Ruling 2, the "no prepared unit" disposition: a shortfall D log with no receipt loads only when the bound prepared
   manifest has no `ok` row.

Synthetic data only: the `World` of `tests/test_round32_p2_stage2b.py` and the `Case` of `tests/test_round32_p2_load.py`.

Run: `~/.cache/jdvenvs/py-rust023/bin/python -m pytest tests/test_round32_p2_stage2b_r1_extra.py --basetemp
jobs/round32_p2_stage2b_r1_fix/tmp` (Linux, at most 4 cores).
"""
from __future__ import annotations

import copy
import sys
from fractions import Fraction
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tests", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import round32_capture as rc  # noqa: E402
import round32_p2_dispatch as dispatch  # noqa: E402
import round32_p2_estimate as estimator  # noqa: E402
import round32_p2_load as L  # noqa: E402
import test_round32_p2_load as lf  # noqa: E402
import test_round32_p2_stage2b as sf  # noqa: E402

BOSS, SMALL = "A8-Boss", "A8-Small"
GAP = "reconstruction gap"
FLOOR = Fraction("0.363029")
S = Fraction(1, 30)                      # 100/3000: win-rate points per Phase 1 census weight
CONV_SMALL = Fraction(1, 4)              # sf.CONV["A8_Small"]["conversion"]; A8_Boss is 1


def _run(world) -> dict:
    out, allocation, phase1 = world.build()
    return estimator.estimate(out, allocation, phase1)["rules"]["K1"]


def _winner_risk_world(losing_winners: int, emax_all: float):
    """A8-Boss: 12 losses at +3/4 (E 3/10) and 10 winners, `losing_winners` of which lose every treatment clear (W =
    that count / 30). A8-Small: 12 losses at -3/4 (contribution -3/40) and 10 clears, one refused, so Small is a
    coverage case. Phase 1's all-later E_max is `emax_all` at both bounds."""
    w = sf.World()
    w.add("K1", "loss", 1, range(100, 112), BOSS, 1, sf.draws(0, 3))
    for i, u in enumerate(w.add("K1", "clear", 1, range(200, 210), BOSS, 1, winner=True)):
        w.set(u, sf.draws(4, 0) if i < losing_winners else sf.draws(4, 4))
    w.add("K1", "loss", 1, range(300, 312), SMALL, 1, sf.draws(3, 0))
    clears = w.add("K1", "clear", 1, range(400, 410), SMALL, 1, sf.draws(4, 4))
    w.refused[clears[0].key] = GAP
    w.emax_all["K1"] = {"lower": emax_all, "upper": emax_all}
    return w


def test_direct_pilot_winner_risk_uses_the_coverage_case_endpoint():
    """A8 reading 6 (r1 fix brief, A8 rulings): "item 3's correction also applies to the winner-risk condition for
    eligibility. ... the endpoint is E's lower bound plus the coverage-case correction plus the outside ceiling."

    E = 3/10 on the validated Boss, worst case 3/10 - 3/40 = 9/40; E_max on validated cells 12/30; all-later E_max
    0.55, so the outside ceiling is 0.15 and the plausibility answer is yes (3/10 + 0.15 >= floor).
    - One losing winner (W = 1/30): the E floor part holds (9/40 + 0.15 = 0.375), but the winner-risk part fails
      (0.375 - 1/30 < floor): not eligible. The old endpoint (3/10 + 0.15 - 1/30 = 0.4167) would say eligible.
    - Guard, no losing winner (W = 0): 0.375 >= floor, eligible."""
    e, worst, outside, W = S * 9, S * 9 + S * 12 * Fraction(-3, 4) * CONV_SMALL, Fraction("0.55") - S * 12, S
    assert (e, worst) == (Fraction(3, 10), Fraction(9, 40))
    assert e < FLOOR <= e + outside
    assert worst + outside >= FLOOR > worst + outside - W
    assert e + outside - W >= FLOOR                       # the endpoint without item 3 would make the pilot eligible
    r = _run(_winner_risk_world(1, 0.55))
    c = r["cells"][SMALL]
    assert not c["validated"] and c["coverage_case"], c
    assert abs(r["W"]["bound"] - float(W)) < 1e-9 and abs(r["E"]["main"]["lower"] - float(e)) < 1e-9, (r["W"], r["E"])
    assert abs(r["exposure"]["outside_ceiling"] - float(outside)) < 1e-9
    assert r["outside_reach_closes_gap"] is True
    assert r["direct_pilot_eligible"] is False
    r = _run(_winner_risk_world(0, 0.55))
    assert r["W"]["bound"] == 0 and r["direct_pilot_eligible"] is True


def _no_receipt_shortfall(c: lf.Case, *, refuse_all: bool) -> None:
    """The `write_dlog` form for a manifest with no passing row: no receipt, every full-cap work unit counted, no D,
    caps, forecast or scoring units. `refuse_all` makes every row refused first."""
    if refuse_all:
        for row in c.rows:
            row.update(ok=False, reason="reconstruction gap", detail="join", public=None, descriptor=None)
    ordered = dispatch._ordered(copy.deepcopy(c.rows))                    # noqa: SLF001
    c.dlog.update(D=None, loss_cap=None, clear_cap=None, work_units=len(ordered), forecast_seconds=None,
                  shortfall=True, receipt=None, receipt_sha256=rc.sha(None), units_sha256=None, order=[],
                  timing_units_sha256=rc.sha(ordered))
    c.write()


def test_no_prepared_unit_shortfall_needs_a_manifest_with_no_passing_row(tmp_path):
    """Ruling 2: ""no prepared unit": the bound prepared manifest has no `ok` row. ... The loader takes the manifest,
    and refuses a shortfall that its evidence does not establish." A no-receipt shortfall over a manifest whose rows
    are all refused gives every roster rule the shortfall reason; the same D log over a manifest with passing rows is
    refused."""
    a, b = tmp_path / "all-refused", tmp_path / "some-pass"
    a.mkdir()
    b.mkdir()
    c = lf.Case(a)
    _no_receipt_shortfall(c, refuse_all=True)
    got = c.load()
    assert got == {"shortfall": True, "rules": {r: {"status": "unresolved", "reason": L.SHORTFALL}
                                                for r in ("K1", "K11")}}
    c = lf.Case(b)
    _no_receipt_shortfall(c, refuse_all=False)
    with pytest.raises(ValueError, match="without a timing receipt while prepared units pass"):
        c.load()
