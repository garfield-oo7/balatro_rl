"""Scripted shop baseline (scripts/scripted_shop.py, notes/decisions/shop_baseline.tsv): the joker
valuation never writes to the live game, ranks an obviously strong joker above a weak one, reads
hand-size passives from the engine; the controller only takes legal actions; arm B never takes a
masked action; arm A reproduces run07's recorded panel rows. Tests that need run07's models (git-
ignored under runs/) skip when the models are absent."""
from __future__ import annotations

import pytest  # noqa: E402

pytest.importorskip("jackdaw.engine.card", reason="needs the retired Python engine (jackdaw 42404f6/ca0c061); "
                    "rebuild recipe: notes/decisions/disk/python_engine/README.md")

import csv
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import pure_score  # noqa: E402
import scripted_shop as ss  # noqa: E402
from evaluate import make_env  # noqa: E402
from honest_view import score_bounds  # noqa: E402
from jackdaw.engine.card_factory import create_joker  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402

MODEL = ROOT / "runs" / "run07_s1" / "final.zip"
needs_model = pytest.mark.skipif(not MODEL.exists(), reason="run07_s1 model not present (runs/ is git-ignored)")


def _first(env, t):
    return next(i for i, fa in enumerate(env.action_table) if fa.action_type == t and env.action_masks()[i])


def _shop_env(seed: int = 200000):
    """An env in the Ante 1 shop, reached by playing the best lower-bound combo every hand."""
    for s in range(seed, seed + 20):
        env = make_env(honest_menu=True)
        env.reset(seed=s)
        env.step(_first(env, ActionType.SelectBlind))
        while env._phase() == "selecting_hand":  # noqa: SLF001
            _, combos = score_bounds(env.raw_state, env._phase())  # noqa: SLF001
            combo = max(combos, key=lambda t: t[1])[0]
            env.step(next(i for i, fa in enumerate(env.action_table)
                          if fa.action_type == ActionType.PlayHand and tuple(fa.card_target) == combo))
        if env._phase() == "round_eval":  # noqa: SLF001
            env.step(_first(env, ActionType.CashOut))
            assert env._phase() == "shop"  # noqa: SLF001
            return env
    raise AssertionError("no seed cleared the first blind")


def test_valuation_never_writes_to_the_live_game():
    env = _shop_env()
    raw = env.raw_state
    # random (Misprint, Bloodstone), scaling (Green Joker, Ride the Bus), hand size (Juggler, Turtle Bean)
    raw["jokers"] = [create_joker(k) for k in ("j_misprint", "j_green_joker", "j_ride_the_bus", "j_juggler", "j_turtle_bean")]
    offers = [create_joker(k) for k in ("j_bloodstone", "j_cavendish", "j_golden")]
    prev = pure_score.set_guard(True)
    try:
        with pure_score.score_guard(raw):
            val = ss.Valuation(raw, seed=1)
            values = [val.add(c) for c in offers] + [val.remove(i) for i in range(5)] + [val.swap(0, offers[1]), val.planet("Pair")]
    finally:
        pure_score.set_guard(prev)
    assert all(np.isfinite(values))
    assert pure_score.rng_mode() == "copy"             # the agent's observation mode is restored


def test_strong_joker_outvalues_weak_and_economy_joker_is_worth_zero():
    env = _shop_env()
    raw = env.raw_state
    raw["jokers"] = [create_joker("j_joker")]           # +4 mult on the board
    val = ss.Valuation(raw, seed=2)
    strong, weak, money = (val.add(create_joker(k)) for k in ("j_cavendish", "j_greedy_joker", "j_golden"))
    assert strong > weak > 0, (strong, weak)
    assert money == 0.0


