"""Round 34 driver (scripts/round34_run.py; round34/prereg.md v4 sections 10 and 13 item 3): the prereg 10 arithmetic on
the prereg's own worked examples, admission, resume refusals, certification and receipt bindings. No game is played."""
from __future__ import annotations

import sys
from fractions import Fraction as F
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round34_run as D  # noqa: E402

REF = D.REF_WORKER_S


# ------------------------------------------------------------------------------------------------ prereg 10
@pytest.mark.parametrize("w,hours", [(12, "23.71"), (11, "25.86"), (10, "28.45")])
def test_price_at_the_archive_rate_is_the_prereg_table(w, hours):
    assert f"{float(D.fresh_price_h(REF, REF, w)):.2f}" == hours


@pytest.mark.parametrize("w,status,fit", [(12, "launch", 11), (11, "launch", 11), (10, "wait", 11)])
def test_price_route_launches_within_27_hours_and_waits_otherwise(w, status, fit):
    got = D.price_route(REF, REF, w)
    assert (got["status"], got["fit_workers"]) == (status, fit)


def test_price_route_closes_when_even_15_workers_miss_the_margin():
    c = F(27 * 3600 * 15) / (F("1.10") * 4500) - REF + 1      # just over 27 h at W=15
    assert D.price_route(c, REF, 15)["status"] == "close"
    assert D.price_route(c - 2, REF, 15)["status"] == "launch"


@pytest.mark.parametrize("w,pct", [(12, "27.8"), (11, "8.8"), (15, "84.7")])
def test_candidate_cost_limits_are_the_prereg_figures(w, pct):
    assert f"{100 * float(D.candidate_limit(REF, w)):.1f}" == pct


@pytest.mark.parametrize("w,available,limit", [(12, "8.5", "0.47"), (11, "8.5", "0.51"), (12, "9.6", "0.54")])
def test_per_worker_limits_are_the_prereg_figures(w, available, limit):
    assert f"{float(D.worker_limit_gb(w, F(available))):.2f}" == limit


@pytest.mark.parametrize("machine,available,m,covered,want", [
    (9, "8.5", "0.46", True, 12), (9, "8.5", "0.47", True, 11),     # 0.47 > 7/15: W=12 no longer fits
    (9, "8.5", "0.50", True, 11), (9, "8.5", "0.51", True, 10),
    (9, "8.5", "0.46", False, 9),                                     # incomplete RSS coverage: machine.py's count
    (15, "8.5", "0.46", True, 15),                                    # machine.py already beats 12
    (11, "4.0", "0.46", True, 11)])                                   # the rule never lowers machine.py's count
def test_mac_worker_rule(machine, available, m, covered, want):
    assert D.mac_workers(machine, F(available), F(m), covered) == want


def test_mac_worker_rule_uses_the_unrounded_m():
    assert D.mac_workers(9, F("8.5"), F(7, 15), True) == 12
    assert D.mac_workers(9, F("8.5"), F(7, 15) + F(1, 10**9), True) == 11


def test_linux_smoke_factor():
    assert D.linux_smoke_factor(8) == (F(12) / F("103.449")) / (F(8) / F("258.6"))
    assert f"{float(D.linux_smoke_factor(8)):.4f}" == "3.7497"


def test_linux_pilot_factor_uses_the_mac_smoke_rate_once_it_passed():
    assert D.linux_pilot_factor(8, F(250), None) == (F(12) / F("103.449")) / (F(8) / 250)
    assert D.linux_pilot_factor(8, F(250), (10, F(100))) == F(10, 100) / F(8, 250)


def test_shared_balance_charges_mac_at_face_value_and_linux_by_its_launch_factor():
    charges = [D.Charge("linux", F(1500), F(3)), D.Charge("mac", F("600.5"), None)]
    assert D.time_balance(charges) == 14400 - 500 - F("600.5")


def test_shared_caps_reserve_900_mac_seconds_until_a_mac_smoke_passes():
    assert D.shared_time_cap("linux", F(14400), F(3), False, False) == (14400 - 900) * 3
    assert D.shared_time_cap("linux", F(13000), F("2.5"), True, False) == 32500
    assert D.shared_time_cap("linux", F("100.9"), F(1), True, False) == 100            # floored
    assert D.shared_time_cap("mac", F("14000.7"), None, False, False) == 14000
    assert D.shared_time_cap("mac", F(5000), None, False, True) == 900                 # the later Mac smoke
    assert D.shared_time_cap("mac", F("640.2"), None, False, True) == 640


def test_shared_disk_balance():
    assert D.disk_available([8_000_000, 290_000_000]) == 202_000_000


def test_price_inputs():
    assert D.parent_rate(F(1200), F(1100)) == F("103.449") * 1200 / 1100
    assert D.transferred_c(F(250), F(1300), F(3100)) == F(250) * 1300 / 3100


def test_dec_is_exact_and_json_stable():
    assert [D.dec(F(x)) for x in ("14400", "1234.5", "-0.125")] == ["14400", "1234.5", "-0.125"]
    assert F(D.dec(F("23.7070625"))) == F("23.7070625")
