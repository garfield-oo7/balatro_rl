"""Round 31 (round31_plan.md v3 sections 2, 3 F1-F4 and 7; amendment A1): rule LD (scripts/ld_rule.py).

Fixtures are engine states on the shop09 fixture route (`tests/test_round29.route_state`: seeded S9H deals, a forced
boss at a set ante, snapshot edits; never a whole game). Every LD decision runs under the play loop's isolation check
(`rust_scripted_shop.isolation_state`)."""
from __future__ import annotations

import copy
import json
import random
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
pytest.importorskip("jackdaw._core")

import ld_rule as LD  # noqa: E402
import lhf_rule as L  # noqa: E402
import lookahead_hand_rule as lhr  # noqa: E402
from test_round29 import route_state, snapshot  # noqa: E402

LH_VAR = (8, 2, 4, False, 8)
DEAL = 980000


# ------------------------------------------------------------------------------------------------ fixtures
def state(boss: str = "bl_club", ante: int = 5, jokers=(), cards=(), hands: int = 1, discards: int = 1,
          chips: int | None = 10**7, n_hand: int = 8, edit=None):
    """A routed hand decision: `jokers` and `cards` (engine add specs) added after SelectBlind, the hand cut to its last
    `n_hand` cards, the round's hands and discards and the blind's chips set."""
    r = route_state(boss, ante=ante, chips=None)
    g = r.game._g  # noqa: SLF001
    for j in jokers:
        g.apply_setup(json.dumps({"op": "add", **({"key": j} if isinstance(j, str) else j)}))
    for spec in cards:
        g.apply_setup(json.dumps({"op": "add", **spec}))
    s = r.snap()
    s["areas"]["hand"] = s["areas"]["hand"][-n_hand:]
    s["current_round"].update(hands_left=hands, discards_left=discards)
    if chips is not None:
        s["blind"]["chips"] = chips
    if edit is not None:
        s = edit(s) or s
    r.inject(json.dumps(s))
    return r


def player(kind: str = "ld", k: int = 3, draws: int = 4, r=None):
    p = LD.LDHand(*LH_VAR, mode=True, draws=draws) if kind == "ld" else \
        LD.LDHand(*LH_VAR, mode="shadow", draws=draws) if kind == "shadow" else L.LHFHand(*LH_VAR)
    p.start(DEAL)
    p.k = k
    if r is not None:                                  # an F blind: the hooks saw it (as the play loop's tracker)
        p.tracker.token = L.Tracker.blind_token(snapshot(r))
    return p


def decide(r, p, mask=None, note=True):
    """One routed decision as the play loop makes it: isolation asserted around `choose`, then `note` when the rule
    returned an action. Returns (action, lh row without seconds, ld row or None)."""
    import rust_scripted_shop as rss
    d = snapshot(r)
    table = r.base._action_table  # noqa: SLF001
    m = r.mask() if mask is None else mask
    k0, n_ld = p.k, len(getattr(p, "ld_log", []))
    iso = rss.isolation_state(r.rw)
    a = p.choose(r.rw, d, table, m)
    assert rss.isolation_state(r.rw) == iso
    assert p.k == k0 + 1                               # super().choose exactly once
    row = ld = None
    if a is not None and note:
        a_net = (getattr(p, "last_ld", None) or {}).get("base_out", a)   # the network's index: the control's play
        p.note(DEAL, 10, k0, d, table, a_net, a, 1.0)
        row = {x: v for x, v in p.log[-1].items() if x != "seconds"}
        if len(getattr(p, "ld_log", [])) > n_ld:
            ld = p.ld_log[-1]
    return a, row, ld


def strip(ld: dict | None) -> dict | None:
    return None if ld is None else {k: v for k, v in ld.items() if k not in ("seconds",)}


def fa(r, a) -> tuple:
    t = r.base._action_table[a]  # noqa: SLF001
    return int(t.action_type), tuple(t.card_target or ())


# ------------------------------------------------------------------------------------------------ the decision rule
def test_ld_acts_at_a_trigger_and_logs_the_control_row():
    """F2 (a changed LD action) and F4 item 1: at an LH v2 trigger LD discards; the action is in the mask; the lh_log
    row is the control's (LHF on the same state); the ld_log row holds LD's executed action."""
    r = state()
    a_c, row_c, _ = decide(r, player("lhf"))
    a, row, ld = decide(r, player("ld"))
    assert fa(r, a_c)[0] == LD.PLAY and fa(r, a)[0] == LD.DISCARD and r.mask()[a]
    assert row == row_c and row["lh_type"] == LD.PLAY and row["best_value"] == 0.0 and row["hands_left"] == 1
    assert ld["row"] == "ld" and ld["reasons"] == [] and ld["acted"] == 1 and ld["path"] == "lh2"
    assert (ld["base_type"], ld["exec_type"]) == (LD.PLAY, LD.DISCARD)
    assert ld["level"] == "C1" and ld["u"] is not None and ld["u"] < ld["need"] and ld["u_route"] == "preview"
    assert ld["u"] == row["best_score"]                # static board: U is LH's own preview total
    assert tuple(ld["chosen"]) == fa(r, a)[1] and [list(t) for t, _ in [(c[0], c[1]) for c in ld["cands"]]]
    assert ld["evals"] == 4 * len(ld["cands"]) and ld["ld_seeds"] == ld["evals"]


def test_shadow_differs_from_act_only_in_the_returned_index():
    r = state()
    a_c, row_c, _ = decide(r, player("lhf"))
    a_s, row_s, ld_s = decide(r, player("shadow"))
    a_a, row_a, ld_a = decide(r, player("ld"))
    assert a_s == a_c and row_s == row_c == row_a
    diff = {k for k in ld_s if k != "seconds" and ld_s[k] != ld_a[k]}
    assert diff == {"mode", "exec_type", "exec_targets", "acted", "exec_index"}
    assert (ld_s["would_type"], ld_s["would_targets"]) == (ld_a["exec_type"], ld_a["exec_targets"])


def test_candidates_c1_bell_rule_c2_and_first_largest():
    """Plan 2.6: C1 from keep sets (a forced card in K is discarded too when the discard stays at 5 or fewer), else C2
    (hand minus c, plus the forced card), else the first offered discard with the most cards, in table order."""
    disc = {(1, 3, 4, 5): 10, (3, 4, 5): 11, (0, 1): 12, (2, 3, 4): 13, (1, 2, 4): 14}
    assert LD.candidates(6, [(0, 1, 2)], (0,), disc, None) == ([(3, 4, 5)], "C1")
    assert LD.candidates(6, [(0, 1, 2)], (0,), disc, 1) == ([(1, 3, 4, 5)], "C1")   # K \ {f}: f discarded
    assert LD.candidates(8, [(0, 1, 2)], (0,), {(1, 3, 4, 5): 1}, 1) == ([(1, 3, 4, 5)], "first_largest")  # 6: no C1
    assert LD.candidates(8, [(0, 1, 2)], (0,), {}, 1) == ([], "")
    assert LD.candidates(5, [(0, 1, 2, 3)], (2, 3, 4), {(0, 1): 7}, None) == ([(0, 1)], "C2")
    assert LD.candidates(5, [], (1, 2, 3), {(0, 1, 4): 7}, 1) == ([(0, 1, 4)], "C2")   # (hand \ c) | {f}
    assert LD.candidates(5, [], (0, 1, 2, 3, 4), disc, None) == ([(1, 3, 4, 5)], "first_largest")
    assert LD.candidates(5, [], (0, 1, 2, 3, 4), {(0, 1): 1, (2, 3): 2}, None) == ([(0, 1)], "first_largest")
    assert LD.pick({(0, 1): 0.5, (2,): 0.5, (1,): 0.5, (3, 4): 0.75}) == (3, 4)
    assert LD.pick({(0, 1): 0.5, (2,): 0.5, (1,): 0.5}) == (1,)