def test_hand_size_passive_comes_from_the_engine():
    """Juggler (+1 hand size) changes no score directly; its value is the better 9-card hands."""
    env = _shop_env()
    raw = env.raw_state
    raw["jokers"] = [create_joker("j_joker")]
    val = ss.Valuation(raw, seed=3)
    size, _ = ss._passives(raw, create_joker("j_juggler"), add=True)
    assert size == int(raw["hand_size"]) + 1
    assert val.add(create_joker("j_juggler")) > 0


def test_valuation_is_deterministic_whatever_ran_before():
    env = _shop_env()
    raw = env.raw_state
    raw["jokers"] = [create_joker("j_misprint")]
    a = ss.Valuation(raw, seed=4).add(create_joker("j_bloodstone"))
    ss.Valuation(raw, seed=99).add(create_joker("j_misprint"))       # advance any process-wide counter
    b = ss.Valuation(raw, seed=4).add(create_joker("j_bloodstone"))
    assert a == b


def test_reserve_schedule():
    assert [ss.reserve(1, v) for v in range(4)] + [ss.reserve(2, v) for v in range(3, 8)] == [0, 4, 8, 12, 12, 16, 20, 20, 20]
    assert ss.reserve(3, 6) == ss.reserve(8, 40) == 25


@needs_model
@pytest.mark.parametrize("arm", ["C", "D"])
def test_scripted_shop_takes_only_legal_actions(arm):
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(str(MODEL), device="cpu")
    env, ctrl = make_env(honest_menu=True), ss.ShopController(arm)
    rows = [ss.play_seed(env, model, ctrl, 200000 + k) for k in range(3)]   # play_seed asserts every scripted action is legal
    assert sum(r["shop_visits"] for r in rows) > 0
    assert sum(v["decisions"] for r in rows for v in r["visits"]) > 0


@needs_model
def test_arm_b_never_takes_a_masked_action_and_masks_only_money_breaks():
    from jackdaw.engine.economy import spendable_dollars
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(str(MODEL), device="cpu")
    env = make_env(honest_menu=True)

    class Checked(ss.ShopController):
        def restrict(self, raw, phase, mask, table):
            out = super().restrict(raw, phase, mask, table)
            if phase == "shop":
                res, spend = self.reserve_now(), spendable_dollars(raw)
                for i, fa in enumerate(table):
                    t = int(fa.action_type)
                    if out[i] and t in ss.COSTED:
                        cost = int(raw[ss.COSTED[t]][fa.entity_target].cost)
                        assert cost <= 0 or spend - cost >= res
                    if out[i] and t == ss.REROLL:
                        assert not self.rerolled()
                    if mask[i] and not out[i]:
                        assert t in ss.COSTED or t == ss.REROLL
                assert out[[i for i, fa in enumerate(table) if int(fa.action_type) == ss.NEXT_ROUND]].all()
            return out

    ctrl = Checked("B")
    rows = [ss.play_seed(env, model, ctrl, 200000 + k) for k in range(5)]
    assert sum(r["masked_taken"] for r in rows) == 0


@needs_model
def test_valuing_every_offer_does_not_change_the_game():
    """Value every offered joker at every shop visit but let the model act: the game must be the
    same, step for step, as without the valuation."""
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(str(MODEL), device="cpu")

    class Watcher(ss.ShopController):
        def act(self, raw, phase, mask, table):
            if phase == "shop":
                val = self._valuation(raw)
                for c in raw.get("shop_cards") or []:
                    if ss._set(c) == "Joker":
                        val.add(c)
                for i in range(len(raw.get("jokers") or [])):
                    val.remove(i)
            return None

    for seed in (100000, 100001, 100002):
        runs = []
        for ctrl in (ss.ShopController("A"), Watcher("A")):
            events = []
            row = ss.play_seed(make_env(honest_menu=True), model, ctrl, seed, events)
            runs.append((row["blinds"], row["steps"], row["dollars_at_shops"], events))
        assert runs[0] == runs[1]


