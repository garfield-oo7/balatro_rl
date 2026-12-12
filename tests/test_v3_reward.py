"""v3 episode rules (S3; `notes/decisions/v3/build_plan.md` 2.4, 2.5, acceptance A5) on both routes in lockstep.

Every scenario runs the Python evaluation route (`evaluate.make_env`) and the native env side by side, driven by action
type, with blinds won or lost by editing the live state (`chips` one short of the target, or an unreachable target
with one hand left) and injecting it into both. After every step the reward (repr), flags, info, observation, table,
mask, engine state hash and RunWrapper's fields must be equal on the two routes; the tests then check the values.

Covers: skip-skip-lose (progress 0, loss -1); skip then beat Big (+2); plain Ante 1 (+1, +1, boss +1 and ante +1) and
the next Small (+1), so the boss pays its pre-step slot; Hieroglyph and Petroglyph after Ante 1 (replayed blinds pay 0
until the slot passes the old maximum) and Hieroglyph at Ante 1 (ante 0, never negative); a win (+25 with the ladder and ante catch-up of the
injected Ante 8 boss); truncation at max_steps (0, truncated, not lost); the 30-move cap across a pack opening and the
return to the shop (only SkipPack, then only NextRound, one forced exit); an uncapped exit is not forced; AO1's
scripted swaps at a forced NextRound are free on the training route (`JokerOrderLayer`) and the evaluation route
(`joker_order_rule.fire`); the trainer reads the native env's reward mode, cap and configured max_steps back.
"""
from __future__ import annotations

import json

import numpy as np
import pytest

pytest.importorskip("jackdaw._core")
pytest.importorskip("balatro_native")

import shop09_support as S  # noqa: E402
from test_shop09_native import _same_obs, _strict  # noqa: E402
from test_v3_parity import PREFIX, PY_RUN_FIELDS, RUN_FIELDS, V3_FLAGS, Py  # noqa: E402

PLAY, DISCARD, SELECT, SKIP, CASH_OUT, REROLL, NEXT_ROUND, SKIP_PACK, REDEEM, OPEN = 0, 1, 2, 3, 4, 5, 6, 7, 12, 13
S3_FLAGS = dict(V3_FLAGS, reward_mode="v3", shop_visit_cap=30, max_steps=1000)
DEAL = 1097000            # a fresh test deal (Small tag uncommon, Big tag investment: no pack on a skip)


class PyR(S.PyRoute):
    """shop09_support's Python route (inject, table, mask, snap) with any flags."""

    def __init__(self, flags: dict):
        p = Py(**flags)
        self.version, self.env, self.rw, self.base, self.hs, self.sw = "v3", p.env, p.rw, p.base, p.hs, p.env


