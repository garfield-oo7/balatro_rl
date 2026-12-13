"""A pack that cannot be skipped (night 1 dead end, copy v3_0_s3, deal TRAIN3x1_40292; notes/decisions/v3/day1_dead_end.md).

jackdaw follows `G.FUNCS.can_skip_booster`: an Arcana or Spectral pack can be skipped only once its hand is dealt
(`packs.rs` `can_skip_booster`). With no cards in hand, every pack card that needs targets is unusable and SkipPack is
not legal. The states are injected on both routes (Python evaluation route and native training route) and compared.

- The route copy v3_0_s3 took (day1_dead_end.md): hand size 5 (Ectoplasm and Stuntman), a pack deals 5 cards, Immolate
  picked first destroys them all, the other picks need cards in hand, the joker is sold, nothing is legal. Under the v3
  reward a dead end is a loss (owner, 13 Dec: "count this as a loss, since the agent made a mistake that caused the
  game to go into a soft lock"): terminated, reward r_loss = -1, `run/dead_end` still recorded. Under the legacy reward
  it stays as before (truncated, the step term).
- A visit at its 30-move cap keeps only the exit (SkipPack in a pack). When the exit is not legal, the cap cannot be
  honoured, so the mask stays as it was before the cap; the agent can still sell, use or pick. Before day 1 both routes
  raised `visit cap: no legal action of type 7`, which would crash a training copy.
"""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("jackdaw._core")
pytest.importorskip("balatro_native")

import test_v3_actions as T  # noqa: E402
import test_v3_parity as P  # noqa: E402
from test_shop09_native import _strict  # noqa: E402

SELL_JOKER, PICK, SKIP_PACK = 9, 14, 7
TARGETED = ["c_death", "c_star", "c_strength", "c_aura", "c_chariot"]


class CappedPair(T.Pair):
    """Both routes with the v3 episode rules at a visit cap of `cap`."""

    def __init__(self, deal: int, cap: int, reward: str = "v3"):
        flags = dict(P.S3_FLAGS, shop_visit_cap=cap, reward_mode=reward)

        class Py(P.PyV3):
            def __init__(self):
                p = P.Py(**flags)
                self.version, self.env, self.rw, self.base, self.hs, self.sw = "v3", p.env, p.rw, p.base, p.hs, p.env

        class Nat(P.NatV3):
            def __init__(self):
                from native_env import make_native_env
                self.version, self.syncs, self.py = "v3", 0, None
                self.env = make_native_env(seed_prefix=P.PREFIX, **flags)
                self.nat = self.env.native

        self.py, self.nat = Py(), Nat()
        self.nat.py = self.py
        o_p, _ = self.py.reset(deal)
        o_n, _ = self.nat.env.reset(seed=deal)
        self.obs = self._same(o_p, o_n, f"reset {deal}")
        self.info = None


def stuck_pack(p: T.Pair, pack: list[str], jokers: list[str] = ()) -> None:
    """Deal 1097001's Small-blind tag opens a Mega Arcana (choose 2 of 5); then no hand, no deck, `pack` as its cards
    and `jokers` held."""
    T.to_pack(p)
    s = T.put(p.snap(), "pack_cards", pack)
    s["areas"]["hand"], s["areas"]["deck"] = [], []
    if jokers:
        s = T.add(s, list(jokers))
    p.inject(s)
    assert p.phase == "pack_opening" and not p.snap()["areas"]["hand"]


V3_LOSS, LEGACY_DEAD_END = (repr(-1.0), True, False), (repr(-0.02), False, True)


def dead_end_both(p: T.Pair, a: int, expect: tuple = V3_LOSS) -> dict:
    """Step `a` (past the table) on both routes: a dead end, equal on both, with (reward, terminated, truncated) =
    `expect`. Returns the native info."""
    out_p, out_n = p.py.env.step(a), p.nat.env.step(a)
    r_p, te_p, tr_p, i_p = out_p[1:]
    r_n, te_n, tr_n, i_n = out_n[1:]
    assert (repr(float(r_p)), te_p, tr_p) == (repr(float(r_n)), te_n, tr_n) == expect
    assert _strict(i_p) == _strict(i_n)
    assert i_n["run/won"] is False or i_n["run/won"] == 0
    return i_n


