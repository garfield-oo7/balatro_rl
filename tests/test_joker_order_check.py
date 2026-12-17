"""Unit 6.4 (`notes/decisions/upstream/jackdaw_130/adapter_design.md` sections 3 and 5): the joker-order check
(`scripts/joker_order_check.py`), its `joker_order` stream, its readout, and the Ceremonial Dagger count.

- T3 on/off: the same driver deals through run_job's reader stack (`rust_shop_panel.reader_stack`) with the check on
  and off give identical game rows, streams (all but `joker_order`), mechanics rows, hand events, per-step
  `(step, action, state_hash)` traces, final `wrapper_state_json()` and `np_rng_state`. Prints the time the check adds.
- T5 self-check: every recorded hand lands on the live post-step hash, total and phase; one row per `hands` row, at
  its step; `agent_beat` agrees with the `blinds` stream.
- T4 shortcut: on every corpus hand with 2 to 6 jokers (driver games and `_jo_board` boards) the shortcut and the full
  search give equal best_total, agent_best, agent_beat and best_beat, and full-search orders with the same sensitive
  relative order score the same. Prints the per-hand cost of each method. Beyond the design: the same comparison on
  a 7-joker and an 8-joker board, and the recorder with FULL_MAX 1 (the shortcut on live games).
- T8: a Dagger's right neighbour counts 1, a rightmost Dagger 0; a sold Foil joker's hand event edition is `foil`.
- Readout: the headline joins rescues to lost blinds; a self-check mismatch refuses the summary; old outputs read.
Deals 1098600-1098649: outside every panel and v3 block.
"""
from __future__ import annotations

import ast
import json
import time
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path

import pytest

import unit6_support as u

pytest.importorskip("balatro_native")

import balatro_native as bn  # noqa: E402
import joker_order_check as joc  # noqa: E402
import native_eval as ne  # noqa: E402

T3_DEALS = range(1098600, 1098616)
T4_DEALS = range(1098616, 1098630)
BOARD_DEALS = (1098630, 1098631, 1098632)
DAGGER_DEAL, FOIL_DEAL, OFF_DEAL, WIN_DEAL = 1098640, 1098641, 1098642, 1098643
PLAYS_PER_BOARD = 6
ROOT = Path(__file__).resolve().parents[1]


# ------------------------------------------------------------------------------------------------- T3, T5 games
def play_games(deals, check: bool, full_max: int = joc.FULL_MAX) -> dict:
    """Driver games through run_job's reader stack on the native face, the check on or off."""
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    face = ne.make_env(**u.scoring_flags())
    env, rec, mech, jo = rsp.reader_stack(face, "test_joker_order_check", "V3", joker_order=check)
    if jo is not None:
        jo.full_max = full_max
    ctrl = rss.ShopController("V3", rss.Thresholds(**asdict(rss.THRESHOLDS)), agent="unit6_driver")
    model, games = u.driver(), []
    t0 = time.perf_counter()
    for deal in deals:
        env.events, trace, ev = [], [], []
        row = rss.play_seed(env, model, ctrl, deal, ev, trace=trace)
        games.append({"deal": deal, "row": json.dumps(row, sort_keys=True), "events": ev, "trace": trace,
                      "streams": rec.streams(), "mech": mech.game_row(deal), "hand_events": list(env.events),
                      "wrapper_state": face.native.wrapper_state_json(), "rng": face.native.np_rng_state,
                      "joker_order": [] if jo is None else list(jo.rows)})
    return {"games": games, "seconds": time.perf_counter() - t0, "replay": 0.0 if jo is None else jo.seconds}


@pytest.fixture(scope="module")
def on_off():
    """The T3 deals four times: on, off, on, off. The first on and off passes are compared; each mode's time is the
    better of its two passes (warm-up stays out of either baseline)."""
    runs = [play_games(T3_DEALS, check) for check in (True, False, True, False)]
    return {"on": runs[0], "off": runs[1], "on_s": min(runs[0]["seconds"], runs[2]["seconds"]),
            "off_s": min(runs[1]["seconds"], runs[3]["seconds"]), "replay": min(runs[0]["replay"], runs[2]["replay"]),
            "repeat": runs[2]}