class Both:
    """The two routes in lockstep, driven by action type (the Python route's table and mask choose the index)."""

    def __init__(self, deal: int = DEAL, **over):
        from native_env import make_native_env
        flags = dict(S3_FLAGS, **over)
        self.py = PyR(flags)
        self.ne = make_native_env(seed_prefix=PREFIX, **flags)
        self.nat = self.ne.native
        self.py.reset(deal)
        self.ne.reset(seed=deal)
        self.check("reset")

    @property
    def phase(self) -> str:
        return self.nat.phase

    def run(self) -> dict:
        w = json.loads(self.nat.wrapper_state_json())["wrapper"]["run"]
        return {f: w[f] for f in RUN_FIELDS}

    def check(self, where: str) -> None:
        assert self.py.game._g.state_hash() == self.nat.state_hash(), f"{where}: state hash"  # noqa: SLF001
        assert self.py.table() == [[int(t), e, c] for t, e, c in self.ne.table_tuples()], f"{where}: table"
        assert np.array_equal(self.py.mask(), self.ne.action_masks()), f"{where}: mask"
        py_run = [getattr(self.py.rw, f) for f in PY_RUN_FIELDS]
        assert _strict(py_run) == _strict(list(self.run().values())), f"{where}: run fields {py_run} {self.run()}"

    def legal_types(self) -> set[int]:
        t = self.py.table()
        return {t[i][0] for i in np.flatnonzero(self.py.mask())}

    def step(self, a: int, where: str = ""):
        o_p, r_p, te_p, tr_p, i_p = self.py.env.step(a)
        o_n, r_n, te_n, tr_n, i_n = self.ne.step(a)
        where = f"{where} step {a} ({self.phase})"
        _same_obs(o_p, o_n, where)
        assert (repr(float(r_p)), te_p, tr_p) == (repr(float(r_n)), te_n, tr_n), where
        assert _strict(i_p) == _strict(i_n), f"{where}: info\n{i_p}\n{i_n}"
        self.check(where)
        return float(r_p), te_p, tr_p, i_p

    def act(self, t: int, most: bool = False):
        """The first legal entry of type `t`; PlayHand: the one with the fewest cards (`most`: the most, which also
        satisfies The Psychic)."""
        table, m = self.py.table(), self.py.mask()
        idx = [i for i, e in enumerate(table) if e[0] == t and m[i]]
        assert idx, f"no legal action of type {t} in {self.phase}: legal {sorted(self.legal_types())}"
        if t == PLAY:
            idx.sort(key=lambda i: -len(table[i][2]) if most else len(table[i][2]))
        return self.step(idx[0], f"type {t}")

    def inject(self, edit) -> None:
        d = self.py.snap()
        edit(d)
        text = json.dumps(d)
        o_p = self.py.inject(text)
        self.nat.np_rng_state = S.rng_state_of_seed(S.TABLE_SEED)
        o_n = self.ne.inject_snapshot(text)
        _same_obs(o_p, o_n, "after the injection")
        self.check("after the injection")

    # --- blinds ---------------------------------------------------------------
    def settle(self) -> list[float]:
        """Skip any pack a tag opened (outside a shop visit); the rewards (all 0)."""
        return [self.act(SKIP_PACK)[0] for _ in range(5) if self.phase == "pack_opening"]

    def win_blind(self):
        assert self.phase == "selecting_hand"
        self.inject(lambda d: d["game"].update(chips=d["blind"]["chips"] - 1))
        return self.act(PLAY, most=True)

    def lose_blind(self):
        assert self.phase == "selecting_hand"

        def edit(d):
            d["blind"]["chips"] = 10**12
            d["current_round"]["hands_left"] = 1
        self.inject(edit)
        return self.act(PLAY)

    def play_blind(self) -> float:
        """SelectBlind, win, CashOut: the reward of the winning step (selecting and cashing out pay 0)."""
        assert self.act(SELECT)[0] == 0.0
        r = self.win_blind()[0]
        assert self.phase == "round_eval"
        assert self.act(CASH_OUT)[0] == 0.0 and self.phase == "shop"
        return r


def redeem(b: Both, voucher: str) -> float:
    """Put `voucher` in the shop's voucher slot with money to pay, then RedeemVoucher."""
    assert b.phase == "shop"

    def edit(d):
        card = d["areas"]["shop_vouchers"][0]
        card["center"] = voucher
        card["ability"]["extra"] = 1              # Hieroglyph's and Petroglyph's config (the slot's card may differ)
        d["game"]["dollars"] = 100
    b.inject(edit)
    ante = b.py.rw.cache.ante
    r = b.act(REDEEM)[0]
    assert b.py.rw.cache.ante == ante - 1
    return r


# ------------------------------------------------------------------------------------------------ the reward
def test_skip_skip_lose_pays_nothing_then_minus_one():
    b = Both()
    rewards = [b.act(SKIP)[0], *b.settle(), b.act(SKIP)[0], *b.settle(), b.act(SELECT)[0]]
    r, te, tr, info = b.lose_blind()
    assert rewards == [0.0] * len(rewards) and (r, te, tr) == (-1.0, True, False)
    assert (info["run/blinds_beaten"], info["run/won"], info["run/forced_exits"]) == (0, False, 0)
    assert b.run()["credited_slot"] == 0


def test_skip_then_beat_big_pays_two():
    b = Both()
    got = [b.act(SKIP)[0], *b.settle(), b.act(SELECT)[0]]
    assert got == [0.0] * len(got)
    r, te, tr, _ = b.win_blind()
    assert (r, te, tr) == (2.0, False, False)
    assert (b.run()["credited_slot"], b.run()["blinds"]) == (2, 1)


