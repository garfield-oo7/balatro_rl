"""shop07 arm AO: the joker-order rule (scripts/joker_order_rule.py; notes/decisions/shop07_plan.md section 3).

Layers:
1. Pure: the surrogate S (exact), copy chains, the four keys S/P/M/R, no-op scope, the swap plan (no engine).
2. Engine scorer (jackdaw 0.2.3): S ranks hand-built boards like the engine's own score of one fixed hand; Blueprint
   and Brainstorm copy as S says; every +Mult / xMult key in the table is copyable and blueprint_compat.
3. Executor on engine states (the stored Ante 5 shop, tests/data/shop05_ante5_shop.json.gz, boards replaced): final
   order, swap count, no-ops, step cap, agent steps, NextRound re-resolved.
4. Blast radius with the shop04c_s1 model (Mac): arm A vs the null firing (swap right then left) play the same games;
   arm A with the AO code present equals the pre-shop07 arm A; truncation at the same agent step under a tiny cap.
Game seeds 797xxx only (never the panel, never the LH pilot deals 900000-900019).
"""
from __future__ import annotations

import itertools
import sys
from fractions import Fraction as F
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import raw_files as rf  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
import joker_order_rule as jor  # noqa: E402


# ------------------------------------------------------------------------------------------------ 1. pure
_sid = itertools.count(1)


def J(kind="", v=None, key=None, ed="", pinned=False, plus=None, x=None):
    """A board joker: J("plus", 15), J("x", 3), J("copy", key=jor.BLUEPRINT), J() neutral."""
    if kind == "plus":
        return jor.Joker(sid=next(_sid), key=key or "j_plus", edition=ed, pinned=pinned, kind="plus", plus=F(v))
    if kind == "x":
        return jor.Joker(sid=next(_sid), key=key or "j_x", edition=ed, pinned=pinned, kind="x", x=F(v))
    if kind == "both":
        return jor.Joker(sid=next(_sid), key=key or "j_both", edition=ed, pinned=pinned, kind="both", plus=F(plus), x=F(x))
    if kind == "copy":
        return jor.Joker(sid=next(_sid), key=key, edition=ed, pinned=pinned, kind="copy")
    return jor.Joker(sid=next(_sid), key=key or "j_neutral", edition=ed, pinned=pinned)


BP = lambda ed="": J("copy", key=jor.BLUEPRINT, ed=ed)   # noqa: E731
BS = lambda ed="": J("copy", key=jor.BRAINSTORM, ed=ed)  # noqa: E731


def S(*order):
    return jor.surrogate(list(order))


def test_numbers_are_exact_decimals():
    assert jor.num(1.5) == F(3, 2) and jor.num(1.1) == F(11, 10) and jor.num(7) == 7 and jor.num("2.25") == F(9, 4)
    for bad in (None, True, {"$f": "inf"}):
        with pytest.raises(ValueError):
            jor.num(bad)


def test_plus_before_x_scores_more():
    p, x = J("plus", 15), J("x", 3)
    assert S(p, x) == (4 + 15) * 3 == 57 and S(x, p) == 4 * 3 + 15 == 27


def test_editions_holo_before_and_polychrome_after_the_joker():
    x = J("x", 2, ed="holo")
    assert S(x) == (4 + 10) * 2
    p = J("plus", 6, ed="polychrome")
    assert S(p) == (4 + 6) * F(3, 2)
    n = J(ed="polychrome")                          # a neutral Polychrome joker still multiplies at its slot
    assert S(J("plus", 10), n) == 14 * F(3, 2) and S(n, J("plus", 10)) == 4 * F(3, 2) + 10


def test_both_adds_then_multiplies():
    assert S(J("both", plus=5, x=2)) == (4 + 5) * 2


def test_blueprint_copies_its_right_neighbour_at_its_own_position():
    p, x = J("plus", 10), J("x", 3)
    assert S(p, BP(), x) == (4 + 10) * 3 * 3
    assert S(BP(), p, x) == (4 + 10 + 10) * 3
    assert S(p, x, BP()) == (4 + 10) * 3            # rightmost copies nothing


def test_brainstorm_copies_the_leftmost_and_not_itself():
    p, x = J("plus", 10), J("x", 3)
    assert S(x, p, BS()) == (4 * 3 + 10) * 3        # copies the leftmost x3 at its own (last) slot
    assert S(BS(), p, x) == (4 + 10) * 3            # leftmost Brainstorm copies itself: nothing


def test_copy_of_a_neutral_joker_copies_nothing():
    assert S(J("plus", 10), BP(), J()) == 14