# ------------------------------------------------------------------------------------------------ F1
def test_f1_lhf_plain_all_zero_is_lh_v2s_all_zero():
    """F1: LHF's plain path searches with LH v2's own `options` (not overridden) and logs `best_value` as the maximum
    over those options; on an all-zero fixture both paths log 0, both are LD candidates, and LD acts on both."""
    assert L.LHFLook.options is L._LV2.options        # noqa: SLF001
    r_f = state("bl_mark", ante=5, edit=lambda s: [c.update(facing="front") for c in s["areas"]["hand"]] and s)
    p = player("ld", r=r_f)
    a_f, row_f, ld_f = decide(r_f, p)
    assert p.last_f["path"] == "plain" and row_f["lhf"] == 1 and row_f["path"] == "plain"
    assert row_f["best_value"] == 0.0 and ld_f["row"] == "ld" and ld_f["path"] == "plain"
    pub = L.project(snapshot(r_f), [], True, True, None)
    import rust_score as rs
    play, disc = L.offered(r_f.base._action_table, r_f.mask(), None)  # noqa: SLF001
    with rs.rng_context("independent", lhr.seed_base(lhr.LH_SEED, 3)):
        _, info = L.decide_plain(pub, 3, r_f.game, play, disc, 8, 2)
    assert info["best_value"] == 0.0 and info["n_cand"] >= 2
    r = state()
    _, row, ld = decide(r, player("ld"))
    assert row["best_value"] == 0.0 and ld["path"] == "lh2" and ld["row"] == "ld"


# ------------------------------------------------------------------------------------------------ F2
def test_f2_step_asides_write_no_ld_row_and_advance_k_once():
    """F2: LH v2's step-aside (gate F at an Ante 8 Wheel) and LHF's (gate J at an Ante 5 F blind) return None; no ld
    row; `k` advances once."""
    r8 = state("bl_wheel", ante=8)
    p = player("ld")
    a, _, _ = decide(r8, p)
    assert a is None and p.last_reason == "gate_f" and p.ld_log == [] and p.last_ld is None

    def acorn(s):
        for c in s["areas"]["hand"]:
            c["facing"] = "front"
        s["areas"]["jokers"][0]["facing"] = "back"
    r5 = state("bl_wheel", ante=5, jokers=("j_joker",), edit=acorn)
    p = player("ld", r=r5)
    a, _, _ = decide(r5, p)
    assert a is None and p.last_f == {"aside": "gate_j", "k": 3} and p.ld_log == []


def test_f2_hidden_path_candidate_gets_an_audit_decline_row():
    """The readout's hidden-path audit row: an LHF hidden-path all-zero play declines with reason `hidden` and no U."""
    r = state("bl_house", ante=5)
    if not any(c.get("facing") == "back" for c in snapshot(r)["areas"]["hand"]):
        s = r.snap()
        s["areas"]["hand"][0]["facing"] = "back"
        r.inject(json.dumps(s))
    p = player("ld", r=r)
    a, row, ld = decide(r, p)
    assert p.last_f["path"] == "hidden"
    if row["best_value"] != 0.0 or fa(r, a)[0] != LD.PLAY:
        pytest.skip(f"the hidden fixture's search is not an all-zero play ({row['best_value']}, {fa(r, a)})")
    assert ld["row"] == "declined" and ld["reasons"] == ["hidden"] and ld["u"] is None and ld["acted"] == 0
    hand = snapshot(r)["areas"]["hand"]                  # F6: the hand at every candidate state, face-down as None
    assert len(ld["hand"]) == len(hand) and [x is None for x in ld["hand"]] == [c.get("facing") == "back" for c in hand]


def test_candidate_predicate_needs_an_exact_all_zero_play():
    p = player("ld")
    p.last_reason, p.last_f = "", None
    tab = [type("T", (), {"action_type": 0, "card_target": (0,)})(), type("T", (), {"action_type": 1, "card_target": (1,)})()]
    d = {"current_round": {"hands_left": 1, "discards_left": 2}}
    p.last_options = [(("play", (0,)), 0.0), (("discard", (1,)), 0.0)]
    assert p.candidate(d, tab, 0) and not p.candidate(d, tab, 1) and not p.candidate(d, tab, None)
    p.last_options = [(("play", (0,)), 0.0), (("discard", (1,)), 1 / 64)]
    assert not p.candidate(d, tab, 0)
    p.last_options = []
    assert not p.candidate(d, tab, 0)
    p.last_options = [(("play", (0,)), 0.0)]
    assert not p.candidate({"current_round": {"hands_left": 2, "discards_left": 2}}, tab, 0)
    assert not p.candidate({"current_round": {"hands_left": 1, "discards_left": 0}}, tab, 0)
    p.last_reason = "suppressed"
    assert not p.candidate(d, tab, 0)


# ------------------------------------------------------------------------------------------------ F4
@pytest.mark.parametrize("case", ["mr_bones", "mr_bones_debuffed", "the_hook", "no_offered_discard"])
def test_f4_7_declines_return_the_control_action(case):
    """F4 items 6-7: LD declines on Mr. Bones (debuffed or not), The Hook and an empty offered_disc; the action, k,
    seeds and the lh row are the control's; U is still computed for the audit except at The Hook."""
    kw = {}
    if case.startswith("mr_bones"):
        kw["jokers"] = ("j_mr_bones",)
        if case == "mr_bones_debuffed":
            kw["edit"] = lambda s: s["areas"]["jokers"][0].update(debuff=True) or s
    if case == "the_hook":
        kw["boss"] = "bl_hook"
    r = state(**kw)
    mask = None
    if case == "no_offered_discard":
        mask = r.mask().copy()
        for j, t in enumerate(r.base._action_table):  # noqa: SLF001
            if int(t.action_type) == LD.DISCARD:
                mask[j] = False
    pc, pl = player("lhf"), player("ld")
    a_c, row_c, _ = decide(r, pc, mask)
    a, row, ld = decide(r, pl, mask)
    assert a == a_c and row == row_c and pl.k == pc.k and pl.seeds_used == pc.seeds_used
    want = {"mr_bones": "mr_bones", "mr_bones_debuffed": "mr_bones", "the_hook": "the_hook",
            "no_offered_discard": "no_offered_discard"}[case]
    assert ld["row"] == "declined" and want in ld["reasons"] and ld["acted"] == 0
    assert (ld["u"] is None) == (case == "the_hook")
    assert len(ld["hand"]) == len(snapshot(r)["areas"]["hand"]) and all(x is not None for x in ld["hand"])


def test_f4_7_declines_when_u_reaches_need():
    """F4 item 7: U at or above need declines. A Space Joker whose odds are 10^6 (no preview levels the hand up; the
    high board's N = 10^9 always does), an empty draw pile (every discard keeps a subset, so the search is all zero)
    and need one above LH's preview total."""
    def empty(s):
        s["areas"]["deck"] = []
        s["areas"]["jokers"][0]["ability"]["extra"] = 10**6
        return s
    r = state(jokers=("j_space",), edit=empty)
    p0 = player("lhf")
    decide(r, p0)
    s = r.snap()
    s["blind"]["chips"] = int(s["game"].get("chips", 0)) + int(p0.last_best[1]) + 1
    r.inject(json.dumps(s))
    a, row, ld = decide(r, player("ld"))
    assert row["best_value"] == 0.0 and ld["u_route"] == "high"
    assert ld["u"] >= ld["need"] and ld["reasons"] == ["u_at_or_above_need"] and ld["row"] == "declined"
    assert fa(r, a)[0] == LD.PLAY


