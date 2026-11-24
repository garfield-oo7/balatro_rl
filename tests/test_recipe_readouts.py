"""Readouts on run10 models (notes/decisions/run09_campaign.tsv, 23 Oct): failure_analysis.py, board_matched.py
and diagnose_hand_play.py build the env of the model's recipe (scripted_shop.recipe_flags: run10 = discard menu,
640 slots). board_matched replays run07's fatal games into a run10 player's env by action, not by index: jackdaw
subsamples a table past MAX_ACTIONS with the env's own rng, not the game's, so the 640-slot replay reaches the
same game state, also on a game whose prefix had a subsampled 500-slot table. The run07-on-run07 path stays
bit-identical to the recorded rows. Tests that need models (git-ignored under runs/) skip when they are absent."""
from __future__ import annotations

import pytest  # noqa: E402

pytest.importorskip("jackdaw.engine.card", reason="needs the retired Python engine (jackdaw 42404f6/ca0c061); "
                    "rebuild recipe: notes/decisions/disk/python_engine/README.md")

import csv
import enum
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import raw_files as rf  # noqa: E402
import board_matched as bm  # noqa: E402
import diagnose_hand_play as dhp  # noqa: E402
import failure_analysis as fa  # noqa: E402
import scripted_shop as ss  # noqa: E402
from balatro_wrappers import DEFAULT_ACTIONS, set_action_space  # noqa: E402


@pytest.fixture(autouse=True)
def _ca0c061_records(monkeypatch):
    """These tests use the shop C games and readouts recorded on jackdaw ca0c061 as their input dataset (frozen bands,
    recorded fatal games). Since the move to 42404f6 the scripts default to the installed version's records
    (reevaluate.data_dir), so the dataset is named here; the live replays then also check that the installed jackdaw
    reproduces those ca0c061 games."""
    from reevaluate import data_dir
    monkeypatch.setattr(fa, "RUNS", data_dir("ca0c061") / "shop_baseline")
    monkeypatch.setattr(fa, "OUT", data_dir("ca0c061") / "failure_analysis")


RUN07 = ROOT / "runs" / "run07_s1" / "final.zip"
RUN10 = ROOT / "runs" / "run10_s3" / "final.zip"
needs_run07 = pytest.mark.skipif(not RUN07.exists(), reason="run07_s1 model not present (runs/ is git-ignored)")
needs_run10 = pytest.mark.skipif(not RUN10.exists(), reason="run10_s3 model not present (runs/ is git-ignored)")
R10 = dict(discard_menu=True, actions=640)
# Games with 500-slot tables subsampled before the fatal blind, found by search: none in 31 run07 + C games (shop C buys
# no Tarots, whose card targets push a hand's table past 500), 2 in 60 arm A games (run07 with its own shop).
# (agent, arm, panel seed): forced steps in the 640-slot replay of the prefix, of the whole game
CASES = {("run07_s1", "C", 100000): (0, 0),
         ("run07_s2", "A", 100013): (0, 0),     # six cuts before the fatal blind (steps 26-80, 502 to 558 actions)
         ("run07_s1", "A", 100020): (0, 4)}     # four cuts (steps 41-54); then 10-card hands in the fatal blind are cut to
                                                # 218 combos with the two envs' drifted rngs: 4 recorded discards not offered


@pytest.fixture(autouse=True)
def _restore_action_space():
    yield
    set_action_space(DEFAULT_ACTIONS)            # process-wide in jackdaw: leave it as other tests expect


_same_game = fa.same_game


def test_recipe_flags_reach_the_replay_env():
    e, obs = fa.replay(100000, [], **ss.recipe_flags("run10_s3"))
    assert e.action_space.n == 640 and "menu_discard" in obs and len(e.action_masks()) == 640
    e, obs = fa.replay(100000, [], **ss.recipe_flags("run07_s1"))
    assert e.action_space.n == 500 and "menu_discard" not in obs and "menu_high" in obs


