"""Round 27 (round27_plan.md section 8, tests 1-5): rule RR78 (replacement_rule.ANTES_78, rr78_config), arm
LH2RR78AOa4, the Round 27 permission table, the panel's LH deal-list route and manifest, and round27_check's gates.
Game tests play the shop13c_s1+ov2 final on spent deal 963000 (it reaches Ante 7 under LH2RRAOa4; skipped where the
model is absent). The archive test reads ~/personal_projects/balatro_rl/archive/shop25 (skipped where absent)."""
from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import replacement_rule as rao  # noqa: E402
import round27_check as rc  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
import shop25_check as c25  # noqa: E402

AGENT = "shop13c_s1+ov2"
CTRL, TREAT = "LH2RRAOa4", "LH2RR78AOa4"
DEAL = 963000
ENVS = (rss.ROUND27_PRODUCTION_ENV, rss.SHOP25_PRODUCTION_ENV)


def clear_env(monkeypatch):
    """Unset the production variables and have monkeypatch restore their absence after the test (main() sets them
    directly, so a bare delenv of an absent name would leave them set for later tests)."""
    for k in ENVS + rc_overrides():
        monkeypatch.setenv(k, "")
        monkeypatch.delenv(k)


def rc_overrides():
    import rust_shop_panel as rsp
    return rsp.SCORER_OVERRIDES


# ------------------------------------------------------------------------------------------------ test 1: identity
def test_identity_and_digests(monkeypatch):
    import rust_shop_panel as rsp
    assert rao.config()["digest"].startswith("1a1ade4a") and rao.rr_config()["digest"].startswith("c0a5989a")
    assert rss.ARMS[TREAT] == {**{k: v for k, v in rss.ARMS[CTRL].items() if k != "rr"}, "rr78": True}
    assert rss.rr_arm(TREAT) and rss.rr_arm(CTRL) and not rss.ARMS[TREAT].get("rr")
    assert rss.rr_antes(TREAT) == rao.ANTES_78 == (4, 5, 6, 7, 8) and rss.rr_antes(CTRL) == rao.ANTES == (4, 5, 6)
    b = rao.rr78_config()
    assert b["antes"] == [4, 5, 6, 7, 8] and b["rr"] == rao.rr_config() and b["rr_digest"] == rao.rr_config()["digest"]
    assert b["rr"]["r"]["antes"] == [4, 5, 6]                        # R's own identity, not the arm's scope
    monkeypatch.setattr(rsp, "check_trained_version", lambda p: None)
    path, flags = "tests/test_round27.py", {"actions": 640}
    x, y = rsp.identity(path, flags, CTRL), rsp.identity(path, flags, TREAT)
    assert {k: v for k, v in y.items() if k != "rr78"} == x and y["rr78"] == b
    assert rsp.arm_streams(TREAT) == rsp.arm_streams(CTRL) and rsp.arm_streams(TREAT)[-2:] == rsp.RR_STREAMS
    shop = {"round_resets": {"ante": 7}}
    assert rao.in_scope("shop", shop, rao.ANTES_78) and not rao.in_scope("shop", shop)
    assert not rao.in_scope("pack_opening", shop, rao.ANTES_78)


def test_run_job_refuses_a_changed_rr78(monkeypatch):
    import rust_shop_panel as rsp
    monkeypatch.setattr(rao, "RR_ACTIVE", rao.RRConfig(max_rerolls=0))
    with pytest.raises(SystemExit, match="not the frozen RR"):
        rsp.run_job((AGENT, TREAT, 1, 963020, {}))


# ------------------------------------------------------------------------------------------------ tests 2-3: games
def _model():
    from rust_shop_panel import agent_row
    path, flags = agent_row(AGENT)
    if not (ROOT / path).exists():
        pytest.skip("model absent")
    from sb3_contrib import MaskablePPO
    return MaskablePPO.load(str(ROOT / path), device="cpu"), flags