def test_chains_resolve_and_loops_copy_nothing():
    x = J("x", 3)
    assert S(BP(), BP(), x) == 4 * 3 * 3 * 3        # Blueprint -> Blueprint -> x3: both copy the x3
    assert S(x, J("plus", 5), BP(), BS()) == ((4 * 3) + 5) * 3 * 3    # Blueprint -> Brainstorm -> leftmost x3
    b1, b2 = BP(), BS()
    assert S(b1, b2, J("plus", 5)) == 4 + 5         # Blueprint(0) -> Brainstorm -> leftmost = Blueprint(0): a loop
    assert jor.copy_target([b1, b2, J("plus", 5)], 0) is None and jor.copy_target([b1, b2, J("plus", 5)], 1) is None


def test_copy_jokers_own_editions_apply_at_their_slot():
    p = J("plus", 10)
    assert S(BP(ed="holo"), p) == (4 + 10 + 10 + 10)
    assert S(p, BP(ed="polychrome")) == 14 * F(3, 2)


def test_plan_q2_example_brainstorm_layout_by_score():
    """Plan section 10 Q2: two +15 and an x3 with Brainstorm, base mult 4: 147 (Brainstorm copies a +15) beats 126
    (x3 leftmost); the search takes the best layout (option B)."""
    a, b, x, bs = J("plus", 15), J("plus", 15), J("x", 3), BS()
    assert S(a, bs, b, x) == (4 + 15 + 15 + 15) * 3 == 147
    assert S(x, a, b, bs) == ((4 * 3) + 30) * 3 == 126
    ch = jor.target([x, a, b, bs])
    assert ch.s_after == 147


def test_sol_r1_counterexamples_have_a_total_choice():
    """Sol plan r1.1's boards: [Blueprint, neutral, xMult], [neutral, Brainstorm, xMult], [neutral, Brainstorm]."""
    n, x = J(), J("x", 3)
    board = [BP(), n, x]
    ch = jor.target(board)
    order = [board[i] for i in ch.perm]
    assert ch.s_after == 4 * 3 * 3 and jor.copy_targets(order).endswith("->j_x")      # the Blueprint copies the x3
    assert ch.perm == (0, 2, 1)                      # 36 two ways, one move each; R picks (0, 2, 1)
    ch = jor.target([J(), BS(), J("x", 3)])
    assert ch.s_after == 4 * 3 * 3
    ch = jor.target([J(), BS()])
    assert ch.perm == (0, 1) and ch.moves == 0      # nothing to gain: stays put (key M)


def test_key_p_moves_polychrome_left_only_among_equal_scores():
    a, b = J("x", 2), J("x", 2, ed="polychrome")
    ch = jor.target([a, b])
    assert ch.perm == (1, 0) and ch.s_after == ch.s_before   # pure xMult: free move of the Polychrome to the front
    p, poly_x = J("plus", 15), J("x", 3, ed="polychrome")
    ch = jor.target([poly_x, p])
    assert ch.perm == (1, 0)                         # score first: the +15 goes left even though P prefers 0
    assert ch.s_after == (4 + 15) * 3 * F(3, 2)


def test_copy_jokers_are_excluded_from_p():
    assert jor.poly_positions([BP(ed="polychrome"), J(ed="polychrome")]) == 1


def test_key_m_fewest_moves_and_r_last():
    a, b, c = J("plus", 4), J("plus", 4), J("x", 2)
    ch = jor.target([c, a, b])                       # both +4s must pass the x2: [a, b, c] (2 moves) beats [b, a, c] (3)
    assert ch.perm == (1, 2, 0) and ch.moves == 2
    ch = jor.target([J(), J(), J()])
    assert ch.perm == (0, 1, 2) and ch.moves == 0


def test_already_best_board_gets_no_swaps():
    b = [J("plus", 4), J(), J("x", 2), J("x", 3)]
    ch = jor.target(b)
    assert ch.perm == (0, 1, 2, 3) and jor.swap_plan(ch.perm) == []


def test_duplicate_keys_are_tracked_by_instance():
    a, b = J("plus", 4, key="j_joker"), J("plus", 8, key="j_joker")
    x = J("x", 2, key="j_cavendish")
    ch = jor.target([x, a, b])
    assert ch.perm == (1, 2, 0)                      # equal S for a/b orders; M picks the fewest moves


@pytest.mark.parametrize("n", [2, 3, 4, 5, 6])
def test_swap_plan_reaches_every_permutation_in_kendall_moves(n):
    for perm in itertools.permutations(range(n)):
        plan = jor.swap_plan(perm)
        assert len(plan) == jor.kendall(perm) <= n * (n - 1) // 2
        cur = list(range(n))
        for i in plan:
            assert i >= 1
            cur[i - 1], cur[i] = cur[i], cur[i - 1]
        assert tuple(cur) == perm