def test_f4_6_non_trigger_decision_is_untouched():
    """F4 item 6: at a non-trigger decision (the play clears) LD writes nothing and k, seeds and the row match."""
    r = state(chips=5)
    pc, pl = player("lhf"), player("ld")
    a_c, row_c, _ = decide(r, pc)
    a, row, ld = decide(r, pl)
    assert (a, row, ld, pl.k, pl.seeds_used) == (a_c, row_c, None, pc.k, pc.seeds_used) and pl.ld_log == []


def test_f4_1_bell_forced_card_in_every_ld_action():
    """F4 item 1: under Cerulean Bell (Ante 8, LH v2's path) LD's discard is legal and holds the forced card."""
    r = state("bl_final_bell", ante=8, n_hand=8)
    forced = r.rw.forced_card_index()
    assert forced is not None
    a, _, ld = decide(r, player("ld"))
    assert ld["row"] == "ld" and r.mask()[a] and forced in fa(r, a)[1] and fa(r, a)[0] == LD.DISCARD
    assert all(forced in t for t, _ in ld["cands"])


def _ld_view(ld):
    return {k: ld[k] for k in ("row", "reasons", "u", "cands", "level", "chosen", "exec_targets", "evals", "ld_seeds")}


@pytest.mark.parametrize("change", ["equal_keys", "shuffle", "nonpublic", "rng_streams"])
def test_f4_2_3_public_inputs_only(change):
    """F4 items 2-3: permuting equal-key pile cards, shuffling the whole unseen pile, changing nonpublic card fields
    (times_played, original-suit metadata, hands_played_at_create) and changing the live RNG streams leave LD's
    candidates, scores and choice unchanged."""
    def dups(s):                                       # two equal-key pairs in the pile (a copied front and base)
        deck = s["areas"]["deck"]
        for a, b in ((0, 1), (2, 3)):
            for f in ("base", "front", "center", "seal", "edition", "ability", "debuff"):
                deck[b][f] = copy.deepcopy(deck[a][f])
        return s
    base = state(jokers=("j_misprint",), edit=dups)
    _, _, ld0 = decide(base, player("ld"))
    s = base.snap()
    deck = s["areas"]["deck"]
    if change == "equal_keys":
        by = {}
        for i, c in enumerate(deck):
            by.setdefault(json.dumps(L.public_key(c), default=list), []).append(i)
        pairs = [v for v in by.values() if len(v) >= 2]
        assert pairs, "no equal-key pile cards in the fixture"
        for v in pairs:
            cards = [deck[i] for i in v]
            for i, c in zip(v, cards[::-1]):
                deck[i] = c
    elif change == "shuffle":
        random.Random(7).shuffle(deck)
    elif change == "nonpublic":
        for c in deck + s["areas"]["hand"]:
            c["base"]["times_played"] = 3
            c["base"]["suit_nominal_original"] = 0.5
            c["ability"]["hands_played_at_create"] = 9
    else:
        import rust_score as rs
        s["rng"] = rs.fresh_rng("CHANGED")
        s["rng"]["streams"] = {"misprint": 0.123456, "lucky_mult": 0.5}
        s["run"]["seed"] = "CHANGED"
    base.inject(json.dumps(s))
    _, _, ld1 = decide(base, player("ld"))
    assert _ld_view(ld1) == _ld_view(ld0)


def test_f4_2_short_and_empty_pool_follow_the_rule(monkeypatch):
    """F4 item 2: each draw takes min(len(discard), len(pool)) pool cards; an empty pool draws none; an empty new hand
    scores 0 with no preview."""
    p = player("ld", draws=3)
    hand = [f"h{i}" for i in range(5)]
    seen = []

    def best(live, nh, combos):
        seen.append(list(nh))
        return combos[0], 10
    monkeypatch.setattr(LD.lhr, "honest_best_play", best)
    monkeypatch.setattr(LD.pv, "structural_combos_v2", lambda nh: [(0,)])
    sc, n = p.rank(None, hand, ["p0", "p1"], [(0, 1, 2), (3,)], 20, 5)
    assert n == 6 and all(len(x) == 4 for x in seen[:3]) and all(len(x) == 5 for x in seen[3:])
    assert all(x[:2] == ["h3", "h4"] and set(x[2:]) <= {"p0", "p1"} for x in seen[:3])
    assert sc == {(0, 1, 2): 0.5, (3,): 0.5}
    seen.clear()
    sc, n = p.rank(None, hand, [], [(0, 1, 2, 3, 4), (0,)], 20, 5)
    assert sc[(0, 1, 2, 3, 4)] == 0.0 and all(len(x) == 4 for x in seen) and len(seen) == 3


def test_f4_5_every_ld_scorer_is_independent_in_lds_span(monkeypatch):
    """F4 item 5: every Scorer LD builds takes a NOPEEK seed from LD's own span (independent mode, never copy mode);
    LH's builds stay in LH's span; the counts match the logged seeds."""
    import rust_score as rs
    seeds = []
    orig = rs.Scorer.__init__

    def init(self, *a, **kw):
        orig(self, *a, **kw)
        seeds.append((rs.rng_mode(), self.seed))
    r = state(jokers=("j_misprint",))                  # the fixture's own observation previews come before the patch
    monkeypatch.setattr(rs.Scorer, "__init__", init)
    p = player("ld", k=4)
    _, row, ld = decide(r, p)
    assert all(m == "independent" and s is not None for m, s in seeds)
    n = [int(s[len("NOPEEK"):]) for _, s in seeds]
    ld_base, lh_base = lhr.seed_base(LD.LD_SEED, 4), lhr.seed_base(lhr.LH_SEED, 4)
    assert sum(ld_base <= x < ld_base + lhr.SEED_SPAN for x in n) == ld["ld_seeds"] > 0
    assert sum(lh_base <= x < lh_base + lhr.SEED_SPAN for x in n) == row["seeds"]
    assert len(n) == ld["ld_seeds"] + row["seeds"]


def test_config_and_module_hash():
    c = LD.config(True)
    assert c["mode"] == "act" and c["seed"] == 909540 == lhr.LH_SEED + 31 and c["draws"] == 16
    assert c["module_sha256"] == LD.module_sha256() and LD.config("shadow")["mode"] == "shadow"
    assert lhr.seed_base(LD.LD_SEED, 0) > lhr.seed_base(lhr.LH_SEED + 29, 10**4)
    with pytest.raises(ValueError):
        LD.config(False)


