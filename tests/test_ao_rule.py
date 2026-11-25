"""The joker reorder never-drop rule (owner, 22 Nov 2026; AGENTS.md "Joker reorder: never drop it"): every arm outside
the pinned legacy set reorders jokers (AO or AO2), every current route names only such arms, and a finished panel
output with a no-reorder arm is refused (scripts/ao_check.py, wired into finalize_panel.py). No games."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import ao_check  # noqa: E402
import finalize_panel as fp  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402

# The pinned legacy no-reorder arms: arms from before AO (shop07), plus LH, LH2 and OH, which tested a rule without AO.
# They exist only to re-check old results. Changing this set needs the owner's explicit sign-off (owner, 22 Nov 2026).
# Do not edit it to make a new arm pass.
LEGACY = {"A", "B", "C", "D", "C2", "D2", "E2", "C2s", "C3", "AS", "AM", "AR", "AF", "LH", "LH2", "OH"}

# Route constants that must keep existing (a rename must not drop them from the scan below).
PINNED_ROUTES = ("SHOP20_ARMS", "SHOP21_ARMS", "SHOP22_ARMS", "SHOP25_ARMS", "ROUND27_ARMS", "ROUND28_ARMS",
                 "ROUND29_ARMS", "ROUND29_ROUTE_ARMS", "ROUND30_ARMS", "ROUND30_ROUTE_ARMS", "ROUND31_ARMS",
                 "ROUND31_ROUTE_ARMS", "ROUND32_ARMS", "ROUND32_ROUTE_ARMS", "ROUND33_ARMS")


def _flatten(v) -> list[str]:
    if isinstance(v, str):
        return [v]
    if isinstance(v, dict):
        return [a for x in v.values() for a in _flatten(x)]
    return [a for x in v for a in _flatten(x)]


def route_arms() -> dict[str, list[str]]:
    """Every arm a current route names: each `*_ARMS` constant of rust_scripted_shop (shop20 onward, the Rust-engine
    reorder era) and the control / treatment names of the round and shop checks and records from shop20 on. The older
    shop10-shop16 check tuples name A and OH; they only re-check old results and are not routes under the rule."""
    import round24_replay
    import round27_check
    import round27_record
    import round28_check
    import round29_check
    import round30_check
    import rust_shop_panel
    import shop20_check
    import shop21_record
    import shop25_check
    import shop25_record
    import shop26_check
    import shop26_expected_identity
    got = {f"rust_scripted_shop.{k}": _flatten(v) for k, v in vars(rss).items() if k.endswith("_ARMS")}
    got.update({
        "round24_replay.ARM": [round24_replay.ARM],
        "round27_check.CTRL/TREAT": [round27_check.CTRL, round27_check.TREAT],
        "round27_record.ARMS": list(round27_record.ARMS),
        "round28_check.CTRL/TREAT": [round28_check.CTRL, round28_check.TREAT],
        "round29_check.CTRL/TREAT/R27_CTRL": [round29_check.CTRL, round29_check.TREAT, round29_check.R27_CTRL],
        "rust_shop_panel.ROUND29_A_LIST": list(rust_shop_panel.ROUND29_A_LIST),
        "round30_check.CTRL/TREAT/R29_CTRL": [round30_check.CTRL, round30_check.TREAT, round30_check.R29_CTRL],
        "rust_shop_panel.ROUND30_A_LIST": list(rust_shop_panel.ROUND30_A_LIST),
        "shop20_check.ARMS": list(shop20_check.ARMS),
        "shop21_record.ARMS": list(shop21_record.ARMS),
        "shop25_check.RR_ARMS": list(shop25_check.RR_ARMS),
        "shop25_record.ARMS": list(shop25_record.ARMS),
        "shop26_check.FAMILY": _flatten(shop26_check.FAMILY),
        "shop26_expected_identity.ARMS": list(shop26_expected_identity.ARMS)})
    return got


def test_legacy_set_is_pinned_and_owner_signed():
    assert ao_check.LEGACY_NO_REORDER_ARMS == LEGACY and len(LEGACY) == 16


def test_every_arm_outside_the_legacy_set_reorders_jokers():
    no_reorder = {a for a, f in rss.ARMS.items() if not ao_check.reorder_flags(f)}
    assert no_reorder == LEGACY, f"arms without ao/ao2 outside the legacy set: {sorted(no_reorder - LEGACY)}"


def test_every_current_route_names_only_reorder_arms():
    routes = route_arms()
    assert set(PINNED_ROUTES) <= {k.split(".", 1)[1] for k in routes}
    for name, arms in routes.items():
        assert arms, name
        for arm in arms:
            assert arm in rss.ARMS, f"{name}: {arm} is not an arm"
            assert ao_check.reorder_flags(rss.ARMS[arm]), f"{name}: {arm} has neither ao nor ao2"


# ------------------------------------------------------------------------------------------------ the output check
def _job(arm, agent="s1", games=2, ao=None, ao2=None):
    r = {"agent": agent, "arm": arm, "rows": [{"seed": 100 + i} for i in range(games)]}
    if ao is not None:
        r["ao_log"] = [{"changed": c} for c in ao]
    if ao2 is not None:
        r["ao2_log"] = [{"changed": c} for c in ao2]
    return r


def test_reorder_events_are_changed_rows_of_both_logs():
    data = {"results": [_job("AO2", ao=[0, 1], ao2=[1, 1, 0]), _job("AO2", agent="s2", ao=[0], ao2=[])]}
    c = ao_check.arm_counts(data)["AO2"]
    assert (c["jobs"], c["games"], c["firings"], c["events"], c["missing"]) == (2, 4, 6, 3, [])
    assert ao_check.failures(data) == []


@pytest.mark.parametrize("jobs, why", [
    ([_job("AO", ao=[1]), _job("AO", agent="s2")], "no ao_log stream in the jobs of s2"),
    ([_job("AO", ao=[])], "zero AO firing rows"),
    ([_job("LH2RR78AOa4", ao=[0, 0, "0"])], "none changed the joker order"),
    ([_job("A")], "no ao_log stream")])
def test_an_arm_without_reorder_events_fails(jobs, why):
    bad = ao_check.failures({"results": jobs})
    assert len(bad) == 1 and why in bad[0], bad


def test_only_the_exempt_set_skips_an_arm():
    data = {"results": [_job("A"), _job("LH2"), _job("AO", ao=[1])]}
    assert len(ao_check.failures(data)) == 2
    assert ao_check.failures(data, ao_check.LEGACY_NO_REORDER_ARMS) == []


def _panel(tmp_path, jobs):
    out = tmp_path / "panel"
    (out / "ckpt").mkdir(parents=True)
    (out / "results.json").write_text(json.dumps({"seed_offset": 100, "n": 2, "results": jobs}))
    for r in jobs:
        (out / "ckpt" / f"{r['agent']}_{r['arm']}.jsonl").write_text(
            "".join(json.dumps({"row": x}) + "\n" for x in r["rows"]))
    return out


def test_finalize_refuses_a_no_reorder_arm_before_writing_anything(tmp_path):
    out = _panel(tmp_path, [_job("LHF2RR78AOa4", ao=[0, 0])])
    before = sorted(p.name for p in out.rglob("*"))
    with pytest.raises(SystemExit, match="none changed the joker order"):
        fp.finalize(out)
    assert sorted(p.name for p in out.rglob("*")) == before and not (out / "finalized.json").exists()


def test_finalize_passes_a_reorder_arm_and_a_legacy_arm(tmp_path):
    out = _panel(tmp_path, [_job("LH2RR78AOa4", ao=[0, 1]), _job("C", agent="s2")])
    assert "results.json" in fp.finalize(out)
    assert ao_check.failures(ao_check.read_results(out), ao_check.LEGACY_NO_REORDER_ARMS) == []   # reads the .gz


# ------------------------------------------------------------------------------------------------ shop26 Stage C
def test_stage_c_arms_reorder_with_the_ao1_scope_and_are_scanned():
    """shop26 Stage C (stageC_prereg.md section 6): every Stage C arm sets `ao` with the AO1 scope (Antes 1-8), none
    joins the legacy set, and SHOP26C_ARMS is one of the route constants the scan above reads."""
    import joker_order_rule as jor
    assert "rust_scripted_shop.SHOP26C_ARMS" in route_arms()
    assert set(rss.SHOP26C_ARMS + rss.ROUND33_ARMS) == {a for a in rss.ARMS if rss.stage_c_arm(a)}   # Round 33 Step 1
    for arm in rss.SHOP26C_ARMS + rss.ROUND33_ARMS:
        assert rss.ARMS[arm].get("ao") and tuple(rss.ARMS[arm]["ao_antes"]) == jor.ANTES_AO1
        assert arm not in ao_check.LEGACY_NO_REORDER_ARMS


def test_ao_check_and_finalize_on_a_stage_c_output(tmp_path):
    good = {"results": [_job("AO1C", ao=[0, 1]), _job("AO1SC", agent="s2", ao=[1])]}
    assert ao_check.failures(good, ao_check.LEGACY_NO_REORDER_ARMS) == []
    bad = ao_check.failures({"results": [_job("AO1C", ao=[0, 0])]}, ao_check.LEGACY_NO_REORDER_ARMS)
    assert len(bad) == 1 and "none changed the joker order" in bad[0]
    with pytest.raises(SystemExit, match="none changed the joker order"):
        fp.finalize(_panel(tmp_path, [_job("AO1C", ao=[0])]))