def test_target_is_total_and_deterministic_with_ties():
    board = [J("x", 2), J("plus", 4), J("x", 2), J("plus", 4), J(), J(ed="polychrome")]
    a, b = jor.target(board), jor.target(list(board))
    assert a.perm == b.perm and a.n_max >= 2


@pytest.mark.parametrize("keys,reason", [
    ([], "lt2"), (["j_plus"], "lt2"), (["j_plus"] * 7, "gt6"), (["j_plus", jor.DAGGER], "dagger"),
    (["j_plus", jor.BASEBALL], "baseball"), (["j_plus"] * 6, ""), ([jor.DAGGER, jor.BASEBALL], "dagger")])
def test_noop_scope(keys, reason):
    assert jor.noop_reason([J("plus", 1, key=k) for k in keys]) == reason


def test_pinned_is_a_noop_before_dagger():
    assert jor.noop_reason([J("plus", 1, pinned=True), J("plus", 1, key=jor.DAGGER)]) == "pinned"


def test_gt6_checked_before_pinned():
    assert jor.noop_reason([J("plus", 1, pinned=True)] * 7) == "gt6"


def test_six_jokers_search_is_quick():
    import time
    board = [J("plus", 4), BP(), J("x", 2, ed="holo"), BS(), J("x", 3), J("plus", 9, ed="polychrome")]
    t0 = time.perf_counter()
    jor.target(board)
    assert time.perf_counter() - t0 < 2.0


def test_classify_reads_values_and_defaults_unreadable():
    ctx = jor.Ctx(n_jokers=3)
    known = [k for k, (c, _) in jor.VALUES.items() if c in ("plus", "x")]
    assert known, "the value table is empty"
    k = known[0]
    j = jor.classify({"center": k, "sort_id": 5, "edition": None, "stickers": {"pinned": False}, "ability": {}}, ctx)
    assert j.unreadable and (j.plus == jor.DEFAULT["plus"] if j.kind == "plus" else j.x == jor.DEFAULT["x"])
    j = jor.classify({"center": "j_not_a_mult_joker", "sort_id": 6, "edition": {"type": "polychrome"},
                      "stickers": {"pinned": True}, "ability": {}}, ctx)
    assert j.kind == "" and j.edition == "polychrome" and j.pinned and not j.unreadable
    j = jor.classify({"center": jor.BLUEPRINT, "sort_id": 7, "edition": None, "stickers": None, "ability": {}}, ctx)
    assert j.kind == "copy"


def test_tracker_counts_and_logs():
    t = jor.Tracker()
    t.add(jor.Firing(reason="dagger", row={"seed": 1, "unreadable": 0}))
    t.add(jor.Firing(swaps=3, changed=True, row={"seed": 1, "unreadable": 1}))
    f = t.row_fields()
    assert f["ao_firings"] == 2 and f["ao_swaps"] == 3 and f["ao_changing_firings"] == 1 and f["ao_noop_dagger"] == 1
    assert f["ao_unreadable"] == 1 and len(t.firings) == 2 and set(t.firings[0]) == set(jor.FIRING_COLUMNS)


def test_config_names_the_owner_answers_and_the_table_hash():
    c = jor.config()
    assert c["owner"] == {"Q1": "both", "Q2": "B", "Q3": "score first"} and len(c["values_sha256"]) == 64
    assert c["antes"] == [3, 4, 5, 6, 7, 8] and c["max_jokers"] == 6


# ------------------------------------------------------------------------------------------------ 3. executor
@pytest.fixture(scope="module")
def eng():
    pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")
    import test_rs_support as S
    return S


def board_snap(S, spec, pinned=(), ante=5):
    """The stored Ante 5 shop with its joker area replaced by real cards of `spec` [(key, edition or None)], in order,
    each made by `debug_add` (distinct sort ids); `pinned` indices get the pinned sticker."""
    import copy
    import json

    import test_shop06_af as t6
    base = t6.base_shop(ante=ante)
    g = S.game_from_snap(copy.deepcopy(base))
    for key, ed in spec:
        g.debug_add(key, edition=ed) if ed else g.debug_add(key)
    jokers = json.loads(g._g.view("jokers"))  # noqa: SLF001
    snap = copy.deepcopy(base)
    snap["areas"]["jokers"] = [copy.deepcopy(c) for c in jokers[len(jokers) - len(spec):]] if spec else []
    for i in pinned:
        snap["areas"]["jokers"][i]["stickers"]["pinned"] = True
    snap["sim"]["next_sort_id"] = g.to_dict()["sim"]["next_sort_id"]     # past the added cards' ids
    return snap


def installed(S, snap, seed=797001):
    import test_shop06_af as t6
    from balatro_wrappers import RunWrapper, make_base_env
    rw = RunWrapper(make_base_env())
    env = t6.Install(rw, snap, S)
    env.reset(seed=seed)
    return env, rw