def test_failure_analysis_plays_the_agents_game_in_its_recipe_env(monkeypatch):
    seen = {}

    class Stop(Exception):
        pass

    def fake_play(env, model, ctrl, seed):
        seen["n"] = env.action_space.n
        seen["discard"] = getattr(env.env, "discard_menu", None)
        raise Stop
    monkeypatch.setattr(fa.ss, "play_seed", fake_play)
    for agent, n, disc in (("run10_s3", 640, True), ("run07_s1", 500, False), ("run09m_s2@2M", 500, False)):
        with pytest.raises(Stop):
            fa.analyse_seed(agent, None, 100000, ss.ShopController("C"), {})
        assert (seen["n"], seen["discard"]) == (n, disc), agent


def test_diagnose_hand_play_builds_run10_env_and_keeps_old_defaults():
    env, inner = dhp.make_diag_env(dhp.parse_args(["--discard-menu", "--actions", "640"]))
    obs, _ = env.reset(seed=100000)
    assert env.action_space.n == 640 and env.discard_menu and env.honest and obs["menu_discard"].shape == (640,)
    assert inner is env.env.env and len(inner._action_table) == len(env.action_table)  # noqa: SLF001
    env, inner = dhp.make_diag_env(dhp.parse_args([]))
    assert env.action_space.n == 500 and inner is env.env                       # plain RunWrapper, as before
    env, _ = dhp.make_diag_env(dhp.parse_args(["--honest-menu"]))
    assert env.honest and not env.discard_menu and env.action_space.n == 500


def test_board_matched_gives_each_player_its_recipe(monkeypatch):
    """Same recipe as the fatal agent: replay by index; another recipe: by FactoredAction, in that recipe's env."""
    calls = []
    monkeypatch.setattr(bm, "fatal_game", lambda model, ctrl, seed, flags=None: (
        {"blinds": 3, "ante": 1, "won": 0, "steps": 9, "blind_name": "The Wall"}, [1, 2], ["fa1", "fa2"]))
    monkeypatch.setattr(bm, "clears", lambda m, seed, pre, det, ts=None, flags=None: calls.append((m, tuple(pre), flags)) or 0)

    class E:
        raw_state = {"blind": None, "round_resets": {"ante": 1}}
        forced_steps = 0
    monkeypatch.setattr(bm.fa, "replay", lambda seed, prefix, **fl: (E, None))
    monkeypatch.setattr(bm.fa, "same_game", lambda e1, e2: [])
    monkeypatch.setattr("sb3_contrib.MaskablePPO.load", lambda p, device: p)
    rows = bm.run_chunk(("run07_s1", "runs/run07_s1/final.zip", ["run10", "run07"], [100000]))
    assert {(Path(m).parent.name, pre, tuple(sorted((fl or {}).items()))) for m, pre, fl in calls} == {
        ("run07_s1", (1, 2), ()), ("run07_s2", (1, 2), ()), ("run07_s3", (1, 2), ()),
        *{(f"run10_s{k}", ("fa1", "fa2"), (("actions", 640), ("discard_menu", True))) for k in (3, 4, 5, 6)}}
    assert [k for k in rows[0] if k.startswith("g_")] == ["g_run10_s3", "g_run10_s4", "g_run10_s5", "g_run10_s6", "g_run07_s2", "g_run07_s3"]


def test_board_matched_summary_sides_follow_the_players():
    r = {"fatal_agent": "run07_s1", "seed": 1, "blinds": 9, "won": 0, "replay_matches": 1, "blind_name": "The Wall",
         "death_ante": 4, "self_greedy": 0, "g_run10_s3": 1, "s_run10_s3": 8, "g_run07_s2": 0, "s_run07_s2": 0}
    text = "\n".join(bm.summarize([r], ("run07", "run10")))
    assert "share cleared run07 -> run10" in text and "greedy   0.0% -> 100.0%" in text