def test_plain_ante_and_boss_pays_its_pre_step_slot():
    b = Both()
    got = [b.play_blind()]
    assert b.act(NEXT_ROUND)[0] == 0.0
    got.append(b.play_blind())
    assert b.act(NEXT_ROUND)[0] == 0.0
    got.append(b.play_blind())           # boss: slot 3 (+1) and the new ante (+1); slot 6 of Ante 2 would pay 4
    assert (b.run()["credited_slot"], b.run()["max_ante"]) == (3, 2)
    assert b.act(NEXT_ROUND)[0] == 0.0
    got.append(b.play_blind())           # Ante 2 Small: slot 4
    assert got == [1.0, 1.0, 2.0, 1.0]
    assert (b.run()["credited_slot"], b.run()["blinds"]) == (4, 4)


def test_hieroglyph_replay_pays_zero_until_the_old_maximum():
    b = Both()
    for _ in range(2):
        b.play_blind()
        b.act(NEXT_ROUND)
    assert b.play_blind() == 2.0 and b.run()["credited_slot"] == 3
    assert redeem(b, "v_hieroglyph") == 0.0
    assert b.act(NEXT_ROUND)[0] == 0.0
    replay = []
    for _ in range(3):                   # Ante 1 again: slots 1, 2, 3 are paid already; Ante 2 is no new maximum
        replay.append(b.play_blind())
        b.act(NEXT_ROUND)
    assert replay == [0.0, 0.0, 0.0] and b.run()["max_ante"] == 2
    assert b.play_blind() == 1.0 and b.run()["credited_slot"] == 4


def test_petroglyph_replay_pays_zero_until_the_old_maximum():
    """Petroglyph lowers the ante as Hieroglyph does (fix round 1, non-blocker 4; Astra measured 0, 0, 0, 1)."""
    b = Both()
    for _ in range(2):
        b.play_blind()
        b.act(NEXT_ROUND)
    assert b.play_blind() == 2.0 and b.run()["credited_slot"] == 3
    assert redeem(b, "v_petroglyph") == 0.0
    assert b.act(NEXT_ROUND)[0] == 0.0
    got = []
    for _ in range(4):                   # Ante 1 again (slots 1-3 paid already), then Ante 2 Small (slot 4)
        got.append(b.play_blind())
        b.act(NEXT_ROUND)
    assert got == [0.0, 0.0, 0.0, 1.0]
    assert (b.run()["credited_slot"], b.run()["max_ante"]) == (4, 2)


def test_hieroglyph_at_ante_one_never_negative():
    b = Both()
    assert b.play_blind() == 1.0
    assert redeem(b, "v_hieroglyph") == 0.0      # ante 0: slots -2..0
    got = []
    for _ in range(4):                   # Ante 0 Big (slot -1), Boss (slot 0, ante back to 1), Ante 1 Small (1), Big (2)
        b.act(NEXT_ROUND)
        got.append(b.play_blind())
    assert got == [0.0, 0.0, 0.0, 1.0]
    assert (b.run()["credited_slot"], b.run()["max_ante"]) == (2, 1)


def test_win_pays_twenty_five():
    b = Both()
    b.act(SKIP)
    b.settle()
    b.act(SKIP)
    b.settle()
    b.act(SELECT)
    b.inject(lambda d: d["round_resets"].update(ante=8, blind_ante=8))
    before = b.run()
    r, te, tr, info = b.win_blind()
    after = b.run()
    ladder = 3 * (8 - 1) + 3 - before["credited_slot"]
    assert (te, tr, info["run/won"], info["run/blinds_beaten"]) == (True, False, True, 1)
    assert r == ladder + (after["max_ante"] - before["max_ante"]) + 25.0 and after["credited_slot"] == 24


def test_truncation_pays_zero_and_is_not_a_loss():
    b = Both(max_steps=4)
    assert b.py.base._inner._max_steps == 4  # noqa: SLF001
    out = [b.act(SELECT)]
    while not (out[-1][1] or out[-1][2]):
        out.append(b.act(DISCARD) if DISCARD in b.legal_types() else b.act(PLAY))
    r, te, tr, info = out[-1]
    assert len(out) == 4 and [x[0] for x in out] == [0.0] * 4 and (te, tr) == (False, True)
    assert (info["run/won"], info["run/forced_exits"], info["run/agent_steps"]) == (False, 0, 4)


def test_v3_game_cap_is_the_constructor_max_steps():
    """Item 3: nothing below the constructor caps a v3 game (Python base env, native env, native vector)."""
    from native_vec_env import NativeVecEnv
    b = Both()
    assert b.py.base._inner._max_steps == 1000 and b.py.rw.max_agent_steps is None  # noqa: SLF001
    v = NativeVecEnv(["CAPX"], threads=1, **S3_FLAGS)
    assert (v.max_steps_of(0), v._vec.configured_max_steps(0)) == (1000, 1000)  # noqa: SLF001
    v.close()