def _play(model, flags, arm, deal):
    """One game through the panel's wrapper stack, in the checker's game shape."""
    from blind_recorder import BlindRecorder
    from crash_capture import CrashCaptureWrapper
    from evaluate import make_env
    from obs_exposure import ExposureWrapper
    from rust_shop_panel import HandEventWrapper
    rec = BlindRecorder(CrashCaptureWrapper(ExposureWrapper(make_env(**flags)), source="test_round27"))
    env = HandEventWrapper(rec)
    ev = []
    row = rss.play_seed(env, model, rss.ShopController(arm), deal, ev)
    streams = {k: row.pop(k) for k in ("rr_log", "rr_track", "ao_log", "lh_log", "af_changes", "af_sales") if k in row}
    return {"row": row, "events": ev, "hand_events": env.events, **rec.streams(), **streams,
            "identity": {"flags": flags}}


@pytest.fixture(scope="module")
def pair():
    model, flags = _model()
    return _play(model, flags, CTRL, DEAL), _play(model, flags, TREAT, DEAL)


def test_equal_through_ante_6(pair):
    """Test 2: the treatment's Ante 4-6 rr_log rows and its events up to the first 7-8 step equal the control's."""
    c, t = pair
    strip = lambda rows: [{k: v for k, v in r.items() if k != "seconds"} for r in rows]  # noqa: E731
    early = [r for r in t["rr_log"] if r["ante"] in rao.ANTES]
    assert c["rr_log"] and strip(early) == strip(c["rr_log"])
    steps = rc.late_steps(t)
    cut = steps[0]["head"]["events_before"] if steps else len(t["events"])
    assert t["events"][:cut] == c["events"][:cut]
    assert rc.firing_match_failures("963000", c, t) == []
    assert rc.prefix_failures("963000", c, t)[0] == []
    print(f"963000 copy s1: late firings {sum(1 for r in t['rr_log'] if r['ante'] >= 7 and r['kind'] == 'eval' and r['k'] == 0)}, "
          f"late steps {len(steps)}, coverage {rc.coverage({(1, DEAL): t})}")


def test_scope(pair):
    """Test 3: a 7-8 firing occurs in the treatment and never in the control; the whole game is unchanged where the
    treatment takes no 7-8 step (live when 963000 has none, and always by the fixture below)."""
    c, t = pair
    assert any(r["ante"] in (7, 8) for r in t["rr_log"]) and not any(r["ante"] > 6 for r in c["rr_log"])
    assert rc.eligible(c)
    if not rc.late_steps(t):
        assert rc.prefix_failures("963000", c, t) == ([], False)


def test_real_pair_gates_catch_mutations(pair):
    """Test 5 on the played pair: the exits and accounting gates pass; a changed Ante 4-6 row, a changed event before
    the cut, a missing 7-8 exit row and a falling ante each fail."""
    c, t = pair
    games = {(1, DEAL): t}
    ex, acc = rc.game_failures(games, 1, TREAT, [DEAL])
    assert ex == [] and acc == []
    assert rc.game_failures({(1, DEAL): c}, 1, CTRL, [DEAL]) == ([], [])
    t2 = copy.deepcopy(t)
    t2["rr_log"][0]["dollars"] += 1
    assert rc.firing_match_failures("x", c, t2)
    c2 = copy.deepcopy(c)
    c2["events"][0]["cost"] = -1
    assert rc.prefix_failures("x", c2, t)[0]
    t3 = copy.deepcopy(t)
    first = next(i for i, r in enumerate(t3["rr_log"]) if r["ante"] >= 7 and r["kind"] == "eval" and r["k"] == 0)
    v = t3["rr_log"][first]["visit"]
    t3["rr_log"] = [r for r in t3["rr_log"] if r["visit"] != v]
    assert rc.game_failures({(1, DEAL): t3}, 1, TREAT, [DEAL])[0]
    t4 = copy.deepcopy(t)
    t4["events"][-1]["ante"] = 1
    assert any("ante falls" in x for x in rc.game_failures({(1, DEAL): t4}, 1, TREAT, [DEAL])[1])