# ------------------------------------------------------------------------------------------------ F3(a-b)
# Each named source class: a board and hand holding it, a play c that reaches it, and whether its total is random
# (a roll class must show more than one total over the forced outcomes, or the fixture proves nothing).
LUCKY = {"enhancement": "m_lucky"}
F3_CLASSES = {
    "misprint": (("j_misprint",), [{"key": "S_9"}, {"key": "H_9"}], "bl_club", True),
    "bloodstone": (("j_bloodstone",), [{"key": "H_9"}, {"key": "H_K"}], "bl_club", True),
    "space_joker": (("j_space",), [{"key": "S_9"}, {"key": "D_9"}], "bl_club", True),
    "lucky_mult_money": ((), [{"key": "S_9", **LUCKY}, {"key": "H_9", **LUCKY}], "bl_club", True),
    "lucky_cat": (("j_lucky_cat",), [{"key": "S_9", **LUCKY}, {"key": "H_9", **LUCKY}], "bl_club", True),
    "business_card": (("j_business",), [{"key": "S_K"}, {"key": "H_K"}], "bl_club", False),
    "reserved_parking": (("j_reserved_parking",), [{"key": "S_9"}, {"key": "H_9"}], "bl_club", False),
    "bull_business": (("j_business", "j_bull"), [{"key": "S_K"}, {"key": "H_K"}], "bl_club", True),
    "bull_parking": (("j_reserved_parking", "j_bull"), [{"key": "S_9"}, {"key": "H_9"}], "bl_club", True),
    "bull_lucky_money": (("j_bull",), [{"key": "S_9", **LUCKY}, {"key": "H_9", **LUCKY}], "bl_club", True),
    "bootstraps_lucky_money": (("j_bootstraps",), [{"key": "S_9", **LUCKY}, {"key": "H_9", **LUCKY}], "bl_club", True),
    "bootstraps_business": (("j_business", "j_bootstraps"), [{"key": "S_K"}, {"key": "H_K"}], "bl_club", True),
    "bootstraps_parking": (("j_reserved_parking", "j_bootstraps"), [{"key": "S_9"}, {"key": "H_9"}], "bl_club", True),
    "oops_all_6s": (("j_oops", "j_bull"), [{"key": "S_9", **LUCKY}, {"key": "H_9", **LUCKY}], "bl_club", True),
    "8_ball": (("j_8_ball",), [{"key": "S_8"}, {"key": "H_8"}], "bl_club", False),
    "glass_in_hand": ((), [{"key": "S_9", "enhancement": "m_glass"}, {"key": "H_9"}], "bl_club", False),
    "acrobat": (("j_acrobat",), [{"key": "S_9"}, {"key": "H_9"}], "bl_club", False),
    "dusk": (("j_dusk",), [{"key": "S_9"}, {"key": "H_9"}], "bl_club", False),
    "the_tooth": ((), [{"key": "S_9"}, {"key": "H_9"}], "bl_tooth", False),
    "the_ox": ((), [{"key": "S_9"}, {"key": "H_9"}], "bl_ox", False),
    "matador_outside_hook": (("j_matador", "j_bull"), [{"key": "S_9"}, {"key": "H_9"}], "bl_club", False),
    "red_seal_lucky": ((), [{"key": "S_9", "seal": "Red", **LUCKY}, {"key": "H_9", **LUCKY}], "bl_club", True),
    "hack_lucky": (("j_hack",), [{"key": "S_4", **LUCKY}, {"key": "H_4", **LUCKY}], "bl_club", True),
    "sock_and_buskin_lucky": (("j_sock_and_buskin",), [{"key": "S_K", **LUCKY}, {"key": "H_K", **LUCKY}], "bl_club", True),
    "mime_parking": (("j_mime", "j_reserved_parking", "j_bull"), [{"key": "S_9"}, {"key": "H_9"}], "bl_club", True),
    "blueprint_misprint": (("j_blueprint", "j_misprint"), [{"key": "S_9"}, {"key": "H_9"}], "bl_club", True),
    "brainstorm_misprint": (("j_misprint", "j_brainstorm"), [{"key": "S_9"}, {"key": "H_9"}], "bl_club", True),
}
HELD = [{"key": "D_K"}, {"key": "C_Q"}, {"key": "D_J"}, {"key": "C_3"}]   # held face cards (Reserved Parking, Mime)
N_OUTCOMES = 200


@pytest.mark.parametrize("name", sorted(F3_CLASSES))
def test_f3_ab_high_bound_covers_forced_roll_outcomes(name):
    """F3(a-b): U (LD's own bound, its own context) is at least the play's total on every one of 200 boards whose chance
    rolls come from 200 distinct NOPEEK streams (the official wheel has no roll_bound; each Scorer's board RNG is
    built from its seed string alone); equal to it on a static deterministic board; a roll class shows several
    totals. Dollars are set so that Bull and Bootstraps read in-hand money."""
    import rust_score as rs
    jokers, played, boss, rolls = F3_CLASSES[name]

    def money(s):
        s["game"]["dollars"] = 12
        return s
    r = state(boss, jokers=jokers, cards=played + HELD, n_hand=len(played) + len(HELD), chips=10**9, edit=money)
    d = snapshot(r)
    c = tuple(range(len(played)))
    with rs.rng_context("independent", lhr.seed_base(LD.LD_SEED, 1)):
        v, live, hand, _ = LD.public_board(r.game, d, None)
        pre = rs.Scorer(live.node(hand), hand, view="honest").total(c)
        u, route = LD.bound(live, hand, v, c, float(pre))
    totals = []
    for i in range(N_OUTCOMES):
        with rs.rng_context("independent", 7 * 10**12 + i * 10**7):
            totals.append(int(rs.Scorer(live.node(hand), hand, view="honest").total(c)))
    assert all(t <= u for t in totals), (name, u, max(totals))
    if route == "preview":
        assert set(totals) == {int(u)}, (name, u, sorted(set(totals)))
    if rolls:
        assert len(set(totals)) > 1, (name, sorted(set(totals)))
        assert route == "high"


# ------------------------------------------------------------------------------------------------ arms and identity (section 7)
BASE, ACT, SHADOW = "LHF2RR78AOa4", "LHF2RR78LDAOa4", "LHF2RR78LDsAOa4"


def test_arms_are_the_baseline_plus_ld_and_keep_ao():
    import rust_scripted_shop as rss
    assert rss.ARMS[ACT] == {**rss.ARMS[BASE], "ld": True} and rss.ARMS[SHADOW] == {**rss.ARMS[BASE], "ld": "shadow"}
    assert rss.ARMS[ACT]["ao"] is True and rss.ld_arm(ACT) and rss.ld_arm(SHADOW) and not rss.ld_arm(BASE)
    assert [a for a, v in rss.ARMS.items() if v.get("ld")] == [ACT, SHADOW]
    assert rss.ROUND31_ARMS == (ACT, SHADOW)
    assert rss.ARM_THRESHOLDS[ACT] == rss.ARM_THRESHOLDS[SHADOW] == rss.ARM_THRESHOLDS.get(BASE, rss.THRESHOLDS)
    for arm, mode in ((ACT, True), (SHADOW, "shadow")):
        c = rss.ShopController(arm)
        assert type(c.lh_player).__name__ == "LDHand" and c.lh_player.ld_mode == mode and c.lhf and c.ld
        assert c.th == rss.ShopController(BASE).th
    assert not rss.ShopController(BASE).ld


def test_ld_identity_block_and_streams(monkeypatch):
    import rust_shop_panel as rsp
    monkeypatch.setattr(rsp, "check_trained_version", lambda p: None)
    path, flags = "tests/test_round31.py", {"actions": 640}
    x = rsp.identity(path, flags, BASE)
    for arm, mode in ((ACT, True), (SHADOW, "shadow")):
        y = rsp.identity(path, flags, arm)
        assert {k: v for k, v in y.items() if k != "ld"} == x and "ld" not in x
        assert y["ld"] == LD.config(mode) and y["ld"]["module_sha256"] == LD.module_sha256()
        assert rsp.arm_streams(arm) == (*rsp.arm_streams(BASE), "ld_log")


def test_ld_rule_is_never_imported_for_the_baseline():
    import subprocess
    code = ("import sys; sys.path.insert(0, 'scripts'); import rust_scripted_shop as rss, rust_shop_panel as rsp; "
            "rsp.check_trained_version = lambda p: None; c = rss.ShopController('LHF2RR78AOa4'); "
            "rsp.identity('tests/test_round31.py', {'actions': 640}, 'LHF2RR78AOa4'); "
            "assert 'ld_rule' not in sys.modules, 'imported'; "
            "c2 = rss.ShopController('LHF2RR78LDAOa4'); assert 'ld_rule' in sys.modules and c2.ld; print('ok')")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert out.returncode == 0 and out.stdout.strip() == "ok", out.stderr[-2000:]