# ------------------------------------------------------------------------------------------------ the visit cap
def to_shop() -> Both:
    b = Both()
    b.play_blind()
    b.inject(lambda d: d["game"].update(dollars=10_000))
    return b


def test_cap_across_a_pack_opening_and_return():
    b = to_shop()
    for k in range(29):
        assert b.legal_types() - {NEXT_ROUND}, f"action {k + 1}: the visit is capped early"
        assert b.act(REROLL)[0] == 0.0
    assert b.run()["visit_actions"] == 29 and b.legal_types() > {NEXT_ROUND}      # 29: not capped yet
    assert b.act(OPEN)[0] == 0.0 and b.phase == "pack_opening"                     # the 30th action
    assert b.run()["visit_actions"] == 30 and b.legal_types() == {SKIP_PACK}
    base = np.asarray(b.py.base.action_masks(), dtype=bool)                         # the base mask is untouched
    assert base.sum() > b.py.mask().sum()
    assert b.act(SKIP_PACK)[0] == 0.0 and b.phase == "shop"
    assert b.legal_types() == {NEXT_ROUND} and b.run()["forced_exits"] == 0
    r, te, tr, _ = b.act(NEXT_ROUND)
    assert (r, te, tr, b.phase) == (0.0, False, False, "blind_select")
    assert (b.run()["visit_actions"], b.run()["forced_exits"]) == (0, 1)
    assert len(b.legal_types()) > 1


def test_uncapped_exit_is_not_forced_and_the_next_visit_starts_at_zero():
    b = to_shop()
    b.act(REROLL)
    b.act(NEXT_ROUND)
    assert (b.run()["visit_actions"], b.run()["forced_exits"]) == (0, 0)
    assert b.play_blind() == 1.0 and b.run()["visit_actions"] == 0


def test_no_cap_counts_nothing():
    b = Both(shop_visit_cap=None)
    b.play_blind()
    b.inject(lambda d: d["game"].update(dollars=10_000))
    for _ in range(35):
        b.act(REROLL)
    assert (b.run()["visit_actions"], b.run()["forced_exits"]) == (0, 0) and NEXT_ROUND in b.legal_types()