# ------------------------------------------------------------------------------------------------ test 4: guards
WORKER_ROWS = [  # (deal, env stage name, env value, arm, accepted)
    (964000, rss.SHOP25_PRODUCTION_ENV, "B", "LH2RAOa4", True), (965249, rss.SHOP25_PRODUCTION_ENV, "B", CTRL, True),
    (964000, rss.SHOP25_PRODUCTION_ENV, "B", TREAT, False), (964000, None, None, TREAT, False),
    (964000, rss.ROUND27_PRODUCTION_ENV, "A", TREAT, True), (965249, rss.ROUND27_PRODUCTION_ENV, "A", CTRL, True),
    (964000, rss.ROUND27_PRODUCTION_ENV, "A", "LH2RAOa4", False), (964000, rss.ROUND27_PRODUCTION_ENV, "B", TREAT, False),
    (966000, rss.ROUND27_PRODUCTION_ENV, "B", TREAT, True), (967999, rss.ROUND27_PRODUCTION_ENV, "B", CTRL, True),
    (966000, rss.ROUND27_PRODUCTION_ENV, "B", "LH2AOa4", False), (966000, None, None, CTRL, False),
    (967999, rss.ROUND27_PRODUCTION_ENV, "A", TREAT, False), (966000, rss.ROUND27_PRODUCTION_ENV, "I", TREAT, False),
    (968000, rss.ROUND27_PRODUCTION_ENV, "I", TREAT, True), (968059, rss.ROUND27_PRODUCTION_ENV, "I", CTRL, True),
    (968000, None, None, TREAT, False), (968059, rss.ROUND27_PRODUCTION_ENV, "I", "AO", False),
    (963000, None, None, TREAT, True), (963059, None, None, CTRL, True), (100000, None, None, TREAT, True),
    (100299, None, None, CTRL, True), (965250, None, None, TREAT, True), (968060, None, None, TREAT, True),
    (963100, rss.SHOP25_PRODUCTION_ENV, "A", "RRAO", True), (963100, rss.SHOP25_PRODUCTION_ENV, "A", TREAT, False),
    (963249, rss.ROUND27_PRODUCTION_ENV, "A", TREAT, False)]


@pytest.mark.parametrize("deal,env,val,arm,ok", WORKER_ROWS)
def test_worker_guard(monkeypatch, deal, env, val, arm, ok):
    """Test 4: every permission-table row in a worker (ShopController.start, every game)."""
    clear_env(monkeypatch)
    if env:
        monkeypatch.setenv(env, val)
    ctrl = rss.ShopController(arm)
    if ok:
        ctrl.start(deal)
    else:
        with pytest.raises(SystemExit):
            ctrl.start(deal)


class Reached(Exception):
    """main() got past every pre-check to the worker pool."""


class NoPool:
    def __init__(self, *a, **kw):
        raise Reached


@pytest.fixture
def cli(monkeypatch, tmp_path):
    """Run rust_shop_panel.main() up to the worker pool: 'ok' when it reaches the pool, else the SystemExit text."""
    import rust_shop_panel as rsp
    from rust_shop_panel import agent_row
    if not (ROOT / agent_row(AGENT)[0]).exists():
        pytest.skip("model absent (the manifest hashes it)")
    monkeypatch.setattr(rsp, "ProcessPoolExecutor", NoPool)
    state = {"git": ("a" * 40, [])}
    monkeypatch.setattr(rsp, "git_state", lambda: state["git"])

    def run(*argv, git=None):
        clear_env(monkeypatch)
        state["git"] = git or ("a" * 40, [])
        monkeypatch.setattr(sys, "argv", ["rust_shop_panel.py", "--agents", AGENT, *map(str, argv)])
        try:
            rsp.main()
        except Reached:
            return "ok"
        except SystemExit as e:
            return str(e)
        return "returned"
    run.tmp = tmp_path
    return run


def _list(tmp_path, name, deals, agent=AGENT):
    p = tmp_path / name
    p.write_text("".join(f"{agent} {d}\n" for d in deals))
    return p, hashlib.sha256(p.read_bytes()).hexdigest()


