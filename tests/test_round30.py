"""Round 30 (round30_plan.md v4 section 11 as amended by A1): rule DC (scripts/dc_rule.py), arm LHF2RR78DCAOa4, its
play-loop hooks, the reroll route (D1-D7b), the Round 30 permission table and routes, and round30_check.

Fixtures (A1.10: every Round 30 test): only spent deals 980000-980999 and probe deal 988006; never 983000-985999 or
953000-955999. Engine fixtures win blinds with `debug_set("chips")` and set cash at round eval, as round30_f2_probe;
the whole games play the real frozen copies on spent deals with the Round 30 admission set in-process."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
pytest.importorskip("jackdaw._core")

import dc_rule as dcr  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
import rust_shop_panel as rsp  # noqa: E402

CTRL, TREAT = "LHF2RR78AOa4", "LHF2RR78DCAOa4"
FREEZE = "f6b0baa46"
#: The one allowed revision of the two recorders since the freeze (jackdaw 1.3.0 upgrade, units 3 and 6.2, reviewed at
#: checkpoints 1 and 2, notes/decisions/advisor/upgrade130_cp{1,2}_*.md): `_view` -> `view` and the native face's
#: `run_of` / `getattr(rw.env, "_inner", None)`. On the Python route `run_of` falls back to `run_wrapper_of`, so the
#: closed rounds' rows are unchanged. Kept apart from the freeze: each file equals the freeze or this commit exactly.
RECORDERS_130 = ("58a17386", ("scripts/blind_recorder.py", "scripts/crash_capture.py"))
V2 = "7d6e289596972040c4f5ca082a0321488bdee785b700c3f759ca685051e50357"
RR78 = "8c0bc92821719df69b17738d8aaf4d7aa9944d9427b3f1ab2ac4622df79e99ee"     # Round 29 archive identity (rr78 digest)
LHF = "36fd7ed3ad7c33bcd19d0e533bace586345e07b4b47cebe956b9d63b8d4560fe"      # Round 29 archive identity (lhf module)
PROBE, ACORN = 988006, 980066       # Ante 8 Boss: Bell (unlisted) on the probe deal; Amber Acorn on the spent deal
GOLDEN = ROOT / "notes/decisions/rust_port/round30/build/control_golden_ref.json"
MODELS = all((ROOT / rsp.agent_row(f"shop13c_s{k}+ov2")[0]).exists() for k in (1, 2, 3))
needs_models = pytest.mark.skipif(not MODELS, reason="the frozen shop13c finals are not in runs/ on this machine")

@pytest.fixture(autouse=True)
def _restore_environ():
    """Review r2 should-fix: rust_shop_panel.round30_precheck sets ROUND30_ADMISSION in os.environ for its workers (in
    the CLI it is the launch process's own environment); after an in-process call the whole environment is restored,
    a variable that started absent included, so no later test (Round 29's) inherits an admission."""
    saved = dict(os.environ)
    yield
    os.environ.clear()
    os.environ.update(saved)



def admit(monkeypatch, route: str, arm: str, pairs: dict, **extra) -> None:
    monkeypatch.setenv(rss.ROUND30_ADMISSION_ENV, json.dumps({"route": route, "pairs": {arm: pairs}, **extra}))


# ------------------------------------------------------------------------------------------- engine fixture
class Fix:
    """The panel's wrapper stack (run_job's) on one deal, driven to a point with debug wins; DC bought by the rule's
    own purchase code at its first qualifying visit entry (the play loop's cap exemption and scripted flag)."""

    def __init__(self, deal: int, crash_dir: Path, buy: bool = True, money: int = 60) -> None:
        os.environ["BALATRO_CRASH_DIR"] = str(crash_dir)
        from balatro_wrappers import run_wrapper_of
        from blind_recorder import BlindRecorder
        from crash_capture import CrashCaptureWrapper
        from evaluate import make_env
        from obs_exposure import ExposureWrapper
        import rust_shop_state as rs3
        self.rs3 = rs3
        _, flags = rsp.agent_row("shop13c_s1+ov2")
        self.rec = BlindRecorder(CrashCaptureWrapper(ExposureWrapper(make_env(**flags)), source="test_round30"))
        self.env = rsp.HandEventWrapper(self.rec)
        self.env.exec_log = []
        self.rw = run_wrapper_of(self.env)
        self.ce = self.rw.env
        self.inner = self.ce._inner
        self.obs, _ = self.env.reset(seed=deal)
        self.t = dcr.Tracker()
        self.t.start(deal)
        self.buy, self.money, self.deal = buy, money, deal
        self.last = None

    def d(self) -> dict:
        return self.rs3.snapshot_of(self.rw.cache).d

    def idx(self, t: int) -> int:
        return next(i for i, fa in enumerate(self.rw.action_table) if int(fa.action_type) == t)

    def step(self, i: int):
        self.obs, _, term, trunc, info = self.env.step(i)
        assert not (term or trunc), info
        return info

    def until(self, ante: int, slot: str):
        """Drive to blind select at (ante, slot) on deck."""
        for _ in range(500):
            ph = self.rw._phase()
            if ph == "blind_select":
                d = self.d()
                if (int(d["round_resets"]["ante"]), d["game"]["blind_on_deck"]) == (ante, slot):
                    self.last = ph
                    return self
                self.step(self.idx(2))
            elif ph == "selecting_hand":
                self.ce.live_game._g.debug_set("chips", 1e300)
                self.rw.cache.invalidate()
                self.step(self.idx(0))
            elif ph == "round_eval":
                self.ce.live_game._g.debug_set("money", self.money)
                self.rw.cache.invalidate()
                self.step(self.idx(4))
            elif ph == "shop":
                entry = self.last != "shop"
                self.last = ph
                s = self.rs3.snapshot_of(self.rw.cache)
                mask = self.env.action_masks()
                a = self.t.purchase(s.raw, s.d, mask, self.rw.action_table, 0) if (self.buy and entry) else None
                if a is not None:
                    self.inner._max_steps += 1
                    self.rw.scripted = True
                    try:
                        self.step(a)
                    finally:
                        self.rw.scripted = False
                    s2 = self.rs3.snapshot_of(self.rw.cache)
                    self.t.purchased(s2.raw, s2.d)
                    continue
                self.step(self.idx(6))
                continue
            else:
                raise AssertionError(ph)
            self.last = ph
        raise AssertionError("fixture did not reach the blind")

    def state(self) -> tuple:
        return (self.ce.live_game.state_hash(), dcr.table_tuples(self.rw.action_table),
                np.asarray(self.env.action_masks()).tobytes(), self.inner._step_count, self.inner._max_steps,
                self.rw._agent_steps, self.env.n_steps, repr(self.ce._np_rng.bit_generator.state))


@pytest.fixture
def crash(tmp_path):
    d = tmp_path / "crash"
    d.mkdir()
    yield d
    os.environ.pop("BALATRO_CRASH_DIR", None)


# ------------------------------------------------------------------------------------------- D1 integrity
def test_d1_no_diff_to_native_v2_or_baseline_files_since_the_freeze_and_digests_hold():
    """Round 30's integrity pins, with the one approved native change (tests/closed_round_digest.py): the v2 Python
    sources and the baseline files equal the freeze; native/ equals the freeze or, exactly, shop26 Stage C's native
    commit, and the v2 digest is the frozen one or Stage C's accordingly."""
    import closed_round_digest as crd
    import lhf_rule
    import public_view as pv
    import replacement_rule as rao
    v2_files = [f"scripts/{f}" for f in pv.V2_SOURCES]
    files = [f"scripts/{f}" for f in ("lookahead_hand_rule.py", "lhf_rule.py", "rust_baselines.py", "obs_compat.py")]
    out = subprocess.run(["git", "diff", "--stat", FREEZE, "--", *files], cwd=ROOT, capture_output=True, text=True)
    assert out.returncode == 0 and out.stdout.strip() == "", out.stdout + out.stderr
    rev, recorders = RECORDERS_130                  # the freeze, or exactly the reviewed 1.3.0 revision
    for f in recorders:
        same = [subprocess.run(["git", "diff", "--quiet", c, "--", f], cwd=ROOT).returncode == 0 for c in (FREEZE, rev)]
        assert any(same), f"{f} is neither the freeze {FREEZE} nor the 1.3.0 revision {rev}"
    v3s0 = crd.v3_transition()             # the v3 S0 or jackdaw 1.3.0 transition (tests/closed_round_digest.py), exact
    out = subprocess.run(["git", "diff", "--stat", FREEZE, "--", *v2_files], cwd=ROOT, capture_output=True, text=True)
    assert out.returncode == 0 and (out.stdout.strip() == "" or v3s0), out.stdout + out.stderr
    nat = subprocess.run(["git", "diff", "--stat", FREEZE, "--", "native/"], cwd=ROOT, capture_output=True, text=True)
    assert nat.returncode == 0 and (nat.stdout.strip() == "" or crd.native_is_stage_c() or v3s0), nat.stdout + nat.stderr
    assert pv.digest() == crd.approved_v2() and (pv.digest() == V2) == (nat.stdout.strip() == "")
    assert rao.rr78_config()["digest"] == RR78 and lhf_rule.module_sha256() == LHF


def test_d1_route_is_outside_the_network_table_mask_and_schema(crash):
    f = Fix(PROBE, crash).until(8, "Boss")
    assert bool(f.ce.last_mask.type_mask[21]) and not any(int(fa.action_type) == 21 for fa in f.rw.action_table)
    assert len(np.asarray(f.env.action_masks())) == 640 and 21 in __import__("compat_env").SKIPPED_TYPES


@needs_models
def test_d1_control_golden_states_equal_the_frozen_reference(monkeypatch):
    """The control's network input bytes, observation schema, table and mask at every decision, and every step's
    state hash, on a Round 30 route (logging on) equal the reference made at the unedited base (A1.3, A1.5).
    Round 31 labels each scripted trace step with its engine step; the reference was made when the label was None,
    so the test restores that label rule (states, decisions and hashes are unchanged: proof on the Mac, 24 Nov 2026,
    round31/build_report.md "Mac minimum tests")."""
    import round30_golden as g
    ref = json.loads(GOLDEN.read_text())
    key, val = g.admission("r30")
    monkeypatch.setenv(key, val)
    monkeypatch.setattr(rss, "scripted_trace", lambda trace, entries, end: trace.extend((None, sa, h) for sa, h in entries))
    assert g.play(ROOT) == ref["states"]


# ------------------------------------------------------------------------------------------- D2 refusals
def _bare(deal: int):
    import jackdaw._core as jd
    import round30_f2_probe as fp
    g = jd.Game.new("b_red", 1, str(deal))
    owned = False
    for ante in range(1, 9):
        for slot in ("Small", "Big", "Boss"):
            if ante == 8 and slot == "Boss":
                return g, fp
            fp.win_blind(g)
            g.step(json.dumps(["CashOut"]))
            s = fp.snap(g)
            if [c["center"] for c in s["areas"]["shop_vouchers"]] == [dcr.DC] and not owned:
                g.debug_set("money", 30)
                g.env_step(dcr.REDEEM, 0)
                owned = True
            if ante == 4 and slot == "Boss":
                assert owned
                outside = fp.refused(g, dcr.REROLL_BOSS)     # in the shop: outside blind select
                assert outside
            g.step(json.dumps(["NextRound"]))


def test_d2_bare_engine_refuses_with_identical_state():
    import jackdaw._core as jd
    import round30_f2_probe as fp
    g0 = jd.Game.new("b_red", 1, str(PROBE))                  # Red Deck, White Stake: no voucher at a blind select
    g0.debug_set("money", 50)
    assert fp.refused(g0, dcr.REROLL_BOSS)
    g, fp = _bare(PROBE)                                     # (outside blind select checked in the shop at Ante 4)
    g.debug_set("money", 9)
    assert not fp.type_flag(g, dcr.REROLL_BOSS) and fp.refused(g, dcr.REROLL_BOSS)
    g.debug_set("money", 50)
    g.env_step(dcr.REROLL_BOSS)
    g.debug_set("money", 50)
    assert fp.refused(g, dcr.REROLL_BOSS)                     # a second reroll in the ante, Director's Cut alone


@pytest.mark.parametrize("where", [(8, "Small"), (8, "Big"), (7, "Boss"), (8, "Boss")],
                         ids=["small", "big", "earlier_boss", "unlisted_boss"])
def test_d2_production_precheck_declines_with_no_step_effects(crash, where):
    f = Fix(PROBE, crash).until(*where)
    assert f.t.bought and bool(f.ce.last_mask.type_mask[21]), "a true engine flag in every decline fixture"
    s0 = f.state()
    assert not dcr.boss_precheck(f.rw, f.t, "blind_select", f.env.n_steps)
    assert f.state() == s0 and not list(crash.iterdir()) and f.t.gate_failures == 0 and f.t.dc_steps == 1
    assert f.t.boss_checked == (where == (8, "Boss"))           # only the Ante 8 Boss select is the check point
    if where == (8, "Boss"):
        assert f.t.reroll["due"] == 0 and f.t.reroll["engine_flag"] is None   # predicate first: the flag never read


def test_d2_false_engine_flag_with_the_predicate_true_is_a_logged_gate_failure(crash):
    import copy
    f = Fix(ACORN, crash).until(8, "Boss")
    assert f.t.bought and f.d()["round_resets"]["blind_choices"]["Boss"] == "bl_final_acorn"
    m = copy.deepcopy(f.ce.last_mask)
    m.type_mask = np.array(m.type_mask, copy=True)
    m.type_mask[21] = False
    real, f.ce.last_mask = f.ce.last_mask, m
    s0 = f.state()
    assert not dcr.boss_precheck(f.rw, f.t, "blind_select", f.env.n_steps)
    assert f.state() == s0 and not list(crash.iterdir())
    assert f.t.gate_failures == 1 and f.t.log[-2]["what"] == "engine_flag" and f.t.dc_steps == 1
    f.ce.last_mask = real


# ------------------------------------------------------------------------------------------- D3-D7b on the route
def test_d3_bell_to_leaf_through_the_route_matches_the_replica_and_boss_stream(crash, monkeypatch):
    import round30_f2_probe as fp
    f = Fix(PROBE, crash).until(8, "Boss")
    monkeypatch.setattr(dcr, "LISTED", (*dcr.LISTED, "bl_final_bell"))      # bypasses only the listed-boss condition
    s0 = f.d()
    want = fp.expected_boss(s0)
    assert dcr.boss_precheck(f.rw, f.t, "blind_select", f.env.n_steps)
    f.obs, _ = dcr.reroll(f.env, f.rw, f.t, f.obs, PROBE)
    s1 = f.d()
    assert (s0["round_resets"]["blind_choices"]["Boss"], s1["round_resets"]["blind_choices"]["Boss"], want) == \
        ("bl_final_bell", "bl_final_leaf", "bl_final_leaf")
    assert s1["rng"]["streams"]["boss"] == fp.advance(s0["rng"]["streams"]["boss"])
    assert s1["sets"]["bosses_used"]["bl_final_leaf"] == s0["sets"]["bosses_used"]["bl_final_leaf"] + 1
    assert f.t.gate_failures == 0 and f.t.dc_steps == 2


def _rerolled(crash):
    f = Fix(ACORN, crash).until(8, "Boss")
    obs0, oc0 = dcr.snapshot_obs(f.obs), dcr.obs_compat_state(f.ce)
    c0 = f.state()
    assert dcr.boss_precheck(f.rw, f.t, "blind_select", f.env.n_steps)
    f.obs, _ = dcr.reroll(f.env, f.rw, f.t, f.obs, ACORN)
    return f, obs0, oc0, c0


def test_d4_select_shows_replacement_then_active_blind_target_cols_and_boss_row(crash):
    import obs_compat
    f, obs0, _, _ = _rerolled(crash)
    r = f.t.reroll
    assert r["rerolled"] and r["boss_returned"] != "bl_final_acorn" and r["boss_returned"] in (
        "bl_final_bell", "bl_final_heart", "bl_final_leaf", "bl_final_vessel")
    f.t.after_reroll_decision(f.d(), f.rw._phase())
    assert r["d4_select"] == 1
    cols = list(obs_compat.BLIND_COLS)
    assert np.array_equal(np.asarray(f.obs["global"])[122:130], obs0["global"][122:130])   # rule B timing kept
    f.step(f.idx(2))                                                    # SelectBlind
    f.t.first_hand_decision(f.d(), f.obs["global"])
    assert r["d4_hand"] == 1 and r["boss_selected_live"] == r["boss_returned"]
    want = np.asarray(obs_compat.blind_cols_of(f.d()["blind"]), dtype=np.float32)
    assert np.array_equal(np.asarray(f.obs["global"])[cols], want)
    f.ce.live_game._g.debug_set("chips", 1e300)
    f.rw.cache.invalidate()
    _, _, term, _, _ = f.env.step(f.idx(0))                             # wins the run: the blind's end
    assert term
    row = [b for b in f.rec.blinds if int(b["ante"]) == 8 and b["slot"] == "Boss"]
    assert len(row) == 1 and row[0]["blind_key"] == r["boss_returned"] and float(row[0]["target"]) == r["target_want"]
    f.t.finish(row[0])
    assert r["d4_row"] == 1 and f.t.gate_failures == 0


def test_d4_wrong_boss_row_or_target_is_a_gate_failure(crash):
    f, _, _, _ = _rerolled(crash)
    f.t.after_reroll_decision(f.d(), "blind_select")
    f.t.reroll["d4_hand"] = 1
    f.t.finish({"blind_key": "bl_final_acorn", "target": f.t.reroll["target_want"]})
    assert f.t.gate_failures == 1 and f.t.log[-2]["what"] == "d4_row"


def test_d5_cap_boundary_dc_step_consumes_no_cap_slot(crash):
    for with_dc in (True, False):
        f = Fix(ACORN, crash).until(8, "Boss")
        f.inner._max_steps = f.inner._step_count + 1                      # one ordinary slot left (step 599 of 600)
        if with_dc:
            assert dcr.boss_precheck(f.rw, f.t, "blind_select", f.env.n_steps)
            obs, info = dcr.reroll(f.env, f.rw, f.t, f.obs, ACORN)
            assert f.inner._max_steps == f.inner._step_count + 1 and not f.rw.scripted
        _, _, term, trunc, _ = f.env.step(f.idx(2))                       # the one remaining ordinary step
        assert trunc and not term


def test_d5_scripted_is_restored_and_an_error_propagates(crash, monkeypatch):
    f = Fix(ACORN, crash).until(8, "Boss")
    n0 = len(f.rw.action_table)

    def boom(a):
        raise RuntimeError("boom")
    monkeypatch.setattr(f.env, "step", boom)
    with pytest.raises(RuntimeError):
        dcr.reroll_step(f.env, f.rw)
    assert not f.rw.scripted and len(f.ce._action_table) == n0
    assert not any(int(fa.action_type) == 21 for fa in f.ce._action_table)


@needs_models
def test_d5_play_seed_restores_the_cap_for_the_next_game_on_the_same_env(monkeypatch, crash):
    """A real treatment game that buys and rerolls (copy 1, spent deal 980066), then a control game on the same env:
    the cap is 600 again; the treatment row satisfies the 3.5 invariant with RR and DC steps."""
    from balatro_wrappers import run_wrapper_of
    from sb3_contrib import MaskablePPO
    agent = "shop13c_s1+ov2"
    pairs = {agent: [ACORN, 980001]}
    monkeypatch.setenv(rss.ROUND30_ADMISSION_ENV, json.dumps({"route": "A", "pairs": {TREAT: pairs, CTRL: pairs}}))
    f = Fix(ACORN, crash)
    path, _ = rsp.agent_row(agent)
    model = MaskablePPO.load(str(ROOT / path), device="cpu")
    th = rss.Thresholds(**asdict(rss.THRESHOLDS))
    row = rss.play_seed(f.env, model, rss.ShopController(TREAT, th, agent=agent), ACORN, [])
    assert f.inner._max_steps == 600 and not run_wrapper_of(f.env).scripted
    dc = row["dc"]
    assert (dc["bought"], dc["rerolled"], dc["dc_steps"], dc["gate_failures"]) == (1, 1, 2, 0)
    assert row["rr_steps"] > 0 and row["steps"] == row["agent_steps"] + row["rule_swaps"] + row["rr_steps"] + 2
    assert dc["diag_decisions"] > 0 and dc["boss_original"] == "bl_final_acorn" != dc["boss_selected"]
    assert any(e["step"] == dc["buy_step"] for e in row["dc_entries"])       # bought at a visit entry
    c = rss.play_seed(f.env, model, rss.ShopController(CTRL, th, agent=agent), 980001, [])
    assert f.inner._max_steps == 600 and c["dc_steps"] == 0 and c["dc"]["bought"] == 0
    assert c["steps"] == c["agent_steps"] + c["rule_swaps"] + c["rr_steps"]


def test_d6_table_and_mask_equal_a_fresh_enumeration_and_stale_entry_is_caught(crash):
    f, _, _, _ = _rerolled(crash)
    assert f.t.reroll["d6"] == [] and f.t.reroll["counters"] == [] and "effects" not in f.t.reroll
    st = repr(f.ce._np_rng.bit_generator.state)
    assert dcr.d6_failures(f.env, f.rw) == [] and repr(f.ce._np_rng.bit_generator.state) == st
    from jackdaw.env.game_spec import FactoredAction
    f.ce._action_table = list(f.ce._action_table) + [FactoredAction(action_type=21)]
    assert dcr.d6_failures(f.env, f.rw)


def test_d6_compares_the_whole_policy_mask_with_a_fresh_reference(crash, monkeypatch):
    """Review r1 finding 3 (A1.9): a policy mask with every in-table action wrongly false fails D6 (the flat mask is
    compared in full against a reference built at the policy layer from a fresh enumeration)."""
    f, _, _, _ = _rerolled(crash)
    assert dcr.d6_failures(f.env, f.rw) == []
    n = len(np.asarray(f.env.action_masks()))
    monkeypatch.setattr(f.rw, "action_masks", lambda: np.zeros(n, dtype=bool))
    assert any("policy mask" in x for x in dcr.d6_failures(f.env, f.rw))


def _debit_obs(dollars: int, cap: int = 25) -> dict:
    """An observation whose cash fields are the encoder's (jackdaw-env observation.rs:450, 568-572, 607-609) for
    `dollars`: [12] log2(1 + $), [229] the interest bracket min($ // 5, cap // 5) / (cap // 5), [233] log2(1 + the
    money above the interest floor)."""
    import math
    g = np.zeros(240, dtype=np.float32)
    k = min(dollars // 5, cap // 5)
    g[12], g[229], g[233] = math.log2(1 + dollars), k / max(cap // 5, 1), math.log2(1 + max(0, dollars - 5 * k))
    return {"global": g, "joker": np.zeros((5, 15), dtype=np.float32)}


def test_d7b_attributes_each_change_to_the_debit_and_reports_every_other():
    """Review r2 blocker 2 (A1.2 D7b): the cash fields must hold the encoder's values for the actual cash before and
    after; no joker column follows cash (Bull and Bootstraps read it at scoring, jackdaw-core joker/batch_b.rs:165-205;
    the encoder reads ability fields, observation.rs:717-723), so any joker change is unattributed, empty rows
    included."""
    before, after = _debit_obs(30), _debit_obs(20)
    assert dcr.d7b_diff(before, after, (30, 20), 25) == ([], [])
    wrong = dcr.snapshot_obs(after)
    wrong["global"][233] = before["global"][233]                         # not what $20 encodes
    assert dcr.d7b_diff(before, wrong, (30, 20), 25)[1] == ["global[233]"]
    assert dcr.d7b_diff(before, after, (30, 25), 25)[1]                  # a debit other than the recorded cash
    for cell in ((4, 10), (0, 13), (0, 0)):                              # an empty row's value, an extra, an identity
        j = dcr.snapshot_obs(after)
        j["joker"][cell] = 0.5
        assert dcr.d7b_diff(before, j, (30, 20), 25) == ([], [f"joker[{cell[0]}][{cell[1]}]"]), cell


def test_d7_the_last_action_input_type_21_equals_none(crash, monkeypatch):
    """The same real reroll from the same state twice; the reference substitutes action_type=None at ObsCompat.apply.
    Compatibility state and final observation are equal field by field."""
    runs = []
    for ref in (False, True):
        f = Fix(ACORN, crash).until(8, "Boss")
        if ref:
            orig = type(f.ce.obs_compat).apply

            def apply(self, glob, game, prev_state=None, action_type=None, _o=orig):
                return _o(self, glob, game, prev_state=prev_state, action_type=None)
            monkeypatch.setattr(f.ce.obs_compat, "apply", apply.__get__(f.ce.obs_compat))
        pre = (f.ce.live_game.state_hash(), dcr.obs_compat_state(f.ce), dcr.snapshot_obs(f.obs))
        obs, _, _, _, _ = dcr.reroll_step(f.env, f.rw, live_checks=False)
        runs.append((pre, f.ce.live_game.state_hash(), dcr.obs_compat_state(f.ce), dcr.snapshot_obs(obs)))
    (p0, h0, c0, o0), (p1, h1, c1, o1) = runs
    assert p0[0] == p1[0] and p0[1] == p1[1] and all(np.array_equal(p0[2][k], p1[2][k]) for k in p0[2])
    assert h0 == h1 and c0 == c1 and set(o0) == set(o1) and all(np.array_equal(o0[k], o1[k]) for k in o0)


def test_d7b_compat_state_unchanged_obs_differs_only_by_the_debit_and_next_input_is_hidden(crash):
    f, obs0, oc0, _ = _rerolled(crash)
    assert dcr.obs_compat_state(f.ce) == oc0
    r = f.t.reroll
    fixed, other = dcr.d7b_diff(obs0, dcr.snapshot_obs(f.obs), (r["dollars_before"], r["dollars_after"]),
                                int(f.rs3.snapshot_of(f.rw.cache).raw["interest_cap"]))
    assert fixed == [] and other == [], (fixed, other)
    g = np.asarray(f.obs["global"])
    assert g[12] != obs0["global"][12]                                   # the $10 debit shows in dollars
    seen = []

    class M:
        def predict(self, obs, action_masks=None, deterministic=True):
            seen.append(obs)
            return np.array(0), None
    f.t.bought = False                                                    # the diagnostic is tested separately
    dcr.PolicyView(M(), f.t, f.rw).predict(f.obs, action_masks=f.env.action_masks())
    want = dcr.hide(f.obs)
    assert all(np.array_equal(seen[0][k], want[k]) for k in want) and seen[0]["global"][dcr.DC_COL] == 0


def test_reroll_live_checks_and_counters_on_the_fixture(crash):
    f, _, _, c0 = _rerolled(crash)
    r = f.t.reroll
    assert r["d6"] == r["d7b_compat"] == r["counters"] == r["d7b_fixed"] == r["d7b_other"] == [] and "effects" not in r
    assert r["dollars_after"] == r["dollars_before"] - 10 and r["boss_rerolled"] == 1
    assert (f.inner._step_count, f.inner._max_steps, f.rw._agent_steps) == (c0[3] + 1, c0[4] + 1, c0[5])
    ex = f.env.exec_log[-1]
    assert (ex["type"], ex["rule"], ex["scripted"], ex["phase"]) == (21, "DC", 1, "blind_select")


# ------------------------------------------------------------------------------------------- 3.1 purchase
S = rss.VoucherSlot


def test_purchase_trigger_cases_dollars_owned_and_masked_index():
    dc = [S(dcr.DC, 10, 7, True)]
    assert dcr.qualifies(dc, 35, False) == dcr.Purchase(True, False, 7)
    assert dcr.qualifies(dc, 34, False) == dcr.Purchase(False, False, None)     # $34: dollars - 10 < 25
    assert dcr.qualifies(dc, 80, True) == dcr.Purchase(False, False, None)      # already owned
    assert dcr.qualifies([S("v_grabber", 10, 7, True)], 80, False).qualifies is False
    assert dcr.qualifies([S(dcr.DC, 10, None, False)], 35, False) == dcr.Purchase(False, True, None)   # gate failure
    assert dcr.qualifies([S(dcr.DC, 10, 3, False)], 35, False) == dcr.Purchase(False, True, None)
    assert dcr.qualifies([(dcr.DC, True)], 35, False).qualifies and not dcr.qualifies([(dcr.DC, True)], 34, False).qualifies


def test_purchase_only_at_a_visit_entry_and_a_later_visit_in_the_same_ante_qualifies(crash):
    """Below $35 at the first DC-ante entry the rule does not buy; the next visit entry in the same ante with $35+
    buys; a non-entry shop decision never buys (the play loop calls `purchase` only at entries)."""
    f = Fix(ACORN, crash, money=20).until(8, "Small")
    assert not f.t.bought                                                # Ante 8 first visit entry at $20+interest < 35
    f.money = 60
    f.until(8, "Big")
    assert f.t.bought and f.t.buy["ante"] == 8 and f.t.dc_steps == 1
    f2 = Fix(ACORN, crash, buy=False).until(8, "Small")                  # no purchase call anywhere: never owned
    assert not dcr.owns_dc(f2.d())


def test_purchase_effects_are_asserted(crash):
    f = Fix(ACORN, crash).until(8, "Small")
    b = f.t.buy
    assert f.t.bought and b["dollars_after"] == b["dollars_before"] - b["cost"] and b["cost"] == 10
    assert f.obs["global"][dcr.DC_COL] == 1


def test_masked_dc_index_is_a_logged_eligibility_gate_failure():
    class C:
        def __init__(self, k, cost=10, sid=1):
            self.center_key, self.cost, self.sort_id, self.ability = k, cost, sid, {}

    class FA:
        def __init__(self, t, e):
            self.action_type, self.entity_target = t, e
    t = dcr.Tracker()
    t.start(980000)
    raw = {"dollars": 50, "round_resets": {"ante": 3}, "shop_vouchers": [C(dcr.DC)]}
    assert t.purchase(raw, {"sets": {"used_vouchers": []}}, np.array([False]), [FA(12, 0)], 4) is None
    assert t.gate_failures == 1 and t.log[-1]["what"] == "eligibility" and not t.bought


# ------------------------------------------------------------------------------------------- 3.2 / 3.3 / 3.4
def _state(ante=8, deck="Boss", boss="bl_final_vessel", owned=True, rerolled=False, dollars=10):
    return {"round_resets": {"ante": ante, "blind_choices": {"Boss": boss}, "boss_rerolled": rerolled},
            "game": {"blind_on_deck": deck, "dollars": dollars}, "sets": {"used_vouchers": [dcr.DC] if owned else []}}


def test_reroll_only_at_the_ante8_boss_with_a_listed_boss():
    assert all(dcr.reroll_due(_state(boss=b)) for b in dcr.LISTED)
    for kw in ({"ante": 7}, {"deck": "Big"}, {"deck": "Small"}, {"boss": "bl_final_bell"}, {"boss": "bl_final_leaf"},
               {"owned": False}, {"rerolled": True}, {"dollars": 9}):
        assert not dcr.reroll_due(_state(**kw)), kw


def test_retcon_mask_removes_only_legal_retcon_entries():
    class C:
        def __init__(self, k):
            self.center_key, self.cost, self.sort_id, self.ability = k, 10, 1, {}

    class FA:
        def __init__(self, t, e=None):
            self.action_type, self.entity_target = t, e
    raw = {"shop_vouchers": [C("v_grabber"), C(dcr.RETCON)]}
    table = [FA(6), FA(12, 0), FA(12, 1)]
    m, hit = dcr.mask_retcon(np.array([True, True, True]), table, raw)
    assert hit == [2] and m.tolist() == [True, True, False]
    m2, hit2 = dcr.mask_retcon(np.array([True, True, False]), table, raw)
    assert hit2 == [] and m2.tolist() == [True, True, False]


def test_hidden_bit_column_is_directors_cut_and_only_it_changes(crash):
    f = Fix(ACORN, crash, buy=False).until(8, "Small")
    assert f.obs["global"][dcr.DC_COL] == 0 and dcr.VOUCHER_KEYS[dcr.DC_COL - dcr.G_VOUCHERS] == dcr.DC
    g = Fix(ACORN, crash).until(8, "Small")
    a, b = np.asarray(g.obs["global"]), dcr.hide(g.obs)["global"]
    assert a[dcr.DC_COL] == 1 and np.flatnonzero(a != b).tolist() == [dcr.DC_COL]
    assert np.asarray(g.obs["global"])[dcr.DC_COL] == 1                 # the copy leaves the live observation alone
    v = np.asarray(f.obs["global"])[dcr.G_VOUCHERS:dcr.G_VOUCHERS + 32]
    w = np.asarray(g.obs["global"])[dcr.G_VOUCHERS:dcr.G_VOUCHERS + 32]
    assert np.flatnonzero(v != w).tolist() == [dcr.DC_COL - dcr.G_VOUCHERS]   # owning DC sets exactly that column


def test_obs_bit_diagnostic_same_mask_isolated_and_logged(crash):
    f = Fix(ACORN, crash).until(8, "Small")
    calls = []

    class M:
        def predict(self, obs, action_masks=None, deterministic=True):
            calls.append((obs["global"][dcr.DC_COL], np.asarray(action_masks).tobytes()))
            return np.array(1 if obs["global"][dcr.DC_COL] else 0), None
    m = f.env.action_masks()
    out = dcr.PolicyView(M(), f.t, f.rw).predict(f.obs, action_masks=m)
    assert int(out[0]) == 0 and [c[0] for c in calls] == [0, 1] and calls[0][1] == calls[1][1]
    assert (f.t.diag_decisions, f.t.diag_changed) == (1, 1) and f.t.log[-1]["kind"] == "obs_bit"


def test_dc_block_keys_in_both_arms_and_identity_only_in_the_treatment(monkeypatch):
    assert rss.ARMS[TREAT] == {**rss.ARMS[CTRL], "dc": True} and rss.ARMS[TREAT]["ao"] is True
    assert [a for a, v in rss.ARMS.items() if v.get("dc")] == [TREAT]
    monkeypatch.setattr(rsp, "check_trained_version", lambda p: None)
    x, y = rsp.identity("tests/test_round30.py", {"actions": 640}, CTRL), \
        rsp.identity("tests/test_round30.py", {"actions": 640}, TREAT)
    assert {k: v for k, v in y.items() if k != "dc"} == x and "dc" not in x and y["dc"] == dcr.config()
    assert rsp.arm_streams(TREAT) == (*rsp.arm_streams(CTRL), "dc_entries", "dc_exec", "dc_log")
    assert set(dcr.BLOCK_KEYS) <= set(dcr.Tracker().block(None))


def test_dc_rule_is_never_imported_for_the_control():
    code = ("import sys; sys.path.insert(0, 'scripts'); import rust_scripted_shop as r, rust_shop_panel as p; "
            "r.ShopController('LHF2RR78AOa4', agent='shop13c_s1+ov2'); "
            "print('dc_rule' in sys.modules)")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert out.stdout.strip() == "False", out.stderr


# ------------------------------------------------------------------------------------------- section 10 permissions
def test_permission_table_row_by_row(monkeypatch):
    a1, a2 = "shop13c_s1+ov2", "shop13c_s2+ov2"
    monkeypatch.delenv(rss.ROUND30_ADMISSION_ENV, raising=False)
    monkeypatch.delenv(rss.ROUND29_ADMISSION_ENV, raising=False)
    for d in (980010, 983000, 985999, 953000, 955999, 100000, 932000):           # no admission: DC refused anywhere
        with pytest.raises(SystemExit):
            rss.check_deal(d, TREAT, a1)
    for d in (983000, 985999, 953000, 955999):                                     # every arm refused on 983/953 blocks
        for arm in (CTRL, "LH2RR78AOa4", "A"):
            with pytest.raises(SystemExit):
                rss.check_deal(d, arm, a1)
    with pytest.raises(rss.Round29ReservedDeal):                                   # Round 29 unchanged without it
        rss.check_deal(980010, CTRL, a1)
    # 980000-980999: smoke and A on the committed lists only, the exact (arm, copy, deal)
    admit(monkeypatch, "smoke", TREAT, {a1: [980010]})
    rss.check_deal(980010, TREAT, a1)
    for bad in ((980011, TREAT, a1), (980010, TREAT, a2), (980010, CTRL, a1)):
        with pytest.raises(SystemExit):
            rss.check_deal(*bad)
    monkeypatch.setenv(rss.ROUND30_ADMISSION_ENV, json.dumps({"route": "A", "pairs": {TREAT: {a1: [980010]},
                                                                                     CTRL: {a2: [980020]}}}))
    rss.check_deal(980010, TREAT, a1)
    rss.check_deal(980020, CTRL, a2)
    with pytest.raises(SystemExit):
        rss.check_deal(983000, TREAT, a1)                                         # route A never reaches 983000+
    # 983000-985999: route B, the two arms only
    monkeypatch.setenv(rss.ROUND30_ADMISSION_ENV, json.dumps({"route": "B", "pairs": {
        TREAT: {a1: [983001, 953001]}, CTRL: {a1: [983001, 953001]}, "LH2RR78AOa4": {a1: [983001]}}}))
    rss.check_deal(983001, TREAT, a1)
    rss.check_deal(983001, CTRL, a1)
    with pytest.raises(SystemExit):
        rss.check_deal(983001, "LH2RR78AOa4", a1)
    with pytest.raises(SystemExit):                                               # held block: needs the amendment
        rss.check_deal(953001, CTRL, a1)
    with pytest.raises(SystemExit):
        rss.check_deal(980010, TREAT, a1)                                         # route B never reaches 980000+
    monkeypatch.setenv(rss.ROUND30_ADMISSION_ENV, json.dumps({"route": "B", "amendment_sha256": "ab" * 32, "pairs": {
        TREAT: {a1: [953001]}, CTRL: {a1: [953001]}}}))
    rss.check_deal(953001, TREAT, a1)
    rss.check_deal(953001, CTRL, a1)
    # 100000-100299: panel, the DC arm only
    admit(monkeypatch, "panel", TREAT, {a1: [100005]})
    rss.check_deal(100005, TREAT, a1)
    with pytest.raises(SystemExit):
        rss.check_deal(100006, TREAT, a1)
    admit(monkeypatch, "panel", CTRL, {a1: [100005]})
    with pytest.raises(SystemExit):
        rss.check_deal(100005, CTRL, a1)                                          # route arm list: DC only


def test_worker_checks_admission_before_reset_and_before_cached_rows(monkeypatch, tmp_path):
    """Review r1 finding 8: an inadmissible worker job (the DC arm on spent deal 980010 without an admission; no
    reserved deal is touched) is refused before env.reset and before any cached row is accepted. Stubs only: no game."""
    import balatro_wrappers as bw
    monkeypatch.delenv(rss.ROUND30_ADMISSION_ENV, raising=False)
    calls = []

    class Env:
        def reset(self, seed=None):
            calls.append(seed)
            raise AssertionError("reset reached")

    inner = type("I", (), {"_max_steps": 600})()
    monkeypatch.setattr(bw, "run_wrapper_of", lambda e: type("R", (), {"env": type("C", (), {"_inner": inner})()})())
    ctrl = rss.ShopController(TREAT, agent="shop13c_s1+ov2")
    with pytest.raises(SystemExit):
        rss.play_seed(Env(), None, ctrl, 980010)
    assert calls == []
    # a cached line for the same inadmissible game is refused before it is accepted (and before the model loads)
    a1 = "shop13c_s1+ov2"
    model_path, flags = rsp.agent_row(a1)
    th = asdict(rss.THRESHOLDS)
    line = {"row": {"seed": 980010}, "thresholds": th, "identity": rsp.identity(model_path, flags, TREAT),
            **{k: [] for k in rsp.arm_streams(TREAT, flags)}, "events": [], "seconds": 1.0}
    (tmp_path / f"{a1}_{TREAT}.jsonl").write_text(json.dumps(line) + "\n")
    import sb3_contrib
    monkeypatch.setattr(sb3_contrib.MaskablePPO, "load", lambda *a, **k: (_ for _ in ()).throw(AssertionError("load")))
    with pytest.raises(SystemExit):
        rsp.run_job((a1, TREAT, 1, [980010], th), ckpt=str(tmp_path))


def test_route_constants_and_ranges():
    assert rss.ROUND30_RESERVED == (983000, 985999) and rss.ROUND30_HELD == (953000, 955999)
    assert rss.ROUND30_ARMS == (CTRL, TREAT) and set(rss.ROUND30_ROUTE_ARMS) == {"smoke", "A", "B", "panel"}
    assert rss.ROUND30_ROUTE_ARMS["smoke"] == rss.ROUND30_ROUTE_ARMS["panel"] == (TREAT,)


# ------------------------------------------------------------------------------------------- the checker on real games
@needs_models
def test_real_games_pass_every_unstubbed_checker_gate(monkeypatch, tmp_path):
    """Copy 1 on spent deal 980066 in both arms (run_job, the Round 30 admission in-process): the DC game buys and
    rerolls; round30_check's games_of, stream, accounting, honesty, dc and pin gates pass on both, the treatment's 5.3
    prefix comparison against the archived Round 29 world passes (live visit numbers = the archive's visit index, the
    archived rows' steps), and the control equals the archive end to end."""
    import round28_check as r28
    import round30_check as C
    if not C.ARCHIVE.exists():
        pytest.skip("the Round 29 archive is not on this machine")
    crash = tmp_path / "crash"
    crash.mkdir()
    monkeypatch.setenv("BALATRO_CRASH_DIR", str(crash))
    a1 = "shop13c_s1+ov2"
    jobs = []
    for arm in (TREAT, CTRL):
        admit(monkeypatch, "A", arm, {a1: [ACORN]})
        jobs.append((f"out_{arm}", rsp.run_job((a1, arm, 1, [ACORN], asdict(rss.THRESHOLDS)))))
    assert C.stream_failures(jobs) == []
    games = {}
    for arm in (TREAT, CTRL):
        g, dup = C.games_of(jobs, arm)
        assert not dup and set(g) == {(1, ACORN)}
        games[arm] = g[(1, ACORN)]
    t, c = games[TREAT], games[CTRL]
    assert t["row"]["dc"]["bought"] == 1 and t["row"]["dc"]["rerolled"] == 1
    for arm, g in games.items():
        lab = f"copy 1 {arm} deal {ACORN}"
        assert C.accounting_failures(lab, g, 1, ACORN) == []
        assert rsp.round29_hand_step_failures(lab, g) == []
        assert C.honesty_failures(lab, g) == []
        assert C.dc_failures(lab, g, ACORN) == []
        assert C.entry_failures(lab, g) == [] and C.target_failures(lab, g) == []          # review r1 findings 1, 2
        assert {e["rule"] for e in g["dc_exec"] if e["scripted"]} >= {"AO", "RAO"}         # should-fix: labels
    assert C.d7b_other({(1, ACORN): t}) == []                                                # finding 3 live
    assert C.diag_reconciliation({(1, ACORN): t}) == {"games": 1, "differ": []}
    assert C.end_to_end_failures("c live", c, c, archive=False) == C.machine_failures("t", t, t) == []
    import closed_round_digest as crd                 # archived identities hold the frozen v2 digest; live the approved one
    import round29_check as r29c
    _want = r29c.want_identity                        # the checkers stay strict; only the test's expectation moves
    monkeypatch.setattr(r29c, "want_identity", lambda k, arm: crd.with_live_v2(_want(k, arm)))
    assert C.pin_failures({(1, ACORN): t}, lambda f: "linux", lambda f: r28.recorded_identity(1).get("thresholds")) == []
    assert C.pin_failures({(1, ACORN): c}, lambda f: "linux", lambda f: r28.recorded_identity(1).get("thresholds")) == []
    L = C.f1_list()
    W, prov = C.world()
    E, bad = C.eligibility(W, L)
    assert not bad and E[(1, ACORN)]["buy"] == (8, 21) and E[(1, ACORN)]["reroll"]
    assert C.purchase_live(c)[:2] == E[(1, ACORN)]["buy"]                               # live = archive eligibility
    assert C.prefix_failures("t", W[(1, ACORN)], t, E[(1, ACORN)]["buy"], L) == []
    assert C.prefix_failures("t live", c, t, C.purchase_live(c), None) == []
    assert C.end_to_end_failures("c", W[(1, ACORN)], c, archive=True) == []
    assert C.list_failures("c", c, L) == []
    assert not list(crash.iterdir())


class _Reached(Exception):
    pass


class _NoPool:
    def __init__(self, *a, **kw):
        raise _Reached


@needs_models
def test_cli_smoke_launch_writes_the_manifest_the_checker_accepts(monkeypatch, tmp_path):
    """rust_shop_panel's Round 30 smoke launch (workers stubbed out after the manifest) writes a manifest whose route,
    admission hash, input hashes and code digests round30_check's manifest gate accepts; the control arm and a wrong
    list are refused before any manifest."""
    import hashlib

    import round29_check as r29
    import round30_check as C
    import shop22_check as c22
    monkeypatch.setattr(rsp, "ProcessPoolExecutor", _NoPool)
    monkeypatch.setattr(rsp, "git_state", lambda: ("a" * 40, []))
    monkeypatch.setattr(rsp, "round28_machine", lambda: "linux")
    monkeypatch.setattr(rsp, "round29_engine", lambda: dict(c22.PLATFORM_ENGINES["linux"]))
    for k in (rss.ROUND30_ADMISSION_ENV, rss.ROUND29_ADMISSION_ENV, *rsp.SCORER_OVERRIDES):
        monkeypatch.delenv(k, raising=False)
    H, sm = "a" * 40, ROOT / rsp.ROUND30_LIST_DIR / "smoke.txt"
    agents = list(rsp.ROUND30_AGENTS)

    def run(out, *extra, arm=TREAT, lst=sm):
        monkeypatch.delenv(rss.ROUND30_ADMISSION_ENV, raising=False)
        monkeypatch.setattr(sys, "argv", ["rust_shop_panel.py", "--agents", *agents, "--round30-production", "smoke",
                                          "--lh-deal-list", str(lst), "--list-sha256",
                                          hashlib.sha256(Path(lst).read_bytes()).hexdigest(), "--arms", arm, "--out",
                                          str(out), "--round30-head", H, *extra])
        try:
            rsp.main()
        except _Reached:
            return "ok"
        except SystemExit as e:
            return str(e)
        return "returned"
    monkeypatch.delenv("BALATRO_CRASH_DIR", raising=False)
    assert "BALATRO_CRASH_DIR" in run(tmp_path / "o0") and not (tmp_path / "o0" / "manifest.json").exists()
    crash = tmp_path / "crash_o1"
    monkeypatch.setenv("BALATRO_CRASH_DIR", str(crash))
    assert run(tmp_path / "o1") == "ok"
    man = json.loads((tmp_path / "o1" / "manifest.json").read_text())
    marker = crash / rsp.ROUND30_CRASH_MARKER                                  # review r1 finding 6: launch-bound dir
    assert sorted(x.name for x in crash.iterdir()) == [marker.name]
    assert man["crash_marker_sha256"] == hashlib.sha256(marker.read_bytes()).hexdigest()
    assert run(tmp_path / "o1") == "ok"                                         # a resume into the same out: unchanged
    assert "crash" in run(tmp_path / "o4") and not (tmp_path / "o4" / "manifest.json").exists()   # one dir per run
    assert man["round30"] == "smoke" and man["git"] == H and man["inputs"]["list_sha256"] == rsp.ROUND30_LISTS[
        "smoke"]["smoke.txt"]
    assert man["admission_sha256"] == C.admission_sha256(man) and man["code"]["dc_rule_sha256"] == C.sha256_file(
        ROOT / "scripts" / "dc_rule.py")
    res = [{"agent": a, "arm": TREAT, "identity": rsp.identity(rsp.agent_row(a)[0], rsp.agent_row(a)[1], TREAT)}
           for a in agents]
    o = {"path": "o1", "manifest": man, "doc": {"results": res}}
    assert r29.out_platform(o) == "linux"
    assert C.manifest_failures([o], H, "smoke") == []
    rec = {**o, "manifest": {**man, "code": {**man["code"], "recorder": "0" * 64}}}     # review r1: the recorder field
    assert any("recorder" in x for x in C.manifest_failures([rec], H, "smoke"))
    assert C.manifest_failures([o], "b" * 40, "smoke") and C.manifest_failures([o], H, "A")
    assert "Round 30 route smoke: arms" in run(tmp_path / "o2", arm=CTRL) or "smoke" in run(tmp_path / "o2", arm=CTRL)
    assert not (tmp_path / "o2" / "manifest.json").exists()
    bad = tmp_path / "bad.txt"
    bad.write_text(sm.read_text().replace("980", "980", 1) + "shop13c_s1+ov2 980999\n")
    assert run(tmp_path / "o3", lst=bad) != "ok" and not (tmp_path / "o3" / "manifest.json").exists()