@needs_model
def test_arm_a_reproduces_run07_panel_rows():
    from reevaluate import data_dir
    path = data_dir() / "per_seed.csv"                    # the installed jackdaw's record: compare within one version
    recorded = [int(r["blinds"]) for r in csv.DictReader(open(path))
                if r["agent"] == "run07_s1" and r["mode"] == "greedy"] if path.exists() else []
    if not recorded:
        pytest.skip(f"no run07_s1 greedy rows in {path.relative_to(ROOT)} yet: reevaluate.py --agents run07_s1 first")
    res = ss.run_job(("run07_s1", "runs/run07_s1/final.zip", "A", 300, 100_000, {}))
    assert [r["blinds"] for r in res["rows"]] == recorded


def test_crossing_test_fires_only_when_the_joker_crosses_the_boss_target():
    env = _shop_env()
    raw = env.raw_state
    raw["jokers"] = [create_joker("j_joker")]
    val = ss.Valuation(raw, seed=5)
    cav = create_joker("j_cavendish")
    hands = int(raw["round_resets"]["hands"])
    before = float(np.mean(val.board(list(raw["jokers"])))) * hands
    val.add(cav)
    after = float(np.mean(val.board(list(raw["jokers"]) + [cav]))) * hands
    assert after > before
    val.target = (before + after) / 2                   # between: crosses
    assert val.crosses(cav)
    val.target = before * 0.5                           # already winning without it
    assert not val.crosses(cav)
    val.target = after * 2                              # still losing with it
    assert not val.crosses(cav)


def test_pack_pick_ignores_the_sunk_price_and_skips_jokers_worth_nothing():
    env = _shop_env()
    raw = dict(env.raw_state)
    raw["jokers"] = [create_joker("j_joker")]
    ctrl = ss.ShopController("D")
    ctrl.start(200000)
    first = lambda t: {ss.SKIP_PACK: 9}.get(t)         # noqa: E731
    raw["pack_cards"] = [create_joker("j_golden"), create_joker("j_jolly")]
    assert ctrl._decide_pack(raw, {(ss.PICK, 0): 0, (ss.PICK, 1): 1, (ss.SKIP_PACK, None): 9}, first, raw["jokers"]) == (1, "pick")
    ctrl._val = None
    raw["pack_cards"] = [create_joker("j_golden")]
    assert ctrl._decide_pack(raw, {(ss.PICK, 0): 0, (ss.SKIP_PACK, None): 9}, first, raw["jokers"]) == (9, "skip_pack")


def test_pack_estimate_needs_enough_offers_and_rises_with_their_value():
    env = _shop_env()
    raw = env.raw_state
    raw["jokers"] = [create_joker("j_joker")]
    ctrl = ss.ShopController("D")
    ctrl.start(200000)
    val = ss.Valuation(raw, seed=6)
    ctrl._seen = [create_joker("j_golden") for _ in range(ss.MIN_SEEN - 1)]
    assert ctrl._pack_estimate(val, "p_buffoon_normal_1", raw["jokers"], 4) is None
    ctrl._seen = [create_joker("j_golden") for _ in range(ss.MIN_SEEN)]
    assert ctrl._pack_estimate(val, "p_buffoon_normal_1", raw["jokers"], 4) == 0.0
    ctrl._seen = [create_joker(k) for k in ("j_golden", "j_jolly", "j_cavendish", "j_greedy_joker")]
    normal = ctrl._pack_estimate(val, "p_buffoon_normal_1", raw["jokers"], 4)
    jumbo = ctrl._pack_estimate(val, "p_buffoon_jumbo_1", raw["jokers"], 4)
    mega = ctrl._pack_estimate(val, "p_buffoon_mega_1", raw["jokers"], 4)
    assert 0 < normal < jumbo < mega


# ---------------------------------------------------------------- stage 2 (forward simulation)

def _seq(raw, val, seed=7):
    gs = val._view(list(raw["jokers"]), raw["hand_levels"], int(raw["hand_size"]), dict(raw["probabilities"]))
    return pure_score.BoardSequence(gs, val.cards, seed=seed)