def test_cli_permission_table(cli):
    """Test 4 at the CLI: each frozen permission-table row accepted, and refused without its flag or for other arms."""
    t, H = cli.tmp, "a" * 40
    la, sa = _list(t, "a.txt", [964004, 965249])
    lb, _ = _list(t, "b.txt", [966003])
    r27 = ("--round27-head", H)
    ok = [("--shop25-production", "B", "--arms", CTRL, "--seed-offset", 964000, "--seeds", 50),
          ("--round27-production", "A", "--lh-deal-list", la, "--list-sha256", sa, "--arms", TREAT, "--out", t / "o1", *r27),
          ("--round27-production", "A", "--lh-deal-list", la, "--list-sha256", sa, "--arms", CTRL, "--out", t / "o2", *r27),
          ("--round27-production", "B", "--arms", CTRL, "--seed-offset", 966000, "--seeds", 50, "--out", t / "o3", *r27),
          ("--round27-production", "B", "--lh-deal-list", lb, "--arms", TREAT, "--out", t / "o4", *r27),
          ("--round27-production", "I", "--arms", CTRL, TREAT, "--seed-offset", 968000, "--seeds", 60, "--out", t / "o5", *r27),
          ("--arms", CTRL, "--seed-offset", 963000, "--seeds", 20, "--out", t / "o6", *r27),        # the smoke control
          ("--lh-deal-list", _list(t, "s.txt", [963000, 963003])[0], "--arms", TREAT, "--out", t / "o7", *r27),
          ("--arms", TREAT, "--seed-offset", 100000, "--seeds", 300),                             # ordinary panel use
          ("--shop25-production", "A", "--arms", "RRAO", "--seed-offset", 963100, "--seeds", 150)]
    for argv in ok:
        assert cli(*argv) == "ok", argv
    refused = [("--shop25-production", "B", "--arms", TREAT, "--seed-offset", 964000, "--seeds", 50),
               ("--arms", TREAT, "--seed-offset", 964000, "--seeds", 1),
               ("--arms", CTRL, "--seed-offset", 966000, "--seeds", 1),
               ("--arms", TREAT, "--seed-offset", 968000, "--seeds", 1),
               ("--round27-production", "A", "--arms", TREAT, "--seed-offset", 964000, "--seeds", 5, "--out", t / "r", *r27),
               ("--round27-production", "A", "--lh-deal-list", la, "--arms", TREAT, "--out", t / "r", *r27),
               ("--round27-production", "A", "--lh-deal-list", la, "--list-sha256", "0" * 64, "--arms", TREAT,
                "--out", t / "r", *r27),
               ("--round27-production", "A", "--lh-deal-list", la, "--list-sha256", sa, "--arms", "LH2RAOa4",
                "--out", t / "r", *r27),
               ("--round27-production", "A", "--lh-deal-list", lb, "--list-sha256", _list(t, "x", [966003])[1],
                "--arms", TREAT, "--out", t / "r", *r27),
               ("--round27-production", "B", "--arms", "LH2RAOa4", "--seed-offset", 966000, "--seeds", 5, "--out", t / "r", *r27),
               ("--round27-production", "B", "--arms", CTRL, "--seed-offset", 965990, "--seeds", 20, "--out", t / "r", *r27),
               ("--round27-production", "I", "--arms", TREAT, "--seed-offset", 968050, "--seeds", 20, "--out", t / "r", *r27),
               ("--round27-production", "B", "--arms", CTRL, "--seed-offset", 966000, "--seeds", 5),
               ("--round27-production", "B", "--arms", CTRL, "--seed-offset", 966000, "--seeds", 5, "--out", t / "r"),
               ("--round27-production", "B", "--shop25-production", "B", "--arms", CTRL, "--seed-offset", 966000,
                "--seeds", 5, "--out", t / "r", *r27),
               ("--round27-production", "B", "--arms", CTRL, "--seed-offset", 966000, "--seeds", 5, "--out", t / "r",
                "--record", *r27)]
    for argv in refused:
        assert cli(*argv) != "ok", argv