def test_t3_check_on_and_off_play_identical_games(on_off):
    off, on = on_off["off"]["games"], on_off["on"]["games"]
    for a, b, c in zip(off, on, on_off["repeat"]["games"], strict=True):
        where = f"deal {a['deal']}"
        for k in ("row", "events", "streams", "mech", "hand_events", "wrapper_state", "rng"):
            assert json.dumps(a[k], sort_keys=True) == json.dumps(b[k], sort_keys=True), f"{where}: {k} differs"
        assert a["trace"] == b["trace"], f"{where}: the per-step trace differs"
        assert a["joker_order"] == [] and b["joker_order"] and b["joker_order"] == c["joker_order"], where
    n = len(on)
    steps = sum(len(g["trace"]) for g in on)
    hands = sum(len(g["joker_order"]) for g in on)
    off_s, on_s = on_off["off_s"] / n, on_off["on_s"] / n
    print(f"T3: {n} games, {steps} steps, {hands} hands identical on and off (and the rows repeat); best of 2: play "
          f"{off_s:.3f} s a game off, {on_s:.3f} s on (+{on_s - off_s:.3f} s, {(on_s - off_s) / off_s:+.0%}); replay "
          f"time {on_off['replay'] / n:.3f} s a game")
    by_n = Counter(r["n_jokers"] for g in on for r in g["joker_order"])
    print(f"T3: hands by joker count {dict(sorted(by_n.items()))}")
    assert steps > 500 and hands > 200


def test_t5_self_check_and_rows_on_every_hand(on_off):
    rows = 0
    for g in on_off["on"]["games"]:
        where = f"deal {g['deal']}"
        jo, hands, blinds = g["joker_order"], g["streams"]["hands"], g["streams"]["blinds"]
        assert [r["step"] for r in jo] == [h["step"] for h in hands], where
        assert all(r["selfcheck"] == 1 and r["errors"] == 0 for r in jo), where
        for r, h in zip(jo, hands):
            assert joc.same_total(r["agent_total"], h["total"]) and (r["ante"], r["slot"]) == (h["ante"], h["slot"])
            beaten = any(b["end_step"] == r["step"] and b["outcome"] == "beaten" for b in blinds)
            assert r["agent_beat"] == int(beaten), f"{where} step {r['step']}"
            assert list(r) == list(joc.COLUMNS)
            assert r["method"] == ("one" if r["n_jokers"] < 2 else "full")
            if r["method"] == "full":
                assert r["orders"] == {2: 2, 3: 6, 4: 24, 5: 120, 6: 720}[r["n_jokers"]]
                assert r["rescue"] == int(r["best_beat"] and not r["agent_beat"])
        rows += len(jo)
    print(f"T5: {rows} hands, zero self-check mismatches")
    assert rows > 200


def test_t5_self_check_with_the_shortcut_on_live_games():
    """The recorder with FULL_MAX 1 takes the shortcut on every hand with 2 or more jokers in live games: still zero
    self-check mismatches and zero premise failures."""
    got = play_games(T4_DEALS[:6], True, full_max=1)
    rows = [r for g in got["games"] for r in g["joker_order"]]
    methods = Counter(r["method"] for r in rows)
    print(f"T5 shortcut: {len(rows)} hands, methods {dict(methods)}")
    assert methods["block"] + methods["full"] > 50
    assert all(r["selfcheck"] == 1 for r in rows) and sum(r["premise_fail"] for r in rows) == 0


@pytest.mark.parametrize("case", ["won", "lost"])
def test_t5_beat_on_the_final_boss_hand(case):
    """The win-ante Boss (win_ante set to 1, the Boss reached by skipping Small and Big): a winning hand leaves the
    clone in round_eval (agent_beat 1; BlindRecorder: beaten through run/won); a losing last hand leaves it in game_over
    (agent_beat 0; BlindRecorder: lost), though the engine's raw `won` flag is set then too (end_round sets it before
    its game-over check)."""
    import rust_shop_panel as rsp
    face = ne.make_env(**u.scoring_flags())
    env, rec, _, jo = rsp.reader_stack(face, "t5", "V3", joker_order=True)
    env.reset(seed=WIN_DEAL)
    for t in (3, 3, u.SELECT_BLIND):                     # skip Small, skip Big, select the Boss
        env.step(next(i for i, f in enumerate(face.action_table) if f.action_type == t))
    d = json.loads(face.native.snapshot())
    assert d["game"]["blind_on_deck"] == "Boss" and face._phase() == "selecting_hand"   # noqa: SLF001
    d["run"]["win_ante"] = 1
    op = {"op": "set", "chips": d["blind"]["chips"] - 1} if case == "won" else {"op": "set", "hands_left": 1}
    face.native.inject_snapshot(bn._native._jo_board(json.dumps(d), json.dumps(
        [op, {"op": "add", "key": "j_joker"}, {"op": "add", "key": "j_sly"}])))
    face._fresh()                                        # noqa: SLF001
    plays = [(i, f) for i, f in enumerate(face.action_table) if f.action_type == u.PLAY_HAND]
    a = min(plays, key=lambda x: len(x[1].card_target or ()))[0]   # the weakest play: one card
    *_, term, _, info = env.step(a)
    (row,), blind = jo.rows, rec.streams()["blinds"][-1]
    assert term and bool(info["run/won"]) == (case == "won") and row["selfcheck"] == 1
    assert (row["agent_beat"], blind["outcome"], blind["end_step"]) == (int(case == "won"), "beaten" if case == "won"
                                                                        else "lost", row["step"])
    assert json.loads(face.native.snapshot())["run"]["won"] is True


