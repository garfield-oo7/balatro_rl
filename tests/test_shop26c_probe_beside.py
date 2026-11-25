"""shop26 Stage C probe, the readouts printed beside the (took)/(stayed) gate (stageC_prereg.md 4.1, 5.1 "Printed
beside, never gating", section 6 "the alternate-sale rebuilds"; plan 3.6 and section 4 readouts 1-2): the extended
saved-state check, the all-sale P(acquire), the AO1-excluded probe states, the probe-block exits where K did not trade,
and the weak-board fixtures. Fixtures: tests/fixtures/shop26c (see make_probe_fixtures.py there)."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import shop26_bank as bank  # noqa: E402
import shop26_probe as pr  # noqa: E402

FIX = ROOT / "tests/fixtures/shop26c"
OUT = FIX / "out"
FLAGS = json.loads((FIX / "flags.json").read_text())


def _row(split: str, deal: int) -> dict:
    return next(r for r in bank.manifests()[split] if r["deal"] == deal and r["lineage"] == "s1")


def _firings() -> list:
    return [(r, bank.firing_labels(r, OUT, "probe", keep_state=True)) for r in (_row("probe", 925554), _row("probe", 925551))]


def _states() -> list[dict]:
    return [pr.firing_state(r, labs, "probe", OUT) for r, labs in _firings()]


def _tiny_policy(obs: dict):
    import gymnasium as gym
    from sb3_contrib import MaskablePPO

    class Env(gym.Env):
        observation_space = gym.spaces.Dict({k: gym.spaces.Box(-np.inf, np.inf, np.asarray(v).shape, np.float32)
                                             for k, v in obs.items()})
        action_space = gym.spaces.Discrete(bank.MASK_LEN)

        def reset(self, seed=None, options=None):
            return obs, {}

        def step(self, a):
            return obs, 0.0, True, False, {}

    m = MaskablePPO("MultiInputPolicy", Env(), n_steps=8, batch_size=8, seed=0, device="cpu", policy_kwargs={"net_arch": [8]})
    m.policy.set_training_mode(False)
    return m.policy


def _p(policy, obs, mask) -> np.ndarray:
    """P(row | obs, mask) one state at a time, independently of `masked_probs`."""
    import torch as th
    o = {k: th.as_tensor(np.asarray(v)[None]) for k, v in obs.items()}
    with th.no_grad():
        z = policy.get_distribution(o).distribution.logits[0].double().numpy()
    q = np.where(mask, np.exp(z - z[mask].max()), 0.0)
    return q / q.sum()


# ------------------------------------------------------------------------------------------------ saved-state check
def test_alternate_sale_rebuilds_pass_on_saved_states():
    states = _states()
    summary, rebuilt = pr.alt_sale_check(FLAGS, states)
    n_alt = [len(st["alt_sales"]) for st in states]
    assert (summary["states"], summary["alt_rebuilds"], summary["ok"]) == (2, sum(n_alt), True)
    assert summary["reach_buy"] + sum(summary["not_reached"].values()) == sum(n_alt)
    sale = rebuilt[0]                                         # 925554: a full board, K sold row 4 and bought Blueprint
    assert sale["direct_row"] is None and sale["direct_reason"] == "board_full"
    assert [s["row"] for s in sale["sales"]] == [2, 3, 4, 5, 6] and all(s["buy_row"] is not None for s in sale["sales"])
    _, buy = _firings()[0][1]
    k = next(s for s in sale["sales"] if s["row"] == states[0]["k_sale"])
    import shop26_stage_b as s26
    assert s26.obs_sha(k["obs"]) == buy["obs_sha"] and k["buy_row"] == buy["row"]   # K's sale reaches the saved buy
    direct = rebuilt[1]                                       # 925551: a direct buy, the copier's row legal now
    assert direct["direct_row"] == _firings()[1][1][0]["row"]


@pytest.mark.parametrize("what", ["extra_row", "dropped_row", "other_row", "state"])
def test_alternate_sale_rebuilds_fail_on_a_tampered_state(what):
    st = copy.deepcopy(_states()[0])
    if what == "extra_row":                                   # Reroll listed as a sale
        st["alt_sales"] = [0] + st["alt_sales"]
    elif what == "dropped_row":                               # K's own sale left out
        st["alt_sales"] = [k for k in st["alt_sales"] if k != st["k_sale"]]
    elif what == "other_row":                                 # a sale moved to a row of another kind
        st["alt_sales"] = st["alt_sales"][:-1] + [st["alt_sales"][-1] + 1]
    else:                                                     # the saved pre-sale state is not what the rebuild gives
        st["want"] = {**st["want"], "obs_sha": "0" * 64}
    with pytest.raises(SystemExit, match="saved-state check: probe .*" +
                       ("does not reproduce" if what == "state" else "alternate sales")):
        pr.alt_sale_check(FLAGS, [st])


# ------------------------------------------------------------------------------------------------ AO1-excluded states
def test_excluded_states_follow_the_prereg_table():
    """Prereg 4.1's Blueprint probe column: 167 firings, 153 with K's AO1 trade, 133 also live, 98 also same target."""
    import collections
    listing = json.loads(bank.LISTING.read_bytes())
    probe = [x for x in listing if x["split"] == "probe" and x["pair_valid"] and x["recorded_in"]]
    c = collections.Counter((x["copier"], pr.ao1_status(x)) for x in probe)
    bp = {s: c[(bank.BLUEPRINT, s)] for s in (*pr.EXCLUDED, "kept")}
    assert bp == {"AO1-other-trade": 167 - 153, "AO1-blind": 153 - 133, "AO1-other-target": 133 - 98, "kept": 98}
    kept = collections.Counter((r["lineage"], r["copier"]) for r in bank.manifests()["probe"])
    for x in probe:                                           # "kept" is exactly the frozen probe manifest
        kept[(x["lineage"], x["copier"])] -= pr.ao1_status(x) == "kept"
    assert not any(kept.values())
    s1 = collections.Counter((x["copier"], pr.ao1_status(x)) for x in probe if x["lineage"] == "s1")
    assert [s1[(bank.BLUEPRINT, s)] for s in pr.EXCLUDED] == [4, 9, 12]
    assert [s1[(bank.BRAINSTORM, s)] for s in pr.EXCLUDED] == [6, 0, 16]


def test_excluded_paths_load_from_the_side_files(tmp_path):
    """An excluded firing loads through the bank's own checks; 925554's firing is kept, so a listing that marks it
    AO1-blind (and is pinned as such) yields it with that status."""
    listing = json.loads(bank.LISTING.read_bytes())
    x = next(x for x in listing if x["lineage"] == "s1" and x["deal"] == 925554)
    assert pr.ao1_status(x) == "kept"
    x["live"] = False
    p = tmp_path / "listing.json"
    p.write_text(json.dumps([x]))
    with pytest.raises(SystemExit, match="not the pinned one"):
        pr.excluded_paths(OUT, "s1", p)
    import unittest.mock as um
    with um.patch.object(bank, "LISTING_SHA256", bank.sha256(p.read_bytes())):
        ((row, labs, status),) = pr.excluded_paths(OUT, "s1", p)
    assert status == "AO1-blind" and [lab["kind"] for lab in labs] == ["sale", "buy"]
    assert pr.firing_state(row, labs, status, OUT)["k_sale"] == labs[0]["row"]


# ------------------------------------------------------------------------------------------------ exits, K no trade
def test_exit_states_where_k_did_not_trade():
    states = pr.exit_states(OUT, "s1")
    assert [(st["deal"], st["name"].split("@")[1], st["copier"], st["group"]) for st in states] == [
        (926803, "9", bank.BLUEPRINT, "blueprint_free"), (926803, "132", bank.BLUEPRINT, "blueprint_full")]
    assert states[0]["meta"]["dollars"] < states[0]["meta"]["cost"]           # Ante 1: Blueprint not affordable
    summary, rebuilt = pr.alt_sale_check(FLAGS, states)
    assert summary["states"] == 2 and summary["alt_rebuilds"] == len(rebuilt[1]["sales"]) > 0
    assert rebuilt[0]["direct_reason"] == "unfunded" and rebuilt[0]["sales"] == []   # nothing held or affordable
    assert rebuilt[1]["direct_reason"] == "board_full"                         # a full board: only a sale opens it
    assert pr.exit_states(OUT, "s2") == []


@pytest.mark.parametrize("what", ["obs_sha", "mask_sha", "table_sha"])
def test_exit_states_fail_on_a_changed_hash(what):
    st = copy.deepcopy(pr.exit_states(OUT, "s1")[1])
    st["want"][what] = "0" * 64
    with pytest.raises(SystemExit, match=f"saved-state check: exit .*does not reproduce.*'{what.split('_')[0]}': False"):
        pr.alt_sale_check(FLAGS, [st])


# ------------------------------------------------------------------------------------------------ weak boards
def _make_fixtures():
    import importlib.util
    spec = importlib.util.spec_from_file_location("make_probe_fixtures", FIX / "make_probe_fixtures.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_weak_boards_regenerate_and_pass_the_saved_state_check():
    import gzip
    committed = json.loads(gzip.open(pr.WEAK_BOARDS, "rt").read())
    assert json.loads(json.dumps(_make_fixtures().boards(), sort_keys=True)) == committed     # the script rebuilds them
    states, sha = pr.fixture_states(FLAGS)
    assert sha == bank.sha256(pr.WEAK_BOARDS.read_bytes())
    assert [st["name"] for st in states] == ["no_target", "weak_xmult", "mail_in", "rich_baron", "ao1_blind"]
    assert [st["meta"]["unsupported"] for st in states] == [False, False, True, False, False]
    summary, rebuilt = pr.alt_sale_check(FLAGS, states)
    assert summary["alt_rebuilds"] == summary["reach_buy"] == 25                 # each of 5 sales frees a slot
    assert all(r["direct_reason"] == "board_full" for r in rebuilt)              # full boards: no direct buy
    policy = _tiny_policy(rebuilt[0]["obs"])
    a = pr.acquire(policy, states[0], rebuilt[0])
    assert a["p_direct"] == 0.0 and a["k_term"] is None and np.isclose(a["p_acquire"], a["p_sales"]) and a["p_sales"] > 0
    with pytest.raises(SystemExit, match="built with flags"):
        pr.fixture_states({**FLAGS, "obs_version": "v1"})


def test_weak_board_fails_when_its_state_does_not_rebuild():
    states, _ = pr.fixture_states(FLAGS)
    st = copy.deepcopy(states[1])
    st["d"]["areas"]["jokers"][0]["ability"]["x_mult"] = 3                       # Ramen no longer weak
    with pytest.raises(SystemExit, match="saved-state check: fixture weak_xmult rebuild does not reproduce"):
        pr.alt_sale_check(FLAGS, [st])


def test_composed_beside_readout_on_fixtures(tmp_path, capsys):
    """The whole beside readout from fixtures: gate paths, one excluded path, the exits and the weak boards."""
    import unittest.mock as um
    listing = json.loads(bank.LISTING.read_bytes())
    x = next(x for x in listing if x["lineage"] == "s1" and x["deal"] == 925554)
    x["same_target"] = False
    p = tmp_path / "listing.json"
    p.write_text(json.dumps([x]))
    with um.patch.object(bank, "LISTING_SHA256", bank.sha256(p.read_bytes())):
        excl = pr.excluded_paths(OUT, "s1", p)
    boards, _ = pr.fixture_states(FLAGS)
    checked = pr.check_states(FLAGS, OUT, _firings(), excl, pr.exit_states(OUT, "s1") + boards)
    assert checked["beside_check"]["excluded_labels"] == {"labels": 2, "sale_paths": 1, "ok": True}
    assert checked["beside_check"]["alternate_sales"]["states"] == 2 + 1 + 2 + 5
    policy = _tiny_policy(checked["rebuilt"][0]["obs"])
    out = pr.beside(policy, checked)
    recs = out["states"]
    assert [r["source"] for r in recs] == ["probe", "probe", "AO1-other-target", "exit", "exit"] + ["fixture"] * 5
    paths = pr.path_probabilities(policy, _firings())
    assert [r["p_path"] for r in recs[:2]] == [q["p"] for q in paths]
    assert recs[2]["p_path"] == recs[0]["p_path"] and recs[2]["meta"] == {"ao1_same": True, "live": True,
                                                                           "same_target": False}
    assert all(r["p_path"] is None for r in recs[3:])
    assert set(out["summary"]) == {"probe blueprint_sale_full", "probe blueprint_direct",
                                   "AO1-other-target blueprint_sale_full", "exit blueprint_free", "exit blueprint_full",
                                   *(f"fixture {b['name']}" for b in boards)}
    pr.print_beside("s1 test", {"beside_check": checked["beside_check"], "beside": out})
    lines = capsys.readouterr().out.splitlines()
    assert sum("beside fixture mail_in blueprint (" in s and "UNSUPPORTED" in s for s in lines) == 1
    assert sum("UNSUPPORTED" in s for s in lines) == 1 and any("926803.json.gz@9" in s and "P(acquire) 0," in s
                                                                for s in lines)


def test_beside_summary_counts_states_without_a_route():
    recs = [{"source": "exit", "group": "blueprint_full", "p_acquire": a, "p_direct": 0.0, "p_path": None}
            for a in (0.0, 1e-6, 1e-4)] + [{"source": "probe", "group": "brainstorm", "p_acquire": 0.2, "p_direct": 0.1,
                                            "p_path": 0.01}]
    s = pr.summarise_beside(recs)
    assert list(s) == ["exit blueprint_full", "probe brainstorm"]
    e = s["exit blueprint_full"]
    assert (e["n"], e["no_route"], e["median_p_acquire"], e["median_p_path"]) == (3, 1, 1e-6, None)
    assert np.isclose(e["median_log10_p_acquire"], -5.0)       # over the two states with a route
    assert s["probe brainstorm"]["median_log10_p_path"] == -2.0


# ------------------------------------------------------------------------------------------------ all-sale P(acquire)
def test_all_sale_acquire_is_the_f4b_sum_and_holds_k_path():
    firings = _firings()
    states = _states()
    _, rebuilt = pr.alt_sale_check(FLAGS, states)
    policy = _tiny_policy(firings[0][1][0]["obs"])
    paths = pr.path_probabilities(policy, firings)
    for st, rb, path in zip(states, rebuilt, paths):
        a = pr.acquire(policy, st, rb)
        p0 = _p(policy, rb["obs"], rb["mask"])
        want_direct = p0[rb["direct_row"]] if rb["direct_row"] is not None else 0.0
        want_sales = sum(p0[s["row"]] * (_p(policy, s["obs"], s["mask"])[s["buy_row"]] if s["buy_row"] is not None else 0)
                         for s in rb["sales"])
        assert np.isclose(a["p_direct"], want_direct, rtol=1e-6) and np.isclose(a["p_sales"], want_sales, rtol=1e-6)
        assert np.isclose(a["p_acquire"], want_direct + want_sales, rtol=1e-6)
        if st["k_sale"] is not None:                          # K's term = the gate's path probability on saved obs
            assert np.isclose(a["k_term"], path["p"], rtol=1e-4)
        else:                                                 # a direct path: the direct term is the path
            assert a["k_term"] is None and np.isclose(a["p_direct"], path["p"], rtol=1e-4)
        assert a["p_acquire"] >= path["p"] * (1 - 1e-4)