def test_cli_lh_list_option(cli):
    """Test 4: the LH list option refuses shop26 and non-LH arms, skips an agent without deals, and leaves shop26's
    --deal-list on its own path (it still demands --expect)."""
    t, H = cli.tmp, "a" * 40
    lst, _ = _list(t, "l.txt", [963000])
    for arm in ("KkAO2", "AO"):
        assert "LH arms only" in cli("--lh-deal-list", lst, "--arms", arm, "--out", t / "r", "--round27-head", H)
    assert cli("--lh-deal-list", lst, "--deal-list", lst, "--arms", TREAT, "--out", t / "r", "--round27-head", H) != "ok"
    assert "needs --out, --expect and --deal-list" in cli("--deal-list", lst, "--arms", "KkAO2", "--out", t / "s")
    assert "needs --out, --expect and --deal-list" in cli("--deal-list", lst, "--arms", TREAT, "--out", t / "s")
    import rust_shop_panel as rsp
    lists = rsp.read_deal_list(str(lst), [AGENT, "shop13c_s2+ov2"], allow_empty=True)
    assert lists == {AGENT: [963000], "shop13c_s2+ov2": []}
    with pytest.raises(SystemExit):
        rsp.read_deal_list(str(lst), [AGENT, "shop13c_s2+ov2"])          # shop26's reader unchanged
    empty = t / "e.txt"
    empty.write_text("# nothing\n")
    with pytest.raises(SystemExit):
        rsp.read_deal_list(str(empty), [AGENT], allow_empty=True)


def test_cli_manifest_binding(cli, monkeypatch):
    """Test 4: the manifest binds the logged head, strictly on restart; dirty gameplay files and scorer overrides are
    refused."""
    import rust_shop_panel as rsp
    t, H, H2 = cli.tmp, "a" * 40, "b" * 40
    argv = ("--arms", CTRL, "--seed-offset", 963000, "--seeds", 2, "--out", t / "m", "--round27-head")
    assert cli(*argv, H) == "ok"
    m = json.loads((t / "m" / "manifest.json").read_text())
    assert m["git"] == H and m["round27"] == "" and m["scorer_overrides"] == [] and m["engine"]["wheel"]
    assert cli(*argv, H) == "ok"                                            # the same start resumes
    assert "differs from the pinned manifest" in cli(*argv, H2, git=(H2, []))
    assert "is not the logged build head" in cli(*argv, H2)
    assert "uncommitted changes" in cli("--arms", CTRL, "--seed-offset", 963000, "--seeds", 2, "--out", t / "d",
                                        "--round27-head", H, git=(H, ["scripts/replacement_rule.py"]))
    for k in rc_overrides():
        clear_env(monkeypatch)
        monkeypatch.setattr(sys, "argv", ["rust_shop_panel.py", "--agents", AGENT, *map(str, argv), H])
        monkeypatch.setenv(k, "1")
        with pytest.raises(SystemExit, match="scorer overrides"):
            rsp.main()


# ------------------------------------------------------------------------------------------------ test 5: checker
def ev(ante, action="NextRound", rule="", phase="shop", **kw):
    return {"seed": 1, "ante": ante, "phase": phase, "action": action, "key": "", "set": "", "cost": 0, "dollars": 30,
            "rule": rule, **kw}


def rrrow(ante, visit, eb, outcome="no_pass", kind="eval", k=0, rerolls=0, swap_k=-1, blinds_done=0):
    return {"kind": kind, "k": k, "seed": 1, "ante": ante, "visit": visit, "step": visit * 10, "blinds_done": blinds_done,
            "events_before": eb, "hash_before": f"h{visit}", "outcome": outcome, "firing_rerolls": rerolls,
            "firing_swap_k": swap_k, "firing_evaluations": 1 + rerolls, "firing_spend": 0, "firing_stop": "outcome",
            "seconds": 0.5}


def blind(n, ante):
    return {"seed": 1, "blind_no": n, "ante": ante, "slot": "Small", "outcome": "beaten", "chips": 1, "target": 1}