def keys_now(rw):
    import rust_shop_state as rs3
    return [c["center"] for c in rs3.snapshot_of(rw.cache).d["areas"]["jokers"]]


def run_fire(S, spec, **kw):
    env, rw = installed(S, board_snap(S, spec, **kw))
    cap0, agent0 = rw.env._inner._max_steps, rw._agent_steps  # noqa: SLF001
    import rust_shop_state as rs3
    d = rs3.snapshot_of(rw.cache).d
    board = [jor.classify(c, jor.board_ctx(d)) for c in d["areas"]["jokers"]]
    rec = jor.fire(env, rw, 797001, 0, 1)
    assert rw._agent_steps == agent0 and not rw.scripted                         # noqa: SLF001
    assert rw.env._inner._max_steps == cap0 + rec.swaps                         # noqa: SLF001
    assert rw._phase() == "shop"                                                # noqa: SLF001
    return rec, board, keys_now(rw)


CAV, GROS, JOKER, BANNER = "j_cavendish", "j_gros_michel", "j_joker", "j_banner"


def test_engine_fire_sorts_plus_before_x_in_kendall_swaps(eng):
    rec, board, after = run_fire(eng, [(CAV, None), (GROS, None), (JOKER, None)])
    assert after == [GROS, JOKER, CAV] and rec.swaps == 2 and rec.changed and rec.reason == ""
    assert rec.row["sids_after"].split() == [str(board[i].sid) for i in (1, 2, 0)]


@pytest.mark.parametrize("spec,reason", [
    ([], "lt2"), ([(CAV, None)], "lt2"), ([(CAV, None), ("j_ceremonial", None)], "dagger"),
    ([(CAV, None), (GROS, None), ("j_baseball", None)], "baseball")])
def test_engine_noops_leave_the_board(eng, spec, reason):
    rec, board, after = run_fire(eng, spec)
    assert rec.reason == reason and rec.swaps == 0 and not rec.changed and after == [k for k, _ in spec]


def test_engine_pinned_is_a_noop(eng):
    rec, board, after = run_fire(eng, [(CAV, None), (GROS, None)], pinned=(0,))
    assert rec.reason == "pinned" and rec.swaps == 0 and after == [CAV, GROS]


def test_engine_seven_jokers_is_a_noop(eng):
    spec = [(CAV, None)] + [(BANNER, None)] * 5 + [(GROS, "negative")]
    rec, board, after = run_fire(eng, spec)
    assert rec.reason == "gt6" and rec.swaps == 0


def test_engine_already_best_gets_no_swaps(eng):
    rec, board, after = run_fire(eng, [(GROS, None), (BANNER, None), (CAV, None)])
    assert rec.swaps == 0 and not rec.changed and after == [GROS, BANNER, CAV]


def test_engine_duplicates_follow_instances(eng):
    rec, board, after = run_fire(eng, [(CAV, None), (JOKER, None), (JOKER, None)])
    assert after == [JOKER, JOKER, CAV] and rec.swaps == 2
    assert rec.row["sids_after"].split() == [str(board[1].sid), str(board[2].sid), str(board[0].sid)]


def test_engine_five_and_six_jokers_reach_the_target(eng):
    for spec in ([(CAV, "polychrome"), (BANNER, None), ("j_blueprint", None), (JOKER, "holo"), (GROS, None)],
                 [(CAV, None), (BANNER, None), ("j_brainstorm", None), (JOKER, None), (GROS, None), ("j_cavendish", "polychrome")]):
        rec, board, after = run_fire(eng, spec)
        ch = jor.target(board)
        assert after == [board[i].key for i in ch.perm] and rec.swaps == ch.moves
        assert F(rec.row["s_after"]) == ch.s_after >= F(rec.row["s_before"])


def test_engine_null_firing_restores_the_board(eng):
    env, rw = installed(eng, board_snap(eng, [(CAV, None), (GROS, None)]))
    h0 = rw.cache.game.state_hash()
    rec = jor.fire(env, rw, 797001, 0, 1, null=True)
    assert rec.swaps == 2 and not rec.changed and keys_now(rw) == [CAV, GROS]
    assert rw.cache.game.state_hash() == h0