def test_ao_route_pin_names_round31():
    import test_ao_rule as T
    assert "ROUND31_ARMS" in T.PINNED_ROUTES and "ROUND31_ROUTE_ARMS" in T.PINNED_ROUTES


# ------------------------------------------------------------------------------------------------ admission (route P)
AG = ("shop13c_s1+ov2", "shop13c_s2+ov2", "shop13c_s3+ov2")


def admit(monkeypatch, lists: dict[str, list[tuple[str, int]]], pin: bool = True):
    """Set the Round 31 admission the dispatcher would pass, with the test lists' sha256 pinned (or not)."""
    import hashlib
    import rust_scripted_shop as rss
    for e in (rss.ROUND29_ADMISSION_ENV, rss.ROUND30_ADMISSION_ENV, rss.ROUND28_ADMISSION_ENV):
        monkeypatch.delenv(e, raising=False)
    docs, pins = [], {}
    for name, pairs in lists.items():
        sha = hashlib.sha256(rss.round31_list_text(pairs).encode()).hexdigest()
        docs.append({"name": name, "sha256": sha, "pairs": [list(p) for p in pairs]})
        pins[name] = sha
    monkeypatch.setattr(rss, "ROUND31_LIST_SHA256", pins if pin else {})
    monkeypatch.setenv(rss.ROUND31_ADMISSION_ENV, json.dumps({"route": "P", "lists": docs}))


def refused(fn) -> bool:
    try:
        fn()
    except SystemExit:
        return True
    return False


def test_ld_arms_refused_everywhere_without_the_admission(monkeypatch):
    import rust_scripted_shop as rss
    for e in (rss.ROUND29_ADMISSION_ENV, rss.ROUND30_ADMISSION_ENV, rss.ROUND31_ADMISSION_ENV):
        monkeypatch.delenv(e, raising=False)
    for arm in (ACT, SHADOW):
        for deal in (980000, 980500, 980999, 981000, 983000, 953000, 100000, 963000, 909451):
            assert refused(lambda: rss.admit_deal(deal, arm, AG[0])), (arm, deal)
    assert rss.ROUND30_RESERVED == (983000, 985999) and rss.ROUND30_HELD == (953000, 955999)


def test_route_p_admits_exactly_the_pinned_lists_and_arms(monkeypatch):
    import rust_scripted_shop as rss
    admit(monkeypatch, {"smoke": [(AG[0], 980010), (AG[1], 980020)], "shadow": [(AG[2], 980030)],
                        "pilot_01_a8_boss": [(AG[0], 980040)]})
    ok = lambda arm, d, ag: not refused(lambda: rss.admit_deal(d, arm, ag))  # noqa: E731
    assert ok(ACT, 980010, AG[0]) and ok(ACT, 980020, AG[1]) and ok(ACT, 980040, AG[0])
    assert ok(SHADOW, 980030, AG[2])
    assert not ok(ACT, 980010, AG[1])                  # the named copy only
    assert not ok(ACT, 980011, AG[0])                  # a deal off the lists
    assert not ok(SHADOW, 980010, AG[0])               # the smoke list is the LD arm's, not the shadow's
    assert not ok(ACT, 980030, AG[2])                  # the shadow list is the shadow arm's
    assert not ok(BASE, 980010, AG[0])                 # route P plays the two LD arms only (Round 29 refusal stands)
    assert not ok("LH2RR78AOa4", 980010, AG[0])


def test_route_p_refuses_outside_its_range_and_unpinned_lists(monkeypatch):
    import rust_scripted_shop as rss
    admit(monkeypatch, {"pilot_01_a8_boss": [(AG[0], 983000), (AG[0], 953000), (AG[0], 100000), (AG[0], 981000),
                                             (AG[0], 980050)]})
    for d in (983000, 953000, 100000, 981000):
        assert refused(lambda: rss.admit_deal(d, ACT, AG[0])), d
    assert not refused(lambda: rss.admit_deal(980050, ACT, AG[0]))
    admit(monkeypatch, {"smoke": [(AG[0], 980010)]}, pin=False)
    assert refused(lambda: rss.admit_deal(980010, ACT, AG[0]))   # a list whose sha256 is not pinned admits nothing
    admit(monkeypatch, {"smoke": [(AG[0], 980010)]})
    env = json.loads(__import__("os").environ[rss.ROUND31_ADMISSION_ENV])
    env["lists"][0]["pairs"].append([AG[0], 980011])              # pairs edited after pinning: refused
    monkeypatch.setenv(rss.ROUND31_ADMISSION_ENV, json.dumps(env))
    assert refused(lambda: rss.admit_deal(980011, ACT, AG[0])) and refused(lambda: rss.admit_deal(980010, ACT, AG[0]))


def test_route_p_turns_hand_event_steps_on(monkeypatch):
    import rust_shop_panel as rsp
    for e in ("ROUND29_ADMISSION", "ROUND30_ADMISSION", "ROUND31_ADMISSION"):
        monkeypatch.delenv(e, raising=False)
    assert not rsp.route_records()["steps"] and not rsp.route_records()["trace"]
    admit(monkeypatch, {"smoke": [(AG[0], 980010)]})
    assert rsp.route_records() == {"steps": True, "trace": True}


def test_shop_event_carries_the_live_step_only_when_asked():
    import rust_scripted_shop as rss

    class Snap:
        raw = {"round_resets": {"ante": 6}, "dollars": 7, "current_round": {}}

    class FA:
        action_type, entity_target = 6, None
    e0 = rss.event(Snap(), "shop", FA(), 980010, "")
    e1 = rss.event(Snap(), "shop", FA(), 980010, "", step=123)
    assert "step" not in e0 and e1 == {**e0, "step": 123}


# ------------------------------------------------------------------------------------------------ lists
LISTS = ROOT / "notes" / "decisions" / "rust_port" / "round31" / "lists"


def test_committed_lists_are_the_pinned_lists():
    """Every committed list file hashes to its manifest entry and to the admission's pinned sha256; sizes are the
    plan's; the pilot cells are disjoint and cover the smoke; the shadow's 30 screened-out games are screen games."""
    import hashlib
    import rust_scripted_shop as rss
    man = json.loads((LISTS / "manifest.json").read_text())
    assert {n[:-4] for n in man["files"]} == set(rss.ROUND31_LIST_SHA256)
    read = {}
    for n, v in man["files"].items():
        raw = (LISTS / n).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == v["sha256"] == rss.ROUND31_LIST_SHA256[n[:-4]]
        pairs = [tuple(x.split()) for x in raw.decode().splitlines()]
        assert len(pairs) == v["games"] == len(set(pairs))
        read[n[:-4]] = {(a, int(d)) for a, d in pairs}
    sizes = {n: len(v) for n, v in read.items()}
    assert (sizes["shadow"], sizes["smoke"], sizes["screen"]) == (467, 36, 60)
    pilot = [v for n, v in read.items() if n.startswith("pilot_")]
    assert len(pilot) == 14 and sum(map(len, pilot)) == 1245 == len(set().union(*pilot))
    assert read["smoke"] <= set().union(*pilot) and not (read["screen"] & set().union(*pilot))
    shadow = read["shadow"]
    assert len(shadow - set().union(*pilot)) == 30 and shadow - set().union(*pilot) <= read["screen"]
    assert all(980000 <= d <= 980999 for v in read.values() for _, d in v)


def test_lists_regenerate_from_the_world():
    """The list script rebuilds every committed byte from the pinned world (skipped where the archive is absent)."""
    import round30_check as r30
    if not r30.ARCHIVE.exists():
        pytest.skip(f"no Round 29 archive at {r30.ARCHIVE}")
    import round31_lists
    assert round31_lists.main(["--out", str(LISTS), "--check"]) == 0