@pytest.mark.parametrize("agent, arm, seed", list(CASES))
def test_semantic_replay_reaches_the_same_game_state_in_the_run10_env(agent, arm, seed):
    """A run07 game, replayed to its fatal blind by index (500 slots) and by action in run10's env (640, discard
    menu): same raw state, the game's PseudoRandom included; then the whole game: same end. On the subsampled game
    jackdaw's own subsampling rng has moved in the 500-slot env only, and the game is still the same; actions the
    640-slot env does not offer are forced (failure_analysis.slot_of) and the game still ends the same."""
    path = ROOT / "runs" / agent / "final.zip"
    if not path.exists():
        pytest.skip(f"{agent} model not present (runs/ is git-ignored)")
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(str(path), device="cpu")
    env = fa.Recorder(bm.make_env(honest_menu=True))
    row = ss.play_seed(env, model, ss.ShopController(arm), seed)
    if arm == "C":
        rec = {int(r["seed"]): r for r in csv.DictReader(rf.open_text(fa.RUNS / f"{agent}+shopC" / "runs.csv"))}
        assert (row["blinds"], row["steps"]) == (int(rec[seed]["blinds"]), int(rec[seed]["steps"]))
    start = env.starts[-1][0]
    e5, _ = fa.replay(seed, env.actions[:start])
    e6, _ = fa.replay(seed, env.facts[:start], **R10)
    assert e6.action_space.n == 640 and e5.action_space.n == 500
    rng = lambda e: e.env.env._rng.bit_generator.state["state"]  # noqa: E731  jackdaw's subsampling rng
    assert (rng(e5) != rng(e6)) == (arm == "A")
    assert _same_game(e5, e6) == []
    e7, _ = fa.replay(seed, [f for f in env.facts if f is not None], **R10)
    assert _same_game(env, e7) == []
    assert (e6.forced_steps, e7.forced_steps) == CASES[(agent, arm, seed)]


@needs_run07
def test_board_matched_run07_on_run07_reproduces_the_recorded_rows():
    """The recorded forward pass (players run08 and run07): the run07 players' columns of seeds 100000-1 come back."""
    want = {r["seed"]: r for r in csv.DictReader(open(ROOT / "data/jackdaw_ca0c061/board_matched/run07_fatal.csv"))
            if r["fatal_agent"] == "run07_s1" and r["seed"] in ("100000", "100001")}
    for got in bm.run_chunk(("run07_s1", "runs/run07_s1/final.zip", ["run07"], [100000, 100001])):
        w = want[str(got["seed"])]
        assert set(got) <= set(w) and "g_run07_s2" in got
        for k, v in got.items():
            assert str(v) == w[k], (got["seed"], k)


@needs_run07
@needs_run10
def test_a_run10_player_plays_run07s_fatal_blind_in_its_own_env():
    from sb3_contrib import MaskablePPO
    m07, m10 = (MaskablePPO.load(str(p), device="cpu") for p in (RUN07, RUN10))
    row, prefix, facts = bm.fatal_game(m07, ss.ShopController("C"), 100001)
    assert row["blind_name"] == "The Wheel"
    assert bm.clears(m10, 100001, facts, True, flags=R10) in (0, 1)


@needs_run07
@needs_run10
def test_board_matched_records_the_cross_recipe_replay_check(monkeypatch):
    # one run07_s1 fatal blind, one run10 player: the by-action replay must reach run07's game (x_ column 1), and a
    # same-recipe player gets no x_ column (its rows stay as before)
    monkeypatch.setattr(bm, "players_for", lambda fatal, runs: [("run10_s3", "runs/run10_s3/final.zip"), ("run07_s2", "runs/run07_s2/final.zip")])
    monkeypatch.setattr(bm, "N_SAMPLED", 1)
    [row] = bm.run_chunk(("run07_s1", "runs/run07_s1/final.zip", ["run10", "run07"], [100001]))
    assert row["x_run10_s3"] == 1
    assert "x_run07_s2" not in row
    assert {"g_run10_s3", "s_run10_s3", "g_run07_s2", "s_run07_s2"} <= set(row)