def test_engine_play_seed_fires_once_per_exit_and_leaves_by_next_round(eng):
    import rust_scripted_shop as rss
    import test_shop06_af as t6
    from balatro_wrappers import RunWrapper, make_base_env
    snap = board_snap(eng, [(CAV, None), (GROS, None), (JOKER, None)])
    rw = RunWrapper(make_base_env())
    env = t6.Install(rw, snap, eng)
    ev, trace = [], []
    row = rss.play_seed(env, t6.PrefModel(rw), rss.ShopController("AO"), 797001, ev, trace=trace)
    first = row["ao_log"][0]
    assert first["ante"] == 5 and first["swaps"] == 2 and [b.split("/")[0] for b in first["board_after"].split()] == [GROS, JOKER, CAV]
    assert row["ao_log"].count(first) == 1 and row["ao_firings"] == len(row["ao_log"])
    assert ev[0]["action"] == "NextRound" and ev[0]["rule"] == ""               # the agent's own exit, no rule events
    assert [t[0] for t in trace[:3]] == [0, 1, 2]                               # two rule swaps (steps 0, 1), then NextRound
    assert row["engine_steps"] == row["steps"] == row["agent_steps"] + row["rule_swaps"]
    assert row["rule_swaps"] == row["ao_swaps"] and row["masked_taken"] == 0


def test_engine_arm_a_does_not_fire_and_has_no_new_fields(eng):
    import rust_scripted_shop as rss
    import test_shop06_af as t6
    from balatro_wrappers import RunWrapper, make_base_env
    snap = board_snap(eng, [(CAV, None), (GROS, None), (JOKER, None)])
    rw = RunWrapper(make_base_env())
    row = rss.play_seed(t6.Install(rw, snap, eng), t6.PrefModel(rw), rss.ShopController("A"), 797001)
    assert not [k for k in row if k.startswith("ao_") or k in ("engine_steps", "rule_swaps", "agent_steps")]


def test_engine_cap_restored_after_an_exception(eng, monkeypatch):
    import rust_scripted_shop as rss
    import test_shop06_af as t6
    from balatro_wrappers import RunWrapper, make_base_env
    rw = RunWrapper(make_base_env())
    env = t6.Install(rw, board_snap(eng, [(CAV, None), (GROS, None)]), eng)
    cap = rw.env._inner._max_steps  # noqa: SLF001

    def boom(env_, rw_, *a, **k):
        rw_.env._inner._max_steps += 5  # noqa: SLF001
        raise RuntimeError("boom")
    monkeypatch.setattr(jor, "fire", boom)
    with pytest.raises(RuntimeError):
        rss.play_seed(env, t6.PrefModel(rw), rss.ShopController("AO"), 797001)
    assert rw.env._inner._max_steps == cap  # noqa: SLF001


# ------------------------------------------------------------------------------------------------ 4. blast radius
MODEL = ROOT / "runs" / "jackdaw_0.2.3+scoreapi.597d581" / "shop04c_s1" / "final.zip"
DEALS = list(range(797011, 797017))


@pytest.fixture(scope="module")
def trained():
    pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")
    if not MODEL.exists():
        pytest.skip("no shop04c_s1 model in runs/")
    import rust_shop_panel as panel
    from sb3_contrib import MaskablePPO
    return MaskablePPO.load(str(MODEL), device="cpu"), panel.agent_row("shop04c_s1")[1]


def stack(flags, **kw):
    import rust_shop_panel as panel
    from blind_recorder import BlindRecorder
    from crash_capture import CrashCaptureWrapper
    from evaluate import make_env
    rec = BlindRecorder(CrashCaptureWrapper(make_env(**{**flags, **kw}), source="test_shop07_ao"))
    return panel.HandEventWrapper(rec), rec


def play(trained, arm, seed, null=False, **kw):
    import rust_scripted_shop as rss
    model, flags = trained
    env, rec = stack(flags, **kw)
    ev, trace = [], []
    row = rss.play_seed(env, model, rss.ShopController(arm), seed, ev, trace=trace, ao_null=null)
    return row, ev, trace, rec.streams(), env


STEP_COLS = ("entry_step", "end_step", "step", "steps")


def strip(rows):
    return [{k: v for k, v in r.items() if k not in STEP_COLS} for r in rows]


def test_null_firings_play_the_same_games_as_arm_a(trained):
    """Advisor (build) item 1: swaps cost no randomness, no cap and no agent steps, and leave every wrapper and the
    controller's bookkeeping unchanged: the null firing (right then left at every exit in scope) gives arm A's game."""
    fired = 0
    for seed in DEALS:
        a, ev_a, tr_a, st_a, _ = play(trained, "A", seed)
        n, ev_n, tr_n, st_n, _ = play(trained, "A", seed, null=True)
        assert {k: v for k, v in n.items() if k in a and k != "steps"} == {k: v for k, v in a.items() if k != "steps"}
        assert n["steps"] == a["steps"] + n["rule_swaps"] and n["agent_steps"] == a["steps"]
        assert n["rule_swaps"] == 2 * (n["ao_firings"] - n["ao_noop_lt2"])
        assert [x[1:] for x in tr_n if x[0] is not None] == [x[1:] for x in tr_a]   # same actions, same states
        assert ev_n == ev_a
        for k in ("blinds", "hands", "game_end"):
            assert strip(st_n[k]) == strip(st_a[k]), k
        fired += n["rule_swaps"]
    assert fired > 0, "no null firing happened on these deals"