# ------------------------------------------------------------------------------------------------ F5 capture and timer
def test_shadow_capture_retimes_to_the_same_ld_result(tmp_path, monkeypatch):
    """F5: the shadow saves each would-act state; LD's computation re-run alone on the capture (single thread, the live
    game rebuilt from the snapshot) gives the logged U, candidates, scores and choice. The acting arm saves nothing."""
    import gzip
    monkeypatch.setenv(LD.CAPTURE_ENV, str(tmp_path))
    r = state(jokers=("j_misprint",))
    _, _, ld = decide(r, player("shadow"))
    files = list(tmp_path.glob("*.json.gz"))
    assert len(files) == 1 and files[0].name == f"{DEAL}_10.json.gz"
    doc = json.loads(gzip.open(files[0], "rt").read())
    sec, res = LD.time_capture(doc, draws=4)
    assert sec > 0 and json.loads(json.dumps(res)) == {k: ld[k] for k in ("u", "level", "chosen", "evals", "cands")}
    decide(r, player("ld"))
    assert len(list(tmp_path.glob("*.json.gz"))) == 1


def test_screen_validates_archive_row_fields_first():
    """F2: a missing or mistyped field the screen reads stops it before any list is built."""
    import round31_lists
    row = {"step": 5, "k": 1, "ante": 6, "blind_key": "bl_club", "hands_left": 1, "discards_left": 2, "lh_type": 0,
           "n_face_down": 0, "best_value": 0.0, "best_score": 10.0, "need": 99}
    g = {"lh_log": [row], "blinds": [{"ante": 6, "entry_step": 1, "end_step": 6, "blind_no": 16}]}
    assert round31_lists.field_failures((1, 980000), g) == []
    for f, v in (("best_value", None), ("hands_left", "1"), ("step", True)):
        assert round31_lists.field_failures((1, 980000), {**g, "lh_log": [{**row, f: v}]})
    with pytest.raises(SystemExit):
        round31_lists.classify({(1, 980000): {**g, "lh_log": [{**row, "need": None}]}})
    # code review r1 item 2: the LHF markers the plain test reads (path, m_size, lhf) are validated first
    f_row = {**row, "lhf": 1, "path": "plain", "m_size": 0}
    assert round31_lists.field_failures((1, 980000), {**g, "lh_log": [f_row]}) == []
    assert round31_lists.field_failures((1, 980000), {**g, "lh_log": [{**f_row, "path": "hidden", "n_face_down": 2}]}) == []
    for bad in ({**f_row, "path": "Hidden"}, {**f_row, "m_size": None}, {**f_row, "m_size": "0"}, {**f_row, "lhf": 0},
                {**f_row, "m_size": -1}, {**row, "m_size": 0}, {**row, "lhf": 1}, {**row, "path": None}):
        assert round31_lists.field_failures((1, 980000), {**g, "lh_log": [bad]}), bad


def test_excluded_class_declines_with_no_bound(monkeypatch):
    """F3(c): a board in an excluded class (by amendment) has no finite bound claim: LD returns the control's action
    with the exclusion reason and no U."""
    monkeypatch.setattr(LD, "EXCLUDED_JOKERS", frozenset({"j_misprint"}))
    r = state(jokers=("j_misprint",))
    a_c, row_c, _ = decide(r, player("lhf"))
    a, row, ld = decide(r, player("ld"))
    assert (a, row) == (a_c, row_c) and ld["row"] == "declined" and "excluded_class" in ld["reasons"] and ld["u"] is None


# ------------------------------------------------------------------------------------------------ fix round 1, item 2
@pytest.mark.parametrize("case", ["static", "lucky_in_hand", "glass_in_hand", "chance_joker", "mr_bones", "the_hook",
                                  "no_offered_discard"])
def test_live_ld_rows_obey_the_checkers_binding_class_and_route_rules(case):
    """Code review r1 item 2: on live LD decisions, the checker's own rules (round31_check: the candidate fields and
    baseline play equal the control's lh_log row, the static class recomputed from the logged board and hand, the
    route, the reasons, the kept control action) agree with what ld_rule logged; LD's row carries the baseline and
    executed table indices."""
    import round31_check as C
    kw = {"static": {}, "lucky_in_hand": {"cards": [{"key": "S_9", "enhancement": "m_lucky"}], "n_hand": 8},
          "glass_in_hand": {"cards": [{"key": "S_9", "enhancement": "m_glass"}], "n_hand": 8},
          "chance_joker": {"jokers": ("j_misprint",)}, "mr_bones": {"jokers": ("j_mr_bones",)},
          "the_hook": {"boss": "bl_hook"}, "no_offered_discard": {}}[case]
    r = state(**kw)
    mask = None
    if case == "no_offered_discard":
        mask = r.mask().copy()
        for j, t in enumerate(r.base._action_table):  # noqa: SLF001
            if int(t.action_type) == LD.DISCARD:
                mask[j] = False
    a, row, ld = decide(r, player("ld"), mask)
    assert ld is not None
    assert {f: ld[f] for f in C.CUT_FIELDS} == {f: row[f] for f in C.CUT_FIELDS}
    assert (ld["base_type"], ld["base_targets"]) == (row["lh_type"], row["lh_targets"])
    assert ld["exec_index"] == a and ld["base_index"] == (a if ld["acted"] == 0 else ld["base_index"])
    assert set(ld["reasons"]) == C.want_reasons(row, ld) and ld["row"] == ("declined" if ld["reasons"] else "ld")
    if case == "the_hook":
        assert C.ld_class(row, ld) == "hook" and ld["u"] is None and ld["static"] is None
        return
    assert C.ld_class(row, ld) == "plain" and C.finite_u(ld)
    assert ld["static"] is C.static_of(ld) is (case in ("static", "mr_bones", "no_offered_discard"))
    assert ld["u_route"] == ("preview" if ld["static"] else "high")
    if ld["static"]:
        assert ld["u"] == row["best_score"]


# ------------------------------------------------------------------------------------------------ fix round 1, item 3
@pytest.mark.parametrize("leak", ["live_ids", "true_order", "pool_not_board"])
def test_ld_information_leak_assert_fires_on_a_leaking_board(monkeypatch, leak):
    """Code review r1 item 3: LD's live projection assertion checks what its scorer and ranker are fed: the visible
    hand in slot order, a draw pile of stand-ins above the live id counter in public-key order whose keys are the
    live pile's, and a ranker pool that is that pile. A board built from the true pile (live ids, or its true order)
    raises LDLeak, an AssertionError the dispatcher files as stop 9."""
    from rust_shop_state import card
    r = state(jokers=("j_misprint",))
    decide(r, player("ld"))                            # the honest board passes
    honest = LD.public_board

    def leaking(game, d, forced):
        v, live, hand, pool = honest(game, d, forced)
        true = copy.deepcopy(d["areas"]["deck"])
        if leak == "live_ids":
            v["areas"]["deck"] = true                    # the true pile with its live ids
        elif leak == "true_order":                       # the true pile order, stand-in ids
            order = sorted(range(len(true)), key=lambda i: int(true[i]["sort_id"]))
            v["areas"]["deck"] = [{**true[i], "sort_id": v["areas"]["deck"][j]["sort_id"]} for j, i in enumerate(order)]
        if leak == "pool_not_board":
            pool = [card(c) for c in true]
        else:
            pool = [card(c) for c in v["areas"]["deck"]]
        return v, lhr.ViewLive(game, v), hand, pool
    monkeypatch.setattr(LD, "public_board", leaking)
    with pytest.raises(LD.LDLeak, match="LD information leak"):
        decide(r, player("ld"))
    assert issubclass(LD.LDLeak, AssertionError)