def _play_hands(seq, n, rng_seed=0):
    from hand_features import structural_combos
    rng = np.random.default_rng(rng_seed)
    totals = []
    for h in range(n):
        idx = list(rng.permutation(len(seq.cards))[:8])
        totals.append(seq.play(idx, structural_combos([seq.cards[i] for i in idx]), hands_left=2).total)
    return totals


def test_forward_simulation_grows_scaling_jokers_on_the_kept_board():
    env = _shop_env()
    raw = env.raw_state
    raw["jokers"] = [create_joker("j_green_joker"), create_joker("j_hiker")]
    val = ss.Valuation(raw, seed=8, stage=2)
    with pure_score.score_guard(raw):
        seq = _seq(raw, val)
        _play_hands(seq, 9)
    green = next(j for j in seq.jokers if j.ability["name"] == "Green Joker")
    assert green.ability["mult"] == 9                                     # +1 mult per hand played
    assert sum(c.ability.get("perma_bonus", 0) for c in seq.cards) > 0    # Hiker's bonus stays on the cards
    assert sum(c.ability.get("perma_bonus", 0) for c in raw["deck"]) == 0
    assert next(j for j in raw["jokers"] if j.ability["name"] == "Green Joker").ability["mult"] == 0


def test_round_end_step_on_a_copy_leaves_the_live_game_unchanged():
    env = _shop_env()
    raw = env.raw_state
    raw["jokers"] = [create_joker(k) for k in ("j_golden", "j_egg", "j_popcorn", "j_gros_michel", "j_turtle_bean")]
    val = ss.Valuation(raw, seed=9, stage=2)
    dollars, size = raw["dollars"], raw["hand_size"]
    with pure_score.score_guard(raw):                                     # every live key, the game's rng and shop included
        seq = _seq(raw, val)
        paid = seq.end_round()
    assert paid >= 4                                                      # Golden Joker pays $4 at round end
    assert next(j for j in seq.jokers if j.ability["name"] == "Popcorn").ability["mult"] == 16
    assert seq.state["hand_size"] < size                                  # Turtle Bean decays by one
    assert raw["dollars"] == dollars and raw["hand_size"] == size


def test_stage_2_values_decaying_jokers_below_stage_1_and_pays_economy_jokers():
    env = _shop_env()
    raw = env.raw_state
    raw["jokers"] = [create_joker("j_joker")]
    one, two = ss.Valuation(raw, seed=10), ss.Valuation(raw, seed=10, stage=2)
    for key in ("j_popcorn", "j_ice_cream"):
        assert two.add(create_joker(key)) < one.add(create_joker(key)), key
    score, dollars = two.add_parts(create_joker("j_golden"))
    assert score == 0.0 and dollars >= 4 * ss.SEQ_ROUNDS
    two.exchange = 0.01
    assert two.add(create_joker("j_golden")) == pytest.approx(0.01 * dollars)


def test_stage_2_valuation_never_writes_to_the_live_game():
    env = _shop_env()
    raw = env.raw_state
    raw["jokers"] = [create_joker(k) for k in ("j_misprint", "j_ride_the_bus", "j_ice_cream", "j_juggler", "j_gros_michel")]
    offers = [create_joker(k) for k in ("j_runner", "j_bloodstone", "j_cloud_9")]     # creating a card advances the id counter
    with pure_score.score_guard(raw):
        val = ss.Valuation(raw, seed=11, stage=2)
        [val.add(c) for c in offers]
        [val.remove(i) for i in range(5)]
        val.planet("Pair")


def test_reserve_starting_at_ante_3():
    assert [ss.reserve(a, v, "late") for a, v in ((1, 0), (1, 2), (2, 5))] == [0, 0, 0]
    assert ss.reserve(3, 6, "late") == 25