def immolate_route(p: T.Pair) -> None:
    """The observed route on deal 1097001 (held items set by injection; every move after that legal): Ectoplasm used
    (hand size 8 -> 7) with Stuntman held (-2: 5), the Small blind's Charm tag opens a Mega Arcana that deals 5 cards,
    Immolate (destroy 5 cards in hand) picked first of two, the Spectrals left need cards in hand, Stuntman sold: no
    hand, a full-but-for-5 deck, nothing legal."""
    s = p.snap()
    s["round_resets"]["blind_tags"]["Small"] = "tag_charm"
    p.inject(T.add(s, ["j_stuntman", "c_ectoplasm"]))
    p.step_type(11)                                                        # UseConsumable: Ectoplasm
    p.step_type(3)                                                         # SkipBlind: the Charm tag's pack
    s = p.snap()
    assert (p.phase, len(s["areas"]["hand"]), s["game"]["hand_size"]) == ("pack_opening", 5, 5)
    p.inject(T.put(s, "pack_cards", ["c_immolate", "c_medium", "c_trance", "c_sigil", "c_death"]))
    p.step_type(PICK, lambda e: e[1] == 0)                                 # Immolate
    s = p.snap()
    assert (len(s["areas"]["hand"]), len(s["areas"]["deck"]), s["pack"]["choices_remaining"]) == (0, 47, 1)
    assert [e[0] for e in p.table()] == [SELL_JOKER]                       # no pick, no skip: only the sale
    p.step_type(SELL_JOKER)
    assert p.phase == "pack_opening" and p.table() == [] and not p.mask().any()


def test_observed_route_dead_end_is_a_loss_under_the_v3_reward():
    p = CappedPair(T.DEAL + 1, cap=30)                   # the training rules: v3 reward, cap 30
    immolate_route(p)
    info = dead_end_both(p, 632)
    rec = info["run/dead_end"]
    assert (rec["phase"], rec["table_len"], rec["hand"], rec["hand_size"], rec["jokers"], rec["consumables"]) == (
        "pack_opening", 0, 0, 7, [], [])


def test_dead_end_under_the_legacy_reward_is_unchanged():
    """Ablation A's rules (legacy reward with the cap): still truncated with the step term, not a loss."""
    p = CappedPair(T.DEAL + 1, cap=30, reward="legacy")
    immolate_route(p)
    assert "run/dead_end" in dead_end_both(p, 632, LEGACY_DEAD_END)


def test_capped_visit_in_an_unskippable_pack_keeps_the_uncapped_mask():
    """Cap 1: the sell uses the visit's one move. SkipPack is not legal, so the capped mask is the uncapped one (the
    Hermit pick); then the Hermit pick, and with only targeted Tarots left the table is empty: a dead end."""
    p = CappedPair(T.DEAL + 1, cap=1)
    stuck_pack(p, ["c_hermit", *TARGETED[:4]], jokers=["j_joker"])
    assert sorted({e[0] for e, m in zip(p.table(), p.mask()) if m}) == [SELL_JOKER, PICK]
    p.step_type(SELL_JOKER)
    assert p.py.rw._capped() and p.phase == "pack_opening"  # noqa: SLF001
    legal = [p.table()[i] for i in np.flatnonzero(p.mask())]
    assert [e[0] for e in legal] == [PICK], legal
    p.step_type(PICK)
    assert p.phase == "pack_opening" and p.table() == []
    assert dead_end_both(p, 0)["run/dead_end"]["table_len"] == 0


def test_capped_visit_with_a_legal_skip_still_keeps_only_the_skip():
    """The cap is unchanged where its exit is legal: a dealt Arcana hand, cap 1, after one pick only SkipPack."""
    p = CappedPair(T.DEAL + 1, cap=1)
    T.to_pack(p)
    p.inject(T.put(p.snap(), "pack_cards", ["c_hermit", *TARGETED[:4]]))
    p.step_type(PICK)
    assert p.phase == "pack_opening"
    legal = [p.table()[i][0] for i in np.flatnonzero(p.mask())]
    assert legal == [SKIP_PACK], legal