def test_table_cut_counter_counts_only_cuts_past_max_actions_and_calls_through():
    import numpy as np
    import jackdaw.env.gymnasium_wrapper as jw
    fa._install_cut_counter()
    fa._install_cut_counter()                                  # idempotent: one wrapper, not two
    fa.TABLE_CUTS[0] = 0
    items = list(range(jw.MAX_ACTIONS + 7))
    out = jw._subsample(items, jw.MAX_ACTIONS, np.random.default_rng(0))
    assert len(out) == jw.MAX_ACTIONS and fa.TABLE_CUTS[0] == 1
    jw._subsample(list(range(300)), 218, np.random.default_rng(0))   # a combo cut is not a table cut
    jw._subsample(list(range(10)), jw.MAX_ACTIONS, np.random.default_rng(0))
    assert fa.TABLE_CUTS[0] == 1


def test_failure_analysis_replays_a_scripted_players_recorded_game():
    """Readout 10 of teacher01 (lookahead + C deaths): a scripted player (greedy here, the fast one) plays its step-0
    panel game again in its own env (plain RunWrapper, as lookahead_shop_panel.py), the game matches the recorded
    row, the actual fatal blind replays as lost, and there is no sampled counterfactual (no network to sample)."""
    from lookahead_shop_panel import ScriptedHandModel
    recorded = fa.scripted_recorded("greedy")
    assert len(recorded) == 300
    row = fa.analyse_seed("greedy", ScriptedHandModel("greedy"), 100000, ss.ShopController("C"), recorded)
    assert row["replay_matches"] == 1 and not row["won"]
    assert row["actual_cleared"] == 0 and row["cf_sampled"] == "" and row["label"] in ("in_reach", "out_weak_board", "out_strong_board")
    assert "discards_left" in row
    text = "\n".join(fa.summary([row], "greedy") + fa.bands([row]))
    assert "sampled n/a" in text


def test_scripted_players_use_the_step0_env():
    assert fa.env_flags("lookahead") == {"honest_menu": False} and fa.env_flags("greedy") == {"honest_menu": False}
    assert fa.env_flags("run10_s3") == {"honest_menu": True, "discard_menu": True, "actions": 640}
    assert fa.env_flags("run07_s1") == {"honest_menu": True}


def test_diagnose_hand_play_takes_a_scripted_player():
    """teacher01 readout 8: the lookahead's discard metrics on the same panel seeds as the networks'. --player builds a
    baselines.ScriptedPlayer reading the diag env's RunWrapper, its random generator seeded per game (start)."""
    args = dhp.parse_args(["--player", "greedy"])
    env, inner = dhp.make_diag_env(args)
    policy, start, label = dhp.make_policy(args, env)
    assert label == "greedy"
    obs, _ = env.reset(seed=100000)
    start(100000)
    a = policy(obs, env.action_masks())
    assert env.action_masks()[a]
    args = dhp.parse_args([])
    policy, start, label = dhp.make_policy(args, dhp.make_diag_env(args)[0])
    assert label == "random"


def test_recorder_counts_sales_outside_the_shop():
    """teacher01 readout 5: a SellJoker or SellConsumable taken outside the shop phases (e.g. at blind select, which
    shop C does not control) is counted; one in the shop is not."""
    from types import SimpleNamespace
    from jackdaw.env import ActionType

    class Fake:
        def __init__(self):
            self.phases = iter(["shop", "selecting_hand", "blind_select", "shop"])     # the phase after each step
            self.ph = "blind_select"
            self.action_table = [SimpleNamespace(action_type=ActionType.SellJoker), SimpleNamespace(action_type=ActionType.PlayHand),
                                 SimpleNamespace(action_type=ActionType.SellConsumable)]
            self.raw_state = {}

        def _phase(self):
            return self.ph

        def reset(self, **kw):
            return None, {}

        def step(self, a):
            self.ph = next(self.phases)
            return None, 0, False, False, {}
    rec = fa.Recorder(Fake())
    rec.reset()
    rec.step(0)             # sell at blind_select: counted
    rec.step(0)             # sell in the shop: not counted
    rec.step(1)             # a play
    rec.step(2)             # consumable sold in selecting_hand: counted
    assert rec.sales_outside_shop == 2