def mini(late=True, blinds=19):
    """A control game shape: exits at Antes 4-6 (and one at Ante 7), blind rows, R-free row."""
    events = [ev(4), ev(5), ev(6)] + ([ev(7)] if late else [])
    return {"row": {"seed": 1, "blinds": blinds, "won": 0, "steps": 40, "rr_firings": 3}, "events": events,
            "blinds": [blind(n, 1 + (n - 1) // 3) for n in range(1, blinds + 1)],
            "rr_log": [rrrow(a, a, i, blinds_done=3 * a - 3) for i, a in enumerate((4, 5, 6))]}


def test_scope_restores_shop25_globals():
    old = (c25.R_ANTES, c25.RR_ARMS)
    with pytest.raises(RuntimeError):
        with rc.scope(rao.ANTES_78):
            assert c25.R_ANTES == rao.ANTES_78 and TREAT in c25.RR_ARMS
            raise RuntimeError
    assert (c25.R_ANTES, c25.RR_ARMS) == old and TREAT not in c25.RR_ARMS


def test_eligibility_is_the_trigger():
    """A late shop exit at an ordinal other than 18 makes a pair eligible; labelled, pack or Ante 6 NextRound do not."""
    g = {"events": [ev(1), ev(7)]}                                         # the 2nd exit, at Ante 7
    assert rc.eligible(g)
    for e in (ev(7, rule="RAO"), ev(8, phase="pack_opening"), ev(6), ev(7, action="SellJoker")):
        assert not rc.eligible({"events": [ev(4), e]}), e
    ctrl = {(1, 1): {"events": [ev(8)], "row": {"blinds": 22}}, (1, 2): {"events": [ev(6)], "row": {"blinds": 18}},
            (1, 3): {"events": [ev(6)], "row": {"blinds": 12}}, (2, 1): {"events": [ev(5)], "row": {"blinds": 12}},
            (2, 2): {"events": [], "row": {"blinds": 3}}, (2, 3): {"events": [], "row": {"blinds": 1}}}
    want = rc.expected_treatment(ctrl, (1, 2), [1, 2, 3], "B")
    assert want == {1: [1, 2], 2: []}                                      # eligible, ineligible >= 18; empty copy 2


def test_skip_hash_rules():
    assert rc.h("r27skipB", 1, 966000) == hashlib.sha256(b"r27skipB:1:966000").hexdigest()
    ctrl = {(1, d): {"events": [], "row": {"blinds": 16}} for d in range(966000, 966200)}
    want = rc.expected_treatment(ctrl, (1,), range(966000, 966200), "B")[1]
    assert want == [d for d in range(966000, 966200) if int(rc.h("r27skipB", 1, d), 16) % 10 == 0] and want
    a = rc.expected_treatment({(1, d): v for (_, d), v in ctrl.items()}, (1,), range(966000, 966200), "A")[1]
    assert a == sorted(sorted(range(966000, 966200), key=lambda d: rc.h("r27skipA", 1, d))[:10])


def test_completeness_gate():
    """Gate 1: an eligible pair missing from the dispatcher's list (and so from the games) fails, an extra pair fails, an
    empty copy list expects nothing."""
    want = {1: [10, 11], 2: [], 3: [5]}
    full = {(1, 10), (1, 11), (3, 5)}
    assert rc.completeness_failures(want, {1: [10, 11], 2: [], 3: [5]}, full, full) == []
    assert rc.completeness_failures(want, {1: [10, 11], 3: [5]}, full, full) == []           # copy 2 absent: empty
    short = {(1, 10), (3, 5)}
    assert len(rc.completeness_failures(want, {1: [10], 3: [5]}, short, short)) == 3
    assert len(rc.completeness_failures(want, {1: [10, 11], 3: [5]}, full, full | {(2, 7)})) == 1


def test_divergence_key_and_prefix():
    """Gate 5: the cut is the first rule-labelled 7-8 event, a k = 0 swap's sale included; events before it must match;
    a 7-8 firing without a step must leave the whole game equal."""
    c = mini()
    t = copy.deepcopy(c)
    t["rr_log"].append(rrrow(7, 7, 3, outcome="swap", swap_k=0, blinds_done=18))
    t["events"][3:3] = [ev(7, "SellJoker", "RAO"), ev(7, "BuyCard", "RAO")]
    t["row"]["blinds"] = 21
    t["blinds"] = c["blinds"][:18] + [blind(n, 7) for n in range(19, 22)]
    assert rc.prefix_failures("x", c, t) == ([], True)
    moved = copy.deepcopy(t)
    moved["events"].insert(3, ev(7, "BuyCard"))                           # an agent buy before the rule's sale
    assert rc.prefix_failures("x", c, moved)[0]
    early = copy.deepcopy(t)
    early["events"][1]["dollars"] = 99
    assert rc.prefix_failures("x", c, early)[0]
    short = copy.deepcopy(t)
    short["blinds"] = short["blinds"][1:]
    assert rc.prefix_failures("x", c, short)[0]
    quiet = copy.deepcopy(c)
    quiet["rr_log"].append(rrrow(7, 7, 3, blinds_done=18))                 # a 7-8 firing that takes no step
    assert rc.prefix_failures("x", c, quiet) == ([], False)
    quiet["blinds"][-1]["chips"] = 2
    assert rc.prefix_failures("x", c, quiet)[0]
    bad_ctrl = copy.deepcopy(c)
    bad_ctrl["events"].insert(3, ev(7, "Reroll", "RR"))
    assert rc.prefix_failures("x", bad_ctrl, t)[0]


def test_firing_match_gate():
    c = mini()
    t = copy.deepcopy(c)
    t["rr_log"].append(rrrow(7, 7, 3))
    for r in t["rr_log"]:
        r["seconds"] = 9.0                                                # timing keys never count
    assert rc.firing_match_failures("x", c, t) == []
    t2 = copy.deepcopy(t)
    t2["rr_log"][1]["outcome"] = "swap"
    assert rc.firing_match_failures("x", c, t2)
    t3 = copy.deepcopy(t)
    t3["rr_log"] = [t3["rr_log"][0], t3["rr_log"][3], *t3["rr_log"][1:3]]  # a 4-6 row after a 7-8 row
    assert rc.firing_match_failures("x", c, t3)
    t4 = copy.deepcopy(t)
    del t4["rr_log"][2]                                                   # an Ante 6 firing missing
    assert rc.firing_match_failures("x", c, t4)


def test_exit_gate_on_fixture():
    """Gate 3: a missing 7-8 exit row fails for the treatment; the control's scope stops at Ante 6."""
    c = mini()
    c["ao_log"] = [{"seed": 1, "ante": 7}]
    t = copy.deepcopy(c)
    assert rc.game_failures({(1, 1): c}, 1, CTRL, [1])[0] == []
    ex = rc.game_failures({(1, 1): t}, 1, TREAT, [1])[0]
    assert ex and "3 firings for 4 in-scope shop exits" in ex[0]
    t["rr_log"].append(rrrow(7, 7, 3, blinds_done=18))
    assert rc.game_failures({(1, 1): t}, 1, TREAT, [1])[0] == []
    t["ao_log"] = []                                                      # AO's log no longer reconciles
    assert rc.game_failures({(1, 1): t}, 1, TREAT, [1])[0]


def test_falling_ante():
    g = mini()
    assert not rc.falling_ante(g)
    g["events"].append(ev(5))
    assert rc.falling_ante(g)


def test_end_to_end_gate():
    """Gate 6 (skip sample, ineligible >= 18, reruns): equal games pass without timing keys; a stream difference fails."""
    c = mini(late=False, blinds=16)
    c.update(hand_events=[], hands=[], game_end=[], af_changes=[], af_sales=[], ao_log=[], lh_log=[], rr_track=[],
             identity={"flags": {}})
    t = copy.deepcopy(c)
    t["row"]["rr_seconds"] = 3.0
    assert rc.end_to_end_failures("x", c, t, CTRL, TREAT) == []
    t["hands"] = [{"seed": 1, "chips": 5}]
    assert rc.end_to_end_failures("x", c, t, CTRL, TREAT)


def test_zero_fill():
    """Unplayed pairs count as difference 0; P is the mean over deals of the copy-mean difference."""
    ctrl = {(k, d): {"row": {"blinds": 10, "won": 0}} for k in (1, 2, 3) for d in (1, 2, 3, 4)}
    treat = {(1, 1): {"row": {"blinds": 13, "won": 0}}, (2, 1): {"row": {"blinds": 10, "won": 0}},
             (3, 2): {"row": {"blinds": 7, "won": 0}}}
    P = rc.deal_diff(ctrl, rc.filled(ctrl, treat), (1, 2, 3), [1, 2, 3, 4])
    assert P["P"] == pytest.approx((1.0 - 1.0 + 0 + 0) / 4) and P["nonzero_deals"] == 2


def test_identity_pins():
    """Gate 2: an identity differing only in model / thresholds / engine_by_chunk passes; another wheel for the platform
    fails; the treatment needs rr78; a model off its pin fails."""
    rec = rc.recorded_identity(1)
    mac = rc.PLATFORM_ENGINES["mac"]
    th = rec["thresholds"]
    good = {**rec, "engine": mac, "model": "elsewhere.zip", "engine_by_chunk": {"x": 1}}
    games = {(1, 1): {"identity": good, "file": "f"}}
    assert rc.pin_failures(games, CTRL, lambda f: "mac", lambda f: th) == []
    assert rc.pin_failures(games, CTRL, lambda f: "linux", lambda f: th)
    assert rc.pin_failures(games, CTRL, lambda f: "mac", lambda f: {**th, "buy_bar": 0.5})
    assert rc.pin_failures(games, TREAT, lambda f: "mac", lambda f: th)
    tg = {(1, 1): {"identity": {**good, "rr78": rao.rr78_config()}, "file": "f"}}
    assert rc.pin_failures(tg, TREAT, lambda f: "mac", lambda f: th) == []
    off = {(1, 1): {"identity": {**good, "model_sha256": "0" * 64}, "file": "f"}}
    assert rc.pin_failures(off, CTRL, lambda f: "mac", lambda f: th)


def test_sizing_and_stops():
    assert rc.sizing(0.53)["N"] == 1100 and rc.sizing(0.1)["N"] == 600
    assert rc.sizing(0.70)["status"] == rc.COUNCIL and rc.sizing(0.80)["status"] == rc.STOP
    assert rc.exposure_floor(41, 1100) == 19 and rc.exposure_floor(50, 2500) == 50
    assert rc.verdict(True, -0.2, -0.01, True) == rc.HURTS and rc.verdict(True, 0.01, 0.2, False) == rc.NEX
    assert rc.verdict(True, 0.01, 0.2, True) == rc.HELPS and rc.verdict(True, -0.01, 0.2, True) == rc.NMR
    assert rc.verdict(False, 0.01, 0.2, True) == rc.INVALID
    assert rc.route(rc.NMR, 0.04) == rc.ROUTES["LOW"] and rc.route(rc.NMR, 0.06) == rc.ROUTES[rc.NMR]


ARCHIVE = Path("~/personal_projects/balatro_rl/archive/shop25").expanduser()


def test_stage_a_lists_from_the_archive(tmp_path):
    """The Stage A lists on the real archive: 1,148 eligible pairs equal to stageA_pairs.tsv, 48 reruns, 30 skips."""
    if not (ARCHIVE / "sha256.txt").exists():
        pytest.skip("shop25 archive absent")
    pins = tmp_path / "pins.sha256"
    assert rc.main(["pin-archive", "--set", "stageA", "--archive", str(ARCHIVE), "--out", str(pins)]) == 0
    assert rc.main(["lists-a", "--pins", str(pins), "--archive", str(ARCHIVE), "--out-dir", str(tmp_path)]) == 0
    t, _ = rc.parse_list(tmp_path / "stageA_treatment.txt")
    r, _ = rc.parse_list(tmp_path / "stageA_rerun.txt")
    assert {k: len(v) for k, v in t.items()} == {1: 398, 2: 379, 3: 401}
    assert {k: len(v) for k, v in r.items()} == {1: 16, 2: 16, 3: 16}
    assert all(sum(1 for d in v if d in rc.LINUX_A) == 4 for v in r.values())