# ------------------------------------------------------------------------------------------------------------ T4
class Cost:
    def __init__(self):
        self.t: dict[tuple[str, int], list[float]] = defaultdict(list)

    def run(self, method: str, native, a: int, jokers: list[dict], full_max: int) -> dict:
        t0 = time.perf_counter()
        res = joc.search(native, a, jokers, full_max)
        self.t[(method, len(jokers))].append(time.perf_counter() - t0)
        return res

    def report(self, label: str) -> None:
        for (m, n), ts in sorted(self.t.items(), key=lambda x: (x[0][1], x[0][0])):
            print(f"T4 {label}: {m:9s} {n} jokers {len(ts):4d} hands, {1000 * sum(ts) / len(ts):.2f} ms a hand")


def compare(native, a: int, jokers: list[dict], cost: Cost, where: str) -> dict:
    """Full search against the shortcut on one hand with 2 to 6 jokers, and the direct premise check."""
    keys = [str(j["center"]) for j in jokers]
    full = cost.run("full", native, a, jokers, full_max=8)
    short = cost.run("shortcut", native, a, jokers, full_max=1)
    assert full["method"] == "full" and short["method"] in ("block", "full"), where
    f, s = joc.outcome_fields(full, keys), joc.outcome_fields(short, keys)
    for k in ("best_total", "agent_best", "agent_beat", "best_beat", "agent_total"):
        assert joc.same_total(f[k], s[k]), f"{where}: {k} full {f[k]} shortcut {s[k]} ({keys}, free {short['free']})"
    assert s["premise_fail"] == 0, f"{where}: premise_fail on the shortcut ({keys})"
    assert not joc.premise_failed(full["orders"], full["out"], short["free"]), \
        f"{where}: full-search orders with the same sensitive order score differently ({keys}, free {short['free']})"
    varied = len({repr(joc.dec(t)) for t, _, _ in full["out"]}) > 1          # the order changes the total
    return {"n": len(jokers), "free": sum(short["free"]), "method": short["method"], "varied": varied}


def test_t4_shortcut_equals_full_search_on_driver_hands():
    env = ne.make_env(**u.scoring_flags())
    model, cost, hands = u.driver(), Cost(), []
    for deal in T4_DEALS:
        obs, _ = env.reset(seed=deal)
        done = False
        while not done:
            mask = env.action_masks()
            a = int(model.predict(obs, action_masks=mask, deterministic=True)[0])
            table = env.action_table
            if a < len(table) and table[a].action_type == u.PLAY_HAND:
                jokers = json.loads(env.native.snapshot())["areas"]["jokers"]
                if 2 <= len(jokers) <= 6:
                    hands.append(compare(env.native, a, jokers, cost, f"deal {deal} step {env.native.step_count}"))
            obs, _, term, trunc, _ = env.step(a)
            done = term or trunc
    cost.report("driver")
    with_free = sum(h["free"] > 0 for h in hands)
    print(f"T4 driver: {len(hands)} hands with 2-6 jokers equal; {with_free} with a free joker; by joker count "
          f"{dict(sorted(Counter(h['n'] for h in hands).items()))}")
    assert len(hands) > 150 and with_free > 20