def test_truncation_at_the_same_agent_step_under_a_small_cap(trained):
    hits = 0
    for seed in DEALS:
        a, *_ = play(trained, "A", seed, max_steps=80)
        n, *_ = play(trained, "A", seed, null=True, max_steps=80)
        assert n["agent_steps"] == a["steps"] and n["blinds"] == a["blinds"]
        hits += int(a["steps"] == 80 and n["rule_swaps"] > 0)
    assert hits > 0, "no deal truncated after a firing; widen DEALS"


# ------------------------------------------------------------------------------------------------ 2. engine scorer
def centers():
    import glob
    import json

    import jackdaw
    p = glob.glob(str(Path(jackdaw.__file__).parent / "**" / "centers.json"), recursive=True)[0]
    return json.load(open(p))


def test_engine_table_keys_are_real_copyable_jokers(eng):
    c = centers()
    jokers = {k for k, v in c.items() if v.get("set") == "Joker"}
    assert len(jokers) == 150
    assert set(jor.VALUES) <= jokers and {jor.BLUEPRINT, jor.BRAINSTORM, jor.DAGGER, jor.BASEBALL} <= jokers
    kinds = [k for k, _ in jor.VALUES.values()]
    assert kinds.count("plus") == 23 and kinds.count("x") == 28
    assert all(c[k]["blueprint_compat"] for k in jor.VALUES), "a +Mult / xMult key the copy jokers would not copy"


def round_game(seed=797101):
    from balatro_wrappers import RunWrapper, make_base_env
    rw = RunWrapper(make_base_env())
    rw.reset(seed=seed)
    a = next(i for i, fa in enumerate(rw.action_table) if int(fa.action_type) == 2)   # SelectBlind
    rw.step(a)
    assert rw._phase() == "selecting_hand"  # noqa: SLF001
    return rw.cache.game


def engine_board(g0, spec, edit=None):
    """A clone of round game `g0` with jokers `spec` [(key, edition)] added left to right; `edit(d)` may change the
    snapshot (then the game is rebuilt from it)."""
    import rust_score as rs
    g = g0.clone()
    for key, ed in spec:
        g.debug_add(key, edition=ed) if ed else g.debug_add(key)
    if edit is not None:
        d = rs.game_to_dict(g)
        edit(d)
        g = rs.game_from_dict(d)
    return g


def s_of(g, base):
    import rust_score as rs
    d = rs.game_to_dict(g)
    ctx = jor.board_ctx(d)
    return jor.surrogate([jor.classify(c, ctx) for c in d["areas"]["jokers"]], base=F(base))


SETS = [
    [("j_joker", None), ("j_gros_michel", None), ("j_cavendish", None)],
    [("j_joker", "holo"), ("j_cavendish", "polychrome"), ("j_banner", None), ("j_blueprint", None)],
    [("j_abstract", None), ("j_brainstorm", None), ("j_cavendish", None), ("j_gros_michel", "polychrome")],
    [("j_blueprint", None), ("j_brainstorm", None), ("j_joker", None), ("j_cavendish", "holo")],
    [("j_brainstorm", "polychrome"), ("j_blueprint", "holo"), ("j_gros_michel", None), ("j_cavendish", None)],
    [("j_swashbuckler", None), ("j_stencil", None), ("j_abstract", "holo"), ("j_blueprint", None), ("j_joker", None)],
    [("j_gros_michel", None), ("j_brainstorm", None), ("j_gros_michel", None), ("j_cavendish", None)],   # plan Q2 board
]


@pytest.mark.parametrize("k", range(len(SETS)))
def test_engine_mult_equals_s_for_every_order(eng, k):
    """On a one-card High Card (base mult 1, the card adds none) the engine's final mult equals S, started at 1, for
    every ordering of hand-built boards with copies and editions (so S also ranks them as the engine does)."""
    g0 = round_game()
    base = g0.preview_play((0,)).mult
    assert base == 1
    for perm in itertools.permutations(SETS[k]):
        g = engine_board(g0, list(perm))
        assert F(repr(g.preview_play((0,)).mult)) == s_of(g, base), perm


HANDS = {"four_aces": ["H_A", "S_A", "D_A", "C_A", "H_K"], "straight_flush": ["H_9", "H_T", "H_J", "H_Q", "H_K"],
         "pair": ["H_A", "S_A"], "clubs_pair": ["C_A", "D_A"], "two_pair": ["H_A", "S_A", "H_K", "S_K", "H_2"],
         "last_hand": ["H_A", "S_A", "D_A", "C_A", "H_K"]}