@needs_model
def test_stage_2_controller_takes_only_legal_actions():
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(str(MODEL), device="cpu")
    env, ctrl = make_env(honest_menu=True), ss.ShopController("E2")
    rows = [ss.play_seed(env, model, ctrl, 200000 + k) for k in range(2)]
    assert sum(v["decisions"] for r in rows for v in r["visits"]) > 0


@needs_model
def test_a_resumed_job_gives_the_same_rows(tmp_path):
    """Checkpointing: stop a job after two seeds, restart it in a fresh process state, and the rows
    (blinds, steps, every shop event) equal an uninterrupted run."""
    job = ("run07_s1", "runs/run07_s1/final.zip", "C", 4, 200000, {})
    whole = ss.run_job(job)
    ss.run_job(("run07_s1", "runs/run07_s1/final.zip", "C", 2, 200000, {}), ckpt=str(tmp_path))
    resumed = ss.run_job(job, ckpt=str(tmp_path))
    strip = lambda rows: [{k: v for k, v in r.items() if k != "visits"} for r in rows]  # noqa: E731 (visits hold timings)
    assert strip(resumed["rows"]) == strip(whole["rows"])
    assert resumed["events"] == whole["events"]
    assert len(open(tmp_path / "run07_s1_C.jsonl").read().splitlines()) == 4


def test_c2s_has_no_economy_term_and_stage_1_swap_margin():
    assert ss.ARM_THRESHOLDS["C2s"] == ss.Thresholds(swap_margin=0.3, econ_discount=0.0)
    assert ss.ARMS["C2s"].get("stage") == 2 and not ss.ARMS["C2s"]["money"]
    env = _shop_env()
    raw = env.raw_state
    raw["jokers"] = [create_joker("j_joker")]
    ctrl = ss.ShopController("C2s", ss.THRESHOLDS_C2S)
    ctrl.start(200000)
    ctrl.visits.append(ss.VisitStats(ante=1, dollars_in=int(raw["dollars"]), reserve=0))
    ctrl._offer_vpd = {1: 0.05}                          # a run whose offers were worth 0.05 per dollar
    val = ctrl._valuation(raw)
    assert val.exchange == 0.0
    assert val.add(create_joker("j_delayed_grat")) == 0.0 and val.add(create_joker("j_golden")) == 0.0


@needs_model
def test_c2s_controller_takes_only_legal_actions():
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(str(MODEL), device="cpu")
    rows = [ss.play_seed(make_env(honest_menu=True), model, ss.ShopController("C2s", ss.THRESHOLDS_C2S), 200000 + k) for k in range(2)]
    assert sum(v["decisions"] for r in rows for v in r["visits"]) > 0


def test_controller_defaults_to_its_arms_frozen_thresholds():
    for arm, th in ss.ARM_THRESHOLDS.items():
        assert ss.ShopController(arm).th == th


def test_seed_chunks_merge_to_the_whole_job(tmp_path):
    """shop01: --chunks splits one (model, arm) job into seed ranges run in parallel; merged, the rows and events
    equal the single job's, in seed order."""
    job = ("run07_s1", "runs/run07_s1/final.zip", "C", 4, 200000, {})
    whole = ss.run_job(job)
    parts = [ss.run_job(j, ckpt=str(tmp_path), tag=t) for j, t in ss.chunk_jobs([job], 3)]
    merged = ss.merge_chunks(parts)
    assert len(merged) == 1 and merged[0]["agent"] == "run07_s1" and merged[0]["arm"] == "C"
    strip = lambda rows: [{k: v for k, v in r.items() if k != "visits"} for r in rows]  # noqa: E731
    assert strip(merged[0]["rows"]) == strip(whole["rows"])
    assert merged[0]["events"] == whole["events"]
    assert [j[3:5] for j, _ in ss.chunk_jobs([job], 3)] == [(2, 200000), (1, 200002), (1, 200003)]