# Each board holds jokers whose effects interleave with mult (an x mult after a + mult, in the same scoring pass), so
# the joker order changes some totals and the comparison is not trivially equal.
BOARDS = {
    "blueprint": [("j_sly", None), ("j_blueprint", None), ("j_joker", None), ("j_banner", None),
                  ("j_greedy_joker", None), ("j_scary_face", None)],
    "brainstorm": [("j_scary_face", None), ("j_brainstorm", None), ("j_odd_todd", None), ("j_joker", None),
                   ("j_stuntman", None)],
    "holo_poly": [("j_sly", "holo"), ("j_banner", "polychrome"), ("j_joker", None), ("j_odd_todd", None),
                  ("j_arrowhead", "foil"), ("j_cavendish", None)],
    "chance": [("j_misprint", None), ("j_bloodstone", None), ("j_space", None), ("j_business", None),
               ("j_8_ball", None), ("j_cavendish", None)],
    "chance_parking": [("j_reserved_parking", None), ("j_scary_face", None), ("j_sly", None), ("j_misprint", None),
                       ("j_cavendish", None)],
    "midas_vampire": [("j_midas_mask", None), ("j_vampire", None), ("j_scary_face", None), ("j_banner", None),
                      ("j_joker", None)],
    "baseball": [("j_baseball", None), ("j_arrowhead", None), ("j_castle", None), ("j_joker", None),
                 ("j_banner", None), ("j_odd_todd", None)],
    "bull_money": [("j_bull", None), ("j_rough_gem", None), ("j_business", None), ("j_bootstraps", None),
                   ("j_cavendish", None), ("j_sly", None)],
    "retriggers": [("j_hanging_chad", None), ("j_sock_and_buskin", None), ("j_hack", None), ("j_smiley", None),
                   ("j_photograph", None), ("j_scary_face", None)],
    "held": [("j_baron", None), ("j_raised_fist", None), ("j_mime", None), ("j_joker", None), ("j_cavendish", None),
             ("j_banner", None)],
    "held_moon": [("j_shoot_the_moon", None), ("j_baron", None), ("j_mime", None), ("j_sly", None),
                  ("j_joker", None), ("j_cavendish", None)],
    "free_heavy": [("j_sly", None), ("j_wily", None), ("j_banner", None), ("j_scary_face", None), ("j_joker", None),
                   ("j_cavendish", None)],
    "cards_change": [("j_hiker", None), ("j_scary_face", None), ("j_wee", None), ("j_joker", None),
                     ("j_cavendish", None), ("j_square", None)],
}
# The jokers each board is for must act (be named in a trace event) on some compared hand. Midas Mask and Hiker have
# no trace event; on its board Midas shows through Vampire, which has no enhanced card to eat on these deals unless
# Midas turned a face card Gold first.
BOARD_MUST_ACT = {
    "blueprint": {"j_blueprint"}, "brainstorm": {"j_brainstorm"}, "holo_poly": {"j_sly", "j_banner"},
    "chance": {"j_misprint", "j_bloodstone", "j_space", "j_business"}, "chance_parking": {"j_reserved_parking"},
    "midas_vampire": {"j_vampire"}, "baseball": {"j_baseball", "j_arrowhead", "j_castle"},
    "bull_money": {"j_bull", "j_rough_gem", "j_business", "j_bootstraps"},
    "retriggers": {"j_hanging_chad", "j_sock_and_buskin", "j_hack", "j_smiley", "j_photograph"},
    "held": {"j_baron", "j_raised_fist", "j_mime"}, "held_moon": {"j_shoot_the_moon", "j_baron", "j_mime"},
    "free_heavy": {"j_sly", "j_banner", "j_scary_face"}, "cards_change": {"j_wee", "j_square", "j_scary_face"},
}


def board_env(deal: int, board: list[tuple[str, str | None]], dollars: int = 20):
    """A scoring env at the first hand of `deal` with the board's jokers added in order (and $20 for Bull)."""
    env = ne.make_env(**u.scoring_flags())
    env.reset(seed=deal)
    env.step(next(i for i, f in enumerate(env.action_table) if f.action_type == u.SELECT_BLIND))
    ops = [{"op": "add", "key": k, **({"edition": e} if e else {})} for k, e in board]
    env.native.inject_snapshot(bn._native._jo_board(env.native.snapshot(), json.dumps(
        [{"op": "set", "dollars": dollars}, *ops])))
    env._fresh()                                         # noqa: SLF001 (the injection bypassed the face)
    assert [j["center"] for j in env.cache.game.to_dict()["areas"]["jokers"]] == [k for k, _ in board]
    return env


def fired(native, a: int, jokers: list[dict]) -> set[str]:
    """The board jokers that the agent's-order scoring trace of entry `a` names (as card or target) in any event."""
    (_,), _, play = native.replay_play_orders(a, [list(range(len(jokers)))], True)
    ids = {int(j["sort_id"]): j["center"] for j in jokers}
    return {ids[int(e[k])] for e in (json.loads(play)["events"] if play else []) for k in ("card", "target")
            if e.get(k) is not None and int(e[k]) in ids}


def test_t4_shortcut_equals_full_search_on_boards():
    """Each board's plays are the ones whose trace names the most board jokers, so the jokers act on the hands
    compared; per board, the jokers that acted and the hands whose total depends on the order are printed and
    checked."""
    cost, hands, kinds = Cost(), [], Counter()
    varied, acted = Counter(), defaultdict(set)
    for name, board in BOARDS.items():
        for deal in BOARD_DEALS:
            env = board_env(deal, board)
            jokers = json.loads(env.native.snapshot())["areas"]["jokers"]
            plays = [i for i, f in enumerate(env.action_table) if f.action_type == u.PLAY_HAND]
            by = {a: fired(env.native, a, jokers) for a in plays}
            for a in sorted(plays, key=lambda a: -len(by[a]))[:PLAYS_PER_BOARD]:
                h = compare(env.native, a, jokers, cost, f"board {name} deal {deal} entry {a}")
                hands.append(h)
                kinds[(name, h["method"], h["free"])] += 1
                varied[name] += h["varied"]
                acted[name] |= by[a]
    cost.report("boards")
    print(f"T4 boards: {len(hands)} hands equal; (board, method, free jokers): {dict(sorted(kinds.items()))}")
    for name, board in BOARDS.items():
        print(f"T4 board {name}: {varied[name]} of {len(BOARD_DEALS) * PLAYS_PER_BOARD} hands depend on the order; "
              f"jokers that acted {sorted(acted[name])}; silent {sorted({k for k, _ in board} - acted[name])}")
    assert all(kinds[(n, "full", 0)] == len(BOARD_DEALS) * PLAYS_PER_BOARD for n in ("blueprint", "brainstorm"))
    assert any(f > 0 for (n, m, f) in kinds if n == "free_heavy")
    assert len(hands) == len(BOARDS) * len(BOARD_DEALS) * PLAYS_PER_BOARD
    for name, must in BOARD_MUST_ACT.items():
        assert must <= acted[name], f"board {name}: {sorted(must - acted[name])} never acted on a compared hand"
    assert all(varied[n] > 0 for n in BOARDS), f"a board where the order never changes a total: {dict(varied)}"