# ------------------------------------------------------------------------------------------------ fix round 1, item 6
def test_f5_fallback_checks_correctness_and_repeat_at_its_own_d(tmp_path, monkeypatch):
    """Code review r1 item 6 (the reviewer's repro): a capture taken at the shadow's D retimed at a lower D makes half
    the evaluations, so equality with the shadow row cannot hold. At the capture's own D the result must equal the
    shadow row; at the fallback D the same state must give the shadow's U, level and candidate targets, D evaluations
    per ranked candidate, a choice among the targets, and the same result twice."""
    import gzip
    import round31_dispatch as D
    monkeypatch.setenv(LD.CAPTURE_ENV, str(tmp_path))
    r = state(jokers=("j_misprint",))
    decide(r, player("shadow", draws=4))
    doc = json.loads(gzip.open(next(tmp_path.glob("*.json.gz")), "rt").read())
    assert doc["draws"] == 4
    full = [LD.time_capture(doc, 4)[1]]
    assert D.f5_result_failures(doc, 4, full) == []
    half = [LD.time_capture(doc, 2)[1], LD.time_capture(doc, 2)[1]]
    assert half[0]["evals"] * 2 == doc["row"]["evals"] and D.f5_result_failures(doc, 4, half)   # the old equality
    assert D.f5_result_failures(doc, 2, half) == []
    assert D.f5_result_failures(doc, 2, [half[0], {**half[0], "chosen": [99]}])                  # not reproducible
    assert D.f5_result_failures(doc, 2, [{**half[0], "u": 1.0}] * 2)                             # a wrong U
    assert D.f5_result_failures(doc, 2, half[:1])                                                # no repeat run


def test_f5_worker_process_times_a_capture_under_supervision(tmp_path, monkeypatch):
    """Item 5: the real F5 worker process times one captured state under `supervised` (Linux power: always AC) and
    returns the capture's own result with a positive active time equal to its window."""
    import gzip
    import sys as _sys
    import time as _time
    import round31_dispatch as D
    monkeypatch.setenv(LD.CAPTURE_ENV, str(tmp_path / "cap"))
    r = state(jokers=("j_misprint",))
    decide(r, player("shadow", draws=4))
    f = next((tmp_path / "cap").glob("*.json.gz"))
    doc = json.loads(gzip.open(f, "rt").read())
    run = D.ProcessRunner(1, tmp_path / "w", {}, cmd=[_sys.executable, "-u", D.__file__, "f5worker"], parse=dict)
    try:
        res, pauses, waits = D.supervised(run, {"file": str(f), "draws": 4}, D.power_probe("linux"), _time.monotonic,
                                          _time.sleep)
    finally:
        run.close()
    assert pauses == [] and waits == [] and res["active"] == res["t1"] - res["t0"] > 0
    assert D.f5_result_failures(doc, 4, [res["result"]]) == []



# ------------------------------------------------------------------------------------------------ fix round 1, item 7
PAIR = [{"key": "S_9"}, {"key": "H_9"}]          # a Pair of 9s: 28 chips (10 + 9 + 9) x mult 2 at level 1


def played(boss: str, jokers: tuple, dollars: int, most: str | None = None) -> dict:
    """The fixture's Pair played on the engine: LD's bound U and its route on the same state, LH's honest preview, and
    the actual scored total (the round's chips after the PlayHand step less before) with the money before and after."""
    import rust_score as rs

    def edit(s):
        s["game"]["dollars"] = dollars
        if most is not None:
            s["current_round"]["most_played_poker_hand"] = most
        return s
    r = state(boss, jokers=jokers, cards=PAIR + HELD, n_hand=len(PAIR) + len(HELD), chips=10**9, edit=edit)
    d = snapshot(r)
    c = (0, 1)
    with rs.rng_context("independent", lhr.seed_base(LD.LD_SEED, 1)):
        v, live, hand, _ = LD.public_board(r.game, d, None)
        pre = rs.Scorer(live.node(hand), hand, view="honest").total(c)
        u, route = LD.bound(live, hand, v, c, float(pre))
    a = next(i for i, t in enumerate(r.base._action_table)  # noqa: SLF001
             if int(t.action_type) == LD.PLAY and tuple(t.card_target) == c)
    s0 = r.snap()
    r.env.step(a)
    s1 = r.snap()
    return {"u": u, "route": route, "pre": int(pre), "total": int(s1["game"]["chips"] - s0["game"]["chips"]),
            "dollars": (int(s0["game"]["dollars"]), int(s1["game"]["dollars"]))}


# (case, control): the same play with the money effect switched off, and the score component the money moves.
# Bull: +2 chips per dollar held; Bootstraps: +2 mult per $5 held. The Flint halves the Pair's base (5 chips, mult 1).
MONEY_CASES = {
    # The Tooth charges $1 per card played before scoring: Bull reads $10, not $12 (-4 chips x mult 2 = -8).
    "tooth_bull": (("bl_tooth", ("j_bull",), 12, None), ("bl_club", ("j_bull",), 12, None), (12, 10), 96, 104),
    # $10 -> $8 crosses a $5 step: Bootstraps +2 mult, not +4 (28 x 4 = 112 against 28 x 6 = 168).
    "tooth_bootstraps": (("bl_tooth", ("j_bootstraps",), 10, None), ("bl_club", ("j_bootstraps",), 10, None), (10, 8),
                         112, 168),
    # The Ox on the most played hand sets money to $0 before scoring: Bull adds nothing (28 x 2 = 56, not 96).
    "ox_bull": (("bl_ox", ("j_bull",), 10, "Pair"), ("bl_ox", ("j_bull",), 10, "High Card"), (10, 0), 56, 96),
    "ox_bootstraps": (("bl_ox", ("j_bootstraps",), 10, "Pair"), ("bl_ox", ("j_bootstraps",), 10, "High Card"), (10, 0),
                      56, 168),
    # Matador outside The Hook: The Flint's trigger pays $8 before Bull reads the money (+16 chips x mult 1).
    "matador_flint_bull": (("bl_flint", ("j_matador", "j_bull"), 10, None), ("bl_flint", ("j_bull",), 10, None),
                           (10, 18), 59, 43),
    # ... and before Bootstraps does: $18 gives +6 mult, $10 +4 (23 x 7 = 161 against 23 x 5 = 115).
    "matador_flint_bootstraps": (("bl_flint", ("j_matador", "j_bootstraps"), 10, None),
                                 ("bl_flint", ("j_bootstraps",), 10, None), (10, 18), 161, 115),
}


@pytest.mark.parametrize("name", sorted(MONEY_CASES))
def test_f3_ab_money_effects_reach_the_actual_play_and_stay_under_u(name):
    """Code review r1 item 7: on deterministic boards whose money changes during the play (The Tooth's charge, The Ox's
    reset, Matador's payout outside The Hook) feeding a money-sensitive joker (Bull, Bootstraps), the actual engine
    play is at most U; the money moves the intended score component (the total against the same play with the effect
    off differs by exactly that component); and on these static boards U is the actual total (the preview models the
    effect)."""
    case, control, money, want, want_control = MONEY_CASES[name]
    x, y = played(*case), played(*control)
    assert x["dollars"] == money and x["total"] == want and y["total"] == want_control, (x, y)
    assert x["route"] == "preview" and x["total"] <= x["u"] and x["u"] == x["pre"] == x["total"]