SETUP = {"last_hand": (("money", 40), ("hands", 1), ("discards", 0))}   # Acrobat, Mystic Summit, Bootstraps
SET_FIELD = {"f(mult)": ("mult", 7), "f(x_mult)": ("x_mult", 2.5)}


def certify(key):
    """The engine's final mult vs S (started at the jokerless mult, from each board's own snapshot) for `key` alone,
    with a Blueprint on its left, and leftmost with a Brainstorm on its right, on each crafted hand where `key`
    changes the mult. Returns [(hand, engine effect, reader value)]; asserts the three boards' equality."""
    import rust_score as rs
    kind, reader = jor.VALUES[key]
    field = SET_FIELD.get(getattr(reader, "__name__", ""))

    def edit(d):
        if field:
            for c in d["areas"]["jokers"]:
                if c["center"] == key:
                    c["ability"][field[0]] = field[1]
    out = []
    for name, cards in HANDS.items():
        g0 = round_game()
        for fld, v in SETUP.get(name, ()):
            g0.debug_set(**{fld: v})
        sids = [g0.debug_add(c) for c in cards]
        hand = [int(c["sort_id"]) for c in rs.game_to_dict(g0)["areas"]["hand"]]
        combo = tuple(hand.index(s) for s in sids)
        m0 = F(repr(g0.preview_play(combo).mult))
        g1 = engine_board(g0, [(key, None)], edit)
        m1 = F(repr(g1.preview_play(combo).mult))
        if m1 == m0:
            continue
        for spec in ([(key, None)], [("j_blueprint", None), (key, None)], [(key, None), ("j_brainstorm", None)]):
            g = engine_board(g0, spec, edit)
            m = F(repr(g.preview_play(combo).mult))
            if key not in VALUE_EXEMPT:
                assert m == s_of(g, m0), (key, name, [k for k, _ in spec], m0, m, s_of(g, m0))
        d1 = rs.game_to_dict(g1)
        j = jor.classify(d1["areas"]["jokers"][0], jor.board_ctx(d1))
        out.append((name, m1 - m0 if kind == "plus" else m1 / m0, j.plus if kind == "plus" else j.x))
    return out


VALUE_EXEMPT = {"j_misprint": "a random roll per joker and per copy; S uses the mean of the roll"}


@pytest.mark.parametrize("key", sorted(jor.VALUES))
def test_engine_copies_and_reader_per_key(eng, key):
    got = certify(key)
    if not got:
        pytest.skip(f"{key}: no crafted hand triggers it (reader from the source table only)")


def test_engine_plan_q2_layout_choice(eng):
    """Plan section 10 Q2 with the engine (base mult 1 on a one-card High Card): Brainstorm copying a +15 beats the
    x3-leftmost layout, and the search picks a layout the engine scores as its best of all 24."""
    import rust_score as rs
    g0 = round_game()
    spec = [("j_cavendish", None), ("j_gros_michel", None), ("j_gros_michel", None), ("j_brainstorm", None)]
    by_engine = {}
    for perm in itertools.permutations(range(4)):
        g = engine_board(g0, [spec[i] for i in perm])
        by_engine[perm] = F(repr(g.preview_play((0,)).mult))
    assert by_engine[(1, 3, 2, 0)] == (1 + 15 + 15 + 15) * 3 and by_engine[(0, 1, 2, 3)] == (3 + 30) * 3
    d = rs.game_to_dict(engine_board(g0, spec))
    board = [jor.classify(c, jor.board_ctx(d)) for c in d["areas"]["jokers"]]
    assert by_engine[jor.target(board).perm] == max(by_engine.values())