def test_shortcut_beyond_six_jokers_on_boards():
    """Beyond the design's proof (which stops at 6): two boards of 7 and 8 jokers, shortcut against every order."""
    big = {7: [*BOARDS["free_heavy"], ("j_stuntman", None)],
           8: [*BOARDS["baseball"], ("j_sly", None), ("j_scary_face", "foil")]}
    cost, hands = Cost(), 0
    for n, board in big.items():
        env = board_env(BOARD_DEALS[0], board)
        plays = [i for i, f in enumerate(env.action_table) if f.action_type == u.PLAY_HAND]
        for a in plays[:: max(1, len(plays) // 2)][:2]:
            jokers = json.loads(env.native.snapshot())["areas"]["jokers"]
            assert len(jokers) == n
            h = compare(env.native, a, jokers, cost, f"{n}-joker board entry {a}")
            assert h["method"] == "block" and h["free"] > 0
            hands += 1
    cost.report("7-8 jokers")
    assert hands == 4


def test_rule_five_makes_a_listed_joker_sensitive():
    """Baseball Card's x mult names Arrowhead and Castle (uncommon chips jokers) as targets: both become sensitive,
    though both are on the allowlist."""
    env = board_env(BOARD_DEALS[0], BOARDS["baseball"])
    a = next(i for i, f in enumerate(env.action_table) if f.action_type == u.PLAY_HAND)
    jokers = json.loads(env.native.snapshot())["areas"]["jokers"]
    (_,), _, play = env.native.replay_play_orders(a, [list(range(len(jokers)))], True)
    free = joc.free_flags(jokers, json.loads(play))
    assert dict(zip([j["center"] for j in jokers], free)) == {"j_baseball": False, "j_arrowhead": False,
                                                              "j_castle": False, "j_joker": False, "j_banner": True,
                                                              "j_odd_todd": True}


def test_orders_and_rules():
    assert [len(joc.sjt_orders(n)) for n in range(1, 7)] == [1, 2, 6, 24, 120, 720]
    for n in range(2, 7):
        o = joc.sjt_orders(n)
        assert o[0] == tuple(range(n)) and len(set(o)) == len(o)
        assert all(sum(x != y for x, y in zip(p, q)) == 2 for p, q in zip(o, o[1:]))
    orders = joc.block_orders([True, False, True, False])     # sensitive 1 and 3, block (0, 2): 3! orders + identity
    assert orders[0] == [0, 1, 2, 3] and len(orders) == 7 and all(sorted(o) == [0, 1, 2, 3] for o in orders)
    assert all(abs(o.index(0) - o.index(2)) == 1 for o in orders[1:])
    src = ast.parse((ROOT / "scripts/rust_score.py").read_text())
    chance = next(n.value for n in src.body if isinstance(n, ast.Assign) and n.targets[0].id == "CHANCE_JOKERS")
    assert joc.CHANCE_JOKERS == ast.literal_eval(chance.args[0])
    assert not joc.FREE_KEYS & (joc.COPIERS | joc.CHANCE_JOKERS | {"j_bull", "j_bootstraps", "j_midas_mask"})
    j = [{"center": "j_sly", "sort_id": 1}, {"center": "j_banner", "sort_id": 2, "edition": {"type": "holo"}},
         {"center": "j_joker", "sort_id": 3}, {"center": "j_odd_todd", "sort_id": 4}]
    assert joc.free_flags(j, {"events": []}) == [True, False, False, True]
    assert joc.free_flags(j, {"events": [{"kind": "retrigger", "card": 9, "target": 4}]}) == [True, False, False, False]
    assert joc.free_flags(j, None) == [False] * 4
    assert joc.free_flags([*j, {"center": "j_blueprint", "sort_id": 5}], {"events": []}) == [False] * 5
    assert joc.enc(float("inf")) == {"$f": "inf"} and joc.enc(float("nan")) == {"$f": "nan"} and joc.enc(3.0) == 3.0


# ------------------------------------------------------------------------------------------------------------ T8
def test_t8_dagger_counts_its_right_neighbour_only():
    import rust_shop_panel as rsp
    got = {}
    for name, board in (("right", ["j_ceremonial", "j_joker"]), ("rightmost", ["j_joker", "j_ceremonial"])):
        face = ne.make_env(**u.scoring_flags())
        env, _, mech, _ = rsp.reader_stack(face, "t8", "V3")
        env.reset(seed=DAGGER_DEAL)
        face.native.inject_snapshot(bn._native._jo_board(face.native.snapshot(), json.dumps(
            [{"op": "add", "key": k} for k in board])))
        face._fresh()                                    # noqa: SLF001
        env.step(next(i for i, f in enumerate(face.action_table) if f.action_type == u.SELECT_BLIND))
        left = [j["center"] for j in face.cache.game.to_dict()["areas"]["jokers"]]
        got[name] = (mech.game_row(DAGGER_DEAL)["dagger_destroyed"], left)
    assert got["right"] == ({"j_joker": 1}, ["j_ceremonial"])
    assert got["rightmost"] == ({}, ["j_joker", "j_ceremonial"])


def test_t8_a_sold_foil_jokers_edition_is_foil():
    import rust_shop_panel as rsp
    face = ne.make_env(**u.scoring_flags())
    env, _, _, _ = rsp.reader_stack(face, "t8", "V3", joker_order=True)
    env.reset(seed=FOIL_DEAL)
    env.step(next(i for i, f in enumerate(face.action_table) if f.action_type == u.SELECT_BLIND))
    face.native.inject_snapshot(bn._native._jo_board(face.native.snapshot(), json.dumps(
        [{"op": "add", "key": "j_joker", "edition": "foil"}])))
    face._fresh()                                        # noqa: SLF001
    env.events = []
    a = next(i for i, f in enumerate(face.action_table) if f.action_type == 9 and f.entity_target == 0)
    assert env.action_masks()[a]
    env.step(a)
    assert [(e["action"], e["key"], e["edition"]) for e in env.events] == [("SellJoker", "j_joker", "foil")]


# ---------------------------------------------------------------------------------------------- run_job, readout
def test_run_job_with_the_check_off_writes_an_empty_stream(tmp_path):
    """A source with `joker_order` False: the identity says off, the stream is empty, the summary has no readout;
    on, the stream has one row per hand and the readout reads it."""
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    import v3_eval as ve
    th = asdict(rss.THRESHOLDS)
    src = {"model": str(u.DRIVER), "flags": u.scoring_flags(), "trained_obs_version": "v3", "route": "native"}
    res = {}
    for on in (False, True):
        r = rsp.run_job(("unit6drv_s1", "V3", 1, OFF_DEAL, th), source={**src, "joker_order": on})
        assert r["identity"]["joker_order"] == {"on": on, **joc.config()}
        assert r["identity"]["mech"] == {"version": ve.MECH_VERSION} and "joker_order_check.py" in r["identity"]["code"]
        assert (len(r["joker_order"]) == len(r["hands"]) > 0) if on else r["joker_order"] == []
        assert "joker_order" not in r["rows"][0] and "dagger_destroyed" in r["mech"][0]
        res[on] = r
    assert json.dumps(res[False]["rows"], sort_keys=True) == json.dumps(res[True]["rows"], sort_keys=True)
    s_off = ve.summarize({"seed_offset": OFF_DEAL, "n": 1, "results": [res[False]]})
    s_on = ve.summarize({"seed_offset": OFF_DEAL, "n": 1, "results": [res[True]]})
    assert s_off["copies"]["unit6drv_s1"]["joker_order"] is None and s_off["pooled"]["joker_order"] is None
    jo = s_on["pooled"]["joker_order"]
    assert jo["hands"] == len(res[True]["hands"]) and jo["selfcheck_mismatch"] == 0
    assert s_on["copies"]["unit6drv_s1"]["joker_order"] == jo


def jrow(seed, step, rescue, **kw):
    return {"seed": seed, "step": step, "method": "full", "rescue": rescue, "agent_best": int(not rescue),
            "points_lost": 100.0 if rescue else 0.0, "premise_fail": 0, "selfcheck": 1, "errors": 0, **kw}


def readout_data(rows2=None) -> dict:
    """Two copies on deals 7 and 8, complete streams (one game_end and mechanics row per deal, PlayHand counts equal to
    the hands). Copy a: a rescue in a lost blind (deal 7 blind 2) and one in a beaten blind (deal 8 blind 1). Copy b: a
    non-finite loss on a complete hand, then two incomplete hands: one skipped (in the lost blind) and one premise_fail
    rescue."""
    def res(name, rows):
        hands = [{"seed": s, "step": st, "blind_no": b} for s, st, b in ((7, 3, 1), (7, 9, 2), (7, 10, 2), (8, 4, 1))]
        blinds = [{"seed": 7, "blind_no": 1, "ante": 1, "slot": "Small", "outcome": "beaten"},
                  {"seed": 7, "blind_no": 2, "ante": 1, "slot": "Big", "outcome": "lost"},
                  {"seed": 8, "blind_no": 1, "ante": 1, "slot": "Small", "outcome": "beaten"}]
        return {"agent": name, "arm": "V3", "rows": [{"seed": 7, "won": 0, "blinds": 1}, {"seed": 8, "won": 0,
                                                                                         "blinds": 1}],
                "blinds": blinds, "hands": hands, "joker_order": rows,
                "game_end": [{"seed": 7, "outcome": "lost"}, {"seed": 8, "outcome": "truncated"}],
                "mech": [{"seed": 7, "actions": {"PlayHand": 3}}, {"seed": 8, "actions": {"PlayHand": 1}}],
                "identity": {"joker_order": {"on": True}}}
    a = [jrow(7, 3, 0), jrow(7, 9, 1), jrow(7, 10, 1), jrow(8, 4, 1)]
    b = rows2 if rows2 is not None else [jrow(7, 3, 0, method="one", agent_best=1),
                                         jrow(7, 9, 0, agent_best=0, points_lost={"$f": "inf"}),
                                         jrow(7, 10, 0, method="skipped", agent_best=None, points_lost=None),
                                         jrow(8, 4, 1, premise_fail=1)]
    return {"seed_offset": 7, "n": 2, "results": [res("a_s1", a), res("b_s2", b)]}


def test_readout_headline_and_its_neighbours(capsys):
    import v3_eval as ve
    s = ve.summarize(readout_data())
    a, b, p = s["copies"]["a_s1"]["joker_order"], s["copies"]["b_s2"]["joker_order"], s["pooled"]["joker_order"]
    assert (a["blinds_lost_after_rescue"], a["rescues"], a["searched"], a["incomplete"]) == (1, 3, 4, 0)
    assert a["on_best_order_share"] == 0.25 and a["points_lost_total"] == 300.0 and a["points_lost_mean"] == 75.0
    # b: the skipped hand and the premise_fail rescue are incomplete, outside the headline and its neighbours; the lost
    # blind holding the skipped hand is counted apart, not as a blind with no rescue
    assert (b["blinds_lost_after_rescue"], b["rescues"], b["skipped"], b["premise_fail"]) == (0, 0, 1, 1)
    assert (b["incomplete"], b["lost_blinds_with_incomplete"], b["searched"], b["points_lost_non_finite"]) == (2, 1, 1, 1)
    assert b["methods"] == {"full": 2, "one": 1, "skipped": 1} and b["premise_untested"] == 0
    assert (p["blinds_lost_after_rescue"], p["rescues"], p["hands"], p["searched"], p["incomplete"]) == (1, 3, 8, 5, 2)
    ve.report(s, "V3")
    out = capsys.readouterr().out
    assert "joker order pooled: 1 blinds lost after a hand a best order would have won; 3 such hands" in out
    assert "2 incomplete hands, left out (skipped 1, premise_fail 1, orders that raised 0); 1 more lost blinds" in out


def test_a_self_check_mismatch_refuses_the_summary():
    import v3_eval as ve
    bad = [jrow(7, 3, 0), jrow(7, 9, 0, selfcheck=0), jrow(7, 10, 0), jrow(8, 4, 0)]
    with pytest.raises(SystemExit, match="b_s2: 1 joker-order self-check mismatches"):
        ve.summarize(readout_data(bad))
    with pytest.raises(SystemExit, match=r"joker_order rows at \(deal, step\) \[\(7, 5\)\] have no hands row"):
        ve.summarize(readout_data([jrow(7, 3, 0), jrow(7, 5, 0), jrow(7, 9, 0), jrow(7, 10, 0), jrow(8, 4, 0)]))
    with pytest.raises(SystemExit, match="joker_order rows for deals"):
        ve.summarize(readout_data([jrow(9, 3, 0)]))


def _copy_a(d: dict) -> dict:
    return d["results"][0]


@pytest.mark.parametrize("case", ["blind_row_removed", "stream_emptied", "rescue_row_duplicated", "stream_missing",
                                  "hand_row_duplicated", "playhand_count", "game_end_missing", "mech_doubled"])
def test_incomplete_streams_refuse_the_summary(case):
    """Checkpoint 2 review (Astra): each of these used to pass and change the headline (0 lost blinds, or 4 rescues);
    now the summary refuses the copy's joker-order readout."""
    import v3_eval as ve
    d = readout_data()
    a = _copy_a(d)
    match = {"blind_row_removed": r"a_s1: hands in \(deal, blind\) \[\(7, 2\)\] have no blinds row",
             "stream_emptied": r"a_s1: hands at \(deal, step\) .* have no joker_order row",
             "rescue_row_duplicated": r"a_s1: joker_order rows repeat \(deal, step\) \[\(7, 9\)\]",
             "stream_missing": "a_s1: the joker-order check is pinned on but the output has no joker_order stream",
             "hand_row_duplicated": r"a_s1: hands rows repeat \(deal, step\) \[\(7, 3\)\]",
             "playhand_count": r"a_s1: deals \[7\] have \[3\] hands rows against \[4\] PlayHand actions",
             "game_end_missing": r"a_s1: deals \[8\] have \[0\] game_end rows, not one",
             "mech_doubled": r"a_s1: deals \[7\] have \[2\] mechanics rows, not one"}[case]
    if case == "blind_row_removed":
        a["blinds"] = [b for b in a["blinds"] if (b["seed"], b["blind_no"]) != (7, 2)]
    elif case == "stream_emptied":
        a["joker_order"] = []
    elif case == "rescue_row_duplicated":
        a["joker_order"].insert(2, dict(a["joker_order"][1]))
    elif case == "stream_missing":
        del a["joker_order"]
    elif case == "hand_row_duplicated":
        a["hands"].insert(1, dict(a["hands"][0]))
    elif case == "playhand_count":
        a["mech"][0]["actions"]["PlayHand"] = 4
    elif case == "game_end_missing":
        a["game_end"] = a["game_end"][:1]
    else:
        a["mech"].insert(1, dict(a["mech"][0]))
    with pytest.raises(SystemExit, match=match):
        ve.summarize(d)


def test_outputs_without_the_stream_still_read():
    """An output written before unit 6.4 (no joker_order stream, no identity block), or one with the check pinned off,
    reads without the readout."""
    import v3_eval as ve
    d = readout_data()
    for r in d["results"]:
        del r["joker_order"]
        del r["identity"]["joker_order"]
    s = ve.summarize(d)
    assert s["pooled"]["joker_order"] is None and s["copies"]["a_s1"]["joker_order"] is None
    assert s["pooled"]["dagger_destroyed"] is None
    d = readout_data()
    for r in d["results"]:
        r["identity"]["joker_order"]["on"] = False
        r["joker_order"] = []
    assert ve.summarize(d)["pooled"]["joker_order"] is None


class FakeNative:
    """`replay_play_orders` of a game where every order scores 100 and stays in the blind; the trace names no joker."""

    def __init__(self) -> None:
        self.calls: list[int] = []

    def replay_play_orders(self, a, orders, trace=False):
        self.calls.append(len(orders))
        return [(100.0, joc.PLAYING, None)] * len(orders), "h", json.dumps({"events": []}) if trace else None


def test_the_order_cap_counts_the_agents_own_order():
    """Checkpoint 2 review (both): 7 sensitive jokers with 2 free ones apart need 8! block orders plus the agent's own,
    40,321: skipped, never played. Side by side, the agent's order is one of the 8! = MAX_ORDERS: searched."""
    S, F = {"center": "j_joker"}, {"center": "j_sly"}
    apart = [F, *[S] * 7, F]
    side = [F, F, *[S] * 7]
    jokers = lambda board: [{**j, "sort_id": i} for i, j in enumerate(board)]   # noqa: E731
    assert joc.order_count([j is F for j in apart]) == joc.MAX_ORDERS + 1
    assert joc.order_count([j is F for j in side]) == joc.MAX_ORDERS
    nat = FakeNative()
    res = joc.search(nat, 0, jokers(apart))
    assert res["method"] == "skipped" and res["orders"] == [list(range(9))] and nat.calls == [1]
    nat = FakeNative()
    res = joc.search(nat, 0, jokers(side))
    assert res["method"] == "block" and len(res["orders"]) == joc.MAX_ORDERS == nat.calls[-1]
    for free in ([True, False, True, False], [False, True, True, False], [True, True, False], [False, False, True]):
        assert len(joc.block_orders(free)) == joc.order_count(free)


def test_no_sensitive_joker_leaves_the_premise_untested():
    """Checkpoint 2 review (Neon): with every joker free (s = 0) the block search plays one order, so its row says the
    premise was not tested (premise_fail None, counted as `premise_untested`), not that it held."""
    board = [{"center": "j_sly", "sort_id": i} for i in range(7)]
    res = joc.search(FakeNative(), 0, board)
    assert res["method"] == "block" and len(res["orders"]) == 1
    f = joc.outcome_fields(res, [j["center"] for j in board])
    assert f["premise_fail"] is None and f["n_sensitive"] == 0
    row = {"seed": 1, "step": 2, **f, "selfcheck": 1}
    out = joc.readout([("x", [row], [{"seed": 1, "step": 2, "blind_no": 1}], [])])
    assert (out["premise_untested"], out["premise_fail"], out["incomplete"], out["searched"]) == (1, 0, 0, 1)