# ------------------------------------------------------------------------------------------------ AO1 at a forced exit
def test_ao1_swaps_are_free_at_a_forced_exit():
    """Cap 2: two rerolls, then the only legal move is NextRound; AO1 fires there (three scripted moves) on the training
    route (`JokerOrderLayer` over a NativeVecEnv) and the evaluation route (`joker_order_rule.fire`, then NextRound
    re-indexed), with the same end state. The swaps check the base mask, and add no agent step, no visit count, no
    action count and no reward; the live step cap rises by one per swap while the configured one stays."""
    import joker_order_layer as jol
    import joker_order_rule as jor
    from native_vec_env import NativeVecEnv
    from test_shop26c_native import board_text
    flags = dict(S3_FLAGS, shop_visit_cap=2)
    py = PyR(flags)
    vec = NativeVecEnv(["AOFX"], threads=1, **flags)
    L = jol.JokerOrderLayer(vec, "ao1", exposure=False)
    py.reset(DEAL)
    vec.seed(DEAL)
    L.reset()

    def same(where: str) -> None:
        assert py.game._g.state_hash() == vec._vec.state_hash(0), where  # noqa: SLF001
        assert py.table() == [[int(t), e, None if c is None else list(c)] for t, e, c in vec.table_of(0)], where
        assert np.array_equal(py.mask(), vec.mask_of(0)), where

    def act(t: int) -> None:
        a = [i for i, e in enumerate(py.table()) if e[0] == t and py.mask()[i]][0]
        r_p = py.env.step(a)[1]
        L.step_async(np.array([a]))
        r_L = L.step_wait()[1]
        assert float(r_p) == float(r_L[0])
        same(f"after type {t}")

    def inject(text: str) -> None:                # both generators stay where their resets left them
        py.inject(text, table_seed=None)
        vec.inject_snapshot_of(0, text)
        same("after the injection")

    same("reset")
    act(SELECT)
    d = py.snap()
    d["game"]["chips"] = d["blind"]["chips"] - 1
    inject(json.dumps(d))
    a = max((i for i, e in enumerate(py.table()) if e[0] == PLAY and py.mask()[i]), key=lambda i: len(py.table()[i][2]))
    r_p = py.env.step(a)[1]
    L.step_async(np.array([a]))
    assert float(L.step_wait()[1][0]) == float(r_p) == 1.0
    same("after the win")
    act(CASH_OUT)
    assert vec.phase_of(0) == "shop"
    inject(board_text("a1_copier_3moves", hand_size=9, dollars=100))
    act(REROLL)
    act(REROLL)
    legal = {py.table()[i][0] for i in np.flatnonzero(py.mask())}
    assert legal == {NEXT_ROUND} and np.asarray(py.base.action_masks(), dtype=bool).sum() > 1
    assert len(jor.decide(jol.snapshot_of(vec, 0)).moves) == 3
    pre = json.loads(vec._vec.wrapper_state_json(0))["wrapper"]["run"]  # noqa: SLF001
    nr = [i for i, e in enumerate(py.table()) if e[0] == NEXT_ROUND][0]
    L.step_async(np.array([nr]))                  # training route: three step_one_scripted moves, then NextRound
    _, r_L, d_L, _ = L.step_wait()
    rw, env = py.rw, py.env                       # evaluation route: AO1's exit, then the re-indexed NextRound
    fired = jor.fire(env, rw, DEAL, 0, 0)
    assert fired.swaps == 3 and fired.changed
    assert (rw._visit_actions, rw._agent_steps) == (2, pre["agent_steps"])   # noqa: SLF001 (the swaps counted nothing)
    _, r_p, te_p, tr_p, _ = env.step(jor.next_round_index(rw.action_table, env.action_masks()))
    assert py.game._g.state_hash() == vec._vec.state_hash(0) and vec.phase_of(0) == "blind_select"  # noqa: SLF001
    assert (float(r_L[0]), float(r_p), bool(d_L[0]), te_p, tr_p) == (0.0, 0.0, False, False, False)
    nat = json.loads(vec._vec.wrapper_state_json(0))["wrapper"]["run"]  # noqa: SLF001
    assert [nat[f] for f in RUN_FIELDS] == [getattr(rw, f) for f in PY_RUN_FIELDS]
    assert nat["agent_steps"] == pre["agent_steps"] + 1 and pre["visit_actions"] == 2
    assert (nat["forced_exits"], nat["visit_actions"], nat["credited_slot"]) == (1, 0, 1)
    assert "SwapJokersLeft" not in dict(nat["action_counts"]) and "SwapJokersLeft" not in rw._action_counts  # noqa: SLF001
    assert (vec.max_steps_of(0), vec._vec.configured_max_steps(0)) == (1003, 1000)  # noqa: SLF001
    L.close()


# ------------------------------------------------------------------------------------------------ trainer readback
def test_trainer_reads_back_reward_cap_and_max_steps():
    """Item 4: `check_effective_v3` compares the native env's own reward mode, visit cap and configured max_steps with
    the flags; a mismatch is named in the stop message, a match is not."""
    from sb3_contrib import MaskablePPO

    import train_ppo_baseline as tpb
    import v3_train as v3t
    from test_v3_trainer import BASE, ENV, parse
    from v3_policy import V3Policy
    args = parse([*BASE, "--n-steps", "32", "--reward", "v3", "--shop-visit-cap", "30"])
    for env_kw, named in ((dict(ENV, reward_mode="v3", shop_visit_cap=30), set()),
                          (dict(ENV), {"reward_mode", "shop_visit_cap"}),
                          (dict(ENV, reward_mode="v3", shop_visit_cap=30, max_steps=600), {"max_steps"})):
        rec = v3t.RecordingNativeVecEnv(["RB0", "RB1"], **env_kw)
        try:
            model = MaskablePPO(V3Policy, rec, n_steps=32, batch_size=64, n_epochs=2, device="cpu")
            with pytest.raises(SystemExit) as e:   # gamma and the layers differ anyway: the message lists every key
                tpb.check_effective_v3(model, args, v3t.schedules_of(args))
            msg = str(e.value)
            assert {k for k in ("reward_mode", "shop_visit_cap", "max_steps") if f"'{k}'" in msg} == named, msg
        finally:
            rec.close()