# ------------------------------------------------------------------------------------------------ 5. check script
def test_check_script_paths_on_real_games(trained, tmp_path):
    """shop07_check on two non-panel deals per arm, the one real job copied under the three copies' names: same (A vs
    A), validity and exposure (AO) and readout-ao run; the exact copy set is enforced (Sol code r1.2): a missing,
    duplicate or other-arm job fails every command; an incomplete panel fails validity."""
    import copy
    import json
    from argparse import Namespace as NS
    from dataclasses import asdict

    import rust_scripted_shop as rss
    import rust_shop_panel as panel
    import shop07_check as chk
    th = asdict(rss.THRESHOLDS)
    one = {arm: panel.merge_chunks([panel.run_job(("shop04c_s1", arm, 2, 797013, th))])[0] for arm in ("A", "AO")}

    def write(name, js):
        p = tmp_path / f"{name}.json"
        json.dump({"thresholds": th, "seed_offset": 797013, "n": 2, "results": js}, open(p, "w"))
        return str(p)

    def as_copies(job, agents=chk.COPIES):
        return [{**copy.deepcopy(job), "agent": a} for a in agents]
    A, AO = write("A", as_copies(one["A"])), write("AO", as_copies(one["AO"]))
    assert chk.cmd_same(NS(results=A, other=A)) == 0
    assert chk.cmd_validity(NS(results=AO, arm="AO", seeds=2, seed_offset=797013, control=None)) == 0
    assert chk.cmd_validity(NS(results=AO, arm="AO", seeds=3, seed_offset=797013, control=None)) == 1   # a missing deal
    assert chk.cmd_exposure(NS(results=AO)) == 2                                                     # 2 games < 30
    assert chk.cmd_readout_ao(NS(results=AO, control=A, out=str(tmp_path / "r.txt"))) == 0
    assert "AO minus A" in (tmp_path / "r.txt").read_text()
    bad = {"missing": as_copies(one["AO"], chk.COPIES[:2]),
           "duplicate": as_copies(one["AO"], (*chk.COPIES[:2], chk.COPIES[0])),
           "unknown": as_copies(one["AO"], (*chk.COPIES[:2], "shop04c_s9")),
           "mixed": as_copies(one["AO"], chk.COPIES[:2]) + [{**copy.deepcopy(one["A"]), "agent": chk.COPIES[2]}],
           "extra": as_copies(one["AO"]) + [{**copy.deepcopy(one["A"]), "agent": chk.COPIES[0]}]}
    for name, js in bad.items():
        p = write(name, js)
        assert chk.copy_set(json.load(open(p)), "AO")[1], name
        assert chk.cmd_validity(NS(results=p, arm="AO", seeds=2, seed_offset=797013, control=None)) == 1, name
        assert chk.cmd_exposure(NS(results=p)) == 1, name
        assert chk.cmd_readout_ao(NS(results=p, control=A, out=None)) == 1, name
    assert chk.cmd_readout_ao(NS(results=AO, control=write("ctl", as_copies(one["A"], chk.COPIES[:2])), out=None)) == 1
    assert chk.cmd_g0(NS(results=write("g0bad", as_copies(one["A"], chk.COPIES[:2])), baseline=str(tmp_path))) == 1


def test_g0_gates_only_the_approved_comparisons(trained, tmp_path, capsys):
    """Sol freeze r1.1: G0 fails on runs.csv blinds/outcome/steps/wins per deal (every copy) and on copy 1's six G1 files;
    a difference only in copies 2-3's other files is a DIAG line and G0 still passes."""
    import copy
    import csv
    import json
    from argparse import Namespace as NS
    from dataclasses import asdict

    import rust_scripted_shop as rss
    import rust_shop_panel as panel
    import shop07_check as chk
    th = asdict(rss.THRESHOLDS)
    job = panel.merge_chunks([panel.run_job(("shop04c_s1", "A", 2, 797013, th))])[0]
    js = [{**copy.deepcopy(job), "agent": a} for a in chk.COPIES]
    res = tmp_path / "g0.json"
    json.dump({"thresholds": th, "seed_offset": 797013, "n": 2, "results": js}, open(res, "w"))
    base = tmp_path / "base"
    for j in js:
        panel.record([j], th, "G0", out=base, ownshop=chk.G0_FILES[j["agent"]][0])
    folder = {a: base / "shop_baseline" / f"{a}{chk.G0_FILES[a][0]}" for a in chk.COPIES}
    g0 = NS(results=str(res), baseline=str(base / "shop_baseline"))
    assert chk.cmd_g0(g0) == 0

    def edit(path, col, new):                            # recorded files are .csv.gz (data_csv_gz)
        rows = list(csv.DictReader(rf.open_text(path)))
        old = rows[0][col]
        rows[0][col] = new
        rf.write_csv_gz(path.with_name(path.name + ".gz"), rows)
        return old
    capsys.readouterr()
    old = edit(folder["shop04c_s2"] / "events.csv", "key", "j_not_a_joker")              # non-gating trace file
    assert chk.cmd_g0(g0) == 0
    out = capsys.readouterr().out
    assert "DIAG (not gating)" in out and "G0: PASS" in out
    edit(folder["shop04c_s2"] / "events.csv", "key", old)
    old = edit(folder["shop04c_s3"] / "runs.csv", "steps", "999999")                       # gating column, copy 3
    assert chk.cmd_g0(g0) == 1
    edit(folder["shop04c_s3"] / "runs.csv", "steps", old)
    edit(folder["shop04c_s1"] / "hands.csv", "mult", "-1")                                  # copy 1's G1 file
    assert chk.cmd_g0(g0) == 1