# ------------------------------------------------------------------------------------------------ fix round 1, should-fix
def test_driver_trace_carries_engine_steps_through_scripted_shop_actions(monkeypatch):
    """Code review r1 should-fix: a whole fixture game through the driver (play_seed, route P's live event steps on;
    arm RRAO: RR's firings and AO's scripted swaps, no LH, so it plays in under a second) records one trace entry per
    engine step, the scripted AO swaps with their real steps (0 and 1) before the agent's regular NextRound (step 2);
    the trace passes the production gate's contiguity check; and the shop events cut before a later step compare equal
    to the stepless stream before it (round31_check.shop_failures)."""
    pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")
    import rust_scripted_shop as rss
    import round31_check as C
    import test_rs_support as S
    import test_shop06_af as t6
    import test_shop07_ao as t7
    from balatro_wrappers import RunWrapper, make_base_env
    monkeypatch.setattr(rss, "round31_admission", lambda: {"route": "P"})
    monkeypatch.setattr(rss, "check_deal", lambda *a, **k: None)
    snap = t7.board_snap(S, [(t7.CAV, None), (t7.GROS, None), (t7.JOKER, None)])
    rw = RunWrapper(make_base_env())
    ev, trace = [], []
    row = rss.play_seed(t6.Install(rw, snap, S), t6.PrefModel(rw), rss.ShopController("RRAO"), 797001, ev, trace=trace)
    g = {"row": row, "trace": [list(x) for x in trace]}
    assert C.trace_failures("g", g) == [] and len(trace) == row["engine_steps"]
    assert row["ao_swaps"] == 2 and [x[0] for x in trace[:3]] == [0, 1, 2]
    nr = [e for e in ev if e["action"] == "NextRound"]
    assert nr[0]["step"] == 2 and nr[0]["rule"] == "" and all(isinstance(e["step"], int) for e in ev)
    cut = nr[0]["step"] + 1                            # a cut after the first visit's exit, before the next one
    ref = {"events": [{k: v for k, v in e.items() if k != "step"} for e in ev if e["step"] < cut],
           "row": {"visits": row["visits"][:1]}}
    assert C.shop_failures("g", ref, {"events": ev, "row": row}, cut) == []
    bad = {**g, "trace": g["trace"][:1] + [[None, *g["trace"][1][1:]]] + g["trace"][2:]}
    assert C.trace_failures("g", bad)                  # a stepless scripted entry fails the gate


SPECIALS = ({"key": "H_A", "enhancement": "m_glass"}, {"key": "S_K", "enhancement": "m_steel"},
            {"key": "D_9", "enhancement": "m_bonus"}, {"key": "C_5", "enhancement": "m_stone"},
            {"key": "H_Q", "edition": "polychrome", "seal": "Red"}, {"key": "S_7", "edition": "holo"},
            {"key": "C_7", "enhancement": "m_mult", "edition": "foil"})


@pytest.mark.parametrize("where", ["deck", "hand"])
def test_leak_check_passes_honest_boards_with_special_cards(where):
    """Advisor (fix round): LD's leak assert raises no false stop 9 on an honest board whose draw pile (or hand) holds
    Glass, Steel, Bonus with perma_bonus, Stone, editions, a seal and a debuffed card."""
    n = len(SPECIALS)

    def move(s):
        h = s["areas"]["hand"]
        special, rest = h[-n:], h[:-n]
        special[2]["ability"]["perma_bonus"] = 12
        special[6]["debuff"] = True
        if where == "deck":
            s["areas"]["hand"], s["areas"]["deck"] = rest, s["areas"]["deck"] + special
        else:
            s["areas"]["hand"] = rest[:8 - n + 4] + special[:4]
        return s
    r = state(cards=SPECIALS, n_hand=8 + n, edit=move)
    a, row, ld = decide(r, player("ld"))
    assert ld is not None and ld["u"] is not None and "LDLeak" not in str(ld)


@pytest.mark.parametrize("path", ["lhf_plain", "lhf_hidden"])
def test_live_ld_rows_on_lhf_paths_obey_the_checkers_rules(path):
    """Advisor (fix round): the checker's binding, class and reason rules agree with LD's rows on LHF's plain path (an
    Ante 5 Mark, every card face up) and on its hidden path (an Ante 5 House with a face-down card), whose archived
    row is not plain and must decline as `hidden` with no bound."""
    import round31_check as C
    if path == "lhf_plain":
        r = state("bl_mark", ante=5, edit=lambda s: [c.update(facing="front") for c in s["areas"]["hand"]] and s)
    else:
        r = state("bl_house", ante=5)
        if not any(c.get("facing") == "back" for c in snapshot(r)["areas"]["hand"]):
            s = r.snap()
            s["areas"]["hand"][0]["facing"] = "back"
            r.inject(json.dumps(s))
    p = player("ld", r=r)
    a, row, ld = decide(r, p)
    if ld is None:
        pytest.skip(f"the {path} fixture's search is not an all-zero play ({row['best_value']})")
    assert {f: ld[f] for f in C.CUT_FIELDS} == {f: row[f] for f in C.CUT_FIELDS}
    assert set(ld["reasons"]) == C.want_reasons(row, ld) and ld["exec_index"] == a
    if path == "lhf_plain":
        assert R_plain(row) and C.ld_class(row, ld) == "plain" and ld["path"] == "plain" and C.finite_u(ld)
        assert ld["static"] is C.static_of(ld)
    else:
        assert not R_plain(row) and C.ld_class(row, ld) == "hidden" and ld["u"] is None and ld["row"] == "declined"


def R_plain(row: dict) -> bool:
    import round31_lists
    return round31_lists.plain(row)


# ------------------------------------------------------------------------------------------------ fix round 2
def test_the_play_loops_executed_action_is_stamped_on_the_ld_row():
    """Code review r2 item 1: the play loop's hook with the final executed table entry (`before_live`, after every
    replacement) stamps that entry's type and targets on this step's ld_log row, the execution record the checker binds
    every acted row to; the hook at another step leaves the row alone."""
    r = state()
    p = player("ld")
    a, row, ld = decide(r, p)
    table = r.base._action_table  # noqa: SLF001
    assert "live_type" not in ld
    p.before_live(r.rw, DEAL, 11, table[a])
    assert "live_type" not in ld
    p.before_live(r.rw, DEAL, 10, table[a])
    assert (ld["live_type"], ld["live_targets"]) == (ld["exec_type"], ld["exec_targets"]) == \
        (LD.DISCARD, " ".join(map(str, fa(r, a)[1])))


@pytest.mark.parametrize("case", ["static", "chance_joker", "lhf_plain", "bell"])
def test_real_acted_ld_rows_pass_the_checkers_action_checks(case):
    """Advisor (fix round 2): LD's own acted rows, stamped by the play loop's hook and given the trace entry the loop
    writes at their step, pass the checker's acted-row checks (round31_check.live_ld_failures) with no stop 5 or 8."""
    import round31_check as C
    kw = {"static": {}, "chance_joker": {"jokers": ("j_misprint",)},
          "lhf_plain": {"boss": "bl_mark", "edit": lambda s: [c.update(facing="front") for c in s["areas"]["hand"]] and s},
          "bell": {"boss": "bl_final_bell", "ante": 8}}[case]
    r = state(**kw)
    p = player("ld", r=r if case == "lhf_plain" else None)
    a, row, ld = decide(r, p)
    if ld is None or ld["row"] != "ld":
        pytest.skip(f"the {case} fixture is not an LD trigger here")
    p.before_live(r.rw, DEAL, 10, r.base._action_table[a])  # noqa: SLF001
    rep = {"ld_log": [json.loads(json.dumps(ld))], "trace": [[10, a, "h10"]]}
    assert C.acted(rep) and C.live_ld_failures("x", rep) == ([], [])
